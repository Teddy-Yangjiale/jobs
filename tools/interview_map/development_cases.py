"""Select sourced engineering examples and individually written explanations."""

import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
QUESTION_STATES = {"direct", "paraphrase", "followup", "practice"}


def load_cases():
    raw = json.loads((BASE / "development-cases.json").read_text(encoding="utf-8"))
    return {
        key: (case, re.compile(case["match"], re.I | re.ASCII), re.compile(case.get("topic_match", ""), re.I))
        for key, case in raw.items()
    }


def load_expanded_answers():
    content = (BASE / "expanded-answers.txt").read_text(encoding="utf-8")
    entries = []
    for block in re.split(r"^## ", content, flags=re.M)[1:]:
        prefix, explanation = block.strip().split("\n", 1)
        entries.append((prefix, explanation.strip()))
    return entries


def select_case(question, role, primary_topic, cases):
    if question.get("auditState", "direct") not in QUESTION_STATES:
        return ""
    text = question["text"]
    applicable = [
        (key, case, matcher, topic_match)
        for key, (case, matcher, topic_match) in cases.items()
        if role in case["roles"]
    ]
    for key, case, matcher, _ in applicable:
        if matcher.search(text):
            return key
    return next((key for key, case, _, topic_match in applicable
                 if primary_topic in case["topics"] and topic_match.search(text)), "")


def public_case(case):
    return {field: case[field] for field in ("title", "implementation", "verification", "followup", "source")}
