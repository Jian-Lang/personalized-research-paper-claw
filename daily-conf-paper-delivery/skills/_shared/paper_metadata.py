"""Display metadata for daily papers, independent of source and cursor IDs."""

from __future__ import annotations

import re


CONFERENCE_DISPLAY_NAMES = {
    "ACL": "ACL",
    "CVPR": "CVPR",
    "ECCV": "ECCV",
    "EMNLP": "EMNLP",
    "ICLR": "ICLR",
    "ICML": "ICML",
    "NEURIPS": "NeurIPS",
}


def conference_display_name(conference: str) -> str:
    name = str(conference or "").strip()
    return CONFERENCE_DISPLAY_NAMES.get(name.upper(), name)


def is_findings(paper: dict) -> bool:
    if re.search(r"\bfindings?\b", str(paper.get("status", "")), re.IGNORECASE):
        return True
    # Older cached entries may lack status; Anthology URLs identify the track.
    return any(
        re.search(
            r"https?://aclanthology\.org/\d{4}\.findings-[a-z]+\.",
            str(paper.get(field, "")),
            re.IGNORECASE,
        )
        for field in ("url", "paper_url", "pdf")
    ) or bool(re.search(r"\bFindings\b", str(paper.get("venue", "")), re.IGNORECASE))


def normalize_display_metadata(paper: dict) -> dict:
    normalized = dict(paper)
    conference = paper.get("conference", "")
    if conference:
        display = conference_display_name(conference)
        year = paper.get("year")
        if not year:
            match = re.search(r"\b\d{4}\b", str(paper.get("venue", "")))
            year = match.group() if match else ""
        venue = f"{display} {year}" if year else display
        if is_findings(paper):
            venue += " Findings"
        normalized["conference_display"] = display
        normalized["venue"] = venue
    normalized.setdefault("affiliations_zh", "")
    normalized.setdefault("affiliations_en", "")
    return normalized
