"""Verified local raster sequences with an exact, discrete source clock.

The native consumer adapts the foreground/background interchange described in
99phx/documentary-collage-motion at c2c32f4f26680fad736008cfea066403c24473c7,
skills/documentary-collage-motion/references/04-cutout-and-rotoscoping.md and
scripts/roto_studio.py. Copyright (c) 2026 Paul Dantas; MIT notice retained in
third_party/documentary-collage-motion/LICENSE. This manifest, hash validation
and Fraction clock are original local code, not an upstream decoder service.

Every source PNG is checked before it enters a render fingerprint. A selected
PNG is checked again from the same byte buffer that is subsequently decoded.
Source images change only at integer master stamps; their planes and cameras
continue to use each smooth temporal sample in the renderer.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path, PurePosixPath, PureWindowsPath
import re

from PIL import Image

SCHEMA = "documentary-raster-sequence/1"
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_MANIFEST_FIELDS = {"schema", "fps", "width", "height", "frame_count", "mode", "track",
                    "frames", "source", "look_profile_sha256", "chapter_id"}
_SOURCE_FIELDS = {"manifest_sha256", "asset_id", "sha256", "start_seconds", "extracted_frame_count"}


def _sha(value, label):
    if not isinstance(value, str) or not _SHA.fullmatch(value):
        raise ValueError(f"{label} must be a lowercase SHA256 digest")
    return value


def _positive(value, label):
    if type(value) is not int or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _object(value, fields, label):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f"{label} requires exactly: {', '.join(sorted(fields))}")


def _relative(root, value, label):
    if (not isinstance(value, str) or not value.strip() or "\\" in value or
            ":" in value or "\x00" in value or PurePosixPath(value).is_absolute() or
            PureWindowsPath(value).is_absolute() or ".." in PurePosixPath(value).parts):
        raise ValueError(f"{label} must be a confined relative local path")
    root = Path(root).resolve()
    path = (root/value).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"{label} must name an existing file inside its source directory: {value}")
    return path


def _manifest_path(root, value):
    # Match the existing explicitly authored local-image path convention.
    # Native plates root paths at the profile directory, so a sibling asset
    # can legitimately use ../roto/foreground.sequence.json. Frame members
    # themselves remain confined to the manifest directory.
    if (not isinstance(value, str) or not value.strip() or ":" in value or "\\" in value or
            "\x00" in value or PureWindowsPath(value).drive):
        raise ValueError("Sequence manifest must be an explicit local file; remote assets are not supported")
    path = (Path(root)/value).resolve()
    if not path.is_file():
        raise ValueError(f"Sequence manifest does not exist: {value}")
    return path


def validate_image_spec(layer):
    """Validate the image-source union without loading or changing source files."""
    if layer.get("kind") != "image":
        if "image_sequence" in layer:
            raise ValueError("image_sequence belongs only to a kind=image layer")
        return None
    if ("path" in layer) == ("image_sequence" in layer):
        raise ValueError("An image needs exactly one local path or image_sequence")
    if "path" in layer:
        if not isinstance(layer["path"], str) or not layer["path"].strip():
            raise ValueError("Image layer needs a nonempty local path")
        if "://" in layer["path"]:
            raise ValueError("Remote assets are not supported; supply a local licensed file")
        return None
    value = layer["image_sequence"]
    if not isinstance(value, dict) or set(value)-{"manifest", "start_frame", "outside"} or not {"manifest", "start_frame"} <= set(value):
        raise ValueError("image_sequence requires manifest/start_frame and permits only optional outside")
    if not isinstance(value["manifest"], str) or not value["manifest"].strip():
        raise ValueError("image_sequence manifest must be a local file")
    if type(value["start_frame"]) is not int or value["start_frame"] < 0:
        raise ValueError("image_sequence start_frame must be a nonnegative master-frame integer")
    if not isinstance(value.get("outside", "error"), str) or value.get("outside", "error") not in {"error", "hold", "transparent"}:
        raise ValueError("image_sequence outside must be error, hold or transparent")
    motion = layer.get("_physical_motion", layer.get("physical_motion", {}))
    if isinstance(motion, dict) and motion.get("preset") in {"stopmotion_bg_swap", "hand_follow_path"}:
        raise ValueError("An image_sequence cannot also replace its source with physical sheets or a hand image")
    return {**value, "outside": value.get("outside", "error")}


def _read_json(data, label):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"{label} repeats JSON key {key}")
            result[key] = value
        return result
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                          parse_constant=lambda value: (_ for _ in ()).throw(ValueError(f"{label} contains {value}")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{label} must be valid UTF-8 JSON") from exc


def _decode(data, path, *, mode, size):
    try:
        with Image.open(BytesIO(data)) as opened:
            if opened.format != "PNG" or opened.mode != mode or opened.size != size or getattr(opened, "n_frames", 1) != 1:
                raise ValueError(f"Sequence PNG format/mode/dimensions do not match its manifest: {path}")
            if opened.getexif().get(274, 1) != 1:
                raise ValueError(f"Sequence PNG must have its orientation already applied: {path}")
            opened.load()
            image = opened.copy()
            image.info.update(opened.info)
            if "documentary_collage_pregrade" in image.info:
                # Verify original pixel/grade identity without replacing a
                # disclosed preserved treatment by its requested chapter.
                from .collage_looks import _read_marker
                _read_marker(image)
                image.info["sequence_pregrade_receipt_verified"] = True
            return image
    except (OSError, SyntaxError) as exc:
        raise ValueError(f"Sequence PNG cannot be decoded: {path}") from exc


class RasterSequence:
    """Immutable manifest identity plus measured properties of every PNG."""
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.raw = self.path.read_bytes()
        self.sha256 = hashlib.sha256(self.raw).hexdigest()
        value = _read_json(self.raw, "Raster sequence manifest")
        _object(value, _MANIFEST_FIELDS, "Raster sequence manifest")
        if value["schema"] != SCHEMA:
            raise ValueError(f"Raster sequence schema must be {SCHEMA}")
        _object(value["fps"], {"numerator", "denominator"}, "Sequence FPS")
        self.fps = Fraction(_positive(value["fps"]["numerator"], "FPS numerator"),
                            _positive(value["fps"]["denominator"], "FPS denominator"))
        self.size = (_positive(value["width"], "Sequence width"), _positive(value["height"], "Sequence height"))
        if math.prod(self.size) > 64_000_000:
            raise ValueError("Sequence source must stay below 64 million pixels")
        self.count = _positive(value["frame_count"], "Sequence frame_count")
        if not isinstance(value["track"], str) or value["track"] not in {"foreground", "background"}:
            raise ValueError("Sequence track must be foreground or background")
        expected_mode = "RGBA" if value["track"] == "foreground" else "RGB"
        if value["mode"] != expected_mode:
            raise ValueError(f"Sequence {value['track']} must use actual {expected_mode} PNGs")
        _sha(value["look_profile_sha256"], "Sequence look_profile_sha256")
        if value["chapter_id"] is not None and (not isinstance(value["chapter_id"], str) or not value["chapter_id"].strip()):
            raise ValueError("Sequence chapter_id must be null or a nonempty chapter identity")
        source = value["source"]
        _object(source, _SOURCE_FIELDS, "Sequence original source")
        for key in ("manifest_sha256", "sha256"):
            _sha(source[key], "Sequence source "+key)
        if not isinstance(source["asset_id"], str) or not source["asset_id"].strip():
            raise ValueError("Sequence source asset_id must be nonempty")
        if not isinstance(source["start_seconds"], str):
            raise ValueError("Sequence source start_seconds must be an exact rational string")
        try:
            start = Fraction(source["start_seconds"])
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("Sequence source start_seconds must be an exact rational string") from exc
        if start < 0 or _positive(source["extracted_frame_count"], "Source extracted_frame_count") != self.count:
            raise ValueError("Sequence source extraction start/count must agree with the actual sequence")
        rows = value["frames"]
        if not isinstance(rows, list) or len(rows) != self.count:
            raise ValueError("Sequence frames must contain exactly frame_count entries")
        self.rows = []
        used = set()
        totals = {"transparent_pixels": 0, "opaque_pixels": 0, "partial_pixels": 0}
        for index, row in enumerate(rows):
            _object(row, {"index", "path", "sha256"}, "Sequence frame")
            if type(row["index"]) is not int or row["index"] != index:
                raise ValueError("Sequence frame indices must be contiguous, ordered and zero-based")
            _sha(row["sha256"], "Sequence frame sha256")
            frame_path = _relative(self.path.parent, row["path"], "Sequence frame path")
            if frame_path in used:
                raise ValueError("Every sequence frame must have its own path; byte-identical held PNGs are allowed")
            used.add(frame_path)
            raw = frame_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != row["sha256"]:
                raise ValueError(f"Sequence frame hash mismatch: {frame_path}")
            image = _decode(raw, frame_path, mode=value["mode"], size=self.size)
            if value["track"] == "foreground":
                histogram = image.getchannel("A").histogram()
                alpha = {"transparent_pixels": histogram[0], "opaque_pixels": histogram[255],
                         "partial_pixels": sum(histogram[1:255])}
            else:
                alpha = {"transparent_pixels": 0, "opaque_pixels": math.prod(self.size), "partial_pixels": 0}
            for key in totals:
                totals[key] += alpha[key]
            self.rows.append({**row, "absolute_path": str(frame_path), "alpha": alpha,
                              "pregrade_receipt_verified": bool(image.info.get("sequence_pregrade_receipt_verified"))})
        if value["track"] == "foreground" and (not totals["transparent_pixels"] or not totals["opaque_pixels"]):
            raise ValueError("Foreground sequence needs measured transparent support and solid alpha-255 core pixels; an opaque box or wholly empty sequence is not a cutout")
        self.value = value
        self.alpha = {**totals, "scope": "All original source PNG alpha pixels; no semantic silhouette or playback verdict"}

    def unchanged(self):
        if self.path.read_bytes() != self.raw:
            raise ValueError(f"Raster sequence manifest changed after validation: {self.path}")

    def assets(self):
        return [self.path, *[Path(row["absolute_path"]) for row in self.rows]]


@dataclass(frozen=True)
class SequenceSelection:
    sequence: RasterSequence
    record: dict
    raw: bytes | None

    @property
    def cache_key(self):
        return f"{self.sequence.sha256}:{self.record['selected_index']}"

    def image(self):
        if self.raw is None:
            return Image.new("RGBA", self.sequence.size, (0, 0, 0, 0))
        result = _decode(self.raw, self.record["selected_path"], mode=self.sequence.value["mode"], size=self.sequence.size)
        metadata = dict(result.info)
        result = result.convert("RGBA")
        result.info.update(metadata)
        return result


class SequenceRegistry:
    """Load all sequence sources once, then supply exact verified selections."""
    def __init__(self, scene, root, fps, profile=None):
        self.root = Path(root).resolve()
        self.fps = Fraction(str(fps))
        if self.fps <= 0:
            raise ValueError("Sequence consumer needs a positive master FPS")
        self.sequences = {}
        for shot in scene.get("shots", []):
            pairs = {}
            for layer in shot.get("layers", []):
                spec = validate_image_spec(layer)
                if spec is None:
                    continue
                path = _manifest_path(self.root, spec["manifest"])
                sequence = self.sequences.get(str(path))
                if sequence is None:
                    sequence = self.sequences[str(path)] = RasterSequence(path)
                self._profile_identity(sequence, layer, profile)
                source = sequence.value["source"]
                identity = (source["manifest_sha256"], source["asset_id"], source["sha256"])
                pairs.setdefault(identity, []).append((sequence, spec))
            for rows in pairs.values():
                if {sequence.value["track"] for sequence, _ in rows} != {"foreground", "background"}:
                    continue
                contracts = {(sequence.fps, sequence.count, sequence.size,
                              Fraction(sequence.value["source"]["start_seconds"]),
                              sequence.value["source"]["extracted_frame_count"], spec["start_frame"], spec["outside"],
                              sequence.value["look_profile_sha256"], sequence.value["chapter_id"])
                             for sequence, spec in rows}
                if len(contracts) != 1:
                    raise ValueError("Paired foreground/background sequence clocks, trims, dimensions, counts, master starts, outside behavior and profile/chapter must agree exactly")

    @staticmethod
    def _profile_identity(sequence, layer, profile):
        if profile is None:
            return
        compact = layer.get("_profile_look", {})
        wanted = (profile.get("_runtime", {}).get("sha256"), compact.get("_active_chapter"))
        actual = (sequence.value["look_profile_sha256"], sequence.value["chapter_id"])
        if actual != wanted and not (layer.get("pregrade_policy") == "preserve_existing" and
                isinstance(layer.get("pregrade_reason"), str) and layer["pregrade_reason"].strip()):
            raise ValueError("Sequence profile/chapter differs from its bound layer; preserving an existing grade requires explicit pregrade_policy and reason")

    def assets(self):
        return sorted({path for sequence in self.sequences.values() for path in sequence.assets()})

    def describe(self):
        return [{"manifest": str(sequence.path), "manifest_sha256": sequence.sha256,
                 "track": sequence.value["track"], "mode": sequence.value["mode"],
                 "fps": str(sequence.fps), "size": list(sequence.size), "frame_count": sequence.count,
                 "verified_png_count": len(sequence.rows), "alpha": dict(sequence.alpha),
                 "source": dict(sequence.value["source"]),
                 "look_profile_sha256": sequence.value["look_profile_sha256"],
                 "chapter_id": sequence.value["chapter_id"],
                 "verification_scope": "Every source PNG byte digest, mode, size and decoded alpha; selected bytes are rechecked before source use"}
                for _, sequence in sorted(self.sequences.items())]

    def selection(self, layer, frame):
        spec = validate_image_spec(layer)
        if spec is None:
            raise ValueError("Sequence selection requires an image_sequence layer")
        if isinstance(frame, bool):
            raise ValueError("Sequence source frame must be finite")
        try:
            clock = Fraction(str(frame))
        except (ValueError, ZeroDivisionError) as exc:
            raise ValueError("Sequence source frame must be finite") from exc
        stamp = math.floor(clock+Fraction(1, 2))
        sequence = self.sequences[str(_manifest_path(self.root, spec["manifest"]))]
        sequence.unchanged()
        exact = Fraction(stamp-spec["start_frame"])*sequence.fps/self.fps
        index = math.floor(exact)
        action = "in_range"
        if not 0 <= index < sequence.count:
            action = spec["outside"]
            if action == "error":
                raise ValueError(f"Master frame {stamp} selects source index {index} outside sequence {sequence.path}")
            index = min(sequence.count-1, max(0, index)) if action == "hold" else None
        row = sequence.rows[index] if index is not None else None
        raw = Path(row["absolute_path"]).read_bytes() if row else None
        if raw is not None and hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError(f"Selected sequence frame changed after validation: {row['absolute_path']}")
        record = {"schema": SCHEMA, "manifest": str(sequence.path), "manifest_sha256": sequence.sha256,
                  "track": sequence.value["track"], "master_frame": stamp, "master_fps": str(self.fps),
                  "source_fps": str(sequence.fps), "start_frame": spec["start_frame"],
                  "source_position": str(exact), "selected_index": index,
                  "selected_path": row["absolute_path"] if row else None,
                  "selected_sha256": row["sha256"] if row else None,
                  "outside": spec["outside"], "action": action, "size": list(sequence.size),
                  "alpha": row["alpha"] if row else {"transparent_pixels": math.prod(sequence.size), "opaque_pixels": 0, "partial_pixels": 0},
                  "pregrade_receipt_verified": row["pregrade_receipt_verified"] if row else False,
                  "look_profile_sha256": sequence.value["look_profile_sha256"],
                  "chapter_id": sequence.value["chapter_id"],
                  "clock_scope": "Nearest integer master stamp, then exact rational floor to a discrete source index; no source-frame interpolation"}
        return SequenceSelection(sequence, record, raw)
