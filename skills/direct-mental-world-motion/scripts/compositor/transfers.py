"""Registered 2.5D cutout transfers, using only Pillow and NumPy.

The director supplies the two actual object layers and their relationship.
This module does not infer identity, invent a landmark or generate artwork.
It registers each horizontal silhouette envelope and moves those envelopes to
one intermediate geometry. A travelling, one-pixel antialiased seam gives each
part of that geometry one source surface, rather than dissolving two unrelated
sets of internal detail and alpha coverage over the entire object.
Holes and disconnected small details can change coverage during a morph; this
is a scanline image morph, not optical flow or a reconstruction of unseen 3D.
"""
# The new original projective transfer/material geometry supports physical
# recipes adapted from 99phx/documentary-collage-motion, commit
# c2c32f4f26680fad736008cfea066403c24473c7, references/03-transitions-catalog.md
# and references/09-v2-physical-craft-and-seams.md. Recipe copyright (c) 2026
# Paul Dantas, MIT; retained notice:
# third_party/documentary-collage-motion/LICENSE. No projection mathematics
# was copied from that source and no separate hosted animator is required.
from __future__ import annotations

import numpy as np
import math
from PIL import Image, ImageDraw, ImageFilter


def _hull(points):
    """Monotone outer support guide; this polygon is never visible artwork."""
    points = sorted(set(points))
    def cross(o, a, b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lower, upper = [], []
    for point in points:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0: lower.pop()
        lower.append(point)
    for point in reversed(points):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0: upper.pop()
        upper.append(point)
    return lower[:-1]+upper[:-1]


def _guide(pixels):
    alpha = pixels[..., 3]
    maximum = int(alpha.max())
    if maximum == 0:
        raise ValueError("A transferred object must have visible alpha geometry")
    # Real materials can be translucent (the authored river is alpha140).
    # A high-alpha core would exclude them, leave one-pixel guide rows and
    # stretch their remaining pixels into ribbons. Include all actual support.
    solid = alpha > 0
    rows = np.flatnonzero(solid.any(axis=1))
    left = np.argmax(solid[rows], axis=1)
    right = solid.shape[1] - 1 - np.argmax(solid[rows, ::-1], axis=1)
    points = [(int(x), int(y)) for side in (left, right) for x, y in zip(side, rows)]
    outline = _hull(points)
    if len(outline) >= 3:
        guide = Image.new("L", (solid.shape[1], solid.shape[0]))
        ImageDraw.Draw(guide).polygon(outline, fill=255)
        solid = np.asarray(guide) > 0
        rows = np.flatnonzero(solid.any(axis=1))
        left = np.argmax(solid[rows], axis=1)
        right = solid.shape[1] - 1 - np.argmax(solid[rows, ::-1], axis=1)
    left, right = left.astype(np.float32), right.astype(np.float32)
    # A one-pixel line still needs a finite interval for the inverse mapping.
    right = np.maximum(right, left + 1)
    return {"top": float(rows[0]), "bottom": float(max(rows[0] + 1, rows[-1])),
            "rows": rows.astype(np.float32), "left": left, "right": right}


def _inverse_transport(output, middle_low, middle_high, source_low, source_high):
    """Deform supported geometry; carry exterior distance without magnifying it."""
    interior = source_low+(output-middle_low)/np.maximum(1., middle_high-middle_low)*(source_high-source_low)
    return np.where(output < middle_low, source_low+output-middle_low,
                    np.where(output > middle_high, source_high+output-middle_high, interior))


def _mesh_sample(image, output_left, output_right, source_y, source_left, source_right):
    """The same inverse scanline map, sampled by Pillow's compiled RGBa warp.

    A one-pixel output strip has an authored source quadrilateral. No reduced
    delivery raster or fewer scene samples are substituted for performance.
    """
    width, height = image.size
    columns = np.stack((np.zeros(height),
                        np.clip(np.rint((output_left[:-1]+output_left[1:])/2), 0, width),
                        np.clip(np.rint((output_right[:-1]+output_right[1:])/2), 0, width),
                        np.full(height, width)), axis=1).astype(np.int32)
    upper = _inverse_transport(columns, output_left[:-1, None], output_right[:-1, None],
                               source_left[:-1, None], source_right[:-1, None])
    lower = _inverse_transport(columns, output_left[1:, None], output_right[1:, None],
                               source_left[1:, None], source_right[1:, None])
    mesh = []
    for row in range(height):
        for column in range(3):
            x0, x1 = int(columns[row, column]), int(columns[row, column+1])
            if x1 <= x0: continue
            mesh.append(((x0, row, x1, row+1),
                         (float(upper[row, column]), float(source_y[row]),
                          float(lower[row, column]), float(source_y[row+1]),
                          float(lower[row, column+1]), float(source_y[row+1]),
                          float(upper[row, column+1]), float(source_y[row]))))
    return image.transform(image.size, Image.Transform.MESH, mesh, Image.Resampling.BICUBIC)


def ownership_mask(size, progress, direction="right", *, bounds=None):
    """Incoming spatial ownership, with at most a one-pixel mixing boundary.

    Bounds can follow each registered silhouette row. The same rule on the
    delivery raster also changes the compositing order of intersecting planes
    without dissolving their opaque surfaces. Coverage is carried by the two
    real sources; this mask never substitutes an opaque silhouette for alpha.
    """
    u = float(progress)
    if not 0 <= u <= 1: raise ValueError("Ownership progress must stay between zero and one")
    if direction not in {"left", "right", "up", "down"}: raise ValueError("Invalid ownership direction")
    width, height = size
    if u == 0: return np.zeros((height, width, 1), np.float32)
    if u == 1: return np.ones((height, width, 1), np.float32)
    vertical = direction in {"up", "down"}
    coordinate = (np.arange(height, dtype=np.float32)[:, None] if vertical
                  else np.arange(width, dtype=np.float32)[None, :])
    low, high = bounds if bounds is not None else (0., float((height if vertical else width)-1))
    if direction in {"left", "up"}: coordinate = low+high-coordinate
    boundary = low+u*(high-low+2)
    mask = np.clip(boundary-coordinate, 0, 1)
    return np.broadcast_to(mask, (height, width))[..., None]


class RegisteredMorph:
    """Reusable source registration; all temporal samples remain deterministic."""
    def __init__(self, outgoing, incoming, *, mode="silhouette_morph", direction="right"):
        if outgoing.mode != "RGBa" or incoming.mode != "RGBa":
            raise ValueError("A cutout morph requires associated-alpha RGBa sources")
        if mode not in {"same_object", "silhouette_morph"}: raise ValueError("Unknown registered transfer mode")
        if direction not in {"left", "right", "up", "down"}: raise ValueError("Invalid ownership direction")
        self.mode, self.direction = mode, direction
        self.size = max(outgoing.width, incoming.width), max(outgoing.height, incoming.height)
        self.images = tuple(image if image.size == self.size else
                            image.resize(self.size, Image.Resampling.BICUBIC)
                            for image in (outgoing, incoming))
        self.pixels = tuple(np.asarray(image) for image in self.images)
        self.guides = tuple(_guide(pixels) for pixels in self.pixels)
        self.identical = self.images[0].tobytes() == self.images[1].tobytes()
        self.control_v = np.unique(np.concatenate([
            (guide["rows"]-guide["top"])/(guide["bottom"]-guide["top"])
            for guide in self.guides]))
        self.control_edges = [(np.interp(self.control_v, (guide["rows"]-guide["top"])/(guide["bottom"]-guide["top"]), guide[side]))
                              for guide in self.guides for side in ("left", "right")]

    def motion_points(self, progress):
        """Controls for affine, scanline-deformation and material-seam motion.

        Every source envelope knot is included; a few bounding-box corners
        alone would miss a shape that changes inside a stationary rectangle.
        These are geometry probes, not additional rendered temporal states.
        """
        u = float(progress)
        if not 0 <= u <= 1: raise ValueError("Motion progress must stay between zero and one")
        width, height = self.size
        groups = [np.array([[0, 0], [width, 0], [width, height], [0, height]], np.float64)]
        if self.identical: return groups[0]
        a, b = self.guides
        top = (1-u)*a["top"]+u*b["top"]; bottom = (1-u)*a["bottom"]+u*b["bottom"]
        y = top+self.control_v*(bottom-top)
        al, ar, bl, br = self.control_edges
        left, right = (1-u)*al+u*bl, (1-u)*ar+u*br
        if self.mode == "silhouette_morph":
            groups.extend((np.column_stack((left, y)), np.column_stack((right, y))))
        if self.direction in {"left", "right"}:
            x = left+u*(right-left+2)
            if self.direction == "left": x = left+right-x
            groups.append(np.column_stack((x, y)))
        else:
            edge = top+u*(bottom-top+2)
            if self.direction == "up": edge = top+bottom-edge
            v = (edge-top)/(bottom-top)
            groups.append(np.array([[np.interp(v, self.control_v, left), edge],
                                    [np.interp(v, self.control_v, right), edge]]))
        return np.concatenate(groups)

    def render(self, progress):
        u = float(progress)
        if not 0 <= u <= 1:
            raise ValueError("Morph progress must stay between zero and one")
        if u == 0: return self.images[0]
        if u == 1: return self.images[1]
        if self.identical: return self.images[0]
        a, b = self.guides
        top = (1-u)*a["top"] + u*b["top"]
        bottom = (1-u)*a["bottom"] + u*b["bottom"]
        output_y = np.arange(self.size[1]+1, dtype=np.float32)
        maps = []
        for guide in self.guides:
            y = _inverse_transport(output_y, top, bottom, guide["top"], guide["bottom"])
            left = np.interp(y, guide["rows"], guide["left"]).astype(np.float32)
            right = np.interp(y, guide["rows"], guide["right"]).astype(np.float32)
            maps.append((y, left, right))
        left = (1-u)*maps[0][1] + u*maps[1][1]
        right = (1-u)*maps[0][2] + u*maps[1][2]
        # An unchanged object already has common normalized coordinates. Its
        # different cast shadow or material recession must not deform its
        # interior to a different convex hull at every exposure sample.
        warped = (self.images if self.mode == "same_object" else
                  [_mesh_sample(image, left, right, *mapping)
                   for image, mapping in zip(self.images, maps)])
        bounds = ((top, bottom) if self.direction in {"up", "down"}
                  else (left[:-1, None], right[:-1, None]))
        mask = ownership_mask(self.size, u, self.direction, bounds=bounds)
        seam = Image.fromarray(np.uint8(np.rint(mask[..., 0]*255)), "L")
        packed = np.asarray(Image.composite(warped[1], warped[0], seam)).copy()
        packed[..., :3] = np.minimum(packed[..., :3], packed[..., 3:4])
        return Image.frombytes("RGBa", self.size, packed.tobytes())


def transfer_geometry(outgoing, incoming, outgoing_size, incoming_size,
                      common_size, progress, spatial_progress):
    """One projected plane, with exact endpoint extent and continuous pose."""
    def blend(a, b, amount=progress): return a + (b-a)*amount
    physical = {}
    for axis, index in (("x", 0), ("y", 1)):
        physical["scale_" + axis] = blend(
            outgoing["scale"]*outgoing["scale_"+axis]*outgoing_size[index],
            incoming["scale"]*incoming["scale_"+axis]*incoming_size[index]) / common_size[index]
    result = {"x": blend(outgoing["x"], incoming["x"], spatial_progress),
            "y": blend(outgoing["y"], incoming["y"], spatial_progress),
            "rotation": blend(outgoing["rotation"], incoming["rotation"], spatial_progress),
            "scale": 1., **physical,
            "opacity": blend(outgoing["opacity"], incoming["opacity"]),
            "focus_blur": blend(outgoing["focus_blur"], incoming["focus_blur"])}
    # Preserve the real plane, including articulated pivots. Source extents
    # above are physical dimensions, so normalized pivot coordinates remain
    # meaningful when different raster sizes share this common source plane.
    # Keep the old dictionary/math exactly for ordinary affine transfers.
    if any(outgoing.get(key, 0) or incoming.get(key, 0) for key in ("rotation_x", "rotation_y")) or "pivot" in outgoing or "pivot" in incoming:
        result.update(rotation_x=blend(outgoing.get("rotation_x", 0), incoming.get("rotation_x", 0), spatial_progress),
                      rotation_y=blend(outgoing.get("rotation_y", 0), incoming.get("rotation_y", 0), spatial_progress),
                      perspective=blend(outgoing.get("perspective", 1050), incoming.get("perspective", 1050)),
                      pivot=[blend(a, b, spatial_progress) for a, b in zip(outgoing.get("pivot", [.5, .5]), incoming.get("pivot", [.5, .5]))])
    return result


def matrix_points(points, matrix):
    """Project actual controls with a forward homography, without flattening."""
    values = np.asarray(points, np.float64)
    homogeneous = np.asarray(matrix, np.float64)@np.column_stack((values, np.ones(len(values)))).T
    if not np.all(np.isfinite(homogeneous)) or np.any(homogeneous[2] <= 1e-9):
        raise ValueError("Projective transfer crosses its camera plane")
    return (homogeneous[:2]/homogeneous[2]).T


def homography_from_quad(size, quad):
    """Unique map from a source rectangle to its four real projected corners."""
    w, h = size
    source = ((0., 0.), (w, 0.), (w, h), (0., h))
    rows, targets = [], []
    for (x, y), (u, v) in zip(source, np.asarray(quad, np.float64)):
        rows.extend(([x, y, 1, 0, 0, 0, -u*x, -u*y],
                     [0, 0, 0, x, y, 1, -v*x, -v*y]))
        targets.extend((u, v))
    try: matrix = np.append(np.linalg.solve(np.asarray(rows), np.asarray(targets)), 1).reshape(3, 3)
    except np.linalg.LinAlgError as exc: raise ValueError("Projective transfer has a singular plane") from exc
    if not np.all(np.isfinite(matrix)) or abs(np.linalg.det(matrix)) < 1e-10:
        raise ValueError("Projective transfer has a singular plane")
    matrix_points(source, matrix)
    return matrix


def plane_points(points, transform, size):
    """Project source-plane controls by the same affine map as warp_plane."""
    values = np.asarray(points, np.float64)-np.array(size, np.float64)/2
    values *= [transform["scale"]*transform["scale_x"], transform["scale"]*transform["scale_y"]]
    angle = math.radians(transform["rotation"]); c, s = math.cos(angle), math.sin(angle)
    return values@np.array([[c, s], [-s, c]])+[transform["x"], transform["y"]]


def reading_surface_geometry(outgoing, incoming, outgoing_size, incoming_size,
                             source_size, progress, spatial_progress, incoming_half,
                             project_matrix=None):
    """One surface grows to the union, then settles around the next copy.

    The currently owned copy's full original footprint is always enclosed.
    Copy itself is never scaled, translated or faded by this construction.
    """
    def corners(size):
        w, h = size
        return np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float64)
    projective = any(pose.get("rotation_x", 0) or pose.get("rotation_y", 0) or "_plane_matrix" in pose
                     for pose in (outgoing, incoming))
    if projective:
        if project_matrix is None: raise ValueError("Projective reading surfaces require the shared plane matrix evaluator")
        old = matrix_points(corners(outgoing_size), project_matrix(outgoing, outgoing_size))
        new = matrix_points(corners(incoming_size), project_matrix(incoming, incoming_size))
        moving = old+(new-old)*spatial_progress
        points = np.concatenate((old if incoming_half else new, moving))
        # Both halves meet at the same projective material plane. Enclose the
        # actual currently owned reading footprint in that plane's coordinates
        # rather than substituting an affine screen rectangle for tilted type.
        ratio = .5*progress if incoming_half else .5+.5*progress
        base = homography_from_quad(source_size, old+(new-old)*ratio)
        inverse = np.linalg.inv(base)
        projected = inverse@np.column_stack((points, np.ones(len(points)))).T
        if np.any(np.abs(projected[2]) < 1e-9): raise ValueError("Reading surface union crosses infinity")
        local = (projected[:2]/projected[2]).T
        low, high = local.min(axis=0), local.max(axis=0)
        extent = high-low
        if np.any(extent <= 0): raise ValueError("Reading surface union is empty")
        transform = base@np.array([[extent[0]/source_size[0], 0, low[0]],
                                   [0, extent[1]/source_size[1], low[1]], [0, 0, 1.]])
        transform /= transform[2, 2]
        owned = outgoing if incoming_half else incoming
        centre = matrix_points([[source_size[0]/2, source_size[1]/2]], transform)[0]
        return {"x": float(centre[0]), "y": float(centre[1]), "rotation": 0.,
                "scale": 1., "scale_x": 1., "scale_y": 1.,
                "opacity": owned["opacity"], "focus_blur": owned["focus_blur"],
                "_plane_matrix": transform.tolist()}
    old = plane_points(corners(outgoing_size), outgoing, outgoing_size)
    new = plane_points(corners(incoming_size), incoming, incoming_size)
    moving = old+(new-old)*spatial_progress
    owned = outgoing if incoming_half else incoming
    points = np.concatenate((old if incoming_half else new, moving))
    rotation = outgoing["rotation"]*(1-progress) if incoming_half else incoming["rotation"]*progress
    angle = math.radians(rotation); c, s = math.cos(angle), math.sin(angle)
    # Work in this surface's axes; taking the union encloses rotated copy too.
    aligned = points@np.array([[c, -s], [s, c]])
    low, high = aligned.min(axis=0), aligned.max(axis=0)
    centre = ((low+high)/2)@np.array([[c, s], [-s, c]])
    return {"x": float(centre[0]), "y": float(centre[1]), "rotation": rotation,
            "scale": 1., "scale_x": float((high[0]-low[0])/source_size[0]),
            "scale_y": float((high[1]-low[1])/source_size[1]),
            "opacity": owned["opacity"], "focus_blur": owned["focus_blur"]}


