"""Shared UI shell, navigation bar, taxonomy groups, and homepage builder."""

from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]

REPO_URL = "https://github.com/Teddy-Yangjiale/jobs"
RAW_JOBS_REPORT_URL = f"{REPO_URL}/blob/main/reports/2026-09-01_to_2026-12-07-jobs.md"

A_ROLE_GROUPS = (
    ("大模型与算法", ("基础模型", "后训练", "视觉算法")),
    ("Agent 与强化学习", ("Agent 开发", "Agentic RL")),
    ("系统、算力与图形", ("AI Infra", "高性能计算", "图形渲染", "技术美术")),
)

A_ROLE_SUMMARIES = {
    "基础模型": "预训练架构、Scaling、Attention 与长上下文机制",
    "后训练": "SFT、DPO / GRPO 对齐、合成数据与 Reward 评测",
    "视觉算法": "多模态感知、检测分割、生成模型与 3D 视觉",
    "Agent 开发": "工具调用、RAG、记忆规划与多 Agent 编排工程",
    "Agentic RL": "环境交互轨迹、工具使用强化学习与策略优化",
    "AI Infra": "推理引擎、KV Cache、并行训练与显存通信优化",
    "高性能计算": "CUDA / Triton 算子、访存带宽与异构加速",
    "图形渲染": "实时渲染管线、PBR、光追与着色器优化",
    "技术美术": "DCC / 引擎管线工具、材质着色与性能优化",
}

NAV_ITEMS = (
    ("home", "总览首页", "index.html", None),
    ("interviews", "A 类 · 技术面经", "interview-map.html", "a"),
    ("resumes", "A 类 · 简历项目", "resume-projects.html", "a"),
    ("business", "B 类 · 产品与业务", "business-roles.html", "b"),
)


def shared_css() -> str:
    return (HERE / "shared.css").read_text(encoding="utf-8").strip()


def topbar_html(active: str) -> str:
    links = []
    for key, label, href, cat in NAV_ITEMS:
        attrs = [f'href="{href}"']
        if key == active:
            attrs.append('aria-current="page"')
        if cat:
            attrs.append(f'data-cat="{cat}"')
        dot = f'<span class="nav-dot nav-dot-{cat}" aria-hidden="true"></span>' if cat else ""
        links.append(f'<a {" ".join(attrs)}>{dot}<span>{label}</span></a>')
    nav_markup = "".join(links)
    return (
        '<header class="site-bar">'
        '<div class="site-bar-inner">'
        '<a class="site-brand" href="index.html" aria-label="实习准备站首页">'
        '<span class="site-logo" aria-hidden="true">实</span>'
        '<span>实习准备站</span>'
        '</a>'
        f'<nav class="site-nav" aria-label="主导航">{nav_markup}</nav>'
        '<div class="site-bar-meta">'
        f'<a class="repo-link" href="{REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub ↗</a>'
        '</div>'
        '</div>'
        '</header>'
    )


