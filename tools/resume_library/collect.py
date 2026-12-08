"""Read image posts through a signed-in browser and stage them privately."""

import argparse
import asyncio
import re
from contextlib import suppress
from datetime import date as calendar_date, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError
from playwright.async_api import TimeoutError as BrowserTimeout

from xiaohongshu_mcp import (
    DETAIL_CONTENT,
    NOTE_PATH,
    PROFILE,
    AccessIssue,
    browser_context,
    open_page,
    valid_note_url,
    visible_text,
)

from .library import PRIVATE, read_json, write_json

MEDIA = (
    "#noteContainer :is(.swiper, .swiper-container, .carousel, .media-container):visible, "
    ".note-detail-mask :is(.swiper, .swiper-container, .carousel, .media-container):visible, "
    ":is(.note-slider, .note-image-slider):visible"
)
NEXT = (
    '.swiper-button-next:visible, [aria-label="Next slide"]:visible, [aria-label="下一张"]:visible, '
    '.arrow-right:visible, .right-arrow:visible, .arrow-wrapper.right:visible, '
    '.arrow-wrapper:has(.arrow-right):visible, .slide-next:visible'
)
MAX_BYTES = 20 * 1024 * 1024
FORMATS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/avif": ".avif"}


def note_dates(display, checked):
    match = re.match(r"^(编辑于\s*)?(\d{4}-\d{2}-\d{2}|\d{2}-\d{2}|昨天|前天|今天)", display)
    fields = {"posted": "", "edited": "", "partial_date": "", "checked_on": checked.isoformat()}
    if not match:
        return fields
    prefix, value = match.groups()
    relative_day = {"今天": 0, "昨天": 1, "前天": 2}.get(value)
    field = "edited" if prefix else "posted"
    if relative_day is not None:
        fields[field] = (checked - timedelta(days=relative_day)).isoformat()
    elif len(value) == 10:
        fields[field] = value
    else:
        fields["partial_date"] = ("编辑于 " if prefix else "发布于 ") + value
    return fields


async def read_image(context, image):
    src = await image.evaluate("img => img.currentSrc")
    parts = urlsplit(src)
    host = parts.hostname or ""
    official_cdn = any(host == domain or host.endswith("." + domain)
                       for domain in ("xhscdn.com", "xiaohongshu.com"))
    if parts.scheme == "https" and official_cdn:
        response = None
        try:
            response = await context.request.get(src, timeout=8_000, max_redirects=0)
            mime = response.headers.get("content-type", "").split(";")[0]
            declared_size = response.headers.get("content-length", "0")
            if response.ok and mime in FORMATS and int(declared_size) <= MAX_BYTES:
                data = await response.body()
                if len(data) <= MAX_BYTES:
                    return data, FORMATS[mime]
        except (BrowserError, ValueError):
            pass
        finally:
            if response is not None:
                await response.dispose()
    return await image.screenshot(timeout=5_000, animations="disabled"), ".png"


async def collect_note(page, url, directory):
    await open_page(page, url, DETAIL_CONTENT)
    if not valid_note_url(page.url):
        return "note_unavailable", []
    requested = NOTE_PATH.fullmatch(urlsplit(url).path).group(1)
    actual = NOTE_PATH.fullmatch(urlsplit(page.url).path).group(1)
    if requested != actual:
        return "note_unavailable", []
    media = page.locator(MEDIA).first
    try:
        await media.wait_for(state="visible", timeout=5_000)
    except BrowserTimeout:
        return "image_not_visible", []

    images, sources = [], set()
    for _ in range(18):
        with suppress(BrowserTimeout):
            await media.locator("img:visible").first.wait_for(state="visible", timeout=3_000)
        for image in await media.locator("img:visible").all():
            src = await image.evaluate(
                "img => img.complete && img.naturalWidth >= 450 && img.naturalHeight >= 450 "
                "? img.currentSrc : ''"
            )
            if not src or src in sources:
                continue
            data, extension = await read_image(page.context, image)
            directory.mkdir(parents=True, exist_ok=True)
            dest = directory / f"{len(images) + 1:02d}{extension}"
            dest.write_bytes(data)
            images.append(str(dest.relative_to(PRIVATE)))
            sources.add(src)
        with suppress(BrowserTimeout):
            await media.hover(timeout=2_000)
        next_button = media.locator(NEXT).first
        if not await next_button.is_visible() or not await next_button.is_enabled():
            break
        if "swiper-button-disabled" in (await next_button.get_attribute("class") or ""):
            break
        before = await media.locator(".swiper-slide-active img").evaluate_all(
            "items => items.map(img => img.currentSrc)"
        )
        with suppress(BrowserTimeout):
            await next_button.click(timeout=2_000)
        await asyncio.sleep(0.6)
        active = await media.locator(".swiper-slide-active img").evaluate_all(
            "items => items.map(img => img.currentSrc)"
        )
        if before == active and before:
            break
    return "images_saved" if images else "image_not_visible", images


async def collect(queue_path, limit, *, retry_unavailable=False):
    candidates = read_json(queue_path, [])
    if not isinstance(candidates, list):
        raise ValueError("候选文件需要是 JSON 列表")
    path = PRIVATE / "intake.json"
    intake = read_json(path, {})
    profile = PROFILE.with_name("xiaohongshu-resume-profile")
    attempted = 0
    async with browser_context(profile=profile) as browser:
        page = browser.pages[0] if browser.pages else await browser.new_page()
        for candidate in candidates:
            url = candidate.get("url", "")
            if not valid_note_url(url):
                continue
            note_id = NOTE_PATH.fullmatch(urlsplit(url).path).group(1)
            if note_id in intake:
                if intake[note_id]["status"] == "images_saved" or not retry_unavailable:
                    continue
            directory = PRIVATE / "images" / note_id
            try:
                status, images = await collect_note(page, url, directory)
            except AccessIssue as error:
                # Let the user resolve the site gate in the official browser.
                raise SystemExit(f"{error.status}: {error}") from None
            except BrowserError:
                status, images = "page_unavailable", []
            display = await visible_text(page, ".note-content .date:visible, .note-scroller .date:visible")
            intake[note_id] = {
                "status": status,
                "images": images,
                "roles": candidate.get("roles", []),
                **note_dates(display, calendar_date.today()),
                "url": url,
            }
            write_json(path, intake)
            attempted += 1
            print(f"{attempted}: {status} ({len(images)} images)", flush=True)
            if attempted >= limit:
                break
            await asyncio.sleep(4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, default=PRIVATE / "candidates.json")
    parser.add_argument("--limit", type=int, default=12)
    parser.add_argument("--retry-unavailable", action="store_true", help="重试先前未读取到图片的帖子")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit 范围为 1–100")
    try:
        asyncio.run(collect(args.queue, args.limit, retry_unavailable=args.retry_unavailable))
    except (AccessIssue, ValueError) as error:
        parser.exit(1, str(error) + "\n")


if __name__ == "__main__":
    main()
