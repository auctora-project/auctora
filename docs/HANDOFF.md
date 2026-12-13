# Handoff

Read this first when picking up Auctora in a new session (human or AI).

## What Auctora is

An open, field-agnostic system that turns real AI conversation logs into a verifiable record of who did what — humans and AI models/agents — in research papers. Principle: **transparency, not detection**. Sealing proves records weren't changed; it never claims completeness.

- Public proposal (draft for comment): https://claude.ai/artifact/WZAtPvGPHLULz5tA31rp1v
- Internal planning notes (Korean): https://claude.ai/artifact/1HKtqZbRcCK4ZYCC4m2w6v

## Decisions so far (session 001, 2026-12-13)

- Name: **Auctora** (Latin *auctor*). Rename later if a conflict appears. Earlier names dropped: CoAuthorLog (implies AI authorship), Provenote, ProvTrail, Handprint (existing marks/products).
- Strategy: release openly as an individual first (prototype + proposal), then contact partners. Start in the US, field-agnostic. Position as an AI-contribution extension aligned with **C2PA**; approach via **Partnership on AI**, NISO, STM, preprint servers; AI companies as sponsors with conflict-of-interest safeguards (no controlling sponsor, guaranteed academic/publisher seats, open spec and code). Hand over to a neutral multi-stakeholder body later.
- Collection phases: (1) user-filtered or script-masked uploads → (2) server-side filtering and real-time capture → (3) native workspace calling models via API. Records stored append-only, hash-chained, timestamp-anchored.
- Verification grades: A native+matched, B real-time capture, C after-the-fact upload, D self-report/AI summary. Transparency score rewards better capture routes.
- Multi-AI attribution: each model/agent is its own contributor; relations (built_on, revised, reviewed, verified, rejected, delegated_to); `human_oversight` can be `none`.
- Known related work to collaborate with: cowriting-editor, AI Provenance Passport (JMIR), NeurIPS 2026 "submit the transcripts" paper, Provenrail, Nibtrace, Writion, CreditMap.
- Dogfooding: this project records its own human–AI contributions. Assessments stay **open for community review**; the author does not finalize them.

## Repository map

- `spec/` — upload schema v0.2, contribution schema v0.1
- `prompts/filter-v0.2.md` — masking prompt for a user's own AI
- `tools/auctora.py` — validate / seal / verify
- `tools/extract_claude_export.py` — extract one or many conversations from a Claude export locally
- `tools/claude_code_capture.py` + `.claude/settings.json` — auto-seal Claude Code sessions at SessionEnd
- `logs/` — per-session contribution summaries; `ledger/` — sealed records

## Session conventions

1. Start each session by reading this file and the latest `logs/session-*.md`.
2. Name claude.ai chats "Auctora — …" so monthly batch extraction can find them.
3. At session end, write `logs/session-NNN.md` (task | author | AI | AI role) and update this file's "Decisions" and "Next steps".
4. Commit as `Claude (AI, Auctora session NNN) <noreply@anthropic.com>` and say in the message that it was written at the author's direction.
5. Pending raw transcripts: session 001 = claude.ai conversation `9a4deb2b-b83d-40cb-896c-fb792ce52bb9` (extract at month end with `--conversation`).

## Next steps

- [ ] Month end: export, extract session 001, seal into `ledger/` (raises it to grade C); anchor `ledger/HEAD.txt` with OpenTimestamps
- [ ] Move coding work to Claude Code on a PC so sessions are captured automatically (grade B)
- [ ] Contribution mapper v0: link manuscript paragraphs to sealed messages; produce the matrix and a disclosure statement
- [ ] Align contribution schema with STM's 9 categories and a C2PA assertion draft (v0.2)
- [ ] Publish proposal + spec on Zenodo for a DOI
- [ ] Recruit 5–10 pilot users; apply for Anthropic AI for Science credits
- [ ] Contact Partnership on AI and C2PA with prototype and pilot data
- [ ] Add "signed single-conversation export" as the first ask to AI providers
