# Handoff

Read this first when picking up Auctora in a new session (human or AI).

## What Auctora is

An open, field-agnostic system that turns real AI conversation logs into a verifiable record of who did what — humans and AI models/agents — in research papers. Principle: **transparency, not detection**. Sealing proves records weren't changed; it never claims completeness.

- Public proposal (draft for comment): https://claude.ai/artifact/WZAtPvGPHLULz5tA31rp1v
- Internal planning notes (Korean): https://claude.ai/artifact/1HKtqZbRcCK4ZYCC4m2w6v
- Zenodo: cite all versions with DOI 10.5281/zenodo.25151873 (concept DOI); v0.2.0 = 10.5281/zenodo.25151874; v0.2.1 = 10.5281/zenodo.25174012 (2026-12-14); v0.2.2 = 10.5281/zenodo.25217714 (2026-12-15). Repository is public.

## Decisions so far (session 001, 2026-12-13)

- Name: **Auctora** (Latin *auctor*). Rename later if a conflict appears. Earlier names dropped: CoAuthorLog (implies AI authorship), Provenote, ProvTrail, Handprint (existing marks/products).
- Strategy: release openly as an individual first (prototype + proposal), then contact partners. Start in the US, field-agnostic. Position as an AI-contribution extension aligned with **C2PA**; approach via **Partnership on AI**, NISO, STM, preprint servers; AI companies as sponsors with conflict-of-interest safeguards (no controlling sponsor, guaranteed academic/publisher seats, open spec and code). Hand over to a neutral multi-stakeholder body later.
- **Storage (session 001, restored in session 002 — it had been left out of this file): records go in a database from the start**: append-only tables (no update/delete; corrections are new records), hash chain, daily external timestamp anchor, WORM copy (e.g. S3 Object Lock), per-user encryption with crypto-shredding for deletion requests. Full transcripts are private by default (see Disclosure below). The git `ledger/` tooling is a prototype stand-in; with the repo now public, only transcripts the author has reviewed and chosen to disclose may be committed to it.
- **Disclosure (author, session 002): private by default, verifiable disclosure by choice.** Levels: hashes only · only the messages a contribution line cites as evidence · a reviewed, masked full transcript. Per-message hashes let anyone check disclosed text against the sealed record. **This project discloses its own transcripts** after the author reviews a list of names/organizations to mask, so its contribution assessments stay open for review (session-001 decision). Proposal principle 4 updated.
- **Storage now (author, session 002, security review):** until the DB exists, seal **encrypted** (`age`, via `pyrage`) into a separate private repository (`auctora-project/auctora-ledger-private`); the public repo gets `ledger/ledger.jsonl` and `HEAD.txt` only. Unmasked originals stay on the user's PC. The author alone holds the key (backed up in two places; never in a repo, chat or memory). Build the DB with WORM storage when other users arrive (phase 2).
- **Author's age public key** (safe to publish; the secret key is only on the author's personal PC): `age1mqm93j2x77rlnv4n6kc2qhkuhwjqlc8vtm7urjmtmrz0z9ls3s3s3vpycz`. Use it with `seal --encrypt-to` and `AUCTORA_ENCRYPT_TO`.
- **Originals (confirmed by the author 2026-12-15):** unmasked originals are kept only as hashes and discarded; masked versions are stored encrypted.
- **Where processing happens, by phase:** phase 1 = each user's own PC (masking, sealing, encryption; user holds the key) · phase 2 = first masking in the browser, second on the server; per-user server-managed keys with crypto-shredding, optional user-held keys · phase 3 = server (native workspace).
- Collection phases: (1) user-filtered or script-masked uploads → (2) server-side filtering and real-time capture → (3) native workspace calling models via API. Records stored append-only, hash-chained, timestamp-anchored.
- Verification grades (confirmed by the author 2026-12-15): **A** = native workspace, or real-time capture matched against the official export (`processing.export_matched`); **B** = real-time capture not yet matched; **C** = after-the-fact upload; **D** = self-report/AI summary. Transparency score rewards better capture routes.
- Multi-AI attribution: each model/agent is its own contributor; relations (built_on, revised, reviewed, verified, rejected, delegated_to); `human_oversight` can be `none`.
- Known related work to collaborate with: cowriting-editor, AI Provenance Passport (JMIR), NeurIPS 2026 "submit the transcripts" paper, Provenrail, Nibtrace, Writion, CreditMap; added in session 002: Skeleton Draft, Ellipsus Emboss, iA Writer Authorship, DraftMarks, TRAIL-AI (full list in README "Related work").
- Dogfooding: this project records its own human–AI contributions. Assessments stay **open for community review**; the author does not finalize them.

