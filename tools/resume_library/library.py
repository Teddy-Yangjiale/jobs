"""Run private OCR and publish only reviewed, anonymized technical analysis."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.study_math import embed_study_math
from tools.site_ui import inject_shared_ui

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / ".local" / "resume-library"
TEMPLATE = Path(__file__).with_name("site.html")
IMAGE_REVIEWS = Path(__file__).with_name("image-reviews.json")
REPORT = ROOT / "reports" / "resume-projects.html"
ROLES = (
    "基础模型", "后训练", "视觉算法", "Agent 开发", "Agentic RL",
    "技术美术", "图形渲染", "AI Infra", "高性能计算",
)
PILOT_TARGET = 100
STATUS = {"explicit": "材料明写", "inferred": "分析推断", "unknown": "资料未说明"}
PROJECT_KINDS = ("个人项目", "课程项目", "科研经历", "实习经历", "竞赛经历", "开源经历", "其他经历")
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".bmp", ".tif", ".tiff"}
CONTACT = re.compile(
    r"https?://|\bwww\.|mailto:|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}"
    r"|(?<!\d)1[3-9]\d{9}(?!\d)|(?<!\d)\d{17}[\dXx](?!\d)"
    r"|(?:微信号|手机号|手机号码|电子邮箱|身份证号|QQ号)\s*[：:]",
    re.IGNORECASE,
)


def read_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def read_ocr():
    windows = read_json(PRIVATE / "ocr-windows.json", {})
    rapid = read_json(PRIVATE / "ocr.json", {})
    joined = {**windows, **rapid}
    intake = read_json(PRIVATE / "intake.json", {})
    return {key: joined[key] for key in intake if key in joined}


def source_image(path):
    full_path = (PRIVATE / path).resolve()
    if not full_path.is_relative_to(PRIVATE.resolve()):
        raise ValueError("OCR 图片必须位于项目私有目录内")
    return full_path


def stage_images(paths):
    intake_path = PRIVATE / "intake.json"
    intake = read_json(intake_path, {})
    for path in paths:
        if path.suffix.lower() not in IMAGE_TYPES or not path.is_file():
            raise ValueError(f"无法读取简历图片 {path}")
    page_hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]
    source_id = "local-" + hashlib.sha256("".join(sorted(set(page_hashes))).encode()).hexdigest()
    if source_id in intake:
        print("已采集这份本地简历")
        return
    directory = PRIVATE / "images" / source_id
    directory.mkdir(parents=True, exist_ok=True)
    images = []
    for index, path in enumerate(paths, 1):
        dest = directory / f"{index:02d}{path.suffix.lower()}"
        shutil.copyfile(path, dest)
        images.append(str(dest.relative_to(PRIVATE)))
    intake[source_id] = {"status": "images_saved", "images": images}
    write_json(intake_path, intake)
    print(f"已采集 1 份本地简历，{len(images)} 张图片")


def run_ocr(limit):
    import numpy as np
    from PIL import Image, ImageOps
    from rapidocr_onnxruntime import RapidOCR

    intake = read_json(PRIVATE / "intake.json", {})
    output_path = PRIVATE / "ocr.json"
    existing = read_json(output_path, {})
    native = read_json(PRIVATE / "ocr-windows.json", {})
    engine, attempted = None, 0
    for source_id, record in intake.items():
        if record["status"] != "images_saved":
            continue
        if source_id not in existing and any(page["lines"] for page in native.get(source_id, [])):
            continue
        pages = []
        cache = {page["sha256"]: page["lines"] for page in existing.get(source_id, []) if "error" not in page}
        for number, locator in enumerate(record["images"], 1):
            path = source_image(locator)
            try:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
            except OSError:
                pages.append({"page": number, "lines": [], "error": "image_missing"})
                continue
            if digest not in cache:
                if engine is None:
                    engine = RapidOCR()
                try:
                    with Image.open(path) as image:
                        normalized = ImageOps.exif_transpose(image).convert("RGB")
                        normalized.thumbnail((2600, 3200))
                        if normalized.width < 1350:
                            scale = min(1350 / normalized.width, 3200 / normalized.height)
                            scaled = (round(normalized.width * scale), round(normalized.height * scale))
                            normalized = normalized.resize(scaled, Image.Resampling.LANCZOS)
                except (OSError, Image.DecompressionBombError):
                    pages.append({"page": number, "sha256": digest, "lines": [], "error": "image_unreadable"})
                    continue
                result, _ = engine(np.asarray(normalized)[:, :, ::-1].copy())
                lines = [
                    {
                        "text": line,
                        "confidence": round(float(score), 3),
                        "box": [[round(x / normalized.width, 4), round(y / normalized.height, 4)]
                                for x, y in box],
                    }
                    for box, line, score in (result or [])
                ]
                cache[digest] = lines
            pages.append({"page": number, "sha256": digest, "lines": cache[digest]})
        if pages == existing.get(source_id):
            continue
        existing[source_id] = pages
        write_json(output_path, existing)
        attempted += 1
        print(f"{attempted}: {len(pages)} 张图片，{sum(len(page['lines']) for page in pages)} 行识别", flush=True)
        if attempted >= limit:
            break


def run_windows_ocr(limit, *, start=1):
    shell = shutil.which("powershell.exe")
    if not shell:
        raise SystemExit("Windows OCR 需要带中文识别语言包的 Windows PowerShell")
    script = Path(__file__).with_name("windows_ocr.ps1")
    intake = read_json(PRIVATE / "intake.json", {})
    output = PRIVATE / "ocr-windows.json"
    known = read_ocr()
    saved = read_json(output, {})
    source_entries = [(key, record["images"]) for key, record in intake.items()
                      if record["status"] == "images_saved"]
    candidates = [(key, paths) for key, paths in source_entries[start - 1:] if key not in known][:limit]
    if not candidates:
        return
    expected = dict((key, len(paths)) for key, paths in candidates)
    with TemporaryDirectory(dir=PRIVATE) as directory:
        manifest = Path(directory) / "input.json"
        inputs = []
        for key, paths in candidates:
            for index, locator in enumerate(paths, 1):
                path = source_image(locator)
                digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else ""
                inputs.append(dict(id=key, page=index, sha256=digest, path=str(path)))
        write_json(manifest, inputs)
        command = [shell, "-NoLogo", "-NoProfile", "-File", str(script), "-Manifest", str(manifest)]
        completed = defaultdict(list)
        with subprocess.Popen(command, stdout=subprocess.PIPE, text=True, encoding="utf-8") as process:
            for line in process.stdout:
                entry = json.loads(line)
                key = entry.pop("id")
                completed[key].append(entry)
                if len(completed[key]) == expected[key]:
                    pages = completed.pop(key)
                    saved[key] = pages
                    write_json(output, saved)
                    print(f"{len(saved)}: {len(pages)} 张图片，{sum(len(page['lines']) for page in pages)} 行识别", flush=True)
            if process.wait():
                raise SystemExit("Windows OCR 运行失败，请检查系统语言包，或改用 RapidOCR")


def public_text(value, field):
    if not isinstance(value, str) or not value.strip() or CONTACT.search(value):
        raise ValueError(f"{field} 需要非空且不含联系方式或链接的技术文字")
    return value.strip()


def public_fields(data, names):
    return {name: public_text(data.get(name), name) for name in names}


def ocr_evidence(project, pages):
    evidence = project.get("evidence", [])
    if not evidence:
        raise ValueError("每段项目或经历需要已人工核对的 OCR 行")
    hashes = set()
    for item in evidence:
        page, line = item.get("page"), item.get("line")
        if (type(page) is not int or page not in pages or type(line) is not int
                or not 1 <= line <= len(pages[page]["lines"])):
            raise ValueError("OCR 页号或行号不存在")
        if not pages[page]["lines"][line - 1]["text"].strip():
            raise ValueError("OCR 证据行为空")
        hashes.add(pages[page]["sha256"])
    return hashes


def public_case(record, review, pages):
    roles = review.get("roles", [])
    if not roles or len(set(roles)) != len(roles) or not set(roles).issubset(ROLES):
        raise ValueError("目标岗位需要从九个方向中选择且无重复")
    case = public_fields(review, ("title", "summary"))
    case["roles"] = roles
    for field in ("posted", "edited"):
        date = record.get(field, "")
        case[field] = date[:7] if isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else ""
    partial_date = record.get("partial_date", "")
    partial = re.fullmatch(r"(发布于|编辑于) (\d{2})-\d{2}", partial_date)
    case["partialDate"] = f"{partial[1]} {int(partial[2])} 月" if partial else ""
    if pages is None:
        case["source"] = {
            "body": "小红书求职帖正文 · 项目自述",
            "mixed": "小红书简历配图与正文 · 人工核读",
        }.get(review.get("evidence_type"), "小红书简历图片 · 网页人工核读")
    else:
        case["source"] = "小红书简历图片" if record.get("url") else "本地简历图片"
    case["projects"] = []
    page_hashes = set()
    for project in review.get("projects", []):
        project_hashes = ocr_evidence(project, pages) if pages is not None else set()
        page_hashes.update(project_hashes)
        item = public_fields(project, ("name", "kind", "work", "pipeline", "result"))
        if item["kind"] not in PROJECT_KINDS:
            raise ValueError("项目经历类型无效")
        techniques = project.get("technologies", [])
        item["technologies"] = list(dict.fromkeys(public_text(t, "technologies") for t in techniques))
        item["decisions"] = []
        for choice in project.get("decisions", []):
            decision = public_fields(choice, ("topic", "status", "detail", "alternative", "validation"))
            if decision["status"] not in STATUS:
                raise ValueError("技术选型证据状态无效")
            if decision["status"] == "explicit" and pages is not None:
                if ocr_evidence(choice, pages) - project_hashes:
                    raise ValueError("已写明技术的 OCR 证据需要归属本案例使用的图片")
            item["decisions"].append(decision)
        if not item["decisions"]:
            raise ValueError("每段经历需要至少一条技术选型分析")
        case["projects"].append(item)
    if not case["projects"]:
        raise ValueError("每份简历需要至少一段项目或经历")

    simulations = review.get("simulations", {})
    if set(simulations) != set(roles):
        raise ValueError("每个目标岗位都需要专属模拟题")
    case["simulations"] = {}
    covered_projects = set()
    for role in roles:
        questions = []
        for question in simulations[role]:
            item = public_fields(question, ("question", "answer", "followUp", "followUpAnswer"))
            project_number = question.get("project")
            if type(project_number) is not int or not 1 <= project_number <= len(case["projects"]):
                raise ValueError("模拟题需要对应简历中的项目或经历")
            item["project"] = project_number
            covered_projects.add(project_number)
            questions.append(item)
        if len({item["question"] for item in questions}) < 3:
            raise ValueError("每个目标岗位需要至少三道不同的模拟题及答案")
        case["simulations"][role] = questions
    if set(range(1, len(case["projects"]) + 1)) - covered_projects:
        raise ValueError("每段项目都需要有对应的模拟题及答案")
    return case, page_hashes


def review_text_fingerprint(pages, hashes):
    combined = "".join(line["text"].casefold() for page in pages if page.get("sha256") in hashes
                       for line in page["lines"] if line["confidence"] is None or line["confidence"] >= 0.70)
    compact = "".join(char for char in combined if char.isalnum())
    return {compact[index:index + 5] for index in range(len(compact) - 4)}


def build_site(intake, ocr, reviews, *, candidate_count=0):
    cases, used_images = [], set()
    fingerprints = []
    for source_id, review in reviews.items():
        if review.get("status") != "reviewed":
            continue
        record = intake.get(source_id)
        raw_pages = ocr.get(source_id, [])
        if not record or record.get("status") != "images_saved" or not raw_pages:
            raise ValueError("已核对的记录缺少采集或 OCR 原始依据")
        if review.get("anonymous_reviewed") is not True:
            raise ValueError("请先逐份检查姓名、联系方式、账号及其他可识别细节")
        pages = {page["page"]: page for page in raw_pages}
        case, images = public_case(record, review, pages)
        if used_images & images:
            raise ValueError("两份已核对的简历使用了相同的证据图片")
        fingerprint = review_text_fingerprint(raw_pages, images)
        if len(fingerprint) >= 120 and any(
            len(fingerprint & previous) >= 0.90 * len(fingerprint | previous) for previous in fingerprints
        ):
            raise ValueError("发现 OCR 文字高度重复的简历，请复核后去重")
        fingerprints.append(fingerprint)
        used_images.update(images)
        case["id"] = f"resume-{len(cases) + 1:03}"
        cases.append(case)
    if len(cases) > PILOT_TARGET:
        raise ValueError("试点发布上限为 100 份")
    pilot_count = len(cases)
    seen_ids = {case["id"] for case in cases}
    for review in read_json(IMAGE_REVIEWS, []):
        case_id = review.get("id", "")
        if (not re.fullmatch(r"image-review-[a-z0-9-]+", case_id) or case_id in seen_ids
                or review.get("anonymous_reviewed") is not True):
            raise ValueError("网页简历需要唯一编号与匿名化复核")
        case, _ = public_case(review, review, pages=None)
        case["id"] = case_id
        cases.append(case)
        seen_ids.add(case_id)
    data = {
        "cases": cases,
        "roles": ROLES,
        "target": PILOT_TARGET,
        "pilotCount": pilot_count,
        "candidates": candidate_count,
        "withImages": sum(record.get("status") == "images_saved" for record in intake.values()),
        "ocr": sum(any(page.get("lines") for page in pages) for pages in ocr.values()),
        "decisionStatuses": STATUS,
    }
    embedded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    raw_template = inject_shared_ui(TEMPLATE.read_text(encoding="utf-8"), active="resumes")
    template = embed_study_math(raw_template, data)
    return template.replace("@@DATA@@", embedded)


def build_from_private(private_dir=None):
    global PRIVATE
    if private_dir is not None:
        PRIVATE = Path(private_dir)
    intake = read_json(PRIVATE / "intake.json", {})
    ocr = read_ocr()
    reviews = read_json(PRIVATE / "review.json", {})
    candidates = read_json(PRIVATE / "candidates.json", [])
    html = build_site(intake, ocr, reviews, candidate_count=len(candidates))
    temporary = REPORT.with_suffix(".html.tmp")
    temporary.write_text(html, encoding="utf-8")
    temporary.replace(REPORT)
    print(REPORT)


def create_drafts():
    intake = read_json(PRIVATE / "intake.json", {})
    ocr = read_ocr()
    path = PRIVATE / "review.json"
    reviews = read_json(path, {})
    count = 0
    for source_id, pages in ocr.items():
        if source_id in reviews or not any(page["lines"] for page in pages):
            continue
        reviews[source_id] = {
            "status": "draft",
            "anonymous_reviewed": False,
            "suggested_roles": intake[source_id].get("roles", []),
            "roles": [],
            "title": "",
            "summary": "",
            "projects": [{
                "name": "", "kind": "", "work": "", "pipeline": "", "result": "",
                "technologies": [], "evidence": [],
                "decisions": [{"topic": "", "status": "", "detail": "", "alternative": "",
                               "validation": "", "evidence": []}],
            }],
            "simulations": {},
        }
        count += 1
    if count:
        write_json(path, reviews)
    print(f"新增 {count} 份待核对记录")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    stage = commands.add_parser("stage", help="导入一份简历的截图，按页排序")
    stage.add_argument("images", type=Path, nargs="+")
    ocr = commands.add_parser("ocr", help="识别私有目录中待处理的图片")
    ocr.add_argument("--limit", type=int, default=PILOT_TARGET)
    ocr.add_argument("--engine", choices=("rapidocr", "windows"), default="rapidocr")
    commands.add_parser("draft", help="为已 OCR 的图片创建待核对记录")
    build_cmd = commands.add_parser("build", help="生成简历项目库")
    build_cmd.add_argument("--private-dir", type=Path, default=None, help="私有 OCR 与核对目录（默认 .local/resume-library）")
    args = parser.parse_args()
    if args.action == "stage":
        stage_images(args.images)
    elif args.action == "ocr":
        if not 1 <= args.limit <= PILOT_TARGET:
            parser.error("--limit 范围为 1–100")
        engine = run_windows_ocr if args.engine == "windows" else run_ocr
        engine(args.limit)
    elif args.action == "draft":
        create_drafts()
    else:
        build_from_private(args.private_dir)


if __name__ == "__main__":
    main()
