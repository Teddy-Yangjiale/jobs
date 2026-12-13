"""Build the offline interview map from the published question snapshot."""

import argparse
import json
from pathlib import Path
import sys

from study_answers import study_data

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from tools.study_math import embed_study_math
from tools.site_ui import inject_shared_ui

SNAPSHOT = HERE / "interviews.json"
REPORT = ROOT / "reports" / "interview-map.html"

ARTICLE_FIELDS = (
    "id", "role", "company", "date", "dateLabel", "displayDate", "interviewDate",
    "title", "stage", "position", "scope", "level", "summary", "source",
    "platform", "discovery", "author", "profile", "evidence", "find", "references",
    "audit",
)
QUESTION_FIELDS = ("text", "round", "lane", "followup", "auditState", "recordId")


def keep_fields(record, fields):
    return {key: record[key] for key in fields if key in record}


def public_snapshot(data):
    articles = []
    for article in data["articles"]:
        public_article = keep_fields(article, ARTICLE_FIELDS)
        public_article["questions"] = [
            keep_fields(question, QUESTION_FIELDS) for question in article["questions"]
        ]
        articles.append(public_article)

    return {
        "range": data["range"],
        "roles": data["roles"],
        "anonymized": data.get("anonymized", False),
        "articles": articles,
        "profiles": {
            key: keep_fields(value, ("name", "url"))
            for key, value in data["profiles"].items()
        },
        "focus": keep_fields(data.get("focus", {}), ("description",)),
    }


def build_map(data, output=REPORT):
    study = study_data(public_snapshot(data))
    for article in study["articles"]:
        if not article.get("audit"):
            continue
        for index, question in enumerate(article["questions"], 1):
            question.setdefault("recordId", index)
        article["questions"] = [
            question for question in article["questions"] if question.get("auditState") != "excluded"
        ]
    embedded = json.dumps(study, ensure_ascii=False, separators=(",", ":"))
    embedded = embedded.replace("<", "\\u003c")
    template = inject_shared_ui((HERE / "study.html").read_text(encoding="utf-8"), active="interviews")
    practice = (HERE / "practice.js").read_text(encoding="utf-8")
    html = embed_study_math(template, study).replace("@@PRACTICE@@", practice).replace("@@DATA@@", embedded)
    output.write_text(html, encoding="utf-8", newline="\n")
    return study


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=SNAPSHOT)
    parser.add_argument("--output", type=Path, default=REPORT)
    args = parser.parse_args()

    data = json.loads(args.input.read_text(encoding="utf-8"))
    study = build_map(data, args.output)
    question_count = sum(len(article["questions"]) for article in study["articles"])
    print(f"{len(study['articles'])} sources, {question_count} questions")


if __name__ == "__main__":
    main()
