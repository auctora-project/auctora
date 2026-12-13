# Release checklist (Zenodo DOI)

Zenodo archives a GitHub release automatically and mints a DOI once the repository is switched on in Zenodo. `.zenodo.json` and `CITATION.cff` carry the metadata.

## Author steps (cannot be done by an AI session)

1. ~~Fill in your name and ORCID~~ — done in session 002 (Haeseong Han, 0009-0004-4982-1886). Zenodo lists only human creators; the AI contribution is stated in the description and in `logs/`.
2. ~~Proposal~~ — snapshotted as `docs/proposal-v0.2.md` in session 002. The Korean planning notes stay out. **The repository is private:** Zenodo's GitHub integration archives public repositories, so either make it public (everything in it, including `logs/`, becomes public) or upload the release archive to Zenodo by hand.
3. **Privacy pass.** Run `python tools/auctora.py validate` on every file in `ledger/objects/` (if any) and skim `logs/` for anything you would not want archived forever. A Zenodo record cannot be deleted, only versioned.
4. **Link Zenodo.** Sign in to zenodo.org with GitHub → *GitHub* settings → switch on `auctora-project/auctora`.
5. **Release.** On GitHub, create release `v0.2.0` from `main`. Zenodo picks it up within minutes and shows the DOI.
6. **Record the DOI.** Add the DOI badge to `README.md` and the DOI to `CITATION.cff` (`doi:`), and note it in `docs/HANDOFF.md`.

## Before tagging

- [ ] `pytest -q` passes (CI runs on every push)
- [ ] `python tools/auctora.py verify` passes if `ledger/` exists
- [ ] Version numbers agree: `CITATION.cff`, `.zenodo.json`, README status line
- [ ] Session logs up to date; open assessments still marked "open for community review"

## Done for v0.2.0

Released 2026-12-13; DOI 10.5281/zenodo.25151874.

## Afterwards

Use the concept DOI (all versions) when citing the project in general and the version DOI when citing a specific spec version.
