#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Auctora CLI: validate, seal and verify AI-conversation records.

Usage:
  python tools/auctora.py validate UPLOAD.json
  python tools/auctora.py seal UPLOAD.json [--ledger DIR] [--objects DIR]
                               [--encrypt-to age1...]
  python tools/auctora.py verify [--ledger DIR] [--objects DIR] [--identity KEY]
  python tools/auctora.py disclose OBJECT_HASH --identity KEY [--messages 1,4]
                               [--objects DIR] [--ledger DIR]

Storage layout (private by default, verifiable disclosure by choice):
  LEDGER/ledger.jsonl, LEDGER/HEAD.txt  hashes and metadata only: safe to publish
  OBJECTS/<hash>.json.age               sealed conversations, encrypted with age
                                        (keep in a private place; default LEDGER/objects)
  LEDGER/disclosed/                     conversations or single messages the author
                                        chose to publish, checked against the hashes
With --encrypt-to, the public ledger keeps only the tool and model of each
conversation; titles and ids stay inside the encrypted object.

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
    """Grade A: captured in the native workspace, or captured in real time AND
    matched against the provider's official export. Grade B: real-time capture
    (hook or connector) not yet matched. Grade C: after-the-fact uploads.
    (Author decision, 2026-12-15.)"""
    if proc["filtered_by"] == "native":
        return "A"
    if proc.get("capture") in ("realtime_hook", "connector"):
        return "A" if proc.get("export_matched") else "B"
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

    # Tag counts declared vs. tags actually present. Tags that were already
    # written in the original text (literal_tags) are not redactions.
    totals = {t: 0 for t in TAGS}
    for m in upload["messages"]:
        literal = m.get("literal_tags", {})
        for t in TAGS:
            found = m["content"].count(f"[{t}]")
            declared = m["redactions"].get(t, 0)
            if found != declared + literal.get(t, 0):
                extra = f" + {literal[t]} literal" if literal.get(t) else ""
                problems.append(f"message {m['index']}: [{t}] appears {found}x "
                                f"but redactions says {declared}{extra}")
            totals[t] += found - literal.get(t, 0)
    for t in TAGS:
        if upload["redaction_summary"].get(t, 0) != totals[t]:
            problems.append(f"redaction_summary: {t} should be {totals[t]}")

    # Leftover identifiers.
    for m in upload["messages"]:
        for name, pat in LEFTOVER_PATTERNS.items():
            if pat.search(m["content"]):
                problems.append(f"message {m['index']}: possible unmasked {name}")
    return problems


def _pyrage():
    try:
        import pyrage
    except ImportError:
        raise SystemExit("Encryption needs pyrage: pip install pyrage")
    return pyrage


def encrypt(data: bytes, recipient: str) -> bytes:
    pyrage = _pyrage()
    try:
        r = pyrage.x25519.Recipient.from_str(recipient.strip())
    except Exception:
        raise SystemExit(f"Not an age public key: {recipient[:12]}...")
    return pyrage.encrypt(data, [r])


def load_identity(path: Path):
    pyrage = _pyrage()
    lines = [l.strip() for l in path.read_text(encoding="utf-8").splitlines()
             if l.strip().startswith("AGE-SECRET-KEY-")]
    if not lines:
        raise SystemExit(f"No AGE-SECRET-KEY line in {path}")
    return [pyrage.x25519.Identity.from_str(l) for l in lines]


def decrypt(data: bytes, identities) -> bytes:
    try:
        return _pyrage().decrypt(data, identities)
    except Exception:
        raise SystemExit("Could not decrypt: wrong key file, or the object is damaged")


