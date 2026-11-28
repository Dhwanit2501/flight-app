# A320 exterior geometry

Source: https://github.com/FGDATA/IDG-A32X
Pinned revision: 3764d88a8863f2833706fe3abdc89a8b8307581d
License: GNU GPL version 2, included in LICENSE.
Copyright remains with the original contributors. See UPSTREAM-README.md for
the project's author credits, including Joshua Davidson (it0uchpods),
Thorsten Herrmann (TH-555), and Jonanthan Redpath (legoboyvdlp).

Original files retained in source/:

- fuselage.ac: Models/Fuselages/A320/res/fuselage.ac
- wings.ac: Models/Wings/res/a320.wings.ac
- hstab.ac: Models/Fuselages/A320/res/hstab.ac
- vstab.ac: Models/Fuselages/A320/res/vstab.ac
- nacelle.ac: Models/Engines/Models/a320.nacelle.cfm.ac
- pylon-left.ac: Models/Engines/Models/a320.pylon.cfm.left.ac
- pylon-right.ac: Models/Engines/Models/a320.pylon.cfm.right.ac
- winglets.ac: Models/Wings/a320.winglets.ac
- cfm56.ac: Models/Engines/Models/cfm56.ac

Modifications made 2026-09-19 for the Lapis Flight Radar display:
mesh.json is an exterior-only triangle mesh assembled with FlightGear component
offsets, triangulated, clustered to a 0.15-metre grid and deduplicated. Textures,
interior objects, cockpit, landing gear, engine internals and animation are
omitted. Engine pitch and small fittings are simplified. This is a display
representation, not an engineering model. The derived mesh remains GPL-2.0.

Engine mounts were added from the matching upstream CFM pylon geometry. The
finer clustering grid retains these narrow connections during simplification.

Rebuild with `python3 build_aircraft_mesh.py` from the app directory. The
conversion script and original editable files accompany the derived mesh.
The renderer is in radar_3d.py. Keep this license, attribution, source and
conversion script with redistributed copies of the model.

../views-a320.png contains 120 monochrome views generated from mesh.json by
radar_3d.py and build_aircraft_views.py. It is distributed with the same model
license and attribution. Rebuild all view atlases with
`python3 build_aircraft_views.py` using Pillow. These baked camera views avoid
doing thousands of polygon operations in the device's UI loop.

The dedicated MODEL page uses ../views-a320-360x144.png, regenerated at native
360×144 resolution with `python3 build_aircraft_views.py --large`. It has the
same source, license and attribution as the small-view atlas.

The renderer adds procedural cockpit/cabin windows and door outlines, positioned
on the exterior surface. These are illustrative markings for monochrome
readability, not an exact airline livery or certified door/window layout.
Surface lighting is tuned for the one-bit display. Source meshes remain intact.

Blender pipeline: `blender_aircraft.py` imports original, unclustered AC3D
geometry with engine interiors and wingtip fences. `export_blender_markings.py`
adds illustrative glazing/door marks; `convert_blender_views.py` produces the
monochrome atlas. The saved scene and source scripts allow reproduction; see
BLENDER_RENDERING.md in the app root. Rendered A320 assets retain this provenance
and the bundled GPL-2.0 source/license. No source author credits are removed.

Only A320 is labeled A320 3D. Other A320-family variants explicitly say A320 REF.
Other aircraft receive procedural schematic models labeled APPROX; they are
not presented as exact models of those aircraft.
