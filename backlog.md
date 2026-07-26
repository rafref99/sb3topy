# Project backlog

This is the forward-looking roadmap for sb3topy. Completed work belongs in
release notes and Git history rather than this file.

## Compatibility

- [ ] Build a compact `.sb3` conformance corpus covering every standard block
  family, with expected generated code, runtime state, and rendered snapshots.
- [ ] Render Scratch-style speech and thought bubbles on the stage.
- [ ] Replace blocking console input for `ask and wait` with an in-stage prompt.
- [ ] Implement draggable sprites and microphone/loudness input.
- [ ] Improve event ordering, script restart, broadcast, and warp semantics with
  a deterministic cooperative scheduler.
- [ ] Expand extension support, starting with Music and Text to Speech.

## Conversion reliability

- [ ] Write conversions to a staging directory and replace the destination only
  after every required phase succeeds.
- [ ] Add strict mode so unsupported blocks or missing assets can fail a
  conversion instead of producing warnings.
- [ ] Record the converter/runtime version and effective configuration in the
  generated compatibility report.
- [ ] Add network timeouts and limits for downloads, ZIP expansion, asset sizes,
  and project JSON complexity.

## Architecture and performance

- [ ] Introduce a typed intermediate representation between Scratch JSON and
  generated Python instead of relying on formatted source strings.
- [ ] Replace remaining process-wide parser and runtime state with explicit
  per-conversion and per-runtime objects.
- [ ] Benchmark large projects and optimize pixel color sensing, costume
  transforms, monitor rendering, and generated-code startup.
- [ ] Split the largest parser, runtime, and GUI modules along stable component
  boundaries.

## Distribution and usability

- [ ] Validate and support additional Python versions where dependencies allow.
- [ ] Test Windows, macOS, and Linux in continuous integration.
- [ ] Publish signed wheel and source distributions from tagged releases.
- [ ] Add CLI options for direct Scratch URLs, strict conversion, verbosity, and
  version information.
- [ ] Improve GUI progress reporting, cancellation, and presentation of
  compatibility warnings.
