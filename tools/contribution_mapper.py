#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Auctora contribution mapper v0.1: link manuscript paragraphs to sealed messages.

  # 1. match each paragraph against every sealed message
  python tools/contribution_mapper.py map MANUSCRIPT.md --ledger ledger/ --out mapping.json
  # 2. draft a contribution record, a paragraph matrix and a disclosure statement
  python tools/contribution_mapper.py report mapping.json --author "Jane Doe" \
      --human-oversight full --out-dir report/
  # 3. check any contribution record (schema + references)
  python tools/contribution_mapper.py check report/contribution.json
  # 4. unsigned C2PA assertion body for the record
  python tools/contribution_mapper.py c2pa report/contribution.json --out assertion.json

The manuscript is plain text or Markdown; paragraphs are separated by blank
lines and Markdown headings name the sections. Matching finds candidate
messages by shared 3-word sequences, then scores the share of the paragraph's
words that appear in the message in runs of two or more words. Origins:

  ai_verbatim    >= 0.80 of the paragraph appears in an AI message
  ai_revised     0.40-0.80: AI text that a person (or another AI) changed
  ai_influenced  0.15-0.40: AI text shaped part of the paragraph
  human_text     the person's own message contained it first (AI only echoed it)
  no_record      no sealed message matches

`no_record` is NOT evidence of human authorship: the work may have used other
accounts, tools or retyping. Everything the mapper writes is a draft proposed
by "system" for the authors and reviewers to confirm or dispute.

