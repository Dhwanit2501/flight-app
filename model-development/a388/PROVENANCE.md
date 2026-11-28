# A380-800 offline prototype

Source: https://github.com/FGMEMBERS/A380
Pinned revision: 715e972134a2a708115419d2d301b14e8323922a
License: GPL v2, upstream COPYING preserved as LICENSE.
Authors credited upstream: Ampere.K, I.Cunningham, F.Dalvi, S.Hamilton, et al.
Full author field retained in source/A380-set.xml.

Assembly imports the fuselage, wings, horizontal stabilizer, four pylons,
engine cores and cowlings using nested XML offsets and pitch rotations.
Static AC3D and triangular 3DS geometry; no triangle decimation. Final mesh
has 13,489 triangles. Bounds are approximately 73.0 m long by 79.8 m wide.
Landing gear, flight-deck interiors, lights and effects are excluded.
Neutral materials replace livery textures. 232 cabin-window patches are
clipped onto original fuselage UV triangles, traced from the four window
bands in the included House/A380.png. Airline branding is omitted.
Optional upstream windshield.3ds was depth-occluded by the newer fuselage.
Its vertices are now fitted to the nearest fuselage skin and offset 0.025 m
outward, retaining the original pane topology. Cockpit glazing remains small
at native panel resolution; physical-display validation is still needed. Imported 3DS coordinates
use static stored vertices; animation/keyframe tracks are not evaluated.

Used original source files are bundled under source/ with original paths;
used-sources.txt enumerates geometry and XML assembly files. Run Blender
--background --python build_preview.py to reproduce from bundled files.
Renderer for review: approved balanced camera-space lighting, 400x160 viewport.
No runtime selection mapping or installed assets modified.
