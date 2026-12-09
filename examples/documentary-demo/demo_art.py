"""Original procedural documentary props and deliberately varied depth tableaux.

No photograph, external artwork, system font or brand constant is used. The
illustrations are explicitly fictional material miniatures, assembled as
independent silhouettes in editorial depth tableaux. Every colour, material, font, motion and sound choice is profile-bound.
"""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

from PIL import Image, ImageColor


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills/direct-mental-world-motion/scripts"
sys.path.insert(0, str(SCRIPTS))
from look_profile import load_profile
from compositor.backgrounds import background_plane
from compositor.typography import render_type
from compositor.renderer import Renderer


# The fifty propositions are authored against the exact narration word windows.
# These are content and spatial choices; company-specific styling lives nowhere
# in this table. Repeat objects acquire a different relationship and action.
BLUEPRINTS = [
 ("ASTER RELAY", "parcel", "warehouse", "lower_third", "A single parcel emerges from the small company behind it."),
 ("EVERY PARCEL", "parcel", "route", "type", "A parcel moves toward a promised route, with its delivery label visible."),
 ("TOMORROW", "clock", "parcel", "type", "The clock becomes larger than the parcel: the deadline is the promise."),
 ("THE PROMISE", "ticket", "market", "type", "A delivery ticket bridges the marketplace and the customer-facing claim."),
 ("ONE PROMISE", "parcel_stack", "warehouse", "counter", "Many parcels surround the single promise that made the service known."),
 ("THE PROMISE OF TOMORROW", "clock", "ledger", "title_sting", "The clock and ledger frame the original film title and exact creator mark."),
 ("ORIGIN", "market", "route", "chapter_card", "The first chapter locates a small market within the route system."),
 ("THREE RIDERS", "bicycle", "market", "counter", "Three bicycle silhouettes connect the market to a measured rider count."),
 ("ONE MARKET", "market", "bicycle", "map_route", "A route diagram pairs the market facade with its rider group."),
 ("TRUST", "handshake", "ticket", "quote_card", "Two parcel-bearing hands meet across the shared ticket."),
 ("SPEED", "clock", "bicycle", "type", "A clock faces a bicycle wheel to question the obvious speed story."),
 ("SHARED ROUTE", "ledger", "route", "document_callout", "A route sheet lies over the network and becomes the system's shared record."),
 ("KNOWN CUSTOMERS", "people", "market", "type", "A customer group stands before the small marketplace, emphasising familiarity."),
 ("HAND TO HAND", "handshake", "parcel", "type", "A physical transfer places the parcel between two people."),
 ("EVENING", "clock", "warehouse", "type", "The clock and warehouse frontage mark the daily reconciliation."),
 ("CHECK", "checklist", "bicycle", "type", "A check mark lands on the riders' inventory rather than on a speed dial."),
 ("BOOK", "ledger", "shelf", "type", "The book opens toward the visible stock on the shelf."),
 ("DAILY CHECK", "shelf", "checklist", "newspaper_headline", "A shelf of remaining parcels sits above the daily-check headline, with a completed checklist beside it."),
 ("2018 / 2021", "route", "warehouse", "timeline_bar", "A horizontal date scale carries the route from its origin into expansion."),
 ("REACH", "districts", "market", "type", "District tiles fan out from the small original market."),
 ("TWELVE DISTRICTS", "districts", "route", "counter", "Twelve district blocks stand behind their explicit count."),
 ("EXPANSION", "parcel_stack", "districts", "data_chart", "An indexed coverage chart rises beside a growing stack of parcels."),
 ("EXPANSION", "dashboard", "ledger", "data_chart", "The same chart stays readable while a dashboard replaces the physical parcels."),
 ("ONE NUMBER", "dashboard", "parcel_stack", "counter", "A single performance dial dominates the deliveries behind it."),
 ("COMPLETED", "stamp", "ticket", "type", "A completion stamp lands across a delivery ticket."),
 ("REFUNDS", "envelope", "ledger", "type", "A refund envelope sits outside the main ledger's field of attention."),
 ("OTHER PAGE", "ledger", "envelope", "document_callout", "The second ledger leaf becomes the foreground, revealing a separated record."),
 ("NIGHT", "rain", "bridge", "type", "Rain diagonals cross the bridge in an isolated dark tableau."),
 ("CRISIS", "bridge", "rain", "chapter_card", "The crisis chapter turns on the physical crossing, with rain behind it."),
 ("BRIDGE CLOSED", "bridge", "parcel_stack", "map_route", "A blocked crossing interrupts the route while parcels gather at its edge."),
 ("GREEN", "dashboard", "bridge", "type", "The dashboard remains calm above a disrupted crossing."),
 ("GREEN", "ticket", "clock", "type", "A completion ticket stays in view while the clock exposes lateness."),
 ("LATE", "clock", "parcel_stack", "type", "The clock eclipses the waiting parcels to expose elapsed time."),
 ("STILL COUNTED", "stamp", "dashboard", "counter", "The same stamp continues to count late work as completed."),
 ("DISPATCHER", "people", "ledger", "lower_third", "A dispatcher silhouette stands between two records."),
 ("THE BOTTLENECK", "ledger", "bridge", "comparison_split", "Two sheets align twelve districts with one crossing."),
 ("TWELVE", "districts", "ledger", "type", "The district grid takes the whole field; the comparison sheet remains behind."),
 ("ONE CROSSING", "bridge", "districts", "map_route", "Many routes converge on the single bridge, making dependence visible."),
 ("HIDDEN", "parcel_stack", "envelope", "type", "A tall parcel stack conceals the small refund envelope at its base."),
 ("COST OF PROMISE", "envelope", "clock", "quote_card", "The envelope and clock flank the cost of the original promise."),
 ("REPAIR", "barrier", "warehouse", "chapter_card", "An expansion barrier closes while the repair chapter opens."),
 ("SECOND ROUTE", "route", "bridge", "map_route", "A second path bypasses the fragile crossing."),
 ("DELAYS PUBLISHED", "notice", "clock", "newspaper_headline", "A public notice places the delay where customers can see it."),
 ("REFUNDS PAID", "coins", "envelope", "counter", "Coins in front of the refund envelope accompany the cleared balance."),
 ("RECOVERY", "warehouse", "route", "type", "The warehouse returns as part of a smaller, more legible network."),
 ("SLOWER / STEADIER", "clock", "bicycle", "timeline_bar", "A slower clock and the returning bicycle move toward a steady end state."),
 ("USEFUL NUMBERS", "ledger", "dashboard", "quote_card", "The open book takes priority over the impressive dial."),
 ("REVEAL PROBLEMS", "notice", "districts", "document_callout", "A warning is surfaced directly against the system it explains."),
 ("EARLY", "envelope", "people", "type", "The signal reaches the customer before a parcel failure has to be reported."),
 ("MAKE PROBLEMS VISIBLE", "parcel", "route", "end_card", "The original mark closes a story in which the promise now rests on visible evidence."),
]