def inject_shared_ui(template: str, *, active: str) -> str:
    groups_json = json.dumps(
        [{"name": name, "roles": list(roles)} for name, roles in A_ROLE_GROUPS],
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    return (
        template
        .replace("@@SHARED_CSS@@", shared_css())
        .replace("@@TOPBAR@@", topbar_html(active))
        .replace("@@A_ROLE_GROUPS@@", groups_json)
        .replace("@@RAW_JOBS_REPORT_URL@@", RAW_JOBS_REPORT_URL)
    )


def extract_resume_dataset(resume_html_path: Path) -> dict:
    html = resume_html_path.read_text(encoding="utf-8")
    match = re.search(
        r'<script\s+type="application/json"\s+id="dataset">(.*?)</script>',
        html,
        re.S,
    )
    if not match:
        raise ValueError(f"Cannot find embedded dataset in {resume_html_path}")
    return json.loads(match.group(1))


def is_main_question(question: dict) -> bool:
    state = question.get("auditState")
    return not state or state in {"direct", "paraphrase", "followup"}


def build_home_data(root: Path = ROOT) -> dict:
    interviews = json.loads(
        (root / "tools" / "interview_map" / "interviews.json").read_text(encoding="utf-8")
    )
    business = json.loads(
        (root / "tools" / "business_roles" / "roles.json").read_text(encoding="utf-8")
    )
    resumes = extract_resume_dataset(root / "reports" / "resume-projects.html")
    openings = json.loads((root / "tools/site_ui/tech-openings.json").read_text(encoding="utf-8"))
    post_ids = {a["id"] for a in interviews["articles"]}
    case_ids = {c["id"] for c in resumes["cases"]}
    seen = set()
    for job in openings["jobs"]:
        key = (job["company"], job["title"])
        if key in seen or not job["roles"] or set(job["roles"]) - set(interviews["roles"]):
            raise ValueError(f"Duplicate or unclassified opening: {key}")
        if job["post"] not in post_ids or job["resume"] not in case_ids:
            raise ValueError(f"Missing preparation material: {key}")
        seen.add(key)

    updates = {
        "interviews": [
            {"id": a["id"], "roles": [a["role"]], "title": a["company"] + " · " + a["stage"],
             "text": a["questions"][0]["text"], "meta": a["dateLabel"]}
            for a in interviews["articles"] if a["id"].startswith("case-wave-")
        ],
        "projects": [
            {"id": c["id"], "roles": c["roles"], "title": c["title"],
             "text": c["summary"], "meta": "、".join(c["projects"][0]["technologies"])}
            for c in resumes["cases"] if c["id"].startswith("image-review-wave-")
        ],
    }
    focus = {
        "interviews": [
            {"id": a["id"], "roles": [a["role"]], "title": a["company"] + " · " + a["stage"],
             "text": a["title"].split(" · ", 1)[-1], "meta": f'{len(a["questions"])} 题 · {a["dateLabel"]}',
             "history": a["level"] == "历史参考", "search": " ".join(q["text"] for q in a["questions"])}
            for a in interviews["articles"] if a["id"].startswith("case-focus-")
        ],
        "projects": [
            {"id": c["id"], "roles": c["roles"], "title": c["title"],
             "text": c["summary"], "meta": "、".join(c["projects"][0]["technologies"])}
            for c in resumes["cases"] if c["id"].startswith("image-review-focus-")
        ],
    }
    a_role_stats = {}
    for role in interviews["roles"]:
        articles = [a for a in interviews["articles"] if a["role"] == role]
        main_qs = sum(
            sum(1 for q in a["questions"] if is_main_question(q))
            for a in articles
        )
        cases = [c for c in resumes["cases"] if role in c["roles"]]
        sims = sum(len(c["simulations"].get(role, [])) for c in cases)
        a_role_stats[role] = {
            "name": role,
            "summary": A_ROLE_SUMMARIES.get(role, ""),
            "posts": len(articles),
            "questions": main_qs,
            "resumes": len(cases),
            "simulations": sims,
        }

    assigned = set()
    a_groups = []
    for idx, (group_name, group_roles) in enumerate(A_ROLE_GROUPS, 1):
        items = [a_role_stats[r] for r in group_roles if r in a_role_stats]
        assigned.update(r for r in group_roles if r in a_role_stats)
        if items:
            a_groups.append({"index": f"{idx:02d}", "name": group_name, "roles": items})
    remaining = [a_role_stats[r] for r in interviews["roles"] if r not in assigned]
    if remaining:
        a_groups.append({"index": f"{len(a_groups) + 1:02d}", "name": "其他技术方向", "roles": remaining})

    b_group_order = []
    b_group_map: dict[str, list[dict]] = {}
    for role in business["roles"]:
        g = role["group"]
        if g not in b_group_map:
            b_group_order.append(g)
            b_group_map[g] = []
        b_group_map[g].append({
            "id": role["id"],
            "name": role["name"],
            "summary": role["summary"],
            "jobs": len(role["jobs"]),
            "interviews": len(role["interviews"]),
            "questions": sum(len(item["questions"]) for item in role["interviews"]),
            "projectQuestions": len(role["project"]["questions"]),
            "projectCount": 1 + len(role.get("resumeProjects", [])),
            "sourceNotes": len(role.get("sourceDigests", [])),
        })
    b_groups = [
        {"index": f"{idx:02d}", "name": name, "roles": b_group_map[name]}
        for idx, name in enumerate(b_group_order, 1)
    ]

    total_a_questions = sum(item["questions"] for item in a_role_stats.values())
    total_projects = sum(len(c["projects"]) for c in resumes["cases"])
    total_sims = sum(
        sum(len(qs) for qs in c["simulations"].values()) for c in resumes["cases"]
    )
    total_b_jobs = sum(len(r["jobs"]) for r in business["roles"])
    total_b_interviews = sum(len(r["interviews"]) for r in business["roles"])
    total_b_questions = sum(
        sum(len(i["questions"]) for i in r["interviews"]) for r in business["roles"]
    )

    return {
        "range": interviews.get("range", ""),
        "openings": openings,
        "updates": updates,
        "focusStudy": focus,
        "businessChecked": business.get("checked", ""),
        "repoUrl": REPO_URL,
        "rawJobsUrl": RAW_JOBS_REPORT_URL,
        "totals": {
            "roles": len(interviews["roles"]) + len(business["roles"]),
            "aRoles": len(interviews["roles"]),
            "bRoles": len(business["roles"]),
            "aPosts": len(interviews["articles"]),
            "aQuestions": total_a_questions,
            "resumes": len(resumes["cases"]),
            "projects": total_projects,
            "simulations": total_sims,
            "bJobs": total_b_jobs,
            "bInterviews": total_b_interviews,
            "bQuestions": total_b_questions,
            "bSourceNotes": sum(len(r.get("sourceDigests", [])) for r in business["roles"]),
            "bProjects": sum(1 + len(r.get("resumeProjects", [])) for r in business["roles"]),
        },
        "aGroups": a_groups,
        "bGroups": b_groups,
    }


def build_home(root: Path = ROOT, output: Path | None = None) -> Path:
    data = build_home_data(root)
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (HERE / "home.html").read_text(encoding="utf-8")
    html = inject_shared_ui(template, active="home").replace("@@DATA@@", encoded)
    target = output or (root / "reports" / "index.html")
    target.write_text(html, encoding="utf-8", newline="\n")
    return target
