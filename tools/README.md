# Acceptance tools

`run_offline_acceptance.py` exercises the unchanged Tier B demo in a new output folder while restricting its available capabilities. It requires an existing Linux installation with libseccomp, Python, Pillow, NumPy and FFmpeg. It installs nothing and changes no host configuration.

The harness exposes only Python and the explicitly selected FFmpeg on `PATH`, clears optional tool overrides, denies network syscalls in the process and its descendants, and restricts the renderer's Python subprocess launches to those two executables. Its self-test checks actual `EPERM` failures for parent/child socket creation and for optional Blender, Node and FFprobe probes. The separate JSON evidence records these checks and the actual runner exit status.

```bash
python tools/run_offline_acceptance.py \
  --evidence outputs/northline-offline-proof.json \
  --ffmpeg /absolute/path/to/ffmpeg -- \
  --out outputs/northline-offline --tier B
```

The evidence path must be new and outside the project output folder. A resumed invocation also needs a new evidence filename:

```bash
python tools/run_offline_acceptance.py \
  --evidence outputs/northline-offline-resume-proof.json \
  --ffmpeg /absolute/path/to/ffmpeg -- \
  --out outputs/northline-offline --tier B --resume
```

Pass `--self-test-only` before `--` to check the restrictions without rendering. Run the four regression tests with:

```bash
python -m unittest discover -s tools -p test_offline_acceptance.py -v
```

This is a capability-restricted acceptance run in the existing sandbox. It does not claim to provision a fresh operating system, remove all installed packages, or provide an adversarial security sandbox. Production rendering remains cross-platform and does not need this harness or libseccomp. The film's actual visual review, listening review and quality scores remain separate from successful execution.
