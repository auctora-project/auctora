# Changelog

## Unreleased

### Added
- Contribution mapper 0.2: a paragraph that no single AI message holds, but several do together (a draft plus later find-and-replace edits), is classed by their joint coverage and noted as assembled, instead of being reported as "AI text revised afterwards", which the record turned into a human revision. Evidence lists the earliest matching messages first (where the text first appeared, not later quotations) and each message once across repeated snapshots. Found on the first run against the `extract-0.3` re-seal: six proposal paragraphs edited by the AI in session 002 showed as revised.
- Contribution schema v0.3 (draft): `work_type` for essays, fiction and other writing; phase `creation` and a `creative_task` vocabulary; `contribution_kind` (idea / selection / expression / review / verification) so that whose ideas a work carries is recorded apart from who wrote the words. `contribution_mapper.py check` reads v0.2 and v0.3. Example: `examples/creative-test-001.contribution.json`. From Auctora creative test 001.

### Fixed
- The export extractor dropped what the AI sent to tools, keeping only `[tool call: name]`, so text the AI wrote through tools (document edits, file writes) never reached the sealed record and the mapper reported it as `no_record`. Tool-call inputs are now kept, written out as raw text so paragraphs stay matchable; tool results are still left out. The Claude Code capture no longer cuts tool inputs at 2,000 characters. Found when the mapper first ran on real data. Re-extract and seal again to get complete records.

- Command-line tools crashed on Korean Windows (cp949 console) when printing characters such as the em dash in a conversation title, whenever output was piped. They now replace characters the console cannot show. Found on the author's new laptop.

- Every file and process read/write now names UTF-8 explicitly; tests failed on the author's Korean Windows laptop where the default is cp949.

### Changed
- CI also runs on Windows, and tests (including the tools they launch) fail on any I/O that relies on the platform's default encoding (`EncodingWarning`).

## v0.2.2 — 2026-12-15

DOI [10.5281/zenodo.25217714](https://doi.org/10.5281/zenodo.25217714).

From the first real use: sealing session 001 from an organization export on the author's PC.

### Added
- `tools/export_links.py`: organization exports arrive as a manifest whose per-file links need the signed-in browser (direct downloads get HTTP 403); the tool writes a local link page outside the repository and opens it.
- Upload schema: `literal_tags` (tags already written in the original text, e.g. a conversation about masking) and `processing.export_matched`.

### Changed
- Extractor reads export folders and zips with several `conversations*.json` files, and refuses a manifest with a clear message.
- Grade A = native workspace, **or** real-time capture matched against the provider's official export; real-time capture alone stays B.
- README and proposal: TRAIL-AI added to related work; proposal snapshot refreshed.

### Fixed
- Validation no longer flags tag names written in the conversation itself as undeclared redactions.
- 51 tests (was 47).

## v0.2.1 — 2026-12-14

DOI [10.5281/zenodo.25174012](https://doi.org/10.5281/zenodo.25174012). Cite all versions: [10.5281/zenodo.25151873](https://doi.org/10.5281/zenodo.25151873).

### Security
- The Claude Code capture hook could have committed plaintext conversations to this (now public) repository: it wrote uploads into the repo and committed the whole `ledger/` folder. It now requires an encryption key (`AUCTORA_ENCRYPT_TO`) and a private folder outside the repository (`AUCTORA_OBJECTS`), keeps plaintext in a temporary directory, and commits only `ledger.jsonl` and `HEAD.txt`. The hook was off by default, so no data was exposed.
- The capture hook is now opt-in (`.claude/settings.example.json`); cloning the repository no longer records anyone's sessions.
- `.gitignore` blocks `ledger/objects/`, `*.age` and key files.

### Added
- Encrypted sealing: `seal --encrypt-to age1...` and `--objects DIR`. The public ledger keeps only hashes plus each conversation's tool and model.
- `disclose`: publish a whole conversation or chosen messages; `verify` checks disclosed text against the sealed hashes, and checks encrypted contents with `--identity`.
- Contribution mapper can open encrypted objects.
- README: "Not for misconduct judgments" and "Related work" (12 related efforts and 5 standards).
- Proposal principle 4: private by default, verifiable disclosure by choice.

### Changed
- 47 tests (was 37).

## v0.2.0 — 2026-12-13

First public release. DOI [10.5281/zenodo.25151874](https://doi.org/10.5281/zenodo.25151874).
