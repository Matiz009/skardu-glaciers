# Is the Karakoram Anomaly Ending? Glacier change near Skardu, 1990-2026

Area, front position, ice thickness and climate for two glaciers in the Shigar basin,
Pakistan: Baltoro and Biafo. The report is `report/skardu_glaciers_report.pdf`.

**Main result.** The area of both main glaciers changed very little, but their surfaces have
recently been dropping faster than the 2000-2020 average. The faster loss is associated with
warmer summers. The recent record is under 8 years, so it cannot show that the anomaly has ended.

**Outlines were drawn by AI and reviewed by the author.** They were not checked in the field.

## Folders

| Folder | Content |
|---|---|
| `src/` | Scripts, named by phase (`p0_` to `p7_`) |
| `outputs/` | Result tables (CSV) and figures |
| `report/` | Report text (`template.html`) and PDF |
| `site/` | Static website, built by `src/p7_site.py` |
| `docs/` | QGIS editing guide and the comparison with other studies |
| `data/` | Downloads and working files. Not in git: rebuild them with the steps below |

## Set up

You need Python 3.13, a Google Earth Engine account and a NASA Earthdata login.
Commands are for Git Bash on Windows, run from the project folder.

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
earthengine authenticate
```

- Earth Engine: change `PROJECT` in `src/p0_scenes.py` to your own project.
- Earthdata: run `python -c "import earthaccess; earthaccess.login(persist=True)"` and type your
  login there. It is saved in your user folder. Never put a password in this repository.

Download by hand:

1. RGI 7.0 region 14, South Asia West (glacier product), from <https://doi.org/10.5067/F6JMOVY5NAVZ>, to
   `data/raw/rgi7_official/RGI2000-v7.0-G-14_south_asia_west.zip`
2. The supplement of <https://doi.org/10.1038/s41598-017-15473-8>, to
   `data/raw/bhambri2017/41598_2017_15473_MOESM1_ESM.docx`
3. The EGM96 geoid grid:

```bash
mkdir -p data/raw/geoid
curl -L -o data/raw/geoid/us_nga_egm96_15.tif https://cdn.proj.org/us_nga_egm96_15.tif
```

## Run

Run in this order. Each script explains its method at the top.

```bash
# 0. Feasibility
python src/p0_scenes.py             # usable Landsat scenes
python src/p0_baltoro_early.py      # why 1991 replaces 1990
python src/p0_icesat2.py            # ICESat-2 passes
python src/p0_rgi_map.py            # glacier outlines and IDs
python src/p0_rgi_compare.py
python src/p0_surge_check.py        # surge-type tributaries
python src/fetch_atl06.py submit    # NASA prepares the files; wait until it is done
python src/fetch_atl06.py fetch     # run again to resume
python src/p0_atl06_points.py

# 1. Images
python src/p1_composites.py
python src/p1_sheets.py

# 2. Outlines
python src/p2_download.py
python src/p2_drafts.py
python src/p2_ai_edits.py           # AI-drawn corrections, stored as coordinates in the script
python src/p2_draft_maps.py
python src/p2_review_maps.py        # STOP: check all 10 outlines before going on
python src/p2_change.py

# 3. Thickness
python src/p3_download.py
python src/p3_points.py             # same height reference, alignment on stable ground
python src/p3_rates.py
python src/p3_stress.py
python src/p3_charts.py

# 4. Climate
python src/p4_download.py
python src/p4_trends.py
python src/p4_chart.py

# 5 and 6. Comparison and report
python src/p5_same_period.py
python src/p6_figures.py
python src/p6_report.py             # needs Edge or Chrome

# 7. Website
python src/p7_site.py               # writes site/ from src/p7_template.html
```

To see the website, open `site/index.html` in a browser. For Vercel, set the root directory to
`site` and the framework to "Other". It needs no build step.

`p2_change.py` stops unless every outline is marked `CHECKED`. After you have really checked
them (see `docs/qgis_editing_guide.md`), set the `status` field to `CHECKED` in each
`data/processed/outlines/*_edit.gpkg`. Files with that status are never overwritten.

Data that are still growing (Landsat, ICESat-2, ERA5-Land) will give slightly different numbers
if you run this later.

## Known limits

- No recent thickness result above 6,000 m.
- Biafo's small area loss depends on one plant-covered strip that may still have ice under it.
- ERA5-Land cells are about 10 km wide, which is coarse in steep mountains.
- The full list is in section 7 of the report.
