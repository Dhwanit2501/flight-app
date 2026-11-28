# Boeing 737-800 exterior

Source: https://github.com/soitanen/737-800
Pinned revision: `5faef486500aba227804b59b014faf9619e3a18d`.
License: GNU GPL version 2; full text in LICENSE. Upstream credits are preserved
in UPSTREAM-README.md. This is a FlightGear community model, not a Boeing asset.

The source directory retains the original Models/737-800.ac, LWing.ac, RWing.ac,
HorzStab.ac, VertStab.ac and winglet.ac, with their assembly XML files.
All exterior parts share the upstream zero-offset assembly coordinates.
AC3D Y-up coordinates are converted to Blender Z-up, reversing face winding.
Landing-gear struts, wheels and moving gear doors are omitted for an airborne
presentation. Authored window surfaces and engine interiors receive dark
materials; other exterior surfaces use neutral paint. Airline textures are not
used. No A320 markings or geometry are used in this model.

Reproduction: blender_aircraft.py --model b738, then convert_blender_views.py
--model b738 --expanded. The 120-frame atlas is views-b738-400x160.png in the
parent directory; editable Blender scene and full-resolution renders are in
render-review/b738. Preparation scripts are retained in the app directory.

B738 is an exact variant match. B736/B737/B739 use this explicitly labeled
reference, not their own exact geometry. MAX variants remain approximate and
are not labeled as a 737-800 match. Retain these notices and source/license
when distributing the derived model assets.
