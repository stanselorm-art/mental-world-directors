"""Original material studies for the fictional documentary's cutout collage.

The small local raster studio shades paper, cloth, enamel and metal from the
validated look profile. Geometry and seeded wear are original illustrations;
these are never represented as historical photographs or real people. Nothing
is fetched and no renderer, font or artwork outside the project is required.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter


class Studio:
    """A deterministic miniature studio with subpixel geometry and soft light.

    Artwork is drawn at three source samples per delivered pixel. Small rules,
    wheel spokes and page edges therefore keep their fractional coverage when
    the result is reduced, rather than becoming a series of opaque pixel steps.
    This is spatial antialiasing of original art, separate from the compositor's
    required temporal motion blur and animated finishing grain.
    """

    def __init__(self, size, profile, seed, *, cutout):
        self.output_size = tuple(size)
        self.samples = 3
        self.size = tuple(int(value) * self.samples for value in size)
        self.w, self.h = self.size
        self.unit = self.w / 900
        self.profile = profile
        self.cutout = cutout
        self.rng = np.random.default_rng(seed)
        self.palette = {k: np.asarray(ImageColor.getrgb(v), dtype=np.float32)
                        for k, v in profile["palette"].items()}
        self.image = Image.new("RGBA", self.size)
        self.stroke = max(.55, float(profile["component_skin"]["line_width"]) * .35) * self.unit
        self.exposed = "ink" if cutout else "paper_ink"
        self.shadow_strength = float(profile["component_skin"]["shadow_opacity"]) / .25

    @staticmethod
    def linear(rgb):
        value = np.asarray(rgb, dtype=np.float32) / 255
        return np.where(value <= .04045, value / 12.92, ((value + .055) / 1.055) ** 2.4)

    @staticmethod
    def encoded(rgb):
        value = np.clip(rgb, 0, 1)
        return 255 * np.where(value <= .0031308, value * 12.92,
                              1.055 * np.power(value, 1 / 2.4) - .055)

    def finish(self):
        """Filter associated colour and alpha together, keeping cutouts clean."""
        # Pillow's RGBa mode stores associated (premultiplied) colour. Filtering
        # RGBA directly would let invisible RGB contaminate thin object edges.
        result = self.image.convert("RGBa").resize(self.output_size, Image.Resampling.LANCZOS).convert("RGBA")
        result.info.update(source_samples=self.samples, alpha_filter="premultiplied_lanczos")
        return result

    def rgb(self, role, *, light=0, dark=0):
        rgb = self.palette[role].copy()
        rgb = rgb * (1 - light) + self.palette["paper"] * light
        rgb = rgb * (1 - dark) + self.palette["base"] * dark
        return tuple(np.rint(np.clip(rgb, 0, 255)).astype(int))

    def xy(self, p):
        return round(p[0] * self.w), round(p[1] * self.h)

    def bounds(self, b):
        return tuple(round(v * (self.w if i % 2 == 0 else self.h)) for i, v in enumerate(b))

    def local_mask(self, points, border=0):
        """Allocate only a primitive's clipped work area, in source pixels."""
        pad = max(0, math.ceil(border))
        x0=max(0,min(p[0] for p in points)-pad)
        y0=max(0,min(p[1] for p in points)-pad)
        x1=min(self.w,max(p[0] for p in points)+pad+1)
        y1=min(self.h,max(p[1] for p in points)+pad+1)
        if x1<=x0 or y1<=y0:
            return None
        return Image.new("L",(x1-x0,y1-y0)),[(x-x0,y-y0) for x,y in points],(x0,y0)

    def paint_mask(self, mask, rgb, opacity=1, *, origin=(0,0)):
        """Source-over paint; a translucent detail must not punch an alpha hole."""
        box = mask.getbbox()
        if box is None:
            return
        alpha = np.asarray(mask.crop(box), np.float32) * opacity
        layer = Image.new("RGBA", (box[2] - box[0], box[3] - box[1]), tuple(rgb) + (255,))
        layer.putalpha(Image.fromarray(np.uint8(np.clip(alpha, 0, 255)), "L"))
        self.image.alpha_composite(layer, (box[0]+origin[0],box[1]+origin[1]))

    def surface(self, mask, role="paper", *, light=0, dark=0, material="paper", opacity=1,
                normal=(0, 0, 1), curvature=0, folds=(), origin=(0,0)):
        box = mask.getbbox()
        if box is None:
            return
        # A padded local mask supplies a shallow bevel normal at the actual
        # material edge; the outer transparent area is never painted as a rim.
        pad = max(2, round(3 * self.unit))
        box = (max(0, box[0] - pad), max(0, box[1] - pad),
               min(mask.width, box[2] + pad), min(mask.height, box[3] + pad))
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        u = xx / max(1, w - 1)
        v = yy / max(1, h - 1)
        xx = (xx + x0 + origin[0]) / self.w
        yy = (yy + y0 + origin[1]) / self.h
        rgb = self.linear(self.rgb(role, light=light, dark=dark))
        paper = self.linear(self.palette["paper"])
        materials = self.profile["textures"]
        strength = float(materials["strength"])
        coarse = materials["grain_character"] == "coarse"
        stock = materials["paper_kind"]
        roughness = .84 if material == "paper" else .95 if material == "cloth" else .28
        if material == "paper" and stock == "glossy":
            roughness = .28
        roughness = min(.98, roughness + strength * 1.5 + (.06 if coarse else 0))

        # Face normals, rolled page curvature and a single upper-left softbox
        # describe volume before any fibres are added. Linear-light shading
        # preserves the palette's material hue through the light falloff.
        nx, ny, nz = normal
        if isinstance(curvature, (tuple, list)):
            # A rim or folded coat rolls in two directions. This changes its
            # local normals, not its silhouette, alpha or palette pigment.
            # Scalar curvature keeps the original rolled-page behaviour.
            roll_x, roll_y = curvature
            sx = nx + roll_x * (u - .5)
            sy = ny + roll_y * (v - .5)
        else:
            sx = nx + curvature * (u - .5)
            sy = ny
        # These are authored folds in the material, not noise painted over it.
        # Their height derivatives perturb the same local light normals as the
        # broad bend. A smooth longitudinal envelope tapers each crease before
        # the cut edge; pigment, stock density and fibres remain profile-bound.
        for centre, width, height, slant in folds:
            distance=u-centre-slant*(v-.5)
            ridge=np.exp(-.5*(distance/width)**2)
            envelope=np.sin(math.pi*v)**2
            derivative=math.pi*np.sin(2*math.pi*v)
            sx=sx+height*distance/(width*width)*ridge*envelope
            sy=sy-height*ridge*(derivative+slant*distance/(width*width)*envelope)
        magnitude = np.sqrt(sx * sx + sy * sy + nz * nz)
        diffuse = np.maximum(0, (-.46 * sx - .64 * sy + .615 * nz) / magnitude)
        key = .55 + .58 * diffuse + .08 * (1 - xx) - .07 * yy
        if folds:
            # Raised cloth needs a visible difference between the lit ridge
            # and the occluded trough. Use the profile's existing light/shadow
            # strength, while the authored fold height determines its shape.
            relief_light=min(1.5,self.shadow_strength)
            key+=relief_light*(.28*diffuse-.12)
        broad = np.exp(-(((xx - .24) / .64) ** 2 + ((yy - .18) / .85) ** 2))
        reflection = np.exp(-((xx + yy * .38 - .43) / (.07 + roughness * .23)) ** 2)

        crop = mask.crop(box)
        relief = np.asarray(crop.filter(ImageFilter.GaussianBlur(max(.65, .8 * self.unit))), np.float32) / 255
        gy, gx = np.gradient(relief)
        key += np.clip((gx + gy * .75) * self.unit * 1.7, -.10, .14)

        # Fibres and broad stock density are distinct from film grain. Their
        # design scale follows output geometry rather than the sample count.
        mesh_size = (max(2, round(w / (13 * self.unit))), max(2, round(h / (13 * self.unit))))
        mesh = self.rng.uniform(0, 255, (mesh_size[1], mesh_size[0])).astype(np.uint8)
        density = np.asarray(Image.fromarray(mesh, "L").resize((w, h), Image.Resampling.BICUBIC), np.float32) / 255 - .5
        fine = self.rng.normal(0, .45, (h, w)).astype(np.float32)
        if material == "metal":
            # Broad reflection plus directional brush marks, not periodic
            # high-contrast bands that read as painted stripes.
            key += .05 * np.sin((xx + yy * .24) * math.pi * 2)
            fibres = .35 * np.sin((yy * self.h / self.unit) * 2.3) + fine * .2
            specular = (.055 + (1 - roughness) * .13) * reflection * broad
        elif material == "cloth":
            px, py = xx * self.w / self.unit, yy * self.h / self.unit
            fibres = .35 * np.sin(px * 2.4) * np.sin(py * 2.1) + fine * .2
            specular = .008 * broad
        else:
            fibres = fine + .22 * np.sin((yy * self.h / self.unit) * 2.6)
            if stock == "newsprint":
                fibres += .15 * np.cos(xx * self.w / self.unit * math.pi) * np.cos(yy * self.h / self.unit * math.pi)
            elif stock == "kraft":
                fibres += .25 * np.sin(yy * self.h / self.unit * 1.1)
            specular = (.007 + (1 - roughness) * .025) * reflection
        key += density * (strength * .9) + fibres * strength * .085
        pixels = self.encoded(rgb[None, None, :] * key[..., None] + paper * specular[..., None])
        alpha = np.asarray(crop, dtype=np.float32) * opacity
        patch = Image.fromarray(np.dstack((np.uint8(np.clip(pixels, 0, 255)), np.uint8(alpha))), "RGBA")
        self.image.alpha_composite(patch, (x0+origin[0], y0+origin[1]))

    def polygon(self, points, role="paper", *, light=0, dark=0, material="paper", edge=True,
                opacity=1, normal=(0, 0, 1), curvature=0, folds=()):
        pts = [self.xy(p) for p in points]
        work=self.local_mask(pts,max(3*self.unit,self.stroke))
        if work is None:
            return
        mask,local,origin=work
        ImageDraw.Draw(mask).polygon(local, fill=255)
        self.surface(mask, role, light=light, dark=dark, material=material, opacity=opacity,
                     normal=normal, curvature=curvature,folds=folds,origin=origin)
        if edge:
            edge_mask = Image.new("L", mask.size)
            ImageDraw.Draw(edge_mask).line(local + local[:1], fill=255, width=max(1, round(self.stroke)), joint="curve")
            self.paint_mask(edge_mask, self.rgb(role, dark=min(.76, dark + .22)), opacity * .58,origin=origin)

    def ellipse(self, bounds, role="paper", *, light=0, dark=0, material="metal", edge=True,
                opacity=1, normal=(0, 0, 1), curvature=0):
        box = self.bounds(bounds)
        work=self.local_mask([(box[0],box[1]),(box[2],box[3])],max(3*self.unit,self.stroke))
        if work is None:
            return
        mask,local,origin=work
        local_box=(*local[0],*local[1])
        ImageDraw.Draw(mask).ellipse(local_box, fill=255)
        self.surface(mask, role, light=light, dark=dark, material=material, opacity=opacity,
                     normal=normal, curvature=curvature,origin=origin)
        if edge:
            edge_mask = Image.new("L", mask.size)
            ImageDraw.Draw(edge_mask).ellipse(local_box, outline=255, width=max(1, round(self.stroke)))
            self.paint_mask(edge_mask, self.rgb(role, dark=min(.8, dark + .25)), opacity * .58,origin=origin)

    def line(self, points, role="paper_ink", *, width=2, light=0, dark=0, opacity=1):
        stroke=max(1, round(width * self.unit))
        work=self.local_mask([self.xy(p) for p in points],stroke)
        if work is None:
            return
        mask,local,origin=work
        ImageDraw.Draw(mask).line(local, fill=255,width=stroke,joint="curve")
        self.paint_mask(mask,self.rgb(role,light=light,dark=dark),opacity,origin=origin)

    def shadow(self, points, *, blur=.018, offset=(.008,.018), opacity=.30):
        for spread,shift,density,tint in ((blur,1,1,.4),(max(.5/self.w,blur*.16),.22,.5,.35)):
            radius=spread*self.w
            work=self.local_mask([self.xy((x+offset[0]*shift,y+offset[1]*shift)) for x,y in points],radius*3+1)
            if work is None:
                continue
            mask,local,origin=work
            ImageDraw.Draw(mask).polygon(local,fill=255)
            mask=mask.filter(ImageFilter.GaussianBlur(radius))
            self.paint_mask(mask,tuple(np.uint8(self.palette["base"]*tint)),
                            min(.72,opacity*self.shadow_strength*density),origin=origin)

    def disc_shadow(self, bounds, opacity=.3):
        box=self.bounds(bounds)
        work=self.local_mask([(box[0],box[1]),(box[2],box[3])],self.w*.045+1)
        if work is None:
            return
        mask,local,origin=work
        ImageDraw.Draw(mask).ellipse((*local[0],*local[1]),fill=255)
        mask=mask.filter(ImageFilter.GaussianBlur(self.w*.015))
        self.paint_mask(mask,tuple(np.uint8(self.palette["base"]*.35)),
                        min(.7,opacity*self.shadow_strength),origin=origin)

    def parcel(self, x, y, s, *, ribbon=True):
        a=(x,y);b=(x+s*.66,y-s*.24);c=(x+s,y-s*.06);d=(x+s*.34,y+s*.20)
        e=(x+s*.34,y+s*.70);f=(x+s,y+s*.44);g=(x,y+s*.50)
        self.shadow([a,b,c,f,e,g],opacity=.42)
        self.polygon([a,d,e,g],"paper",dark=.08,normal=(-.26,.10,.96))
        self.polygon([d,c,f,e],"paper",dark=.12,normal=(.82,.08,.56))
        self.polygon([a,b,c,d],"paper",light=.08,normal=(0,-.88,.48))
        self.line([a,b,c],"paper",width=1.3,light=.5)
        self.line([a,d,e],"paper",width=1.2,dark=.06)
        # Compressed seams and scored folds give the board thickness. All
        # lengths belong to this object, so they survive a smaller parcel.
        self.line([(x+.009*s,y+.014*s),(x+.34*s,y+.213*s),(x+.34*s,y+.687*s)],
                  "paper_ink",width=1.25,opacity=.16)
        self.line([(x+.351*s,y+.217*s),(x+.981*s,y-.026*s)],
                  "paper",width=1.8,light=.16,opacity=.55)
        # Narrow wrinkles and pressed board edges give the three faces scale.
        for k in range(5):
            t=.012+k*.006
            self.line([(x+t,y+.06),(x+t,y+s*.45)],"paper_ink",width=.55,opacity=.14)
        if ribbon:
            self.polygon([(x+s*.30,y-s*.109),(x+s*.39,y-s*.142),(x+s*.72,y+s*.071),(x+s*.63,y+s*.105)],"primary_accent",material="cloth",edge=False,normal=(0,-.88,.48))
            self.polygon([(x+s*.63,y+s*.105),(x+s*.72,y+s*.071),(x+s*.72,y+s*.55),(x+s*.63,y+s*.585)],"primary_accent",dark=.08,material="cloth",edge=False,normal=(.82,.08,.56))
            self.line([(x+s*.64,y+s*.13),(x+s*.64,y+s*.56)],"paper",width=.8,opacity=.38)
        # A pasted shipping label, barcode and micro-rules are original marks.
        label=[(x+s*.45,y+s*.31),(x+s*.86,y+s*.15),(x+s*.86,y+s*.33),(x+s*.45,y+s*.49)]
        self.shadow(label,blur=.0025,offset=(.001,.003),opacity=.20)
        self.polygon(label,"paper",light=.06,edge=False,normal=(.82,.08,.56))
        for k in range(16):
            left=x+s*(.51+k*.017)
            top=y+s*(.325-k*.0065)
            self.line([(left,top),(left,top+s*.085)],"paper_ink",width=.7+(k%3)*.5,opacity=.86)
        self.line([(x+s*.5,y+s*.43),(x+s*.81,y+s*.31)],"paper_ink",width=.75,opacity=.5)

    def warehouse(self, *, market=False, shelf=False):
        if shelf:
            for row,y in enumerate((.24,.53,.82)):
                self.polygon([(.06,y),(.9,y-.12),(.95,y-.075),(.10,y+.055)],self.exposed,dark=.35,material="metal")
                for col in range(3):
                    self.parcel(.13+col*.25,y-.11-(col%2)*.02,.20,ribbon=(row+col)%2==0)
            for x in (.065,.91):
                self.polygon([(x,.12),(x+.022,.12),(x+.022,.9),(x,.9)],self.exposed,dark=.1,material="metal")
            return
        # A miniature rebuilt depot with recessed bays and a side wall.
        a=(.08,.36);b=(.64,.18);c=(.93,.34);d=(.38,.55)
        self.shadow([a,b,c,(.93,.82),(.38,.95),(.08,.75)],opacity=.42)
        self.polygon([a,d,(.38,.93),(.08,.75)],"paper",dark=.16,normal=(.82,.06,.57))
        self.polygon([d,c,(.93,.81),(.38,.93)],"paper",dark=.10,normal=(-.24,.05,.97))
        self.polygon([a,b,c,d],"primary_accent",dark=.18,material="metal",normal=(0,-.88,.48))
        for k in range(11):
            q=k/11
            self.line([(.08+.56*q,.36-.18*q),(.38+.55*q,.55-.21*q)],"paper",width=.9,opacity=.22)
        for k in range(4):
            x=.43+k*.115;y=.57-k*.035
            self.polygon([(x,y),(x+.079,y-.025),(x+.079,y+.23),(x,y+.255)],"base",dark=.1,edge=False)
            for r in range(9):
                self.line([(x+.006,y+.02+r*.024),(x+.073,y-.003+r*.024)],"secondary_accent",width=1,opacity=.45)
            if market:
                self.polygon([(x-.008,y-.04),(x+.09,y-.07),(x+.105,y+.025),(x-.02,y+.06)],"paper",light=.1)
                for stripe in range(3):
                    z=x+stripe*.035
                    self.polygon([(z,y-.04-(z-x)*.3),(z+.014,y-.045-(z-x)*.3),(z+.015,y+.046-(z-x)*.3),(z,y+.05-(z-x)*.3)],"primary_accent",edge=False)
        self.parcel(.15,.66,.18)
        self.parcel(.25,.75,.14)
        self.line([(.38,.55),(.38,.93)],"paper",width=1.5,opacity=.6)

    def document(self, kind, variant):
        if kind == "ledger":
            # A curved open folio: separate cover, six page edges and two
            # softly rolled sheets. The rules follow the same surface rather
            # than crossing a flat polygon with a decorative outline.
            cover=[(.07,.235),(.30,.155),(.49,.214),(.51,.214),(.70,.155),
                   (.93,.235),(.93,.883),(.70,.837),(.51,.895),(.49,.895),
                   (.30,.837),(.07,.883)]
            self.shadow(cover,opacity=.48)
            self.polygon(cover,"base",light=.055,material="cloth",curvature=.2)
            for side in (-1,1):
                def page_point(u,v,drop=0):
                    # u runs from the outer edge toward the binding on either
                    # page. The moderate bow is real surface geometry.
                    x=.50 + side*(.40*(1-u))
                    top=.225-.052*math.sin(math.pi*u)+.012*u
                    bottom=.842-.035*math.sin(math.pi*u)+.027*u
                    return x,top*(1-v)+bottom*v+drop
                steps=np.linspace(0,1,25)
                for index in range(5,-1,-1):
                    offset=index*.0038
                    outline=[page_point(u,0,offset) for u in steps]
                    outline += [page_point(u,1,offset) for u in reversed(steps)]
                    self.polygon(outline,"paper",dark=.018+index*.021,
                                 normal=(-.12*side,-.13,.98),curvature=.75*side,
                                 edge=index>0)
                # A local shallow crease at the binding and an embossed edge
                # retain readable paper while making its thickness visible.
                self.line([page_point(.985,v) for v in np.linspace(.02,.98,28)],
                          "paper_ink",width=2.8,opacity=.18)
                self.line([page_point(.965,v) for v in np.linspace(.025,.98,28)],
                          "paper",width=1.2,light=.10,opacity=.6)
                for row in range(9):
                    v=.15+row*.082
                    self.line([page_point(u,v) for u in np.linspace(.10,.87,25)],
                              "paper_ink",width=.65,opacity=.24)
                    if row in (1,4,7):
                        self.line([page_point(u,v-.025) for u in np.linspace(.15,.48+(row%2)*.12,16)],
                                  "paper_ink",width=.95,opacity=.35)
                    if row==variant%8:
                        self.line([page_point(.14,v-.027),page_point(.18,v-.003),page_point(.28,v-.065)],
                                  "primary_accent",width=3.0)
                self.line([page_point(u,.065) for u in np.linspace(.10,.87,24)],
                          "primary_accent",width=2.1,opacity=.72)
            self.line([(.5,.239),(.5,.868)],"paper_ink",width=3.2,opacity=.42)
            return
        else:
            pts=[(.19,.10),(.80,.16),(.76,.92),(.15,.85)]
            self.shadow(pts,opacity=.38)
            self.polygon(pts,"paper",light=.05)
            self.line([(.19,.102),(.80,.162)],"paper",width=2,light=.25)
            ranges=[(.23,.70,0)]
            self.polygon([(.21,.18),(.76,.235),(.755,.285),(.205,.23)],"primary_accent",dark=.08,edge=False)
        for left,right,slope in ranges:
            for row in range(9):
                y=.30+row*.049
                self.line([(left,y),(right,y+slope)],"paper_ink",width=.7,opacity=.2)
                if row in (1,4,7):
                    self.line([(left+.015,y-.012),(left+.17+(row%2)*.05,y+slope*.4-.012)],"paper_ink",width=1.1,opacity=.37)
                if kind == "checklist" or row == variant%8:
                    self.line([(left+.012,y-.025),(left+.027,y-.009),(left+.065,y-.056)],"primary_accent",width=3.5)
        if kind == "ticket":
            for n in range(30):
                x=.25+n*.0128
                self.line([(x,.70),(x,.79)],"paper_ink",width=.8+(n%3)*.4,opacity=.9)
            for x in (.19,.76):
                for y in np.linspace(.24,.84,14):
                    self.ellipse((x-.004,y-.004,x+.004,y+.004),"base",edge=False)
        if kind == "notice":
            self.polygon([(.29,.32),(.68,.35),(.65,.58),(.27,.55)],"warning",dark=.03,edge=False)
            self.line([(.48,.37),(.47,.48)],"paper",width=7)
            self.ellipse((.457,.507,.480,.536),"paper",edge=False)

    def clock(self, variant, *, dashboard=False):
        if dashboard:
            pts=[(.08,.12),(.92,.12),(.92,.88),(.08,.88)]
            self.shadow(pts,opacity=.5)
            self.polygon(pts,"base",material="metal")
            for x in (.11,.89):
                for y in (.16,.84):
                    self.ellipse((x-.008,y-.012,x+.008,y+.012),"secondary_accent")
                    self.line([(x-.005,y),(x+.005,y)],"base",width=1.2)
        else:
            self.polygon([(.44,.045),(.56,.045),(.56,.17),(.44,.17)],"secondary_accent",material="metal")
            self.ellipse((.45,.02,.55,.11),"secondary_accent",dark=.2)
        self.disc_shadow((.22,.73,.82,.97),opacity=.35)
        self.ellipse((.22,.12,.80,.91),"secondary_accent",dark=.24,curvature=(1.4,1.1))
        self.ellipse((.23,.12,.79,.88),"secondary_accent",light=.30,curvature=(1.3,1.3))
        self.ellipse((.25,.145,.77,.85),"base",dark=.1)
        self.ellipse((.263,.16,.757,.834),"paper",light=.1,material="paper")
        cx,cy=.51,.497
        for i in range(60):
            a=2*math.pi*i/60
            r=.205 if i%5 else .192
            self.line([(cx+r*math.sin(a),cy-r*1.365*math.cos(a)),(cx+.220*math.sin(a),cy-.300*math.cos(a))],"paper_ink",width=2.9 if i%5==0 else .75,opacity=.82)
        a=math.radians(30+(variant*17)%300)
        self.line([(cx+.004,cy+.008),(cx+.165*math.sin(a)+.004,cy-.225*math.cos(a)+.008)],"paper_ink",width=8,opacity=.2)
        self.line([(cx,cy),(cx+.165*math.sin(a),cy-.225*math.cos(a))],"paper_ink",width=6)
        self.line([(cx,cy),(cx+.11,cy+.13)],"primary_accent",width=5)
        self.line([(cx-.035,cy+.05),(cx+.13,cy-.18)],"warning",width=1.2,opacity=.85)
        self.ellipse((cx-.018,cy-.025,cx+.018,cy+.025),"primary_accent")
        # A restrained glass reflection reveals the lens rather than hiding copy.
        self.polygon([(.32,.21),(.39,.19),(.67,.70),(.62,.76)],"paper",edge=False,opacity=.16)

    def bicycle(self):
        # Frontmost bike is the dominant silhouette; two recede behind it.
        for offset,scale in ((.47,.51),(.25,.66),(.02,.87)):
            y=.40+(1-scale)*.07
            def p(x,z): return (offset+x*scale,y+z*scale)
            for x in (.15,.66):
                cx,cy=p(x,.39);rx=.13*scale;ry=.19*scale
                self.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),self.exposed,dark=.06,edge=False)
                self.ellipse((cx-rx*.88,cy-ry*.88,cx+rx*.88,cy+ry*.88),"base",edge=False)
                for spoke in range(16):
                    a=2*math.pi*spoke/16
                    self.line([(cx,cy),(cx+rx*.86*math.cos(a),cy+ry*.86*math.sin(a))],self.exposed,width=1.25,opacity=1)
                self.ellipse((cx-.012*scale,cy-.017*scale,cx+.012*scale,cy+.017*scale),self.exposed,edge=False)
            # The saddle and carrier are physical strips, not floating marks.
            # Their stays meet the authored frame/axle landmarks; all six
            # wheel centres, radii and exposed rim pigments remain unchanged.
            self.line([p(.32,.09),p(.32,.06)],self.exposed,width=3*scale)
            self.line([p(.11,.17),p(.15,.39),p(.28,.17),p(.32,.09)],
                      self.exposed,width=2*scale)
            self.line([p(.15,.39),p(.32,.09),p(.48,.39),p(.15,.39),p(.58,.12),p(.66,.39)],"primary_accent",width=7*scale)
            self.line([p(.32,.09),p(.58,.12),p(.48,.39)],"primary_accent",width=7*scale)
            self.line([p(.58,.12),p(.61,-.02),p(.70,-.04)],self.exposed,width=4*scale)
            self.line([p(.29,.06),p(.40,.06)],self.exposed,width=7*scale)
            self.line([p(.48,.39),p(.53,.49),p(.59,.49)],self.exposed,width=3*scale)
            self.line([p(.11,.17),p(.28,.17)],self.exposed,width=3*scale)

    def envelope(self):
        a=(.13,.25);b=(.84,.17);c=(.89,.79);d=(.18,.89)
        self.shadow([a,b,c,d],opacity=.38)
        self.polygon([a,b,c,d],"paper",dark=.04)
        self.polygon([a,(.51,.62),b],"paper",light=.1)
        self.polygon([d,(.49,.50),c],"paper",dark=.05)
        self.line([a,(.51,.62),b],"primary_accent",width=2.2)
        self.line([d,(.49,.50),c],"paper_ink",width=.8,opacity=.25)
        self.ellipse((.65,.32,.77,.49),"warning",dark=.2)
        self.ellipse((.661,.331,.759,.477),"warning",light=.12)
        self.line([(.68,.41),(.70,.44),(.74,.37)],"paper",width=2,opacity=.65)

    def districts(self, variant):
        # Twelve independent miniature neighbourhoods, with fenestration,
        # setbacks and contact shadows. Their visible count is content; no
        # realistic city or undocumented geographic claim is implied.
        for row in range(3):
            for col in range(4):
                x=.11+col*.17+row*.025
                floor=.38+row*.20-col*.022
                height=.16+((row*7+col*3+variant)%4)*.028
                roof=floor-height
                width=.12; depth=.032
                self.shadow([(x,roof),(x+width,roof-.024),(x+width+depth,roof+.009),
                             (x+width+depth,floor+.045),(x,floor+.020)],
                            blur=.006, offset=(.015,.010), opacity=.32)
                # Thin neighbourhood plinth and pavement around the building.
                self.polygon([(x-.010,floor+.010),(x+width+.018,floor-.015),
                              (x+width+depth+.025,floor+.028),(x+.024,floor+.056)],
                             "secondary_accent",dark=.30,material="metal")
                self.polygon([(x,roof),(x+width,roof-.024),(x+width,floor),
                              (x,floor+.024)],"paper",dark=.12,normal=(-.26,.06,.96))
                self.polygon([(x+width,roof-.024),(x+width+depth,roof+.009),
                              (x+width+depth,floor+.033),(x+width,floor)],
                             "secondary_accent",dark=.21,normal=(.82,.04,.57))
                self.polygon([(x,roof),(x+width,roof-.024),(x+width+depth,roof+.009),
                              (x+depth,roof+.033)],"paper",light=.08,normal=(0,-.88,.48))
                # Raised inset roof and a narrow accent parapet add physical
                # scale without importing architectural imagery or signage.
                self.polygon([(x+.018,roof+.002),(x+width-.009,roof-.016),
                              (x+width+.013,roof+.009),(x+.040,roof+.027)],
                             "secondary_accent",dark=.19)
                if (row+col+variant)%4==0:
                    self.line([(x+.01,roof+.022),(x+width-.006,roof+.003)],
                              "primary_accent",width=3.3)
                for level in range(max(2,round(height/.045))):
                    y=roof+.048+level*.037
                    if y>floor-.025:
                        break
                    for bay in range(4):
                        xx=x+.012+bay*.026
                        yy=y-(xx-x)*.20
                        self.polygon([(xx,yy),(xx+.014,yy-.003),(xx+.014,yy+.014),
                                      (xx,yy+.017)],"paper_ink",dark=.02,edge=False,opacity=.66)
                        self.line([(xx,yy+.017),(xx+.014,yy+.014)],"paper",width=.6,opacity=.75)
                self.line([(x,roof),(x,floor+.023)],"paper",width=1.1,opacity=.50)

    def route(self, variant, *, bridge=False):
        # Three separate spatial strata: river, road/deck and structural towers.
        river=[(.05,.74),(.22,.58),(.42,.63),(.58,.49),(.93,.61),(.96,.80),(.58,.68),(.40,.80),(.22,.73),(.06,.89)]
        self.polygon(river,"secondary_accent",dark=.22,material="metal",edge=False,opacity=.55,
                     normal=(0,-.78,.63),curvature=.25)
        for shift in (0,.022,.046):
            self.line([(.08,.78+shift),(.24,.64+shift),(.42,.71+shift),(.59,.57+shift),(.92,.69+shift)],"paper",width=1,opacity=.20)
        if bridge:
            rear_edge=((.12,.52),(.81,.31))
            front_edge=((.20,.63),(.88,.39))
            deck=[rear_edge[0],rear_edge[1],front_edge[1],front_edge[0]]
            def deck_anchor(horizontal):
                # Clamp to the real deck span. The former right-hand anchor
                # extended beyond its far corner and left a cable in mid-air.
                left,right=rear_edge
                along=max(.02,min(.98,(horizontal-left[0])/(right[0]-left[0])))
                rear=tuple(a+along*(b-a) for a,b in zip(left,right))
                front=tuple(a+along*(b-a) for a,b in zip(*front_edge))
                # Seat the cable just inside the plate instead of relying on
                # a rounded raster sample exactly on its mathematical edge.
                return tuple(a*.94+b*.06 for a,b in zip(rear,front))
            self.shadow(deck,opacity=.45)
            # Distinct structural web and deck planes put real thickness under
            # the road, while the cable shadows stay attached to its surface.
            self.polygon([(.20,.63),(.88,.39),(.88,.425),(.20,.665)],self.exposed,
                         dark=.24,material="metal",normal=(.82,.08,.56))
            self.polygon(deck,self.exposed,
                         dark=.18,material="metal",normal=(0,-.88,.48))
            self.line([(.20,.635),(.88,.395)],"paper",width=.8,opacity=.48)
            self.line([(.16,.55),(.84,.36)],"primary_accent",width=3)
            for x,y in ((.29,.49),(.70,.37)):
                self.polygon([(x+.015,y-.34),(x+.030,y-.324),(x+.030,y+.235),(x+.015,y+.22)],
                             self.exposed,dark=.25,material="metal",normal=(.82,.08,.56))
                self.polygon([(x-.018,y-.33),(x+.015,y-.34),(x+.015,y+.22),(x-.018,y+.23)],
                             self.exposed,dark=.12,material="metal",normal=(-.25,.04,.97))
                self.polygon([(x-.018,y-.33),(x-.003,y-.346),(x+.015,y-.34),(x+.030,y-.324)],
                             self.exposed,light=.08,material="metal",normal=(0,-.88,.48))
                self.line([(x,y-.30),deck_anchor(x-.15)],"secondary_accent",width=1.8)
                self.line([(x,y-.30),deck_anchor(x+.16)],"secondary_accent",width=1.8)
                self.line([(x-.018,y-.327),(x-.018,y+.223)],"paper",width=.65,opacity=.46)
            if variant in (27,28,29,30,37):
                self.line([(.48,.40),(.54,.51)],"warning",width=8)
                self.line([(.54,.38),(.48,.53)],"warning",width=8)
        else:
            nodes=[(.10,.61),(.29,.40),(.49,.48),(.68,.20),(.90,.15)]
            self.line(nodes,self.exposed,width=12,opacity=.23)
            self.line(nodes,"primary_accent",width=4.2)
            self.line([(.17,.19),(.32,.31),(.48,.30),(.70,.57),(.86,.63)],self.exposed,width=2.4,opacity=.7)
            for x,y in (nodes[0],nodes[2],nodes[-1]):
                self.ellipse((x-.020,y-.029,x+.020,y+.029),"primary_accent")
                self.ellipse((x-.008,y-.012,x+.008,y+.012),"paper",edge=False)

    def people(self, *, transfer=False):
        # Anonymous sculptural reconstruction: shaped coats, bent elbows, shoes
        # and faceted heads deliberately avoid a claim to depict real people.
        if transfer:
            self.polygon([(.02,.66),(.29,.40),(.43,.47),(.47,.64),(.26,.84),(.05,.90)],"secondary_accent",material="cloth")
            self.polygon([(.98,.16),(.74,.34),(.61,.30),(.51,.47),(.73,.62),(.96,.48)],"primary_accent",material="cloth")
            self.polygon([(.29,.40),(.40,.40),(.49,.48),(.47,.64),(.37,.68),(.29,.58)],"paper",dark=.13)
            self.polygon([(.62,.31),(.54,.29),(.47,.38),(.51,.50),(.59,.53),(.67,.45)],"paper",dark=.05)
            for delta in (.015,.030,.045):
                self.line([(.38+delta,.48),(.45+delta*.45,.54)],"paper_ink",width=.7,opacity=.3)
            self.parcel(.36,.27,.28)
            return
        for x,y,scale in ((.25,.24,.76),(.77,.26,.72),(.51,.10,1)):
            def pt(a,b): return (x+a*scale,y+b*scale)
            def shape(points,role,**kw): self.polygon([pt(a,b) for a,b in points],role,**kw)
            coat="primary_accent" if scale==1 else "secondary_accent"
            self.disc_shadow((x-.14*scale,y+.77*scale,x+.16*scale,y+.86*scale),opacity=.42)
            # Separate trouser legs, cuffs and solid shoes sit on the same floor.
            shape([(-.083,.49),(-.003,.49),(-.012,.78),(-.072,.78)],coat,dark=.57,
                  material="cloth",normal=(-.20,.05,.98),curvature=(1.4,.1),
                  folds=((.52,.10,.065,.04),))
            shape([(.006,.49),(.081,.49),(.085,.78),(.026,.78)],coat,dark=.67,
                  material="cloth",normal=(.30,.05,.95),curvature=(1.4,.1),
                  folds=((.48,.10,.065,-.04),))
            shape([(-.075,.76),(-.015,.76),(-.009,.815),(-.112,.815),(-.110,.79)],self.exposed,dark=.72,material="metal")
            shape([(.026,.76),(.084,.76),(.113,.801),(.109,.817),(.025,.815)],self.exposed,dark=.72,material="metal")
            # Coat torso and softly separated arm planes. Facets describe the
            # light rather than using the circle-and-trapezoid icon convention.
            shape([(-.048,.165),(.046,.165),(.096,.206),(.081,.365),(.104,.541),
                   (.023,.568),(-.024,.562),(-.107,.538),(-.080,.353),(-.096,.207)],
                  coat,dark=.20,material="cloth",normal=(-.05,-.03,1),curvature=(2.1,.50),
                  folds=((.22,.075,.075,.09),(.80,.065,-.055,-.12),(.56,.11,.030,.02)))
            left_arm=[(-.096,.207),(-.141,.237),(-.164,.397),(-.102,.47),(-.071,.425),
                      (-.110,.365),(-.071,.265)]
            right_arm=[(.095,.207),(.142,.245),(.142,.419),(.071,.474),(.045,.427),
                       (.099,.379),(.067,.270)]
            for arm in (left_arm,right_arm):
                self.shadow([pt(a,b) for a,b in arm],blur=.0025,offset=(.002,.004),opacity=.20)
            shape(left_arm,coat,dark=.20,material="cloth",
                  normal=(-.40,.08,.91),curvature=(2.1,.65),folds=((.53,.095,.075,.18),))
            shape(right_arm,coat,dark=.20,material="cloth",
                  normal=(.38,.10,.92),curvature=(2.1,.65),folds=((.47,.095,.075,-.18),))
            # Shallow folded seams and contact shade use the same profile
            # light strength as the other miniature shadows.
            fold_opacity=min(.45,.18*self.shadow_strength)
            self.line([pt(-.079,.274),pt(-.068,.352),pt(-.086,.425)],
                      coat,dark=.70,width=1.4,opacity=fold_opacity)
            self.line([pt(.078,.276),pt(.093,.377),pt(.056,.429)],
                      coat,dark=.70,width=1.4,opacity=fold_opacity)
            # Neck, jaw and a three-quarter head: one common material is lit
            # across distinct planes, maintaining exposed-silhouette contrast.
            shape([(-.025,.126),(.032,.126),(.030,.188),(-.029,.184)],self.exposed,dark=.31,
                  normal=(.10,.08,.99),curvature=(1,.5))
            head=[(-.052,.022),(-.034,-.008),(.024,-.012),(.054,.024),(.056,.065),
                  (.071,.082),(.055,.097),(.046,.136),(.006,.158),(-.036,.131),(-.053,.079)]
            self.shadow([pt(a,b) for a,b in head],blur=.0025,offset=(.003,.006),opacity=.22)
            shape(head,self.exposed,dark=.20,normal=(-.08,-.06,.995),curvature=(2.4,1.3))
            shape([(.024,-.012),(.054,.024),(.056,.065),(.071,.082),(.055,.097),
                   (.046,.136),(.006,.158),(.014,.065)],self.exposed,dark=.20,
                  normal=(.64,.08,.77),curvature=(1.3,.7))
            shape([(-.052,.026),(-.034,-.008),(.024,-.012),(.054,.024),(.041,.046),
                   (-.010,.025),(-.051,.061)],coat,dark=.68,material="cloth")
            shape([(-.048,.165),(-.010,.211),(-.036,.262),(-.067,.198)],"paper",dark=.13)
            shape([(.046,.165),(-.010,.211),(.016,.260),(.073,.200)],"paper",dark=.21)
            self.line([pt(-.01,.215),pt(-.003,.536)],"paper_ink",width=1.2,opacity=.50)
            self.line([pt(-.071,.322),pt(-.026,.326)],"paper",width=1.2,opacity=.25)
            # An original blank dispatch clipboard gives the central silhouette
            # a task and produces an occlusion edge against the coat.
            if scale==1:
                clipboard=[(-.068,.362),(.073,.337),(.096,.523),(-.047,.551)]
                self.shadow([pt(a,b) for a,b in clipboard],blur=.0025,offset=(.003,.004),opacity=.14)
                shape(clipboard,"paper",dark=.07)
                for dy in (.39,.42,.45,.48):
                    self.line([pt(-.043,dy),pt(.060,dy-.017)],"paper_ink",width=.8,opacity=.36)
                shape([(-.009,.346),(.030,.339),(.035,.372),(-.004,.378)],"secondary_accent",dark=.1,material="metal")
            shape([(-.102,.438),(-.083,.424),(-.051,.448),(-.058,.474),(-.087,.478)],
                  self.exposed,dark=.27,curvature=(.9,.4))
            shape([(.082,.440),(.066,.425),(.032,.448),(.040,.474),(.070,.478)],
                  self.exposed,dark=.18,curvature=(.9,.4))

    def coins(self):
        for x,n in ((.25,4),(.49,7),(.72,3)):
            for k in range(n):
                y=.84-k*.057
                self.polygon([(x-.09,y-.04),(x+.09,y-.04),(x+.09,y+.02),(x-.09,y+.02)],"primary_accent",dark=.27,material="metal")
                self.ellipse((x-.09,y-.07,x+.09,y+.005),"primary_accent",light=.2)
                self.ellipse((x-.067,y-.058,x+.067,y-.009),"primary_accent",dark=.07)
                for n in range(8):
                    xx=x-.07+n*.02
                    self.line([(xx,y+.003),(xx,y+.02)],"paper",width=.65,opacity=.35)

    def stamp(self):
        self.shadow([(.25,.50),(.76,.50),(.82,.85),(.18,.85)],opacity=.45)
        self.polygon([(.21,.64),(.77,.61),(.80,.84),(.20,.88)],"secondary_accent",dark=.34,material="metal")
        self.polygon([(.17,.79),(.83,.76),(.84,.88),(.17,.91)],"primary_accent",dark=.25,material="cloth")
        self.polygon([(.34,.26),(.65,.25),(.61,.60),(.39,.62)],"base",material="cloth")
        self.ellipse((.32,.14,.67,.35),"base",light=.08,material="cloth")
        self.line([(.38,.22),(.59,.20)],"paper",width=3,opacity=.18)
        self.line([(.32,.68),(.70,.66)],"paper",width=1.5,opacity=.4)

    def barrier(self):
        for x in (.24,.74):
            self.line([(x,.50),(x-.055,.89)],self.exposed,width=18)
            self.line([(x,.50),(x+.06,.87)],self.exposed,width=13,dark=.25)
        self.shadow([(.10,.30),(.9,.30),(.90,.57),(.1,.57)],opacity=.4)
        self.polygon([(.10,.30),(.90,.30),(.90,.57),(.1,.57)],"paper",dark=.06,material="metal")
        for x in (.16,.36,.56,.76):
            self.polygon([(x,.30),(x+.12,.30),(x+.02,.57),(x-.10,.57)],"primary_accent",material="metal",edge=False)
        for x in (.12,.88):
            self.ellipse((x-.007,.327,x+.007,.348),self.exposed,dark=.3)

    def rain(self, variant):
        rng=np.random.default_rng(variant+718)
        for x,y in rng.uniform([.10,.15],[.92,.89],(110,2)):
            self.line([(x,y),(x-.018,y+.065)],"paper",width=.6+rng.random()*1.2,opacity=.08+rng.random()*.35)
        for x,y,w,h in ((.18,.16,.34,.17),(.37,.09,.37,.23),(.59,.17,.27,.15)):
            self.ellipse((x,y,x+w,y+h),"secondary_accent",dark=.38,edge=False,opacity=.7)


