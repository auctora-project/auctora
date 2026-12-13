#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract ONE conversation from a Claude data export into an Auctora upload.

Run this on your own computer, so the rest of the export never leaves it:

  # one conversation
  python tools/extract_claude_export.py EXPORT.zip --conversation UUID \
      --project my-paper --out my-upload.json
  # monthly batch: every conversation whose title contains a word, since a date
  python tools/extract_claude_export.py EXPORT.zip --title-contains auctora \
      --since 2026-12-01 --project auctora --out-dir uploads/

EXPORT can be the export .zip or its conversations.json. UUID is the id in
the chat's URL (claude.ai/chat/<UUID>). Emails, phone numbers, national ID
numbers and API keys are masked automatically; review the output (and run the
filter prompt for patient or third-party details) before sealing it.
"""
import argparse
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

MASKS = [
    ("SECRET", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})\b")),
    ("CONTACT", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("PATIENT_ID", re.compile(r"(?<!\d)(?:\d{6}-[1-4]\d{6}|\d{3}-\d{2}-\d{4})(?!\d)")),
    ("CONTACT", re.compile(r"(?<!\d)(?:\+?\d{1,3}[ -]?)?(?:\(?\d{2,4}\)?[ -]?)\d{3,4}[ -]\d{4}(?!\d)")),
]


def load_conversations(path: Path) -> list:
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.endswith("conversations.json"))
            return json.loads(z.read(name).decode("utf-8"))
    return json.loads(path.read_text(encoding="utf-8"))


def message_text(m: dict) -> str:
    parts = []
    for c in m.get("content") or []:
        if c.get("type") == "text" and c.get("text"):
            parts.append(c["text"])
        elif c.get("type") == "tool_use":
            parts.append(f"[tool call: {c.get('name', '')}]")
    return "\n\n".join(parts) if parts else (m.get("text") or "")


def mask(text: str):
    counts = {}
    for tag, pat in MASKS:
        text, n = pat.subn(f"[{tag}]", text)
        if n:
            counts[tag] = counts.get(tag, 0) + n
    return text, counts


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("export")
    p.add_argument("--conversation", action="append", default=[],
                   help="conversation UUID (repeatable)")
    p.add_argument("--title-contains", help="select conversations whose title contains this text")
    p.add_argument("--since", help="only conversations updated on/after YYYY-MM-DD")
    p.add_argument("--project", required=True, help="project id, e.g. auctora")
    p.add_argument("--model", default="", help="model used, if known")
    p.add_argument("--out", help="output file (single conversation)")
    p.add_argument("--out-dir", help="output folder (one file per conversation)")
    a = p.parse_args()

    convs = load_conversations(Path(a.export))
    picked = [c for c in convs if c.get("uuid") in a.conversation]
    if a.title_contains:
        picked += [c for c in convs if a.title_contains.lower() in (c.get("name") or "").lower()
                   and c not in picked]
    if a.since:
        picked = [c for c in picked if (c.get("updated_at") or c.get("created_at") or "") >= a.since]
    if not picked:
        print("No matching conversations found.")
        return 1
    if len(picked) > 1 and not a.out_dir:
        print(f"{len(picked)} conversations matched; use --out-dir")
        return 1
    if not (a.out or a.out_dir):
        print("Give --out or --out-dir")
        return 1
    for conv in picked:
        upload = build_upload(conv, a.project, a.model)
        out = Path(a.out) if a.out and len(picked) == 1 else Path(a.out_dir) / f"{conv['uuid']}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(upload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{out}: {len(upload['messages'])} messages, masked {upload['redaction_summary'] or 'nothing'}"
              f"  [{conv.get('name', '')}]")
    print("Review, then validate and seal each file with tools/auctora.py")
    return 0


def build_upload(conv: dict, project: str, model: str) -> dict:
    messages, total = [], {}
    for i, m in enumerate(conv.get("chat_messages", []), start=1):
        text, counts = mask(message_text(m))
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        messages.append({
            "index": i,
            "role": "user" if m.get("sender") == "human" else "assistant",
            "timestamp": m.get("created_at"),
            "content": text,
            "redactions": counts,
        })
    return {
        "schema_version": "0.2",
        "project_id": project,
        "source": {
            "tool": "Claude",
            "model": model,
            "conversation_title": conv.get("name", ""),
            "conversation_id": conv.get("uuid", ""),
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "processing": {"filtered_by": "script", "capture": "export",
                       "prompt_version": "extract-0.2", "part": 1, "total_parts": 1},
        "messages": messages,
        "redaction_summary": total,
        "notes": "Extracted from an official Claude data export with automatic masking.",
    }


if __name__ == "__main__":
    sys.exit(main())
