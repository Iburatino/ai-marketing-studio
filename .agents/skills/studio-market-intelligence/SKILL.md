---
name: studio-market-intelligence
description: Research competitor advertising, messaging and customer needs using public evidence; use for competitor comparisons and opportunity discovery.
---

# studio-market-intelligence

Read the brand profile. Confirm target market if essential; otherwise mark it as a hypothesis. Search official competitor websites and public ad libraries, respecting access restrictions. Record competitor, URL, access date, observed message, format, evidence and limitations. Compare claims with documented customer needs. Separate evidence from inferred gaps. Produce a ranked set of testable campaign hypotheses with confidence and next validation steps. Do not claim ads are running or successful without evidence. Save a Markdown report in work/. No paid calls unless separately approved.

## Evidence-backed workflow (v0.2)
1. Confirm brand identity, geography and offer; explicitly flag unresolved scope. Read the brand profile without altering it.
2. Collect public source observations. Website copy is self-reported positioning, not verified performance. Use the data format in examples/mint-air-market.json; assign unique evidence IDs and record access date, URL, limitations and source type. Ad-library records require platform, ad ID and format. Keep ad_status as not_verified.
3. Write testable hypotheses referencing evidence IDs. Assign subjective impact, confidence and effort integers 1–5. Include a rationale, proposed test and metric. Never present scores as measured ROI.
4. Validate and generate a report using python3 market.py validate PATH and python3 market.py report PATH --output work/REPORT.md. Fix structural errors; review factual claims manually.
5. Hand off draft results to the marketing agent after review. No autonomous spending, outreach, paid data retrieval or publication.

## Ad-library workflow (v0.3)
Use `python3 ads.py --help` and `docs/ad-intelligence.md`. Preview advertiser discovery or a one-page capture. Verify the selected advertiser against its public library profile. Use a saved response for local import or get explicit approval for the account, request, and cost before any live call. Analyze a snapshot for visible format, CTA and copy cues, then verify any exported v0.2 evidence against the library. Compare snapshots for the same advertiser and scope. An ID missing from a response is a sampling observation. Keep ad status and performance unverified.