def render_object(kind, profile, *, variant=0, size=(900,620), cutout=False):
    """Render an original object/print with shared physical light and brand skin."""
    studio=Studio(size,profile,variant*97+sum(map(ord,kind))+60127,cutout=cutout)
    if not cutout:
        # An original miniature is photographed by the simulated print surface.
        # Real photographic provenance is never implied by this material name.
        from compositor.profile_skin import skin_component,material_plane,apply_card_edge
        spec=skin_component({"component":"document_callout","size":list(size)},profile)
        # Generate the stock at its design resolution, then enlarge it for the
        # geometry pass. Otherwise supersampling would shrink the brand grain.
        studio.image=material_plane(size,spec,variant+91).resize(studio.size,Image.Resampling.BICUBIC)
    if kind=="parcel": studio.parcel(.16,.28,.66)
    elif kind=="parcel_stack":
        for x,y,s in ((.10,.51,.31),(.44,.47,.35),(.31,.20,.42),(.65,.70,.22)):
            studio.parcel(x,y,s)
    elif kind in {"clock","dashboard"}: studio.clock(variant,dashboard=kind=="dashboard")
    elif kind in {"ledger","checklist","notice","ticket"}: studio.document(kind,variant)
    elif kind in {"warehouse","market","shelf"}: studio.warehouse(market=kind=="market",shelf=kind=="shelf")
    elif kind=="bicycle": studio.bicycle()
    elif kind=="districts": studio.districts(variant)
    elif kind in {"route","bridge"}: studio.route(variant,bridge=kind=="bridge")
    elif kind in {"people","handshake"}: studio.people(transfer=kind=="handshake")
    elif kind=="envelope": studio.envelope()
    elif kind=="coins": studio.coins()
    elif kind=="stamp": studio.stamp()
    elif kind=="barrier": studio.barrier()
    elif kind=="rain": studio.rain(variant)
    else: raise ValueError(f"Unimplemented authored prop: {kind}")
    output = studio.finish()
    if not cutout:
        # Uneven exposure and fine mounting margin tie the miniature to a
        # tactile print rather than a flat vector rectangle.
        draw=ImageDraw.Draw(output)
        inset=max(11,round(size[0]*.018))
        draw.rectangle((inset,inset,size[0]-inset-1,size[1]-inset-1),outline=studio.rgb("paper_ink",light=.65)+(120,),width=1)
        apply_card_edge(output,spec,variant+91)
    output.info.update(provenance="Original procedural fictional material illustration",
                       kind=kind,profile_sha256=profile["_runtime"]["sha256"])
    return output
