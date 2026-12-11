"""Frame addressing from a spoken-word alignment. Times are global, cuts half-open."""
from copy import deepcopy
from fractions import Fraction
from hashlib import sha256
import math
import random
import re

from align_words import normalize_word


def rate(value):
    if isinstance(value, dict):
        value = Fraction(value["numerator"], value["denominator"])
    result = Fraction(str(value))
    if result <= 0:
        raise ValueError("FPS must be positive")
    return result


def nearest(value):
    return math.floor(value + Fraction(1, 2))


def seeded(shot_id, *keys):
    """Independent streams for properties and frames make out-of-order seeks safe."""
    if not str(shot_id).strip():
        raise ValueError("Supply a shot ID")
    key = repr((shot_id, *keys)).encode()
    return random.Random(int.from_bytes(sha256(key).digest(), "big"))


def interval(word):
    return tuple(Fraction(str(word.get(k, word.get(k + "_seconds")))) for k in ("start", "end"))


class WordClock:
    def __init__(self, words, fps=30):
        self.fps = rate(fps)
        if isinstance(words, dict):
            words = words["words"]
        self.rows, self.names, self.pauses = [], {}, []
        last = 0
        for i, w in enumerate(words):
            name = normalize_word(w.get("text", w.get("word", "")))
            start, end = interval(w)
            if not name or start < last or end <= start:
                raise ValueError(f"Invalid aligned word at index {i}")
            if i and start - last >= Fraction(15, 100):
                self.pauses.append((math.ceil(last * self.fps), math.ceil(start * self.fps) - 1))
            self.names.setdefault(name, []).append(i)
            self.rows.append((start, end))
            last = end
        if not self.rows:
            raise ValueError("An alignment is required")

    def index(self, key):
        if type(key) is int and 0 <= key < len(self.rows):
            return key
        name, sep, occurrence = str(key).partition("#")
        n = int(occurrence) if sep else 1
        hits = self.names.get(normalize_word(name), ())
        if not 1 <= n <= len(hits):
            raise ValueError(f"No such spoken word or occurrence: {key}")
        return hits[n - 1]

    def cue(self, key):
        return nearest(self.rows[self.index(key)][0] * self.fps)

    def reveal(self, key):
        return max(0, self.cue(key) - nearest(self.fps * Fraction(8, 100)))

    def ends_on(self, key, duration):
        if type(duration) is not int or duration < 0:
            raise ValueError("Use an integer build length in frames")
        return self.cue(key) - duration

    def counter_end(self, last_word):
        return math.ceil(self.rows[self.index(last_word)][1] * self.fps) - 1

    def snap(self, frame, low=1, high=None):
        """Nearest eligible silent frame. A tie chooses the earlier gap."""
        if type(frame) is not int:
            raise ValueError("Integer cut frame required")
        margin = int(self.fps / 2)
        lo = max(low, frame - margin)
        hi = frame + margin if high is None else min(high, frame + margin)
        candidates = [max(a, lo, min(frame, b, hi)) for a, b in self.pauses
                      if max(a, lo) <= min(b, hi)]
        return min(candidates, default=frame, key=lambda f: (abs(f-frame), f))

    def retime(self, scaffold):
        """Run immediately after formula allocation, before authoring transitions."""
        result = deepcopy(scaffold)
        shots = result["shots"]
        if self.fps != rate(result["timing"]["fps"]):
            raise ValueError("Alignment rate differs from the plan")
        for left, right in zip(shots, shots[1:]):
            at = right["start_frame"]
            if left["section_id"] == right["section_id"]:
                at = self.snap(at, left["start_frame"] + 1, right["end_frame_exclusive"] - 1)
                left["end_frame_exclusive"] = right["start_frame"] = at
                left["end_seconds"] = right["start_seconds"] = float(at / self.fps)
                for shot in (left, right):
                    shot["frames"] = shot["end_frame_exclusive"] - shot["start_frame"]
            if not any(a <= at <= b for a, b in self.pauses):
                right["boundary_reason"] = ("Locked section edge" if left["section_id"] != right["section_id"]
                                            else "No safe pause within half a second")
        return result


def crossing(values, threshold):
    """First sample crossing in either direction, including an exact hit."""
    for i, value in enumerate(values):
        if value == threshold or i and (values[i-1] < threshold) != (value < threshold):
            return i
    raise ValueError("Counter never crosses this threshold")


def typed_times(obj, path=""):
    """Report seconds embedded in authored sync specifications, excluding alignment evidence."""
    if isinstance(obj, list):
        return sum((typed_times(v, f"{path}/{i}") for i, v in enumerate(obj)), [])
    if not isinstance(obj, dict):
        return []
    errors = []
    for k, v in obj.items():
        loc = path + "/" + k
        synced = any(t in path.split("/") for t in ("narration_sync", "word_sync", "sync", "spoken_cues"))
        if (k in {"cue_seconds", "lands_at_seconds", "ends_at_seconds", "reveal_seconds", "sync_seconds"}
                or synced and (k in {"at", "t", "time", "seconds", "start", "end"} or k.endswith("_seconds"))
                or k in {"cue", "ends_on", "lands_on", "reveal_on", "sync", "narration_sync"}):
            if isinstance(v, (float, int)) or re.fullmatch(r"[-+]?(?:\d+\.?\d*|\.\d+)\s*(?:ms|s|sec)?", str(v)):
                errors.append(loc)
        errors.extend(typed_times(v, loc))
    return errors


def bind_scene(scene):
    """Resolve symbolic camera/layer pose frames without changing the source document."""
    if "word_alignment" not in scene:
        return scene
    scene = deepcopy(scene)
    clock = WordClock(scene["word_alignment"], scene.get("fps", 30))
    if bad := typed_times(scene["shots"]):
        raise ValueError(f"Literal narration times at {bad}")
    for shot in scene["shots"]:
        for plane in [shot.get("camera", {}), *shot["layers"]]:
            for pose in plane.get("keyframes", []):
                if "word_sync" in pose:
                    sync = pose.pop("word_sync")
                    if "frame" in pose or len({"lands_on", "ends_on", "reveal_on"} & sync.keys()) != 1:
                        raise ValueError("Use one symbolic timing per pose")
                    if "ends_on" in sync:
                        pose["frame"] = clock.ends_on(sync["ends_on"], sync["duration_frames"])
                    elif "reveal_on" in sync:
                        pose["frame"] = clock.reveal(sync["reveal_on"])
                    else:
                        pose["frame"] = clock.cue(sync["lands_on"])
            if "word_seed" in plane:
                plane["seed"] = seeded(shot["id"], plane.pop("word_seed")).randrange(2**31)
    return scene
