#!/usr/bin/env python3
"""Render bilingual affiliations and conference sources from reviewed metadata."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path


_SHARED_DIR = Path(__file__).resolve().parent.parent / "_shared"
if str(_SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(_SHARED_DIR))

from paper_metadata import normalize_display_metadata


def title_key(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", html.unescape(title).lower()).strip()


def affiliation_lines(paper: dict) -> str:
    zh = str(paper.get("affiliations_zh") or "").strip()
    en = str(paper.get("affiliations_en") or "").strip()
    legacy = str(paper.get("affiliations") or "").strip()
    if not zh and not en and legacy in ("", "未知", "Unknown"):
        zh, en = "未知", "Unknown"
    if not zh or not en or ((zh == "未知") != (en == "Unknown")):
        raise ValueError(f"Incomplete bilingual affiliations: {paper['title']}")
    if "\n" in zh or "\n" in en or "\r" in zh or "\r" in en:
        raise ValueError(f"Affiliations must use one line per language: {paper['title']}")
    zh_items = [item.strip() for item in zh.split("；")]
    en_items = [item.strip() for item in en.split("；")]
    if len(zh_items) != len(en_items) or any(not item for item in zh_items + en_items):
        raise ValueError(f"Bilingual affiliation counts differ: {paper['title']}")
    if any((zh_item == "未知") != (en_item == "Unknown") for zh_item, en_item in zip(zh_items, en_items)):
        raise ValueError(f"Unknown affiliation markers differ: {paper['title']}")
    if zh == "未知" and legacy not in ("", "未知", "Unknown"):
        raise ValueError(f"Known affiliations cannot be discarded: {paper['title']}")
    return f"- **机构 / 中文**: {zh}\n- **机构 / English**: {en}\n"


def format_metadata(markdown: str, papers: list[dict]) -> str:
    by_title = {}
    for paper in papers:
        key = title_key(paper["title"])
        if key in by_title:
            raise ValueError(f"Ambiguous paper title: {paper['title']}")
        by_title[key] = normalize_display_metadata(paper)

    parts = re.split(r"(?=^###\s+\d+\.\s+)", markdown, flags=re.MULTILINE)
    matched = 0
    for idx, section in enumerate(parts):
        heading = re.match(r"^###\s+\d+\.\s+(.+?)\s*$", section, flags=re.MULTILINE)
        if not heading:
            continue
        paper = by_title.get(title_key(heading.group(1)))
        if paper is None:
            raise ValueError(f"Paper missing from enriched JSON: {heading.group(1)}")
        affiliations = affiliation_lines(paper)
        old_affiliations = re.findall(
            r"^- \*\*机构(?: / (?:中文|English))?\*\*:\s*([^\n]*)",
            section,
            flags=re.MULTILINE,
        )
        if affiliations.startswith("- **机构 / 中文**: 未知\n") and any(
            value.strip() not in ("", "未知", "Unknown") for value in old_affiliations
        ):
            raise ValueError(f"Known page affiliations must be saved to JSON: {paper['title']}")
        section = re.sub(
            r"^- \*\*机构(?: / (?:中文|English))?\*\*:.*(?:\n|$)",
            "",
            section,
            flags=re.MULTILINE,
        )
        author = re.search(r"^- \*\*作者\*\*:.*\n", section, flags=re.MULTILINE)
        if not author:
            raise ValueError(f"Author line missing: {paper['title']}")
        section = section[:author.end()] + affiliations + section[author.end():]
        if str(paper.get("source", "")).startswith("conference-"):
            source = re.search(r"^- \*\*来源\*\*:.*$", section, flags=re.MULTILINE)
            if not source or not paper.get("venue") or not paper.get("source_rank_display"):
                raise ValueError(f"Conference source metadata missing: {paper['title']}")
            line = f"- **来源**: 🏛 {paper['venue']} 接收列表，第 {paper['source_rank_display']} 篇"
            section = section[:source.start()] + line + section[source.end():]
        parts[idx] = section
        matched += 1
    if not matched:
        raise ValueError("No numbered paper sections found")
    return "".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("daily_md", type=Path)
    parser.add_argument("enriched_json", type=Path)
    args = parser.parse_args(argv)
    try:
        original = args.daily_md.read_text(encoding="utf-8")
        papers = json.loads(args.enriched_json.read_text(encoding="utf-8"))
        updated = format_metadata(original, papers)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"Metadata formatting failed: {exc}", file=sys.stderr)
        return 1
    if updated != original:
        args.daily_md.write_text(updated, encoding="utf-8")
    print("Formatted bilingual affiliations and conference sources.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