# Each row is a directed relationship, not a choice from a repeating layout
# cycle. Geometry is editorial content; the active look profile still owns all
# pigments, fonts, stock, light strength and motion response. The two entry
# vectors are (screen dx, screen dy, rotation delta, relative scale). They end
# at the declared poses and then hold: no perpetual independent prop drift.
# Geometry: hero x/y/width, copy x/y, context x/y/width, context/hero angle.
def staging(name, geometry, hero_entry, context_entry, action):
    return dict(name=name, geometry=geometry, hero_entry=hero_entry,
                context_entry=context_entry, action=action)


STAGING = [
    staging("dispatch-from-the-building", (1130,650,1000,510,330,910,655,1660,0,-2),
            (-62,38,0,.94), (0,0,0,1), "The parcel advances from the warehouse frontage into the viewer's field; the company remains its visible origin."),
    staging("parcel-joins-the-route", (560,520,1020,1320,320,1210,670,1710,-4,1),
            (-70,-30,-2,1), (36,0,0,1), "The parcel moves right and slightly down toward the route while the route shifts left into alignment."),
    staging("deadline-outweighs-the-parcel", (1100,645,1260,960,265,630,760,1000,6,0),
            (0,-28,0,.92), (0,26,0,.97), "The deadline grows in front of a smaller, recessed parcel; the circle dominates the promise."),
    staging("ticket-connects-claim-and-market", (1330,620,1050,560,295,690,680,1320,0,-5),
            (-56,-32,-6,1), (0,0,0,1), "The ticket rotates into the gap between the claim and its market, bridging the two reading masses."),
    staging("single-promise-many-obligations", (940,700,1450,510,320,1460,480,1040,-5,0),
            (0,32,0,.95), (-30,0,0,1), "The parcel stack expands across the lower field beneath one promise; the company withdraws to the upper corner."),
    staging("time-and-record-title-bracket", (1580,810,1320,960,560,350,310,1440,-12,6),
            (20,30,3,1), (-20,-20,-3,1), "The clock and open record ease inward from opposite corners to bracket the title and leave its centre clear."),
    staging("market-at-the-route-origin", (1230,760,1530,960,560,420,340,1350,-12,0),
            (0,34,0,.97), (30,-10,0,1), "The market takes the lower-right terminus of the route as the origin chapter opens."),
    staging("riders-depart-the-stalls", (1090,600,1400,510,330,780,580,1220,0,0),
            (-86,0,0,1), (0,0,0,1), "Three riders move laterally away from the market facade, with the count clear above their departure."),
    staging("one-market-collects-the-riders", (1100,620,1430,510,300,440,820,1100,-4,2),
            (0,-22,0,.97), (72,-8,0,1), "The market settles as the destination while the rider group shifts left into a clear position below the route diagram."),
    staging("receipt-beneath-the-exchange", (960,710,1540,500,280,1080,820,750,9,0),
            (-20,0,-2,1), (0,-22,0,.97), "The hands span the frame while the receipt aligns beneath their parcel, grounding trust in a recorded exchange."),
    staging("speed-is-the-wrong-measure", (1320,420,1150,650,790,580,600,1320,0,-4),
            (0,20,4,1), (-32,0,0,1), "The clock lifts away from the bicycles, separating the apparent speed explanation from the people doing the work."),
    staging("network-fits-the-record", (1150,670,1400,510,295,620,730,1370,-7,0),
            (-32,0,3,1), (46,-18,0,.98), "The open record slides right and levels above the network while the route shifts left beneath it, making the route accountable on paper."),
    staging("customers-front-their-market", (1190,665,1260,555,310,720,760,1260,-2,0),
            (0,34,0,.96), (0,0,0,1), "The customer group advances in front of its small market, making familiar people the focal mass."),
    staging("parcel-at-the-transfer-point", (800,710,1650,610,240,1250,790,790,12,-6),
            (38,-10,4,1), (-36,-22,-3,1), "The large exchange moves left and slightly down into the foreground while the contextual parcel shifts right toward the receiving side."),
    staging("clock-above-evening-inventory", (1330,465,1000,555,305,890,795,1760,0,0),
            (0,-26,0,.96), (0,26,0,1), "The clock lowers into place above the rising warehouse frontage, keeping the deadline distinct from the stored goods."),
    staging("checksheet-faces-the-riders", (660,540,1150,1320,295,1290,795,1320,-2,-4),
            (36,0,4,1), (-36,0,0,1), "The check sheet settles left and the rider group settles right, keeping the check paired with the people responsible."),
    staging("book-reconciles-the-shelf", (1260,645,1280,555,290,570,660,1300,0,0),
            (-30,-18,0,1), (0,0,0,1), "The book advances alongside a level shelf; page rows and parcel rows can be compared across the frame."),
    staging("inventory-answers-the-check", (1100,475,1430,560,795,430,575,1020,-9,0),
            (0,28,0,1), (26,0,3,1), "The inventory shelf rises above the headline while the completed check sheet remains at its left edge."),
    staging("route-expands-from-the-company", (1080,710,1700,570,300,1430,460,1020,4,0),
            (-48,18,0,.96), (0,0,0,1), "The route extends across the lower field from the warehouse, under the two dates that bound expansion."),
    staging("districts-overtake-the-original-market", (1190,560,1510,600,795,450,780,860,-5,0),
            (-36,-26,0,.95), (0,22,0,.96), "The district grid enlarges beside the smaller original market, making the change in reach visible through relative scale."),
    staging("twelve-at-the-network-terminus", (620,650,1260,1330,320,1220,790,1540,0,0),
            (-32,0,0,1), (38,-14,0,1), "The twelve district blocks and their count occupy opposite ends of the route, linking the quantity to the network."),
    staging("orders-under-the-coverage-chart", (1390,720,1150,560,330,850,760,1610,-6,0),
            (0,32,0,.95), (-26,0,0,1), "Orders stack beneath the fixed coverage chart as district blocks fill the lower backdrop."),
    staging("reporting-replaces-the-physical-orders", (1330,600,1250,560,330,730,820,1400,8,-3),
            (-32,-18,3,1), (0,24,0,1), "A reporting dial takes the parcel stack's place while the exact coverage chart stays fixed and the ledger opens below."),
    staging("one-number-occludes-the-orders", (690,620,1320,1330,320,1280,780,1100,5,0),
            (26,0,0,.96), (0,28,0,.98), "The single dial enlarges in front of the orders, establishing what the dashboard makes prominent."),
    staging("stamp-over-the-completion-ticket", (1060,690,1200,960,265,930,750,1530,-8,0),
            (0,-44,0,1), (0,0,0,1), "The stamp descends across the ticket; the completion claim holds above the aligned record."),
    staging("refund-beyond-the-book-margin", (1430,620,950,555,290,720,665,1410,0,5),
            (44,0,5,1), (-18,0,0,1), "The refund envelope eases left into a position beyond the ledger's right margin, keeping it outside the main measure."),
    staging("other-leaf-becomes-the-evidence", (1040,625,1460,550,300,400,790,890,-8,0),
            (-46,0,0,1), (-18,18,0,.97), "The open book crosses into the foreground while the refund envelope becomes a separate, smaller reference at the left."),
    staging("weather-envelops-the-crossing", (1110,435,1660,960,850,1000,760,1710,0,0),
            (36,30,0,1), (0,0,0,1), "Rain spans the entire crossing; the bridge remains low and the weather becomes the enclosing condition."),
    staging("crossing-under-the-crisis-title", (1420,770,1370,960,560,570,350,1550,-5,0),
            (-20,18,0,1), (20,12,0,1), "The crossing and rain bracket the crisis title from opposing corners, preserving the threatened route."),
    staging("parcels-queue-before-the-closed-span", (1370,590,1250,540,310,410,760,950,0,0),
            (0,0,0,1), (50,-12,0,1), "The crossing stays fixed while the parcels shift left into a clearly separated queue before its closed end."),
    staging("dashboard-detached-from-the-bridge", (1370,470,1210,565,785,620,670,1470,-3,0),
            (0,-20,0,1), (0,24,0,.98), "The calm dashboard moves slightly down as the damaged bridge rises beneath it, keeping the report detached from the physical failure."),
    staging("ticket-masks-the-late-clock", (750,635,1370,1300,295,1200,620,1310,0,-6),
            (42,0,5,1), (-30,0,0,1), "The ticket and clock ease apart while the ticket remains in front, showing how the report can mask elapsed time."),
    staging("late-clock-over-waiting-goods", (1170,570,1430,570,290,550,780,1120,-3,0),
            (0,-20,0,.94), (0,20,0,1), "The clock grows into the dominant upper mass while waiting parcels settle beneath it."),
    staging("completion-stamp-survives-the-failure", (590,650,1170,1320,305,1270,720,1410,0,0),
            (0,-34,0,1), (24,0,0,1), "The stamp returns as an active foreground mark over the unchanged reporting system, despite the delay."),
    staging("dispatcher-between-the-records", (1010,635,1430,490,245,1040,800,1850,0,0),
            (0,30,0,.97), (0,0,0,1), "The dispatcher takes the centre above an open ledger, replacing the impersonal dial with responsibility."),
    staging("two-leaves-one-bottleneck", (1310,655,1280,540,320,500,710,1180,-4,4),
            (-40,0,-4,1), (34,-16,0,1), "The open book and single bridge face each other beneath the twelve-to-one comparison."),
    staging("districts-exceed-the-record", (1040,525,1690,960,865,1040,830,1600,0,0),
            (0,-22,0,.94), (0,16,0,1), "The district grid fills the upper field and outgrows the open record beneath it, exposing the scale mismatch."),
    staging("many-districts-one-narrow-span", (1450,580,1110,550,285,430,780,950,0,0),
            (-34,0,0,1), (44,-8,0,1), "The districts shift left and the single crossing right, separating the many destinations from the one span beneath the convergence diagram."),
    staging("growth-conceals-the-refund", (1130,640,1650,550,300,1260,820,650,-6,0),
            (-26,24,0,.95), (-20,-8,0,1), "The parcel stack advances across the small refund envelope at its foot, visibly hiding part of the cost."),
    staging("refund-and-deadline-balance-the-cost", (580,700,1110,1240,320,1400,780,1120,4,-3),
            (-24,0,3,1), (24,0,0,1), "The refund and deadline ease toward each other into two balanced masses under the cost statement."),
    staging("barrier-stops-the-building-front", (1220,800,1570,960,560,570,360,1370,-8,0),
            (0,-38,0,1), (0,0,0,1), "The barrier lowers across the warehouse approach as the repair chapter replaces expansion."),
    staging("second-path-bypasses-the-old-bridge", (1040,720,1760,545,300,1430,380,1050,-7,0),
            (-42,14,0,.96), (0,0,0,1), "The route stretches across the lower field below the old bridge, making an independent path visible."),
    staging("notice-publishes-the-delay", (1410,650,1210,560,300,600,730,1270,0,-3),
            (-30,-32,3,1), (0,18,0,1), "The notice moves down and right into public view in front of the clock, surfacing delay information that was previously obscured."),
    staging("coins-settle-the-refund", (1240,760,1180,540,310,1140,670,1330,-4,0),
            (0,-34,0,1), (0,0,0,1), "The coin stacks descend in front of the refund envelope while the balance resolves to zero owed."),
    staging("recovery-with-a-smaller-operation", (990,590,1450,960,850,1030,800,1710,0,0),
            (0,18,0,.97), (0,0,0,1), "A single warehouse settles above a clear route, replacing the crowded district grid with a smaller operation."),
    staging("riders-return-to-a-steady-clock", (1400,440,1110,570,790,570,560,1390,0,0),
            (0,0,-3,1), (-50,0,0,1), "The riders return along a level axis beneath a steady clock, with the slower-to-steadier scale held below."),
    staging("open-record-displaces-the-dial", (1400,690,1020,550,295,590,805,830,4,-2),
            (40,-16,2,1), (30,20,0,.96), "The open record eases left and down into a complete right-hand view while the reporting dial recedes to the lower left, leaving the useful evidence clear of the reading card."),
    staging("warning-in-front-of-the-system", (550,620,1120,1320,300,1250,730,1460,-2,4),
            (30,-22,-4,1), (0,0,0,1), "The warning moves left and down into a clear foreground reading plane beside the district system, exposing the problem."),
    staging("early-message-reaches-the-customer", (1340,635,1100,960,265,500,690,1000,0,0),
            (-48,-12,0,1), (20,0,0,1), "The message and customer group ease apart into a clear paired view, shifting the focal event from goods to an early signal."),
    staging("visible-promise-final-bracket", (1510,790,1100,960,560,390,330,1460,-10,2),
            (20,20,2,1), (-20,-10,0,1), "The original parcel and route ease inward from opposite corners to frame the final principle and exact brand mark."),
]


