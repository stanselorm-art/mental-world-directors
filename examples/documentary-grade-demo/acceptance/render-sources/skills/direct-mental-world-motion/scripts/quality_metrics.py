"""Frame-local warning measurements, never aesthetic or semantic certification.

Picture luma is gamma-encoded R'G'B' weighted with Rec. 709 coefficients. Text
contrast separately uses linearized sRGB relative luminance and the W3C ratio:
https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
All geometry is in native delivery pixels. These routines keep no frame history.
"""
from __future__ import annotations

import math
import re

import numpy as np
from PIL import Image, ImageFilter

LUMA_COEFFICIENTS = np.array([.2126, .7152, .0722], dtype=np.float32)
CONTRAST_THRESHOLDS = {"body": 4.5, "large": 3.0}


def _number(value, label, lower=0, upper=None):
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{label} must be a finite number, not a Boolean")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number") from exc
    if not math.isfinite(result) or result < lower or (upper is not None and result > upper):
        raise ValueError(f"{label} is outside its supported finite range")
    return result


def _rgb(image):
    """Return opaque normalized encoded RGB; floats must already be 0..1."""
    if isinstance(image, Image.Image):
        if image.mode not in {"RGB", "L", "RGBA"}:
            image = image.convert("RGBA")
        array = np.asarray(image)
    else:
        array = np.asarray(image)
    if array.ndim == 2:
        array = np.repeat(array[:, :, None], 3, axis=2)
    if array.ndim != 3 or array.shape[2] not in {3, 4} or min(array.shape[:2]) <= 0:
        raise ValueError("Image must be a nonempty H×W RGB image")
    if array.dtype.kind not in "uif" or not np.isfinite(array).all():
        raise ValueError("Image channels must be finite numeric values")
    upper = 1 if array.dtype.kind == "f" else 255
    if np.min(array) < 0 or np.max(array) > upper:
        raise ValueError("Integer image channels must be 0..255; float channels must be 0..1")
    if array.shape[2] == 4:
        if not np.all(array[:, :, 3] == upper):
            raise ValueError("Composite transparent pixels over their actual delivery background before measuring")
        array = array[:, :, :3]
    return array.astype(np.float32) / upper


def luminance(image):
    """Rec. 709-coefficient encoded-domain luma Y', range 0..1, not linear light."""
    return _rgb(image) @ LUMA_COEFFICIENTS


def _smooth(array):
    # A separable binomial blur suppresses fine random grain without allocating
    # a full-resolution RGB intermediate or relying on integer Pillow rounding.
    weights = (1 / 16, 4 / 16, 6 / 16, 4 / 16, 1 / 16)
    padded = np.pad(array, ((0, 0), (2, 2)), mode="edge")
    horizontal = np.zeros_like(array)
    for offset, weight in enumerate(weights):
        horizontal += padded[:, offset:offset + array.shape[1]] * weight
    padded = np.pad(horizontal, ((2, 2), (0, 0)), mode="edge")
    result = np.zeros_like(array)
    for offset, weight in enumerate(weights):
        result += padded[offset:offset + array.shape[0], :] * weight
    return result


def _tiles(array, tile_size):
    height, width = array.shape
    rows, columns = math.ceil(height / tile_size), math.ceil(width / tile_size)
    padded = np.pad(array, ((0, rows * tile_size - height), (0, columns * tile_size - width)), mode="edge")
    blocks = padded.reshape(rows, tile_size, columns, tile_size).transpose(0, 2, 1, 3)
    row_sizes = np.minimum(tile_size, height - np.arange(rows) * tile_size)
    col_sizes = np.minimum(tile_size, width - np.arange(columns) * tile_size)
    return blocks, row_sizes[:, None] * col_sizes[None, :]