## Decisions in session 002 (2026-12-13; proposed by the AI, approved by the author the same day)

- Contribution schema **v0.2** is current: STM's 9 manuscript-preparation categories (`stm_category`, manuscript phase only), CRediT roles as a task vocabulary only (an AI is never an author), `phase`, paragraph hashes, evidence that points to sealed messages, `evidence_grade`, `disputed_by`. v0.1 is kept for reference.
- Contribution mapper output is always a **draft proposed by `system`**. Paragraph origins: `ai_verbatim`, `ai_revised`, `ai_influenced`, `human_text` and `no_record`. `no_record` is never evidence of human authorship.
- C2PA: custom assertion `org.auctora.contribution` (label provisional until there is a domain), embedding the record's hash by default; AI drafting sets `digitalSourceType` to `compositeWithTrainedAlgorithmicMedia`.
- Claude Code tool results are recorded with role `tool`, never `user` (bug fix; not put to the author as a decision).
- After release: capture hook is opt-in, and README/mapper state outputs are not for misconduct judgments (author approved). Ships in v0.2.1.
- **Scope (author, session 002): start with non-sensitive fields; medical/patient data is deferred.** Pilots begin in fields without patient data (e.g. computer science/AI, social science, meta-research). PHI tags and HIPAA-oriented filtering stay in the code for later. Server-side capture no longer waits on medical privacy review; general personal-data masking still applies.
- **Pace (author, session 002): compressed timeline.** Export and seal now instead of waiting for month end; contact related projects in parallel with development.
- Zenodo/CFF creators list humans only, and AI contribution is stated in the description and in `logs/`.

## Scope: creative works (author, 2026-12-15)

*Decided in a separate chat and recorded in the Project copy of this file; synced into the repository on 2026-12-16.*

- **Research papers stay the main track.** Pilots, outreach and the mapper roadmap are unchanged.
- **Prose and fiction are a side track, tested by dogfooding:** the author writes short pieces with Claude in this or other sessions, and those sessions are sealed and mapped like the paper sessions. Name such chats "Auctora — creative test …" so batch extraction finds them.
- Needed for the side track (small, do alongside v0.3): a `work_type` field (paper / prose / fiction / …) and a creative task vocabulary (e.g. premise, structure, character, drafting, dialogue, revision) next to the STM/CRediT vocabulary used for manuscripts. The paragraph mapper is reused as is.
- **Video is deferred** (needs shot/clip units, generation records and edit timelines; revisit after the paper pilot, together with C2PA/CAWG).
- Guardrail to state clearly for creative works: a record is not a "human-authored" certificate or a copyright judgment; `no_record` is never evidence of human authorship.
- **Creative test 001 (2026-12-16):** blog essay "The Giant Has Changed / 거인이 바뀌었다" on https://auctora-project.github.io (blog repo `auctora-project/auctora-project.github.io`). The author gave the ideas in one message; the AI fact-checked, outlined and wrote every sentence; the author accepted it unchanged. Findings: (1) text matching alone would show the essay as `ai_verbatim` and hide whose ideas it carries, so contribution schema **v0.3 (draft)** adds `contribution_kind` (idea / selection / expression / review / verification), `work_type`, phase `creation` and a `creative_task` vocabulary; (2) the post's contribution note first credited the AI with no ideas, while the AI had proposed three supporting arguments the author approved; corrected in session 003 (author approved; essay text unchanged); (3) the extractor dropped tool-call inputs, so text the AI wrote with tools (Docs, Write) was missing from sealed records; fixed in `extract-0.3` / `cc-capture-0.2`.

## Repository map

