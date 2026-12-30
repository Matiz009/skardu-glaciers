# QGIS editing guide: glacier outlines

Goal: correct 10 outlines (2 glaciers x 5 years) so each follows the ice edge **in that year's image**.
The drafts were redrawn by AI from the images, starting from RGI 7.0. They are **not checked**: `notes`
says what was moved and how sure it is. Review pictures: `outputs/p2_review_*.jpg`. Untouched RGI drafts: `rgi_originals/`.

Files are in `data/processed/outlines/`:

| File | Use |
|---|---|
| `baltoro_1991_rgb.tif` etc. | Background image for that year |
| `baltoro_1991_edit.gpkg` etc. | **The outline you edit** (layer `outline`) |
| `baltoro_reference.gpkg`, `biafo_reference.gpkg` | Look only: `edit_zone`, `clean_ice_YEAR`, `rgi7_outline`, `parts`, `tributary_mouths` |

## Set up (once per glacier)
1. Drag in the five `_rgb.tif` files, the five `_edit.gpkg` files, and `edit_zone` from the reference file.
2. Check the project CRS (bottom right) is **EPSG:32643**.
3. Style each outline: no fill, yellow line, 0.5 mm.

Colours: blue-cyan = snow or clean ice, brown-grey = rock and debris, green = plants, dark blue spots = ponds.

## Edit (one year at a time)
1. Show only that year's image and outline. Zoom to about **1:15,000**.
2. Select the outline layer, click the pencil (Toggle Editing), then use the **Vertex Tool** to move, add or delete points. For large changes use **Reshape Features**.
3. Do the terminus first, then both sides of the glacier inside `edit_zone`.
4. In the attribute table set `status` to `CHECKED`, put your initials in `editor`, and write doubts in `notes`. **Do this even if you changed nothing.**
5. Save edits. Go to the next year.

## Rules
- **Do not move the straight cuts** where the outline meets the edge of `edit_zone`. They must be identical in all years.
- Move a line only where the image shows a real difference of **more than one pixel (30 m)**. Otherwise leave it, so noise does not look like change.
- Keep one outline per file. Do not split off tributaries; the script does that. If a tongue has separated from the main glacier, use **Split Features** and keep both pieces.
- Do not draw from memory of another year. If you cannot see the edge, leave the draft line and say so in `notes`.

## Finding the edge under rock
- **Ice:** rough surface, ponds, ice cliffs, curved flow bands, grey tone.
- **Not ice:** smooth slopes, plants, stream channels, fans, old moraine ridges outside the ice.
- Where the river comes out is a good guide to the terminus.
- Google Satellite helps to understand the shape, but its date is different. Never trace from it.

## Look closely here
- **Liligo (Baltoro, south side):** its tongue moves a lot between years. Follow it in every image.
- **Baltoro terminus:** the clean-ice tongue on the west side is ice; the brown area beside it is ice under rock.
- **Biafo terminus:** plants and ponds appear inside the RGI outline by 2020 and 2026. Decide whether ice is still there.

When all 10 files say `CHECKED`, tell me. I will test them (geometry, fixed cuts, status) before calculating area, terminus change and errors.
