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


def _as_conversations(data, where: str) -> list:
    """Accept a list of conversations, or an object holding one under
    "conversations". Anything else (e.g. an export manifest) is refused."""
    if isinstance(data, dict) and isinstance(data.get("conversations"), list):
        data = data["conversations"]
    if isinstance(data, list) and all(isinstance(c, dict) for c in data):
        if not data or any("chat_messages" in c or "uuid" in c for c in data):
            return data
    raise SystemExit(
        f"{where} does not look like a conversations file (it may be an export "
        "manifest or a list of other files). Point to conversations.json, the "
        "export .zip, or the folder the export was unpacked into.")


def load_conversations(path: Path) -> list:
    """Read conversations from conversations.json, an export .zip, or a folder.
    Zips and folders may hold several conversations*.json files (e.g. one per
    member in an organization export); all are read."""
    if path.is_dir():
        files = sorted(path.rglob("conversations*.json"))
        if not files:
            raise SystemExit(f"No conversations*.json under {path}")
        return [c for f in files
                for c in _as_conversations(json.loads(f.read_text(encoding="utf-8")), str(f))]
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as z:
            names = sorted(n for n in z.namelist()
                           if Path(n).name.startswith("conversations") and n.endswith(".json"))
            if not names:
                raise SystemExit(f"No conversations*.json inside {path.name}")
            return [c for n in names
                    for c in _as_conversations(json.loads(z.read(n).decode("utf-8")), n)]
    return _as_conversations(json.loads(path.read_text(encoding="utf-8")), path.name)


def _strings(value, path=""):
    """Yield (path, text) for every string inside a tool input, depth first."""
    if isinstance(value, str):
        if value.strip():
            yield path, value
    elif isinstance(value, dict):
        for k, v in value.items():
            yield from _strings(v, f"{path}.{k}" if path else str(k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _strings(v, f"{path}[{i}]")


def tool_call_text(name: str, tool_input) -> str:
    """Render what the AI sent to a tool (document bodies, file contents,
    commands, search queries). Strings are written out raw, not as JSON, so a
    paragraph written with a tool keeps its line breaks and can be matched by
    the contribution mapper. Tool *results* are never included here: they are
    other people's text (search hits, fetched pages) or machine output."""
    lines = [f"[tool call: {name}]"]
    for path, text in _strings(tool_input if tool_input is not None else {}):
        lines.append(f"[{path}]\n{text}" if "\n" in text or len(text) > 80 else f"[{path}] {text}")
    return "\n".join(lines)


def message_text(m: dict) -> str:
    parts = []
    for c in m.get("content") or []:
        if c.get("type") == "text" and c.get("text"):
            parts.append(c["text"])
        elif c.get("type") == "tool_use":
            parts.append(tool_call_text(c.get("name", ""), c.get("input")))
    return "\n\n".join(parts) if parts else (m.get("text") or "")


TAGS = ["PATIENT_NAME", "PATIENT_ID", "DATE", "CONTACT", "OTHER_PHI",
        "THIRD_PARTY", "SECRET", "CONFIDENTIAL"]


def literal_tags(text: str) -> dict:
    """Count tags already written in the original text, before masking."""
    return {t: n for t in TAGS if (n := text.count(f"[{t}]"))}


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
        original = message_text(m)
        literal = literal_tags(original)
        text, counts = mask(original)
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        msg = {
            "index": i,
            "role": "user" if m.get("sender") == "human" else "assistant",
            "timestamp": m.get("created_at"),
            "content": text,
            "redactions": counts,
        }
        if literal:
            msg["literal_tags"] = literal
        messages.append(msg)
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
                       "prompt_version": "extract-0.3", "part": 1, "total_parts": 1},
        "messages": messages,
        "redaction_summary": total,
        "notes": "Extracted from an official Claude data export with automatic masking. Includes the inputs the AI sent to tools; tool results are left out.",
    }


if __name__ == "__main__":
    # Consoles with a legacy code page (e.g. cp949 on Korean Windows) cannot
    # print every character (such as an em dash in a conversation title).
    # Replace what cannot be shown instead of crashing.
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(errors="replace")
        except (AttributeError, ValueError):
            pass
    sys.exit(main())
