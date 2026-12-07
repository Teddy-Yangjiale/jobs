"""Build the offline interview map from the published question snapshot."""

import argparse
import json
from pathlib import Path

from study_answers import study_data

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SNAPSHOT = HERE / "interviews.json"
REPORT = ROOT / "reports" / "interview-map.html"

ARTICLE_FIELDS = (
    "id", "role", "company", "date", "dateLabel", "displayDate", "interviewDate",
    "title", "stage", "position", "scope", "level", "summary", "source",
    "platform", "discovery", "author", "profile", "evidence", "find", "references",
)
QUESTION_FIELDS = ("text", "round", "lane", "followup")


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
        "articles": articles,
        "profiles": {
            key: keep_fields(value, ("name", "url"))
            for key, value in data["profiles"].items()
        },
        "focus": keep_fields(data.get("focus", {}), ("description",)),
    }


def build_map(data, output=REPORT):
    study = study_data(public_snapshot(data))
    embedded = json.dumps(study, ensure_ascii=False, separators=(",", ":"))
    embedded = embedded.replace("<", "\\u003c")
    template = (HERE / "study.html").read_text(encoding="utf-8")
    output.write_text(template.replace("@@DATA@@", embedded), encoding="utf-8", newline="\n")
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
