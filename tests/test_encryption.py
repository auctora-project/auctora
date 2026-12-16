# SPDX-License-Identifier: Apache-2.0
"""Encrypted sealing, separate object storage and selective disclosure."""
import json
import os
import subprocess
import sys

import pytest

import auctora
import contribution_mapper as cm

pyrage = pytest.importorskip("pyrage")


def run_cli(root, *args):
    return subprocess.run([sys.executable, str(root / "tools" / "auctora.py"), *args],
                          capture_output=True, encoding="utf-8", errors="replace")


@pytest.fixture
def key(tmp_path):
    ident = pyrage.x25519.Identity.generate()
    path = tmp_path / "auctora-key.txt"
    path.write_text(f"# created: test\n{ident}\n", encoding="utf-8")
    return path, str(ident.to_public())


@pytest.fixture
def sealed_enc(root, tmp_path, sample_upload, write_json, key):
    keyfile, pub = key
    sample_upload["source"]["conversation_title"] = "Secret title"
    src = write_json(sample_upload)
    ledger, objects = tmp_path / "public" / "ledger", tmp_path / "private" / "objects"
    r = run_cli(root, "seal", str(src), "--ledger", str(ledger), "--objects", str(objects),
                "--encrypt-to", pub)
    assert r.returncode == 0, r.stdout + r.stderr
    return ledger, objects, keyfile, auctora.sha256(src.read_bytes())


def test_encrypted_object_and_minimal_public_metadata(sealed_enc):
    ledger, objects, _, h = sealed_enc
    assert (objects / f"{h}.json.age").exists()
    assert not list(ledger.rglob("*.json"))          # nothing in plaintext on the public side
    assert not (objects / f"{h}.json").exists()
    text = (ledger / "ledger.jsonl").read_text(encoding="utf-8")
    assert "Secret title" not in text and "120 workers" not in text
    header = json.loads(text.splitlines()[0])
    assert header["object_encrypted"] is True
    assert set(header["source"]) <= {"tool", "model"}


def test_verify_without_key_checks_chain(root, sealed_enc):
    ledger, _, _, _ = sealed_enc
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 0, r.stdout
    assert "not opened here" in r.stdout


def test_verify_with_key_checks_contents(root, sealed_enc):
    ledger, objects, keyfile, h = sealed_enc
    r = run_cli(root, "verify", "--ledger", str(ledger), "--objects", str(objects),
                "--identity", str(keyfile))
    assert r.returncode == 0 and "not opened" not in r.stdout
    # replace the object with a different, validly encrypted text
    data = auctora.decrypt((objects / f"{h}.json.age").read_bytes(),
                           auctora.load_identity(keyfile)).replace(b"120 workers", b"200 workers")
    pub = str(auctora.load_identity(keyfile)[0].to_public())
    (objects / f"{h}.json.age").write_bytes(auctora.encrypt(data, pub))
    r = run_cli(root, "verify", "--ledger", str(ledger), "--objects", str(objects),
                "--identity", str(keyfile))
    assert r.returncode == 1 and "altered" in r.stdout


def test_wrong_key_cannot_open(root, sealed_enc, tmp_path):
    ledger, objects, _, _ = sealed_enc
    other = tmp_path / "other.txt"
    other.write_text(str(pyrage.x25519.Identity.generate()) + "\n", encoding="utf-8")
    r = run_cli(root, "verify", "--ledger", str(ledger), "--objects", str(objects),
                "--identity", str(other))
    assert r.returncode != 0 and "Could not decrypt" in (r.stdout + r.stderr)


def test_disclose_selected_messages(root, sealed_enc):
    ledger, objects, keyfile, h = sealed_enc
    r = run_cli(root, "disclose", h, "--ledger", str(ledger), "--objects", str(objects),
                "--identity", str(keyfile), "--messages", "2")
    assert r.returncode == 0, r.stdout + r.stderr
    files = list((ledger / "disclosed").iterdir())
    assert [f.name for f in files] == [f"{h}.msg2.json"]
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 0 and "1 disclosed message(s) match" in r.stdout
    d = json.loads(files[0].read_text(encoding="utf-8"))
    d["content"] += " (edited)"
    files[0].write_text(json.dumps(d), encoding="utf-8")
    r = run_cli(root, "verify", "--ledger", str(ledger))
    assert r.returncode == 1 and "does not match the ledger" in r.stdout


def test_disclose_whole_conversation(root, sealed_enc):
    ledger, objects, keyfile, h = sealed_enc
    r = run_cli(root, "disclose", h, "--ledger", str(ledger), "--objects", str(objects),
                "--identity", str(keyfile))
    assert r.returncode == 0
    r = run_cli(root, "verify", "--ledger", str(ledger))   # public side alone
    assert r.returncode == 0 and "not opened" not in r.stdout


def test_disclose_needs_key(root, sealed_enc):
    ledger, objects, _, h = sealed_enc
    r = run_cli(root, "disclose", h, "--ledger", str(ledger), "--objects", str(objects))
    assert r.returncode == 1


def test_bad_public_key(root, tmp_path, sample_upload, write_json):
    r = run_cli(root, "seal", str(write_json(sample_upload)), "--ledger", str(tmp_path / "l"),
                "--encrypt-to", "age1notakey")
    assert r.returncode != 0 and "Not an age public key" in (r.stdout + r.stderr)


def test_mapper_reads_encrypted_objects(root, tmp_path, key):
    keyfile, pub = key
    ledger, objects = tmp_path / "l", tmp_path / "o"
    r = run_cli(root, "seal", str(root / "examples/mapper/conversation.json"),
                "--ledger", str(ledger), "--objects", str(objects), "--encrypt-to", pub)
    assert r.returncode == 0
    m = cm.build_mapping(root / "examples/mapper/manuscript.md", ledger, "", False,
                         objects, auctora.load_identity(keyfile))
    assert {p["id"]: p["origin"] for p in m["paragraphs"]}["p2"] == "ai_verbatim"
    m = cm.build_mapping(root / "examples/mapper/manuscript.md", ledger, "", False)
    assert all(p["origin"] in ("no_record", "too_short") for p in m["paragraphs"])


def test_capture_hook_refuses_without_encryption(root, tmp_path):
    t = tmp_path / "s.jsonl"
    t.write_text(json.dumps({"type": "user", "timestamp": "2026-12-14T00:00:00Z",
                             "message": {"content": "hello there"}}) + "\n", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if not k.startswith("AUCTORA_")}
    r = subprocess.run([sys.executable, str(root / "tools/claude_code_capture.py"),
                        "--transcript", str(t)], capture_output=True, encoding="utf-8", errors="replace", env=env)
    assert r.returncode == 0 and "nothing sealed" in r.stderr
    env.update(AUCTORA_ENCRYPT_TO="age1x", AUCTORA_OBJECTS=str(root / "ledger" / "objects"))
    r = subprocess.run([sys.executable, str(root / "tools/claude_code_capture.py"),
                        "--transcript", str(t)], capture_output=True, encoding="utf-8", errors="replace", env=env)
    assert "outside this repository" in r.stderr
