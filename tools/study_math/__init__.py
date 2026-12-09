"""Embed presentation MathML and the shared renderer in each offline study page."""

import json
from pathlib import Path
import re
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
MARKUP = re.compile(
    r'\x60[^\x60\n]*\x60'
    r'|\\\((?P<inline>.+?)\\\)|\\\[(?P<block>.+?)\\\]'
    r'|(?<!\\)\$\$(?P<dollars_block>.+?)(?<!\\)\$\$'
    r'|(?<![\\$])\$(?![\s$])(?P<dollars_inline>[^$\n]+?)(?<![\\\s])\$(?!\d)',
    re.S,
)
MATHML = "{http://www.w3.org/1998/Math/MathML}"
SAFE_TAGS = {
    "math", "mrow", "mi", "mo", "mn", "mtext", "mspace", "mfrac", "msqrt", "mroot",
    "msub", "msup", "msubsup", "mover", "munder", "munderover", "mtable", "mtr", "mtd",
    "mstyle", "mpadded", "mphantom", "menclose",
}
SAFE_ELEMENTS = {MATHML + name for name in SAFE_TAGS}


def study_strings(value):
    if isinstance(value, dict):
        for key, entry in value.items():
            if key != "code":
                yield from study_strings(entry)
    elif isinstance(value, (list, tuple)):
        for entry in value:
            yield from study_strings(entry)
    elif isinstance(value, str):
        yield value


def mathml(tex, display):
    from latex2mathml.converter import convert

    output = convert(tex, display=display)
    root = ElementTree.fromstring(output)
    if any(
        node.tag not in SAFE_ELEMENTS
        or any(key.startswith("on") or key in {"href", "src", "style"} or "}" in key for key in node.attrib)
        for node in root.iter()
    ):
        raise ValueError(f"Unsupported MathML for {tex!r}")
    return output


def embed_study_math(template, data):
    content = "\n".join(study_strings(data))
    expressions = {}
    for row in (HERE / "expressions.tsv").read_text(encoding="utf-8").splitlines():
        literal, tex = row.split("\t", 1)
        if literal in content:
            expressions[literal] = (tex, "inline")
    for match in MARKUP.finditer(content):
        if match.lastgroup:
            display = "block" if match.lastgroup in {"block", "dollars_block"} else "inline"
            expressions[match[0]] = (match[match.lastgroup], display)
    formulas = {literal: mathml(tex, display) for literal, (tex, display) in expressions.items()}
    encoded = json.dumps(formulas, ensure_ascii=False).replace("<", "\\u003c")
    script = (HERE / "render.js").read_text(encoding="utf-8")
    return template.replace("@@STUDY_TEXT@@", script.replace("@@FORMULAS@@", encoded))
