"""Load individually authored answers keyed by interview and record number."""

from pathlib import Path
import re


FIELDS = ("why", "implementation", "diagnosis", "verification", "spoken")
BASE = Path(__file__).resolve().parent


def load_post_training_answers():
    answers = {}
    group = None
    for number, line in enumerate((BASE / "post-training-answers.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        heading = re.fullmatch(r"\[([^\]]+)\]", line)
        if heading:
            group = heading[1]
            continue
        parts = [part.strip() for part in line.split("｜")]
        if not group or len(parts) != len(FIELDS) + 2 or not all(parts) or not parts[0].isdigit():
            raise ValueError(f"Invalid post-training answer at line {number}")
        key = group, int(parts[0])
        if key in answers:
            raise ValueError(f"Duplicate post-training answer for {key}")
        answers[key] = {
            "mode": "逐题详解",
            "development": parts[1],
            "walkthrough": dict(zip(FIELDS, parts[2:])),
        }
    return answers


def load_post_training_code():
    snippets = {}
    prefixes = []
    lines = []
    for line in (BASE / "post-training-code.txt").read_text(encoding="utf-8").splitlines():
        heading = re.fullmatch(r"\[([^\]]+)\]", line)
        if heading:
            if lines:
                snippets.update((prefix, "\n".join(lines).strip()) for prefix in prefixes)
                prefixes, lines = [], []
            prefixes.append(heading[1])
        else:
            lines.append(line)
    snippets.update((prefix, "\n".join(lines).strip()) for prefix in prefixes)
    return snippets
