# Boeing 737 MAX 8

Source: https://github.com/REXO-77/737-MAX
Pinned commit: `fc4316a01c1ec488789725bb54ed2f454f931ac6`.
License: GPL-2.0, preserved in source/LICENSE. Original source/README.md credits
omri_ha_muglob, Israel Emmanuel, SP-NTX, Captain Jake, Semir Gebran, Marsdolphin
and other FlightGear contributors. Copyright remains with those contributors.

Original Models/737-8.ac, Models/animation-common.xml and root 737-8.xml are
retained in source/. The native exterior includes engines, pylons and split
winglets. Landing gear, cargo interiors, alpha-texture overlays and an unused
plane are excluded. Neutral paint and dark glazing/engine materials replace
livery textures. Cabin windows are illustrative ellipses ray-fitted to the
actual fuselage surface; their spacing is not an exact airline cabin layout.
AC3D Y-up is converted to Blender Z-up and winding reversed. Display size is
normalized without changing proportions.

B38M selects this MAX 8 exterior. B37M/B39M/B3XM explicitly display MAX8 REF;
they are not stretched or presented as their own exact models.

Build: blender_aircraft.py --model b38m, convert_blender_views.py --model b38m
--expanded. Definitions: aircraft_models.py. Atlas: ../views-b38m-400x160.png.
Full renders/editable scene: render-review/b38m. Retain source, preparation
scripts, license and attribution when distributing derivatives.