def prop(kind, profile, *, variant=0, size=(900, 620), cutout=False):
    """Build an original shaded material study using the active brand profile."""
    # The demo is also imported by filename in independent test environments.
    # Its small sibling module is an authored part of the same source bundle.
    from importlib.util import module_from_spec, spec_from_file_location
    module_name = "documentary_procedural_objects"
    if module_name not in sys.modules:
        spec = spec_from_file_location(module_name, Path(__file__).with_name("procedural_objects.py"))
        module = module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    return sys.modules[module_name].render_object(kind, profile, variant=variant,
                                                  size=size, cutout=cutout)


def recede_material(image, profile, depth):
    """Recede a physical surface into brand-coloured air without ghosting it.

    Depth is a neutral staging distance. The profile's base colour supplies
    the atmosphere and its light/shadow strength controls retained contrast.
    Preserve every alpha sample, including antialiased edges and cast shadows:
    a distant opaque face still occludes the object behind it.
    """
    if not 0 <= depth <= 1:
        raise ValueError("Material recession depth must be between zero and one")
    material = image.convert("RGBA")
    retained = 1 - depth * (1 - profile["component_skin"]["shadow_opacity"])
    air = Image.new("RGB", material.size, ImageColor.getrgb(profile["palette"]["base"]))
    result = Image.blend(air, material.convert("RGB"), retained).convert("RGBA")
    result.putalpha(material.getchannel("A"))
    return result


