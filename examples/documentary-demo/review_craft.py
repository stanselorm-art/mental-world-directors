"""Independent inspection of the Aster Relay shot list and paired reference art.

Each entry names the part to read, the action of the new composition and the
reason for the change. These decisions apply to the supplied story alone.
Changed assets or wording require another viewing before approving production.
"""
DOCUMENTARY = (
    ("parcel", "the tape crossing the front label", "Lift one shipment clear of the depot doors", "A shipment puts the company name on a real object immediately."),
    ("parcel", "the barcode facing the route", "Carry the labelled face onto the first leg", "Follow the same package closer so the second shot adds a destination."),
    ("clock", "the long hand against the rim", "Exchange the box for its deadline", "The relative scale of the watch explains the promise before another title appears."),
    ("ticket", "the punched edge of the receipt", "Put the undertaking on paper at the stall", "The shop sells a commitment as well as transport."),
    ("parcel_stack", "the upper box resting on two others", "Multiply that first order at the depot", "The mound gives fame a visible consequence."),
    ("clock", "the clock rim against the spread book", "Weigh the deadline against the business records", "Use the book to introduce the risk rather than simply repeating the watch."),
    ("market", "the striped awning", "Locate the original stall on the river route", "The map makes the date a change of place as well as time."),
    ("bicycle", "the staggered wheels of the three bicycles", "Send the riders out from the stall", "Keep enough of the spokes apart to see three distinct bicycles."),
    ("market", "the stall doors above the bicycles", "Return to the single point of departure", "Reversing the scale makes one market serve all three riders."),
    ("handshake", "the box balanced between sleeves", "Transfer responsibility with the consignment", "The small package between hands makes trust tangible."),
    ("clock", "the watch perimeter against a cycle wheel", "Set the clock against a wheel", "Matching circles set up the mistaken explanation of speed."),
    ("ledger", "the open fold above the route", "Replace the speed test with a shared record", "Show both the route and the book because an empty page cannot name the system alone."),
    ("people", "the customers in front of the striped awning", "Locate the recipients at their usual market", "The market background distinguishes the group from the dispatcher later."),
    ("handshake", "the underside of the transferred parcel", "Complete the delivery between two sleeves", "Returning to the same gesture now demonstrates who carries the goods."),
    ("clock", "the dial above the loading doors", "Bring the day back to the depot", "Evening is a routine check here, separate from the opening deadline."),
    ("checklist", "the small marks down the left column", "Move from a rider to the marks on the list", "Checkmarks supply a physical action without a second clock."),
    ("ledger", "the outer leaf nearest the shelving", "Compare the book with remaining stock", "The book needs the shelves in the same view to explain the comparison."),
    ("shelf", "three levels of boxes", "Turn the remaining inventory into the subject", "The checklist behind the shelf closes the daily count."),
    ("route", "the route branching from the depot", "Extend the network past the warehouse", "A wider network distinguishes this date from the founding date."),
    ("districts", "the repeating windows beyond the awning", "Expand from a stall to a district grid", "Windows and roofs make growth specific to a delivery area."),
    ("districts", "the four columns and three rows", "Expose the full count against the route", "The count must be readable independently of the numeral."),
    ("parcel_stack", "the high parcel above the grid", "Let the new orders obscure the district map", "The change from places to packages shows the consequence of expansion."),
    ("dashboard", "the housing around the reporting dial", "Replace the open ledger with a boxed meter", "Preserve the corners so the instrument reads differently from the pocket watch."),
    ("dashboard", "the single pointer above the stock", "Reduce the crowded operation to one indicator", "The parcel pile gives the repeated dial a new denominator."),
    ("stamp", "the lower edge of the stamp", "Certify the ticket before the paper separates", "The tear has a reason when the stamp and its target are both in view."),
    ("envelope", "the sealed flap beyond the torn edge", "Reveal the refund record beneath the receipt", "The rip uncovers a liability that the earlier figure omitted."),
    ("ledger", "the second leaf beside the envelope", "Open the other side of the accounts", "Keep the seal visible so this ledger means refunds."),
    ("rain", "the cloud undersides above the span", "Spread the storm along the river", "The bridge needs a weather cause before the obstruction."),
    ("bridge", "the crossed barricade on the deck", "Block the span beneath the clouds", "The barrier belongs to the deck and identifies the closed road."),
    ("bridge", "the obstructed approach next to the backlog", "Hold up the parcels at the crossing", "Packages replace rain as the immediate consequence of closure."),
    ("dashboard", "the boxed dial over the failed span", "Contrast the stable readout with the closure", "Keep the crossing visible to make the misleading signal legible."),
    ("ticket", "the tick on the perforated receipt", "Separate successful completion from the time shown", "The spoken status needs the ticket and watch together."),
    ("clock", "the pointer above the waiting stock", "Measure the backlog against elapsed time", "The familiar watch now describes lateness."),
    ("stamp", "the stamp foot beside the boxed indicator", "Count the late delivery on the same meter", "This second stamp explains the error in the reporting rule."),
    ("people", "the central figure holding a sheet", "Isolate the dispatcher beside the book", "A full group would duplicate the customers and hide who discovered the discrepancy."),
    ("ledger", "the central seam between facing pages", "Lay the two records beside the crossing", "The two leaves show the comparison as one physical action."),
    ("districts", "the full bank of twelve blocks", "Bring the service area back over the open book", "The ledger links this count to the audit, distinct from the earlier expansion."),
    ("bridge", "the narrow suspended deck against the blocks", "Reduce twelve destinations to one point of failure", "The area must remain visible behind the bridge for this contrast to work."),
    ("parcel_stack", "the bottom box hiding the flap", "Cover the refund with the order volume", "Partial occlusion makes the cost of growth visible."),
    ("envelope", "the exposed seal beside the watch", "Bring the financial consequence back into view", "The deadline connects the refund to the original promise."),
    ("barrier", "the slats across the depot entrance", "Close the expansion route at the depot", "Place the stop at the company so it reads as a decision."),
    ("route", "the alternate branch above the river", "Trace the detour beyond the span", "Both branches must survive the crop to show a real alternative."),
    ("notice", "the mark on the posted sheet", "Publish the delay next to the watch", "Changing private records into a public notice explains the repair."),
    ("coins", "the three stacks above the envelope", "Return the money against the sealed claim", "Stacks imply payment without inventing a refund amount."),
    ("warehouse", "the depot doors beside the route", "Reopen the depot on a simpler network", "The same building links recovery to the first delivery."),
    ("clock", "the watch facing the bicycles", "Compare recovery with the earlier launch", "Returning to the paired circles deliberately recalls the speed question."),
    ("ledger", "the open leaves ahead of the boxed meter", "Put the underlying record ahead of the indicator", "Reverse the earlier dashboard hierarchy to show what was learned."),
    ("notice", "the warning centred on the page", "Surface a warning over the delivery area", "The system must disclose its problem to the people who depend on it."),
    ("envelope", "the message before it reaches the group", "Expose the warning before the customer reports it", "Connect the sealed letter to its recipients to resolve the complaint."),
    ("parcel", "the label below the route", "Return the opening shipment with its route visible", "The small resolved parcel leaves room for the conclusion and closes the first promise."),
)