- `spec/` — upload schema v0.2, contribution schema v0.2 (current; v0.1 kept) and v0.3 (draft: creative works, `contribution_kind`), C2PA assertion draft
- `prompts/filter-v0.2.md` — masking prompt for a user's own AI
- `tools/auctora.py` — validate / seal (optionally `--encrypt-to`, `--objects`) / verify (`--identity` to open encrypted objects) / disclose (whole conversation or `--messages`)
- `tools/extract_claude_export.py` — extract one or many conversations from a Claude export (zip, folder or conversations.json) locally; `tools/export_links.py` — open an organization export manifest's download links in the browser
- `tools/claude_code_capture.py` + `.claude/settings.example.json` — auto-seal Claude Code sessions at SessionEnd (opt in: copy to `.claude/settings.local.json`; off by default so clones are never recorded)
- `tools/contribution_mapper.py` — map / report / check / c2pa (manuscript paragraphs ↔ sealed messages)
- `tests/` (pytest, 56 tests) and `.github/workflows/tests.yml` (CI on Ubuntu and Windows)
- `CITATION.cff`, `.zenodo.json`, `docs/RELEASE.md` — DOI release prep
- `docs/proposal-v0.2.md` — snapshot of the public proposal for the release
- `logs/` — per-session contribution summaries; `ledger/` — public ledger (hashes) and `ledger/disclosed/` (texts the author chose to publish); `ledger/objects/` is git-ignored

## Session conventions

1. Start each session by reading this file and the latest `logs/session-*.md`. The Project copy of this file (claude.ai Project "Auctora", `claude/HANDOFF.md`) can be edited from other chats: if it is newer than the repository copy, merge it in first.
2. Name claude.ai chats "Auctora — …" so monthly batch extraction can find them.
3. At session end, write `logs/session-NNN.md` (task | author | AI | AI role) and update this file's "Decisions" and "Next steps".
4. Commit as `Claude (AI, Auctora session NNN) <noreply@anthropic.com>` and say in the message that it was written at the author's direction.
5. Raw transcripts: session 001 (`9a4deb2b-b83d-40cb-896c-fb792ce52bb9`) **sealed encrypted on 2026-12-14, grade C** (82 messages, ledger head `dbac100a…`; object in the private repo). Session 002 = claude.ai chat `e7d19037-54be-4f41-b6b8-d43ded3b57c8` ("Auctora — session 002"), **closed 2026-12-16**; work continues in session 003 (`0c196f9b-77c2-40a6-b04b-6729b2425a86`). Organization exports arrive as a manifest: open it with `tools/export_links.py`, download `conversations-000.zip` in the browser, then extract with `--conversation`.
6. Run `pytest -q` before committing.
7. Cloud (claude.ai) sessions cannot create GitHub releases or push tags; the author creates releases on the web or from Claude Code on a PC.
8. **Sealing cadence (author, 2026-12-15): flexible, by unit of work, when the author has time.** A session may stay open across days; sealing an open session is fine: a later, longer snapshot keeps the earlier messages' hashes, so each snapshot adds evidence. **The AI reminds the author when a seal is due** (after a substantial unit of work, or roughly a week since the last seal). Sealing needs the author's personal PC (key, export); everything else can be done from any browser.
9. **One committing chat at a time (author, 2026-12-16).** Only one chat (or Claude Code session) commits to the repositories at a time; other open chats read and discuss only. Sessions 002 and 003 both fixed the same extraction bug within minutes, which this rule prevents. Hand over by closing the session log and updating this file.

## Next steps

