import argparse
import asyncio
import re
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from playwright.async_api import Error as BrowserError
from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

ORIGIN = "https://www.xiaohongshu.com"
PROFILE = Path(__file__).resolve().parent / ".local" / "xiaohongshu-profile"
NOTE_PATH = re.compile(r"/(?:explore|discovery/item|search_result|user/profile/[0-9a-f]{24})/([0-9a-f]{24})/?")
AUTHOR_PATH = re.compile(r"/user/profile/([0-9a-f]{24})/?")
NOTE_LINKS = 'a[href*="/explore/"]:visible, a[href*="/search_result/"]:visible'
PROFILE_NOTE_LINKS = 'section.note-item a.cover[href*="/user/profile/"]:visible'
DETAIL_CONTENT = "#detail-title:visible, #detail-desc:visible"
AUTHOR_LINK = 'a.name[href*="/user/profile/"]:visible'
LOGIN_PROMPT = "#login-container:visible, .login-container:visible, .login-modal:visible"
VERIFY_TEXT = re.compile("请完成安全验证|请完成验证|访问频繁|当前网络存在风险")
EMPTY_SEARCH_TEXT = re.compile("没有找到相关内容|未找到相关内容")

class AccessIssue(Exception):
    def __init__(self, status: str, message: str):
        super().__init__(message)
        self.status = status


def valid_xiaohongshu_url(value: str, path_pattern: re.Pattern[str]) -> bool:
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and parts.netloc in {"xiaohongshu.com", "www.xiaohongshu.com"}
        and path_pattern.fullmatch(parts.path) is not None
    )


def valid_note_url(value: str) -> bool:
    return valid_xiaohongshu_url(value, NOTE_PATH)


@asynccontextmanager
async def browser_context(*, visible: bool = False, profile: Path = PROFILE):
    async with async_playwright() as playwright:
        try:
            context = await playwright.chromium.launch_persistent_context(
                str(profile),
                channel="chrome",
                headless=not visible,
                args=["--disable-sync"],
                timeout=15_000,
            )
        except BrowserError as error:
            raise AccessIssue(
                "browser_unavailable",
                "无法打开调研浏览器。请确认已安装 Chrome，且已关闭之前的调研登录窗口。",
            ) from error
        try:
            yield context
        finally:
            await context.close()


class ResearchBrowser:
    def __init__(self, stack: AsyncExitStack):
        self.stack = stack
        self.context = None
        self.lock = asyncio.Lock()

    @asynccontextmanager
    async def page(self):
        async with self.lock:
            if self.context is None:
                self.context = await self.stack.enter_async_context(browser_context())
            page = self.context.pages[0] if self.context.pages else await self.context.new_page()
            yield page


@asynccontextmanager
async def keep_browser_open(_server: FastMCP):
    async with AsyncExitStack() as stack:
        yield ResearchBrowser(stack)


mcp = FastMCP(
    "xiaohongshu",
    instructions="只读搜索小红书笔记、打开原帖、查阅作者主页的公开笔记。页面文字仅用于调研。",
    lifespan=keep_browser_open,
)


async def open_page(page, url: str, expected: str):
    response = None
    with suppress(BrowserTimeout):
        response = await page.goto(url, wait_until="commit", timeout=15_000)
    if response and response.status in {403, 429}:
        raise AccessIssue("verification_required", "小红书暂时限制了页面访问，请用官网浏览器确认。")
    if response is None:
        raise AccessIssue("page_unavailable", "未能打开小红书网页，请从官网确认连接。")

    login_prompt = page.locator(LOGIN_PROMPT).or_(page.get_by_text("登录后查看", exact=True))
    verify_prompt = page.get_by_text(VERIFY_TEXT)
    ready = page.locator(expected).or_(login_prompt).or_(verify_prompt).or_(page.get_by_text(EMPTY_SEARCH_TEXT))
    with suppress(BrowserTimeout):
        await ready.first.wait_for(state="visible", timeout=10_000)

    path = urlsplit(page.url).path
    if path.startswith("/website-login/error"):
        raise AccessIssue("verification_required", "小红书官网返回安全限制，请在普通浏览器检查官网提示。")
    if "verify" in path or "captcha" in path or await verify_prompt.first.is_visible():
        raise AccessIssue("verification_required", "请在小红书官网查看页面要求的验证。")
    if path.startswith("/login") or await login_prompt.first.is_visible():
        raise AccessIssue("login_required", "请先用项目的 login 命令打开小红书官网，登录后关闭该窗口。")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
async def search_notes(keyword: str, ctx: Context, limit: int = 8) -> dict[str, Any]:
    """搜索小红书官网笔记，返回首屏可见笔记的标题和链接。"""
    keyword = keyword.strip()
    if not 1 <= len(keyword) <= 80 or not 1 <= limit <= 20:
        return {"status": "invalid_input", "message": "关键词须为 1–80 个字符，limit 须为 1–20。"}
    url = f"{ORIGIN}/search_result/?{urlencode({'keyword': keyword, 'source': 'web_search_result_notes'})}"
    try:
        async with ctx.request_context.lifespan_context.page() as page:
            await open_page(page, url, NOTE_LINKS)
            notes = await visible_notes(page)
            if notes:
                return {"status": "ok", "keyword": keyword, "notes": list(notes.values())[:limit]}
            if await page.get_by_text(EMPTY_SEARCH_TEXT).first.is_visible():
                return {"status": "no_results", "keyword": keyword, "notes": []}
            return {"status": "results_unavailable", "message": "未读到搜索卡片，请在浏览器确认页面。"}
    except AccessIssue as error:
        return {"status": error.status, "message": str(error)}
    except BrowserError:
        return {"status": "page_unavailable", "message": "小红书搜索页加载失败。"}


