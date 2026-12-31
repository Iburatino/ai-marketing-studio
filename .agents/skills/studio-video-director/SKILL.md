---
name: studio-video-director
description: Plan or revise cinematic video edits, shot sequences, signature effects and Kling/Descript handoffs.
---

# studio-video-director

Read profiles/night-drive.json when that style is requested. Inventory actual source clips and label them; never pretend to inspect unavailable footage. Preserve originals and original music unless approved otherwise. For Russian dialogue, translate for understanding and preserve the spoken language unless requested. Specify delivery format, duration, source in/out timecodes (only when known), effects, audio and transitions. Use `python3 studio.py video --name NAME --concept CONCEPT --duration SECONDS --format 9:16` for a draft template (`--style NAME` selects another preset from profiles/). Produce a short sample plan before batch generation. Once the video brief validates, run `python3 studio.py handoff work/NAME.json --tool kling|descript --name NAME-TOOL` and complete the generated per-shot fields. Kling handoff: shot-specific motion, reference, duration, continuity and artifact avoidance. Descript handoff: clip order, transcript edits, captions, audio and review notes. The handoff record keeps `executed: false`; do not claim either integration ran unless confirmed by its tool. Obtain cost and upload approval first and record them in the handoff `approvals` block.