def component_content(index, blueprint, start, end):
    text, hero, context, component, meaning = blueprint
    value={"component":component,"size":[700,390],"font_size":70,"label_size":32,
           "start_frame":start,"end_frame":min(end,start+5),"text":text}
    if component == "lower_third":
        # The dispatcher sits above an open book. A compact upper-left label
        # leaves all three paper heads visible instead of masking the helper.
        value.update(size=[640,200] if index==34 else [700,240],font_size=77,subtitle="")
    elif component == "counter":
        number,label={4:(1,"PROMISE"),7:(3,"RIDERS"),20:(12,"DISTRICTS"),23:(100,"COMPLETED"),33:(100,"COMPLETED"),43:(0,"OWED")}[index]
        value.update({"from":number if index==43 else 0,"to":number,"label":label,"font_size":158,"end_frame":min(end,start+3)})
    elif component == "map_route":
        paths={8:"M 0 80 L 25 55 L 50 75 L 100 10",29:"M 0 50 L 35 50 L 49 50",37:"M 0 10 L 50 50 L 100 50 M 0 90 L 50 50",41:"M 0 50 L 25 50 L 45 10 L 75 10 L 100 50"}
        value.update(path=paths[index],title=text,font_size=56)
        if index == 29:
            # The closed-span diagram sits above, rather than on, the queue.
            value["size"] = [700,300]
        elif index == 37:
            # Keep the complete district group beside the river plane, with
            # a compact convergence diagram above the buildings' roofline.
            value["size"] = [650,270]
    elif component == "timeline_bar":
        value.update(min=0,max=1,events=[{"value":0,"label":"2018" if index==18 else "SLOWER"},{"value":1,"label":"2021" if index==18 else "STEADIER"}])
    elif component == "comparison_split":
        value.update(left={"label":"DISTRICTS","value":12},right={"label":"CROSSINGS","value":1},font_size=104,label_size=28)
    elif component == "data_chart":
        value.update(title="DISTRICTS",data=[{"label":"2018","value":1},{"label":"2021","value":12}],max=12,font_size=70)
    elif component == "quote_card" and index == 9:
        # One short word needs a compact card; a full-height card would hide
        # the exchanged parcel whose physical contact explains that word.
        value["size"] = [640,230]
    elif component == "newspaper_headline": value.update(masthead="",date="",font_size=76)
    elif component == "chapter_card": value.update(chapter_number={6:"01",28:"02",40:"03"}[index],chapter_label="",size=[1100,500],font_size=124)
    elif component == "title_sting": value.update(size=[1300,560],font_size=113,require_logo=True,end_frame=min(end,start+8))
    elif component == "end_card": value.update(size=[1200,500],font_size=105,require_logo=True,end_frame=min(end,start+4))
    return value


