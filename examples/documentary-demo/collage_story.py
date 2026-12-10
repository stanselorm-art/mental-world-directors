# Adapted from 99phx/documentary-collage-motion at c2c32f4 (MIT, Paul Dantas)
# skills/documentary-collage-motion/references/01-motion-and-easing.md
# skills/documentary-collage-motion/references/03-transitions-catalog.md
# skills/documentary-collage-motion/references/05-typography-and-modules.md
# skills/documentary-collage-motion/references/09-v2-physical-craft-and-seams.md
"""Aster Relay as a tactile edit on the original measured narration.

This example uses the native compositor's physical poses, masks, transition
compiler, cadence clock and finishing pipeline. Artwork is cached as local
planes so the 50-shot edit also runs on a CPU without a hosted renderer.
Source craft from Paul Dantas, documentary-collage-motion (MIT), commit
c2c32f4f26680fad736008cfea066403c24473c7, references 01, 03, 05 and 09.
The full notice is in third_party/documentary-collage-motion/LICENSE.
"""
from __future__ import annotations

from bisect import bisect_right
from functools import lru_cache
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps
import numpy as np

from demo_art import BLUEPRINTS, recede_material, STAGING
from collage_props import SEED, render_prop
from demo_plan import DURATION, build_demo_plan
from compositor import collage_transitions as transitions
from compositor import physical_motion as motion
from compositor.cadence import Cadence
from compositor.finishing import finish_frame, numeric_grade
from compositor.collage_looks import apply_preset_material, paper_finish
from compositor.renderer import open_local_image
from compositor.textures import rng_for, texture
from compositor.profile_skin import motion_progress
from validate_choreography import validate as validate_choreography
from validate_shot_design import validate as validate_design
from validate_timeline import validate_manifest

FPS = 30
RIP_AFTER = 25
SWEEP_AFTER = 40
SPEED_CUTS = {2, 8, 14, 21, 30, 36, 42, 46}
BEHIND = {3, 25, 35}
DISCLOSURE = "ASTER RELAY   /   FICTIONAL STORY"
# Short copy leaves the remaining exposition to the timed recording.
COPY = (
    "ASTER RELAY", "EVERY PARCEL", "TOMORROW", "THE PROMISE", "FAMOUS",
    "THE PROMISE OF TOMORROW", "2018", "3 RIDERS", "1 MARKET", "TRUST",
    "SPEED?", "SHARED ROUTE", "CUSTOMERS", "HAND TO HAND", "EVENING",
    "CHECK", "BOOK", "DAILY CHECK", "2021", "REACH",
    "12 DISTRICTS", "ORDERS", "GROWTH", "ONE NUMBER", "COMPLETED",
    "REFUNDS", "OTHER PAGE", "NIGHT", "CRISIS", "BRIDGE CLOSED",
    "ON TRACK?", "GREEN", "LATE", "STILL COUNTED", "DISPATCHER",
    "THE BOTTLENECK", "TWELVE", "ONE CROSSING", "HIDDEN", "THE COST",
    "REPAIR", "SECOND ROUTE", "DELAYS", "REFUNDS PAID", "RECOVERY",
    "SLOWER", "THE LESSON", "USEFUL NUMBERS", "WARN EARLY", "MAKE PROBLEMS VISIBLE",
)


def _transition(n, before, after, profile):
    cut = after["start_frame"]
    item = dict(id=f"B{n:02d}", **{"from": before["id"]}, to=after["id"],
                type="dissolve", start_frame=cut-2, cut_frame=cut, end_frame=cut+3)
    if n == RIP_AFTER:
        item.update(type="wipe", start_frame=cut-1, end_frame=cut+14,
                    execution=dict(name="torn_paper_rip",
                                   parameters={"incoming_hero_layer": "hero"}))
    if n == SWEEP_AFTER or n in SPEED_CUTS:
        item.update(start_frame=cut-7, end_frame=cut+8,
                    execution=dict(name="z_rotation_sweep",
                                   parameters={"degrees": 38 if n == SWEEP_AFTER else 8,
                                               "blur_px": 14, "overscan_px": 160}))
        if n in SPEED_CUTS:
            # Follow the change in the position of the parcel, wheel or record.
            direction = 1 if STAGING[n]["geometry"][0] >= STAGING[n-1]["geometry"][0] else -1
            vector = [direction, 0]
            item.update(type="foreground_match_cut",
                        seam=dict(kind="speed_blur", outgoing_vector=vector, incoming_vector=vector,
                                  outgoing_seconds=.22, incoming_seconds=.25, blur_px=14,
                                  distance_px=90*profile["motion"]["speed"]))
    return item


