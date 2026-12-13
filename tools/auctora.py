#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Auctora CLI: validate, seal and verify AI-conversation records.

Usage:
  python tools/auctora.py validate UPLOAD.json
  python tools/auctora.py seal UPLOAD.json [--ledger DIR]
  python tools/auctora.py verify [--ledger DIR]

The ledger is append-only JSON Lines. Each entry carries the hash of the
previous entry, so changing or removing any earlier entry breaks every
later hash. The current head hash is written to HEAD.txt; anchor that file
with an external timestamp (e.g. `ots stamp HEAD.txt` from OpenTimestamps)
so that even the operator cannot rewrite history unnoticed.

Sealing proves a record was not changed after capture. It does not prove
the record is complete.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "spec" / "upload-v0.2.schema.json"
GENESIS = "0" * 64
TAGS = ["PATIENT_NAME", "PATIENT_ID", "DATE", "CONTACT", "OTHER_PHI",
        "THIRD_PARTY", "SECRET", "CONFIDENTIAL"]
GRADE_BY_FILTER = {"native": "A", "server_ai": "B", "script": "C", "user_ai": "C", "none": "C"}


def grade_for(proc: dict) -> str:
    """Native capture is A; real-time capture (hook or connector) is at least B;
    after-the-fact uploads are C. Export cross-checks can raise B to A later."""
    if proc["filtered_by"] == "native":
        return "A"
    if proc.get("capture") in ("realtime_hook", "connector"):
        return "B"
    return GRADE_BY_FILTER[proc["filtered_by"]]

# Heuristic patterns for identifiers that survived filtering.
LEFTOVER_PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "phone": re.compile(r"(?<!\d)(?:\+?\d{1,3}[ -]?)?(?:\(?\d{2,4}\)?[ -]?)\d{3,4}[ -]\d{4}(?!\d)"),
    "us_ssn": re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)"),
    "kr_rrn": re.compile(r"(?<!\d)\d{6}-[1-4]\d{6}(?!\d)"),
    "api_key": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,})\b"),
}


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate(upload: dict) -> list:
    """Return a list of problems; empty means the upload is acceptable."""
    problems = []
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema is not installed: pip install jsonschema"]
    validator = jsonschema.Draft202012Validator(
        load_json(SCHEMA), format_checker=jsonschema.FormatChecker())
    for err in sorted(validator.iter_errors(upload), key=lambda e: list(e.path)):
        where = "/".join(str(p) for p in err.path) or "(root)"
        problems.append(f"schema: {where}: {err.message}")
    if problems:
        return problems

    indexes = [m["index"] for m in upload["messages"]]
    if indexes != sorted(indexes) or len(set(indexes)) != len(indexes):
        problems.append("messages: index values must be unique and ascending")
    proc = upload["processing"]
    if proc["part"] > proc["total_parts"]:
        problems.append("processing: part is greater than total_parts")

    # Tag counts declared vs. tags actually present.
    totals = {t: 0 for t in TAGS}
    for m in upload["messages"]:
        for t in TAGS:
            found = m["content"].count(f"[{t}]")
            declared = m["redactions"].get(t, 0)
            if found != declared:
                problems.append(f"message {m['index']}: [{t}] appears {found}x "
                                f"but redactions says {declared}")
            totals[t] += found
    for t in TAGS:
        if upload["redaction_summary"].get(t, 0) != totals[t]:
            problems.append(f"redaction_summary: {t} should be {totals[t]}")

    # Leftover identifiers.
    for m in upload["messages"]:
        for name, pat in LEFTOVER_PATTERNS.items():
            if pat.search(m["content"]):
                problems.append(f"message {m['index']}: possible unmasked {name}")
    return problems


