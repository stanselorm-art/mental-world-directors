"""Registered 2.5D cutout transfers, using only Pillow and NumPy.

The director supplies the two actual object layers and their relationship.
This module does not infer identity, invent a landmark or generate artwork.
It registers each horizontal silhouette envelope, moves those envelopes to
one intermediate geometry, and blends the already registered surface detail.
Thus an opaque body deforms instead of appearing twice at different positions.
Holes and disconnected small details can change coverage during a morph; this
is a scanline image morph, not optical flow or a reconstruction of unseen 3D.
"""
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


class RegisteredMorph:
    """Reusable source registration; all temporal samples remain deterministic."""
    def __init__(self, outgoing, incoming):
        if outgoing.mode != "RGBa" or incoming.mode != "RGBa":
            raise ValueError("A cutout morph requires associated-alpha RGBa sources")
        self.size = max(outgoing.width, incoming.width), max(outgoing.height, incoming.height)
        self.images = tuple(image if image.size == self.size else
                            image.resize(self.size, Image.Resampling.BICUBIC)
                            for image in (outgoing, incoming))
        self.pixels = tuple(np.asarray(image) for image in self.images)
        self.guides = tuple(_guide(pixels) for pixels in self.pixels)

    def render(self, progress):
        u = float(progress)
        if not 0 <= u <= 1:
            raise ValueError("Morph progress must stay between zero and one")
        if u == 0: return self.images[0]
        if u == 1: return self.images[1]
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
        warped = [_mesh_sample(image, left, right, *mapping)
                  for image, mapping in zip(self.images, maps)]
        packed = np.asarray(Image.blend(*warped, u)).copy()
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
    return {"x": blend(outgoing["x"], incoming["x"], spatial_progress),
            "y": blend(outgoing["y"], incoming["y"], spatial_progress),
            "rotation": blend(outgoing["rotation"], incoming["rotation"], spatial_progress),
            "scale": 1., **physical,
            "opacity": blend(outgoing["opacity"], incoming["opacity"]),
            "focus_blur": blend(outgoing["focus_blur"], incoming["focus_blur"])}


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