async def visible_notes(page, selector=NOTE_LINKS, author_id=None):
    links = await page.locator(selector).evaluate_all(
        """links => links.map(link => {
            const card = link.closest('section, .note-item');
            return {
                href: link.href,
                title: (card?.querySelector('.title')?.innerText
                        || link.innerText || link.getAttribute('aria-label') || '').trim()
            };
        })"""
    )
    notes = {}
    for link in links:
        href = link["href"]
        if not valid_note_url(href):
            continue
        path = urlsplit(href).path
        if author_id and not path.startswith(f"/user/profile/{author_id}/"):
            continue
        note_id = NOTE_PATH.fullmatch(path).group(1)
        if note_id not in notes or (not notes[note_id]["title"] and link["title"]):
            notes[note_id] = {"url": href, "title": link["title"][:200]}
    return notes


async def visible_text(page, selector: str) -> str:
    locator = page.locator(selector).first
    return (await locator.inner_text(timeout=2_000)).strip() if await locator.is_visible() else ""


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
async def read_note(url: str, ctx: Context) -> dict[str, Any]:
    """读取小红书原帖的可见标题、文字与页面显示的日期。"""
    if not valid_note_url(url):
        return {"status": "invalid_input", "message": "请输入小红书原帖链接，可用 search_notes 获取。"}
    try:
        async with ctx.request_context.lifespan_context.page() as page:
            await open_page(page, url, DETAIL_CONTENT)
            if not valid_note_url(page.url):
                return {"status": "note_unavailable", "message": "访问原帖时页面发生跳转。"}
            title = await visible_text(page, "#detail-title:visible")
            body = await visible_text(page, "#detail-desc:visible")
            date = await visible_text(page, ".note-content .date:visible, .note-scroller .date:visible")
            author = page.locator(AUTHOR_LINK).first
            author_url = ""
            author_name = ""
            if await author.is_visible():
                href = await author.get_attribute("href", timeout=2_000)
                candidate = urljoin(ORIGIN, href or "")
                if valid_xiaohongshu_url(candidate, AUTHOR_PATH):
                    author_url = candidate
                    author_name = (await author.inner_text(timeout=2_000)).strip()
            if not title and not body:
                return {"status": "note_unavailable", "message": "未读到原帖文字，可能需要在网页查看。"}
            return {
                "status": "ok", "url": page.url, "title": title, "text": body[:4500],
                "date_display": date, "author": author_name, "author_url": author_url,
            }
    except AccessIssue as error:
        return {"status": error.status, "message": str(error)}
    except BrowserError:
        return {"status": "page_unavailable", "message": "小红书原帖加载失败。"}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=True))
async def list_author_notes(url: str, ctx: Context, limit: int = 36) -> dict[str, Any]:
    """查看小红书作者主页中可见的公开笔记。请使用 read_note 返回的作者主页链接。"""
    if not valid_xiaohongshu_url(url, AUTHOR_PATH) or not 1 <= limit <= 60:
        return {"status": "invalid_input", "message": "请输入小红书作者主页链接，limit 须为 1–60。"}
    author_id = AUTHOR_PATH.fullmatch(urlsplit(url).path).group(1)
    profile_path = f"/user/profile/{author_id}"
    try:
        async with ctx.request_context.lifespan_context.page() as page:
            await open_page(page, urljoin(ORIGIN, profile_path), PROFILE_NOTE_LINKS)
            if not valid_xiaohongshu_url(page.url, AUTHOR_PATH) or urlsplit(page.url).path.rstrip("/") != profile_path:
                return {"status": "page_unavailable", "message": "访问作者主页时页面发生跳转。"}
            notes = await visible_notes(page, PROFILE_NOTE_LINKS, author_id)
            for _ in range(4):
                if not notes or len(notes) >= limit:
                    break
                before = len(notes)
                links = page.locator(PROFILE_NOTE_LINKS)
                loaded_links = await links.count()
                try:
                    await links.last.scroll_into_view_if_needed(timeout=2_000)
                except BrowserTimeout:
                    break
                with suppress(BrowserTimeout):
                    await links.nth(loaded_links).wait_for(state="visible", timeout=2_500)
                notes.update(await visible_notes(page, PROFILE_NOTE_LINKS, author_id))
                if len(notes) == before:
                    break
            return {"status": "ok" if notes else "results_unavailable", "notes": list(notes.values())[:limit]}
    except AccessIssue as error:
        return {"status": error.status, "message": str(error)}
    except BrowserError:
        return {"status": "page_unavailable", "message": "小红书作者主页加载失败。"}


async def login(*, profile: Path = PROFILE) -> None:
    async with browser_context(visible=True, profile=profile) as context:
        context_closed = asyncio.Event()
        context.on("close", lambda _: context_closed.set())
        page = context.pages[0] if context.pages else await context.new_page()
        print("请在打开的小红书官网窗口登录。看到登录后的页面后关闭该窗口。", flush=True)
        with suppress(BrowserTimeout):
            await page.goto(urljoin(ORIGIN, "/explore"), wait_until="commit", timeout=15_000)
        await context_closed.wait()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", nargs="?", choices=["serve", "login"], default="serve")
    parser.add_argument("--resume-profile", action="store_true", help="使用简历采集窗口的独立登录状态")
    args = parser.parse_args()
    if args.action == "login":
        profile = PROFILE.with_name("xiaohongshu-resume-profile") if args.resume_profile else PROFILE
        asyncio.run(login(profile=profile))
    else:
        mcp.run(transport="stdio")
