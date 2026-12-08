"""Original Blender-only physical context for the fictional Aster Relay film.

Invoke through tier_a.py. This worker uses Blender's bundled modules and Python
standard library. Every material colour and surface treatment comes from the
exact validated look profile. It authors no letters, logos or external assets.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def linear(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


def rgb(value):
    return tuple(linear(int(value[index:index + 2], 16) / 255) for index in (1, 3, 5))


def material(role, profile):
    colour = rgb(profile["palette"][role])
    texture = profile["textures"]
    surface = texture["surface"]
    mat = bpy.data.materials.new("profile material / " + role)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = {"metal": .32, "glass": .2, "velvet": .9,
                                              "concrete": .84}.get(surface, .7)
    shader.inputs["Metallic"].default_value = .65 if surface == "metal" and role == "primary_accent" else 0
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 180 if texture["grain_character"] == "fine" else 65
    noise.inputs["Detail"].default_value = 2
    coordinates = nodes.new("ShaderNodeTexCoord")
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = min(.4, texture["strength"] * 3)
    bump.inputs["Distance"].default_value = .018
    mat.node_tree.links.new(coordinates.outputs["Generated"], noise.inputs["Vector"])
    mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    mat.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return mat


def box(name, location, size, mat, bevel=.025, rotation=0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    obj.rotation_euler.z = rotation
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new("physical edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = 3
    return obj


def cylinder(name, location, radius, depth, mat, rotation=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=depth, location=location)
    obj = bpy.context.object
    obj.name = name
    if rotation:
        obj.rotation_euler = rotation
    obj.data.materials.append(mat)
    modifier = obj.modifiers.new("rounded edge", "BEVEL")
    modifier.width = .012
    modifier.segments = 2
    return obj


def parcel(location, scale, mats):
    x, y, z = location
    box("unmarked folded parcel", (x, y, z + scale * .38), (scale, scale * .8, scale * .76), mats["paper"])
    box("parcel cloth binding", (x, y, z + scale * .765), (scale * .16, scale * .81, .016), mats["primary_accent"], .002)
    box("parcel binding front", (x, y - scale * .405, z + scale * .38), (scale * .16, .014, scale * .76), mats["primary_accent"], .002)


def depot(mats):
    box("depot stone plinth", (0, 0, -.1), (7.4, 3.4, .2), mats["secondary_accent"])
    box("back wall", (0, 1.25, 1.05), (6.4, .16, 2.1), mats["paper"])
    for x in (-3.1, -1.1, 1.1, 3.1):
        box("depot structural column", (x, .35, 1), (.15, 1.95, 2), mats["secondary_accent"])
    box("depot roof", (0, .35, 2.12), (6.7, 2.1, .12), mats["paper"])
    for x in (-2.1, 0, 2.1):
        box("receiving shelf", (x, .72, .61), (1.7, 1.05, .1), mats["primary_accent"])
        for shift in (-.7, .7):
            box("shelf support", (x + shift, .72, .3), (.08, .9, .6), mats["paper_ink"])
        parcel((x - .4, .55, .68), .5, mats)
        parcel((x + .3, .65, .68), .42, mats)
    for index in range(4):
        box("paving joint", (index * 1.4 - 2.1, -1.15, .011), (.025, .9, .015), mats["base"], .001)
    parcel((-2.6, -1.1, .02), .57, mats)
    parcel((2.5, -.98, .02), .64, mats)


def bridge(mats):
    for x in (-2.75, 2.75):
        box("crossing bank", (x, 0, -.14), (2.2, 2.8, .28), mats["secondary_accent"])
    for index in range(6):
        box("river relief strip", ((index % 2) * .08, -.95 + index * .38, -.16),
            (3.3, .12, .06), mats["base"], .01)
    box("bridge deck", (0, 0, .15), (5.4, 1.2, .18), mats["paper"])
    for x in (-2, -1, 0, 1, 2):
        for y in (-.64, .64):
            box("bridge railing post", (x, y, .61), (.08, .08, .82), mats["primary_accent"])
    for y in (-.64, .64):
        box("bridge top rail", (0, y, 1.04), (5.25, .09, .1), mats["primary_accent"])
        box("bridge lower rail", (0, y, .61), (5.25, .065, .065), mats["primary_accent"])
    for x in (-1.6, 1.6):
        box("bridge pier", (x, 0, -.38), (.25, .8, .85), mats["paper_ink"])
    for x in (-3.1, 3.1):
        for shift in (-.3, .3):
            box("road marking", (x + shift, 0, .012), (.22, .035, .012), mats["ink"], .001)


def desk(mats):
    box("dispatch desk", (0, 0, -.1), (7.2, 3.6, .2), mats["secondary_accent"])
    for side in (-1, 1):
        x = side * 1.45
        for leaf in range(7):
            box("individual unlettered record leaf", (x, .15, .02 + leaf * .026),
                (2.1, 2.5, .024), mats["paper"], .012, rotation=side * .08)
        for line in range(5):
            box("record ruling", (x, -.65 + line * .31, .197),
                (1.6, .025, .006), mats["paper_ink"], .001, rotation=side * .08)
        box("record index band", (x, .95, .204), (1.65, .12, .01), mats["primary_accent"], .002, rotation=side * .08)
    cylinder("comparison pencil", (0, -.55, .13), .055, 2.05, mats["primary_accent"], (0, math.pi / 2, math.pi / 2))
    parcel((2.72, -.96, .02), .48, mats)
    for index in range(3):
        cylinder("unmarked account token", (-2.95, -.9, .045 + index * .052), .24, .05, mats["primary_accent"])


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    config = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text())
    if bpy.app.version < (4, 2, 0):
        raise RuntimeError("The local documentary plates require Blender 4.2 or newer")
    profile_bytes = Path(config["profile"]).read_bytes()
    if hashlib.sha256(profile_bytes).hexdigest() != config["profile_sha256"]:
        raise ValueError("The profile changed before the Blender worker loaded it")
    profile = json.loads(profile_bytes)
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    mats = {role: material(role, profile) for role in profile["palette"]}
    {"dispatch_depot": depot, "bridge_crossing": bridge, "reconciliation_desk": desk}[config["motif"]](mats)
    bpy.context.view_layer.update()
    objects = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    lo = Vector(tuple(min(point[index] for point in points) for index in range(3)))
    hi = Vector(tuple(max(point[index] for point in points) for index in range(3)))
    target = (lo + hi) / 2
    bpy.ops.object.camera_add(location=target + Vector((3.8, -8, 6.5)))
    camera = bpy.context.object
    point_at(camera, target)
    camera.data.type = "ORTHO"
    camera.data.sensor_fit = "VERTICAL"
    inverse = camera.rotation_euler.to_matrix().transposed()
    projected = [inverse @ (point - target) for point in points]
    xmin, xmax = min(p.x for p in projected), max(p.x for p in projected)
    ymin, ymax = min(p.y for p in projected), max(p.y for p in projected)
    shift = camera.rotation_euler.to_matrix() @ Vector(((xmin + xmax) / 2, (ymin + ymax) / 2, 0))
    target += shift
    camera.location += shift
    width, height = config["size"]
    camera.data.ortho_scale = max(ymax - ymin, (xmax - xmin) / (width / height)) * 1.10
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=target)
    rig = bpy.context.object
    rig.name = "physical context light target"
    lights = []
    for name, offset, energy, size, role in (
        ("key softbox", (-3, -4, 7), 1250, 5, "ink"),
        ("fill softbox", (4, -1, 5), 900, 5, "paper"),
        ("edge softbox", (0, 5, 6), 1450, 4, "primary_accent")):
        bpy.ops.object.light_add(type="AREA", location=target + Vector(offset))
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        tint = rgb(profile["palette"][role])
        light.data.color = tuple(.72 + .28 * channel for channel in tint)
        light.parent = rig
        light.location = Vector(offset)
        light.rotation_euler = (-Vector(offset)).to_track_quat("-Z", "Y").to_euler()
        lights.append({"name": name, "palette_role": role, "target": list(target), "energy": energy,
                       "colour": list(light.data.color), "parent": rig.name})
    scene = bpy.context.scene
    scene.camera = camera
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (*rgb(profile["palette"]["paper"]), 1)
    background.inputs["Strength"].default_value = .25
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = config["samples"]
    scene.cycles.use_denoising = False
    scene.cycles.seed = config["seed"]
    scene.render.threads_mode = "FIXED"
    scene.render.threads = config["threads"]
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = -.8
    scene.view_settings.gamma = 1
    scene.render.filepath = config["output"]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=config["blend"], check_existing=False)
    bpy.ops.render.render(write_still=True)
    report = {"schema": "documentary-local-3d-render/1", "blender_version": bpy.app.version_string,
              "engine": "CYCLES", "device": "CPU", "motif": config["motif"], "size": config["size"],
              "profile_sha256": config["profile_sha256"], "palette": profile["palette"], "textures": profile["textures"],
              "motion": profile["motion"], "geometry_objects": len(objects), "geometry_names": [obj.name for obj in objects],
              "samples": scene.cycles.samples, "denoising": False, "lights": lights,
              "camera": {"type": camera.data.type, "ortho_scale": camera.data.ortho_scale,
                         "position": list(camera.location), "target": list(target)},
              "motion_scope": "static_geometry_compositor_motion",
              "finishing_scope": "Ungraded physical plate; the shared native compositor applies the exact final brand grade and finishing.",
              "rights": "Original fictional project geometry; no acquired model, image, letterform or mark."}
    Path(config["report"]).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