def _shot(n, shot, profile, images):
    start, end = shot["start_frame"], shot["end_frame"]
    when = start + (2 if n == RIP_AFTER+1 else 0)
    if n in {5, 18, 25, 30, 34, 41, 44}:
        preset = "heavy_drop"
    elif n in {1, 3, 8, 13, 22, 26, 35, 50}:
        preset = "rise_snap"
    elif n in {12, 19, 27, 36, 42, 48}:
        preset = "mask_reveal"
    else:
        preset = motion.select_preset(profile, seed=SEED, identity=shot["id"],
                                      eligible={"rise_snap", "stamp_pop", "mask_reveal"})
    physical = {"preset": preset, "start_frame": when,
                "residual": {"kind": "lateral" if n in {2, 8, 12, 19, 42} else
                             "pull_out" if n in {6, 18, 39, 50} else "push_in"}}
    if preset == "mask_reveal":
        physical["parameters"] = {"brush_edge": True, "direction": "right"}
    primary = {"id": "hero", "kind": "image", "role": "midground",
               "path": images[n, "hero"], "physical_motion": physical}
    context = {"id": "context", "kind": "image", "role": "background",
               "path": images[n, "context"]}
    return {**shot, "layers": [context, primary], "number": n,
            "placement": STAGING[n-1]["geometry"], "behind": n in BEHIND}


def _node(frame, total):
    # A courier's waybill crosses the entire edit in master time. Its centre,
    # angle and normalized velocity stay registered over every optical change.
    return dict(x=.065+.87*frame/total, y=.925, scale=1., rotation=0., opacity=1.,
                vx=.87*FPS/total, vy=0., scale_rate=0., omega=0.)


