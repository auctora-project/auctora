# SPDX-License-Identifier: Apache-2.0
"""Tests for the Claude export extractor and the Claude Code capture hook."""
import json
import subprocess
import sys
import zipfile

import auctora
import claude_code_capture as cc
import extract_claude_export as ex


def conv(uuid, name, updated, texts):
    return {
        "uuid": uuid, "name": name, "updated_at": updated, "created_at": updated,
        "chat_messages": [
            {"sender": "human" if i % 2 == 0 else "assistant",
             "created_at": f"{updated[:10]}T09:00:0{i}Z",
             "content": [{"type": "text", "text": t}]}
            for i, t in enumerate(texts)
        ],
    }


EXPORT = [
    conv("aaa", "Auctora — session 001", "2026-12-13T10:00:00Z",
         ["Write to me at me@example.com", "Sure."]),
    conv("bbb", "Auctora — session 002", "2026-12-20T10:00:00Z",
         ["Key sk-abcdefghijklmnopqrstuv", "Noted."]),
    conv("ccc", "Unrelated chat", "2026-12-14T10:00:00Z", ["hi", "hello"]),
]


def test_mask_counts():
    text, counts = ex.mask("a@b.co, 010-1234-5678, 900101-1234567, ghp_" + "x" * 32)
    assert counts == {"CONTACT": 2, "PATIENT_ID": 1, "SECRET": 1}
    assert "@" not in text and "ghp_" not in text


def test_build_upload_is_valid():
    upload = ex.build_upload(EXPORT[0], "auctora", "claude-opus-5-5")
    assert auctora.validate(upload) == []
    assert upload["messages"][0]["content"] == "Write to me at [CONTACT]"
    assert upload["redaction_summary"] == {"CONTACT": 1}
    assert auctora.grade_for(upload["processing"]) == "C"


def _run_extract(root, *args):
    return subprocess.run([sys.executable, str(root / "tools" / "extract_claude_export.py"), *args],
                          capture_output=True, encoding="utf-8", errors="replace")


