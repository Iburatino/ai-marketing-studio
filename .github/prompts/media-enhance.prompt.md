---
description: Analyze attached media, direct the creative edit, execute enhancements and validate the result
---
# Media enhancement request
Read the media orchestrator and all relevant documents under `docs/media/`.
Input: attached media or supplied local paths; optional goal, platform, style, duration, aspect ratio, language and music constraints.

1. Inventory media and capabilities. Probe files and inspect actual frames/audio; distinguish observed facts from assumptions.
2. Analyze content, narrative, speech (including Russian), technical quality, visual composition and editing opportunities.
3. Build a creative brief and machine-readable editing plan. Give timestamped cut points, keyframes, transitions, speed, color and audio instructions with reasons.
4. In auto-enhance mode, execute the plan through available authorized adapters. Use the least destructive method. Preserve source files and produce an enhanced preview/export. If no executor exists, return a CapCut manual plan plus exact blocker.
5. Validate the output by inspecting it again. Compare against source and report actual measured changes. Correct failed checks where safe, then revalidate.
6. Return artifact paths, applied versus planned edits, QA verdict, limitations, and reusable style settings.

Modes: auto-enhance (default), analyze-only, capcut-plan. An explicit user preference overrides a style default. Never imply that a plan or script is a finished video.
