# Evidence before animation

Break the script and screen copy into testable claims. Trace a news item back to the experiment, regulator, maker, original recording or inspected artifact. Read the surrounding passage. Preserve qualifiers, units, sample, time horizon and location. Remove anything you cannot verify. A chart that teaches a mechanism with invented values needs a visible illustrative label. It cannot support a claim about measured performance.

Use a Markdown table in facts.md. Its header is `| id | claim | evidence | source | checked | scope | kind |` followed by a separator and one row per claim. Give each a stable ID. Paste the shortest exact primary excerpt needed for verification. Use ISO dates. Scope includes page or timecode for quotes and any limit on applicability. Use primary for stable claims. Refresh price, quote and repository on build day. A repository record includes stars, last push, licence and archived status. Use fiction only for declared stories and illustration only for explanatory data.

For local evidence keep the UTF-8 file inside the project. For HTTPS sources save a dated text extract, keyed by row ID under captures in shot_ledger.json. Record the public URL in the table. The tool checks literal inclusion, never source authority or the meaning of an excerpt. A reviewer must establish those before signing off. An unreachable price page means the price comes out.

In the ledger put IDs in each shot's claims list and the visible disclosure in honesty for constructed evidence. Inventory printed text in screen, title, labels, lower_third, caption or numbers. Map allowed_numbers tokens including percent signs to evidence IDs. Keep exclusions in blocked_numbers. Run `python scripts/facts_check.py PROJECT` on the build date. Reconcile proper names and spoken sentences against the list at each revision.

Research the everyday setting, failure case and exact parts while tracking evidence. Add reference links, creator, rights evidence and required crops to the image plan. Permission to cite a page does not confer rights to its photographs.