def read_object(objects_dir: Path, object_hash: str, identities=None):
    """Return the plaintext bytes of a sealed object, or None if it is not
    available here (missing, or encrypted with no key given)."""
    plain = objects_dir / f"{object_hash}.json"
    if plain.exists():
        return plain.read_bytes()
    enc = objects_dir / f"{object_hash}.json.age"
    if enc.exists() and identities:
        return decrypt(enc.read_bytes(), identities)
    return None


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
    ledger_dir.mkdir(parents=True, exist_ok=True)
    objects = Path(args.objects) if args.objects else ledger_dir / "objects"
    objects.mkdir(parents=True, exist_ok=True)
    raw = src.read_bytes()
    object_hash = sha256(raw)

    entries = read_ledger(ledger_dir)
    if any(e.get("object_hash") == object_hash for e in entries):
        print("Already sealed:", object_hash)
        return 0

    if args.encrypt_to:
        obj_path = objects / f"{object_hash}.json.age"
        if not obj_path.exists():
            obj_path.write_bytes(encrypt(raw, args.encrypt_to))
        source = {k: upload["source"][k] for k in ("tool", "model") if k in upload["source"]}
    else:
        obj_path = objects / f"{object_hash}.json"
        if not obj_path.exists():
            shutil.copyfile(src, obj_path)
        source = upload["source"]
        print("WARNING: stored in plaintext. Do not commit", obj_path,
              "to a public repository; use --encrypt-to.")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    proc = upload["processing"]
    header = append_entry(ledger_dir, entries, {
        "type": "conversation",
        "sealed_at": now,
        "project_id": upload["project_id"],
        "object_hash": object_hash,
        "object_encrypted": bool(args.encrypt_to),
        "source": source,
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
    print(f"Sealed {len(upload['messages'])} messages, grade {header['grade']}"
          + (" (encrypted)" if args.encrypt_to else ""))
    print("Object:", obj_path)
    print("Head:", head)
    print("Next: anchor HEAD.txt, e.g. `ots stamp", ledger_dir / "HEAD.txt", "`")
    return 0


def verify_ledger(ledger_dir: Path, objects_dir: Path = None, identities=None):
    """Recompute the chain, every available object and every disclosed message.
    Returns (ok, problems, head, entry_count, notes). Encrypted objects that are
    not available here (or no key was given) are noted, not counted as problems."""
    entries = read_ledger(ledger_dir)
    if not entries:
        return False, ["Ledger is empty"], None, 0, []
    objects_dir = objects_dir or ledger_dir / "objects"
    disclosed = ledger_dir / "disclosed"
    prev = GENESIS
    problems, notes = [], []
    contents, unopened = {}, 0
    msg_hash = {}
    for e in entries:
        body = {k: v for k, v in e.items() if k != "entry_hash"}
        if e["prev_hash"] != prev or sha256(canonical(body)) != e["entry_hash"]:
            problems.append(f"BROKEN at seq {e['seq']}")
            break
        prev = e["entry_hash"]
        h = e.get("object_hash")
        if e["type"] == "conversation":
            data = read_object(objects_dir, h, identities)
            if data is None:
                data = read_object(disclosed, h)
            if data is None:
                if e.get("object_encrypted"):
                    unopened += 1
                else:
                    problems.append(f"Object missing: {h}")
                continue
            if sha256(data) != h:
                problems.append(f"Object altered: {h}")
                continue
            contents[h] = {m["index"]: m["content"]
                           for m in json.loads(data.decode("utf-8"))["messages"]}
        elif e["type"] == "message":
            msg_hash[(h, e["index"])] = e["content_hash"]
            if h in contents:
                text = contents[h].get(e["index"])
                if text is None or sha256(text.encode("utf-8")) != e["content_hash"]:
                    problems.append(f"Message {e['index']} of {h[:12]} does not match")
    if unopened:
        notes.append(f"{unopened} encrypted conversation(s) not opened here "
                     "(chain and message hashes checked; pass --objects/--identity to check contents)")
    if disclosed.exists():
        n = 0
        for f in sorted(disclosed.glob("*.msg*.json")):
            d = json.loads(f.read_text(encoding="utf-8"))
            want = msg_hash.get((d.get("object_hash"), d.get("index")))
            if want is None or sha256(d.get("content", "").encode("utf-8")) != want:
                problems.append(f"Disclosed message does not match the ledger: {f.name}")
            else:
                n += 1
        if n:
            notes.append(f"{n} disclosed message(s) match the ledger")
    head_file = ledger_dir / "HEAD.txt"
    if head_file.exists() and head_file.read_text(encoding="utf-8").split()[0] != prev:
        problems.append("HEAD.txt does not match the last entry")
    return not problems, problems, prev, len(entries), notes


def cmd_verify(args) -> int:
    ids = load_identity(Path(args.identity)) if args.identity else None
    ok, problems, head, count, notes = verify_ledger(
        Path(args.ledger), Path(args.objects) if args.objects else None, ids)
    if count == 0:
        print("Ledger is empty")
        return 1
    for p in problems:
        print(p)
    for n in notes:
        print("Note:", n)
    print("OK: chain and objects intact" if ok else "FAILED")
    print("Head:", head, f"({count} entries)")
    return 0 if ok else 1


def cmd_disclose(args) -> int:
    """Publish a sealed conversation, or chosen messages of it, in plaintext
    under LEDGER/disclosed/ so that anyone can check them against the ledger.
    Review the text first: disclosure cannot be taken back."""
    ledger_dir = Path(args.ledger)
    objects_dir = Path(args.objects) if args.objects else ledger_dir / "objects"
    ids = load_identity(Path(args.identity)) if args.identity else None
    h = args.object_hash
    if not any(e.get("object_hash") == h and e["type"] == "conversation"
               for e in read_ledger(ledger_dir)):
        print("Not in this ledger:", h)
        return 1
    data = read_object(objects_dir, h, ids)
    if data is None:
        print("Object not available; pass --objects and --identity")
        return 1
    if sha256(data) != h:
        print("Object does not match its hash; refusing to disclose")
        return 1
    out = ledger_dir / "disclosed"
    out.mkdir(parents=True, exist_ok=True)
    upload = json.loads(data.decode("utf-8"))
    if not args.messages:
        (out / f"{h}.json").write_bytes(data)
        print(f"Disclosed the whole conversation: {out / (h + '.json')}")
        return 0
    wanted = {int(x) for x in args.messages.split(",") if x.strip()}
    by_index = {m["index"]: m for m in upload["messages"]}
    missing = wanted - set(by_index)
    if missing:
        print("No such message index:", sorted(missing))
        return 1
    for i in sorted(wanted):
        m = by_index[i]
        rec = {"object_hash": h, "index": i, "role": m["role"],
               "timestamp": m.get("timestamp"), "content": m["content"]}
        (out / f"{h}.msg{i}.json").write_text(
            json.dumps(rec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Disclosed {len(wanted)} message(s) under {out}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("upload")
    s = sub.add_parser("seal")
    s.add_argument("upload")
    s.add_argument("--ledger", default=str(ROOT / "ledger"))
    s.add_argument("--objects", help="where sealed objects go (default LEDGER/objects); "
                   "use a private location")
    s.add_argument("--encrypt-to", help="age public key (age1...); objects are encrypted")
    s.add_argument("--force", action="store_true",
                   help="seal even with warnings (they are recorded)")
    c = sub.add_parser("verify")
    c.add_argument("--ledger", default=str(ROOT / "ledger"))
    c.add_argument("--objects")
    c.add_argument("--identity", help="age secret key file, to check encrypted contents")
    d = sub.add_parser("disclose")
    d.add_argument("object_hash")
    d.add_argument("--ledger", default=str(ROOT / "ledger"))
    d.add_argument("--objects")
    d.add_argument("--identity")
    d.add_argument("--messages", help="comma-separated message indexes; default: whole conversation")
    args = p.parse_args()
    return {"validate": cmd_validate, "seal": cmd_seal, "verify": cmd_verify,
            "disclose": cmd_disclose}[args.cmd](args)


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
