---
name: studio-quality-control
description: Review marketing briefs, evidence, video plans and publication readiness; use before external handoff.
---

# studio-quality-control

Run `python3 studio.py validate PATH` for supported JSON briefs, then `python3 studio.py review PATH --name NAME` to create the review record in work/. Verify sources and dates, service claims, audience and CTA alignment, creative continuity, rights/privacy, accessibility and cost approval. Record PASS, FAIL or NOT CHECKED (or N/A with a reason) for each check in the record together with a finding; a draft cannot be labeled publication-ready until all applicable checks pass and the owner approves, and the validator enforces this when `publication_ready` is set. Record defects, revisions and known limitations in the same file. Never change source media or publish during review.
