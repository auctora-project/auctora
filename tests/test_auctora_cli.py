# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/auctora.py: validate, seal, verify."""
import json
import subprocess
import sys

import auctora


def run_cli(root, *args):
    return subprocess.run([sys.executable, str(root / "tools" / "auctora.py"), *args],
                          capture_output=True, encoding="utf-8", errors="replace")


# --- validate -----------------------------------------------------------------

def test_sample_upload_is_valid(sample_upload):
    assert auctora.validate(sample_upload) == []


def test_schema_error_is_reported(sample_upload):
    del sample_upload["source"]
    problems = auctora.validate(sample_upload)
    assert problems and problems[0].startswith("schema:")


def test_tag_count_mismatch(sample_upload):
    sample_upload["messages"][0]["redactions"] = {}
    problems = auctora.validate(sample_upload)
    assert any("[PATIENT_NAME] appears 1x but redactions says 0" in p for p in problems)


def test_summary_mismatch(sample_upload):
    sample_upload["redaction_summary"]["PATIENT_NAME"] = 0
    assert any("redaction_summary: PATIENT_NAME should be 1" in p
               for p in auctora.validate(sample_upload))


def test_index_order(sample_upload):
    sample_upload["messages"][1]["index"] = 1
    assert any("unique and ascending" in p for p in auctora.validate(sample_upload))


def test_part_greater_than_total(sample_upload):
    sample_upload["processing"]["part"] = 2
    assert any("part is greater" in p for p in auctora.validate(sample_upload))


def test_leftover_identifiers(sample_upload):
    sample_upload["messages"][1]["content"] += (
        " Contact jane.doe@example.org or 010-1234-5678, key sk-abcdefghijklmnop1234,"
        " RRN 900101-1234567, SSN 123-45-6789.")
    problems = " ".join(auctora.validate(sample_upload))
    for kind in ("email", "phone", "api_key", "kr_rrn", "us_ssn"):
        assert f"unmasked {kind}" in problems


def test_grades():
    assert auctora.grade_for({"filtered_by": "native"}) == "A"
    assert auctora.grade_for({"filtered_by": "script", "capture": "realtime_hook"}) == "B"
    assert auctora.grade_for({"filtered_by": "user_ai", "capture": "connector"}) == "B"
    assert auctora.grade_for({"filtered_by": "script", "capture": "realtime_hook", "export_matched": True}) == "A"
    assert auctora.grade_for({"filtered_by": "script", "capture": "export", "export_matched": True}) == "C"
    assert auctora.grade_for({"filtered_by": "server_ai"}) == "B"
    assert auctora.grade_for({"filtered_by": "user_ai", "capture": "export"}) == "C"
    assert auctora.grade_for({"filtered_by": "none"}) == "C"


# --- seal / verify ------------------------------------------------------------

def test_seal_and_verify(root, tmp_path, sample_upload, write_json):
    ledger = tmp_path / "ledger"
    src = write_json(sample_upload)
    r = run_cli(root, "seal", str(src), "--ledger", str(ledger))
    assert r.returncode == 0, r.stdout + r.stderr
    assert "grade C" in r.stdout
    lines = (ledger / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 + len(sample_upload["messages"])
    entries = [json.loads(l) for l in lines]
    assert entries[0]["prev_hash"] == auctora.GENESIS
    assert all(e["prev_hash"] == p["entry_hash"] for p, e in zip(entries, entries[1:]))
    assert (ledger / "HEAD.txt").read_text(encoding="utf-8").split()[0] == entries[-1]["entry_hash"]

    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 0 and "OK" in r.stdout


def test_seal_is_idempotent(root, tmp_path, sample_upload, write_json):
    ledger = tmp_path / "ledger"
    src = write_json(sample_upload)
    run_cli(root, "seal", str(src), "--ledger", str(ledger))
    r = run_cli(root, "seal", str(src), "--ledger", str(ledger))
    assert "Already sealed" in r.stdout
    assert len((ledger / "ledger.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_seal_refuses_invalid_unless_forced(root, tmp_path, sample_upload, write_json):
    ledger = tmp_path / "ledger"
    sample_upload["messages"][0]["content"] += " mail me: a@b.co"
    src = write_json(sample_upload)
    r = run_cli(root, "seal", str(src), "--ledger", str(ledger))
    assert r.returncode == 1 and not (ledger / "ledger.jsonl").exists()
    r = run_cli(root, "seal", str(src), "--ledger", str(ledger), "--force")
    assert r.returncode == 0
    header = json.loads((ledger / "ledger.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert any("unmasked email" in w for w in header["validation_warnings"])


def _sealed(root, tmp_path, sample_upload, write_json):
    ledger = tmp_path / "ledger"
    run_cli(root, "seal", str(write_json(sample_upload)), "--ledger", str(ledger))
    return ledger


def test_verify_detects_edited_entry(root, tmp_path, sample_upload, write_json):
    ledger = _sealed(root, tmp_path, sample_upload, write_json)
    path = ledger / "ledger.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    e = json.loads(lines[1])
    e["role"] = "assistant"  # message 1 was sealed as "user"
    lines[1] = json.dumps(e)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 1 and "BROKEN at seq 2" in r.stdout


def test_verify_detects_deleted_entry(root, tmp_path, sample_upload, write_json):
    ledger = _sealed(root, tmp_path, sample_upload, write_json)
    path = ledger / "ledger.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
    assert run_cli(root, "verify", "--ledger", str(ledger)).returncode == 1


def test_verify_detects_altered_object(root, tmp_path, sample_upload, write_json):
    ledger = _sealed(root, tmp_path, sample_upload, write_json)
    obj = next((ledger / "objects").iterdir())
    obj.write_text(obj.read_text(encoding="utf-8").replace("120 workers", "200 workers"), encoding="utf-8")
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 1 and "altered" in r.stdout


def test_verify_detects_stale_head(root, tmp_path, sample_upload, write_json):
    ledger = _sealed(root, tmp_path, sample_upload, write_json)
    (ledger / "HEAD.txt").write_text("f" * 64 + "\n", encoding="utf-8")
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 1 and "HEAD.txt does not match" in r.stdout


def test_verify_empty_ledger(root, tmp_path):
    assert run_cli(root, "verify", "--ledger", str(tmp_path)).returncode == 1
