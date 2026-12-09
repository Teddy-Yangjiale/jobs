"""Export a rebuildable interview snapshot without author or post identifiers."""

import argparse
import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path

ARTICLE_FIELDS = (
    "role", "company", "stage", "position", "scope", "level", "summary", "platform", "evidence", "discovery"
)
AUDIT_FIELDS = ("date", "mode", "new", "before", "shortlist", "counts", "note")
QUESTION_FIELDS = ("text", "round", "lane", "followup", "auditState")
ANSWERS = (
    "visual-answers.txt", "case-answers.txt", "detailed-answers.txt",
    "post-training-answers.txt", "role-walkthroughs.txt",
)
ANSWER_HEADING = re.compile(r"^\[([^\]\n]+)\][ \t]*$", re.M)
MONTH = re.compile(r"\d{4}-\d{2}")
URL = re.compile(r"(?:https?://|www\.)[^\s，。；！？、）>]+", re.I)
CONTACT = re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<![\w.])1[3-9]\d{9}(?![\w.])", re.I)


def clean_value(value):
    if isinstance(value, str):
        return CONTACT.sub("〔联系方式已隐去〕", URL.sub("〔链接已隐去〕", value))
    if isinstance(value, list):
        return [clean_value(item) for item in value]
    return value


def select(record, fields):
    return {key: clean_value(record[key]) for key in fields if key in record}


def public_id(key, article_id):
    return "case-" + hmac.new(key, article_id.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def export(source_dir, destination, key):
    raw = json.loads((source_dir / "interviews.json").read_text(encoding="utf-8"))
    ids = {article["id"]: public_id(key, article["id"]) for article in raw["articles"]}
    articles = []
    for article in raw["articles"]:
        case = select(article, ARTICLE_FIELDS)
        case["id"] = ids[article["id"]]
        case["stage"] = re.sub(r"同作者系列第 \d+ 篇| · 同作者时间线对应一面", "", case["stage"]).strip() or "面试复盘"
        case["title"] = " · ".join(dict.fromkeys((case.get("position") or case["role"], case["stage"])))
        case["date"] = article["date"][:7]
        if case.get("discovery") == "作者主页新增":
            case["discovery"] = "沿来源复查"
        if case.get("summary") == "从已收录笔记作者的公开主页找到。":
            case.pop("summary")
        months = list(dict.fromkeys(MONTH.findall(article.get("interviewDate", ""))))
        if months:
            case["interviewDate"] = "、".join(months)
        if article.get("audit"):
            case["audit"] = select(article["audit"], AUDIT_FIELDS)
        case["questions"] = [
            {**select(question, QUESTION_FIELDS), "recordId": index}
            for index, question in enumerate(article["questions"], 1)
            if question.get("auditState") != "excluded"
        ]
        articles.append(case)

    snapshot = {**select(raw, ("range", "roles")), "anonymized": True, "articles": articles, "profiles": {}}
    (destination / "interviews.json").write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for name in ANSWERS:
        source = source_dir / name
        if not source.exists():
            continue
        parts = ANSWER_HEADING.split(source.read_text(encoding="utf-8"))
        answers = []
        for heading, section in zip(parts[1::2], parts[2::2]):
            if heading in ids:
                answers.append(f"[{ids[heading]}]\n{clean_value(section.strip())}\n")
        (destination / name).write_text("\n".join(answers), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--key-file", required=True, type=Path, help="Store the ID key in an ignored local directory.")
    args = parser.parse_args()
    if args.source_dir.resolve() == args.output_dir.resolve():
        parser.error("Use a separate directory so the original snapshot stays local.")
    args.key_file.parent.mkdir(parents=True, exist_ok=True)
    if not args.key_file.exists():
        with args.key_file.open("xb") as seed:
            seed.write(secrets.token_bytes(32))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    export(args.source_dir, args.output_dir, args.key_file.read_bytes())


if __name__ == "__main__":
    main()
