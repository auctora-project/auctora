# Session 001 — 2026-12-13

- Tool: Claude (claude.ai), model Claude Opus 5.5
- Raw transcript: **pending** — to be exported, filtered with `prompts/filter-v0.2.md` and sealed into `ledger/`
- Record grade: D (this AI-written summary) → C once the transcript is sealed
- Status: **open for community review.** The author has deliberately not finalized this assessment. Compare it with the transcript and open an issue if you disagree.

## Contribution matrix

| Task | Author | AI | AI role |
|---|---|---|---|
| Problem and concept | Proposed a site that stores AI vs. author contributions from conversation history | — | None |
| Landscape and policy research | Requested it; chose the US and field-agnostic focus | Searched and summarized tools, policies, archives, standards bodies | Led |
| Capture and immutability design | Required automatic saving via Claude connector and tamper-proof storage | Proposed hash chain, WORM storage, external timestamp anchoring, export cross-check | Shared |
| Limits analysis | Identified loopholes: other sessions/AIs, manual retyping | Framed "transparency, not detection", verification grades, explained share | Shared |
| Timeline anomaly analysis | Proposed flagging sudden progress and work with no AI conversation | Listed signals, preconditions (snapshots), false-positive causes | Assisted |
| Phases and incentives | Set phases (user-filtered upload → server filtering → API workspace), reminders, connector incentives, transparency score | Specified tags, JSON schema, filtering prompt, legal risks | Shared |
| Strategy and governance | Chose release-first, US start, broad scope, AI-company sponsors, consortium handover, open community review | Proposed C2PA/PAI positioning, stakeholder map, conflict-of-interest safeguards; found closely related projects | Shared |
| Multi-AI attribution | Proposed assessing contributions between AIs, including work with no human involvement | Designed contributor/relation model and `human_oversight` field in `spec/contribution-v0.1.schema.json` | Shared |
| Recording workflow | Asked whether exporting the whole organization each time was sustainable; asked for batch extraction and automatic capture | Built single/batch export extractor and a Claude Code SessionEnd hook that seals transcripts automatically (grade B) | Shared |
| Naming | Delegated the choice; flagged that "Handprint" was likely trademarked; approved "Auctora" | Proposed names, checked conflicts (dropped CoAuthorLog, Provenote, ProvTrail, Handprint); proposed "Auctora" | Shared |
| Code (v0.2 prototype) | Asked to move fast on the next steps | Wrote schema, prompt, CLI and tests | Led |
| Writing | Reviewed direction | Drafted the internal plan, the public proposal and this repository | Led |

## Decisions recorded

- Release publicly as an individual first, then contact partners.
- Store records in a database from the start; filtering moves from the user's AI to the server to a native workspace over three phases.
- Keep contribution assessments open for others to review against the raw transcript.
