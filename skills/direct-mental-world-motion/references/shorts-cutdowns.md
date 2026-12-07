# Documentary shorts and a truthful long-form bridge

Make a short that answers one useful question on its own and gives an interested viewer a precise reason to watch the longer film. Preserve the original film's factual scope, brand identity and Documentary Grade craft requirements. A derivative is an authored version with its own measured timeline and composition; exporting a narrow crop of the master is not sufficient.

## 1. Select a complete argument

Identify a source passage containing a supported question, the evidence or mechanism that answers it, and a bounded payoff. Record its original script spans, source media intervals and claim IDs. Retain a qualification if removing it would change the meaning. Avoid extracting an accusation, numerical result or quotation whose explanation occurs outside the selected passage.

Choose one main proposition. A strong short can reveal a cause, resolve an apparent contradiction, demonstrate a process or explain one consequence. It does not need to compress every chapter of the long-form film. Prefer a complete small argument over a sequence of unexplained highlights.

| Passage | Job in the short | Evidence to retain |
| --- | --- | --- |
| Opening | State or show the specific consequence or question. | The supporting source/claim ID and the promise being made. |
| Development | Reveal the cause, comparison or test needed to understand it. | The relevant context, units, baseline, chronology and attribution. |
| Payoff | Give the answer and any limit that changes its interpretation. | The result or supported conclusion; disclose unresolved evidence. |
| Optional bridge | Name what additional question the longer film answers. | The real destination and the passage that supplies that extra value. |

If the user approved exact words only, prepare the cut using authorized complete phrases and preserve their order where chronology matters. Get approval for a proposed rewritten voiceover when the current authorization does not cover rewriting. Do not build a false statement by joining isolated words from separate sentences. Keep a source-to-derivative edit map even when the final wording is unchanged.

## 2. Resolve the hook before polishing the surface

Develop opening alternatives with different propositions, using the tests in [documentary-writing.md](documentary-writing.md). The viewer should be able to identify the question from the first image and spoken thought. Foreground text reinforces the main idea without replacing an essential spoken qualification.

Track the opening promise through the edit. Each intervening beat should add a cause, a piece of evidence, a consequence or a necessary contrast. Repeated pulses, gratuitous zooms and restated copy do not count as information. Do not manufacture surprise by withholding the baseline of a number or the date of an event.

Plan a meaningful visual or story change every 2–4 seconds, while preserving readability and deliberate performance pauses. A change can happen inside an existing shot. It does not authorize a new counted shot for a crop, a text swap or another camera view of the same design. Protect the Documentary Grade type hold of at least 0.25 seconds plus 0.3 seconds per visible word, or the longer project minimum.

## 3. Recompose for 9:16 with the same brand profile

Start from the approved `direction/look_profile.json`. Use its palette roles, fonts, texture choices, finishing amounts, motion personality, transition preferences and sound identity for every derivative component. The film subject does not become the creator/channel brand merely because its name is in the hook. Do not introduce a generic short-form palette, display face, spring entrance or sound pack.

Create a 1080×1920 layout and rebuild the spatial hierarchy. Keep a meaningful background, mechanism in the midground, and readable foreground hero, plus the required atmosphere. Reposition labels and sources around the new hero silhouette. A wide comparison may become a top/bottom comparison; a route map may need a new camera extent; a quote card may need different line breaks. Keep values, attribution and reading order unchanged.

Use the project's current platform safe-area overlay to position captions, labels, logos and the final call to action. If that overlay is unavailable, retain a conservative project-defined safe area and report that the current platform interface was not verified. Check the rendered native frame and a phone-size preview. An unclipped text box is not proof that its glyphs, source note or hero remain legible.

Retain exact supplied vector logos and licensed fonts. Preserve logo clear space and text contrast. Aspect-ratio layout metadata may change; the brand settings remain in the shared look profile. A change to that profile must invalidate or regenerate dependent short graphics, thumbnail and flyer outputs so they cannot silently drift apart.

## 4. Measure and rebuild the timeline

Prepare the actual authorized short narration master, either an edited excerpt with its source map or a new approved performance. Retain the full original narration separately. Document intentional performance pauses and any joins; do not pad silence to force a duration or shot count.

