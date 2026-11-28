# Cessna 172P

Source: https://github.com/c172p-team/c172p
Pinned commit: `84477612bba340ab98004a10f8b28a81c18e6169`.
License: GPL-2.0, preserved in source/LICENSE. Original contributor credits
are preserved in source/README.md, including onox, Gilberto Agostinho and the
c172p team. Copyright remains with upstream contributors.

Original Models/c172-common.ac and Models/c172p.xml are retained in source/.
The common exterior includes the high wing, wing struts, fixed landing gear,
propeller and windows. Interior, interaction hotspots, tie-downs, engine plugs,
blurred-propeller impostor, light sprites and maintenance compartments are
excluded. The fixed landing gear and stationary propeller geometry remain.
Materials are converted to neutral paint, dark glazing and rubber; airline
or registration textures are not used. AC3D Y-up is converted to Blender Z-up
and winding reversed. Display size is normalized without changing proportions.

C172 is a broad feed type, so the panel explicitly labels this C172P REF.
It is not claimed to reproduce every C172 subvariant.

Build: blender_aircraft.py --model c172, convert_blender_views.py --model c172
--expanded. Definitions: aircraft_models.py. The atlas is
../views-c172-400x160.png; full renders and editable scene are in
render-review/c172. Retain original source, scripts, license and attribution
when distributing these derived assets.