def text_backing(layer, profile, asset_root):
    """Protect bare copy with compact, opaque, profile-base reading surfaces.

    Exact font layout supplies one padded rectangle per text row. Keeping the
    original source-plane size and every transform makes the matte and glyphs
    project together through the shared camera, including disclosure handoffs.
    The stable surface covers the whole phrase while word cues remain unchanged.
    Component cards already provide their own paper and do not use this helper.
    """
    if layer.get("kind") != "text":
        raise ValueError("Only bare text needs this reading surface")
    raster = render_type(layer, frame=0, fps=24, asset_root=asset_root,
                         look_profile=profile)
    rows = {}
    for word in raster.info["words"]:
        left, top, right, bottom = word["box"]
        row = rows.setdefault((top, bottom), [left, top, right, bottom])
        row[0], row[2] = min(row[0], left), max(row[2], right)
    if not rows:
        raise ValueError("A reading surface requires visible copy")
    padding = max(3, math.ceil(raster.info["font_size"] * .12))
    width, height = raster.size
    geometry = ("role", "size", "x", "y", "z", "scale", "scale_x", "scale_y",
                "rotation", "opacity", "keyframes", "easing")
    backing = {key: deepcopy(layer[key]) for key in geometry if key in layer}
    backing.update(id=layer["id"] + "-backing", kind="shape", fill_role="base",
                   primitives=[{"shape": "rectangle", "fill_role": "base",
                                "box": [max(0, math.floor(left - padding)),
                                        max(0, math.floor(top - padding)),
                                        min(width - 1, math.ceil(right + padding)),
                                        min(height - 1, math.ceil(bottom + padding))]}
                               for left, top, right, bottom in rows.values()])
    return backing


# Shape relationships are authored against the actual neighboring propositions.
# They are content geometry, independent of the creator brand. Shared objects
# are preferred automatically; these entries cover every pair without one.
MATCHED_FORMS = {
    3: ("parcel", "ticket", "The parcel's front face stretches into its delivery ticket."),
    4: ("ticket", "parcel_stack", "The ticket becomes the parcel stack behind the promise."),
    5: ("parcel_stack", "ledger", "The stacked goods unfold into the record that accounts for them."),
    6: ("ledger", "market", "The ledger's ruled structure opens into the originating market."),
    9: ("market", "ticket", "The market transaction resolves into the customer's ticket."),
    10: ("handshake", "bicycle", "The paired transfer shapes become the two wheels of delivery."),
    11: ("clock", "ledger", "The time dial opens into the shared route record."),
    12: ("ledger", "market", "The shared record resolves into the familiar market it serves."),
    13: ("people", "handshake", "The customer group narrows into the hand-to-hand exchange."),
    14: ("parcel", "warehouse", "The individual parcel expands into the warehouse holding it."),
    15: ("clock", "checklist", "The day's time becomes its completed-check record."),
    16: ("checklist", "ledger", "The checked sheet opens into the accounting book."),
    18: ("shelf", "warehouse", "The inventory shelf expands into the growing warehouse."),
    19: ("warehouse", "districts", "One warehouse multiplies into district building blocks."),
    22: ("parcel_stack", "dashboard", "The physical stack becomes the reporting dashboard beneath the carried chart."),
    24: ("dashboard", "stamp", "The circular reporting dial becomes the completion stamp."),
    25: ("ticket", "envelope", "The delivery ticket folds into a refund envelope."),
    27: ("envelope", "bridge", "The envelope's diagonal flap opens into the crossing's raised structure."),
    31: ("dashboard", "ticket", "The reporting panel becomes the apparently completed ticket."),
    33: ("clock", "stamp", "The clock's round face becomes the stamp that still counts the delay."),
    34: ("stamp", "people", "The impersonal completion mark resolves into the dispatcher responsible for the records."),
    38: ("districts", "parcel_stack", "District building blocks compress into the parcels exposed to the crossing."),
    40: ("envelope", "barrier", "The cost-bearing envelope opens into the barrier that stops expansion."),
    41: ("warehouse", "bridge", "The warehouse structure extends into the crossing that the new route bypasses."),
    42: ("route", "notice", "The newly visible route becomes a public notice of its delays."),
    43: ("notice", "envelope", "The public notice folds into the refund envelope."),
    44: ("envelope", "warehouse", "The settled refund envelope expands into the repaired operation."),
    45: ("warehouse", "clock", "The repaired operation narrows to its slower, deliberate clock."),
    46: ("clock", "dashboard", "The physical clock becomes a reporting dial subordinate to the ledger."),
    47: ("ledger", "notice", "The open ledger folds into a visible warning sheet."),
    48: ("notice", "envelope", "The warning sheet folds into an early customer message."),
    49: ("envelope", "parcel", "The message envelope gains depth and returns to the original parcel."),
}