def frame_metrics(rgb, *, tile_size=32, flat_std_threshold=.01, flat_edge_threshold=.02):
    """Measure encoded-domain mean luma and near-flat tile area.

    A tile is near-flat when its lightly smoothed luminance has low variance and
    low mean adjacent-pixel gradient. Raw versus smoothed fractions are retained:
    added fine grain must not by itself certify rich material texture. Partial
    edge tiles are edge-padded for statistics but weighted by real pixel area.
    """
    if type(tile_size) is not int or not 4 <= tile_size <= 512:
        raise ValueError("tile_size must be an integer from 4 through 512")
    std_limit = _number(flat_std_threshold, "flat_std_threshold", 0, 1)
    edge_limit = _number(flat_edge_threshold, "flat_edge_threshold", 0, 1)
    y = luminance(rgb)
    raw, area = _tiles(y, tile_size)
    smooth, _ = _tiles(_smooth(y), tile_size)
    raw_std = raw.std(axis=(2, 3), dtype=np.float64)
    structure_std = smooth.std(axis=(2, 3), dtype=np.float64)
    edge = .5 * (np.mean(np.abs(np.diff(smooth, axis=2)), axis=(2, 3), dtype=np.float64)
                 + np.mean(np.abs(np.diff(smooth, axis=3)), axis=(2, 3), dtype=np.float64))
    near_flat = (structure_std <= std_limit) & (edge <= edge_limit)
    raw_flat = raw_std <= std_limit
    total = int(y.size)
    return {
        "mean_luminance": float(np.mean(y, dtype=np.float64)),
        "near_flat_fraction": float(area[near_flat].sum() / total),
        "raw_near_flat_fraction": float(area[raw_flat].sum() / total),
        "high_frequency_only_fraction": float(area[near_flat & ~raw_flat].sum() / total),
        "mean_raw_tile_std": float(np.sum(raw_std * area) / total),
        "mean_structural_tile_std": float(np.sum(structure_std * area) / total),
        "mean_structural_edge": float(np.sum(edge * area) / total),
        "tile_size": tile_size, "tile_count": int(area.size), "pixel_count": total,
        "thresholds": {"smoothed_std": std_limit, "smoothed_mean_gradient": edge_limit},
        "luminance_domain": "gamma-encoded normalized RGB; Rec. 709 coefficients; unit 0..1",
        "method": "native-resolution luma; separable 5-tap binomial blur; area-weighted edge-padded tiles",
        "limitations": ["Luma statistics do not identify a material, meaningful visual detail or intentional negative space.",
                        "Fine grain or fine patterned texture may occupy the same high-frequency-only category.",
                        "Color-only structure and gradients can cause false positives or false negatives; inspect the actual frame."]
    }


def motion_difference(previous, current, *, sample_size=(96, 54), blur_radius=1.0):
    """Normalized structural RGB mean absolute difference after area reduction.

    Fine independent grain is averaged down before blur; small native frames
    offer less averaging, so grain can still increase their score. A small score
    suggests a freeze candidate; it cannot exclude tiny, slow, local or subpixel motion.
    Compare cumulative anchors as well as adjacent frames for long slow drifts.
    """
    if not isinstance(sample_size, (tuple, list)) or len(sample_size) != 2 or any(type(v) is not int or not 2 <= v <= 2048 for v in sample_size):
        raise ValueError("sample_size must contain two integer dimensions from 2 through 2048")
    radius = _number(blur_radius, "blur_radius", 0, 20)
    first, second = _rgb(previous), _rgb(current)
    if first.shape != second.shape:
        raise ValueError("Motion comparison needs frames with identical native dimensions")
    height, width = first.shape[:2]
    scale = min(1, sample_size[0] / width, sample_size[1] / height)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    def reduced(array):
        image = Image.fromarray(np.rint(array * 255).astype(np.uint8), "RGB")
        image = image.resize(size, Image.Resampling.BOX)
        if radius:
            image = image.filter(ImageFilter.GaussianBlur(radius))
        return np.asarray(image, dtype=np.float32) / 255
    return float(np.mean(np.abs(reduced(first) - reduced(second)), dtype=np.float64))


def relative_luminance(rgb):
    """Linearized sRGB relative luminance used by the W3C contrast formula."""
    values = np.asarray(rgb, dtype=np.float64)
    if values.shape[-1:] != (3,) or not np.isfinite(values).all() or np.min(values) < 0 or np.max(values) > 1:
        raise ValueError("Relative-luminance input must have three finite normalized RGB channels")
    linear = np.where(values <= .04045, values / 12.92, ((values + .055) / 1.055) ** 2.4)
    return linear @ np.array([.2126, .7152, .0722], dtype=np.float64)


def _ratio(first, second):
    return (np.maximum(first, second) + .05) / (np.minimum(first, second) + .05)


def _box(value, label, *, integer=False):
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError(f"{label} must be [x, y, width, height]")
    if any(isinstance(v, (bool, np.bool_)) for v in value):
        raise ValueError(f"{label} cannot use Boolean coordinates")
    if integer and any(type(v) is not int for v in value):
        raise ValueError(f"{label} must use integer native-pixel coordinates")
    try:
        result = [float(v) for v in value]
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError(f"{label} coordinates must be finite") from exc
    if not all(math.isfinite(v) for v in result) or result[2] <= 0 or result[3] <= 0:
        raise ValueError(f"{label} needs finite coordinates and positive dimensions")
    return [int(v) for v in result] if integer else result


