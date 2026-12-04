"""Build the public documentation site and verify its machine-readable files.

Usage:
    python scripts/build_public_docs.py

Requires the docs dependencies (requirements-docs.txt) installed in the active
environment. The app venv is intentionally NOT used for this build so that
documentation dependencies stay separate from application dependencies.

Steps:
1. `mkdocs build --strict` — site/ output, source: docs/public only.
2. Generate sitemap.xml at the site root from mkdocs.yml (site_url + nav),
   using absolute URLs and only allowlisted pages. This MkDocs version ships
   no core sitemap plugin, so the file is produced here deterministically.
3. Copy root llms.txt and llms-full.txt into the site root (the repo-root
   files are the single editable source of each copy).
4. Verify the copies are byte-identical to the repo-root sources.
5. Sanity check that sitemap.xml and robots.txt exist at the site root.

Exit code 0 = OK; non-zero = build or verification failed (CI-safe).
"""
from __future__ import annotations

import filecmp
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
LLMS_FILES = ("llms.txt", "llms-full.txt")


def load_mkdocs_config() -> dict:
    with open(ROOT / "mkdocs.yml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def page_url(site_url: str, page: str) -> str:
    """Absolute URL for a nav page (use_directory_urls: true)."""
    base = site_url.rstrip("/")
    if page == "index.md":
        return f"{base}/"
    return f"{base}/{page[:-3]}/"


def nav_pages(nav: list):
    """Yield page files from a nav list (dict or sequence entries)."""
    for item in nav:
        if isinstance(item, dict):
            yield next(iter(item.values()))
        else:
            yield item[1]


def generate_sitemap(cfg: dict) -> list[str]:
    """Write sitemap.xml from nav; returns the allowlisted absolute URLs."""
    site_url = cfg["site_url"]
    urls = [page_url(site_url, page) for page in nav_pages(cfg["nav"])]

    entries = "\n".join(
        f"  <url>\n    <loc>{url}</loc>\n  </url>" for url in urls
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )
    (SITE / "sitemap.xml").write_text(xml, encoding="utf-8")
    return urls


def main() -> int:
    # 1. Strict build (fails on broken links, missing pages, etc.)
    result = subprocess.run(
        [sys.executable, "-m", "mkdocs", "build", "--strict"],
        cwd=ROOT,
    )
    if result.returncode != 0:
        print("FAIL: mkdocs build --strict failed")
        return 1

    # 2. Sitemap from the allowlist (site_url + nav in mkdocs.yml).
    cfg = load_mkdocs_config()
    urls = generate_sitemap(cfg)

    # 3. Copy llms files into the site root.
    for name in LLMS_FILES:
        src = ROOT / name
        dst = SITE / name
        if not src.is_file():
            print(f"FAIL: missing source file: {src}")
            return 1
        shutil.copyfile(src, dst)

    # 4. Byte-identity check between repo root and site copy.
    for name in LLMS_FILES:
        if not filecmp.cmp(ROOT / name, SITE / name, shallow=False):
            print(f"FAIL: llms copy is not byte-identical: {name}")
            return 1

    # 5. Required files at the site root.
    missing = [p for p in (SITE / "sitemap.xml", SITE / "robots.txt") if not p.is_file()]
    if missing:
        print("FAIL: missing at site root: " + ", ".join(p.name for p in missing))
        return 1

    print(f"OK: built {SITE} — {len(urls)} allowlisted pages in sitemap.xml, "
          "llms copies verified, robots.txt present")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
