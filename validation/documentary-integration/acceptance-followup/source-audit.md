# Fresh adoption and licence verification

**Completed:** 2026-12-08 11:10:48 UTC. **Result: passed.**
**Checkout:** `ef835317a3e65ee88c55944c544ddb236df2d65c` on `documentary-integration`.

All seven brief-listed Adopt repositories and the three already approved iArt source-pack relocations were reopened through the existing GitHub connection. Each current root licence matches its retained local notice byte for byte and the root-licence blob in the pinned source tree. All 31 recorded source paths are present at their declared revisions. No new dependency, service or asset was added.

## Current root licences and pinned sources

| Repository | Licence | Licence Git blob SHA-1 | Recorded source revision | Source files present |
| --- | --- | --- | --- | ---: |
| [kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) | MIT | `6d76d5f6cce41e74b6cebdbf013faddf3abb1afe` | `7d7c17b031631308c8a0aaefbd5b3e3211b62930` | 2 |
| [Barty-Bart/motion-graphics](https://github.com/Barty-Bart/motion-graphics) | MIT plus OFL/ISC component declarations | `5088d7b73eda8bdf7acdefe02a5d31e82bbfe495` | `3d83d987d658601d8a1269eb691622bdcd427335` | 2 |
| [CloudAI-X/threejs-skills](https://github.com/CloudAI-X/threejs-skills) | MIT | `a8252c8e6798c6867144edbfb5bbd8df80743d00` | `0e181866f095b5f06d005133876e926515390d95` | 3 |
| [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | Apache-2.0 | `ae06b37e1c5116ccfaa615ac25ec1aabf5658d8c` | `c328763ae0f2a1eac694273d1e92cd7d3062bbe6` | 6 |
| [iart-ai/motion-skills](https://github.com/iart-ai/motion-skills) | MIT | `a61b911146037f2ef312f67e9b45de6c99b7f870` | `e8ba1f4eb2bcca3d1639d7545b9cd2bcfe4a3c6f` | 5 |
| [iart-ai/kinetic-typography-skills](https://github.com/iart-ai/kinetic-typography-skills) | MIT | `a61b911146037f2ef312f67e9b45de6c99b7f870` | `2b79c81230c6647a344844f9ed53b6fa07f3f1f9` | 2 |
| [iart-ai/data-animation-skills](https://github.com/iart-ai/data-animation-skills) | MIT | `a61b911146037f2ef312f67e9b45de6c99b7f870` | `6570c0c4fbc9daa8d7ac1f1163a890352344206b` | 2 |
| [iart-ai/motion-design-skills](https://github.com/iart-ai/motion-design-skills) | MIT | `a61b911146037f2ef312f67e9b45de6c99b7f870` | `b85e50c4cef5ff17aa2187a10d49d2dae9226c74` | 3 |
| [openai/whisper](https://github.com/openai/whisper) | MIT | `d25552598bb9c5400612159ed4bab92ce12a5ce5` | `86098128c0b4f24f0e2aa2994de830614b474227` | 3 |
| [vyralcontent/content-skills](https://github.com/vyralcontent/content-skills) | MIT | `b65efd44b80ba60a24f78cfdec0bf90b827bdc53` | `349e495d97029a3e6303a7510e3f39c73f36d8fe` | 3 |

The [JSON companion](source-audit.json) records each request URL, retained notice path, SHA-256, byte count and source-file Git blob. Root licences were read on the current default branch; recorded source paths were verified at their pinned revisions.

## Approved source relocation

`SOURCE_NOTES.md` records that the umbrella iArt pack relocation was reported and the three officially linked repositories were authorized before adoption. The freshly fetched pinned umbrella README still links all three. Their separate MIT notices match current root licence bytes. This audit records existing authorization; it makes no new adoption decision.

## Local sound and font integrity

- **109 CC0 OGG files, 2,381,752 bytes:** every local SHA-256, Git blob, size, notice entry and permission record matches the inventory. Every blob also matches the freshly retrieved upstream pinned tree.
- The upstream manifest selects the same 103 bundled sounds plus six bundled kit sounds. Its restricted and nonbundled entries remain excluded.
- The retained sound notice is byte-identical to the freshly fetched upstream file: Git blob `a0088cdeddcb1b90bb65fb199cd308e752fdefd3`; SHA-256 `6706cb0639d1ea8c57708c3f3771bd3e9ed0fde6bc9b9152f609774493317ab7`.
- All four current catalogue fonts and their notices match their declared hashes: Yrsa Bold and Lato Regular/Bold are OFL-1.1; the explicitly supplied Open Sans Condensed Bold is Apache-2.0.
- Existing tests also verify the two earlier renamed font subsets and their frozen copies, all retained adoption notices, published font/sound notice associations and baked-voice notices.

## Fresh checks

| Existing check | Result |
| --- | ---: |
| `python -B -m unittest discover -s tests -p 'test_cc0_inventory.py' -v` | 3 passed; exit 0 |
| `python -B -m unittest discover -s tests -p 'test_vendored_notices.py' -v` | 7 passed; exit 0 |

**10 tests passed.** The JSON includes their complete output. No test was skipped.

## Prerequisite record and limits

The preserved earlier upgrade audit reports no missing section-level implementation across Sections 1–15. This pass read that audit; it did not newly obtain the original upgrade brief or assert that the original brief is tracked.

This verification covers the declared upstream grants, pinned availability and retained bytes. It does not independently establish each original sound provider's ownership, certify optional-tool execution, or convert technical checks into artistic acceptance. No new asset or code was copied from an upstream repository.

