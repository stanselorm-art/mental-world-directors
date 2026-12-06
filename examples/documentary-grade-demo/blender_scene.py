"""Blender-only original demo geometry. Run through blender_plates.py.

This file intentionally uses only Blender's modules and the Python standard
library. Textures have already been prepared by system Python. Static 3D plates
receive their temporal movement in the shared 2.5D compositor.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

PIXELS_PER_UNIT = 400
CALIBRATED_MOTIFS = {'desk_packet', 'missing_note_slot', 'conveyor_stop',
                     'direct_route', 'ownership_stamp', 'open_portal'}


def linear(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


def material(name, hex_color, texture_path=None, metallic=0):
    color = tuple(linear(int(hex_color[i:i + 2], 16) / 255) for i in (1, 3, 5))
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    shader = nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Roughness'].default_value = .56 if not metallic else .3
    shader.inputs['Metallic'].default_value = metallic
    if texture_path:
        tex = nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(str(texture_path), check_existing=True)
        tex.image.pack()
        coord = nodes.new('ShaderNodeTexCoord')
        mat.node_tree.links.new(coord.outputs['Generated'], tex.inputs['Vector'])
        bump = nodes.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = .16
        bump.inputs['Distance'].default_value = .025
        mat.node_tree.links.new(tex.outputs['Color'], bump.inputs['Height'])
        mat.node_tree.links.new(bump.outputs['Normal'], shader.inputs['Normal'])
    return mat


def finish_object(obj, mat, bevel=.035):
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new('Soft material edge', 'BEVEL')
        modifier.width = bevel
        modifier.segments = 3
    return obj


def box(name, loc, dimensions, mat, rotation=0, bevel=.035):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    obj.rotation_euler.z = rotation
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish_object(obj, mat, bevel)


def cylinder(name, loc, radius, depth, mat, rotation=None, vertices=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    if rotation:
        obj.rotation_euler = rotation
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return finish_object(obj, mat, .018)


def ring(name, loc, radius, tube, mat, rotation=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=radius, minor_radius=tube, major_segments=64, minor_segments=12, location=loc)
    obj = bpy.context.object
    obj.name = name
    if rotation:
        obj.rotation_euler = rotation
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return finish_object(obj, mat, 0)


def bar(name, a, b, width, depth, mat):
    midpoint = (Vector(a) + Vector(b)) / 2
    delta = Vector(b) - Vector(a)
    obj = box(name, midpoint, (width, depth, delta.length), mat)
    obj.rotation_euler = delta.to_track_quat('Z', 'Y').to_euler()
    return obj


def gear(name, center, radius, teeth, mat):
    cylinder(name + ' hub', center, radius * .75, .16, mat)
    for index in range(teeth):
        angle = 2 * math.pi * index / teeth
        box(name + ' tooth', (center[0] + radius * .83 * math.cos(angle), center[1] + radius * .83 * math.sin(angle), center[2]),
            (radius * .32, radius * .21, .17), mat, angle)
    cylinder(name + ' axle', (center[0], center[1], center[2] + .14), radius * .16, .22, M['ink'])


def paper_stack(x=0, y=0, z=0, width=1.6, height=2.3, angle=0):
    for index in range(5):
        box('individual paper leaf', (x, y, z + index * .026), (width, height, .022), M['paper'], angle, .008)
    for line_index, fraction in enumerate((.72, .6, .78, .48)):
        box('printed record line', (x - .05, y + height * (.25 - line_index * .14), z + .141),
            (width * fraction, .025, .004), M['ink'], angle, .002)


def pixel_polygon(name, points, mat, *, z=0, depth=.08, bevel_px=2):
    """Extrude one source-pixel polygon along Z without moving its XY outline.

    These are real closed meshes with front, back and side faces. Source pixel
    coordinates retain the independently animated scene's contact locations;
    the frontal camera is deliberately calibrated rather than auto-fitting them.
    """
    outline = [((x - 960) / PIXELS_PER_UNIT, (540 - y) / PIXELS_PER_UNIT) for x, y in points]
    area = sum(outline[i][0] * outline[(i + 1) % len(outline)][1] -
               outline[(i + 1) % len(outline)][0] * outline[i][1] for i in range(len(outline)))
    if area < 0:
        outline.reverse()
    count = len(outline)
    vertices = [(x, y, z) for x, y in outline] + [(x, y, z + depth) for x, y in outline]
    faces = [tuple(reversed(range(count))), tuple(range(count, 2 * count))]
    faces += [(i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)]
    mesh = bpy.data.meshes.new(name + ' extruded mesh')
    mesh.from_pydata(vertices, [], faces); mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return finish_object(obj, mat, bevel_px / PIXELS_PER_UNIT)


def rounded_pixels(bounds, radius, segments=10):
    left, top, right, bottom = bounds
    radius = min(radius, (right - left) / 2, (bottom - top) / 2)
    if radius <= 0:
        return [(left, top), (right, top), (right, bottom), (left, bottom)]
    points = []
    for cx, cy, first in ((right-radius, top+radius, -math.pi/2),
                          (right-radius, bottom-radius, 0),
                          (left+radius, bottom-radius, math.pi/2),
                          (left+radius, top+radius, math.pi)):
        for index in range(segments + 1):
            angle = first + index * math.pi / (2 * segments)
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points


def pixel_rectangle(name, bounds, mat, *, radius=0, z=0, depth=.08, bevel_px=2):
    return pixel_polygon(name, rounded_pixels(bounds, radius), mat,
                         z=z, depth=depth, bevel_px=bevel_px)


def pixel_ellipse(name, bounds, mat, *, z=0, depth=.08):
    left, top, right, bottom = bounds
    cx, cy = (left + right) / 2, (top + bottom) / 2
    points = [(cx + (right-left)/2 * math.cos(2*math.pi*i/96),
               cy + (bottom-top)/2 * math.sin(2*math.pi*i/96)) for i in range(96)]
    return pixel_polygon(name, points, mat, z=z, depth=depth)


def folder_with_aperture():
    # The original folder, rather than an archive cabinet. A Boolean cut passes
    # through its whole thickness; no backing face or invented note fills it.
    folder = pixel_polygon('folder with missing note',
        [(130, 260), (310, 205), (570, 205), (645, 270), (1205, 270), (1160, 972), (165, 945)],
        M['paper'], depth=.09, bevel_px=0)
    cutter = pixel_rectangle('temporary note aperture cutter', (410, 415, 925, 730),
                             M['paper'], radius=10, z=-.2, depth=.5, bevel_px=0)
    boolean = folder.modifiers.new('Actual transparent note aperture', 'BOOLEAN')
    boolean.operation = 'DIFFERENCE'; boolean.solver = 'EXACT'; boolean.object = cutter
    bpy.context.view_layer.objects.active = folder
    folder.select_set(True)
    bpy.ops.object.modifier_apply(modifier=boolean.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    bevel = folder.modifiers.new('Folder material edge', 'BEVEL')
    bevel.width = 2 / PIXELS_PER_UNIT; bevel.segments = 3
    pixel_rectangle('folder index tab', (225, 346, 485, 372), M['gold'],
                    radius=4, z=.092, depth=.009, bevel_px=1)
    pixel_rectangle('slot baseline', (410, 757, 925, 763), M['muted'], z=.092, depth=.004, bevel_px=.5)


def paper_portal():
    # The source outline is a U shape, open at the bottom. The routed floor,
    # working gear and moving parcel remain on their original separate planes.
    outer = [(1500 + 280*math.cos(math.pi - i*math.pi/64),
              390 - 280*math.sin(math.pi - i*math.pi/64)) for i in range(65)]
    inner = [(1500 + 160*math.cos(i*math.pi/64),
              505 - 160*math.sin(i*math.pi/64)) for i in range(65)]
    outline = [(1220, 995), *outer, (1780, 995), (1660, 995), *inner, (1340, 995)]
    pixel_polygon('open paper arch only', outline, M['paper'], depth=.12, bevel_px=3)


def workshop(destination=False):
    if destination:
        # The destination is an open receiving bay and workbench, rather than a
        # second view of the earlier facade with merely changed decoration.
        for x in (-1.25, 1.25):
            box('receiving bay upright', (x, .28, .93), (.24, .75, 1.86), M['paper'])
        box('receiving bay lintel', (0, .28, 1.82), (2.75, .75, .24), M['paper'])
        box('waiting workbench', (0, .7, .65), (1.9, .8, .12), M['muted'])
        for x in (-.75, .75):
            box('workbench support', (x, .7, .3), (.12, .65, .6), M['ink'])
        box('open approach', (0, -.7, -.06), (2.4, 2.0, .12), M['gold'])
        for index in range(3):
            box('receiving guide', (0, -1.25 + index * .35, .015), (2.1, .035, .015), M['ink'])
        return
    box('workshop shell', (0, 0, .7), (2.8, 1.3, 1.4), M['paper'])
    # The front remains readable as geometry; no unsupported text font is used.
    box('open workshop doorway', (0, -.67, .52), (.7, .04, 1.02), M['ink'])
    for x in (-.95, .95):
        box('window frame', (x, -.67, .86), (.58, .07, .56), M['gold'])
        box('window inset', (x, -.715, .86), (.46, .025, .44), M['ink'])
        bar('window mullion', (x, -.74, .64), (x, -.74, 1.08), .035, .035, M['paper'])
    box('roof near panel', (0, -.39, 1.58), (3.12, .92, .1), M['muted']).rotation_euler.x = .38
    box('roof far panel', (0, .39, 1.58), (3.12, .92, .1), M['gold']).rotation_euler.x = -.38
    paper_stack(-1.4, -1.15, .05, .65, .9, -.13)


def geometry(motif, source_bbox=None):
    if motif == 'clock':
        cylinder('ivory clock dial', (0, 0, 0), 1.5, .16, M['paper'])
        ring('brass rim', (0, 0, .1), 1.48, .08, M['gold'])
        for i in range(12):
            a = 2 * math.pi * i / 12
            box('hour index', (1.24 * math.cos(a), 1.24 * math.sin(a), .12), (.17, .035, .025), M['ink'], a)
        bar('minute hand', (0, 0, .16), (0, 1.05, .16), .055, .05, M['ink'])
        bar('hour hand', (0, 0, .2), (.74, -.22, .2), .09, .07, M['gold'])
        cylinder('pin', (0, 0, .22), .1, .14, M['ink'])
    elif motif == 'exploded_system':
        # The two smaller gears and diagonal shaft already occupy the MG.
        gear('primary foreground gear', (0, 0, 0), 1.45, 15, M['gold'])
        ring('ivory inset ring', (0, 0, .12), .77, .13, M['paper'])
    elif motif in ('intake_workshop', 'workshop_destination'):
        workshop(motif == 'workshop_destination')
    elif motif == 'desk_packet':
        # One travelling packet. The seven desks remain countable in the MG.
        left, top, right, bottom = source_bbox or [1510, 100, 1790, 410]
        width, height = right-left, bottom-top
        fold = min(80, width*.18)
        pixel_polygon('folded travelling packet',
                      [(left, top), (right-fold, top), (right, top+fold), (right, bottom), (left, bottom)],
                      M['paper'], depth=.08, bevel_px=2)
        pixel_polygon('packet fold', [(right-fold, top), (right-fold, top+fold), (right, top+fold)],
                      M['muted'], z=.081, depth=.008, bevel_px=.5)
        for index, fraction in enumerate((.28, .41, .54, .67)):
            y = top + height * fraction
            pixel_rectangle('packet printed line', (left+width*.14, y-2.2, right-width*(.14+.035*index), y+2.2),
                            M['ink'], z=.081, depth=.004, bevel_px=.2)
        pixel_rectangle('packet index', (left+38, top+234, left+180, top+259), M['gold'], radius=4, z=.086, depth=.007, bevel_px=1)
    elif motif == 'missing_note_slot':
        folder_with_aperture()
    elif motif == 'conveyor_stop':
        # The separate parcel reaches source x=1290 at y=650. Fitting or adding
        # another parcel here would break that contact and the independent actor.
        pixel_polygon('stop gate foot', [(1218, 898), (1470, 898), (1530, 958), (1180, 958)],
                      M['paper'], depth=.07, bevel_px=2)
        pixel_rectangle('stop gate post', (1290, 260, 1390, 898), M['gold'],
                        radius=12, z=.072, depth=.10, bevel_px=2)
    elif motif in ('converging_record', 'shared_record'):
        # Identical primary outline and view across the foreground match cut.
        paper_stack(width=1.6, height=2.3)
        for y in (-.82, .82):
            ring('record binder', (-.81, y, .08), .13, .035, M['gold'], (math.pi / 2, 0, 0))
        box('approved accent', (.34, -.73, .147), (.54, .16, .006), M['gold'])
    elif motif == 'direct_route':
        # The old zigzag remains in the MG. The active hero is the single
        # folded arrow, with no baked banks, travelling parcel or extra route.
        pixel_polygon('single folded direction arrow',
                      [(115, 680), (1460, 680), (1460, 570), (1800, 755),
                       (1460, 940), (1460, 825), (115, 825)],
                      M['gold'], depth=.10, bevel_px=3)
        pixel_rectangle('arrow paper highlight', (200, 706, 1420, 712), M['paper'],
                        z=.101, depth=.005, bevel_px=.5)
    elif motif == 'ownership_stamp':
        # Stamp only: the record and post-contact imprint are separate planes.
        # Its foot ends at source y=800. The authored +50 px press reaches the
        # record's contact coordinate y=850 without changing the animation.
        pixel_rectangle('stamp foot', (1000, 650, 1570, 800), M['gold'],
                        radius=18, depth=.10, bevel_px=2)
        pixel_polygon('stamp neck', [(1110, 650), (1170, 470), (1400, 470), (1460, 650)],
                      M['paper'], z=.025, depth=.13, bevel_px=2)
        pixel_rectangle('stamp handle', (1180, 255, 1390, 495), M['gold'],
                        radius=30, z=.06, depth=.16, bevel_px=3)
        pixel_ellipse('stamp cap', (1120, 145, 1450, 365), M['paper'], z=.075, depth=.19)
    elif motif == 'open_portal':
        paper_portal()
    else:
        raise ValueError('No authored geometry for ' + motif)


def point_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def main():
    global M
    config = json.loads(Path(sys.argv[sys.argv.index('--') + 1]).read_text())
    if bpy.app.version < (4, 2, 0):
        raise RuntimeError('Tier A demo requires Blender 4.2 or newer')
    bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
    M = {name: material(name, color, config['texture'], metallic=.55 if name == 'gold' else 0)
         for name, color in {'ink': '#192c35', 'paper': '#ece2d0', 'gold': '#d6a15f', 'muted': '#78969c'}.items()}
    geometry(config['motif'], config.get('bbox'))
    objects = [obj for obj in bpy.context.scene.objects if obj.type == 'MESH']
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    # Update transforms before measuring actual generated geometry.
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    lo = Vector(tuple(min(point[i] for point in points) for i in range(3)))
    hi = Vector(tuple(max(point[i] for point in points) for i in range(3)))
    target = (lo + hi) / 2
    width, height = config['size']; aspect = width / height
    calibrated = config['motif'] in CALIBRATED_MOTIFS
    if calibrated:
        bbox = config.get('bbox')
        if (not isinstance(bbox, list) or len(bbox) != 4 or
                any(type(value) is not int for value in bbox) or
                bbox[2] - bbox[0] != width or bbox[3] - bbox[1] != height):
            raise ValueError('A calibrated primary hero requires its exact integer source bbox and native crop dimensions')
        target.x = ((bbox[0] + bbox[2]) / 2 - 960) / PIXELS_PER_UNIT
        target.y = (540 - (bbox[1] + bbox[3]) / 2) / PIXELS_PER_UNIT
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=target)
    rig = bpy.context.object; rig.name = 'Hero-following light target'
    bpy.ops.object.camera_add(location=target + Vector((0, 0, 12) if calibrated else (3.1, -6.3, 7.8)))
    camera = bpy.context.object; point_at(camera, target); camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'VERTICAL'
    if config['motif'] in ('converging_record', 'shared_record'):
        camera.location = target + Vector((.5, -2.1, 12)); point_at(camera, target)
    if calibrated:
        camera.data.ortho_scale = (bbox[3] - bbox[1]) / PIXELS_PER_UNIT
        geometry_fit = 'Front orthographic XY extrusion; exact native source bbox, 400 pixels per world unit, no fit margin or projected recentering. Independently animated contact coordinates are preserved.'
    else:
        inverse = camera.rotation_euler.to_matrix().transposed()
        projected = [inverse @ (point - target) for point in points]
        xmin, xmax = min(p.x for p in projected), max(p.x for p in projected)
        ymin, ymax = min(p.y for p in projected), max(p.y for p in projected)
        xspan, yspan = xmax - xmin, ymax - ymin
        shift = camera.rotation_euler.to_matrix() @ Vector(((xmin + xmax) / 2, (ymin + ymax) / 2, 0))
        target += shift; camera.location += shift
        rig.location = target
        camera.data.ortho_scale = max(yspan, xspan / aspect) * 1.08
        geometry_fit = 'Projected primary-hero geometry recentered in camera plane; vertical ortho span includes eight percent margin.'
    scene = bpy.context.scene; scene.camera = camera
    lights = []
    for name, offset, energy, size, tint in (
        ('key softbox', (-5, -5, 7), 900, 5, (1.0, .9, .76)),
        ('fill softbox', (5, -2, 5), 480, 4, (.72, .85, 1.0)),
        ('rim softbox', (1, 5, 6), 1100, 3, (1.0, .83, .61))):
        bpy.ops.object.light_add(type='AREA', location=target + Vector(offset))
        light = bpy.context.object; light.name = name
        light.data.energy = energy; light.data.shape = 'DISK'; light.data.size = size; light.data.color = tint
        light.parent = rig; light.location = Vector(offset)
        light.rotation_euler = (-Vector(offset)).to_track_quat('-Z', 'Y').to_euler()
        lights.append({'name': name, 'type': 'AREA', 'location': list(target + Vector(offset)), 'target': list(target), 'parent': rig.name})
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.22, .27, .3, 1)
    scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = .22
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'; scene.cycles.samples = config.get('samples', 24)
    # Some distributable CPU Blender builds omit OpenImageDenoise. The demo must
    # remain complete without downloading another native dependency.
    scene.cycles.use_denoising = False
    scene.cycles.seed = 47831
    scene.render.threads_mode = 'FIXED'; scene.render.threads = config.get('threads', 2)
    scene.render.resolution_x = width; scene.render.resolution_y = height; scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.use_motion_blur = True; scene.render.motion_blur_shutter = .5
    scene.view_settings.view_transform = 'Standard'; scene.view_settings.look = 'None'
    scene.view_settings.exposure = -1; scene.view_settings.gamma = 1
    scene.render.filepath = config['output']
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=config['blend'], check_existing=False)
    bpy.ops.render.render(write_still=True)
    Path(config['report']).write_text(json.dumps({
        'blender_version': bpy.app.version_string, 'engine': 'CYCLES', 'device': 'CPU',
        'motif': config['motif'], 'size': config['size'], 'samples': scene.cycles.samples,
        'denoise': False, 'denoise_reason': 'Portable CPU route without optional compiled denoiser; final delivery finishing remains in the compositor.',
        'view_transform': scene.view_settings.view_transform, 'exposure': scene.view_settings.exposure, 'gamma': scene.view_settings.gamma, 'lights': lights,
        'camera_sensor_fit': camera.data.sensor_fit, 'ortho_scale': camera.data.ortho_scale,
        'geometry_fit': geometry_fit, 'source_bbox': config.get('bbox'),
        'camera_geometry_scope': 'pixel_calibrated_front_extrusion' if calibrated else 'fitted_oblique_primary_hero',
        'actor_scope': 'Primary foreground hero only; no replacement of independently animated midground mechanisms, parcel, record or imprint planes.',
        'volume': None, 'geometry_objects': len(objects), 'geometry_names': [obj.name for obj in objects],
        'light_target': list(target),
        'motion_blur_enabled': scene.render.use_motion_blur, 'motion_blur_shutter': scene.render.motion_blur_shutter,
        'motion_scope': 'Static 3D plate; actual animated temporal blur is applied by the 2.5D compositor. This setting alone does not prove a moving 3D render.',
        'dependencies': 'Blender and standard library only; system Python prepared the texture image.'}, indent=2) + '\n')


if __name__ == '__main__':
    main()