def test_extract_from_zip_single(root, tmp_path):
    z = tmp_path / "export.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("data/conversations.json", json.dumps(EXPORT))
    out = tmp_path / "one.json"
    r = _run_extract(root, str(z), "--conversation", "bbb", "--project", "auctora", "--out", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    upload = json.loads(out.read_text(encoding="utf-8"))
    assert upload["source"]["conversation_id"] == "bbb"
    assert "[SECRET]" in upload["messages"][0]["content"]


def test_extract_batch_by_title_and_date(root, tmp_path):
    src = tmp_path / "conversations.json"
    src.write_text(json.dumps(EXPORT), encoding="utf-8")
    out_dir = tmp_path / "uploads"
    r = _run_extract(root, str(src), "--title-contains", "auctora", "--since", "2026-12-15",
                     "--project", "auctora", "--out-dir", str(out_dir))
    assert r.returncode == 0, r.stdout + r.stderr
    assert sorted(p.name for p in out_dir.iterdir()) == ["bbb.json"]


def test_extract_multiple_needs_out_dir(root, tmp_path):
    src = tmp_path / "conversations.json"
    src.write_text(json.dumps(EXPORT), encoding="utf-8")
    r = _run_extract(root, str(src), "--title-contains", "auctora", "--project", "x",
                     "--out", str(tmp_path / "o.json"))
    assert r.returncode == 1 and "use --out-dir" in r.stdout


def test_capture_transcript(tmp_path):
    records = [
        {"type": "summary", "summary": "ignored"},
        {"type": "user", "timestamp": "2026-12-13T10:00:00Z",
         "message": {"role": "user", "content": "Add tests. My mail is x@y.org"}},
        {"type": "assistant", "timestamp": "2026-12-13T10:00:05Z",
         "message": {"model": "claude-opus-5-5", "content": [
             {"type": "text", "text": "Running pytest."},
             {"type": "tool_use", "name": "Bash", "input": {"command": "pytest"}}]}},
        {"type": "user", "timestamp": "2026-12-13T10:00:09Z",
         "message": {"role": "user", "content": [
             {"type": "tool_result", "content": [{"type": "text", "text": "3 passed"}]}]}},
    ]
    path = tmp_path / "session.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in records) + "\nnot json\n", encoding="utf-8")
    upload = cc.transcript_to_upload(path, "sess-1", "auctora")
    assert [m["role"] for m in upload["messages"]] == ["user", "assistant", "tool"]
    assert upload["source"]["model"] == "claude-opus-5-5"
    assert "[CONTACT]" in upload["messages"][0]["content"]
    assert "[tool call: Bash]" in upload["messages"][1]["content"]
    assert "3 passed" in upload["messages"][2]["content"]
    assert auctora.validate(upload) == []
    assert auctora.grade_for(upload["processing"]) == "B"


def test_record_role():
    assert cc.record_role("assistant", []) == "assistant"
    assert cc.record_role("user", "hello") == "user"
    assert cc.record_role("user", [{"type": "text", "text": "hi"}]) == "user"
    assert cc.record_role("user", [{"type": "tool_result", "content": "ok"}]) == "tool"


def test_manifest_is_refused_clearly(root, tmp_path):
    m = tmp_path / "manifest-123.json"
    m.write_text(json.dumps(["conversations.json", "users.json"]), encoding="utf-8")
    r = _run_extract(root, str(m), "--conversation", "aaa", "--project", "x", "--out", str(tmp_path / "o.json"))
    assert r.returncode == 1 and "does not look like a conversations file" in (r.stdout + r.stderr)


def test_folder_and_multi_file_zip(root, tmp_path):
    folder = tmp_path / "export"
    (folder / "member-a").mkdir(parents=True)
    (folder / "member-a" / "conversations.json").write_text(json.dumps(EXPORT[:1]), encoding="utf-8")
    (folder / "conversations-b.json").write_text(json.dumps({"conversations": EXPORT[1:]}), encoding="utf-8")
    assert {c["uuid"] for c in ex.load_conversations(folder)} == {"aaa", "bbb", "ccc"}
    z = tmp_path / "org.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("a/conversations.json", json.dumps(EXPORT[:2]))
        f.writestr("b/conversations.json", json.dumps(EXPORT[2:]))
        f.writestr("users.json", json.dumps([{"name": "x"}]))
    assert len(ex.load_conversations(z)) == 3


def test_export_links_page(root, tmp_path):
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({"data_files": [
        {"batch_index": 0, "export_url": "https://x.example/a?sig=1&b=2", "category": "light_metadata", "filename": "light_metadata-000.zip"},
        {"batch_index": 5, "export_url": "https://x.example/c?sig=3", "category": "conversations", "filename": "conversations-000.zip"}]}), encoding="utf-8")
    out = tmp_path / "links.html"
    r = subprocess.run([sys.executable, str(root / "tools/export_links.py"), str(m), "--out", str(out), "--no-open"],
                       capture_output=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    page = out.read_text(encoding="utf-8")
    assert page.index("conversations-000.zip") < page.index("light_metadata-000.zip")
    assert "sig=1&amp;b=2" in page


def test_literal_tags_are_not_redactions():
    conv_ = conv("ddd", "Auctora — tags", "2026-12-13T10:00:00Z",
                 ["Replace names with [PATIENT_NAME] tags. Mail me at a@b.co", "OK, [SECRET] too."])
    upload = ex.build_upload(conv_, "auctora", "")
    m1, m2 = upload["messages"]
    assert m1["literal_tags"] == {"PATIENT_NAME": 1} and m1["redactions"] == {"CONTACT": 1}
    assert m2["literal_tags"] == {"SECRET": 1} and m2["redactions"] == {}
    assert upload["redaction_summary"] == {"CONTACT": 1}
    assert auctora.validate(upload) == []
    m1["literal_tags"] = {}          # without the literal count it is flagged
    assert any("[PATIENT_NAME] appears 1x" in p for p in auctora.validate(upload))


def test_cli_survives_legacy_console_encoding(root, tmp_path):
    """Korean Windows consoles use cp949, which has no em dash; output must not crash."""
    import os
    src = tmp_path / "conversations.json"
    src.write_text(json.dumps(EXPORT), encoding="utf-8")
    env = dict(os.environ, PYTHONIOENCODING="cp949")
    r = subprocess.run([sys.executable, str(root / "tools/extract_claude_export.py"), str(src),
                        "--title-contains", "auctora", "--project", "auctora",
                        "--out-dir", str(tmp_path / "out")],
                       capture_output=True, env=env)
    assert r.returncode == 0, r.stderr.decode("cp949", "replace")
    assert len(list((tmp_path / "out").iterdir())) == 2


def test_tool_call_inputs_are_kept_and_results_left_out():
    body = "# Title\n\nFirst paragraph written with a tool.\n\nSecond one, mail a@b.org."
    conv = {"uuid": "c-tools", "name": "Auctora — creative test", "chat_messages": [
        {"sender": "human", "created_at": "2026-12-16T00:00:00Z",
         "content": [{"type": "text", "text": "Write the post."}]},
        {"sender": "assistant", "created_at": "2026-12-16T00:00:05Z", "content": [
            {"type": "text", "text": "Writing it."},
            {"type": "tool_use", "name": "Write",
             "input": {"file_path": "_posts/x.md", "content": body}},
            {"type": "tool_use", "name": "mcp__Claude_Docs__batch",
             "input": {"batch": [{"op": "replace", "markdown": "Doc paragraph."}]}},
            {"type": "tool_result", "content": [{"type": "text", "text": "SEARCH HIT TEXT"}]}]},
    ]}
    upload = ex.build_upload(conv, "auctora", "")
    text = upload["messages"][1]["content"]
    assert "[tool call: Write]" in text
    assert "First paragraph written with a tool.\n\nSecond one" in text  # raw, matchable
    assert "[content]\n# Title" in text
    assert "Doc paragraph." in text and "[batch[0].markdown]" in text
    assert "SEARCH HIT TEXT" not in text
    assert "[CONTACT]" in text and "a@b.org" not in text  # masking still applies
    assert upload["processing"]["prompt_version"] == "extract-0.3"
    assert auctora.validate(upload) == []


def test_capture_keeps_long_tool_inputs_whole():
    long = "\n\n".join(f"Paragraph {i} " + "x" * 200 for i in range(30))
    text = cc.block_text([{"type": "tool_use", "name": "Write", "input": {"content": long}}])
    assert "Paragraph 29" in text and "\\n" not in text
