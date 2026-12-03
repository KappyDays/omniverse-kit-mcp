"""Asset inventory markdown invariants for docs/assets/isaac/assets/*.md.

Format-only checks (no network). The slow URL-validity check lives in
`scripts/diff_asset_inventory.py` (run manually or via /asset-inventory-sync skill).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
# Strict scope: Isaac Sim 6.2 bundle catalog.
ASSETS_DIR = PROJECT_ROOT / "docs" / "assets" / "isaac" / "assets"
INVENTORY_INDEX = PROJECT_ROOT / "docs" / "assets" / "isaac" / "asset_inventory.md"
# Lenient scope: Composer / cross-app sample library (same bucket, looser prefix).
COMPOSER_ASSETS_DIR = PROJECT_ROOT / "docs" / "assets" / "composer"

PREFIX_DECL_RE = re.compile(r"^`(\$\w+)`\s*=\s*`(https?://[^`]+)`", re.MULTILINE)
ROOT_DECL_RE = re.compile(r"^Root:\s*`(\$\w+/[^`]+?)/?`", re.MULTILINE)


def _is_index_file(md: Path) -> bool:
    """README.md is a catalog index — no prefix declarations expected."""
    return md.name.lower() == "readme.md"


@pytest.fixture(scope="module")
def sub_md_files() -> list[Path]:
    """Isaac Sim 6.2 catalog only — used by strict prefix / index tests."""
    return sorted(ASSETS_DIR.glob("*.md"))


@pytest.fixture(scope="module")
def all_sub_md_files() -> list[Path]:
    """Both catalogs — used by bucket-level / generic shape tests."""
    files = sorted(ASSETS_DIR.glob("*.md"))
    if COMPOSER_ASSETS_DIR.is_dir():
        files.extend(
            md for md in sorted(COMPOSER_ASSETS_DIR.glob("*.md"))
            if not _is_index_file(md)
        )
    return files


def test_assets_dir_exists():
    assert ASSETS_DIR.is_dir(), f"missing: {ASSETS_DIR}"


def test_index_exists():
    assert INVENTORY_INDEX.is_file(), f"missing index: {INVENTORY_INDEX}"


def test_each_sub_md_declares_prefix(all_sub_md_files):
    """Every sub-md (both catalogs) must declare at least one $VAR prefix."""
    offenders = []
    for md in all_sub_md_files:
        text = md.read_text(encoding="utf-8")
        prefixes = dict(PREFIX_DECL_RE.findall(text))
        if not prefixes:
            offenders.append(str(md.relative_to(PROJECT_ROOT)))
    assert not offenders, f"sub-md files missing prefix declaration: {offenders}"


def test_all_prefix_urls_in_omniverse_bucket(all_sub_md_files):
    """Bucket-level invariant: every prefix URL must point to an NVIDIA
    Omniverse public bucket. Looser than the Isaac-5.1 strict rule below
    so the composer catalog (ArchVis / DigitalTwin / Vegetation / ...) can
    declare its own $VAR per category without fighting the legacy check.
    """
    offenders = []
    for md in all_sub_md_files:
        text = md.read_text(encoding="utf-8")
        for var, url in PREFIX_DECL_RE.findall(text):
            if (
                "omniverse-content-production" not in url
                and "omniverse-content-staging" not in url
            ):
                offenders.append(
                    f"{md.relative_to(PROJECT_ROOT)}: {var}={url}"
                )
    assert not offenders, (
        f"prefix URL must point to omniverse-content-production/staging: {offenders}"
    )


def test_index_lists_all_sub_md(sub_md_files):
    """Index file must reference every sub-md by filename."""
    index_text = INVENTORY_INDEX.read_text(encoding="utf-8")
    missing = [md.name for md in sub_md_files if md.name not in index_text]
    assert not missing, f"sub-md files not referenced in index: {missing}"


def test_prefix_url_uses_6_2_or_simready(sub_md_files):
    """Prefix URLs must point to Isaac/6.2 or simready_content."""
    offenders = []
    for md in sub_md_files:
        text = md.read_text(encoding="utf-8")
        for var, url in PREFIX_DECL_RE.findall(text):
            if "Isaac/6.2" not in url and "simready_content" not in url:
                offenders.append(f"{md.name}: {var}={url}")
    assert not offenders, (
        f"prefix URL must contain 'Isaac/6.2' or 'simready_content': {offenders}"
    )


def test_no_file_protocol_urls(all_sub_md_files):
    """`file://` URLs are not allowed — USD load fails on file:// for S3 assets."""
    offenders = []
    for md in all_sub_md_files:
        text = md.read_text(encoding="utf-8")
        if "file://" in text:
            offenders.append(str(md.relative_to(PROJECT_ROOT)))
    assert not offenders, f"file:// found (use full HTTPS S3 URL): {offenders}"


def test_root_declaration_uses_known_prefix(all_sub_md_files):
    """Each `Root:` declaration must use a prefix variable declared in the same file."""
    offenders = []
    for md in all_sub_md_files:
        text = md.read_text(encoding="utf-8")
        declared = set(PREFIX_DECL_RE.findall(text))
        declared_vars = {var for var, _ in declared} if declared else set()
        for root_path in ROOT_DECL_RE.findall(text):
            var = root_path.split("/", 1)[0]
            if var not in declared_vars:
                offenders.append(
                    f"{md.relative_to(PROJECT_ROOT)}: Root uses {var} but not declared"
                )
    assert not offenders, str(offenders)


def test_robot_catalog_avoids_known_mistranslated_arm_labels():
    """Guard repeated catalog mistranslations in the robot description column."""
    text = (ASSETS_DIR / "robots.md").read_text(encoding="utf-8")

    assert "industrial cancer" not in text
    assert "education cancer" not in text


def test_url_audit_covers_vendor_relative_robot_with_spaces():
    from scripts.diff_asset_inventory import extract_urls_robots

    urls = {url for _, url in extract_urls_robots(INVENTORY_INDEX.parent / "assets" / "robots.md")}
    assert any(url.endswith("/Robots/Yaskawa/Motoman Next/NEX10/NEX10_C00.usd") for url in urls)