def _ledger(plan, raw, scene):
    total = plan["total_frames"]
    shots, edges = scene["shots"], scene["transitions"]
    ledger = {"schema": "mental-world-shot-design/1", "width": 1920, "height": 1080,
              "fps": plan["fps"], "total_frames": total, "expected_shots": len(shots),
              "shots": [], "boundaries": [], "read_holds": []}
    choreo = {"fps": str(FPS), "narration_seconds": str(DURATION), "total_frames": total,
              "picture_tail_frames": 0, "shots": [], "read_groups": [], "settlement_groups": []}
    for i, shot in enumerate(shots):
        n, sid = i+1, shot["id"]
        _, hero, context, _, meaning = BLUEPRINTS[i]
        if n == 22:
            meaning = "The growing parcel pile crowds out the district plan."
        if n == 23:
            meaning = "The dashboard replaces the parcel stack as the managers' evidence."
        if n == 19:
            meaning = "The route reaches beyond the warehouse as the date advances to 2021."
        if n == 36:
            meaning = "The dispatcher compares the records with the weakened crossing."
        if n == 8:
            meaning = "A bicycle leaves the market as the narrator counts the three original riders."
        if n == 9:
            meaning = "The same bicycle now stands below the market it served."
        start, end = shot["start_frame"], shot["end_frame"]
        action = shot["layers"][1]["_physical_motion"]
        settle = action["settle_frame"]
        outgoing = edges[i] if i < len(edges) else None
        incoming = edges[i-1] if i else None
        first = incoming["end_frame"] if incoming else start
        last = outgoing["start_frame"] if outgoing else end
        # Protect complete words between worlds. Leave short photographic beats
        # uncaptioned if even the short copy cannot be read in the actual hold.
        label = COPY[i]
        required = (15+18*len(label.split())+1)//2
        if last-first < required:
            label = {8: "RIDERS", 21: "12", 31: "DIAL", 43: "DELAYS",
                     44: "PAID", 48: "USEFUL", 49: "EARLY"}.get(n, "")
            required = 17
            if last-first < required:
                label = ""
        shot.update(label=label, copy_start=first, copy_end=last)
        plan["shots"][i]["headline"] = label
        copy = []
        if label:
            ledger["read_holds"].append(dict(id=sid+"-headline", text=label, start_frame=first, end_frame=last))
            copy.append(dict(id="headline", text=label, start_frame=first-start, end_frame=last-start,
                             min_read_frames=required))
        if n == 1:
            ledger["read_holds"].append(dict(id="disclosure", text=DISCLOSURE, start_frame=0,
                                             end_frame=shots[4]["end_frame"]))
        if n <= 5:
            copy.append(dict(id="disclosure", text=DISCLOSURE, start_frame=0, end_frame=end-start,
                             min_read_frames=53, read_group="opening"))
        role = {"background": f"Recessed {context} on the creator's material stock",
                "midground": f"Physical {hero} with a {action['preset']} entrance",
                "foreground": "Waybill route tracking the journey" + (f" and {label}" if label and n not in BEHIND else "")}
        description = f"{action['preset']} brings {hero} across {context}. {meaning}"
        design = dict(tableau_key=STAGING[i]["name"], motif_group=hero, subject_roles=[hero,context],
                      spatial_structure=f"{STAGING[i]['name']} with centre and width {shot['placement'][:3]}",
                      focal_hierarchy=f"{hero} in front of {context}, with a common route line",
                      dominant_action=description, meaning=meaning, layer_roles=role)
        prior = ledger["shots"]
        similar = [v["id"] for v in prior if v["design"]["motif_group"] == hero]
        comparisons = [dict(prior=p["id"],
                            composition_delta=design["spatial_structure"]+" follows "+p["design"]["spatial_structure"],
                            action_or_relationship_delta=description+" Earlier "+p["design"]["dominant_action"],
                            meaning_delta=meaning+" Earlier "+p["design"]["meaning"]) for p in prior]
        previous = prior[-1]["id"] if prior else None
        audit = dict(scope="all_prior_shots", compared_through=previous,
                     closest_prior=similar[-1] if similar else previous,
                     same_motif_prior=similar, comparisons=comparisons)
        prior.append(dict(id=sid, start_frame=start, end_frame=end, script_unit=shot["phrase"],
                          design=design, audit=audit, action={"start_frame": action["start_frame"],
                                                            "settled_from_frame": settle}))
        transition = None
        if outgoing:
            reason = meaning+" Next "+shots[i+1]["phrase"]
            window = dict(start_frame=outgoing["start_frame"], end_frame=outgoing["end_frame"])
            transition = dict(type=outgoing["type"], reason=reason, anchor="Waybill marker centre",
                              duration_frames=window["end_frame"]-window["start_frame"], global_window=window)
            raw["shots"][i]["transition_to_next"] = dict(id=transition["type"], reason=reason,
                                                        duration_frames=transition["duration_frames"])
            state = _node(end, total)
            extras = transitions.resolved_execution(outgoing) if "_collage" in outgoing else {}
            if n == RIP_AFTER:
                # The physical handoff here is the seam on a stationary,
                # unbroken photograph, before the pieces start to separate.
                state.update(x=.5, y=.5, vx=0.)
            anchor = "Centre of unbroken outgoing photograph" if n == RIP_AFTER else "Waybill marker centre"
            ledger["boundaries"].append({**window, **extras, "id": outgoing["id"], "from": sid,
                "to": outgoing["to"], "cut_frame": end, "operation": outgoing["type"],
                "semantic_cause": reason,
                "motion_path": ("The actual last picture splits outwards on the next exposure." if n == RIP_AFTER
                                else "A single parcel marker travels right across the changing view. "+description),
                "handoff": dict(frame=end, kind="edge" if n==RIP_AFTER else "object", owner="shared",
                                outgoing_anchor=anchor, incoming_anchor=anchor, out_state=state, in_state=dict(state)),
                "protected_copy": ([dict(id="disclosure", strategy="persistent_overlay",
                                         implementation="One opening disclosure remains above both worlds.")] if n<=5 else [])})
        raw["shots"][i]["direction_status"] = "authored_plan_pending_final_visual_review"
        cues = []
        for j in shot["word_indices"]:
            word = plan["words"][j]
            a, b = max(start, word["start_frame"]), min(end, word["end_frame"])
            if a < b:
                cues.append(dict(word=word["text"], start_frame=a-start, end_frame=b-start,
                                 timing_basis="synthetic_timing"))
        layer = shot["layers"][1]
        event = {"layer": "midground", "phase": "entrance", "property": action["preset"],
                 "start_frame": action["start_frame"]-start, "end_frame": settle-start,
                 "from": motion.evaluate_motion(layer, action["start_frame"]),
                 "to": motion.evaluate_motion(layer, settle), "purpose": description}
        choreo["shots"].append(dict(id=sid, kind="shot", unit=shot["unit"], start_frame=start, end_frame=end,
                                    layers={k: {"purpose": v} for k,v in role.items()},
                                    hold=dict(start_frame=max(settle,first)-start, end_frame=last-start),
                                    events=[event], copy=copy, word_cues=cues, transition=transition))
    choreo["read_groups"].append(dict(id="opening", text=DISCLOSURE, min_read_frames=53,
                                      continuity_reason="Single registration above all opening transitions.",
                                      segments=[dict(shot_id=s["id"], copy_id="disclosure") for s in shots[:5]]))
    expected = plan["formula"]["chosen_shots"]
    reports = dict(timing=validate_manifest(raw, require_directed=True),
                   shot_design=validate_design(ledger, stage="plan", expected_shots=expected),
                   choreography=validate_choreography(choreo, expected_shots=expected))
    for gate, report in reports.items():
        if report["status"] != "valid":
            raise ValueError(f"{gate} failed: {report['errors']}")
    plan["validation"] = reports
    scene.update(choreography=choreo, directed_timeline=raw)
    return ledger


