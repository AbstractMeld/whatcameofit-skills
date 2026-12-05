#!/usr/bin/env python3
"""Deterministic watchlist event diffing for What came of it? research delta briefs.

Compares two JSON snapshots of MCP `list_news` event payloads (prior vs current),
filters by an optional `--since YYYY-MM-DD` cutoff, deduplicates across watched
subjects by `event_id` (falling back to a stable tuple), separates `trial`,
`paper`, and `news` streams, and emits either Markdown or JSON.

Zero third-party dependencies (Python 3.10+ standard library only).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any


STREAM_ORDER = ("trial", "paper", "news")


@dataclass
class DiffEvent:
    event_key: str
    kind: str
    event_date: str
    title: str
    subjects: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


def _validate_iso_date(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Expected YYYY-MM-DD date, got {value!r}") from exc
    return value


def _extract_events(payload: Any) -> tuple[list[str], list[tuple[str, dict[str, Any]]]]:
    """Accepts:
    1. {"data": ...} (REST /v1/ envelope, unwrapped recursively)
    2. {"subjects": [{"label": "...", "events"|"latest": [...]}]}
    3. {"subject": {"name": "..."}, "latest"|"events": [...]} (direct MCP list_news payload)
    4. [{"event_id": ..., ...}, ...] (bare list of events)
    """
    subject_labels: list[str] = []
    rows: list[tuple[str, dict[str, Any]]] = []

    if isinstance(payload, dict) and isinstance(payload.get("data"), (dict, list)):
        return _extract_events(payload["data"])

    if isinstance(payload, list):
        label = "watchlist"
        subject_labels.append(label)
        for ev in payload:
            if isinstance(ev, dict):
                rows.append((label, ev))
        return subject_labels, rows

    if not isinstance(payload, dict):
        raise ValueError("Snapshot JSON must be an object or array of events")

    if "subjects" in payload and isinstance(payload["subjects"], list):
        for entry in payload["subjects"]:
            if not isinstance(entry, dict):
                continue
            label = str(
                entry.get("label")
                or entry.get("name")
                or (entry.get("subject") or {}).get("name")
                or entry.get("id")
                or "unnamed"
            )
            subject_labels.append(label)
            items = entry.get("latest") if isinstance(entry.get("latest"), list) else entry.get("events")
            for ev in items or []:
                if isinstance(ev, dict):
                    rows.append((label, ev))
        return subject_labels, rows

    items = payload.get("latest") if isinstance(payload.get("latest"), list) else payload.get("events")
    if isinstance(items, list):
        subj = payload.get("subject")
        if isinstance(subj, dict):
            label = str(subj.get("name") or subj.get("id") or "subject")
        else:
            label = str(payload.get("label") or "subject")
        subject_labels.append(label)
        for ev in items:
            if isinstance(ev, dict):
                rows.append((label, ev))
        return subject_labels, rows

    raise ValueError(
        "Unrecognized snapshot structure: expected 'subjects', 'latest', 'events', or a list"
    )


def _event_key(ev: dict[str, Any]) -> str:
    event_id = ev.get("event_id")
    if event_id is not None and str(event_id).strip():
        return str(event_id).strip()
    kind = str(ev.get("kind") or "unknown")
    ev_date = str(ev.get("date") or "")
    ident = str(
        ev.get("nct_id")
        or ev.get("pmid")
        or ev.get("url")
        or ev.get("title")
        or ev.get("headline")
        or ""
    )
    event_verb = str(ev.get("event") or "")
    return f"{kind}:{ev_date}:{event_verb}:{ident}"


def _event_title(ev: dict[str, Any]) -> str:
    return str(
        ev.get("title")
        or ev.get("headline")
        or ev.get("nct_id")
        or ev.get("pmid")
        or "(untitled event)"
    ).strip()


def compute_diff(
    previous_payload: Any,
    current_payload: Any,
    *,
    since: str | None = None,
) -> dict[str, Any]:
    cutoff = _validate_iso_date(since)
    _, prev_rows = _extract_events(previous_payload)
    curr_subjects, curr_rows = _extract_events(current_payload)

    seen_previous = {_event_key(ev) for _, ev in prev_rows}

    deduped: dict[str, DiffEvent] = {}
    subjects_with_new: set[str] = set()

    for label, ev in curr_rows:
        key = _event_key(ev)
        if key in seen_previous:
            continue
        ev_date = str(ev.get("date") or "")
        if cutoff is not None and ev_date and ev_date < cutoff:
            continue
        subjects_with_new.add(label)
        if key in deduped:
            if label not in deduped[key].subjects:
                deduped[key].subjects.append(label)
            continue
        kind = str(ev.get("kind") or "other").lower()
        deduped[key] = DiffEvent(
            event_key=key,
            kind=kind,
            event_date=ev_date,
            title=_event_title(ev),
            subjects=[label],
            raw=ev,
        )

    grouped: dict[str, list[DiffEvent]] = defaultdict(list)
    for item in deduped.values():
        grouped[item.kind].append(item)

    for bucket in grouped.values():
        bucket.sort(key=lambda item: (item.event_date, item.event_key), reverse=True)

    quiet_subjects = [s for s in dict.fromkeys(curr_subjects) if s not in subjects_with_new]
    counts = {stream: len(grouped.get(stream, [])) for stream in STREAM_ORDER}
    extra_kinds = sorted(k for k in grouped if k not in STREAM_ORDER)
    for kind in extra_kinds:
        counts[kind] = len(grouped[kind])

    return {
        "since": cutoff,
        "subjects_checked": list(dict.fromkeys(curr_subjects)),
        "quiet_subjects": quiet_subjects,
        "counts": counts,
        "total_new": sum(counts.values()),
        "streams": {
            kind: [
                {
                    "event_key": item.event_key,
                    "date": item.event_date,
                    "kind": item.kind,
                    "title": item.title,
                    "subjects": item.subjects,
                    "raw": item.raw,
                }
                for item in grouped.get(kind, [])
            ]
            for kind in (*STREAM_ORDER, *extra_kinds)
        },
    }


def render_markdown(diff: dict[str, Any]) -> str:
    lines: list[str] = []
    since_label = diff["since"] or "snapshot baseline"
    counts = diff["counts"]
    lines.append(f"# Research Delta Brief (since {since_label})")
    lines.append("")
    lines.append(
        f"- **Watched subjects:** {len(diff['subjects_checked'])} "
        f"({', '.join(diff['subjects_checked']) or 'none'})"
    )
    lines.append(
        f"- **New events:** {diff['total_new']} total "
        f"(trials: {counts.get('trial', 0)}, "
        f"papers: {counts.get('paper', 0)}, "
        f"news: {counts.get('news', 0)})"
    )
    lines.append("")

    lines.append("## Trial registry milestones")
    trials = diff["streams"].get("trial", [])
    if not trials:
        lines.append("No new trial milestones recorded in this window.")
    else:
        lines.append("| Date | Event | NCT ID | Title | Subjects |")
        lines.append("| --- | --- | --- | --- | --- |")
        for item in trials:
            raw = item["raw"]
            nct = str(raw.get("nct_id") or "—")
            ev_name = str(raw.get("event") or "update")
            title = item["title"].replace("|", "\\|")
            subj = ", ".join(item["subjects"])
            lines.append(f"| {item['date'] or '—'} | {ev_name} | {nct} | {title} | {subj} |")
    lines.append("")

    lines.append("## Peer-reviewed papers")
    papers = diff["streams"].get("paper", [])
    if not papers:
        lines.append("No new peer-reviewed papers recorded in this window.")
    else:
        for item in papers:
            raw = item["raw"]
            pmid = raw.get("pmid")
            journal = raw.get("journal") or "Journal unstated"
            retracted = " **[RETRACTED]**" if raw.get("is_retracted") else ""
            pmid_part = f" (PMID {pmid})" if pmid else ""
            subj = ", ".join(item["subjects"])
            lines.append(
                f"- **{item['date'] or '—'}**{retracted} — {item['title']}{pmid_part} "
                f"— *{journal}* [{subj}]"
            )
    lines.append("")

    lines.append("## Matched news headlines (separate from clinical results)")
    news = diff["streams"].get("news", [])
    if not news:
        lines.append("No new matched news headlines recorded in this window.")
    else:
        for item in news:
            raw = item["raw"]
            outlet = raw.get("outletName") or raw.get("outlet") or "Outlet unstated"
            url = raw.get("url")
            headline = f"[{item['title']}]({url})" if url else item["title"]
            subj = ", ".join(item["subjects"])
            lines.append(f"- **{item['date'] or '—'}** ({outlet}) — {headline} [{subj}]")
    lines.append("")

    lines.append("## Quiet subjects")
    if diff["quiet_subjects"]:
        lines.append(
            "No new dated events recorded in this window for: "
            + ", ".join(diff["quiet_subjects"])
            + "."
        )
    else:
        lines.append("Every watched subject had at least one new dated event in this window.")

    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compute deterministic What came of it? watchlist deltas."
    )
    parser.add_argument("--previous", required=True, type=Path, help="Prior snapshot JSON path")
    parser.add_argument("--current", required=True, type=Path, help="Current snapshot JSON path")
    parser.add_argument("--since", default=None, help="Optional inclusive YYYY-MM-DD cutoff")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format (default: markdown)",
    )
    args = parser.parse_args(argv)

    previous_payload = json.loads(args.previous.read_text(encoding="utf-8"))
    current_payload = json.loads(args.current.read_text(encoding="utf-8"))
    diff = compute_diff(previous_payload, current_payload, since=args.since)

    if args.format == "json":
        sys.stdout.write(json.dumps(diff, indent=2) + "\n")
    else:
        sys.stdout.write(render_markdown(diff))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
