#!/usr/bin/env python3
"""Offline schema audit for the BSD match-analysis archive.

Reads only files already committed under data/football/analysis. It makes no
network/API requests and reports which endpoint payload shapes are actually
present before the Streamlit presentation layer is refined.
"""
from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "data" / "football" / "analysis"


def read_gzip(path: Path) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def shape(value: Any, prefix: str = "", depth: int = 0, limit: int = 3) -> list[str]:
    """Return bounded JSON key paths; list elements are sampled, never expanded fully."""
    if depth > limit:
        return []
    found: list[str] = []
    if isinstance(value, dict):
        for key, child in list(value.items())[:80]:
            path = f"{prefix}.{key}" if prefix else str(key)
            found.append(path)
            found.extend(shape(child, path, depth + 1, limit))
    elif isinstance(value, list) and value:
        found.extend(shape(value[0], f"{prefix}[]", depth + 1, limit))
    return found


def audit() -> dict[str, Any]:
    files = sorted((ANALYSIS / "matches").glob("*.json.gz"))
    section_counts: Counter[str] = Counter()
    section_shapes: dict[str, Counter[str]] = {}
    availability_counts: Counter[str] = Counter()
    team_counts: Counter[str] = Counter()
    failures: list[str] = []
    match_count = 0

    for path in files:
        try:
            record = read_gzip(path)
            if not isinstance(record, dict):
                raise ValueError("record is not an object")
            match_count += 1
            sections = record.get("sections", {})
            if not isinstance(sections, dict):
                continue
            availability = sections.get("availability", {})
            avail_data = availability.get("data", {}) if isinstance(availability, dict) else {}
            available = avail_data.get("available", {}) if isinstance(avail_data, dict) else {}
            if isinstance(available, dict):
                for name, enabled in available.items():
                    if enabled:
                        availability_counts[str(name)] += 1
            for name, section in sections.items():
                if not isinstance(section, dict):
                    continue
                section_counts[f"{name}:retrieved"] += bool(section.get("retrieved_at_utc"))
                section_counts[f"{name}:available"] += bool(section.get("available"))
                data = section.get("data")
                if data not in (None, {}, []):
                    counter = section_shapes.setdefault(str(name), Counter())
                    for key_path in shape(data):
                        counter[key_path] += 1
        except Exception as exc:  # corrupt records should be visible in the report
            failures.append(f"{path.name}: {type(exc).__name__}: {exc}")

    team_files = sorted((ANALYSIS / "teams").glob("*.json.gz"))
    team_shapes: dict[str, Counter[str]] = {}
    team_retrieved: Counter[str] = Counter()
    for path in team_files:
        try:
            record = read_gzip(path)
            sections = record.get("sections", {}) if isinstance(record, dict) else {}
            if isinstance(sections, dict):
                for name, section in sections.items():
                    if isinstance(section, dict):
                        if section.get("available"):
                            team_counts[name] += 1
                        if section.get("retrieved_at_utc"):
                            team_retrieved[name] += 1
                        data = section.get("data")
                        if data not in (None, {}, []):
                            counter = team_shapes.setdefault(str(name), Counter())
                            for key_path in shape(data):
                                counter[key_path] += 1
        except Exception as exc:
            failures.append(f"{path.name}: {type(exc).__name__}: {exc}")

    report = {
        "match_files": len(files),
        "valid_match_records": match_count,
        "team_files": len(team_files),
        "availability_flags_true": dict(sorted(availability_counts.items())),
        "section_counts": dict(sorted(section_counts.items())),
        "team_section_available": dict(sorted(team_counts.items())),
        "team_section_retrieved": dict(sorted(team_retrieved.items())),
        "team_payload_key_paths": {
            name: [key for key, _ in counter.most_common(60)]
            for name, counter in sorted(team_shapes.items())
        },
        "payload_key_paths": {
            name: [key for key, _ in counter.most_common(45)]
            for name, counter in sorted(section_shapes.items())
        },
        "corrupt_or_invalid_records": failures,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    audit()