def build_story(profile, images, voice):
    """Compile a measured 30 fps edit from a complete 101-file image plan."""
    images = {key: str(Path(path).resolve(strict=True)) for key,path in images.items()}
    plan, raw = build_demo_plan(voice, bpm=profile["sound"]["bpm"], fps=FPS)
    shots = [_shot(n, shot, profile, images) for n,shot in enumerate(plan["shots"], 1)]
    edges = [_transition(n,a,b,profile) for n,(a,b) in enumerate(zip(shots,shots[1:]),1)]
    scene = dict(width=1920, height=1080, total_frames=plan["total_frames"], fps=str(FPS),
                 shots=shots, transitions=edges, seed=SEED, backdrop=images[0,"backdrop"])
    scene = transitions.prepare_scene(motion.prepare_scene(scene,profile), profile)
    clock = Cadence.from_scene(scene,profile)
    ledger = _ledger(plan,raw,scene)
    events = [{**e, "component": shots[int(e["shot_id"][1:])-1]["component"]}
              for e in scene["_physical_events"]]
    for item in scene["transitions"]:
        if "execution" in item:
            cut = item["cut_frame"]
            event = dict(id=item["id"]+"-seam", component="transition", shot_id=item["to"])
            if item["execution"]["name"] == "torn_paper_rip":
                event.update(family="paper_rip", start_frame=cut+1, end_frame=item["end_frame"])
            else:
                event.update(family="whoosh", start_frame=cut-2, peak_speed_frame=cut, end_frame=item["end_frame"])
            events.append(event)
    plan["art_direction"] = [dict(id=s["id"], action_end_frame=s["layers"][1]["_physical_motion"]["settle_frame"])
                             for s in scene["shots"]]
    plan.update(motion_events=events, cadence_report=clock.describe(), transitions=edges)
    scene.update(cadence_clock=clock, profile=profile, ledger=ledger)
    return plan, ledger, scene


def _ink(image, text, font_path, point, position, colour, maximum, edge=None, anchor="mm"):
    """Fit the measured glyph ink in the available horizontal space."""
    if not text:
        return
    font = ImageFont.truetype(font_path, max(1,round(point)))
    point = min(point, point*maximum/max(1, font.getlength(text)))
    font = ImageFont.truetype(font_path, max(1,math.floor(point)))
    ImageDraw.Draw(image).text(position, text, anchor=anchor, font=font, fill=colour,
                               stroke_width=max(1,round(point*.036)) if edge else 0, stroke_fill=edge)


def _at(image, asset, cx, cy):
    image.paste(asset, (round(cx-asset.width/2), round(cy-asset.height/2)), asset)


def _transform(image, x, y, scale, rotation, *, transparent=False):
    """Inverse camera map on an associated-alpha plane, including overscan."""
    a = math.cos(math.radians(rotation))/scale
    b = math.sin(math.radians(rotation))/scale
    w,h = image.width/2, image.height/2
    transform = (a,b,w-a*(x+w)-b*(y+h), -b,a,h+b*(x+w)-a*(y+h))
    source = image.convert("RGBa") if transparent else image
    out = source.transform(image.size, Image.Transform.AFFINE, transform, Image.Resampling.BILINEAR)
    return out.convert("RGBA") if transparent else out