def sweep_plane(warped, dx, dy, size):
    """Integrate local translation within one temporal exposure bin.

    Three/five isolated sharp poses alias fast thin edges into repeated lines.
    Each actual scene sample represents a finite exposure interval. Its local
    constant-velocity sweep fills that interval in associated alpha; distinct
    scene states, rotation and shape change still use the actual scene samples.
    """
    if warped is None: return None
    distance = math.hypot(dx, dy)
    if distance < .5: return warped
    plane, x, y = warped
    pad = math.ceil(distance/2)+3
    h, w = plane.shape[:2]
    packed = np.uint8(np.rint(np.clip(plane, 0, 1)*255))
    image = Image.frombytes("RGBa", (w, h), packed.tobytes())
    extent = w+2*pad, h+2*pad
    padded = Image.new("RGBa", extent); padded.paste(image, (pad, pad))
    angle = math.degrees(math.atan2(dy, dx))
    rotated = padded.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
    blurred = rotated.filter(ImageFilter.BoxBlur((distance/2, 0)))
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    # Map directly back into the exact original padded extent. Two expanded
    # rotate/crop operations can otherwise introduce half-pixel centre jumps.
    transform = (c, s, blurred.width/2-c*extent[0]/2-s*extent[1]/2,
                 -s, c, blurred.height/2+s*extent[0]/2-c*extent[1]/2)
    restored = blurred.transform(extent, Image.Transform.AFFINE, transform, Image.Resampling.BICUBIC)
    array = np.asarray(restored, dtype=np.float32)/255
    array[..., :3] = np.minimum(array[..., :3], array[..., 3:4])
    x, y = x-pad, y-pad
    left, top = max(0, -x), max(0, -y)
    right, bottom = min(extent[0], size[0]-x), min(extent[1], size[1]-y)
    if right <= left or bottom <= top: return None
    return array[top:bottom, left:right], x+left, y+top
