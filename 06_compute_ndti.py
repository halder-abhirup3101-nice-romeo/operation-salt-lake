"""
Operation Salt Lake — Indicator 3: Hydrological (NDTI / Water Turbidity)
================================================================================
WHY THIS INDICATOR:
Indicators 1 (NDWI) and 2 (NDVI) tell you how MUCH water there is and
how healthy the VEGETATION is. Neither tells you anything about water
QUALITY. NDTI fills that gap — it's a proxy for how turbid (muddy,
sediment-loaded) the water is, which matters a lot for a wetland used
for fish farming and wastewater treatment, like East Kolkata Wetlands.

THE MATH — NDTI (Normalized Difference Turbidity Index):
    NDTI = (Red - Green) / (Red + Green)
Suspended sediment in water reflects red light more than clear water
does, while clear water reflects more green/blue. So:
    NDTI higher (closer to +1) -> more turbid/sediment-heavy water
    NDTI lower (more negative)  -> clearer water
This is a widely used proxy in remote-sensing water-quality literature
(Lacaux et al. 2007) — not something invented for this project.

CAVEAT TO STATE HONESTLY IN THE WRITE-UP:
NDTI is a PROXY, not a direct water-quality measurement (no substitute
for actual turbidity/NTU field readings or chemical water testing).
It's useful for spotting relative changes and trends over time, not
for citing an exact turbidity value.

REUSED FROM INDICATORS 1 & 2 (same proven structure):
  - Same Dec-Feb seasonal window, same reasoning (fair year-to-year comparison)
  - Same multi-scene averaging + retry-on-server-error logic
  - Same Landsat/Sentinel-2 source switch at 2015
  - Same CRS-mismatch and shape-mismatch fixes already baked in

Run:
    python compute_ndti.py --start-year 2000 --end-year 2025
"""
import argparse
import os
import time
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
import planetary_computer
from pystac_client import Client

EKW_BBOX = [88.35, 22.45, 88.55, 22.65]
STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SENTINEL2_CUTOVER_YEAR = 2015

SEASON_START_MONTH_DAY = "12-01"
SEASON_END_MONTH_DAY = "02-28"


def get_source_config(year: int):
    """NDTI needs Red + Green bands."""
    if year >= SENTINEL2_CUTOVER_YEAR:
        return {"collection": "sentinel-2-l2a", "red_band": "B04", "green_band": "B03"}
    else:
        return {"collection": "landsat-c2-l2", "red_band": "red", "green_band": "green"}


def find_season_scenes(catalog, year: int, max_cloud: int, max_scenes: int = 8, retries: int = 3):
    cfg = get_source_config(year)
    date_range = f"{year}-{SEASON_START_MONTH_DAY}/{year+1}-{SEASON_END_MONTH_DAY}"

    for attempt in range(1, retries + 1):
        try:
            search = catalog.search(
                collections=[cfg["collection"]], bbox=EKW_BBOX,
                datetime=date_range, query={"eo:cloud_cover": {"lt": max_cloud}},
            )
            items = list(search.item_collection())
            items.sort(key=lambda it: it.properties.get("eo:cloud_cover", 100))
            return items[:max_scenes], cfg
        except Exception as e:
            print(f"  Search attempt {attempt}/{retries} failed: {e}")
            if attempt < retries:
                time.sleep(5)
            else:
                print(f"  Giving up on {year} after {retries} attempts")
                return [], cfg


def read_ndti_array(item, cfg, bbox=EKW_BBOX):
    red_href = item.assets[cfg["red_band"]].href
    green_href = item.assets[cfg["green_band"]].href

    with rasterio.open(red_href) as r_src, rasterio.open(green_href) as g_src:
        bbox_r = transform_bounds("EPSG:4326", r_src.crs, *bbox)
        window_r = from_bounds(*bbox_r, transform=r_src.transform)
        red = r_src.read(1, window=window_r).astype(float)

        bbox_g = transform_bounds("EPSG:4326", g_src.crs, *bbox)
        window_g = from_bounds(*bbox_g, transform=g_src.transform)
        green = g_src.read(1, window=window_g).astype(float)

        profile = r_src.profile
        transform = r_src.window_transform(window_r)

    if "landsat" in item.collection_id:
        red = red * 0.0000275 - 0.2
        green = green * 0.0000275 - 0.2

    min_h = min(red.shape[0], green.shape[0])
    min_w = min(red.shape[1], green.shape[1])
    red = red[:min_h, :min_w]
    green = green[:min_h, :min_w]

    denom = red + green
    denom[denom == 0] = np.nan
    ndti = (red - green) / denom
    return ndti.astype(np.float32), profile, transform


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--max-cloud", type=int, default=40)
    parser.add_argument("--max-scenes-per-year", type=int, default=8)
    parser.add_argument("--out-dir", default="ndti_averaged")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    catalog = Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    log = []
    for year in range(args.start_year, args.end_year + 1):
        print(f"\n--- Dry season {year}-{year+1} ---")
        items, cfg = find_season_scenes(catalog, year, args.max_cloud, args.max_scenes_per_year)
        if not items:
            print(f"  No usable scenes found")
            log.append((year, "NO DATA", 0))
            continue

        arrays = []
        base_profile = None
        base_transform = None
        for item in items:
            try:
                ndti, profile, transform = read_ndti_array(item, cfg)
                if base_profile is None:
                    base_profile, base_transform = profile, transform
                arrays.append(ndti)
            except Exception as e:
                print(f"  Skipped one scene: {e}")

        if not arrays:
            print(f"  All scenes failed for {year}, skipping")
            log.append((year, "ALL FAILED", 0))
            continue

        min_h = min(a.shape[0] for a in arrays)
        min_w = min(a.shape[1] for a in arrays)
        arrays = [a[:min_h, :min_w] for a in arrays]

        stacked = np.stack(arrays, axis=0)
        averaged_ndti = np.nanmean(stacked, axis=0)

        out_profile = base_profile.copy()
        out_profile.update(
            dtype=rasterio.float32, count=1,
            height=averaged_ndti.shape[0], width=averaged_ndti.shape[1],
            transform=base_transform, nodata=np.nan,
        )
        out_path = os.path.join(args.out_dir, f"ndti_avg_{year}.tif")
        with rasterio.open(out_path, "w", **out_profile) as dst:
            dst.write(averaged_ndti.astype(np.float32), 1)

        print(f"  Averaged {len(arrays)} scenes -> {out_path}")
        log.append((year, "OK", len(arrays)))

    summary_path = os.path.join(args.out_dir, "_summary.csv")
    with open(summary_path, "w") as f:
        f.write("year,status,n_scenes_averaged\n")
        for year, status, n in log:
            f.write(f"{year},{status},{n}\n")

    ok = sum(1 for _, s, _ in log if s == "OK")
    print(f"\nDone. {ok}/{len(log)} years produced an averaged NDTI scene.")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
