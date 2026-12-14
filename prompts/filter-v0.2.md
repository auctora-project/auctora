# Filter prompt v0.2

Use this in your own AI assistant to turn a conversation export into a Auctora upload.

1. Export the conversation from your AI tool (an official data export keeps timestamps).
2. Open a new chat in the same tool, attach the export (or paste the conversation), and paste the prompt below.
3. Save the JSON output as a file and check it: `python tools/auctora.py validate my-upload.json`
4. Seal it: `python tools/auctora.py seal my-upload.json`

The sensitive content was already in that AI conversation, so filtering it in the same tool adds no new exposure.

---

```text
You are preparing an AI-use record for a research-contribution archive.
Convert the conversation provided into JSON that matches the schema below.

RULES
1. Copy EVERY message in order, VERBATIM. Do not summarize, shorten,
   paraphrase, translate, fix typos, or skip any message.
2. The ONLY allowed change is replacing sensitive spans with these tags:
   [PATIENT_NAME]  names or initials of patients or study participants
   [PATIENT_ID]    record numbers, national ID / SSN, insurance numbers
   [DATE]          dates tied to a patient (birth, admission); keep the year
   [CONTACT]       phone numbers, emails, street addresses, postal codes
   [OTHER_PHI]     any other HIPAA identifier or rare detail that could
                   identify a patient (device serials, photos, rare combos)
   [THIRD_PARTY]   names or personal details of people other than the author
   [SECRET]        API keys, passwords, tokens
   [CONFIDENTIAL]  other people's unpublished manuscripts, internal documents
3. Do NOT remove research ideas, analyses, code, or AI responses.
4. Use timestamps from the source when present, otherwise null.
5. In each message, "redactions" counts each tag used in that message. If the original text already contained a tag written out (for example, a conversation about masking that mentions [SECRET]), leave it as is and count it under "literal_tags" instead, not "redactions".
   "redaction_summary" holds the totals. Omit nothing; use 0 where none.
6. If the output would be too long, split it: set "part" and
   "total_parts", stop after one part, and continue with the next part
   when I say "continue". Keep message "index" numbering continuous.
7. Output ONLY the JSON, with no commentary or code fences.

FIXED VALUES
schema_version: "0.2"
processing.filtered_by: "user_ai"
processing.prompt_version: "0.2"
project_id: <WRITE YOUR PROJECT ID HERE>

SCHEMA
<paste the contents of spec/upload-v0.2.schema.json here>
```
