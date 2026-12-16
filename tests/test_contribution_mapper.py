# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/contribution_mapper.py."""
import copy
import json
import subprocess
import sys

import pytest

import auctora
import contribution_mapper as cm


@pytest.fixture
def sealed(root, tmp_path):
    ledger = tmp_path / "ledger"
    r = subprocess.run([sys.executable, str(root / "tools" / "auctora.py"), "seal",
                        str(root / "examples" / "mapper" / "conversation.json"),
                        "--ledger", str(ledger)], capture_output=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    return ledger


@pytest.fixture
def mapping(root, sealed):
    return cm.build_mapping(root / "examples" / "mapper" / "manuscript.md", sealed, "", False)


def test_split_manuscript_sections():
    pars = cm.split_manuscript("# A\n\nfirst para\nwraps\n\n## B\nsecond\n\n\nthird")
    assert [(p["id"], p["section"], p["text"]) for p in pars] == [
        ("p1", "A", "first para wraps"), ("p2", "B", "second"), ("p3", "B", "third")]


def test_tokens_unicode():
    assert cm.tokens("교대근무는 수면에 영향을 준다.") == ["교대근무는", "수면에", "영향을", "준다"]


def test_origins(mapping):
    got = {p["id"]: p["origin"] for p in mapping["paragraphs"]}
    assert got == {"p1": "human_text", "p2": "ai_verbatim", "p3": "no_record",
                   "p4": "ai_revised", "p5": "no_record"}
    assert mapping["project_id"] == "example-paper"
    assert mapping["ledger"]["verified"] is True
    p2 = mapping["paragraphs"][1]
    assert p2["evidence"][0]["message_index"] == 4 and p2["evidence"][0]["entry_hash"]


def test_human_text_wins_over_ai_echo(mapping):
    p1 = mapping["paragraphs"][0]
    assert p1["evidence"][0]["role"] == "user" and p1["evidence"][0]["message_index"] == 1


def test_unrelated_paragraph_with_shared_phrase_is_not_ai():
    messages = [{"role": "assistant", "order": 0, "content":
                 "Shift work is common in manufacturing, and many other things are true as well."}]
    idx = cm.Index(messages)
    text = ("We studied nurses in three hospitals; shift work is common there too, but our "
            "focus was medication errors during handover and how teams communicate them.")
    origin, score, _, _ = cm.classify(idx.scores(text), messages)
    assert origin in ("no_record", "ai_influenced") and score < cm.BANDS[1][1]


def test_report_record_is_valid(mapping):
    record = cm.build_record(mapping, "Example Author", "full")
    assert cm.check_record(record) == []
    by = {(c["contributor"], c["level"]) for c in record["contributions"]}
    assert ("ai-1", "led") in by          # p2 verbatim
    assert ("ai-1", "shared") in by       # p4 revised
    assert ("author-1", "shared") in by   # revising p4
    assert ("author-1", "led") in by      # p1 own text
    ai = next(c for c in record["contributors"] if c["id"] == "ai-1")
    assert ai["provider"] == "Anthropic" and ai["model"] == "claude-opus-5-5"
    revising = next(c for c in record["contributions"]
                    if c["contributor"] == "author-1" and c["level"] == "shared")
    assert revising["relation"] == {"type": "revised", "target_contributor": "ai-1"}
    assert all(c["proposed_by"] == "system" for c in record["contributions"])
    assert record["review_status"] == "draft"


def test_disclosure_does_not_overclaim(mapping):
    text = cm.disclosure(mapping, cm.build_record(mapping, "", "full"))
    assert "does not show that they were written without AI" in text
    assert "does not show that they are complete" in text
    assert "not yet been confirmed" in text
    assert "STM category 2" in text


def test_matrix_lists_every_paragraph(mapping):
    md = cm.matrix_markdown(mapping)
    for i in range(1, 6):
        assert f"| p{i} |" in md
    assert "not for misconduct judgments" in md


def test_map_refuses_broken_ledger(root, sealed):
    path = sealed / "ledger.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:1] + lines[2:]) + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        cm.build_mapping(root / "examples" / "mapper" / "manuscript.md", sealed, "", False)
    m = cm.build_mapping(root / "examples" / "mapper" / "manuscript.md", sealed, "", True)
    assert m["ledger"]["verified"] is False


def test_example_record_is_valid(root):
    assert cm.check_record(auctora.load_json(root / "examples" / "contribution-example.json")) == []


def test_check_catches_reference_errors(root):
    rec = auctora.load_json(root / "examples" / "contribution-example.json")
    bad = copy.deepcopy(rec)
    bad["contributions"][2]["relation"]["target_contributor"] = "nobody"
    bad["contributors"][3]["operated_by"] = "ghost"
    bad["contributions"][0]["stm_category"] = "drafting"  # phase is research
    problems = " ".join(cm.check_record(bad))
    assert "relation target 'nobody'" in problems
    assert "operated_by 'ghost'" in problems
    assert "not research" in problems
    bad2 = copy.deepcopy(rec)
    bad2["contributions"][3]["stm_category"] = "not-a-category"
    assert cm.check_record(bad2)[0].startswith("schema:")


def test_check_flags_stm_category_9(root):
    rec = auctora.load_json(root / "examples" / "contribution-example.json")
    rec["contributions"][3]["stm_category"] = "ai_content_as_original_data"
    assert any("category 9" in p for p in cm.check_record(rec))


def test_c2pa_assertion(root):
    rec = auctora.load_json(root / "examples" / "contribution-example.json")
    out = cm.c2pa_assertion(rec, embed=False)
    actions, body = out["assertions"]
    assert actions["data"]["actions"][0]["digitalSourceType"].endswith(
        "compositeWithTrainedAlgorithmicMedia")
    assert body["label"] == "org.auctora.contribution"
    assert body["data"]["record_sha256"] == auctora.sha256(auctora.canonical(rec))
    assert body["data"]["summary"]["weakest_evidence_grade"] == "D"
    assert "record" not in body["data"]
    assert cm.c2pa_assertion(rec, embed=True)["assertions"][1]["data"]["record"] == rec


def test_cli_end_to_end(root, sealed, tmp_path):
    tool = str(root / "tools" / "contribution_mapper.py")
    m = tmp_path / "mapping.json"
    run = lambda *a: subprocess.run([sys.executable, tool, *a], capture_output=True, encoding="utf-8", errors="replace")
    assert run("map", str(root / "examples/mapper/manuscript.md"), "--ledger", str(sealed),
               "--out", str(m)).returncode == 0
    out = tmp_path / "report"
    r = run("report", str(m), "--human-oversight", "full", "--out-dir", str(out))
    assert r.returncode == 0, r.stdout + r.stderr
    assert {p.name for p in out.iterdir()} == {"contribution.json", "matrix.md", "disclosure.md"}
    assert run("check", str(out / "contribution.json")).returncode == 0
    assert run("c2pa", str(out / "contribution.json"), "--out", str(tmp_path / "a.json")).returncode == 0
    assert json.loads((tmp_path / "a.json").read_text(encoding="utf-8"))["assertions"]


def test_v03_creative_record_checks(root):
    rec = json.loads((root / "examples" / "creative-test-001.contribution.json").read_text(encoding="utf-8"))
    assert rec["schema_version"] == "0.3"
    assert cm.check_record(rec) == []
    bad = dict(rec, contributions=[dict(rec["contributions"][0], contribution_kind="vibes")])
    assert cm.check_record(bad)


def test_text_written_through_a_tool_call_is_matched(root, tmp_path):
    """End to end: a paragraph the AI wrote only through a tool call must reach
    the sealed record and be matched. The first real mapper run (2026-12-16)
    showed 40 of 49 proposal paragraphs as no_record because it did not."""
    import extract_claude_export as ex
    para = ("Authors need a practical way to show how AI shaped each section of a paper, "
            "built from the conversations that actually took place rather than from memory.")
    conv = {"uuid": "t1", "name": "doc via tool", "chat_messages": [
        {"sender": "human", "created_at": "2026-12-16T09:00:00Z",
         "content": [{"type": "text", "text": "Draft the summary paragraph in the doc."}]},
        {"sender": "assistant", "created_at": "2026-12-16T09:00:05Z",
         "content": [{"type": "tool_use", "name": "mcp__Claude_Docs__batch",
                      "input": {"batch": [{"op": "replace", "markdown": "## Summary\n\n" + para}]}}]}]}
    upload = tmp_path / "u.json"
    upload.write_text(json.dumps(ex.build_upload(conv, "auctora", "")), encoding="utf-8")
    ledger = tmp_path / "ledger"
    r = subprocess.run([sys.executable, str(root / "tools" / "auctora.py"), "seal", str(upload),
                        "--ledger", str(ledger)], capture_output=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stdout + r.stderr
    ms = tmp_path / "m.md"
    ms.write_text("# Summary\n\n" + para + "\n", encoding="utf-8")
    m = cm.build_mapping(ms, ledger, "", False)
    assert m["paragraphs"][0]["origin"] == "ai_verbatim"


@pytest.mark.parametrize("work_type", ["essay", "paper"])
def test_report_v03_record(mapping, work_type):
    record = cm.build_record(mapping, "Example Author", "full", work_type=work_type)
    assert record["schema_version"] == "0.3" and record["work_type"] == work_type
    assert cm.check_record(record) == []
    kinds = {c["contribution_kind"] for c in record["contributions"]}
    assert kinds <= {"expression", "review"}  # text matching never claims ideas
    for c in record["contributions"]:
        if work_type == "essay":
            assert c["phase"] == "creation" and "stm_category" not in c
        else:
            assert c["stm_category"] == "drafting"


def _msgs(*items):
    return [{"role": r, "order": n, "content": c, "timestamp": f"2026-12-1{n}T00:00:00Z",
             "message_index": n + 1, "entry_hash": f"e{n}"} for n, (r, c) in enumerate(items)]


def test_paragraph_assembled_from_draft_and_later_edits_is_ai():
    final = ("The ledger is append only and every entry is chained by hash to the one before. "
             "Corrections are added as new records instead of rewriting old ones, and a daily "
             "external timestamp anchors the head so anyone can check when it existed.")
    draft = final.split("Corrections")[0] + "Mistakes are fixed in place by the maintainer."
    edit = 'Replace "Mistakes are fixed in place" with: Corrections are added as new records instead of rewriting old ones, and a daily external timestamp anchors the head so anyone can check when it existed.'
    messages = _msgs(("assistant", draft), ("assistant", edit))
    idx = cm.Index(messages)
    origin, score, ev, note = cm.classify(idx.scores(final), messages, idx)
    assert origin == "ai_verbatim" and "assembled" in note and ev == [0, 1]


def test_evidence_is_earliest_first_without_snapshot_duplicates():
    text = "Auctora seals conversation logs so that anyone can verify who contributed what to a paper."
    m = _msgs(("assistant", text), ("assistant", "Quoting the essay: " + text))
    dup = dict(m[0], order=2, entry_hash="e-later-snapshot")  # same message, later snapshot
    messages = m + [dup]
    idx = cm.Index(messages)
    origin, _, ev, _ = cm.classify(idx.scores(text), messages, idx)
    assert origin == "ai_verbatim" and ev == [0, 1]