def paired_objects(index):
    """Two explicit one-to-one physical transfers; no unpaired ghost props."""
    a, b = BLUEPRINTS[index:index+2]
    left, right = dict(zip(("hero", "context"), a[1:3])), dict(zip(("hero", "context"), b[1:3]))
    common = set(left.values()) & set(right.values())
    if common:
        incoming = next(role for role, kind in right.items() if kind in common)
        outgoing = next(role for role, kind in left.items() if kind == right[incoming])
        reason = f"The same {right[incoming]} carries from {a[0]} into {b[0]}, changing its spatial role without disappearing."
    else:
        old, new, reason = MATCHED_FORMS[index+1]
        outgoing = next(role for role, kind in left.items() if kind == old)
        incoming = next(role for role, kind in right.items() if kind == new)
    pairs = [(outgoing, incoming, reason)]
    old = next(role for role in left if role != outgoing)
    new = next(role for role in right if role != incoming)
    pairs.append((old, new, f"The surrounding {left[old]} transforms into {right[new]} while the principal {left[outgoing]} to {right[incoming]} relationship remains in view."))
    return [{"outgoing_layer": old, "incoming_layer": new,
             "outgoing_object": left[old], "incoming_object": right[new],
             "mode": "same_object" if left[old] == right[new] else "silhouette_morph",
             "meaning": meaning} for old, new, meaning in pairs]


def continuous_variants():
    """Retain actual geometry/markings along each uninterrupted object run."""
    result = {(0, role): 0 for role in ("hero", "context")}
    for index in range(1, len(BLUEPRINTS)):
        for role in ("hero", "context"):
            shared = next((row for row in paired_objects(index-1)
                           if row["incoming_layer"] == role and row["mode"] == "same_object"), None)
            result[index, role] = result[index-1, shared["outgoing_layer"]] if shared else index
    return result


def author_transitions(scene, profile):
    """Use the profile's real motion interval, independent of copy reading time."""
    result = []
    requested = max(2, round(profile["motion"]["transition_seconds"]*24))
    for index, (before, after) in enumerate(zip(scene["shots"], scene["shots"][1:])):
        pairs = paired_objects(index)
        allowed = {"dissolve", "wipe"}
        if pairs[0]["mode"] == "same_object": allowed.add("foreground_match_cut")
        operation = next((value for value in profile["transition_preferences"] if value in allowed), "dissolve")
        duration = min(requested, min(before["end_frame"]-before["start_frame"],
                                     after["end_frame"]-after["start_frame"])-1)
        outgoing, incoming = duration//2, duration-duration//2
        if outgoing < 1: raise ValueError("An object transfer needs handles inside both adjacent shots")
        cut = after["start_frame"]
        result.append({"from": before["id"], "to": after["id"], "type": operation,
                       "start_frame": cut-outgoing, "cut_frame": cut, "end_frame": cut+incoming,
                       "direction": "right", "anchor_transfers": pairs,
                       "protected_layers": ["information-backing", "information", "disclosure-backing", "disclosure"],
                       "protected_surface_handoff": True,
                       "requested_duration_frames": requested,
                       "copy_handoff": "Complete protected copy switches at the authored cut. One painted-bounds surface grows and settles; blank material turns over before the cut while complete text rows and graphics retain their owned backing. The identical chart and disclosure carry continuously."})
        # A component card has no separate backing layer, so omit IDs that do
        # not occur on either side; never fabricate a protection declaration.
        names = {layer["id"] for shot in (before, after) for layer in shot["layers"]}
        result[-1]["protected_layers"] = [name for name in result[-1]["protected_layers"] if name in names]
    return result


def separate_transition_copy(scene):
    """Switch complete propositions at the cut, above the moving object world.

    The renderer isolates these planes from dissolve/wipe/morph masks. The
    quarter-frame profile-eased opacity edges lie between delivered shutter
    intervals. A world transfer therefore cannot shorten a reading hold or
    splice glyph fragments. Exact carried information has one unchanged clock.
    """
    shots = scene["shots"]
    contents = [next(layer for layer in shot["layers"] if layer["id"] == "information")
                for shot in shots]
    for shot in shots:
        if any(layer.get("keyframes") for layer in shot["layers"]
               if layer["id"] in {"information", "information-backing"}):
            raise ValueError("Copy handoff needs an explicitly reconciled information motion curve")
    group_start = 0
    for index, shot in enumerate(shots):
        if index + 1 < len(shots) and contents[index] == contents[index + 1]:
            continue
        incoming = scene["transitions"][group_start - 1] if group_start else None
        outgoing = scene["transitions"][index] if index + 1 < len(shots) else None
        curve = []
        if incoming:
            first = incoming["cut_frame"]
            curve.extend([{"frame": first - .75, "opacity": 0},
                          {"frame": first - .5, "opacity": 1}])
        if outgoing:
            first = outgoing["cut_frame"]
            curve.extend([{"frame": first - .75, "opacity": 1},
                          {"frame": first - .5, "opacity": 0}])
        if curve:
            for member in shots[group_start:index + 1]:
                for layer in member["layers"]:
                    if layer["id"] in {"information", "information-backing"}:
                        layer["keyframes"] = deepcopy(curve)
        group_start = index + 1


