# Examples catalog validation

On 27 December 2026 all ten catalog projects converted, started in Pygame, handled the automated run and exited cleanly. The combined conversion time fell from 290.3 to 52.1 seconds (5.58× faster, 82.1% less time). All 3,260 output PNGs matched the baseline byte for byte.

## Results by Scratch project

Times are seconds. The last column lists block limitations reported by the updated converter. A dash means no block limitation was reported.

| Scratch ID | Catalog entry | Before | After | Speedup | Fallback costumes | Reported limitations |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| [795279016](https://scratch.mit.edu/projects/795279016/) | Car Anatomy² Crashboξ 1.7a | 23.93 | 6.28 | 3.81× | 2 | `looks_say` |
| [835863685](https://scratch.mit.edu/projects/835863685/) | ☁ Dark Orbit Cloud V3 [Server 1] | 69.72 | 9.82 | 7.10× | 2 | `looks_sayforsecs`, `sensing_askandwait` |
| [780810911](https://scratch.mit.edu/projects/780810911/) | Car Anatomy² Mini Cooper Special Edition | 8.36 | 1.78 | 4.69× | 1 | `looks_say` |
| [748192230](https://scratch.mit.edu/projects/748192230/) | Singing Cockatiel | 4.30 | 1.14 | 3.79× | 0 | — |
| [639271493](https://scratch.mit.edu/projects/639271493/) | Galactic Arena | 33.02 | 17.14 | 1.93× | 2 | `sensing_askandwait` |
| [678723107](https://scratch.mit.edu/projects/678723107/) | Tank Tracks Sim | 4.04 | 1.67 | 2.42× | 2 | — |
| [673834234](https://scratch.mit.edu/projects/673834234/) | Tripod Simulation | 88.60 | 4.06 | 21.82× | 1 | `matrix` |
| [644028842](https://scratch.mit.edu/projects/644028842/) | Car Anatomy² Car Editor | 33.01 | 6.41 | 5.15× | 5 | `looks_sayforsecs`, `sensing_askandwait` |
| [671004719](https://scratch.mit.edu/projects/671004719/) | Trappist System Sim | 15.08 | 2.21 | 6.83× | 0 | — |
| [642145359](https://scratch.mit.edu/projects/642145359/) | Giga Iguana | 10.26 | 1.55 | 6.62× | 0 | — |
| **Total** | **10 projects** | **290.32** | **52.06** | **5.58×** | **15** | |

The Scratch IDs are the stable identifiers. The editor exported Crashboξ 1.7b for the 1.7a listing, Galactic Arena 1.2 for Galactic Arena, and ☁ DarkOrbit Cloud V3 for the Server 1 listing.

## How to interpret the results

- The baseline was Git revision `dd08e59`. Each version converted the same local Scratch exports on macOS with Python 3.12.10 and Pygame 2.6.1. Each project used a fresh output directory and a separate process. The timings include interpreter startup and asset conversion. Download time and runtime execution are excluded. This is one paired run, so individual times can vary.
- The paired runs rendered 41 frames per project. A longer run with `tools/check_examples.py` requested 120 frames, sent Space down and up, clicked the mouse and posted a quit event. All ten rendered 121 frames including the shutdown frame. This tests startup, event processing and clean exit with dummy SDL video and audio. It does not measure interactive frame rate or establish full gameplay, sound or cloud behavior.
- The converter reported zero missing costumes and zero missing sounds. Fifteen SVGs across the ten projects used transparent placeholders. Six matched known blank assets and nine had undefined dimensions. The PNG comparison includes these placeholders.
- Speech bubbles remain unsupported. The ask block uses console input, and two `matrix` blocks in Tripod Simulation have no mapping.
- Direct access to Scratch's API was unavailable to Python during validation. Files were exported from the Scratch editor. The browser test used Tcl variables and simulated HTTP responses with those real project and asset bytes. Selection, separate output folders, conversion and custom URL handling were exercised. The native Tk window and live API connection remain unverified.

See the [catalog test instructions](../README.md#test-the-examples-catalog) to repeat the headless check with local exports.