def _prepare_finish(profile, size):
    """Cache the profile's 3D transfer, fixed spatial relief and optics.

    The fast demo pass uses trilinear 33³ samples of the native numeric grade,
    quarter-resolution optical diffusion and an 8-bit photographic print. A
    different preset or larger fringe uses the reference float pipeline.
    """
    cfg = profile["finishing"]
    scale = size[0]/1920
    settings = {**cfg, "delivery_scale": scale}
    collage = cfg.get("collage", {})
    if (profile.get("look_preset") not in {"parchment_scrapbook","war_room_telemetry"} or
            collage.get("pre_blur_px") or cfg["aberration_px"]>1 or cfg["light_leak"] or
            collage.get("scanlines",{}).get("depth") or cfg["denoise"]):
        return lambda im,f: finish_frame(im, settings, frame=f, seed=SEED, profile=profile)
    blue,green,red = np.mgrid[0:33,0:33,0:33].astype(np.float32)/32
    lut = ImageFilter.Color3DLUT(33, numeric_grade(np.stack([red,green,blue],-1),cfg["grade"]).reshape(-1))
    width,height = size
    y,x = np.ogrid[-1:1:complex(height),-1:1:complex(width)]
    vignette = cfg["vignette"]
    fringe_mask = None
    if cfg["aberration_px"]:
        centre = collage["fringe_center_px"]
        radius = np.sqrt((x*x+y*y)/2)
        amount = centre+(cfg["aberration_px"]-centre)*radius
        fringe_mask = Image.fromarray(np.uint8(np.rint(255*scale*amount)))
    mask = 1-vignette["strength"]*((x*x+y*y)/2)**vignette["roundness"]
    if collage["paper_multiply"]:
        mask *= paper_finish(np.ones((height,width,3),np.float32), collage, profile,seed=SEED)[...,0]
    fixed = Image.fromarray(np.uint8(np.rint(255*np.clip(mask,0,1)))).convert("RGB")
    bloom,halo = cfg["bloom"],cfg["halation"]
    threshold = bloom["threshold"]
    light_gate = [round(255*max(0,(i/255)**2.2-threshold)/max(1e-6,1-threshold)) for i in range(256)]
    tint = ImageColor.getrgb(halo["color"])
    small = tuple(max(1,n//4) for n in size)
    grain = cfg["grain"]
    noise_size = tuple(max(1,round(n/max(1,grain["size"]*scale))) for n in size)
    weight = grain["luminance_weight"]
    envelope = [round(255*(1-weight+weight*math.sqrt(4*i*(255-i))/255)) for i in range(256)]
    sharpen = cfg["sharpen"]
    def expose(im, frame):
        graded = im.filter(lut)
        if fringe_mask is not None:
            red, green, blue = graded.split()
            for band,offset in ((red,-1),(blue,1)):
                shifted = ImageChops.offset(band,offset,0)
                band.paste(shifted,(0,0),fringe_mask)
            graded = Image.merge("RGB",(red,green,blue))
        highlights = graded.resize(small,Image.Resampling.BOX).convert("L").point(light_gate)
        if highlights.getbbox():
            glow = highlights.filter(ImageFilter.GaussianBlur(bloom["radius"]*scale/4))
            fringe = highlights.filter(ImageFilter.GaussianBlur(halo["radius"]*scale/4))
            light = Image.merge("RGB", [ImageChops.add(glow.point(lambda x:x*bloom["strength"]),
                                                        fringe.point(lambda x:x*halo["strength"]*v/255))
                                        for v in tint])
            graded = ImageChops.add(graded,light.resize(size,Image.Resampling.BILINEAR))
        graded = ImageChops.multiply(graded,fixed)
        rng = rng_for(SEED, "finishing_grain", frame)
        noise = rng.standard_normal(noise_size[::-1],dtype=np.float32)
        noise = Image.fromarray(np.uint8(np.clip(np.rint(128+255*grain["strength"]*noise),0,255)))
        if noise.size != size:
            noise = noise.resize(size,Image.Resampling.BILINEAR)
        noisy = ImageChops.add(graded, noise.convert("RGB"), offset=-128)
        image = Image.composite(noisy,graded,graded.convert("L").point(envelope))
        for kind in ("dust","scratches"):
            if cfg[kind]:
                spec = dict(cfg[kind])
                for key in ("width","radius","blur"):
                    if key in spec:
                        spec[key] *= scale
                if "velocity" in spec:
                    spec["velocity"] = [v*scale for v in spec["velocity"]]
                layer = texture(kind,size,seed=SEED,frame=frame,options=spec)
                image.paste(layer,(0,0),layer)
        return image.filter(ImageFilter.UnsharpMask(sharpen["radius"]*scale,
                                                   sharpen["percent"], sharpen["threshold"]))
    return expose


class _Edit:
    """Bounded working set. Only two nearby shots and one torn exposure live here."""
    def __init__(self, scene, size):
        self.scene = scene
        self.clock = scene["cadence_clock"]
        self.profile = p = scene["profile"]
        self.palette = p["palette"]
        self.fonts = p["_runtime"]["fonts"]
        self.width,self.height = 1920,1080
        self.size = size
        self.scale = size[0]/1920
        with Image.open(scene["backdrop"]) as incoming:
            self.backdrop = apply_preset_material(incoming,p,layer={"role":"background"},
                                                  frame=0,seed=SEED).convert("RGB")
        self.backdrop = self.backdrop.resize(tuple(round(v*self.scale) for v in (2048,1152)),
                                            Image.Resampling.LANCZOS)
        mark = Path(p["_runtime"]["root"])/p["brand"]["logo"]["path"]
        self.logo = open_local_image(mark,(round(76*self.scale),)*2)
        self.finish = _prepare_finish(p,size)
        self.planes = lru_cache(2)(self._planes)
        self.exposure = lru_cache(2)(self._exposure)
        self.torn = lru_cache(1)(self._torn)

    def _planes(self,index):
        shot = self.scene["shots"][index]
        bg,hero = shot["layers"]
        hx,hy,hw,cx,cy,bx,by,bw,angle,tilt = shot["placement"]
        k = self.scale
        plate = self.backdrop.copy()
        with Image.open(bg["path"]) as opened:
            context = opened.convert("RGBA")
        # Recess high-contrast generated companion art so it cannot outrank
        # the foreground subject. The offline drawings are already recessed.
        if context.width == context.height:
            context = recede_material(context,self.profile,.65)
            context = ImageOps.contain(context,(round(bw*k),round(870*k)),Image.Resampling.LANCZOS)
        else:
            context = context.resize((round(bw*k),round(bw*k*context.height/context.width)), Image.Resampling.LANCZOS)
        context = context.rotate(angle,Image.Resampling.BILINEAR,expand=True).filter(ImageFilter.GaussianBlur(2*k))
        _at(plate,context,(bx+64)*k,(by+36)*k)
        with Image.open(hero["path"]) as opened:
            cut = ImageOps.exif_transpose(opened).convert("RGBA")
        if cut.getchannel("A").getextrema()[0] == 255:
            # An intact licensed photograph reads as a print, not a bad matte.
            cut = ImageOps.expand(cut,border=max(2,round(cut.width*.03)),fill=self.palette["paper"])
            tilt += 4
            hw *= .76
        if shot["number"] in {6,7,29,41,50}:
            hy = min(790,hy+60)
        if shot["behind"]:
            hy = 690
        if shot["number"] == 3:
            # Leave the R counters clear even for the tall mechanical watch.
            hw = min(hw, 880)
        if shot["number"] == 25 and cut.width == cut.height:
            # Leave only the lower edge of the type behind the cut-paper handle.
            hw = min(hw, 940)
        if shot["number"] == 35:
            # Different drawings have different transparent margins. Size by the
            # actual silhouette so the dispatcher's paperwork remains readable.
            bounds = cut.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox()
            if bounds:
                cut = cut.crop(bounds)
            hw, hy = 858, 635
        cut = ImageOps.contain(cut,(round(hw*k), round(hw*k*620/900)),method=Image.Resampling.LANCZOS)
        # Keep the settled cutout inside the lower timeline and side margins.
        # The physical entrance remains free to cross the canvas.
        bounds = cut.getchannel("A").getbbox()
        if bounds:
            l,t,r,b = bounds
            hx = max(60+(cut.width/2-l)/k, min(hx,1860-(r-cut.width/2)/k))
            hy = max(134+(cut.height/2-t)/k, min(hy,954-(b-cut.height/2)/k))
        # Build the cast shadow once, then move its associated alpha with the object.
        cut = ImageOps.expand(cut,border=round(48*k),fill=(0,0,0,0))
        shadow = Image.new("RGBA",cut.size,self.palette["base"])
        alpha = cut.getchannel("A").filter(ImageFilter.GaussianBlur(17*k))
        strength = self.profile["component_skin"]["shadow_opacity"]
        shadow.putalpha(alpha.point(lambda v:v*strength))
        sheet = Image.new("RGBA",cut.size)
        sheet.alpha_composite(shadow,(round(12*k),round(18*k)))
        if shot["number"] in {25,34}:
            # The rubber stamp has a dark handle on both stocks. Print a narrow
            # brand-paper keyline, following the actual shape including its tilt.
            outline = Image.new("RGBA",cut.size,self.palette["paper"])
            outline.putalpha(cut.getchannel("A").filter(ImageFilter.MaxFilter(1+2*max(1,round(5*k)))))
            sheet.alpha_composite(outline)
        sheet.alpha_composite(cut)
        label = Image.new("RGBA",self.size)
        if shot["label"]:
            text = shot["label"]
            max_width, size = 820,180
            cx = min(1395,max(525,cx))
            if shot["number"] in {6,7,29,41,50}:
                cx,cy,max_width,size = 960,360,1580,250
            if shot["behind"]:
                cx,cy,max_width,size = 960,239,1660,282
            role = "numerals" if text.isnumeric() else "display"
            _ink(label,text,self.fonts[role],size*k,(cx*k,cy*k),self.palette["ink"],max_width*k,
                 self.palette["base"])
        box = label.getbbox()
        return plate,sheet,(hx*k,hy*k,tilt),(label.crop(box),box[:2]) if box else None

    def _world(self,index,frame):
        plate, cut, (x,y,tilt), label = self.planes(index)
        shot = self.scene["shots"][index]
        start,end = shot["start_frame"],shot["end_frame"]
        # A dissolve samples both worlds outside their nominal shot boundaries.
        # Keep at most one headline visible and honour the ledger's read window.
        if not shot["copy_start"] <= frame < shot["copy_end"]:
            label = None
        frame = min(end-1,max(start,frame))
        layer = shot["layers"][1]
        move = layer["_physical_motion"]
        k = self.scale
        dx,dy = motion.shake_offset(shot.get("camera",{}),frame)
        drift = motion_progress((frame-start)/(end-start),self.profile["motion"])
        vx,vy = STAGING[index]["context_entry"][:2]
        if shot["number"] == 8:
            vx,vy = -76,16  # Reveal the reconstructed street as the bicycles rise.
        ax = max(0,min(plate.width-self.size[0],round((64+vx*.5*(1-drift)-dx)*k)))
        ay = max(0,min(plate.height-self.size[1],round((36+vy*.5*(1-drift)-dy)*k)))
        world = plate.crop((ax,ay,ax+self.size[0],ay+self.size[1]))
        if label and shot["behind"]:
            world.paste(*label,label[0])
        if frame >= move["start_frame"]:
            def sample(time):
                pose = motion.evaluate_motion(layer,time)
                asset = cut
                if move["preset"]=="mask_reveal" and time < move["settle_frame"]:
                    asset = motion.apply_raster_motion(asset,layer,time)
                if abs(pose["scale"]-1)>.0001:
                    asset = asset.resize(tuple(round(v*pose["scale"]) for v in asset.size),
                                         Image.Resampling.BILINEAR)
                turn = pose["rotation"]+tilt
                if turn:
                    asset = asset.rotate(-turn,Image.Resampling.BILINEAR,expand=True)
                result = world.copy()
                _at(result,asset,x+(pose["x"]+dx)*k,y+(pose["y"]+dy)*k)
                return result
            centre = sample(frame)
            if frame < move["settle_frame"]:
                # Three box-shutter samples on the exact physical pose curve.
                early,late = sample(max(frame-.2,start)), sample(min(frame+.2,end-1))
                centre = Image.blend(Image.blend(early,late,.5),centre,1/3)
            world = centre
        if label and not shot["behind"]:
            world.paste(*label,label[0])
        return world

    def _route(self,image,frame):
        k, p = self.scale,self.palette
        width,height = self.size
        node = _node(frame,self.scene["total_frames"])
        x,y = round(width*node["x"]),round(height*node["y"])
        left,right = round(.065*width),round(.935*width)
        draw = ImageDraw.Draw(image)
        line = max(1,round(self.profile["component_skin"]["line_width"]*k))
        draw.line((left,y,right,y),p["secondary_accent"],max(1,line//2))
        draw.line((left,y,x,y),p["primary_accent"],line)
        for a in (0,6,28,40,49):
            ratio = self.scene["shots"][a]["start_frame"]/self.scene["total_frames"]
            cx = left+round(ratio*(right-left))
            draw.line((cx,y-7*k,cx,y+7*k),p["ink"],line)
        radius = max(3,round(13*k))
        draw.ellipse((x-radius,y-radius,x+radius,y+radius),p["primary_accent"],p["base"],line)
        if frame < self.scene["shots"][4]["end_frame"]:
            _ink(image,DISCLOSURE,self.fonts["text"],34*k,(left,96*k),p["ink"],width*.5,p["base"],"lm")
        if frame < self.scene["shots"][RIP_AFTER-1]["start_frame"] or frame >= self.scene["shots"][RIP_AFTER+1]["start_frame"]:
            _at(image,self.logo,1750*k,105*k)

    def _torn(self,index):
        edge = self.scene["transitions"][index]
        snapshot = self.exposure(self.clock.source_frame(edge["cut_frame"]-1))
        params = edge["_collage"]["params"]
        mask = transitions.jagged_reveal(self,.5,edge["_collage"]["seed"],roughness_px=params["roughness_px"])
        left = Image.fromarray(np.uint8(np.rint(mask[...,0]*255)))
        halves = []
        for selector in (left, ImageOps.invert(left)):
            fibre = Image.new("RGBA",self.size,self.palette["paper"])
            depth = max(1,round(self.profile["component_skin"]["line_width"]*self.scale))
            fibre.putalpha(selector.filter(ImageFilter.MaxFilter(2*depth+1)))
            fibre.paste(snapshot,(0,0),selector)
            halves.append(fibre)
        return snapshot,halves

    def _exposure(self,frame):
        edges = self.scene["transitions"]
        index = bisect_right(self.clock.cuts,frame)-1
        active = next((n for n in (index-1,index) if 0<=n<len(edges)
                       and edges[n]["start_frame"]<=frame<edges[n]["end_frame"]),None)
        edge = edges[active] if active is not None else None
        name = edge and edge.get("execution",{}).get("name")
        if name=="torn_paper_rip" and frame==edge["cut_frame"]:
            return self.exposure(self.clock.source_frame(frame-1)).copy()
        if name=="z_rotation_sweep":
            poses = transitions._z_states(self,edge,frame)
            def transformed(side):
                pose = poses[side]
                plate = self._world(active+side,frame)
                if pose["blur_px"]>.1:
                    plate = plate.filter(ImageFilter.GaussianBlur(pose["blur_px"]*self.scale))
                return _transform(plate,pose["x"]*self.scale,pose["y"]*self.scale,pose["scale"],pose["rotation"])
            if edge["type"] == "foreground_match_cut":
                image = transformed(int(frame>=edge["cut_frame"]))
            else:
                t = transitions.progress(frame,edge["start_frame"],edge["end_frame"],"WHIP_BELL_INOUT",
                                         self.profile["motion"])
                image = Image.blend(transformed(0),transformed(1),t)
        elif edge and edge["type"]=="dissolve":
            a,c,b = (edge[k] for k in ("start_frame","cut_frame","end_frame"))
            t = .5*(frame-a)/(c-a) if frame < c else .5+.5*(frame-c)/(b-c)
            image = Image.blend(self._world(active,frame),self._world(active+1,frame),
                                motion_progress(t,self.profile["motion"]))
        else:
            image = self._world(index,frame)
        self._route(image,frame)
        image = self.finish(image,frame)
        if name=="torn_paper_rip" and frame>edge["cut_frame"]:
            params = edge["_collage"]["params"]
            cut = edge["cut_frame"]
            t = transitions.progress(frame,cut,cut+FPS*params["duration_seconds"],"ease_in_out_cubic",
                                     self.profile["motion"])
            for direction,half in zip((-1,1),self.torn(active)[1]):
                piece = _transform(half,direction*t*params["distance_px"]*self.scale,0,1,
                                   direction*t*params["rotation_degrees"],transparent=True)
                image.paste(piece,(0,0),piece)
        return image


def render_frame(scenes, frame_index, size=(1920,1080)):
    """Final RGB frame on the unchanged 30 fps clock, in any 16:9 preview size."""
    if size[0]*9 != size[1]*16 or min(size)<64 or size[0]>1920:
        raise ValueError("Choose 16:9 delivery up to the native 1920 by 1080 picture")
    edit = scenes.get("_edit")
    if edit is None or edit.size != tuple(size):
        edit = scenes["_edit"] = _Edit(scenes,tuple(size))
    return edit.exposure(edit.clock.source_frame(frame_index)).copy()
