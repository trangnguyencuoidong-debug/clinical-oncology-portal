#!/usr/bin/env python3
"""
Dual-language MkDocs build & strict verification pipeline for
Clinical Oncology & Precision Medicine Portal (EN at / and VI at /vi/).

Steps:
1. Mirror docs/shared/{stylesheets,javascripts,assets} into docs/en/ and docs/vi/.
2. Run `python -m mkdocs build --strict -f mkdocs.yml`   -> site/
3. Run `python -m mkdocs build --strict -f mkdocs.vi.yml` -> site/vi/
4. Generate site/robots.txt and site/.nojekyll.
5. Verify 100% of EN & VI pages listed in published_manifest.json (plus Home & shared assets).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DOCS_SHARED = ROOT / "docs" / "shared"
DOCS_EN = ROOT / "docs" / "en"
DOCS_VI = ROOT / "docs" / "vi"
SITE_DIR = ROOT / "site"
MANIFEST_PATH = ROOT / "published_manifest.json"

SHARED_SUBDIRS = ("stylesheets", "javascripts", "assets")

REQUIRED_STATIC_FILES = [
    "stylesheets/extra.css",
    "javascripts/lang-switcher.js",
    "javascripts/study-progress.js",
    "assets/images/logo-oncology-portal.jpg",
    "assets/images/hero-oncology-portal.jpg",
]


def load_expected_chapters() -> list[str]:
    if not MANIFEST_PATH.is_file():
        return []
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    chapters = manifest.get("published_chapters", [])
    return [str(ch["path"]).strip("/") for ch in chapters if ch.get("path")]


def mirror_shared_assets() -> None:
    print("[1/5] Mirroring docs/shared/{stylesheets,javascripts,assets} -> docs/en & docs/vi ...")
    for subdir in SHARED_SUBDIRS:
        src = DOCS_SHARED / subdir
        if not src.exists():
            raise FileNotFoundError(f"Missing shared source directory: {src}")
        for target_root in (DOCS_EN, DOCS_VI):
            dst = target_root / subdir
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst)
    print("      Shared assets mirrored cleanly.")


def run_mkdocs_build(config_name: str, step_label: str) -> None:
    print(f"{step_label} Running mkdocs build --strict -f {config_name} ...")
    cmd = [sys.executable, "-m", "mkdocs", "build", "--strict", "-f", str(ROOT / config_name)]
    env = os.environ.copy()
    env["NO_MKDOCS_2_WARNING"] = "1"
    result = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout.strip())
    if result.stderr:
        print(result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(f"mkdocs build --strict failed for {config_name} (exit {result.returncode})")


def write_deployment_markers() -> None:
    print("[4/5] Writing site/robots.txt and site/.nojekyll ...")
    (SITE_DIR / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    (SITE_DIR / ".nojekyll").write_text("", encoding="utf-8")


def verify_output() -> None:
    expected_chapters = load_expected_chapters()
    en_pages = 1 + len(expected_chapters)
    vi_pages = 1 + len(expected_chapters)
    print(
        f"[5/5] Verifying {en_pages} EN page(s), {vi_pages} VI page(s), shared static assets, robots.txt & .nojekyll ..."
    )
    missing: list[str] = []

    for lang_label, base in (("EN", SITE_DIR), ("VI", SITE_DIR / "vi")):
        # Home page
        home_html = base / "index.html"
        if not home_html.is_file():
            missing.append(f"[{lang_label}] {home_html.relative_to(ROOT)}")

        # Published disease chapters from manifest
        for chapter_path in expected_chapters:
            chapter_html = base / chapter_path / "index.html"
            if not chapter_html.is_file():
                missing.append(f"[{lang_label}] {chapter_html.relative_to(ROOT)}")

        # Required CSS, JS, and visual assets
        for rel_asset in REQUIRED_STATIC_FILES:
            asset_path = base / rel_asset
            if not asset_path.is_file():
                missing.append(f"[{lang_label}] {asset_path.relative_to(ROOT)}")

    for marker in ("robots.txt", ".nojekyll"):
        if not (SITE_DIR / marker).is_file():
            missing.append(f"site/{marker}")

    if missing:
        print("VERIFICATION FAILED — Missing output files:")
        for item in missing:
            print(f"  - {item}")
        sys.exit(1)

    print(
        f"VERIFICATION PASSED: {en_pages} EN page(s) + {vi_pages} VI page(s) + "
        f"{len(REQUIRED_STATIC_FILES) * 2} shared assets + robots.txt + .nojekyll verified."
    )


def main() -> None:
    mirror_shared_assets()
    run_mkdocs_build("mkdocs.yml", "[2/5]")
    run_mkdocs_build("mkdocs.vi.yml", "[3/5]")
    write_deployment_markers()
    verify_output()


if __name__ == "__main__":
    main()
