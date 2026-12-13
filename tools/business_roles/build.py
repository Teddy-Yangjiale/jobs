"""Build a standalone reference for B-category roles from the published records."""
from pathlib import Path
import json
import re
import sys
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.site_ui import inject_shared_ui


def build():
    data = json.loads((HERE / "roles.json").read_text(encoding="utf-8"))
    roles = data["roles"]
    if len({role["id"] for role in roles}) != len(roles):
        raise ValueError("Duplicate role id")
    for role in roles:
        if not re.fullmatch(r"[a-z0-9-]+", role["id"]):
            raise ValueError(f"Invalid role id: {role['id']}")
        if not role["jobs"] or not role["interviews"] or not role["project"]["questions"]:
            raise ValueError(f"Incomplete role: {role['id']}")
        for job in role["jobs"]:
            for source in job["sources"]:
                if urlparse(source["url"]).scheme != "https":
                    raise ValueError(f"Invalid job URL: {source['url']}")
    encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    if re.search(r"xsec_token=|data:image/|xiaohongshu\.com/(?:explore|discovery|user/profile)|nowcoder\.com/(?:feed|discuss)", encoded, re.I):
        raise ValueError("Private interview mapping found in public records")
    template = inject_shared_ui((HERE / "site.html").read_text(encoding="utf-8"), active="business")
    html = template.replace("@@DATA@@", encoded)
    report = ROOT / "reports" / "business-roles.html"
    report.write_text(html, encoding="utf-8", newline="\n")
    print(f"{len(roles)} roles written to {report}")


if __name__ == "__main__":
    build()