- [x] Author's personal PC set up: Git, Python, jsonschema, pyrage; both repos cloned; age key generated (public key above; author to keep two backups of the secret key) (session 002)
- [x] Org settings: only Owners can change visibility, delete or transfer repositories (session 002). Private repo `auctora-ledger-private` created by the author (not checked by the AI: AI sessions deliberately have no access to it)
- [x] Confirmed originals handling and the grade A definition; `grade_for()` and the upload schema updated (session 002)
- [ ] Before disclosing sessions 001–002: list names/organizations the regex masking misses (e.g. other org names mentioned in session 002) for the author to review
- [x] Session 001 sealed encrypted (grade C) from the author's PC; key backup verified by decrypting it (session 002)
- [x] 2026-12-16 (new laptop): sealed snapshots of session 002 (182 messages), session 003 (10) and creative test 001 (8), encrypted with `extract-0.2`; ledger head `0db07ccb…` (286 entries); objects pushed to the private ledger repo
- [ ] Next seal (when the AI reminds): new export → extract the open Auctora chats (session 003 `0c196f9b-77c2-40a6-b04b-6729b2425a86`, and any new creative tests) → seal encrypted → stamp the new head
- [x] 2026-12-16: anchored head `0db07ccb…` via the opentimestamps.org web page (the `ots` CLI is unreliable on Windows); `ledger/HEAD.txt.ots` committed
- [ ] From 2026-12-17: upgrade `ledger/HEAD.txt.ots` (now for head `142a3b15…`) to the complete Bitcoin proof (opentimestamps.org → upload `.ots` with `HEAD.txt`) and commit it; after each later seal, stamp the new head the same way (git history keeps each head with its `.ots`)
- [x] Dogfood the mapper on the public proposal (first run on `extract-0.2` snapshots showed 40 of 49 `no_record` from the tool-call bug and was not published; the `extract-0.3` run is published, see below)
- [x] Proposal doc renamed to "Auctora proposal…"; TRAIL-AI added to related work (session 002)
- [x] v0.2.2 released by the author; DOI 10.5281/zenodo.25217714 (session 002)
- [ ] Move coding work to Claude Code on a PC so sessions are captured automatically (grade B); on that PC, copy `.claude/settings.example.json` to `.claude/settings.local.json` first
- [ ] Mapper v0.2: handle tracked changes/DOCX input, compare manuscript versions over time (timeline anomaly signals), and make the thresholds configurable and calibrated on real data
- [ ] By end of December: publish a pilot call; recruit 5–10 pilot users from non-sensitive fields (CS/AI, social science, meta-research); apply for Anthropic AI for Science credits
- [ ] Next week: contact 3–4 related projects (Provenrail, cowriting-editor, DraftMarks authors, AI Provenance Passport). Drafts for the author to review and send: https://claude.ai/artifact/TrXJM5UqyEFqNL3fSAuUGd (Provenrail draft saved unsent in the author's Gmail)
- [ ] January: contact Partnership on AI, C2PA (CAWG) and STM with prototype, assertion draft and early pilot data
- [ ] February: v0.3 from pilot feedback; short preprint on results
- [x] Side track: contribution schema v0.3 draft (`work_type`, `creative_task`, `contribution_kind`); creative test 001 run and recorded by hand in `examples/creative-test-001.contribution.json` (grade D) (session 003)
- [x] 2026-12-16: re-sealed sessions 001 (82 messages), 002 (206, final), 003 (14) and creative test 001 (20) with `extract-0.3` (keeps tool-call inputs); ledger head `142a3b15…` (612 entries), stamped on opentimestamps.org; objects in the private repo. The earlier `extract-0.2` snapshots stay in the ledger
- [x] Mapper writes v0.3 records with `report --work-type`; creative test 001 record is now grade C (`examples/creative-test-001.contribution.json`: mapper found 17/17 paragraphs nearly verbatim AI text; idea/selection/verification lines added by hand from the sealed messages); blog note updated (session 003)
- [x] Mapper 0.2 on the public proposal (session 003): 47 of 49 paragraphs nearly verbatim AI text; p1 (byline, likely rendered from the doc's date/author blocks) and p49 (source list) partly matched; the author states he made no direct edits. Matrix in `docs/proposal-v0.2.matrix.md`, record in `examples/proposal-v0.2.contribution.json` (expression grade C; idea/selection lines grade D from the session logs). Mapper 0.2 fixed two flaws found on this run: AI edits made with find-and-replace looked like human revisions, and later quotations were listed as evidence
- [ ] Mapper: explain partial matches (show uncovered words) so cases like p49 can be checked; skip byline/metadata lines; cite the messages where ideas and decisions were made (by index) instead of the session logs
- [ ] Later: video works (spec draft after the paper pilot)
- [ ] Later: medical/patient-data use (HIPAA review, server-side PHI filtering)
- [ ] Add "signed single-conversation export" as the first ask to AI providers
- [x] v0.2.1 released (security fix, encrypted sealing, disclosure); concept DOI 10.5281/zenodo.25151873 in README/CITATION.cff (session 002)
- [x] Repo made public; v0.2.0 released by the author on GitHub; Zenodo DOI 10.5281/zenodo.25151874 (session 002)
- [x] Author review of session-002 decisions (all four approved as proposed)
- [x] Proposal updated to v0.2 (author accepted all six suggested edits) and snapshotted as `docs/proposal-v0.2.md`
- [x] Author name and ORCID in `CITATION.cff` and `.zenodo.json` (session 002)
- [x] Contribution mapper v0 (session 002)
- [x] Align contribution schema with STM's 9 categories and a C2PA assertion draft (session 002)
- [x] Tests and CI (session 002)
