"""Convert trusted local copies of the Examples catalog and run them headlessly."""

import argparse
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "src" / "sb3topy" / "gui" / "examples.json"


def exercise_runtime(frames):
    """Run in the generated directory, with no converter modules on sys.path."""
    sys.path.insert(0, os.getcwd())
    import pygame as pg
    import project
    from engine.runtime import Runtime

    errors = []

    class CollectErrors(logging.Handler):
        def emit(self, record):
            errors.append(record.getMessage())

    logging.basicConfig(level=logging.WARNING)
    logging.getLogger().addHandler(CollectErrors(logging.ERROR))
    draw = Runtime.draw
    count = 0

    def draw_frame(runtime):
        nonlocal count
        draw(runtime)
        count += 1
        if count in (5, 10):
            kind = pg.KEYDOWN if count == 5 else pg.KEYUP
            pg.event.post(pg.event.Event(kind, key=pg.K_SPACE, mod=0, unicode=" "))
        if count in (12, 16):
            kind = pg.MOUSEBUTTONDOWN if count == 12 else pg.MOUSEBUTTONUP
            pg.event.post(pg.event.Event(kind, button=1, pos=(240, 180)))
        if count == frames:
            pg.event.post(pg.event.Event(pg.QUIT))

    Runtime.draw = draw_frame
    project.engine.start_program(getattr(project, "setup_monitors", None))
    if count < frames or errors or pg.get_init():
        raise RuntimeError(f"Rendered {count} frames, runtime errors: {errors}")
    print(f"{count} frames, clean exit")


def run_example(source, output, frames):
    env = dict(
        os.environ,
        SDL_AUDIODRIVER="dummy",
        SDL_VIDEODRIVER="dummy",
        PYGAME_HIDE_SUPPORT_PROMPT="1",
        PYTHONPATH=str(ROOT / "src"),
    )
    start = time.perf_counter()
    subprocess.run(
        [sys.executable, "-m", "sb3topy", source, output],
        check=True,
        timeout=300,
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    elapsed = time.perf_counter() - start
    report = json.loads((output / "compatibility-report.json").read_text(encoding="utf-8"))
    assets = report["assets"]
    if assets["missing_costumes"] or assets["missing_sounds"]:
        raise ValueError(f"Missing assets: {assets}")
    env.pop("PYTHONPATH")
    result = subprocess.run(
        [sys.executable, Path(__file__).resolve(), "--runtime", "--frames", str(frames)],
        check=True,
        timeout=45 + frames / 10,
        cwd=output,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
    )
    limitations = [
        item["opcode"] for name in ("unsupported_blocks", "limited_blocks") for item in report[name]
    ]
    return (
        f"{elapsed:.2f}s conversion, {result.stdout.strip()}, "
        f"{len(assets.get('fallback_costumes', []))} fallback costumes, "
        f"limitations: {', '.join(limitations) or 'none'}"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?", help="Folder of <project-id>.sb3 files")
    parser.add_argument("--frames", type=int, default=60)
    parser.add_argument("--runtime", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.frames < 17:
        parser.error("Use at least 17 frames to process all input events.")
    if args.runtime:
        exercise_runtime(args.frames)
        return 0
    if not args.directory:
        parser.error("Supply a local directory containing trusted Scratch projects.")

    examples = json.loads(CATALOG.read_text(encoding="utf-8"))
    failures = 0
    for entry in examples:
        source = args.directory.absolute() / f"{entry['id']}.sb3"
        try:
            if not source.is_file():
                raise FileNotFoundError(source)
            with tempfile.TemporaryDirectory() as output:
                summary = run_example(source, Path(output), args.frames)
            print(f"PASS {entry['name']} — {summary}", flush=True)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            failures += 1
            print(f"FAIL {entry['name']} — {exc}", flush=True)
            if isinstance(exc, subprocess.CalledProcessError):
                print(exc.stdout, exc.stderr, file=sys.stderr)
    print(f"{len(examples) - failures}/{len(examples)} examples passed")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
