# Auctora proposal: open AI contribution records for research

Dec 13, 2026 · Haeseong Han ([ORCID 0009-0004-4982-1886](https://orcid.org/0009-0004-4982-1886))

> Snapshot of the living draft (comment version: https://claude.ai/artifact/WZAtPvGPHLULz5tA31rp1v), taken for release v0.2.0. Drafted largely by Claude (Anthropic) at the author's direction; see the development log at the end and `logs/`.

*Working name. Draft for public comment.*

## Summary

Auctora (from Latin auctor, the one who originates or completes a work) is an open, field-agnostic system that turns researchers' actual AI conversation logs into a verifiable record of what the AI did and what the authors did, section by section, in any scholarly paper.

- **Input:** dated AI conversation logs (ChatGPT, Claude, Gemini and others) plus manuscript versions.
- **Output:** a contribution matrix the authors confirm, journal-ready AI disclosure statements, and a tamper-evident record that editors and reviewers can verify.
- **Goal:** make honest, evidence-backed disclosure easy, not police hidden AI use.
- **Ask:** we are releasing an open prototype and data specification, and seek academic, publishing, infrastructure and AI-industry partners to develop it into a neutral, multi-stakeholder standard.

## The problem

Journals now require AI disclosure, but authors have no practical way to produce an accurate, checkable account of it.

- **Policy is widespread.** ICMJE added a dedicated AI section to its recommendations in January 2026, asking authors to state which tool was used and for what purpose ([ICMJE](https://icmje.acponline.org/recommendations/browse/artificial-intelligence/)). STM published a nine-category classification of AI use in manuscript preparation in 2025 ([STM](https://niso.org/niso-io/2025/09/stm-releases-recommendations-classification-ai-use-manuscript-preparation)).
- **Practice lags.** One 2026 analysis found about 70% of journals have an AI policy, yet only about 0.1% of 75,000 recent papers explicitly disclosed AI use ([Enago](https://www.enago.com/responsible-ai-movement/resources/publisher-ai-policies-disclosure-rules-authors/)).
- **Preprint servers are tightening.** arXiv now suspends authors for a year when submissions show incontrovertible evidence of unchecked LLM output, such as hallucinated references ([CERN Courier](https://cerncourier.com/a/arxivs-one-strike-rule-on-ai/)).

Existing tools each cover part of the gap:

| Approach | Examples | Limitation |
| --- | --- | --- |
| Self-report forms and statement generators | AI Usage Cards, DAISY, publisher generators | Rely on memory; no evidence; not section-level |
| In-document writing replay | Grammarly Authorship | Sees only text typed in the editor, not ideas and analysis from external chatbots |
| Provenance ledgers (research) | CreditMap, IBM AI Attribution Toolkit | Prototypes or vocabularies without a researcher-facing workflow |

Closely related efforts we intend to build on and collaborate with, not compete against:

- **cowriting-editor** (open source): an editor that keeps a hashed log of AI use and is adding import of ChatGPT and Claude.ai exports into its disclosures ([GitHub](https://github.com/dozwa/cowriting-editor/issues/4)).
- **AI Provenance Passport**: a proposed machine-readable, versioned, risk-proportionate AI record for scientific publishing ([JMIR preprint](https://preprints.jmir.org/preprint/107161)).
- **"What if we all just submit the transcripts?"**: a NeurIPS 2026 paper on provenance and auditability for AI-native research ([NeurIPS](https://neurips.cc/virtual/2026/166234)).
- **Writing-process records outside academia**: Nibtrace (hash-chained writing sessions in WordPress) and Writion (third-party development records for creative work) ([Nibtrace](https://wordpress.org/plugins/nibtrace-human-written/), [Writion](https://writion.co.nz)).
- **Writing-app authorship records**: [Skeleton Draft](https://www.producthunt.com/p/skeleton-draft/writers-shouldn-t-have-to-prove-they-re-human) records every AI action and can export an authorship document comparing user-authored and AI-assisted material; [Emboss in Ellipsus](https://help.ellipsus.com/article/emboss) shares an opt-in writing history and states plainly that it is not an AI detector.
- **Authorship marking in editors**: [iA Writer](https://ia.net/writer/support/editor/authorship) attributes text to authors, including AI, and detects conversations pasted from ChatGPT.
- **Showing the process to readers**: [DraftMarks](https://arxiv.org/abs/2509.23505) (Stanford, arXiv 2025) turns human–AI interaction logs into familiar editing marks so readers can see how a co-written text came about.
- **Reporting AI-mediated evidence**: [TRAIL-AI](https://preprints.jmir.org/preprint/114922) (JMIR preprint) proposes a reporting framework for how AI-mediated processes shape evidence selection and reasoning in scientific work.
- **Agent audit trails**: Provenrail (signed, hash-chained records of AI agent calls), whose stated principle "completeness is never claimed" matches ours ([Provenrail](https://pypi.org/project/provenrail/)).

Our specific contribution is the combination: cross-tool conversation logs, section-level mapping to manuscripts, explicit verification grades, and a path to a C2PA-aligned standard.

No widely used system yet builds disclosure from the actual conversation logs, maps them to manuscript sections, and lets third parties verify the record.

## Principles

1. **Transparency, not detection.** The system shows how well a paper's process is documented. It does not claim to prove the absence of AI use, and it does not use AI-text detectors, which misfire often, especially on non-native English writing.
2. **Authors decide and remain responsible.** The system proposes; authors confirm. Responsibility for content stays with the human authors, as journal policies require.
3. **Task-level, not a single percentage.** Contributions are recorded per task and level, because one number cannot capture intellectual work.
4. **Privacy first.** Patient data, third-party personal data, secrets and confidential manuscripts are masked before storage. Full logs stay private; only summaries and hashes are shared. Authors may choose to disclose more, in verifiable form: only the messages a contribution line cites as evidence, or a reviewed, masked full transcript. Because every message is hashed when sealed, anyone can check that disclosed text matches the sealed record. This project discloses its own transcripts so that its contribution assessments can be reviewed.
5. **Open and neutral.** Open-source code, an open data specification, and multi-stakeholder governance in which no single company controls the standard.

## How it works

1. **Capture.** Conversation logs arrive through one of several routes: a filtered upload of an official export, a Claude connector (MCP) or browser extension that records in real time, or, later, a native workspace that calls models via API.
2. **Filter.** Sensitive spans are replaced with tags (e.g. `[PATIENT_NAME]`, `[SECRET]`, `[CONFIDENTIAL]`), following the 18 HIPAA identifiers for patient data. Research content and AI responses are kept, since they are the evidence.
3. **Map.** Each manuscript paragraph is linked to the messages that shaped it, showing where an idea first appeared and how much an AI draft was edited. Each paragraph is labelled as nearly verbatim AI text, AI text revised afterwards, partly based on AI text, the author's own text, or no matching record. A paragraph with no matching record is never counted as human-written.
4. **Record.** Authors confirm a contribution matrix: task (STM's nine categories, aligned with CRediT) by level (none, assisted, shared, led). The AI-proposed and author-confirmed values are both kept.
5. **Seal.** Records are append-only and hash-chained; the chain head is anchored daily to an external timestamp (RFC 3161 or OpenTimestamps), so even the operator cannot rewrite history unnoticed.
6. **Report.** Authors get journal-specific disclosure statements and a shareable report with a verification link. Editors see the record's grade, coverage and any timeline gaps the authors have explained.

**Timeline analysis.** Overlaying dated logs on manuscript snapshots flags sections that need explanation: large jumps between versions with no recorded conversation, polished text pasted in without prior development, or ideas that appear in the manuscript before the conversation that supposedly produced them. These are prompts for author explanation, not accusations; offline thinking, colleague discussion and reuse of one's own earlier work are common, legitimate causes.

**Snapshot reminders.** The system prompts authors to save a manuscript snapshot after AI sessions, after large edits, and weekly for active projects.

**Multiple AIs and AI-only work.** Contributors are not split into just "human" and "AI". Each model or agent is its own contributor (e.g. one model drafts, another reviews, an agent delegates to a sub-agent), with typed relations between contributions: built on, revised, reviewed, verified, rejected, delegated to. Every record also states a human-oversight level — full, partial, final review only, or none — so fully AI-produced research, as accepted by venues such as aiXiv, can be described with the same format.

## Verification grades and transparency score

Every record carries a grade that states how much of it can be independently checked.

| Grade | Conditions |
| --- | --- |
| A | Captured in real time, timestamp-anchored, and matched against the provider's official export |
| B | Captured in real time and timestamp-anchored, not yet matched |
| C | Uploaded after the fact (e.g. user-filtered export) |
| D | Self-reported form only |

The transparency score summarizes how thoroughly a paper is documented, not how honest the authors are:

- **Capture route:** native workspace and connectors score higher than after-the-fact uploads.
- **Snapshot regularity:** regular manuscript snapshots versus a single one at submission.
- **Export match:** agreement between real-time capture and official exports.
- **Explained share:** the proportion of the manuscript traceable to recorded sources (e.g. "82% explained"); unexplained paragraphs are marked as such.
- **Resolved flags:** timeline gaps the authors have explained.

Because easier routes earn higher scores, the score itself nudges authors toward better documentation without mandates.

## What it cannot do

We state these limits openly, because a record that overclaims would damage trust more than no record at all.

- **It cannot prove a negative.** Use of unconnected accounts, other AI tools, or another device is invisible to the system.
- **It cannot catch retyping.** An author who reads an AI answer elsewhere and types it in by hand produces text indistinguishable from their own. Typing-pattern analysis could raise weak signals but is easy to evade, error-prone and intrusive, so it is not a core feature.
- **Immutability is not completeness.** Sealing proves a record was not changed after capture, not that everything was captured. Reports therefore always state capture routes and coverage.

These boundaries are handled the way conflict-of-interest disclosure already is: author attestation, co-author confirmation, journal policy, and sanctions on discovery. The system's value is giving honest authors strong evidence, including protection when they are wrongly suspected of undisclosed AI use.

## Data format and C2PA alignment

The record format is designed so it can become an extension of an existing provenance standard rather than a competing one.

- **C2PA** is the open standard for tamper-evident provenance metadata, hosted as a Linux Foundation project, with Adobe, Google, Microsoft, OpenAI and others on its steering committee ([C2PA](https://c2pa.org/openai-joins-c2pa-steering-committee/)). OpenAI has said it is extending its provenance work beyond images and, in the EU, to text ([OpenAI](https://openai.com/index/advancing-content-provenance)).
- **Our proposal:** carry the contribution record in a manuscript's C2PA manifest as a custom assertion (provisionally org.auctora.contribution) beside the standard c2pa.actions entry. By default the assertion embeds the record's hash, a summary (AI contributors, STM categories, human oversight, weakest evidence grade) and the ledger head, not the full record, so assessments still under review are not fixed into a final PDF. Scholarly text can then carry provenance the same way media files do.
- **Vocabulary:** STM's nine AI-use categories and CRediT roles, so publishers can map records directly onto their own policies.

Upload format v0.2 (abbreviated):

```json
{
  "schema_version": "0.2",
  "project_id": "",
  "source": { "tool": "", "model": "", "conversation_id": "", "exported_at": "" },
  "processing": { "filtered_by": "user_ai", "capture": "export", "prompt_version": "0.2", "part": 1, "total_parts": 1 },
  "messages": [
    { "index": 1, "role": "user", "timestamp": null, "content": "", "redactions": {} }
  ],
  "redaction_summary": {}
}
```

The full upload schema, tag list and filtering prompt, the contribution schema v0.2 (STM categories, CRediT roles, evidence linked to sealed messages), the contribution mapper and the draft C2PA assertion are published in the repository.

## Roadmap

Each phase moves filtering and capture closer to the system, raising the default grade while keeping every earlier route available.

1. **Phase 0 — Open release.** Prototype, specification and this proposal published openly (code on GitHub, documents with a DOI on Zenodo). The author's own papers serve as the first worked examples.
2. **Phase 1 — User-filtered upload (grade C).** Authors run a published filtering prompt in their own AI on an official export and upload the resulting JSON. Because the sensitive content was already in that AI conversation, this adds no new exposure. The server stores it append-only, validates the format, counts tags and checks for leftover identifiers.
3. **Phase 2 — Server-side filtering and real-time capture (grade B).** Browser-side masking, then a server model; raw logs are kept only as hashes. Claude connector and browser extension for real-time capture. Requires privacy review (HIPAA, GDPR and others) and data-processing agreements with model providers.
4. **Phase 3 — Native workspace (grade A).** A manuscript editor with built-in chat to multiple models via API; every message and version is recorded automatically.
5. **Phase 4 — Standardization and integration.** Contribution assertion proposed through C2PA and NISO; pilots with preprint servers and journal submission systems; signed conversation exports from AI providers.

## Governance and sponsorship

The project aims for a neutral, multi-stakeholder home, modeled on how C2PA and openRxiv are run.

- **Home:** an open-source project under a neutral foundation (as C2PA is under the Linux Foundation) or an independent 501(c)(3) nonprofit (as openRxiv became for bioRxiv and medRxiv).
- **Diversified funding:** openRxiv was deliberately designed to draw on multiple funders to protect its independence ([BMJ Group](https://bmjgroup.com/openrxiv-launch-to-sustain-and-expand-preprint-sharing-in-life-and-health-sciences/)). We follow the same rule.

| Stakeholder | Role |
| --- | --- |
| AI companies | Sponsorship, API access, signed conversation exports, connector support |
| Publishers and editors | Policy mapping, journal integration, pilot venues |
| Scholarly infrastructure | Preprint servers, persistent identifiers, metadata standards |
| Academia | Research integrity expertise, evaluation studies, pilot users |
| Foundations | Core funding for neutral operation |

**Conflict-of-interest safeguards.** AI companies are both natural sponsors and the subject of the disclosures, so:

- No single sponsor provides a controlling share of funding or holds a veto.
- Academic and publishing members hold guaranteed seats on the steering body.
- The specification and code remain open, so any party can audit or fork them.

## Call for collaborators

We welcome comments on this draft and are looking for:

- [ ] Researchers in any field willing to pilot the prototype on a real paper
- [ ] Research-integrity and meta-research scholars to co-design evaluation
- [ ] Editors and publishers to test disclosure statements against their policies
- [ ] Preprint servers and metadata organizations to explore integration
- [ ] AI companies to support API access, connectors and signed exports
- [ ] Privacy and legal advisors (HIPAA, GDPR)

Comment directly on this document or open an issue in the repository.

## Appendix: development log (dogfooding)

This project records its own human–AI contributions using its own method. Each working session is logged here and, once exported, its raw conversation is stored in the repository.

### Session 1 — 2026-12-13, Claude (Opus 5.5), claude.ai

Record grade: **D** (AI-written summary, not finalized by the author) until the raw conversation export is attached and sealed, which raises it to **C**.

| Task | Author | AI | AI role |
| --- | --- | --- | --- |
| Problem and concept | Proposed a site that stores AI vs. author contributions from conversation history | — | None |
| Landscape and policy research | Requested it; chose the US and field-agnostic focus | Searched and summarized tools, policies, archives, standards bodies | Led |
| Capture and immutability design | Required automatic saving via Claude connector and tamper-proof storage | Proposed hash chain, WORM storage, external timestamp anchoring, export cross-check | Shared |
| Limits analysis | Identified loopholes: other sessions/AIs, manual retyping | Framed "transparency, not detection", verification grades, explained share | Shared |
| Timeline anomaly analysis | Proposed flagging sudden progress and work with no AI conversation | Listed signals, preconditions (snapshots) and false-positive causes | Assisted |
| Phases and incentives | Set phases (user-filtered upload → server filtering → API workspace), reminders, connector incentives, transparency score | Specified tags, JSON schema, filtering prompt, legal risks | Shared |
| Strategy and governance | Chose release-first, US start, broad scope, AI-company sponsors, handover to a consortium | Proposed C2PA/PAI positioning, stakeholder map, conflict-of-interest safeguards | Shared |
| Writing | Reviewed direction (detailed edits pending) | Drafted the internal plan and this proposal | Led |

Status: open for community review. Anyone may assess and propose corrections to this matrix against the raw transcript once it is attached; the author has deliberately not finalized it.

### Session 2 — 2026-12-13, Claude (Opus 5.5), claude.ai with a cloud workspace

Record grade: **D** (AI-written summary, not finalized by the author) until the raw conversation export is attached and sealed, which raises it to **C**.

| Task | Author | AI | AI role |
| --- | --- | --- | --- |
| Choosing the work | Picked all four options offered: tests, schema v0.2, mapper, DOI prep | Proposed the options from the next-steps list | Shared |
| Tests and CI | Selected the task | Found the session-1 tests missing; wrote 37 tests and CI | Led |
| Capture bug fix | — | Found and fixed tool output being recorded as the human's messages | Led |
| Contribution schema v0.2 and C2PA draft | Selected the task; approved the design decisions | Added STM categories, CRediT roles, linked evidence; drafted the C2PA assertion | Led |
| Contribution mapper v0.1 | Selected the task; approved "no record is not human authorship" | Designed and wrote the paragraph mapper | Led |
| Release preparation | Supplied name and ORCID; chose to review the proposal before release | Wrote citation and Zenodo metadata; proposed these edits | Shared |

The author approved the four design decisions as recommended, on explanations and options the AI wrote. Status: open for community review.

## Sources

- [ICMJE — Use of AI in Publishing](https://icmje.acponline.org/recommendations/browse/artificial-intelligence/)
- [STM — Classification of AI Use in Manuscript Preparation](https://niso.org/niso-io/2025/09/stm-releases-recommendations-classification-ai-use-manuscript-preparation)
- [Enago — Publisher AI policies and disclosure practice (2026)](https://www.enago.com/responsible-ai-movement/resources/publisher-ai-policies-disclosure-rules-authors/)
- [CERN Courier — arXiv's one-strike rule on AI](https://cerncourier.com/a/arxivs-one-strike-rule-on-ai/)
- [AI Usage Cards](https://aicards.uni-goettingen.de/what-are-ai-usage-cards/)
- [DAISY (arXiv 2604.02760)](https://arxiv.org/html/2604.02760v1)
- [Grammarly Authorship](https://www.grammarly.com/blog/academic-writing/grammarly-authorship/)
- [CreditMap (ICML 2026)](https://icml.cc/virtual/2026/73562)
- [IBM AI Attribution Toolkit](https://www.research.ibm.com/blog/AI-attribution-toolkit)
- [C2PA — OpenAI joins steering committee](https://c2pa.org/openai-joins-c2pa-steering-committee/)
- [OpenAI — Advancing content provenance](https://openai.com/index/advancing-content-provenance)
- [BMJ Group — openRxiv launch](https://bmjgroup.com/openrxiv-launch-to-sustain-and-expand-preprint-sharing-in-life-and-health-sciences/)
- [cowriting-editor — import of ChatGPT and Claude.ai exports (GitHub issue)](https://github.com/dozwa/cowriting-editor/issues/4)
- [AI Provenance Passport (JMIR preprint)](https://preprints.jmir.org/preprint/107161)
- [What if we all just submit the transcripts? (NeurIPS 2026)](https://neurips.cc/virtual/2026/166234)
- [Provenrail — signed, hash-chained records of AI agent calls](https://pypi.org/project/provenrail/)
- [Nibtrace — Human-Written Proof of Authorship (WordPress plugin)](https://wordpress.org/plugins/nibtrace-human-written/)
- [Writion — creative provenance records](https://writion.co.nz)
- [CRediT — Contributor Roles Taxonomy (ANSI/NISO Z39.104-2022)](https://credit.niso.org/)
- [C2PA Technical Specification 2.2](https://c2pa.org/specifications/specifications/2.2/specs/C2PA_Specification.html)
- [IPTC Digital Source Type vocabulary](https://cv.iptc.org/newscodes/digitalsourcetype/)
- [Skeleton Draft — Writers shouldn't have to prove they're human](https://www.producthunt.com/p/skeleton-draft/writers-shouldn-t-have-to-prove-they-re-human)
- [Ellipsus — Emboss](https://help.ellipsus.com/article/emboss)
- [iA Writer — Authorship](https://ia.net/writer/support/editor/authorship)
- [DraftMarks: Enhancing Transparency in Human-AI Co-Writing Through Interactive Skeuomorphic Process Traces (arXiv 2509.23505)](https://arxiv.org/abs/2509.23505)
- [TRAIL-AI Reporting Framework for AI-Mediated Evidence and Scientific Provenance (JMIR preprint 114922)](https://preprints.jmir.org/preprint/114922)
