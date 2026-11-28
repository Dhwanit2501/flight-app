# Boeing 747-400 prototype

Source: https://github.com/Gijsrooy/747-400
Pinned revision: 86cfa0a643489f63e1fac29ca3efcc149fea5ae7
License: GNU GPL version 2; upstream COPYING preserved as LICENSE.
Upstream author credits preserved in source/747-400-set.xml.

Included geometry: Models/747-400.ac plus four copies of
Models/GE_CF6-80C2B1F.ac at the offsets documented in Models/747-400.xml.
These original source files are preserved under source/.

Build uses existing read_ac parser, Blender smooth vertex normals, and LPM1
export without triangle decimation (14,708 triangles). AC3D Y-up is converted
to Z-up, winding reversed for the axis swap, and complete assembly centred.
Landing gear groups excluded for an in-flight prototype. Simulator animations,
cockpit interior submodels, effects and textures are not included.

NOT integrated into runtime model selection. Window revision: 15,775 triangles.
Cockpit glazing uses the original cockpit.windows geometry, with the authored
cockpit.xml offset (-25.60, 0, 2.65) in simulator coordinates. Only glazing is
imported from the cockpit; no instruments/interior.
197 cabin-window rectangles were extracted from the four window bands of BOE.png
and clipped against the original fuselage UV triangles. The resulting dark
surface patches follow the source placements, with a 0.015 m outward lateral
offset to prevent z-fighting. Texture, cockpit sources, and window-boxes.json
are preserved for reproducibility; airline logos and painted stripes omitted.
Cabin windows are subpixel at many panel angles; do not expect photographic
legibility. Approved balanced-lighting renderer used for review.
Run build_preview.py in Blender without arguments to rebuild from bundled source.
