# Scratch integration fixtures

These compact `.sb3` archives contain only `project.json`; they deliberately
avoid costumes and sounds so they remain small and deterministic.

- `variables_lists.sb3` covers variable assignment and list mutation.
- `broadcasts.sb3` covers green-flag broadcasts and broadcast receivers.
- `clones.sb3` covers clone creation and clone-start hats.
- `unsupported.sb3` verifies reporting for a known no-op block and an unknown
  extension opcode.

The fixtures test extraction, analysis, parsing, generated-code compilation,
and compatibility-report output. The larger `tests/minimal.sb3` fixture remains
the end-to-end runtime and asset-conversion project.
