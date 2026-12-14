# FrameAudit

An offline, lightweight video delivery QC CLI for editors and AI-video workflows. No API keys, network requests, or Python packages required. Version 0.1.0 (initial prototype).

## Quick start

Install Python 3.9+ and FFmpeg (including `ffprobe`) on your PATH. Download or clone the repository, then run from its root:

```sh
python frameaudit.py video.mp4 --output report.json
python frameaudit.py video.mp4 --spec examples/20s-38shots.json --output report.json
python -m unittest discover -s tests -v
```

Exit codes: 0 = configured checks passed, 1 = failed checks, 2 = invalid input/decode error. Without `--output`, the report goes to stdout.

## Checks

- Native video dimensions, average FPS, reported duration, decoded frame count.
- Candidate black frames using a configurable grayscale threshold and coverage.
- Candidate near-duplicate frames using mean absolute difference between adjacent downscaled frames.
- Candidate hard cuts using grayscale mean absolute difference; optional one-to-one frame-index comparison against a reference timeline.
- JSON report suitable for review and agent pipelines. The included sample spec expects 20 seconds, 25 fps, 500 frames, 37 candidate cuts and no black frames.

All frame indices are zero-based; a cut index is the first frame of the incoming shot. To compare a known timeline, add `expected_cut_frames` (unique positive indices) and optionally `cut_tolerance_frames` (default 1). `max_near_duplicate_frames` is opt-in because legitimate static shots can repeat.

## Limitations

Visual analysis uses a 64x36 grayscale proxy, not pixel-exact source comparison. It can miss color-only changes or subtle cuts and can flag flashes, intentional black frames or still shots. Average FPS is not proof of constant frame rate. Duration comes from stream/container metadata. Cut matching is chronological and heuristic; no claim of identifying every shot. Review candidates manually before delivery. The tool does not check audio, encoding quality, copyright, or aesthetic quality. It does not upload videos. The included specification is an example, not a universal quality standard.

## 中文说明

FrameAudit 是面向剪辑师与 AI 视频创作者的本地视频质检工具。支持检查分辨率、平均帧率、时长、实际解码帧数、疑似黑帧、疑似相邻重复帧、硬切候选以及切点对齐。20 秒 38 镜只是示例规格，可改为其他项目。分析采用低分辨率灰度代理，检测结果需要人工复核。无需 API 密钥，不上传素材。

## Contributing

Bug reports and small reproducible synthetic clips are welcome. Please do not share private client footage, credentials, or copyrighted video without permission. Include platform, Python/FFmpeg versions, command and expected/actual behavior. Run the test suite before opening a PR.

## License

MIT. See LICENSE. FFmpeg is a separately installed dependency with its own license; no FFmpeg binaries are distributed here.
