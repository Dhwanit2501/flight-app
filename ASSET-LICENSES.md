# Aircraft assets and provenance

Flight App bundles original aircraft source subsets and prebuilt monochrome
meshes for **offline** rendering. The app's mesh files are derivatives of the
upstream geometry; neither the shapes nor the upstream credits are original
public-domain assets. Every model folder below includes a `PROVENANCE.md`
with the pinned source and attribution, and the corresponding editable source
subset in `source/`. Preserve these folders intact when redistributing.

| Model folder | Upstream license declaration | License text |
| --- | --- | --- |
| `idg-a320` | GNU GPL v2 | `LICENSE` |
| `fg-b738` | GNU GPL v2 | `LICENSE` |
| `fg-b38m` | GNU GPL v2 | `source/LICENSE` |
| `fg-b789` | GNU GPL v2 | `LICENSE` |
| `fg-c172` | GNU GPL v2 | `source/LICENSE` |
| `fg-e175` | GNU GPL v2 or later | `LICENSE`, `source/License.txt` |
| `fg-b744` | GNU GPL v2 | `LICENSE` |
| `fg-a388` | GNU GPL v2 | `LICENSE` |
| `fg-pa28` | GNU GPL v2 | `LICENSE` |
| `fg-r44` | GNU GPL v2 | `LICENSE` |
| `fg-c550` | GNU GPL v2 or later, with noted CC-BY-4.0 texture exception | `COPYING`, `AUTHORS` |
| `fg-dhc6` | GNU GPL v2 or later (upstream aircraft package declaration) | `LICENSE`, `source/docs/COPYING` |

Corresponding source/build or verification scripts are included alongside each
model in `assets/aircraft/fg-*/` and in `model-development/`; the active renderer source is `aircraft_raster.c`.
Generated `assets/aircraft/interactive-*.mesh` files are included for
immediate use. `assets/aircraft/raster.so` is generated locally at install
time and **not** committed. Redundant development mesh copies and visual
render-review images are excluded.

Model names are identification only, not endorsements or claims of an exact
match for all airframes using a generic type. The app labels approximations
`REF` where appropriate. See each provenance file for the scope of a
particular model's source and license, especially the `fg-c550` texture
exception and `fg-dhc6` upstream package declaration.

Flight-data and map/photo providers have separate terms; see the Data section
of [README.md](README.md). This list is a navigation aid, not a substitute
for the original notices.
