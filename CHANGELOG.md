# Changelog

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
