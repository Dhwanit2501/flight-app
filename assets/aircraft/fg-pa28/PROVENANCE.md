# PA-28-161 Warrior II offline reference prototype

Source: https://github.com/FGMEMBERS/PA28-Warrior
Pinned revision: 45da73306a386fe992aa19699543fecf0d58f5c2
License: GPL v2; upstream LICENSE, README.md and THANKS.md preserved.
Model authors and contributors: see bundled THANKS.md and README.md.
Original Models/PA28-161.ac and assembly XML preserved under source/.

Build: Blender --background --python build_preview.py
Uses existing AC3D parser and material classifier; converts Y-up to Z-up,
reverses winding for axis swap and retains smooth vertex normals. Exterior
objects are selected explicitly. Includes fixed landing gear (correct for
this aircraft), static propeller, native glazing, wings and control surfaces.
Excludes interior, instrument panels, propeller blur/disc, lights and effects.
No triangle decimation: 39,572 triangles in LPM1 output.

Proposed for P28A as PA28-161 REF, not an exact claim for every PA-28 variant.
Not intended to replace unrelated high-wing or twin-engine light aircraft.
No runtime mappings, installed meshes or running service modified.
Review uses installed renderer, same pose and zoom as current prop fallback.
36 yaw samples rendered successfully, average about 8.5 ms/frame in this
agent environment; physical-device interaction has not yet been validated.