Measure the short master with `plan_timing.py` and apply the unchanged approved duration/BPM rule to that measured duration. Do not reuse the full film's shot total or substitute a fixed number of shots per second. A request for a shorter runtime must be satisfied through an authorized edit, not an unreported narration speed change.

Align the short's exact words using [timing-cli.md](timing-cli.md). Source-excerpt timestamps must be mapped onto the derivative clock and checked at every audio join. Remeasure after changing a performance or edit. Preserve approximate timing labels when accurate speech evidence is unavailable.

Build a derivative shot-design manifest and choreography ledger. Review every all-prior composition comparison and all adjacent handoffs under the existing uniqueness and continuity gates. A familiar brand object may recur in a new meaningful relationship; a repeated composition cannot inflate the computed count. Schedule stressed-word highlights and sounds from the actual derivative cues rather than copying full-film frame numbers.

## 5. Finish the sound and the ending

Use the same project BPM as the timing calculation and the sound character recorded in the look profile. Rebuild or edit the score so its changes support this short's argument. A music excerpt still needs a coherent entrance, ducking under speech, a supported reveal and an intentional tail. Reposition licensed/CC0/procedural SFX according to the actual camera, type and transition events.

Export voice, music, SFX and ambience stems from sample zero with equal sample counts. Rerun `mix_audio.py` and measure the encoded short: target −14 LUFS ±1 integrated and true peak at or below −1 dBTP. Do not assume an excerpt inherits the full film's integrated loudness. Listen for clipped consonants, abrupt room tone and pasted music tails; keep listening unverified when it was not performed.

A looping ending is optional. Use it only when returning to the opening preserves chronology and does not imply an event repeats in reality. Check the last-to-first image position, camera/hero state and audio seam. A normal held ending is appropriate when it better protects the payoff or reading time. Do not move or erase a factual qualification to make a loop cleaner.

## 6. Offer a specific bridge to the longer film

After the short's payoff, use one authorized invitation naming a real destination and a concrete extra it contains: a fuller explanation, source discussion, additional comparison or later consequence. Check that the destination exists and actually supplies that extra. A generic promise of a hidden answer does not replace a payoff inside the short.

Prepare a final-frame label, description or pinned-comment draft only for the surfaces the user requested. Include the actual approved title and verified destination link when available. If the destination is not yet published, record the intended film title and mark the link as unresolved in delivery notes; do not invent a URL or render a fake link into the artwork. Publishing, pinning or sending those drafts is a separate action requiring the user's authorization.

Present the bridge as an editorial navigation choice. Do not promise distribution, view counts, revenue, follower growth or a particular platform-ranking effect. If the topic has no relevant longer treatment, deliver a complete short without a forced bridge.

## 7. Review and deliver

Inspect at least one native-resolution frame per shot, every full boundary window, the opening promise, all information changes, source labels and the final payoff. Verify phone-size legibility, exact copy, profile-derived styling, logo clear space, word-highlight timing and the complete reading holds. Run the existing timing, choreography, shot-design, evidence and triage checks on the derivative's own files.

Retain an honest nine-category self-score rubric. Fix categories below 4 or state the exact limitation and corrective action; a project requiring every category to pass cannot be marked complete while a score is below 4 or unverified. Technical probes do not establish rhythm, performance or sound quality by themselves.

Deliver the vertical master, requested preview, aligned stems, derivative script, source-to-derivative edit map, claim/source references, look profile, scene/ledger files and review report. Preserve the long-form master and its evidence. Describe which output was actually rendered and inspected, and identify any unresolved destination, factual source, listening review or platform-overlay check.

## Attribution and scope

Hook/payoff, causal escalation and the idea of a concrete Shorts-to-long-form bridge are adapted in original wording from `vyralcontent/content-skills`, commit `349e495d97029a3e6303a7510e3f39c73f36d8fe`: `skills/viral-short-form/references/hooks.md`, `retention.md`, and `skills/viral-youtube-shorts/references/shorts-to-longform-funnel.md`. See the retained [MIT notice](../../../third_party/licenses/vyralcontent-content-skills-LICENSE.txt) and `SOURCE_NOTES.md`.

No upstream scripts, example copy, platform-performance statistics, monetization claims or publishing automation are included. Existing Documentary Grade requirements, the brand engine, the measured timing rule and the six transition meanings control production.
