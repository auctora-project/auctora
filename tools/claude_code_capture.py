#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Seal a Claude Code session into the Auctora ledger automatically.

Claude Code stores each session's transcript as a JSON Lines file on your
computer. Registered as a SessionEnd hook (opt in by copying
.claude/settings.example.json to .claude/settings.local.json), this
script receives the transcript path on stdin when a session ends, converts it
to an Auctora upload with automatic masking, seals it encrypted, and commits
only the public ledger files (ledger.jsonl and HEAD.txt).

Manual use:  python tools/claude_code_capture.py --transcript PATH.jsonl
Environment (required):
  AUCTORA_ENCRYPT_TO  age public key (age1...); conversations are encrypted
  AUCTORA_OBJECTS     private folder for the encrypted objects, outside this
                      repository (e.g. a clone of a private ledger repository)
Optional: AUCTORA_PROJECT (default "auctora"), AUCTORA_AUTOPUSH=1 to push.
Without the two required settings nothing is sealed, so a session is never
written in plaintext into a repository that may be public.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_claude_export import literal_tags, mask  # noqa: E402


def block_text(content) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for c in content or []:
        t = c.get("type")
        if t == "text" and c.get("text"):
            parts.append(c["text"])
        elif t == "tool_use":
            parts.append(f"[tool call: {c.get('name', '')}] "
                         + json.dumps(c.get("input", {}), ensure_ascii=False)[:2000])
        elif t == "tool_result":
            body = c.get("content")
            body = block_text(body) if isinstance(body, list) else str(body or "")
            parts.append("[tool result] " + body[:2000])
    return "\n\n".join(parts)


def record_role(rec_type: str, content) -> str:
    """Claude Code stores tool results as 'user' records. Label them 'tool' so
    that tool output is never counted as a human contribution."""
    if rec_type == "assistant":
        return "assistant"
    if isinstance(content, list) and content and all(
            isinstance(c, dict) and c.get("type") == "tool_result" for c in content):
        return "tool"
    return "user"


def transcript_to_upload(path: Path, session_id: str, project: str) -> dict:
    messages, total, model = [], {}, ""
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if rec.get("type") not in ("user", "assistant"):
            continue
        msg = rec.get("message") or {}
        model = msg.get("model") or model
        text = block_text(msg.get("content"))
        if not text.strip():
            continue
        literal = literal_tags(text)
        text, counts = mask(text)
        for k, v in counts.items():
            total[k] = total.get(k, 0) + v
        entry = {
            "index": len(messages) + 1,
            "role": record_role(rec["type"], msg.get("content")),
            "timestamp": rec.get("timestamp"),
            "content": text,
            "redactions": counts,
        }
        if literal:
            entry["literal_tags"] = literal
        messages.append(entry)
    return {
        "schema_version": "0.2",
        "project_id": project,
        "source": {
            "tool": "Claude Code",
            "model": model,
            "conversation_id": session_id,
            "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        },
        "processing": {"filtered_by": "script", "capture": "realtime_hook",
                       "prompt_version": "cc-capture-0.1", "part": 1, "total_parts": 1},
        "messages": messages,
        "redaction_summary": total,
        "notes": "Captured automatically from the local Claude Code transcript at session end.",
    }


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, encoding="utf-8", errors="replace")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--transcript")
    p.add_argument("--session-id", default="")
    a = p.parse_args()

    if a.transcript:
        transcript, session_id = Path(a.transcript), a.session_id or Path(a.transcript).stem
    else:  # called as a hook: JSON on stdin
        event = json.load(sys.stdin)
        transcript = Path(event.get("transcript_path", ""))
        session_id = event.get("session_id", transcript.stem)
    if not transcript.is_file():
        print("Auctora: no transcript found, nothing sealed", file=sys.stderr)
        return 0  # never block the user's session

    recipient = os.environ.get("AUCTORA_ENCRYPT_TO", "").strip()
    objects = os.environ.get("AUCTORA_OBJECTS", "").strip()
    if not recipient or not objects:
        print("Auctora: set AUCTORA_ENCRYPT_TO and AUCTORA_OBJECTS to seal sessions; "
              "nothing sealed", file=sys.stderr)
        return 0
    objects_dir = Path(objects).expanduser().resolve()
    if ROOT in objects_dir.parents or objects_dir == ROOT:
        print("Auctora: AUCTORA_OBJECTS must be outside this repository; nothing sealed",
              file=sys.stderr)
        return 0

    upload = transcript_to_upload(transcript, session_id, os.environ.get("AUCTORA_PROJECT", "auctora"))
    if not upload["messages"]:
        return 0
    with tempfile.TemporaryDirectory() as tmp:  # plaintext never lands in the repository
        out = Path(tmp) / f"claude-code-{session_id}.json"
        out.write_text(json.dumps(upload, ensure_ascii=False, indent=2), encoding="utf-8")
        seal = run([sys.executable, "tools/auctora.py", "seal", str(out), "--force",
                    "--encrypt-to", recipient, "--objects", str(objects_dir)])
    print(seal.stdout.strip() or seal.stderr.strip(), file=sys.stderr)
    if seal.returncode != 0:
        return 0
    run(["git", "add", "ledger/ledger.jsonl", "ledger/HEAD.txt"])
    commit = run(["git", "commit", "-m", f"Seal Claude Code session {session_id[:8]} (auto)"])
    if commit.returncode == 0 and os.environ.get("AUCTORA_AUTOPUSH") == "1":
        run(["git", "push"])
    return 0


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
