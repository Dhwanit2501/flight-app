# Robinson R44 offline prototype

Source: https://github.com/FGMEMBERS/R44
Pinned revision: 68543ec649b419272b5cf9852dbfbf60b974ba40
License: upstream GNU GPL v2 COPYING retained as LICENSE.
Credits: Emmanuel Baranger (Helijah); Paju1986 cockpit/systems improvements.
Original README.txt retained. Exterior/rotor AC3D and assembly XML files
preserved under source/Models.

Build with Blender --background --python build_preview.py.
Uses original airframe, glazing, skids, main rotor hub and two blades,
tail rotor hub and two blades, with nested XML offsets and rotations.
Excludes removable-door alternative geometry, lights, interiors, pilots,
float/camera accessories and simulator rotor-blur/disc surfaces.
Rotors are static geometry, not animated spinning rotors. Neutral materials,
approved runtime lighting, no triangle decimation: 28,483 triangles.
36 yaw samples passed; average approximately 5.7 ms/frame in this environment.

Not installed. Suitable as an R44-specific model; NOT an exact replacement
for unrelated helicopters. Any broader use must carry an explicit R44 REF
label and avoid implying that larger turbine helicopters are Robinson R44s.
