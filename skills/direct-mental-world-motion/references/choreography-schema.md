# Choreography and world lookup contract

Use these helpers after directing the real shots. They validate declared structure and lookup provenance, not beauty, truthful rendered motion, actual intelligibility or a finished film. Keep visual inspection and listening as separate gates.

## Commands

Run from any directory with the actual installed skill path:

```bash
python "$MOTION_SKILL_DIR/scripts/world_lookup.py" --name "Angura Kei" --name "Divine Machinery"
python "$MOTION_SKILL_DIR/scripts/world_lookup.py" --world fantasy-x-punk-horror
python "$MOTION_SKILL_DIR/scripts/world_lookup.py" --search machinery --raw
python "$MOTION_SKILL_DIR/scripts/world_lookup.py" --list-worlds
python "$MOTION_SKILL_DIR/scripts/validate_choreography.py" choreography.json --expected-shots 99 --output choreography-check.json
PYTHONDONTWRITEBYTECODE=1 python "$MOTION_SKILL_DIR/scripts/choreography_test.py"
```

Use the approved timing helper's chosen shot count for `--expected-shots`; the example 99 is not a universal default. `world_lookup.py` uses exact normalized names and exact **approvedWorldId** values; multiple names/worlds are ORed within their filter, and different filter types are ANDed. Use `--search` explicitly for substring matching. A missing exact name returns nonzero, including partial multi-name results. `--raw` adds the faithful original record. The bundled `world-catalogue.json` is the unchanged user export, including all 52 manual overrides. An image filename or URL is a research lead; lookup never claims it has seen that image. Never replace an approved assignment with `gptPrediction`.

## Frame and timing rules

All frame intervals are **half-open**: start is included, end is excluded. Shots and settlement-group holds use global frames; events, copy, word cues and shot holds use shot-local frames. Use integer boundaries, positive finite FPS and measured positive narration seconds. FPS accepts a number, a decimal/rational string such as `30000/1001`, or `{numerator:30000, denominator:1001}`. The same forms are accepted for narration seconds when exact rational evidence is available.

In a combined direction manifest, the added shot-design `action` landmarks, `read_holds`, boundary/handoff records and review evidence remain global under `shot-uniqueness-and-continuity.md`. They do not change the local units of choreography events, copy, word cues or shot holds. Convert explicitly using `global_frame = shot.start_frame + local_frame` and preserve identical global shot bounds in both validators.

Set `total_frames = ceil(narration_seconds * fps)` by default. This covers the actual final audio fraction with less than one frame of unavoidable rounding; it does not authorize padding the narration or changing formula T. If a deliberate picture/music tail is required, add nonnegative `picture_tail_frames` and a nonblank `picture_tail_reason`, then add exactly that tail to total frames. Keep it outside narration seconds and the formula. Ensure upstream timing manifests use the same rounding policy; do not silently change an already approved shot count.

## Required fields

| Location | Fields and meaning |
|---|---|
| Document | `fps`, `total_frames`, `narration_seconds`, nonempty ordered `shots`; optional `read_groups`, `settlement_groups`, `picture_tail_frames`, `picture_tail_reason` |
| Shot | Unique string `id`; `kind:"shot"`; semantic phrase/id in `unit`; global `start_frame`, `end_frame`; `layers`, `events`, `hold`, `copy`, `word_cues`, `transition`. An explicit `settlement_group` may replace the local hold with a checked sequence hold. |
| Layers | `background`, `midground`, `foreground` objects, each with nonblank `purpose`; preserve BG world / MG explanatory process / FG conscious object or exact word. Additional asset/reference/composition fields are allowed. |
| Event | `layer` (one of three layers or `camera`), local start/end, `property`, `from`, `to`, nonblank `purpose`; optional `phase` defaults to `action` |
| Event phase | `entrance` and `action` finish before hold; `ambient` may continue during hold; `exit` starts only after hold. Values must not contain NaN/Infinity. |
| Hold | Local start/end, at least one complete rendered frame; follows the important entrances/actions; leaves at least one held frame before the outgoing transition window. Ambient motion can continue. May be `null` or omitted only for a valid explicit settlement-group member. |
| Copy | Exact `text`, local start/end and positive `min_read_frames`; optional unique per-shot `id` (defaults to `copy_1`, etc.) and `read_group`. These windows assert legible presentation, not merely opacity greater than zero. |
| Word cue | Exact `word` plus local start/end; stays inside the shot and narration's covered frame budget; never invent timestamps from a waveform. |
| Transition | Nonfinal shot: `{type,duration_frames,anchor,reason}`; optional `global_window:{start_frame,end_frame}` for an implemented centered bridge. Final shot: `null`. Duration fits both adjacent shots and adds no timeline time. |

Use only `fade`, `dissolve`, `foreground_match_cut`, `wipe`, `iris`, `passing`. An instantaneous foreground match cut may use zero frames; the other animated transitions require at least one. By default, the transition window occupies the outgoing shot's last `duration_frames` frames and the corresponding incoming window; actual compositing must account for these inside the fixed timeline. For an actual bridge centered on a fixed editorial boundary, declare its precise `global_window`: its length must equal `duration_frames`, it must straddle that boundary, and it must fit inside the two adjacent shots. Hold checks then use the explicit window's first frame instead of subtracting its whole duration from the outgoing shot. For example, a 16-frame dissolve at cut 2941 occupies `[2933,2949)`, preserving an outgoing settled hold `[2927,2933)`. Do not alter true bridge length or claim unobscured copy inside an opaque transition to make a check pass. Record every shot's meaningful anchor and transition reason. These strings are inspectable decisions, not proof that the render satisfies them.