Not for misconduct judgments: the thresholds are uncalibrated, and the output
must not be used as evidence that anyone used AI without disclosing it.
"""
import argparse
import difflib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import auctora  # noqa: E402

VERSION = "0.2"
CONTRIB_SCHEMA = auctora.ROOT / "spec" / "contribution-v0.2.schema.json"
CONTRIB_SCHEMAS = {v: auctora.ROOT / "spec" / f"contribution-v{v}.schema.json"
                   for v in ("0.2", "0.3")}  # report writes 0.3 with --work-type
BANDS = [("ai_verbatim", 0.80), ("ai_revised", 0.40), ("ai_influenced", 0.15)]
HUMAN_FIRST = 0.40
GRADE_ORDER = "ABCD"
PROVIDERS = {"Claude": "Anthropic", "Claude Code": "Anthropic", "ChatGPT": "OpenAI",
             "Gemini": "Google", "Copilot": "Microsoft"}
ORIGIN_TEXT = {
    "ai_verbatim": "nearly verbatim AI text",
    "ai_revised": "AI text revised afterwards",
    "ai_influenced": "partly based on AI text",
    "human_text": "the author's own text (AI only echoed it)",
    "no_record": "no matching record",
    "too_short": "too short to match",
}


# --- text helpers ---------------------------------------------------------------

def normalize(text: str) -> str:
    return " ".join(text.split())


def tokens(text: str) -> list:
    return re.findall(r"\w+", text.lower())


def shingles(toks: list, n: int) -> set:
    return {" ".join(toks[i:i + n]) for i in range(len(toks) - n + 1)}


def shingle_size(toks: list) -> int:
    if len(toks) >= 10:
        return 5
    if len(toks) >= 3:
        return 3
    return 0


def split_manuscript(text: str) -> list:
    """Return paragraphs as dicts with id, section and text; headings set the section."""
    paragraphs, section = [], ""
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        block = block.strip()
        if not block:
            continue
        lines = block.split("\n")
        while lines and re.match(r"^#{1,6}\s", lines[0]):
            section = lines.pop(0).lstrip("#").strip()
        if not lines:
            continue
        body = normalize(" ".join(lines))
        paragraphs.append({"id": f"p{len(paragraphs) + 1}", "section": section, "text": body})
    return paragraphs


# --- ledger -----------------------------------------------------------------------

def load_sealed(ledger_dir: Path, objects_dir: Path = None, identities=None):
    """Return (conversations, messages) from a ledger. Messages keep ledger order.
    Encrypted objects are read from objects_dir with the given age identities;
    disclosed objects under LEDGER/disclosed are used when present."""
    objects_dir = objects_dir or ledger_dir / "objects"
    conversations, messages = {}, []
    entry_of = {}
    for e in auctora.read_ledger(ledger_dir):
        if e["type"] == "conversation":
            src = e.get("source", {})
            conversations[e["object_hash"]] = {
                "tool": src.get("tool", ""), "model": src.get("model", ""),
                "title": src.get("conversation_title", ""), "grade": e.get("grade", "D"),
                "seq": e["seq"],
            }
        elif e["type"] == "message":
            entry_of[(e["object_hash"], e["index"])] = e["entry_hash"]
    for h, conv in sorted(conversations.items(), key=lambda kv: kv[1]["seq"]):
        data = (auctora.read_object(objects_dir, h, identities)
                or auctora.read_object(ledger_dir / "disclosed", h))
        if data is None:
            continue
        for m in json.loads(data.decode("utf-8"))["messages"]:
            messages.append({
                "object_hash": h, "message_index": m["index"], "role": m["role"],
                "timestamp": m.get("timestamp") or "", "content": m["content"],
                "entry_hash": entry_of.get((h, m["index"]), ""),
            })
    # Order by timestamp where known; ledger order breaks ties and fills gaps.
    for pos, m in enumerate(messages):
        m["order"] = pos
    messages.sort(key=lambda m: (m["timestamp"] or "~", m["order"]))
    for pos, m in enumerate(messages):
        m["order"] = pos
    return conversations, messages


# --- matching ----------------------------------------------------------------------

class Index:
    """3-word shingles find candidate messages; word-sequence alignment scores them.
    The score is the share of the paragraph's words that appear in the message in
    runs of two or more words, so reworded or reordered text still scores."""

    MAX_CANDIDATES = 25

    def __init__(self, messages: list):
        self.messages = messages
        self.toks = [tokens(m["content"]) for m in messages]
        self.inv = defaultdict(set)
        for i, t in enumerate(self.toks):
            for sh in shingles(t, 3):
                self.inv[sh].add(i)

    def scores(self, text: str) -> dict:
        toks = tokens(text)
        if not shingle_size(toks):
            return {}
        hits = defaultdict(int)
        for sh in shingles(toks, 3):
            for i in self.inv.get(sh, ()):
                hits[i] += 1
        top = sorted(hits, key=lambda i: -hits[i])[:self.MAX_CANDIDATES]
        out, self.last_cover = {}, {}
        for i in top:
            sm = difflib.SequenceMatcher(None, toks, self.toks[i], autojunk=False)
            blocks = [b for b in sm.get_matching_blocks() if b.size >= 2]
            out[i] = sum(b.size for b in blocks) / len(toks)
            self.last_cover[i] = {k for b in blocks for k in range(b.a, b.a + b.size)}
        self.last_len = len(toks)
        return out

    def union_score(self, ids) -> float:
        """Share of the last paragraph's words covered by any of these messages
        together, e.g. a paragraph first drafted in one message and then changed
        by find-and-replace edits in later ones."""
        if not self.last_len:
            return 0.0
        covered = set().union(*(self.last_cover.get(i, set()) for i in ids)) if ids else set()
        return len(covered) / self.last_len


def same_message(m: dict) -> tuple:
    """Snapshots of one conversation sealed at different times repeat its messages."""
    return (m.get("timestamp") or m.get("entry_hash") or id(m), m.get("message_index"), m["role"])


def classify(scores: dict, messages: list, index=None):
    """Return (origin, score, evidence message indexes, note)."""
    if not scores:
        return "no_record", 0.0, [], ""
    best = max(scores, key=lambda i: (scores[i], -messages[i]["order"]))
    best_score = scores[best]
    if best_score < BANDS[-1][1]:
        return "no_record", round(best_score, 3), [], ""
    human_first = [i for i, s in scores.items()
                   if s >= HUMAN_FIRST and messages[i]["role"] == "user"
                   and messages[i]["order"] <= messages[best]["order"]]
    if human_first:
        first = min(human_first, key=lambda i: messages[i]["order"])
        return "human_text", round(scores[first], 3), [first], ""
    if messages[best]["role"] != "assistant":
        # Best match is the person's own (or tool) text but below HUMAN_FIRST.
        return ("human_text" if messages[best]["role"] == "user" else "no_record",
                round(best_score, 3), [best], "")
    ai = [i for i, s in scores.items()
          if messages[i]["role"] == "assistant" and s >= BANDS[-1][1]]
    note = ""
    score = best_score
    if best_score < BANDS[0][1] and index is not None:
        # No single AI message holds the paragraph; several may (draft + edits).
        joint = index.union_score(ai)
        if joint >= BANDS[0][1]:
            score, note = joint, f"assembled from {len(ai)} AI messages (e.g. a draft and later edits); best single message {best_score:.2f}"
    origin = next(name for name, floor in BANDS if score >= floor)
    # Evidence: messages close to the best score, earliest first (where the text
    # first appeared, not later quotations), each message once across snapshots.
    near = [i for i in ai if scores[i] >= best_score - 0.05] if not note else ai
    seen, support = set(), []
    for i in sorted(near, key=lambda i: messages[i]["order"]):
        key = same_message(messages[i])
        if key not in seen:
            seen.add(key)
            support.append(i)
    return origin, round(score, 3), support[:3], note


def build_mapping(manuscript: Path, ledger_dir: Path, project: str, force: bool,
                  objects_dir: Path = None, identities=None) -> dict:
    ok, problems, head, count, _notes = auctora.verify_ledger(ledger_dir, objects_dir, identities)
    if not ok and not force:
        raise SystemExit("Ledger did not verify; fix it or pass --force:\n  - "
                         + "\n  - ".join(problems))
    conversations, messages = load_sealed(ledger_dir, objects_dir, identities)
    index = Index(messages)
    raw = manuscript.read_text(encoding="utf-8")
    out_pars = []
    for p in split_manuscript(raw):
        sc = index.scores(p["text"])
        if not shingle_size(tokens(p["text"])):
            origin, score, ev, note = "too_short", 0.0, [], ""
        else:
            origin, score, ev, note = classify(sc, messages, index)
        out_pars.append({
            "id": p["id"], "section": p["section"],
            "sha256": auctora.sha256(p["text"].encode("utf-8")),
            "words": len(tokens(p["text"])),
            "preview": p["text"][:80],
            "origin": origin, "score": score,
            **({"note": note} if note else {}),
            "evidence": [{
                "object_hash": messages[i]["object_hash"],
                "message_index": messages[i]["message_index"],
                "entry_hash": messages[i]["entry_hash"],
                "role": messages[i]["role"],
                "match": round(sc[i], 3),
            } for i in ev],
        })
    if not project:
        project = next((e.get("project_id", "") for e in auctora.read_ledger(ledger_dir)
                        if e["type"] == "conversation"), "")
    return {
        "mapper_version": VERSION,
        "project_id": project,
        "manuscript": {"file": manuscript.name, "sha256": auctora.sha256(raw.encode("utf-8")),
                       "paragraphs": len(out_pars)},
        "ledger": {"head": head, "entries": count, "verified": ok, "problems": problems},
        "conversations": {h: {k: v for k, v in c.items() if k != "seq"}
                          for h, c in conversations.items()},
        "paragraphs": out_pars,
    }


# --- report ------------------------------------------------------------------------

def ai_id_for(conv: dict, ids: dict) -> str:
    key = (conv["tool"], conv["model"])
    if key not in ids:
        ids[key] = f"ai-{len(ids) + 1}"
    return ids[key]


def weakest(grades) -> str:
    grades = list(grades) or ["D"]
    return max(grades, key=GRADE_ORDER.index)


def build_record(mapping: dict, author: str, oversight: str, orcid: str = "",
                 work_type: str = "") -> dict:
    """Write a v0.2 record, or a v0.3 record when work_type is given. Text matching
    only sees who wrote the words, so v0.3 lines are contribution_kind
    "expression" (or "review" for revisions); ideas and selections are left for
    people to add."""
    convs = mapping["conversations"]
    ai_ids, groups = {}, defaultdict(lambda: {"paragraphs": [], "evidence": {}})
    human = {"id": "author-1", "kind": "human"}
    if author:
        human["name"] = author
    if orcid:
        human["orcid"] = orcid

    for p in mapping["paragraphs"]:
        if p["origin"] in ("no_record", "too_short") or not p["evidence"]:
            continue
        conv = convs[p["evidence"][0]["object_hash"]]
        ai = ai_id_for(conv, ai_ids)
        if p["origin"] == "human_text":
            lines = [("author-1", "led", "writing-original-draft", None)]
        elif p["origin"] == "ai_verbatim":
            lines = [(ai, "led", "writing-original-draft", None)]
        elif p["origin"] == "ai_revised":
            lines = [(ai, "shared", "writing-original-draft", None),
                     ("author-1", "shared", "writing-review-editing", ai)]
        else:  # ai_influenced
            lines = [(ai, "assisted", "writing-original-draft", None)]
        for who, level, role, revised in lines:
            g = groups[(who, level, role, revised, p["origin"])]
            g["paragraphs"].append({"id": p["id"], "sha256": p["sha256"]})
            for e in p["evidence"]:
                key = (e["object_hash"], e["message_index"])
                prev = g["evidence"].get(key)
                if not prev or e["match"] > prev["match"]:
                    g["evidence"][key] = {
                        "object_hash": e["object_hash"], "message_index": e["message_index"],
                        **({"entry_hash": e["entry_hash"]} if e["entry_hash"] else {}),
                        "grade": convs[e["object_hash"]]["grade"], "match": e["match"],
                    }

    contributors = [human]
    for (tool, model), cid in sorted(ai_ids.items(), key=lambda kv: kv[1]):
        c = {"id": cid, "kind": "ai_model", "interface": tool, "operated_by": "author-1"}
        if model:
            c["model"] = model
        if tool in PROVIDERS:
            c["provider"] = PROVIDERS[tool]
        contributors.append(c)

    contributions = []
    for (who, level, role, revised, origin), g in sorted(groups.items(), key=lambda kv: kv[0][:3]):
        evidence = list(g["evidence"].values())
        drafting = role == "writing-original-draft"
        line = {
            "task": ("Drafting manuscript text" if drafting else "Revising AI-drafted text")
                    if work_type in ("", "paper") else
                    ("Drafting text" if drafting else "Revising AI-drafted text"),
            "phase": "manuscript",
            "stm_category": "drafting",
            "credit_role": role,
            "paragraphs": g["paragraphs"],
            "contributor": who,
            "level": level,
            "evidence": evidence,
            "evidence_grade": weakest(e["grade"] for e in evidence),
            "proposed_by": "system",
            "note": f"{len(g['paragraphs'])} paragraph(s): {ORIGIN_TEXT[origin]}.",
        }
        if revised:
            line["relation"] = {"type": "revised", "target_contributor": revised}
        if work_type:
            line["contribution_kind"] = "expression" if drafting else "review"
            if work_type != "paper":  # STM and CRediT describe paper manuscripts
                line["phase"] = "creation"
                line["creative_task"] = "drafting" if drafting else "revision"
                del line["stm_category"], line["credit_role"]
        contributions.append(line)

    record = {
        "schema_version": "0.3" if work_type else "0.2",
        "project_id": mapping["project_id"] or "unknown",
        "manuscript": {"sha256": mapping["manuscript"]["sha256"],
                       "title": mapping["manuscript"]["file"]},
        "contributors": contributors,
        "contributions": contributions,
        "human_oversight": oversight,
        "review_status": "draft",
        "generated_by": f"contribution_mapper {VERSION}",
    }
    if work_type:
        record["work_type"] = work_type
    if mapping["ledger"]["head"]:
        record["ledger"] = {"head": mapping["ledger"]["head"],
                            "entries": mapping["ledger"]["entries"]}
    return record


def counts(mapping: dict) -> dict:
    c = defaultdict(int)
    for p in mapping["paragraphs"]:
        c[p["origin"]] += 1
    return c


def matrix_markdown(mapping: dict) -> str:
    rows = ["| Paragraph | Section | Origin | Match | Evidence | Text |",
            "|---|---|---|---|---|---|"]
    for p in mapping["paragraphs"]:
        ev = ", ".join(f"`{e['object_hash'][:8]}#{e['message_index']}`" for e in p["evidence"]) or "—"
        text = p["preview"].replace("|", "\\|")
        rows.append(f"| {p['id']} | {p['section'] or '—'} | {ORIGIN_TEXT[p['origin']]} | "
                    f"{p['score']:.2f} | {ev} | {text}… |")
    c = counts(mapping)
    summary = ", ".join(f"{ORIGIN_TEXT[k]}: {c[k]}" for k in ORIGIN_TEXT if c[k])
    return ("# Paragraph contribution matrix (draft)\n\n"
            f"Manuscript `{mapping['manuscript']['file']}` "
            f"(sha256 `{mapping['manuscript']['sha256'][:16]}…`), "
            f"ledger head `{(mapping['ledger']['head'] or '')[:16]}…`"
            f"{'' if mapping['ledger']['verified'] else ' — **ledger did NOT verify**'}.\n\n"
            f"{summary}.\n\n" + "\n".join(rows) + "\n\n"
            "_Generated by the Auctora contribution mapper. \"No matching record\" is not "
            "evidence of human authorship. Proposed by the system; open for the authors "
            "and reviewers to confirm or dispute. Thresholds are uncalibrated: not for "
            "misconduct judgments._\n")


def disclosure(mapping: dict, record: dict) -> str:
    c = counts(mapping)
    total = len(mapping["paragraphs"])
    ai_total = c["ai_verbatim"] + c["ai_revised"] + c["ai_influenced"]
    models = [f"{x.get('interface', '')} ({x['model']})" if x.get("model") else x.get("interface", "an AI model")
              for x in record["contributors"] if x["kind"] != "human"]
    grades = sorted({e["grade"] for line in record["contributions"]
                     for e in line["evidence"] if isinstance(e, dict) and "grade" in e})
    grade_text = {"A": "A (native capture, cross-checked)", "B": "B (captured in real time)",
                  "C": "C (exported after the fact)", "D": "D (self-reported)"}
    parts = [
        "**Statement on AI use (draft).**",
        f"Generative AI ({', '.join(models) or 'none found'}) was used for writing or drafting "
        f"manuscript content (STM category 2, \"drafting\")." if ai_total else
        "No manuscript paragraph matched AI-generated text in the sealed records.",
    ]
    if ai_total:
        parts.append(
            f"Of {total} paragraphs, {ai_total} match AI-generated text in sealed conversation "
            f"records: {c['ai_verbatim']} nearly verbatim, {c['ai_revised']} revised afterwards "
            f"and {c['ai_influenced']} partly based on AI text.")
    if c["human_text"]:
        parts.append(f"{c['human_text']} paragraph(s) match text the author wrote in the conversations.")
    if c["no_record"] + c["too_short"]:
        parts.append(f"{c['no_record'] + c['too_short']} paragraph(s) have no matching record; "
                     "this does not show that they were written without AI.")
    head = (mapping["ledger"]["head"] or "")[:16]
    parts.append(
        f"The conversations are sealed in an Auctora ledger (head `{head}…`; evidence grade "
        f"{', '.join(grade_text[g] for g in grades) or 'n/a'}) and can be reviewed against the "
        "originals. Sealing shows the records were not changed after capture; it does not show "
        "that they are complete.")
    parts.append(f"Human oversight: {record['human_oversight'].replace('_', ' ')}. "
                 "This statement was generated by the Auctora contribution mapper "
                 f"{VERSION} and has not yet been confirmed by the authors.")
    return " ".join(parts) + "\n"


# --- check / c2pa ----------------------------------------------------------------------

def check_record(record: dict) -> list:
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema is not installed: pip install jsonschema"]
    schema = CONTRIB_SCHEMAS.get(str(record.get("schema_version")), CONTRIB_SCHEMA)
    v = jsonschema.Draft202012Validator(auctora.load_json(schema))
    problems = [f"schema: {'/'.join(map(str, e.path)) or '(root)'}: {e.message}"
                for e in sorted(v.iter_errors(record), key=lambda e: list(e.path))]
    if problems:
        return problems
    ids = [c["id"] for c in record["contributors"]]
    if len(ids) != len(set(ids)):
        problems.append("contributors: duplicate id")
    known = set(ids)
    for c in record["contributors"]:
        if c.get("operated_by") and c["operated_by"] not in known:
            problems.append(f"contributor {c['id']}: operated_by '{c['operated_by']}' is unknown")
    for n, line in enumerate(record["contributions"], 1):
        if line["contributor"] not in known:
            problems.append(f"contribution {n}: contributor '{line['contributor']}' is unknown")
        rel = line.get("relation")
        if rel and rel["target_contributor"] not in known:
            problems.append(f"contribution {n}: relation target '{rel['target_contributor']}' is unknown")
        if line.get("stm_category") and line.get("phase") == "research":
            problems.append(f"contribution {n}: STM categories cover manuscript preparation, not research")
        if line.get("stm_category") == "ai_content_as_original_data":
            problems.append(f"contribution {n}: STM category 9 (AI output presented as original "
                            "data) is generally not acceptable; flagged for review")
    if record["human_oversight"] == "none" and any(
            c["kind"] == "human" for c in record["contributors"]
            for line in record["contributions"]
            if line["contributor"] == c["id"] and line["level"] != "none"):
        problems.append("human_oversight is 'none' but a human contributor has a non-'none' level")
    return problems


def c2pa_assertion(record: dict, embed: bool) -> dict:
    ai = [{"id": c["id"], **({"model": c["model"]} if c.get("model") else {})}
          for c in record["contributors"] if c["kind"] != "human"]
    grades = [line.get("evidence_grade", "D") for line in record["contributions"]]
    body = {
        "label": "org.auctora.contribution",
        "data": {
            "schema": "https://auctora.example/spec/contribution-v0.2.schema.json",
            "record_sha256": auctora.sha256(auctora.canonical(record)),
            "summary": {
                "human_oversight": record["human_oversight"],
                "review_status": record.get("review_status", "draft"),
                "ai_contributors": ai,
                "stm_categories": sorted({l["stm_category"] for l in record["contributions"]
                                          if l.get("stm_category")}),
                "weakest_evidence_grade": weakest(grades),
            },
        },
    }
    if record.get("ledger"):
        body["data"]["ledger"] = record["ledger"]
    if embed:
        body["data"]["record"] = record
    ai_content = any(l["level"] in ("shared", "led") and l.get("phase", "manuscript") == "manuscript"
                     for l in record["contributions"]
                     for c in record["contributors"]
                     if c["id"] == l["contributor"] and c["kind"] != "human")
    action = {"action": "c2pa.created"}
    if ai_content:
        action["digitalSourceType"] = ("http://cv.iptc.org/newscodes/digitalsourcetype/"
                                       "compositeWithTrainedAlgorithmicMedia")
    return {"note": "Unsigned draft; see spec/c2pa-assertion-draft.md",
            "assertions": [{"label": "c2pa.actions", "data": {"actions": [action]}}, body]}


# --- CLI -------------------------------------------------------------------------------

def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("map")
    m.add_argument("manuscript")
    m.add_argument("--ledger", default=str(auctora.ROOT / "ledger"))
    m.add_argument("--project", default="")
    m.add_argument("--out", required=True)
    m.add_argument("--objects", help="folder with the sealed (encrypted) objects")
    m.add_argument("--identity", help="age secret key file to open encrypted objects")
    m.add_argument("--force", action="store_true", help="map even if the ledger does not verify")
    r = sub.add_parser("report")
    r.add_argument("mapping")
    r.add_argument("--author", default="")
    r.add_argument("--orcid", default="")
    r.add_argument("--human-oversight", required=True,
                   choices=["full", "partial", "final_review_only", "none"])
    r.add_argument("--out-dir", required=True)
    r.add_argument("--work-type", default="",
                   choices=["", "paper", "essay", "prose", "fiction", "script", "poetry", "other"],
                   help="write a v0.3 record for this kind of work (default: v0.2 paper record)")
    c = sub.add_parser("check")
    c.add_argument("record")
    k = sub.add_parser("c2pa")
    k.add_argument("record")
    k.add_argument("--embed", action="store_true", help="embed the full record, not only its hash")
    k.add_argument("--out", required=True)
    a = p.parse_args(argv)

    if a.cmd == "map":
        ids = auctora.load_identity(Path(a.identity)) if a.identity else None
        mapping = build_mapping(Path(a.manuscript), Path(a.ledger), a.project, a.force,
                                Path(a.objects) if a.objects else None, ids)
        write(Path(a.out), json.dumps(mapping, ensure_ascii=False, indent=2) + "\n")
        cnt = counts(mapping)
        print(f"{len(mapping['paragraphs'])} paragraphs: "
              + ", ".join(f"{k} {cnt[k]}" for k in ORIGIN_TEXT if cnt[k]))
        return 0
    if a.cmd == "report":
        mapping = auctora.load_json(Path(a.mapping))
        record = build_record(mapping, a.author, a.human_oversight, a.orcid, a.work_type)
        problems = check_record(record)
        out = Path(a.out_dir)
        write(out / "contribution.json", json.dumps(record, ensure_ascii=False, indent=2) + "\n")
        write(out / "matrix.md", matrix_markdown(mapping))
        write(out / "disclosure.md", disclosure(mapping, record))
        print(f"Wrote {out}/contribution.json, matrix.md, disclosure.md")
        for pr in problems:
            print("  -", pr)
        return 1 if problems else 0
    if a.cmd == "check":
        problems = check_record(auctora.load_json(Path(a.record)))
        if problems:
            print("NOT OK")
            for pr in problems:
                print("  -", pr)
            return 1
        print("OK: contribution record is valid")
        return 0
    if a.cmd == "c2pa":
        out = c2pa_assertion(auctora.load_json(Path(a.record)), a.embed)
        write(Path(a.out), json.dumps(out, ensure_ascii=False, indent=2) + "\n")
        print("Wrote", a.out, "(unsigned)")
        return 0
    return 2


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
