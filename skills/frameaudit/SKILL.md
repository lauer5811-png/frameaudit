---
name: frameaudit
description: Audit a local video delivery for dimensions, decoded frame count, candidate black frames, near duplicates and candidate hard cuts using FrameAudit.
---
# FrameAudit workflow

1. Identify the video and delivery requirements; never invent reference cuts. Confirm Python and FFmpeg are available.
2. From the FrameAudit repository root, run `python frameaudit.py VIDEO --spec SPEC --output report.json` (omit `--spec` if no specification exists). The spec example is in `examples/20s-38shots.json`.
3. Read the JSON even when the exit code is 1. Report measured values, failed checks and frame indices. Exit code 2 means input or execution failure, not a quality judgment.
4. Review candidate anomalies manually. Gray-proxy similarity is not exact frame equality; average FPS is not proof of CFR. Do not claim success for unchecked criteria or upload private footage.
