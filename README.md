# Auctora

Open, field-agnostic records of who did what — human or AI — in research papers, built from the actual AI conversation logs.

**Status:** early prototype (v0.2). Proposal and discussion: see `docs/links.md`.

## What works today

- `spec/upload-v0.2.schema.json` — the upload format for one filtered conversation.
- `spec/contribution-v0.1.schema.json` — the contribution record: any mix of humans and AI models/agents, AI-to-AI relations (built on, revised, reviewed, verified, delegated), and a `human_oversight` level that can be `none` for fully AI-produced work.
- `prompts/filter-v0.2.md` — a prompt you run in your own AI to mask patient data, third-party data, secrets and confidential material, and produce an upload.
- `tools/extract_claude_export.py` — pulls ONE conversation out of a Claude data export on your own computer (the rest of the export never leaves it), masks emails, phone numbers, ID numbers and API keys, and writes an upload file.
- `tools/auctora.py` — a small CLI:
  - `validate` checks the format, that declared tag counts match the text, and flags leftover emails, phone numbers, ID numbers and API keys.
  - `seal` stores the upload by its SHA-256 hash and appends hash-chained entries (one per conversation, one per message) to `ledger/ledger.jsonl`, then writes the chain head to `ledger/HEAD.txt`.
  - `verify` recomputes the whole chain and every stored object; any edit, deletion or reordering is reported.

```bash
pip install jsonschema
python tools/auctora.py validate examples/sample-upload.json
python tools/auctora.py seal examples/sample-upload.json --ledger /tmp/demo
python tools/auctora.py verify --ledger /tmp/demo
```

Anchor the head with an external timestamp so the history cannot be rewritten later, for example with [OpenTimestamps](https://opentimestamps.org): `ots stamp ledger/HEAD.txt`.

## How to record your sessions

| Where you work | How it is recorded | Effort | Grade |
|---|---|---|---|
| Claude Code on your computer | `.claude/settings.json` runs `tools/claude_code_capture.py` when a session ends: the local transcript is masked, sealed and committed automatically (`AUCTORA_AUTOPUSH=1` to also push) | None after setup | B |
| claude.ai chats, monthly | Export once a month, then `tools/extract_claude_export.py EXPORT.zip --title-contains auctora --since YYYY-MM-01 --out-dir uploads/` and seal each file. Only matching conversations leave your computer. | ~10 min/month | C |
| claude.ai chats, per session | Ask Claude to write a contribution summary into `logs/` and commit it | One request | D |

The friction of per-conversation export is itself an argument for AI providers to offer signed exports of single conversations.

## What it does not claim

Sealing proves a record was not changed after it was sealed. It does not prove the record is complete: use of other accounts, tools or devices is invisible. Records carry a grade (A–D) that says how much can be independently checked.

## Dogfooding

This project records its own human–AI collaboration with its own method. Session summaries are in `logs/`; filtered raw transcripts are sealed into `ledger/`. Anyone is invited to review the contribution assessments against the transcripts and propose corrections via issues.

## Licenses

- Code: Apache-2.0
- Specification, prompts and documents: CC BY 4.0