def _mask(value, frame_shape, region, threshold, label):
    if isinstance(value, Image.Image):
        value = np.asarray(value)
    else:
        value = np.asarray(value)
    if value.ndim != 2 or value.dtype.kind not in "buif" or not np.isfinite(value).all():
        raise ValueError(f"{label} must be a finite single-channel mask")
    x, y, width, height = region
    if value.shape == frame_shape:
        value = value[y:y + height, x:x + width]
    elif value.shape != (height, width):
        raise ValueError(f"{label} must match the full frame or declared region dimensions")
    if value.dtype.kind == "f":
        if np.min(value) < 0 or np.max(value) > 1:
            raise ValueError(f"{label} floating coverage must be 0..1")
        coverage = value.astype(np.float32)
    else:
        if np.min(value) < 0 or np.max(value) > 255:
            raise ValueError(f"{label} integer coverage must be 0..255")
        coverage = value.astype(np.float32) / (1 if np.max(value) <= 1 else 255)
    return coverage >= threshold


def _ink(value):
    if isinstance(value, str):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("ink_rgb hex must be #RRGGBB")
        value = [int(value[i:i + 2], 16) for i in (1, 3, 5)]
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ValueError("ink_rgb must be #RRGGBB or three 0..255 encoded channels")
    return np.array([_number(v, "ink_rgb channel", 0, 255) / 255 for v in value], dtype=np.float64)


def text_contrast(rgb, *, region, foreground_mask=None, background_mask=None,
                  ink_rgb=None, text_size="body", mask_threshold=.9, ring_pixels=4):
    """Local contrast triage from real decoded pixels or explicitly declared ink.

    Region = [x, y, width, height]. Masks cover the full frame or just the region.
    By default, at least 90% coverage selects solid glyph/background cores,
    excluding alpha fringes.
    Actual masks yield status='measured'; ink declaration alone yields 'heuristic'.
    Missing/empty evidence is 'unverified', never a fabricated passing ratio.
    """
    if not isinstance(text_size, str) or text_size not in CONTRAST_THRESHOLDS:
        raise ValueError("text_size must be body or large; size classification is caller-declared")
    threshold = CONTRAST_THRESHOLDS[text_size]
    result = {"status": "unverified", "ratio": None, "threshold": threshold, "below_threshold": None,
              "text_size": text_size, "method": None,
              "limitations": ["This is a local pixel warning, not a certificate of WCAG conformance or readability.",
                              "Large type is a caller declaration; delivery size, glyph geometry, time and motion need review.",
                              "Decoded SDR RGB is assumed sRGB for relative-luminance calculation; HDR requires an explicit display transform."]}
    array = _rgb(rgb)
    if region is None:
        result["reason"] = "No native-pixel text region was supplied"
        return result
    box = _box(region, "region", integer=True)
    x, y, width, height = box
    if x < 0 or y < 0 or x + width > array.shape[1] or y + height > array.shape[0]:
        raise ValueError("Text region must lie completely inside the actual decoded frame")
    level = _number(mask_threshold, "mask_threshold", .01, 1)
    if type(ring_pixels) is not int or not 2 <= ring_pixels <= 32:
        raise ValueError("ring_pixels must be an integer from 2 through 32")
    crop = array[y:y + height, x:x + width]
    foreground = None if foreground_mask is None else _mask(foreground_mask, array.shape[:2], box, level, "foreground_mask")
    background = None if background_mask is None else _mask(background_mask, array.shape[:2], box, level, "background_mask")
    if foreground is not None and background is not None and np.any(foreground & background):
        raise ValueError("Foreground and background masks cannot select the same pixels")
    result.update({"region": box, "mask_threshold": level})
    if foreground is not None:
        if not np.any(foreground):
            result["reason"] = "No solid foreground pixels were selected"
            return result
        if background is None:
            mask_image = Image.fromarray(foreground.astype(np.uint8) * 255, "L")
            outer = np.asarray(mask_image.filter(ImageFilter.MaxFilter(2 * ring_pixels + 1))) > 0
            inner = np.asarray(mask_image.filter(ImageFilter.MaxFilter(3))) > 0
            background = outer & ~inner
            result["method"] = "decoded glyph-core pixels and derived local background ring"
            result["ring_pixels"] = ring_pixels
            result["limitations"].append("The surrounding ring estimates local background; it cannot recover pixels hidden beneath an opaque glyph.")
        else:
            result["method"] = "decoded foreground/background core pixels selected by supplied masks"
        foreground_luma = relative_luminance(crop[foreground])
        result["status"] = "measured"
        result["foreground_pixels"] = int(np.count_nonzero(foreground))
        result["declared_ink_used"] = False
    elif ink_rgb is not None:
        ink = _ink(ink_rgb)
        foreground_luma = np.atleast_1d(relative_luminance(ink))
        distance = np.max(np.abs(crop - ink), axis=2)
        if background is None:
            background = distance > 3 / 255
        result.update({"status": "heuristic", "method": "declared ink versus sampled region background",
                       "declared_ink_used": True, "ink_rgb": [float(v * 255) for v in ink],
                       "ink_match_pixels": int(np.count_nonzero(distance <= 3 / 255)), "foreground_pixels": None})
        result["limitations"].append("The ink color is declared, not recovered from glyph pixels; a high ratio does not establish that text was rendered or has that color.")
    else:
        result["reason"] = "No foreground mask or declared ink color was supplied"
        return result
    if background is None or not np.any(background):
        result.update({"status": "unverified", "reason": "No usable local background pixels were selected"})
        return result
    background_luma = np.unique(relative_luminance(crop[background]))
    # For every selected glyph-core value find the closest background luminance
    # above/below it. This avoids an N × M pair matrix while retaining the minimum
    # contrast pair in the declared local region, with no threshold rounding.
    indices = np.searchsorted(background_luma, foreground_luma)
    lower = background_luma[np.clip(indices - 1, 0, len(background_luma) - 1)]
    upper = background_luma[np.clip(indices, 0, len(background_luma) - 1)]
    ratios = np.minimum(_ratio(foreground_luma, lower), _ratio(foreground_luma, upper))
    value = float(np.min(ratios))
    result.update({"ratio": value, "ratio_p05": float(np.percentile(ratios, 5)),
                   "ratio_median": float(np.median(ratios)), "below_threshold": value < threshold,
                   "background_pixels": int(np.count_nonzero(background)),
                   "foreground_luminance_range": [float(np.min(foreground_luma)), float(np.max(foreground_luma))],
                   "background_luminance_range": [float(background_luma[0]), float(background_luma[-1])],
                   "relative_luminance_domain": "linearized sRGB with 0.04045 breakpoint; ratio = (Llighter + .05) / (Ldarker + .05)"})
    result["limitations"].append("The minimum is conservative across selected pixels in this local region; wide/mistaken masks can pair unrelated colors and cause warnings.")
    return result


