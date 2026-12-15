# Auctora

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25151873.svg)](https://doi.org/10.5281/zenodo.25151873)

Open, field-agnostic records of who did what — human or AI — in research papers, built from the actual AI conversation logs.

**Status:** early prototype, v0.2.2. Cite all versions: DOI [10.5281/zenodo.25151873](https://doi.org/10.5281/zenodo.25151873) (v0.2.0 alone: 10.5281/zenodo.25151874). Changes: `CHANGELOG.md`. Release steps: `docs/RELEASE.md`. Proposal and discussion: see `docs/links.md`.

## What works today

- `spec/upload-v0.2.schema.json` — the upload format for one filtered conversation.
- `spec/contribution-v0.2.schema.json` — the contribution record: any mix of humans and AI models/agents, AI-to-AI relations (built on, revised, reviewed, verified, delegated), and a `human_oversight` level that can be `none` for fully AI-produced work. v0.2 adds STM's nine manuscript-preparation categories, CRediT roles, a research/manuscript phase, paragraph references and evidence that points into the sealed ledger. (v0.1 is kept for reference.)
- `spec/c2pa-assertion-draft.md` — draft of how a contribution record travels inside a manuscript's C2PA Content Credentials.
- `prompts/filter-v0.2.md` — a prompt you run in your own AI to mask patient data, third-party data, secrets and confidential material, and produce an upload.
- `tools/extract_claude_export.py` — pulls ONE conversation out of a Claude data export on your own computer (the rest of the export never leaves it), masks emails, phone numbers, ID numbers and API keys, and writes an upload file.
- `tools/auctora.py` — a small CLI:
  - `validate` checks the format, that declared tag counts match the text, and flags leftover emails, phone numbers, ID numbers and API keys.
  - `seal` stores the upload by its SHA-256 hash and appends hash-chained entries (one per conversation, one per message) to `ledger/ledger.jsonl`, then writes the chain head to `ledger/HEAD.txt`.
  - `verify` recomputes the whole chain and every stored object; any edit, deletion or reordering is reported.

- `tools/contribution_mapper.py` — links manuscript paragraphs to sealed messages and drafts a contribution record, a paragraph matrix and an AI-use statement (see below).

```bash
pip install jsonschema
python tools/auctora.py validate examples/sample-upload.json
python tools/auctora.py seal examples/sample-upload.json --ledger /tmp/demo
python tools/auctora.py verify --ledger /tmp/demo
```

### Private by default: encrypted sealing

Full conversations are private by default; the public ledger holds only hashes. Keep the encrypted objects in a private place (for example a private repository), never in this one: `ledger/objects/` and `*.age` are git-ignored.

```bash
pip install pyrage
# once: create a key; keep auctora-key.txt secret and back it up in two places
python -c "import pyrage; k=pyrage.x25519.Identity.generate(); open('auctora-key.txt','w').write(str(k)+'\n'); print(k.to_public())"

python tools/auctora.py seal upload.json --ledger ledger \
    --objects ../auctora-ledger-private/objects --encrypt-to age1...
python tools/auctora.py verify --ledger ledger                       # anyone: chain and hashes
python tools/auctora.py verify --ledger ledger \
    --objects ../auctora-ledger-private/objects --identity auctora-key.txt   # you: contents too
```

With encryption, the public ledger keeps only each conversation's tool, model, message roles, timestamps and hashes; titles and ids stay inside the encrypted object.

**Disclosure by choice.** To let others review a contribution, publish the cited messages, or a reviewed whole conversation; `verify` then checks them against the sealed hashes:

```bash
python tools/auctora.py disclose OBJECT_HASH --messages 4,6 \
    --objects ../auctora-ledger-private/objects --identity auctora-key.txt
```

Disclosure cannot be taken back. Review the text for names, organizations and unpublished work first; automatic masking only catches emails, phone numbers, keys and ID numbers.

### Contribution mapper (v0.1)

```bash
python tools/auctora.py seal examples/mapper/conversation.json --ledger /tmp/demo2
python tools/contribution_mapper.py map examples/mapper/manuscript.md --ledger /tmp/demo2 --out /tmp/mapping.json
python tools/contribution_mapper.py report /tmp/mapping.json --human-oversight full --out-dir /tmp/report
python tools/contribution_mapper.py check /tmp/report/contribution.json
python tools/contribution_mapper.py c2pa /tmp/report/contribution.json --out /tmp/assertion.json
```

Each paragraph is labelled *nearly verbatim AI text*, *AI text revised afterwards*, *partly based on AI text*, *the author's own text* or *no matching record*. "No matching record" is never treated as proof of human authorship. Every line the mapper writes is proposed by `system` and stays a draft until the authors confirm it.

### Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

Anchor the head with an external timestamp so the history cannot be rewritten later, for example with [OpenTimestamps](https://opentimestamps.org): `ots stamp ledger/HEAD.txt`.

## How to record your sessions

| Where you work | How it is recorded | Effort | Grade |
|---|---|---|---|
| Claude Code on your computer | Opt in: `cp .claude/settings.example.json .claude/settings.local.json` and set `AUCTORA_ENCRYPT_TO` (your age public key) and `AUCTORA_OBJECTS` (a private folder outside this repository). Then `tools/claude_code_capture.py` runs when a session ends: the local transcript is masked, sealed encrypted, and only the public ledger files are committed (`AUCTORA_AUTOPUSH=1` to also push). Off by default, so cloning this repository never records your sessions. | One copy command | B |
| claude.ai chats, monthly | Export once a month, then `tools/extract_claude_export.py EXPORT.zip --title-contains auctora --since YYYY-MM-01 --out-dir uploads/` and seal each file. Only matching conversations leave your computer. | ~10 min/month | C |
| claude.ai chats, per session | Ask Claude to write a contribution summary into `logs/` and commit it | One request | D |

The friction of per-conversation export is itself an argument for AI providers to offer signed exports of single conversations.

## Not for misconduct judgments

Do not use Auctora output, including the contribution mapper's labels and statements, as evidence that someone used AI without disclosing it. The mapper's thresholds are uncalibrated (v0.1), a missing record says nothing about how a paragraph was written, and every assessment is a draft until the authors confirm it. Auctora exists so that authors can document their own work; it is not a detector.

## What it does not claim

Sealing proves a record was not changed after it was sealed. It does not prove the record is complete: use of other accounts, tools or devices is invisible. Records carry a grade (A–D) that says how much can be independently checked.

## Related work

Auctora builds on, and hopes to collaborate with:

- [cowriting-editor](https://github.com/dozwa/cowriting-editor) — editor with a hashed AI-use log; adding ChatGPT/Claude.ai export import
- [AI Provenance Passport](https://preprints.jmir.org/preprint/107161) — machine-readable AI record for scientific publishing (JMIR preprint)
- [What if we all just submit the transcripts?](https://neurips.cc/virtual/2026/166234) — provenance and auditability for AI-native research (NeurIPS 2026)
- [Provenrail](https://pypi.org/project/provenrail/) — signed, hash-chained records of AI agent calls; "completeness is never claimed"
- [Nibtrace](https://wordpress.org/plugins/nibtrace-human-written/) — hash-chained writing sessions in WordPress
- [Writion](https://writion.co.nz) — third-party development records for creative work
- [Skeleton Draft](https://www.producthunt.com/p/skeleton-draft/writers-shouldn-t-have-to-prove-they-re-human) — writing app that exports an authorship document comparing user-authored and AI-assisted material
- [Emboss in Ellipsus](https://help.ellipsus.com/article/emboss) — opt-in writing history; explicitly not an AI detector
- [iA Writer Authorship](https://ia.net/writer/support/editor/authorship) — attributes text to authors, including AI, in the editor
- [DraftMarks](https://arxiv.org/abs/2509.23505) — shows human–AI co-writing process to readers as editing marks (arXiv 2025)
- [TRAIL-AI](https://preprints.jmir.org/preprint/114922) — reporting framework for AI-mediated evidence and scientific provenance (JMIR preprint)
- [CreditMap (ICML 2026)](https://icml.cc/virtual/2026/73562) and [IBM AI Attribution Toolkit](https://www.research.ibm.com/blog/AI-attribution-toolkit)

Standards and vocabularies: [STM classification of AI use in manuscript preparation (2025)](https://niso.org/niso-io/2025/09/stm-releases-recommendations-classification-ai-use-manuscript-preparation), [CRediT](https://credit.niso.org/), [C2PA 2.2](https://c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification.html), [IPTC Digital Source Type](https://cv.iptc.org/newscodes/digitalsourcetype/), [ICMJE AI recommendations](https://icmje.acponline.org/recommendations/browse/artificial-intelligence/).

Missing something? Please open an issue.

## Dogfooding

This project records its own human–AI collaboration with its own method. Session summaries are in `logs/`; filtered raw transcripts are sealed into `ledger/`. Anyone is invited to review the contribution assessments against the transcripts and propose corrections via issues.

## Licenses

- Code: Apache-2.0
- Specification, prompts and documents: CC BY 4.0
