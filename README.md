# Woodyland Studio — Sprint 01
Local-first runnable development checkpoint. Python 3.11+; no dependencies or API keys. Run:
`python app.py`
Open http://127.0.0.1:8787 in your local browser.
Tests: `python -m unittest discover -s tests -v`.

Implemented: local-only HTTP API, SQLite persistence, immutable uploaded bytes, exact content hash duplicate detection, source provenance, permission/collection tags, rule-based filename category suggestion, manual review, search/filter, two LIMITED reference records and original-photo evidence linking. No client photos bundled. No automatic reference locking. File header detection is lightweight, not full decoder/security validation; upload limit 25 MB. Do not expose this development server to a network or public internet. The permission fields are metadata, not multi-user access control.

Not implemented: cloud sync, AI image/video analysis, identity recognition, product feature extraction, auth/authorization, production job/QA/export pipeline, provider costs, automatic publishing, true attachment verification. The next sprint should implement a versioned API contract for vision proposals with manual acceptance, and authenticated cloud storage adapter migration. Keep actual attachment QA on HOLD until real photos are supplied. All prior brand decisions remain authoritative.

Architecture recommendation: retain local tool for development; migrate persistent tables to Postgres and private object storage when production hosting/auth is chosen. No paid providers, GitHub repository or deployment created. Current implementation is intentionally small and portable; production framework selection remains open.

## Codex handoff
Open this folder in Codex or commit to a new private repository. Read AGENTS.md. Run tests, then work in incremental slices with a founder review per sprint. Do not invent missing project assets or claim external integrations. 

## Sprint 02 — Registration queue (current checkpoint)
The local API now stores immutable proposal snapshots and explicit accept/reject decisions. After reviewing an original photo as Product, select Propose registration. The baseline uses filename metadata only; inspect the displayed original manually, enter the family, exact variant, visible component sequence and unresolved features, then register as LIMITED or reject with a reason. A rejected proposal can be revised with a new proposal revision. Accepted proposals cannot be resubmitted; an unresolved attachment is always unknown. Registration links the source fingerprint and decision but does not automatically verify any camera view. No merge, lock or commercial clearance is implemented. New registered references reject evidence from a different collection name; this is a local integrity check, not privacy/access control. Existing seed records have no confirmed collection mapping.

### API
- GET /api/proposals — persisted proposals and decision history
- POST /api/proposals — asset_id, original image must already be reviewed as Product
- POST /api/proposal-decision — id, action (accept/reject), family, variant, observations, unknowns, note
- Existing Asset Inbox endpoints remain compatible.

### Next implementation checkpoint (proposal)
Build reference review with explicit source views and ordered component inventory, independent QA and founder approval; preserve LIMITED and HOLD for B4/P02 until the real photos are validated. Add source-collection access control and permission revocation behavior before external integrations. A provider adapter must output the same versioned proposal contract with source references, unknowns and no assumed observations; benchmark before spending. Use this local baseline as the test fixture. No model calls or external services in this sprint.

## Sprint 03 — Product Intelligence & independent QA
Open /references (or the link in Asset Inbox). New module prl.py creates additive
tables; existing Sprint 02 records and data remain. Refer to SPRINT03_VALIDATION.md
for founder decisions and UAT. Manual photo-region annotations with numbered
markers and local crop previews; ordered records; generic metadata library;
confirmed source views; versioned lock; contextual host checks; review history
and two-retry limit. Current approval eligibility is recalculated. This remains
human-attested QA; no vision/generation model is connected, no automatic merge
or publishing. See limitations in the validation guide.

## Sprint 04 — Guided creative workspace
Open / for the new minimal home; /inbox preserves the complete Asset Inbox.
Select existing assets or upload originals, fill five guided prompts and create a
local concept/caption template. Save draft revisions and direction-only approval.
Manually add upcoming campaigns and link projects. Brand Book /brand-book and
Visual Book /visual-book are distinct read-only summaries; private assets not bundled.
See SPRINT04_BLUEPRINT.md for founder decisions and proposed priority tiers.
This is not a connected AI generator: generation, external cloud storage,
commercial approval/export, true model costs, authenticated roles and publishing remain pending.

## Sprint 05A — Manual execution pilot
Open /execution from Workspace. Select a latest approved creative, confirm external
sharing permission, prepare a pinned prompt/source handoff for GPT or Google AI
(Lumina challenger is a manual label, not an integration), and execute externally.
Return actual candidate derivatives via Asset Inbox, link output roles, record
elapsed time and incremental cost or unknown. Product QA remains independently
reviewed; all execution packages remain HOLD. See SPRINT05_PILOT.md for the
founder-approved benchmark and five-minute target. No model calls, paid provider
integration, automatic design rendering or measured provider benchmark yet.