def build_scene(plan, profile_path, directory):
    profile=load_profile(profile_path); root=Path(directory).resolve(); root.mkdir(parents=True,exist_ok=True)
    assets=root/"props"; assets.mkdir(exist_ok=True)
    scene={"schema":"mental-world-compositor/1","width":1920,"height":1080,"fps":"24",
           "total_frames":plan["total_frames"],"seed":61027,"look_profile":str(Path(profile_path).resolve()),
           "style_mode":"documentary","motion_blur":{"subframes":3,"shutter":.5},"shots":[],"transitions":[]}
    records=[]; generated=[]; variants=continuous_variants()
    # A single continuous camera still protects carried copy and the material
    # field. Its intention follows story changes instead of oscillating on a
    # repeating 96-frame clock: approach, lateral discovery, evidence hold,
    # expansion, crisis stillness, then a measured retreat into recovery.
    camera_intentions = ((0,0,0,1), (5,8,-3,1.009), (6,8,-3,1.009),
                         (11,-10,3,1.005), (18,-10,3,1.005),
                         (24,12,-4,1.012), (28,12,-4,1.012),
                         (34,12,-4,1.012), (40,-8,4,1.004),
                         (46,0,0,1.007), (49,0,0,1.007))
    camera_points=[{"frame":plan["shots"][index]["start_frame"],
                    "x":x,"y":y,"zoom":zoom}
                   for index,x,y,zoom in camera_intentions]
    camera_points.append({"frame":plan["total_frames"],"x":0,"y":0,"zoom":1.007})
    global_camera={"focal_length":1200,"keyframes":camera_points}
    def placed(identifier,role,kind,size,x,y,z,**options):
        factor=1200/(1200+z)
        return {"id":identifier,"role":role,"kind":kind,"size":list(size),"z":z,
                "x":960+(x-960)/factor,"y":540+(y-540)/factor,"scale":1/factor,**options}
    def settle(layer, vector, start, settled, end):
        dx,dy,angle,relative_scale=vector
        factor=1200/(1200+layer["z"])
        pose={key:layer[key] for key in ("x","y","scale","rotation")}
        layer["keyframes"]=[{"frame":start, "x":pose["x"]+dx/factor,
                             "y":pose["y"]+dy/factor,
                             "rotation":pose["rotation"]+angle,
                             "scale":pose["scale"]*relative_scale},
                            {"frame":settled,**pose}, {"frame":end,**pose}]
    def save_prop(kind,index,which,cutout=False,depth=0):
        variant=variants[index,which]
        image=prop(kind,profile,variant=variant,size=(900,620),cutout=cutout)
        if depth:
            image=recede_material(image,profile,depth)
        path=assets/f"{index+1:02d}-{which}-{kind}.png";image.save(path,compress_level=3)
        generated.append({"path":str(path.relative_to(root)),"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                          "source":"original_procedural","kind":kind,"profile_sha256":profile["_runtime"]["sha256"],
                          "material_recession_depth":depth,"alpha_preserved":True,
                          "continuous_object_variant":variant})
        return str(path.relative_to(root))
    # One material field belongs to the whole film. It is deeper than the
    # contextual props and uses the same camera, seed, raster and placement in
    # every shot, so a dissolve or shared-object handoff cannot reseed it.
    backdrop_size=(2048,1152)
    backdrop_path=assets/"shared-background-material.png"
    backdrop_image=background_plane(backdrop_size,profile,scene["seed"])
    backdrop_image.save(backdrop_path,compress_level=3)
    backdrop=placed("material-background","background","image",backdrop_size,960,540,3600,
                    path=str(backdrop_path.relative_to(root)))
    backdrop_record={"path":str(backdrop_path.relative_to(root)),
                     "sha256":hashlib.sha256(backdrop_path.read_bytes()).hexdigest(),
                     **backdrop_image.info["background_material"]}
    for index,(shot,blueprint) in enumerate(zip(plan["shots"],BLUEPRINTS)):
        start,end=shot["start_frame"],shot["end_frame"]
        text,hero,context,component,meaning=blueprint
        direction=STAGING[index]
        layout=direction["name"]
        hx,hy,hero_width,cx,cy,bx,by,context_width,context_angle,hero_angle=direction["geometry"]
        # Independent silhouettes make actual negative space and occlusion, not
        # a repeated pair of mounted paper rectangles. Oversized distant models
        # supply a causal setting while the lit specimen occupies the midground.
        hero_path=save_prop(hero,index,"hero",cutout=True,
                            depth=.23 if component in {"title_sting","chapter_card","end_card"} else 0)
        context_path=save_prop(context,index,"context",cutout=True,depth=.65)
        background=placed("context","background","image",(context_width,round(context_width*620/900)),bx,by,1200,
                          path=context_path,rotation=context_angle,opacity=1,focus_blur=2.4)
        primary=placed("hero","midground","image",(hero_width,round(hero_width*620/900)),hx,hy,0,
                       path=hero_path,rotation=hero_angle,
                       effects={"shadow":{"blur":22,"offset":[14,22],"opacity":profile["component_skin"]["shadow_opacity"]}})
        entry=4 if end-start>=23 else 2
        settle(primary,direction["hero_entry"],start,start+entry,end)
        settle(background,direction["context_entry"],start,start+entry,end)
        if component=="type":
            # Keep exact headline glyphs inside the 5% delivery safe area
            # throughout the profile's camera easing and spatial overshoot.
            cx=max(cx,540)
            content=placed("information","foreground","text",(810,270),cx,cy,-480,text=text,font_role="display",color_role="ink",font_size=118 if len(text)<13 else 94,padding=8,vertical_align="middle")
        else:
            spec=component_content(index,blueprint,start,end)
            if component in {"title_sting","chapter_card","end_card"}:
                cx,cy=960,560
            else:
                # Foreground cards share the disclosure's projection and
                # camera. A neutral 135px top margin separates their material
                # edges throughout that shared motion, in either brand look.
                cy=max(cy,135+spec["size"][1]/2)
            content=placed("information","foreground","component",spec.pop("size"),cx,cy,-480,**spec)
        # Actual synthesis word cues animate selected exact headline tokens.
        visible=text.split(); timed=[]
        for token in visible:
            candidates=[w for w in plan["words"] if w["index"] in shot["word_indices"] and w["normalized_text"].lower()==token.lower().strip(".,:?!")]
            if not candidates: timed=[];break
            word=candidates[0];timed.append({"text":token,"start_frame":word["start_frame"],"end_frame":word["end_frame"]})
        if timed and all(w["end_frame"]>w["start_frame"] for w in timed) and all(a["end_frame"]<=b["start_frame"] for a,b in zip(timed,timed[1:])) and component in {"type","document_callout"}:
            content["words"]=timed
        else:
            timed=[]
        # Small finite atmospheric planes preserve depth without a full-frame
        # raster cost. The profile finishing stack separately supplies grain.
        atmosphere=placed("air","atmosphere","shape",(250,250),1680,230,-600,
                          shape="ellipse",fill_role="primary_accent",
                          fill=[255,255,255,22],focus_blur=45,opacity=.06)
        # Exact fictional-production label stays at a readable delivery size.
        disclosure=placed("disclosure","foreground","text",(700,55),500,100,-480,text="ASTER RELAY  /  FICTIONAL STORY",font_role="text",font_size=27,padding=3,tracking=1)
        camera=deepcopy(global_camera)
        if index==22:  # carry exact chart raster, position and reveal clock
            previous=scene["shots"][-1]
            carried=deepcopy(next(l for l in previous["layers"] if l["id"]=="information"))
            content=carried
        layers = [deepcopy(backdrop), background, primary]
        if content["kind"] == "text":
            layers.append(text_backing(content, profile, root))
        layers.extend([content, atmosphere, text_backing(disclosure, profile, root), disclosure])
        scene["shots"].append({"id":shot["id"],"start_frame":start,"end_frame":end,"camera":camera,
                               "layers":layers})
        records.append({"id":shot["id"],"headline":text,"component":component,"hero":hero,"context":context,
                        "composition":f"{layout}: hero at {hx},{hy}, width {hero_width}; information at {cx},{cy}; context at {bx},{by}, width {context_width}",
                        "meaning":meaning,"tableau":layout,"motif_group":hero,"subject_roles":[hero+" foreground proposition",context+" contextual evidence",component+" information mechanism"],
                        "authored_action":direction["action"],
                        "entry_vectors":{"hero":direction["hero_entry"],"context":direction["context_entry"]},
                        "settled_geometry":{"hero":{key:primary[key] for key in ("x","y","z","scale","rotation","size")},
                                            "context":{key:background[key] for key in ("x","y","z","scale","rotation","size")}},
                        "read_copy":text,"action_end_frame":start+entry,"timed_words":timed,
                        "layers":{"background":context+" locates the causal setting","midground":hero+" carries the physical story action","foreground":text+" exposes the editorial proposition"}})
    scene["transitions"] = author_transitions(scene,profile)
    # Read the actual rendered component copy, including numeric labels. Use
    # those words to budget visibility; a friendly headline is not a substitute
    # for what the information plane really prints.
    probe=Renderer(scene,root)
    from fractions import Fraction
    from plan_timing import ceil_frames
    for record,shot,bound in zip(records,scene["shots"],probe.scene["shots"]):
        content=next(layer for layer in bound["layers"] if layer["id"]=="information")
        probe.source(content,shot["end_frame"]-1)
        key=hashlib.sha256(json.dumps(content,sort_keys=True).encode("utf-8")).hexdigest()
        metadata=probe.source_metadata[key]["metadata"]
        copy=content["text"] if content["kind"]=="text" else " ".join(row["text"] for row in metadata.get("text_regions",[]))
        record["visible_copy"]=copy
        record["layers"]["foreground"] = copy + " exposes the editorial proposition" if copy else "Route geometry exposes the editorial proposition"
        record["minimum_read_frames"]=ceil_frames((Fraction(1,4)+Fraction(3,10)*len(copy.split()))*24) if copy else 0
        record["copy_reveal_frame"]=(content["end_frame"]-1 if content.get("component")=="counter" and content.get("from")!=content.get("to") else shot["start_frame"])
        record["actual_content_geometry"]={key:content[key] for key in ("x","y","z","scale","size")}
    # Protected copy occupies its original editorial shot interval. World
    # transfers use the brand duration; they no longer steal reading frames.
    for index,(shot,record) in enumerate(zip(scene["shots"],records)):
        record["copy_start_frame"]=max(shot["start_frame"],record["copy_reveal_frame"])
        record["copy_end_frame"]=shot["end_frame"]
        if index:
            record["action_end_frame"]=max(record["action_end_frame"],scene["transitions"][index-1]["end_frame"])
        if index not in (21,22) and record["copy_end_frame"]-record["copy_start_frame"] < record["minimum_read_frames"]:
            raise ValueError(f"{shot['id']}: actual copy needs a longer authored reading window")
    separate_transition_copy(scene)
    path=root/"scene.json";path.write_text(json.dumps(scene,indent=2)+'\n')
    manifest={"schema":"documentary-demo-procedural-assets/1","profile_sha256":profile["_runtime"]["sha256"],
              "artwork":"Original fictional shaded material illustrations; simulated prints, never historical photographs",
              "assets":generated,"backgrounds":[backdrop_record],
              "generator_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "generator_sources":{name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                   for name in ("demo_art.py","procedural_objects.py")}}
    manifest["generator_sources"]["compositor/backgrounds.py"]=hashlib.sha256(
        (SCRIPTS/"compositor/backgrounds.py").read_bytes()).hexdigest()
    (root/"procedural-assets.json").write_text(json.dumps(manifest,indent=2)+'\n')
    (root/"art-direction.json").write_text(json.dumps(records,indent=2)+'\n')
    Renderer(scene,root)  # Validate profile, exact dimensions, roles and assets now.
    return scene,records,manifest
