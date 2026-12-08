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
    """A deterministic softly lit drawing surface with profile-derived materials."""

    def __init__(self, size, profile, seed, *, cutout):
        self.size = tuple(size)
        self.w, self.h = self.size
        self.profile = profile
        self.cutout = cutout
        self.rng = np.random.default_rng(seed)
        self.palette = {k: np.asarray(ImageColor.getrgb(v), dtype=np.float32)
                        for k, v in profile["palette"].items()}
        self.image = Image.new("RGBA", self.size)
        self.stroke = max(1.2, float(profile["component_skin"]["line_width"]) * .48)
        self.exposed = "ink" if cutout else "paper_ink"

    def rgb(self, role, *, light=0, dark=0):
        rgb = self.palette[role].copy()
        rgb = rgb * (1 - light) + self.palette["paper"] * light
        rgb = rgb * (1 - dark) + self.palette["base"] * dark
        return tuple(np.rint(np.clip(rgb, 0, 255)).astype(int))

    def xy(self, p):
        return round(p[0] * self.w), round(p[1] * self.h)

    def bounds(self, b):
        return tuple(round(v * (self.w if i % 2 == 0 else self.h)) for i, v in enumerate(b))

    def surface(self, mask, role="paper", *, light=0, dark=0, material="paper", opacity=1):
        box = mask.getbbox()
        if box is None:
            return
        x0, y0, x1, y1 = box
        w, h = x1 - x0, y1 - y0
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        xx = (xx + x0) / self.w; yy = (yy + y0) / self.h
        rgb = np.asarray(self.rgb(role, light=light, dark=dark), np.float32)
        # The light model gives every face a common upper-left key and lower
        # right falloff. Surface variation is subordinate to that broad shape.
        key = .98 + .14 * (1 - xx) - .14 * yy
        if material == "metal":
            key += .12 * np.sin(xx * 18 + yy * 7) + .13 * np.exp(-((xx - .36) / .045) ** 2)
            noise = self.rng.normal(0, .55, (h, w)) + .7 * np.sin(yy * self.h * 1.9)
        elif material == "cloth":
            noise = self.rng.normal(0, .7, (h, w)) + 1.0 * np.sin(xx * self.w * 2.5) * np.sin(yy * self.h * 2.4)
        else:
            noise = self.rng.normal(0, .8, (h, w)) + .6 * np.sin(yy * self.h * 2.7)
        strength = self.profile["textures"]["strength"]
        pixels = rgb[None, None, :] * key[..., None] + noise[..., None] * (1 + strength * 10)
        alpha = np.asarray(mask.crop(box), dtype=np.float32) * opacity
        patch = Image.fromarray(np.dstack((np.uint8(np.clip(pixels, 0, 255)), np.uint8(alpha))), "RGBA")
        self.image.alpha_composite(patch, (x0, y0))

    def polygon(self, points, role="paper", *, light=0, dark=0, material="paper", edge=True, opacity=1):
        mask = Image.new("L", self.size)
        pts = [self.xy(p) for p in points]
        ImageDraw.Draw(mask).polygon(pts, fill=255)
        self.surface(mask, role, light=light, dark=dark, material=material, opacity=opacity)
        if edge:
            ImageDraw.Draw(self.image).line(pts + pts[:1], fill=self.rgb(role, dark=min(.76, dark + .22)) + (round(220*opacity),), width=max(1, round(self.stroke)), joint="curve")

    def ellipse(self, bounds, role="paper", *, light=0, dark=0, material="metal", edge=True, opacity=1):
        mask = Image.new("L", self.size)
        box = self.bounds(bounds)
        ImageDraw.Draw(mask).ellipse(box, fill=255)
        self.surface(mask, role, light=light, dark=dark, material=material, opacity=opacity)
        if edge:
            ImageDraw.Draw(self.image).ellipse(box, outline=self.rgb(role, dark=min(.8,dark+.25)) + (round(220*opacity),), width=max(1,round(self.stroke)))

    def line(self, points, role="paper_ink", *, width=2, light=0, dark=0, opacity=1):
        ImageDraw.Draw(self.image).line([self.xy(p) for p in points], fill=self.rgb(role, light=light, dark=dark) + (round(255*opacity),), width=max(1,round(width*self.w/900)), joint="curve")

    def shadow(self, points, *, blur=.018, offset=(.008,.018), opacity=.30):
        mask = Image.new("L", self.size)
        ImageDraw.Draw(mask).polygon([self.xy((x+offset[0],y+offset[1])) for x,y in points],fill=round(opacity*255))
        mask = mask.filter(ImageFilter.GaussianBlur(blur*self.w))
        layer=Image.new("RGBA",self.size,self.rgb("base"));layer.putalpha(mask)
        self.image.alpha_composite(layer)

    def disc_shadow(self, bounds, opacity=.3):
        mask=Image.new("L",self.size)
        ImageDraw.Draw(mask).ellipse(self.bounds(bounds),fill=round(255*opacity))
        mask=mask.filter(ImageFilter.GaussianBlur(self.w*.015))
        layer=Image.new("RGBA",self.size,self.rgb("base"));layer.putalpha(mask)
        self.image.alpha_composite(layer)

    def parcel(self, x, y, s, *, ribbon=True):
        a=(x,y);b=(x+s*.66,y-s*.24);c=(x+s,y-s*.06);d=(x+s*.34,y+s*.20)
        e=(x+s*.34,y+s*.70);f=(x+s,y+s*.44);g=(x,y+s*.50)
        self.shadow([a,b,c,f,e,g],opacity=.42)
        self.polygon([a,d,e,g],"paper",dark=.14)
        self.polygon([d,c,f,e],"paper",dark=.36)
        self.polygon([a,b,c,d],"paper",light=.12)
        self.line([a,b,c],"paper",width=1.3,light=.5)
        self.line([a,d,e],"paper",width=1.2,dark=.06)
        # Narrow wrinkles and pressed board edges give the three faces scale.
        for k in range(5):
            t=.012+k*.006
            self.line([(x+t,y+.06),(x+t,y+s*.45)],"paper_ink",width=.55,opacity=.14)
        if ribbon:
            self.polygon([(x+s*.30,y-s*.109),(x+s*.39,y-s*.142),(x+s*.72,y+s*.071),(x+s*.63,y+s*.105)],"primary_accent",material="cloth",edge=False)
            self.polygon([(x+s*.63,y+s*.105),(x+s*.72,y+s*.071),(x+s*.72,y+s*.55),(x+s*.63,y+s*.585)],"primary_accent",dark=.20,material="cloth",edge=False)
            self.line([(x+s*.64,y+s*.13),(x+s*.64,y+s*.56)],"paper",width=.8,opacity=.38)
        # A pasted shipping label, barcode and micro-rules are original marks.
        self.polygon([(x+s*.45,y+s*.31),(x+s*.86,y+s*.15),(x+s*.86,y+s*.33),(x+s*.45,y+s*.49)],"paper",light=.13,edge=False)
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
        self.polygon([a,d,(.38,.93),(.08,.75)],"paper",dark=.40)
        self.polygon([d,c,(.93,.81),(.38,.93)],"paper",dark=.17)
        self.polygon([a,b,c,d],"primary_accent",dark=.36,material="metal")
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
            self.shadow([(.07,.22),(.48,.12),(.92,.22),(.92,.82),(.49,.92),(.07,.82)],opacity=.45)
            self.polygon([(.06,.22),(.48,.11),(.50,.21),(.53,.11),(.94,.22),(.94,.88),(.53,.79),(.50,.94),(.47,.79),(.06,.88)],"base",material="cloth")
            for offset in (.021,.014,.007,0):
                self.polygon([(.10,.22+offset),(.47,.16+offset),(.5,.24+offset),(.5,.86+offset),(.46,.79+offset),(.10,.84+offset)],"paper",dark=offset*3)
                self.polygon([(.5,.24+offset),(.54,.16+offset),(.90,.22+offset),(.90,.84+offset),(.54,.79+offset),(.5,.86+offset)],"paper",dark=.045+offset*3)
            self.line([(.5,.24),(.5,.86)],"paper_ink",width=5,opacity=.35)
            self.line([(.508,.24),(.508,.85)],"paper",width=2,opacity=.75)
            ranges=[(.15,.44,.02),(.56,.85,-.02)]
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
        self.ellipse((.22,.12,.80,.91),"secondary_accent",dark=.3)
        self.ellipse((.23,.12,.79,.88),"secondary_accent",light=.35)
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
                              (x,floor+.024)],"paper",dark=.27)
                self.polygon([(x+width,roof-.024),(x+width+depth,roof+.009),
                              (x+width+depth,floor+.033),(x+width,floor)],
                             "secondary_accent",dark=.37)
                self.polygon([(x,roof),(x+width,roof-.024),(x+width+depth,roof+.009),
                              (x+depth,roof+.033)],"paper",light=.10)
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
        self.polygon(river,"secondary_accent",dark=.22,edge=False,opacity=.55)
        for shift in (0,.022,.046):
            self.line([(.08,.78+shift),(.24,.64+shift),(.42,.71+shift),(.59,.57+shift),(.92,.69+shift)],"paper",width=1,opacity=.20)
        if bridge:
            self.shadow([(.12,.52),(.81,.31),(.88,.39),(.20,.63)],opacity=.45)
            self.polygon([(.12,.52),(.81,.31),(.88,.39),(.20,.63)],self.exposed,dark=.32,material="metal")
            self.line([(.16,.55),(.84,.36)],"primary_accent",width=3)
            for x,y in ((.29,.49),(.70,.37)):
                self.polygon([(x-.018,y-.33),(x+.015,y-.34),(x+.015,y+.22),(x-.018,y+.23)],self.exposed,dark=.20,material="metal")
                self.line([(x,y-.30),(x-.15,y+.025)],"secondary_accent",width=1.8)
                self.line([(x,y-.30),(x+.16,y-.07)],"secondary_accent",width=1.8)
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
            shape([(-.083,.49),(-.003,.49),(-.012,.78),(-.072,.78)],coat,dark=.57,material="cloth")
            shape([(.006,.49),(.081,.49),(.085,.78),(.026,.78)],coat,dark=.67,material="cloth")
            shape([(-.075,.76),(-.015,.76),(-.009,.815),(-.112,.815),(-.110,.79)],self.exposed,dark=.72,material="metal")
            shape([(.026,.76),(.084,.76),(.113,.801),(.109,.817),(.025,.815)],self.exposed,dark=.72,material="metal")
            # Coat torso and softly separated arm planes. Facets describe the
            # light rather than using the circle-and-trapezoid icon convention.
            shape([(-.048,.165),(.046,.165),(.096,.206),(.081,.365),(.104,.541),
                   (.023,.568),(-.024,.562),(-.107,.538),(-.080,.353),(-.096,.207)],
                  coat,dark=.20,material="cloth")
            shape([(-.096,.207),(-.141,.237),(-.164,.397),(-.102,.47),(-.071,.425),
                   (-.110,.365),(-.071,.265)],coat,dark=.34,material="cloth")
            shape([(.095,.207),(.142,.245),(.142,.419),(.071,.474),(.045,.427),
                   (.099,.379),(.067,.270)],coat,dark=.08,material="cloth")
            # Neck, jaw and a three-quarter head: one common material is lit
            # across distinct planes, maintaining exposed-silhouette contrast.
            shape([(-.025,.126),(.032,.126),(.030,.188),(-.029,.184)],self.exposed,dark=.31)
            head=[(-.052,.022),(-.034,-.008),(.024,-.012),(.054,.024),(.056,.065),
                  (.071,.082),(.055,.097),(.046,.136),(.006,.158),(-.036,.131),(-.053,.079)]
            shape(head,self.exposed,dark=.20)
            shape([(.024,-.012),(.054,.024),(.056,.065),(.071,.082),(.055,.097),
                   (.046,.136),(.006,.158),(.014,.065)],self.exposed,dark=.38)
            shape([(-.052,.026),(-.034,-.008),(.024,-.012),(.054,.024),(.041,.046),
                   (-.010,.025),(-.051,.061)],coat,dark=.68,material="cloth")
            shape([(-.048,.165),(-.010,.211),(-.036,.262),(-.067,.198)],"paper",dark=.13)
            shape([(.046,.165),(-.010,.211),(.016,.260),(.073,.200)],"paper",dark=.21)
            self.line([pt(-.01,.215),pt(-.003,.536)],"paper_ink",width=1.2,opacity=.50)
            self.line([pt(-.071,.322),pt(-.026,.326)],"paper",width=1.2,opacity=.25)
            # An original blank dispatch clipboard gives the central silhouette
            # a task and produces an occlusion edge against the coat.
            if scale==1:
                shape([(-.068,.362),(.073,.337),(.096,.523),(-.047,.551)],"paper",dark=.07)
                for dy in (.39,.42,.45,.48):
                    self.line([pt(-.043,dy),pt(.060,dy-.017)],"paper_ink",width=.8,opacity=.36)
                shape([(-.009,.346),(.030,.339),(.035,.372),(-.004,.378)],"secondary_accent",dark=.1,material="metal")
            shape([(-.102,.438),(-.083,.424),(-.051,.448),(-.058,.474),(-.087,.478)],self.exposed,dark=.27)
            shape([(.082,.440),(.066,.425),(.032,.448),(.040,.474),(.070,.478)],self.exposed,dark=.18)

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
        studio.image=material_plane(size,spec,variant+91)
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
    if not cutout:
        # Uneven exposure and fine mounting margin tie the miniature to a
        # tactile print rather than a flat vector rectangle.
        draw=ImageDraw.Draw(studio.image)
        inset=max(11,round(size[0]*.018))
        draw.rectangle((inset,inset,size[0]-inset-1,size[1]-inset-1),outline=studio.rgb("paper_ink",light=.65)+(120,),width=1)
        apply_card_edge(studio.image,spec,variant+91)
    studio.image.info.update(provenance="Original procedural fictional material illustration",
                             kind=kind,profile_sha256=profile["_runtime"]["sha256"])
    return studio.image
