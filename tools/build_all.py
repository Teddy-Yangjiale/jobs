"""Build all four published study pages and verify privacy and structure."""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.site_ui import build_home  # noqa: E402

PAGES = ("index.html", "interview-map.html", "resume-projects.html", "business-roles.html")
PLACEHOLDER_RE = re.compile(r"@@[A-Z0-9_]+@@")
LEAK_RE = re.compile(
    r"xsec_token=|data:image/|xiaohongshu\.com/(?:explore|discovery|user/profile)|nowcoder\.com/(?:feed|discuss)",
    re.I,
)


def run_step(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def verify_reports(reports_dir: Path) -> None:
    for name in PAGES:
        path = reports_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"Missing generated report: {path}")
        text = path.read_text(encoding="utf-8")
        leftovers = PLACEHOLDER_RE.findall(text)
        if leftovers:
            raise ValueError(f"Unresolved template tokens in {name}: {leftovers[:5]}")
        leak = LEAK_RE.search(text)
        if leak:
            raise ValueError(f"Potential private URL leak in {name}: {leak.group(0)}")
        print(f"OK {name}: {len(text.encode('utf-8')):,} bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--private-resume-dir",
        type=Path,
        default=None,
        help="Path to private .local/resume-library directory for rebuilding resume-projects.html",
    )
    parser.add_argument(
        "--pages-dir",
        type=Path,
        default=None,
        help="Optional gh-pages directory to copy the four built HTML pages into",
    )
    args = parser.parse_args()

    py = sys.executable
    run_step([py, "tools/interview_map/build.py"])

    resume_cmd = [py, "-m", "tools.resume_library.library", "build"]
    if args.private_resume_dir is not None:
        resume_cmd.extend(["--private-dir", str(args.private_resume_dir)])
    run_step(resume_cmd)

    run_step([py, "tools/business_roles/build.py"])

    home_path = build_home(ROOT)
    print(f"Home written to {home_path}")

    reports_dir = ROOT / "reports"
    verify_reports(reports_dir)

    if args.pages_dir is not None:
        args.pages_dir.mkdir(parents=True, exist_ok=True)
        for name in PAGES:
            shutil.copyfile(reports_dir / name, args.pages_dir / name)
        print(f"Synced {len(PAGES)} pages to {args.pages_dir}")


if __name__ == "__main__":
    main()
