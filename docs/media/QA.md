# Post-production quality gates
- [ ] Originals unchanged; output is separate and decodable.
- [ ] Requested format, orientation, duration and aspect ratio verified.
- [ ] Source/output mapping correct; cuts align with intended moments.
- [ ] Dialogue meaning, music and synchronization preserved as requested.
- [ ] No unexpected black frames, freezes, broken transitions or missing audio.
- [ ] Faces, product details and text are clear; no obvious artifacts or excessive sharpening.
- [ ] Color consistency and crop checked across representative frames.
- [ ] Audio checked for clipping, abrupt level changes and loudness when tools permit.
- [ ] No unwanted flicker, overlays, watermarks or generated factual details.
- [ ] Output inspected after rendering, including transitions, beginning and ending.

Use PASS / FAIL / NOT TESTED per check with evidence and timestamp or image region. A probe-only inspection does not prove visual quality. Fix safe failures and re-run impacted checks; avoid unlimited render loops (default maximum two corrective passes). Critical failures block a PASS verdict. If checks cannot run, mark QA INCOMPLETE rather than PASS. Return paths only for verified files, plus original vs enhanced comparison where supported, actual applied edits, deviations, and manual next steps.
