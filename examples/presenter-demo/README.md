# Interval Radio

A hand-drawn tabletop radio responds to eighteen pitched bursts. Six phrases exercise the timing of a performance without recording a person. The transcript is a score for the test signal. No human speech is claimed.

From the repository root, use a fresh destination.

```sh
python examples/presenter-demo/run.py outputs/interval-radio
python skills/direct-mental-world-motion/scripts/presenter/lint_overlays.py outputs/interval-radio/visual-plan.md outputs/interval-radio/overlay-clock.json
python tests/test_presenter.py
```

Python, NumPy, Pillow and FFmpeg are sufficient. If ffprobe is absent, allow time for extra picture decodes. The script builds a fictional profile from the existing OFL faces and draws the rig in that palette. It writes the source, four comparison edits and their exact frame maps. Natural is the demonstration choice. No speaker preference or client approval is inferred.

Open `presenter.mp4` alongside `natural.mp4`. The first two phrases introduce the gap between bursts, the next phrase isolates the pause, and the final invitation returns to the radio. The master runs at 1280 × 720 and 30 frames per second. Compare `tight.mp4`, `relaxed.mp4` and `documentary.mp4` for the effect of keeping different amounts of air.

Inspect `verify-cut.json` and `eyes.png` for the six cut checks. The four points in `geometry.json` come from the actual rig drawing. Compare them to `geometry.png`. The visual plan's approvals describe this authored fixture only. `overlay-lint.json` covers triggers, evidence and the close. `graphics.mkv` is the separate transparent layer. `untouched.json` compares decoded pixels outside its coverage. `hook/README.md` places the copy beside three extracted frames. The production procedure and limits are in [Presenter footage](../../skills/direct-mental-world-motion/references/presenter-footage.md).