def read_ledger(ledger_dir: Path) -> list:
    path = ledger_dir / "ledger.jsonl"
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def append_entry(ledger_dir: Path, entries: list, body: dict) -> dict:
    prev = entries[-1]["entry_hash"] if entries else GENESIS
    entry = {"seq": len(entries) + 1, "prev_hash": prev, **body}
    entry["entry_hash"] = sha256(canonical(entry))
    with (ledger_dir / "ledger.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    entries.append(entry)
    return entry


def cmd_validate(args) -> int:
    problems = validate(load_json(Path(args.upload)))
    if problems:
        print("NOT OK")
        for p in problems:
            print("  -", p)
        return 1
    print("OK: upload is valid and no leftover identifiers were detected")
    return 0


def cmd_seal(args) -> int:
    src = Path(args.upload)
    upload = load_json(src)
    problems = validate(upload)
    if problems and not args.force:
        print("Refusing to seal; fix these or pass --force:")
        for p in problems:
            print("  -", p)
        return 1

    ledger_dir = Path(args.ledger)
    objects = ledger_dir / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    raw = src.read_bytes()
    object_hash = sha256(raw)
    obj_path = objects / f"{object_hash}.json"
    if not obj_path.exists():
        shutil.copyfile(src, obj_path)

    entries = read_ledger(ledger_dir)
    if any(e.get("object_hash") == object_hash for e in entries):
        print("Already sealed:", object_hash)
        return 0

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    proc = upload["processing"]
    header = append_entry(ledger_dir, entries, {
        "type": "conversation",
        "sealed_at": now,
        "project_id": upload["project_id"],
        "object_hash": object_hash,
        "source": upload["source"],
        "processing": proc,
        "grade": grade_for(proc),
        "message_count": len(upload["messages"]),
        "redaction_summary": upload["redaction_summary"],
        "validation_warnings": problems,
    })
    for m in upload["messages"]:
        append_entry(ledger_dir, entries, {
            "type": "message",
            "sealed_at": now,
            "object_hash": object_hash,
            "index": m["index"],
            "role": m["role"],
            "timestamp": m["timestamp"],
            "content_hash": sha256(m["content"].encode("utf-8")),
        })
    head = entries[-1]["entry_hash"]
    (ledger_dir / "HEAD.txt").write_text(
        f"{head}\nseq={entries[-1]['seq']}\nupdated={now}\n", encoding="utf-8")
    print(f"Sealed {len(upload['messages'])} messages, grade {header['grade']}")
    print("Head:", head)
    print("Next: anchor HEAD.txt, e.g. `ots stamp", ledger_dir / "HEAD.txt", "`")
    return 0


def verify_ledger(ledger_dir: Path):
    """Recompute the chain and every stored object.
    Returns (ok, problems, head, entry_count)."""
    entries = read_ledger(ledger_dir)
    if not entries:
        return False, ["Ledger is empty"], None, 0
    prev = GENESIS
    problems = []
    contents = {}
    for e in entries:
        body = {k: v for k, v in e.items() if k != "entry_hash"}
        if e["prev_hash"] != prev or sha256(canonical(body)) != e["entry_hash"]:
            problems.append(f"BROKEN at seq {e['seq']}")
            break
        prev = e["entry_hash"]
        h = e.get("object_hash")
        if e["type"] == "conversation":
            path = ledger_dir / "objects" / f"{h}.json"
            if not path.exists() or sha256(path.read_bytes()) != h:
                problems.append(f"Object missing or altered: {h}")
                continue
            contents[h] = {m["index"]: m["content"]
                           for m in load_json(path)["messages"]}
        elif e["type"] == "message" and h in contents:
            text = contents[h].get(e["index"])
            if text is None or sha256(text.encode("utf-8")) != e["content_hash"]:
                problems.append(f"Message {e['index']} of {h[:12]} does not match")
    head_file = ledger_dir / "HEAD.txt"
    if head_file.exists() and head_file.read_text().split()[0] != prev:
        problems.append("HEAD.txt does not match the last entry")
    return not problems, problems, prev, len(entries)


def cmd_verify(args) -> int:
    ok, problems, head, count = verify_ledger(Path(args.ledger))
    if count == 0:
        print("Ledger is empty")
        return 1
    for p in problems:
        print(p)
    print("OK: chain and objects intact" if ok else "FAILED")
    print("Head:", head, f"({count} entries)")
    return 0 if ok else 1


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("upload")
    s = sub.add_parser("seal")
    s.add_argument("upload")
    s.add_argument("--ledger", default=str(ROOT / "ledger"))
    s.add_argument("--force", action="store_true",
                   help="seal even with warnings (they are recorded)")
    c = sub.add_parser("verify")
    c.add_argument("--ledger", default=str(ROOT / "ledger"))
    args = p.parse_args()
    return {"validate": cmd_validate, "seal": cmd_seal, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
