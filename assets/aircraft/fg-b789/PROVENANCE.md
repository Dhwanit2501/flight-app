# Boeing 787-9, GEnx engines

Source: https://github.com/IskenderWang/787-family
Pinned commit: `02626b5b659d89b9399943ee167bbb0b46f0c871`.
License: GPL-2.0, included in LICENSE. Original source/README and README.md
preserve credits/history, including Omega95, islandmonkey, Jonathan Redpath,
IskenderWang, Marsdolphin and other FlightGear contributors. Copyright remains
with upstream contributors.

Original Models/787-9.ac, Models/787-9-GEnx.xml, Models/GEnx.ac and Models/GEnx.xml
are retained in source/. The airframe and complete twin-engine assembly share
zero-offset source coordinates. Landing gear, cockpit/interior and moving gear
doors are omitted. Authored wings, control surfaces, nacelles, pylons, fan
geometry and windows remain. Neutral paint, glazing and metal materials replace
livery textures. AC3D Y-up is converted to Blender Z-up and winding reversed.
Display size is normalized without changing proportions.

B789 selects the 787-9 exterior; the feed does not identify engine options, so
GEnx is the display reference for all B789s. B788/B78X explicitly say B789 REF.

Build: blender_aircraft.py --model b789, convert_blender_views.py --model b789
--expanded. Definitions: aircraft_models.py. Atlas: ../views-b789-400x160.png.
Full renders/editable scene: render-review/b789. Retain original sources,
scripts, licenses and attribution with distributed derivatives.
