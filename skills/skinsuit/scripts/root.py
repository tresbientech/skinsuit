"""The folder of the skill: where the marker lists, the Digest and the scripts are."""

import pathlib
import sys

if getattr(sys, "frozen", False):
    # The executable is at <plugin root>/executables/<target>/skinsuit.
    SKILL = pathlib.Path(sys.executable).resolve().parents[2] / "skills" / "skinsuit"
else:
    SKILL = pathlib.Path(__file__).resolve().parents[1]

# The plugin root has the wiring file of each host.
PLUGIN = SKILL.parents[1]
