# Engineering integration contract
Inspect existing repository structure, stack, routes, workers, storage and tests before coding. Reuse existing services. Do not assume an SDK, paid provider, CapCut API, credentials, FFmpeg installation or video-analysis model exists. Markdown is specification, not runtime implementation.

## Suggested components
MediaIntake → Probe/Analyze → CreativeDirector → EditPlanner → CapabilityRouter → RenderWorker → QualityGate → Export. Keep a provider-neutral plan and per-job state: received, probing, analyzing, planned, rendering, validating, completed, partial, failed or awaiting_authorization. Actual asynchronous work requires a real worker/queue; never simulate completed jobs. Record tool/version, parameters, input/output identifiers and errors. Support cancellation and retries without overwriting source.

## Adapter routing
- FFmpeg/ffprobe (if installed): probe, trim, concatenate, crop, scale, basic grading, fades, audio processing and render. Validate filter syntax and codecs at runtime; avoid shell injection via argument arrays.
- ImageMagick/Pillow or equivalent (if installed): deterministic photo operations; preserve orientation/profile as appropriate.
- Descript (if connected and authorized): transcript-oriented edits and supported production workflows; verify actual output and limitations.
- Kling (if connected and authorized): optional generated visual assets or supported enhancement operations; verify capability, consent and cost before invoking. Never treat generated replacement as faithful restoration.
- CapCut: produce manual steps unless a verified editing integration is present. Do not invent a public automation API or draft-project format.
- Analysis/transcription: available multimodal and speech tools; check limits and privacy before processing.

Capability discovery must return availability, supported actions, limits, external transfer, estimated cost when known, and reason unavailable. If an operation cannot render, mark it skipped or planned and preserve a usable deterministic edit. Do not silently downgrade essential user requirements.

## Plan contract
Example illustrative JSON (not analysis of real media):
```json
{"schemaVersion":"1.0","jobId":"example","mode":"auto-enhance","style":"midnight-signature-v1","sources":[{"id":"s1","path":"input/clip.mp4"}],"operations":[{"id":"e1","sourceId":"s1","sourceInMs":1000,"sourceOutMs":4000,"timelineInMs":0,"type":"scale_keyframes","params":{"keyframes":[{"offsetMs":0,"scale":1.0},{"offsetMs":3000,"scale":1.12}],"easing":"ease-in-out"},"reason":"Subtle emphasis","confidence":"example","status":"planned"}],"constraints":{"preserveDialogue":true,"preserveMusic":true,"allowExternalTransfer":false},"export":{"format":"mp4","aspectRatio":"source"}}
```
Image operations use `region` (normalized x,y,w,h or whole image), no video timestamps. Validate references, bounds, keyframe ordering, operation types, non-overlapping assumptions and tool support. Keep execution results separate from the immutable proposed plan. Record status applied/skipped/failed with evidence and output paths.

## Product UI / tests
Add upload/paste entry, media previews, mode/style chooser, editable plan, real job progress, before/after comparison and export download. Show external-service/cost authorization when required. Validate MIME by content, enforce limits, sanitize paths, isolate processing, protect private storage and clean temp data by retention policy. Add tests for corrupt files, rotated images, variable fps, no audio, Russian transcript, multiple clips, unsupported effects, unavailable providers, cancellation, invalid timecodes, source preservation and QA failure. Start with a local deterministic enhancement MVP, then add provider adapters. Report actual implemented features, tests run and remaining gaps.