A counted shot must satisfy `shot-uniqueness-and-continuity.md`: a distinct visual proposition, spatial arrangement and meaningful action or changed relationship, not merely a new camera view, word entrance or keyframe. `kind:"shot"` prevents accidentally feeding event records to the counter; it does not verify uniqueness. Run the separate shot-design validator and inspect the rendered designs. `unit` groups shots by semantic thought and does not affect counting.

## Minimal valid shot example

This is a schema example, not the Spearix film's approved shot plan:

```json
{
  "fps": 30, "narration_seconds": 1.2, "total_frames": 36,
  "shots": [{
    "id": "S001", "kind": "shot", "unit": "Time becomes value",
    "start_frame": 0, "end_frame": 36,
    "layers": {
      "background": {"purpose": "A ritual clockwork world represents ordered time"},
      "midground": {"purpose": "A geared rail converts elapsed time into value"},
      "foreground": {"purpose": "The exact dollar amount makes the conversion conscious"}
    },
    "events": [
      {"layer":"background","phase":"ambient","start_frame":0,"end_frame":36,"property":"rotation","from":0,"to":2,"purpose":"Keep the world mechanically alive"},
      {"layer":"foreground","phase":"entrance","start_frame":0,"end_frame":10,"property":"scale","from":0.8,"to":1,"purpose":"Place attention on the coin"},
      {"layer":"midground","phase":"action","start_frame":10,"end_frame":20,"property":"progress","from":0,"to":1,"purpose":"Show one completed conversion"}
    ],
    "hold":{"start_frame":20,"end_frame":36},
    "copy":[{"id":"amount","text":"$1","start_frame":20,"end_frame":36,"min_read_frames":16}],
    "word_cues":[{"word":"dollar","start_frame":19,"end_frame":25}],
    "transition":null
  }]
}
```

## Continuous reading across shots

For a stable word/title that stays legible through several actual shots, do not falsely demand a full fresh read budget in each short shot. Add document-level `read_groups`:

```json
{
  "id":"continuing-title", "text":"PERSPECTIVE", "min_read_frames":36,
  "continuity_reason":"The word stays pinned and unobscured while the surrounding composition changes",
  "segments":[{"shot_id":"S001","copy_id":"title"},{"shot_id":"S002","copy_id":"title"}]
}
```

Each referenced `copy` uses the exact same text and an explicit `id`; it may set `read_group:"continuing-title"`. Their global visibility windows must touch without gaps or overlap. The continuous span must satisfy the largest minimum among group and member fragments. A changed word, obscuring transition, gap, duplicated fragment or repeated disconnected display cannot count as one continuous read. The checker detects declared time gaps and text changes; inspect actual transition occlusion yourself. Choose read budgets for the audience, length and display size rather than reducing the minimum to force a pass.

## Continuous actions across distinct shots

An accumulating mechanism may hand its output to a calendar, whose leaves then assemble a measure of elapsed time. These can share a semantic action and global clock while using genuinely different arrangements, roles and relationships. A wide view followed only by a detail of the same calendar is one design and cannot pad this user's shot count. Preserve the continuing action's actual timing in every qualifying shot where it is visible. Do not restart it at each cut, add an artificial pause, or label a major explanatory action `ambient` to bypass settlement.

Give every member shot the same semantic `unit`, set `settlement_group:"calendar-sequence"`, and set its `hold` to `null` when no independent local hold exists. Add a document-level group:

```json
{
  "id":"calendar-sequence", "unit":"Time accumulates into days",
  "reason":"An accumulating mechanism transfers its output into calendar leaves; the distinct calendar composition settles after that transfer",
  "shot_ids":["S001","S002"],
  "hold":{"start_frame":65,"end_frame":80}
}
```

The group hold is **global**, lies inside its complete member sequence and starts after every member entrance/action ends. At least two shots must be listed in chronological order with touching boundaries, no omitted intervening shot, no duplicated member, and matching per-shot `settlement_group` references. Every shot declaring the group must appear in it, and each belongs to at most one group. All members must have the exact same unit as the group. The global hold must finish before any declared exit and preserve a full settled frame before the final outgoing transition window. An optional local hold on a grouped shot is still checked by the original local rules.

Keep copy windows/read groups independent of this mechanism. A sequence hold does not create reading time in an earlier shot, excuse interrupted text, prove the same object persists across a cut, establish distinct shot designs, or certify a source animation that is already complete before its object becomes visible. Every member still passes the separate uniqueness and boundary review. Record offscreen actions accurately and inspect the rendered sequence. Ordinary ungrouped shots retain the local hold requirement.

## Validation result

A successful run returns exit 0 with `status:"valid"`; structural errors return exit 2. `errors` and `human_review` are separate. Fix errors before rendering. Run `scripts/validate_shot_design.py` at the plan and final evidence stages as well; neither checker replaces inspection of distinct compositions and every rendered handoff. Then inspect reference fidelity, hierarchy, material coherence, animation causality, real readability and sound. Use the existing narration/timing helper to verify the real audio file and formula; this checker compares supplied seconds and does not independently listen, remeasure or certify the source.
