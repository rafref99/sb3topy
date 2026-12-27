# sb3topy

[![Tests](https://github.com/rafref99/sb3topy/actions/workflows/tests.yml/badge.svg)](https://github.com/rafref99/sb3topy/actions/workflows/tests.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg)](https://www.python.org/downloads/)
[![License: BSD 3-Clause](https://img.shields.io/badge/License-BSD%203--Clause-blue.svg)](LICENSE)

![sb3topy preview](preview.png)

Convert [Scratch 3](https://scratch.mit.edu/) projects into readable Python projects backed by a bundled Pygame runtime.

sb3topy extracts a local `.sb3` file, an exported ZIP, an already-extracted project directory, or a project downloaded from Scratch; converts its assets; translates supported blocks into Python; and creates a runnable project directory for Python 3.12.

> [!IMPORTANT]
> sb3topy is beta software. Scratch compatibility is broad but incomplete, and projects that depend on unsupported extensions or exact Scratch scheduling may behave differently. Conversion produces executable Python, so only convert and run projects you trust.

## Highlights

- Graphical interface for local projects, Scratch URLs, and curated examples
- Command-line conversion for automation and development workflows
- Generated `project.py` plus a local copy of the runtime engine
- Concurrent asset downloads and conversion
- SVG-to-PNG conversion through CairoSVG or a configurable external command
- Pygame rendering, audio, pen, input, clones, broadcasts, and monitors
- Configurable runtime timing, display, limits, optimizations, and debugging
- Regression coverage for conversion, generated code, rendering, monitors, sanitization, and GUI helpers

## Requirements

- CPython 3.12 (the package currently declares `>=3.12,<3.13`)
- A platform supported by Python, Tk, and Pygame
- Internet access when downloading Scratch projects, examples, or thumbnails

Core dependencies are Pygame, Requests, and NumPy. The GUI and SVG converter are provided as optional dependency groups:

| Extra | Packages | Purpose |
| --- | --- | --- |
| `gui` | CustomTkinter, tkinterdnd2, Pillow | Desktop interface and drag-and-drop support |
| `svg` | CairoSVG | Recommended SVG costume conversion |
| `dev` | pytest | Test suite |

## Installation

Clone the repository and create a Python 3.12 virtual environment:

```bash
git clone https://github.com/rafref99/sb3topy.git
cd sb3topy
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[gui,svg]"
```

On Windows, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

For converter and runtime dependencies only, install `-e .`. For development, install all relevant extras:

```bash
python -m pip install -e ".[dev,gui,svg]"
```

Alternatively, `python -m pip install -r requirements.txt` installs the complete runtime, GUI, and CairoSVG dependency set without installing sb3topy as a package. The included macOS and Windows launchers add `src/` to `PYTHONPATH` for this workflow.

## Quick start

### Graphical interface

After an editable install, start the GUI with:

```bash
python -m sb3topy --gui
```

You can then:

1. Choose a local `.sb3`/`.zip` file, an extracted project directory, or a Scratch project URL.
2. Select an output directory.
3. Choose **Convert and Run**.

The Examples tab downloads converted examples to `~/sb3topy_examples/`, using a separate directory for each project. Existing examples can be launched again without downloading them.

The repository also includes double-click launchers:

- macOS: `run_gui_macos.command`
- Windows: `run_gui_windows.cmd`

Each launcher selects an available Python command, verifies that it is Python 3.12, checks the packages in `requirements.txt`, and offers to install anything missing.

### Command line

Convert a local project into a persistent output directory:

```bash
python -m sb3topy path/to/project.sb3 build/my-project
```

Convert and immediately run it:

```bash
python -m sb3topy -r path/to/project.sb3 build/my-project
```

An installed `sb3topy` command is also available:

```bash
sb3topy path/to/project.sb3 build/my-project
```

The local input may be an `.sb3` file, a compatible ZIP archive, or a directory containing `project.json` and its assets. Always provide an output path when you want to keep the generated project; omitting it uses a temporary directory.

```text
usage: sb3topy [-h] [-c [file]] [--gui] [-r] [PROJECT_PATH] [OUTPUT_PATH]

positional arguments:
  PROJECT_PATH  path to a Scratch project
  OUTPUT_PATH   generated project directory

options:
  -h, --help    show the help message
  -c [file]     load a JSON configuration file and disable GUI autoload
  --gui         start the graphical interface
  -r            run the generated project after conversion
```

Scratch URL downloads are available directly in the GUI. They can also be automated by setting `PROJECT_URL` and `OUTPUT_PATH` in a configuration file and running with `-c`.

## Generated project

A normal conversion produces:

```text
my-project/
├── assets/          # extracted and converted costumes and sounds
├── compatibility-report.json
│                    # unsupported/limited blocks and missing assets
├── engine/          # project-specific copy of the Pygame runtime
│   ├── config.py    # generated runtime settings
│   └── WARNING.txt
└── project.py       # generated Python code
```

Run the output later from its own directory:

```bash
cd build/my-project
python project.py
```

The converter replaces `engine/` by default so its code and generated configuration remain in sync. To preserve local engine changes, either set `OVERWRITE_ENGINE` to `false` or create `engine/DISABLE_OVERWRITE` before reconverting.

## Configuration

The GUI exposes the main converter and runtime settings. It can save them as JSON and optionally autoload `~/.sb3topy.json` on GUI startup.

The CLI accepts a configuration file with `-c`:

```json
{
  "CONVERT_COSTUMES": true,
  "SVG_SCALE": 2,
  "TARGET_FPS": 31,
  "TURBO_MODE": false,
  "OVERWRITE_ENGINE": true
}
```

```bash
python -m sb3topy -c settings.json project.sb3 build/project
```

Command-line project and output paths override values loaded from the file. Configuration covers asset verification and conversion, worker counts, parser optimizations, display and timing behavior, clone/list limits, logging, and generated-runtime debugging.

Three JSON settings control input limits. The defaults apply to local projects and downloads where relevant.

| Setting | Default | Scope |
| --- | --- | --- |
| `MAX_PROJECT_BYTES` | 67108864 (64 MiB) | Each decoded project or metadata JSON file |
| `MAX_ASSET_BYTES` | 268435456 (256 MiB) | Each newly extracted or downloaded asset |
| `DOWNLOAD_TIMEOUT` | 30 seconds | Connecting and waiting between reads from Scratch |

## Asset conversion

SVG costumes are converted through CairoSVG when available. If CairoSVG is not installed, sb3topy can use an external command such as Inkscape, configured in the GUI's Assets settings. Without either converter, the generated runtime falls back to Pygame's SVG loader, which may render at lower quality.

Pygame 2 can play MP3 assets directly, so sound conversion is disabled by default. Optional MP3-to-WAV conversion can be enabled with a configurable external command; the default configuration targets VLC on Windows.

## Compatibility and limitations

The current runtime supports a substantial part of Scratch's standard block set, including variables and lists, custom blocks, monitors, clones, pen, sound effects, and many event/sensing behaviors. Compatibility is not yet exact.

Known limitations include:

- speech and thought blocks do not yet render on-stage bubbles;
- microphone/loudness input and sprite drag mode are incomplete;
- `ask and wait` uses blocking console input;
- pixelate, mosaic, fisheye, and whirl effects are approximations and may look different from Scratch;
- Music, Video Sensing, and other extensions have limited or no support;
- event ordering, restart behavior, and warp timing can differ from Scratch in edge cases.

See the [supported block matrix](docs/supported_blocks.md) for details and the [project backlog](backlog.md) for planned improvements. Each generated project also includes `compatibility-report.json`, which lists unsupported and limited blocks found during conversion.

The report separates missing sounds and costumes from `fallback_costumes`. A fallback is a transparent placeholder, for example when an SVG has no dimensions. The runtime keeps recently transformed costumes in a shared cache, evicting old entries when it reaches 1,024 entries or 96 MiB of estimated surface storage.

## Development

Install the development dependencies and run the complete suite from the repository root:

```bash
python -m pip install -e ".[dev,gui,svg]"
python -m pytest -q
```

The test configuration automatically adds `src/` to Python's import path. CI runs the suite on Python 3.12 with dummy SDL video and audio drivers.

### Test the Examples catalog

Export trusted projects from Scratch and save each as `<project-id>.sb3` in one directory. Use the IDs in [examples.json](src/sb3topy/gui/examples.json) because titles can change. Run the following command from the repository root.

```bash
python tools/check_examples.py /path/to/exports --frames 120
```

The check converts each project in a temporary directory, inspects the compatibility report and runs the generated Python in a separate process with dummy video and audio. It sends a space key press, a mouse click and a quit event. Missing inputs or assets, conversion errors, runtime errors and timeouts fail the check. Reported block limitations and fallback costumes are shown separately. This check covers startup and shutdown. Test interactive behavior visually when changing game logic or rendering.

Repository structure:

```text
src/sb3topy/       converter, parser, configuration, packer, and GUI
src/engine/        runtime copied into generated projects
tests/             unit and headless integration tests
docs/              block compatibility and implementation notes
profile_converter.py
                    conversion profiling utility
```

For parser and runtime internals, see [docs/specmap.md](docs/specmap.md) and [docs/engine.md](docs/engine.md).

## Troubleshooting

### `No module named sb3topy`

Install the project with `python -m pip install -e ".[gui,svg]"`, or run a repository launcher that configures `PYTHONPATH`.

### The GUI cannot start

Confirm that the active interpreter is Python 3.12 and install the `gui` extra. Some Python distributions require Tk to be installed separately.

### SVG costumes fail to convert

Install the `svg` extra and any native Cairo libraries required by your platform, or configure Inkscape as the external SVG command. Conversion logs appear in the GUI Output tab.

### A generated project reports that Pygame is missing

Install Pygame into the same interpreter used to launch the generated `project.py`.

## Contributing

Bug reports and feature requests are welcome through the repository's issue templates. For compatibility bugs, include the Scratch project link or a minimal `.sb3`, the expected Scratch behavior, operating system, Python version, and Pygame version.

## License

sb3topy is distributed under the [BSD 3-Clause License](LICENSE).
