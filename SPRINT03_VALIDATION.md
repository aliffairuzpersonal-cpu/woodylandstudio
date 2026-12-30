# Sprint 03 — founder-approved Product Intelligence & QA
Date: 30 December 2026
All 14 calibration answers approved; implementation is a manual-assist local baseline, not a validated AI vision provider.

## Decisions
1. Visual-first product photo with selectable regions and future AI suggestions.
2. Numbered markers and cropped component cards.
3. Component type plus attribute filtering.
4. Stable technical ID and editable display name.
5. Missing-view-specific capture guide.
6. Side-by-side candidate/original, checklist and quality scores.
7. Initial candidate plus at most two targeted revision submissions; then human review.
8. Suggest matches, no automatic merges.
9. Unknown material remains unknown without confirmation.
10. Shared generic metadata only, client designs separate.
11. Gate plus individual creative scores and actionable failures.
12. Bag charms, phone charms, beaded cutlery.
13. Save reasons and feedback; rule improvements need founder review.
14. Mode-specific adaptive checks, mandatory integrity checks.

## Founder UAT
Launch python app.py, open http://127.0.0.1:8787/references.
1. Import reviewed original photos as Product; assign correct collection and rights. Link each view via Asset Inbox. Register new reference or select pilot seed.
2. Choose a profile and collection, select linked original, drag a component box, enter observed name/color and order. Only confirm material when known. A crop is a view onto the immutable source file; not a new reference.
3. Confirm each real source view individually, record evidence note. Studio requires distinct front, back, side photos. Charms contextual additionally require distinct full attachment and close-up, and exact host/anchor. This is a conservative proposed minimum; actual inventory/accuracy must be confirmed by human. Cutlery studio is supported; contextual cutlery needs tailored placement rules in a later sprint.
4. Founder explicitly marks all required integrity checks pass and records lock. Changed components, views, collection or rights invalidate eligibility unless a new lock is approved.
5. Import reviewed generated candidate with matching collection. Create QA job, choose mode/host, compare candidate against original, record human checks, quality scores and notes. Any unknown/fail in required checks blocks approval regardless of creative scores. Review history persists; current eligibility is recalculated.
6. Submit two distinct revisions at most, after initial candidate. A third revise decision escalates to HUMAN_REVIEW. Reject ends job. Approve is local founder attestation, not publication clearance or automatic export. No generation or automatic retry is connected.

## Known limits
- No actual AI vision, image generation, component merges, provider costs, multi-user access control, or publication. Exact metadata match hints are not identity verification. Generic data reuse needs explicit human approval; only type/color/material metadata is exposed in generic list. Private local source crops are never exported. Collection tags are integrity checks, not access permissions.
- Quality ratings and integrity checks are human-entered. No automatic rule learning or rule-change proposals yet. Feedback history is retained.
- No real B4/P02 evidence was added; both remain LIMITED. Pilot source photos must be uploaded privately and attachment evidence physically verified.
- No actual browser visual/UAT run: Chromium executable unavailable in coding environment. JavaScript syntax checked; API and database tests use synthetic fixtures. Not a deployed application.