def logo_clearspace(logo_box, *, clearspace, obstacles, frame_size):
    """Check declared rectangles, never infer actual logo or obstacle pixels."""
    result = {"status": "unverified", "violations": [], "intersections": [], "violation": None, "expanded_box": None,
              "limitations": ["Geometry is caller-supplied. This does not find logos, verify logo identity or prove that every visible obstacle was declared."]}
    if logo_box is None or clearspace is None or obstacles is None or frame_size is None:
        result["reason"] = "Logo, clear-space, obstacle inventory and frame dimensions must all be supplied"
        return result
    box = _box(logo_box, "logo_box")
    if not isinstance(frame_size, (tuple, list)) or len(frame_size) != 2 or any(type(v) is not int or v <= 0 for v in frame_size):
        raise ValueError("frame_size must contain positive integer width, height")
    if isinstance(clearspace, (list, tuple)):
        if len(clearspace) != 4:
            raise ValueError("clearspace must be a scalar or [left, top, right, bottom]")
        left, top, right, bottom = [_number(v, "clearspace") for v in clearspace]
    else:
        left = top = right = bottom = _number(clearspace, "clearspace")
    if not isinstance(obstacles, list):
        raise ValueError("obstacles must be an explicit list, including [] when declared empty")
    x, y, width, height = box
    expanded = [x - left, y - top, width + left + right, height + top + bottom]
    ex, ey, ew, eh = expanded
    outside = {"left": max(0, -ex), "top": max(0, -ey),
               "right": max(0, ex + ew - frame_size[0]), "bottom": max(0, ey + eh - frame_size[1])}
    for edge, distance in outside.items():
        if distance > 0:
            result["violations"].append({"kind": "frame_edge", "edge": edge, "outside_pixels": distance})
    for index, obstacle in enumerate(obstacles):
        identity = str(index + 1)
        if isinstance(obstacle, dict):
            identity = obstacle.get("id", identity)
            if not isinstance(identity, str) or not identity.strip():
                raise ValueError("Obstacle id must be a nonempty string when supplied")
            obstacle = obstacle.get("box")
        ox, oy, ow, oh = _box(obstacle, f"obstacle {identity}")
        ix, iy = max(ex, ox), max(ey, oy)
        iw, ih = min(ex + ew, ox + ow) - ix, min(ey + eh, oy + oh) - iy
        if iw > 0 and ih > 0:
            item = {"kind": "obstacle_overlap", "obstacle_id": identity, "intersection": [ix, iy, iw, ih], "area_pixels": iw * ih}
            result["intersections"].append(item)
            result["violations"].append(item)
    result.update({"status": "measured", "logo_box": box, "expanded_box": expanded,
                   "clearspace": [left, top, right, bottom], "frame_size": list(frame_size),
                   "obstacle_count": len(obstacles), "violation": bool(result["violations"]),
                   "scope": "Declared rectangle intersections and frame boundaries; edge-touching without positive area is not overlap"})
    return result