VERTICAL = (
    (1,"the label entering the dispatch record","Register the box leaving the depot","Start on a physical shipment so the count has a subject."),
    (25,"the stamp base touching the waybill","Certify the late parcel","The punch turns the supposed failure into the recorded success."),
    (24,"the boxed dial above the pile","Reduce a pile of orders to a single reading","The gauge needs its rectangular surround to avoid reading as a watch."),
    (32,"the mark beside the clock","Accept the receipt despite the time","Arrival and lateness have separate evidence in this view."),
    (29,"the obstruction beneath the rain","Cut off the crossing in the storm","Keep the deck and both towers in the phone crop."),
    (22,"the top box over the district grid","Stack the resulting backlog","The queue explains why the closure matters."),
    (31,"the steady meter above the bridge","Leave the reporting dial unchanged","The mismatch between the blocked road and a healthy status carries the argument."),
    (35,"the central worker holding the record","Bring the dispatcher to the open ledger","The document identifies the worker's role better than a group portrait."),
    (37,"all twelve blocks on the spread","Count the service area against the records","Keep the complete grid visible before reducing it to one crossing."),
    (38,"one narrow deck beside the grid","Concentrate the network on a single span","Contrast the number of destinations with the lone bridge."),
    (42,"the route beyond the bridge","Trace the second path around the closure","The fork answers the bottleneck directly."),
    (44,"the piles of coins over the envelope","Return the overdue money","The envelope explains what the payment is for."),
    (50,"the moving parcel against its route","Restore the first parcel to a traceable route","The closing invitation now belongs to someone waiting for a package."),
)


def reviews(shots):
    """Bind reviewed references to shot IDs. Refuse other plans or swapped artwork."""
    short = len(shots)==len(VERTICAL)
    if len(shots) not in (len(VERTICAL),len(DOCUMENTARY)):
        raise ValueError("This plan needs a fresh review")
    result, seen = {}, {}
    for index, shot in enumerate(shots):
        if short:
            source, focus, action, why = VERTICAL[index]
        else:
            source = index+1
            _,focus,action,why = DOCUMENTARY[index]
        hero = DOCUMENTARY[source-1][0]
        sid = shot["id"]
        if sid!=f"S{index+1:02d}" or shot["source_shot"]!=source or shot["hero"]!=hero:
            raise ValueError(f"Changed reference at {sid}. Inspect again")
        context = shot["context"].replace("_"," ")
        entrance = f"Use the {context} as the spatial cue for {focus}."
        prior = seen.get(hero)
        result[sid] = {
            "repeat": f"Return from {prior} with a new reading of {focus}." if prior else f"First appearance of {focus}.",
            "shown": f"{action} on “{shot['cue_word']}”.",
            "entrance": entrance, "focus":focus, "cause":why,
            "opening": ("Opening promise" if shot["start_frame"]<300 else "Later consequence")+f" · {action}.",
            "story":f"“{shot['phrase']}” directs attention to {focus}.",
            "specificity":f"Read {focus} in {shot['reference']} against {shot['background_reference']}.",
            "edits":{"verb":action,"focus":focus,"entrance":entrance},"reason":why}
        seen[hero] = sid
    return result
