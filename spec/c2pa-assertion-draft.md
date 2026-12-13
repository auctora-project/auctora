# Draft: Auctora contribution assertion for C2PA manifests

Status: **draft for discussion (v0.1, 2026-12-13).** Nothing here has been reviewed by C2PA. The label below is provisional until the project has its own domain.

## Why

C2PA manifests already say *that* an asset was made or edited with generative AI (`c2pa.actions` with an IPTC `digitalSourceType`). They do not say *who did which part* of a scholarly work, how different AI models handed work to each other, or where the underlying conversation records are. Auctora's contribution record carries that. This draft packages it as a custom C2PA assertion so a manuscript PDF can carry it inside its Content Credentials.

## Placement

A manuscript's manifest would contain:

1. **`c2pa.actions`** (standard, required). One `c2pa.created` or `c2pa.edited` action. When any AI contributor has level `shared` or `led` on manuscript content, set `digitalSourceType` to `http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia`; list AI contributors as `softwareAgent`s.
2. **`org.auctora.contribution`** (custom, this draft). The Auctora contribution record v0.2, as JSON, with the fields below.

C2PA labels for third-party assertions use reverse-domain notation. `org.auctora` is a placeholder; it changes if the project's domain differs.

## Assertion body

```json
{
  "schema": "https://auctora.example/spec/contribution-v0.2.schema.json",
  "record_sha256": "<sha256 of the canonical contribution record>",
  "record": { "...": "contribution record v0.2, or omitted if only the hash is embedded" },
  "ledger": { "head": "<64 hex>", "location": "<url>", "anchors": ["HEAD.txt.ots"] },
  "summary": {
    "human_oversight": "full",
    "review_status": "open_for_review",
    "ai_contributors": [ { "id": "claude-1", "model": "claude-opus-5-5" } ],
    "stm_categories": ["drafting", "language_editing"],
    "weakest_evidence_grade": "C"
  }
}
```

- **Embed the hash, optionally the record.** Embedding only `record_sha256` keeps the manifest small and avoids putting review-stage assessments into a final PDF; the record itself lives next to the ledger.
- **The ledger head binds the record to sealed conversations.** A validator can fetch the ledger, run `auctora.py verify`, check the head against the external timestamp, and follow each `evidence` entry to a sealed message.
- **Grades travel with the claim.** `weakest_evidence_grade` stops a well-sealed record from lending credibility to self-reported lines.

## Semantics that must not be lost

- Sealing proves records were not changed after capture. It does not prove the records are complete. Validators must not present a valid Auctora assertion as "no other AI was used".
- `review_status` other than `confirmed` means the assessment is still open; validators should show that.
- C2PA validates integrity, not judgments (C2PA spec: specifications should not judge provenance data as good or bad). Auctora levels (`assisted`/`shared`/`led`) are claims by the proposer, not validated facts.

## Generating it

```bash
python tools/contribution_mapper.py c2pa contribution.json --out assertion.json
```

This writes the unsigned assertion body. Signing it into a PDF needs a C2PA SDK (e.g. `c2patool`) and a signing certificate; that step is out of scope for the prototype.

## Open questions for C2PA / CAWG

1. Should this live under CAWG (Creator Assertions Working Group) next to `cawg.identity`, so that human contributors can be bound to verified identities?
2. Is one assertion per manuscript enough, or should each AI contributor appear as a separate `c2pa.actions` entry with its own `softwareAgent`?
3. How should a later, community-corrected record supersede an earlier one in an already-published PDF (update manifest)?
