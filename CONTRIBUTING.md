# Contributing

Issues and suggestions are welcome. For pull requests:

- **Change source files only:** `tools/*.py`, `tools/*.ps1`, `firmware/main.c`, `firmware/wokwi/*`, `lib/*` or the docs.
- **Don't include generated files.** The maintainer rebuilds these with `tools/build_all.ps1`, and pull requests
  that change them won't be merged:
  - `PCB-Badge.kicad_sch`, `PCB-Badge.kicad_pcb`
  - `firmware/badge.hex`
  - anything in `fab/`, `media/` or `renders/`
  - `tools/_vendor/`
- Keep each pull request small and explain what it changes and why.
- The maintainer may re-implement a change rather than merge it directly.
