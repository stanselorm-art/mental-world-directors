#!/usr/bin/env python3
"""Preserve actual native-frame observations and measure visually selected features.

The reviewer inspected every listed native PNG before choosing these regions.
The colour thresholds measure the identified feature; they do not establish
semantic identity, aesthetic quality or playback smoothness automatically.
"""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
REVIEWER = "/root/section15_design (assistant native-frame visual inspection)"
HASHES = {
    "a": "8b8e849d74b9cd855cb2d507f196607f61dce683cbe71c18bd2f9a7a99949b1f",
    "b": "c7b1706c6367bfae080a95f6e735f4dbf62dccb7b25de5266e1895b59901ca74",
}
PASSING_FRAMES = list(range(111, 119))
MATCH_FRAMES = list(range(232, 236))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_new(path, data):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")


def main():
    for tier in "ab":
        project = ROOT / f"tier-{tier}"
        movie = project / "film.mp4"
        review = project / "review"
        movie_hash = digest(movie)
        assert movie_hash == HASHES[tier]
        index_path = review / "evidence/index.json"
        index = json.loads(index_path.read_text())
        assert index["source"]["video_sha256"] == movie_hash
        assert index["extraction"]["full_resolution"] is True
        entries = {item["frame"]: item for item in index["frames"]}
        preserved = {name: digest(review / name) for name in
                     ("annotations.json", "triage.json", "report.json", "self-score.json")}
        frames = {}
        for frame in PASSING_FRAMES + MATCH_FRAMES:
            entry = entries[frame]
            path = review / "evidence" / entry["file"]
            assert digest(path) == entry["sha256"]
            with Image.open(path) as image:
                assert image.mode == "RGB" and image.size == (1920, 1080)
                frames[frame] = np.asarray(image).astype(int)

        measurements = []
        samples = []
        # Visually identified narrow brightest jamb trim. Row 50 is above the
        # outgoing record/architecture, avoiding their overlapping gold pixels.
        for frame, approximate_x in ((113, 108), (114, 460), (115, 813), (116, 1166), (117, 1518)):
            x0 = approximate_x - 40
            row = frames[frame][50, x0:approximate_x + 41]
            mask = ((row[:, 0] > 185) & (row[:, 1] > 130) &
                    (row[:, 2] < 140) & (row[:, 0] - row[:, 1] > 25))
            xs = np.flatnonzero(mask) + x0
            assert len(xs) >= 8 and xs.max() - xs.min() <= 16
            point = [float((xs.min() + xs.max()) / 2), 50]
            samples.append({"frame": frame, "position": point})
            measurements.append({"frame": frame, "kind": "passing_jamb_trim",
                                 "native_row": 50, "search_x_inclusive": [x0, approximate_x + 40],
                                 "qualified_x_extent_inclusive": [int(xs.min()), int(xs.max())],
                                 "qualified_pixels": int(len(xs)), "position": point})

        match_samples = []
        for frame in (233, 234):
            if tier == "a":
                bounds = (1380, 680, 1530, 770)
                x0, y0, x1, y1 = bounds
                box = frames[frame][y0:y1, x0:x1]
                mask = ((box[:, :, 0] > 120) & (box[:, :, 0] < 230) &
                        (box[:, :, 1] > 70) & (box[:, :, 1] < 190) &
                        (box[:, :, 2] < 130) & (box[:, :, 0] - box[:, :, 1] > 25) &
                        (box[:, :, 1] - box[:, :, 2] > 20))
                feature = "gold rectangular plaque on the lower right of the ivory ring-bound record"
            else:
                bounds = (1490, 810, 1610, 920)
                x0, y0, x1, y1 = bounds
                box = frames[frame][y0:y1, x0:x1]
                mask = ((box[:, :, 0] < 170) & (box[:, :, 1] > box[:, :, 0] + 8) &
                        (box[:, :, 2] > box[:, :, 0] + 8))
                feature = "blue circular seal at the lower right of the ivory folded-corner record"
            ys, xs = np.nonzero(mask)
            assert len(xs) > 3000
            point = [round(float(xs.mean() + x0), 6), round(float(ys.mean() + y0), 6)]
            match_samples.append({"frame": frame, "position": point})
            measurements.append({"frame": frame, "kind": "match_cut_record_feature", "feature": feature,
                                 "roi_xyxy_half_open": list(bounds), "qualified_pixels": int(len(xs)),
                                 "qualified_bbox_inclusive": [int(xs.min() + x0), int(ys.min() + y0),
                                                               int(xs.max() + x0), int(ys.max() + y0)],
                                 "position": point})

        anchor_description = ("Visually identified " + feature +
                              "; centre estimated from the colour-selected area in the actual final native PNG "
                              "inside a manually selected feature ROI. Positions are measured independently "
                              "on frames 233 and 234, not copied from planned handoff coordinates.")
        passing = [{"id": "B04-observed-incoming-jamb", "boundary_id": "B04",
                    "anchor_description": "Centre of the visually identified narrow brightest gold jamb trim "
                                          "at native y=50, measured from actual PNG colour extents. Only the "
                                          "observed interval 113–118 inclusive is declared; no unseen handle motion is asserted.",
                    "element_id": "incoming_jamb_S05", "owner": "S05",
                    "motion_start_frame": 113, "motion_end_frame": 119,
                    "visible_start_frame": 113, "visible_end_frame": 119, "samples": samples}]
        matches = [{"id": "B08-observed-record-anchor", "boundary_id": "B08",
                    "anchor_description": anchor_description,
                    "outgoing": match_samples[0], "incoming": match_samples[1]}]

        passing_notes = {
            111: "Intact ivory 'seven desks' at left with gold underline; seven desks and an ivory record remain coherent on the right. No blank edge or clipped essential copy.",
            112: "The complete words 'seven desks' fade to low opacity; no split glyphs. The outgoing desks and record remain coherent before the jamb enters.",
            113: "The full-height gold jamb enters at the left with a narrow bright trim and translucent shoulders. Copy is absent. A sliver of incoming blue route appears at bottom left; no blank flash.",
            114: "The gold jamb has moved right into the left quarter. The blue route is revealed behind it at bottom left while outgoing desks remain to the right. No essential text crosses the boundary.",
            115: "The jamb continues rightward toward the centre; incoming dark teal plane and blue route replace the outgoing scene on the left while desks remain on the right. Continuous covered edge, no blank stripe.",
            116: "The jamb is right of centre. Incoming blue route and a bottom-cropped gold paper appear behind it; outgoing desks and upper-right record remain ahead. The gold trim stays visible.",
            117: ("The jamb reaches the right quarter and reveals the incoming 3D workshop threshold/door assembly on the left of the edge. The outgoing upper-right record remains ahead of the edge; translucent shoulders are visible."
                  if tier == "a" else
                  "The jamb reaches the right quarter and reveals the incoming ivory workshop facade, blue windows and gold roof. The outgoing upper-right record and final desk remain ahead of the edge; translucent shoulders are visible."),
            118: ("The incoming 3D workshop threshold/door assembly and blue route fill the right/lower scene, with intact low-opacity 'workshop' at left. The jamb persists at the extreme right edge. No blank edge flash or essential copy clipping."
                  if tier == "a" else
                  "The incoming ivory workshop facade, four blue window panes, doorway and gold roof are established at right, with intact low-opacity 'workshop' at left. The jamb persists at the extreme right edge. No blank edge flash or essential copy clipping."),
        }
        match_notes = {
            232: "Intact 'replaced' at upper left; five blue paper forms feed gold connector lines toward the ivory record at right. The identified record feature is fully visible and clear of the frame edge.",
            233: "Outgoing final frame retains complete 'replaced', blue papers and the record in the same position/scale/rotation as frame 232. The measured record feature is fully visible.",
            234: "Incoming first frame changes the left content to intact 'shared record' and four subdued network cards. The ivory record and its identified feature retain their position/scale/rotation across the cut; no edge flash or duplicate record is visible.",
            235: "The 'shared record' words remain intact and readable, the four network cards remain coherent and the ivory record stays in place. No broken edge or clipping of the record is visible.",
        }

        def reviewed_samples(frame_ids, notes):
            result = []
            for frame in frame_ids:
                entry = entries[frame]
                result.append({"frame": frame, "path": str(review / "evidence" / entry["file"]),
                               "sha256": entry["sha256"], "render_sha256": movie_hash,
                               "observation": notes[frame]})
            return result

        boundary_review = {
            "schema": "mental-world-section15-boundary-review/1", "tier": tier.upper(),
            "reviewed_utc": datetime.now(timezone.utc).isoformat(), "reviewer": REVIEWER,
            "movie": {"path": str(movie), "sha256": movie_hash},
            "native_evidence_index": {"path": str(index_path), "sha256": digest(index_path)},
            "scope": "sampled_frames", "continuous_playback_reviewed": False, "audio_listened": False,
            "boundaries": [
                {"id": "B04", "decision": "pass", "scope": "sampled_frames", "reviewer": REVIEWER,
                 "inspected_frame_ids": PASSING_FRAMES,
                 "observation": "Every native frame in the requested 111–118 window was inspected. The incoming gold jamb advances visibly rightward on delivered frames 113–118, exposing the workshop scene behind it. No blank edge flash appears. The incoming architecture and jamb persist at frame 118. The jamb has stepped translucent shoulders consistent with sparse temporal sampling; these are retained as a visible limitation, not represented as verified playback smoothness.",
                 "copy_observation": "'seven desks' is intact at 111, fades as complete words at 112 and is absent before the jamb crosses its former area. 'workshop' appears intact at 118. No partial word is split across the inspected transition.",
                 "samples": reviewed_samples(PASSING_FRAMES, passing_notes)},
                {"id": "B08", "decision": "pass", "scope": "sampled_frames", "reviewer": REVIEWER,
                 "inspected_frame_ids": MATCH_FRAMES,
                 "observation": "Every native frame in the requested 232–235 window was inspected. The ivory record remains visibly stable across the 233→234 cut while the surrounding blue-paper scene changes to subdued network cards. The same identified record feature is measurable on the exact final outgoing and first incoming frames. No blank edge flash, duplicate record or visible positional jump is present.",
                 "copy_observation": "'replaced' is complete at 232 and 233. 'shared record' replaces it as two complete, readable words at 234 and remains intact at 235. The cut does not splice glyphs.",
                 "samples": reviewed_samples(MATCH_FRAMES, match_notes)},
            ],
            "limitations": [
                "These are attributed visual decisions for the listed native frames only; they do not establish an overall movie or aesthetic pass.",
                "No continuous realtime playback or listening was performed by this reviewer.",
                "The passing edge has visible stepped translucent shoulders. Its temporal smoothness at normal playback is not verified.",
                "Feature positions are estimates from manually selected, visually identified regions; colour masks do not automatically prove semantic identity.",
            ],
            "measurements": measurements,
            "original_review_artifacts_sha256": preserved,
        }
        observations = {
            "schema": "mental-world-section15-observed-positions/1", "movie_sha256": movie_hash,
            "reviewer": REVIEWER,
            "inspection_method": "Assistant visual inspection of all actual full-resolution extracted PNGs 111–118 and 232–235; colour measurements of manually identified features from those exact PNGs. No playback or listening claim.",
            "measurement_script": {"path": str(Path(__file__).resolve()), "sha256": digest(Path(__file__).resolve())},
            "match_cut_anchors": matches, "passing_motion": passing,
            "measurement_details": measurements,
        }
        observation_path = ROOT / f"tier-{tier}-section15-observations.json"
        review_path = ROOT / f"tier-{tier}-section15-boundary-review.json"
        write_new(observation_path, observations)
        write_new(review_path, boundary_review)
        print(json.dumps({"tier": tier.upper(), "observations": str(observation_path), "boundary_review": str(review_path),
                          "match_points": match_samples, "passing_points": samples,
                          "boundaries": [{"id": b["id"], "decision": b["decision"], "scope": b["scope"]}
                                         for b in boundary_review["boundaries"]]}))


if __name__ == "__main__":
    main()
