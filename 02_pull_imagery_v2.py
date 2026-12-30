"""
Operation Salt Lake — Imagery Pull v2: Averaged, Fixed-Season
==================================================================
WHY THIS VERSION EXISTS:
v1 (pull_imagery_timeseries.py) picked ONE scene per year, and the
result bounced around wildly (e.g. 2009: 56 ha vs 2011: 2006 ha) —
that's not the wetland actually changing that fast, that's single-day
noise. Tide level, recent rain, or a stray cloud that slipped past the
filter can swing one day's number a lot. Averaging several scenes
from the SAME season each year smooths that out.

WHY A FIXED SEASON (not just "more scenes, any time of year"):
Water extent naturally changes with the seasons (monsoon vs dry
season). If year A happens to get more monsoon-season scenes than
year B, that alone creates a fake trend. Locking every year to the
same season (Dec-Feb, post-monsoon/dry season, most stable water
levels) means we're comparing "apples to apples" across years.

Run:
    python pull_imagery_v2.py --start-year 2000 --end-year 2026
"""
import argparse
import os
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
import planetary_computer
from pystac_client import Client

EKW_BBOX = [88.35, 22.45, 88.55, 22.65]
STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SENTINEL2_CUTOVER_YEAR = 2015

# dry season window — water levels are most stable here, so this is
# when year-to-year comparisons are fairest
SEASON_START_MONTH_DAY = "12-01"  # Dec 1 (of the given year)
SEASON_END_MONTH_DAY = "02-28"    # Feb 28 (of the FOLLOWING year)


def get_source_config(year: int):
    if year >= SENTINEL2_CUTOVER_YEAR:
        return {"collection": "sentinel-2-l2a", "green_band": "B03", "nir_band": "B08"}
    else:
        return {"collection": "landsat-c2-l2", "green_band": "green", "nir_band": "nir08"}


import time


def find_season_scenes(catalog, year: int, max_cloud: int, max_scenes: int = 8, retries: int = 3):
    """
    Grabs up to max_scenes clean scenes from the Dec-Feb window
    starting in `year`. Returns a LIST, not a single best scene —
    that's the whole point of this version.

    Retries a few times on temporary server errors (502/503 etc.)
    before giving up on this year — cloud APIs occasionally hiccup,
    and one bad request shouldn't kill a 26-year run.
    """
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
                time.sleep(5)  # give the server a moment before retrying
            else:
                print(f"  Giving up on {year} after {retries} attempts — server may be down, will retry this year later")
                return [], cfg


def read_ndwi_array(item, cfg, bbox=EKW_BBOX):
    """Same NDWI math as before, but just returns the array (no saving) —
    v2 needs to average several of these before writing anything to disk."""
    green_href = item.assets[cfg["green_band"]].href
    nir_href = item.assets[cfg["nir_band"]].href

    with rasterio.open(green_href) as g_src, rasterio.open(nir_href) as n_src:
        bbox_g = transform_bounds("EPSG:4326", g_src.crs, *bbox)
        window_g = from_bounds(*bbox_g, transform=g_src.transform)
        green = g_src.read(1, window=window_g).astype(float)

        bbox_n = transform_bounds("EPSG:4326", n_src.crs, *bbox)
        window_n = from_bounds(*bbox_n, transform=n_src.transform)
        nir = n_src.read(1, window=window_n).astype(float)

        profile = g_src.profile
        transform = g_src.window_transform(window_g)

    if "landsat" in item.collection_id:
        # Landsat Collection 2 L2 stores reflectance scaled up — this
        # constant converts it back to normal 0-1 reflectance so it's
        # comparable to Sentinel-2's numbers
        green = green * 0.0000275 - 0.2
        nir = nir * 0.0000275 - 0.2

    # if the two bands came out different pixel sizes (can happen when
    # switching sources), trim both down to the smaller matching shape
    # instead of crashing
    min_h = min(green.shape[0], nir.shape[0])
    min_w = min(green.shape[1], nir.shape[1])
    green = green[:min_h, :min_w]
    nir = nir[:min_h, :min_w]

    denom = green + nir
    denom[denom == 0] = np.nan
    ndwi = (green - nir) / denom
    return ndwi.astype(np.float32), profile, transform


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2025)  # season spans into next year
    parser.add_argument("--max-cloud", type=int, default=40)
    parser.add_argument("--max-scenes-per-year", type=int, default=8)
    parser.add_argument("--out-dir", default="ndwi_averaged")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    catalog = Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    log = []
    for year in range(args.start_year, args.end_year + 1):
        print(f"\n--- Dry season {year}-{year+1} ---")
        items, cfg = find_season_scenes(catalog, year, args.max_cloud, args.max_scenes_per_year)
        if not items:
            print(f"  No usable scenes found — try raising --max-cloud")
            log.append((year, "NO DATA", 0))
            continue

        arrays = []
        base_profile = None
        base_transform = None
        for item in items:
            try:
                ndwi, profile, transform = read_ndwi_array(item, cfg)
                if base_profile is None:
                    base_profile, base_transform = profile, transform
                # Different satellite passes often crop to slightly
                # different pixel dimensions (off by 1-2 pixels) even
                # for the same bounding box — comparing shapes exactly
                # was silently dropping almost every scene, which is
                # why "averaging" was quietly collapsing to 1 scene.
                # Instead, just remember every array and trim them all
                # to the smallest common size right before stacking.
                arrays.append(ndwi)
            except Exception as e:
                print(f"  Skipped one scene: {e}")

        if not arrays:
            print(f"  All scenes failed for {year}, skipping")
            log.append((year, "ALL FAILED", 0))
            continue

        # trim every array down to the smallest shared height/width so
        # np.stack doesn't error on mismatched sizes
        min_h = min(a.shape[0] for a in arrays)
        min_w = min(a.shape[1] for a in arrays)
        arrays = [a[:min_h, :min_w] for a in arrays]

        # THE ACTUAL AVERAGING STEP — this is the whole fix.
        # nanmean ignores NaN pixels instead of letting one bad pixel
        # ruin the average for that spot across all scenes.
        stacked = np.stack(arrays, axis=0)
        averaged_ndwi = np.nanmean(stacked, axis=0)

        out_profile = base_profile.copy()
        out_profile.update(
            dtype=rasterio.float32, count=1,
            height=averaged_ndwi.shape[0], width=averaged_ndwi.shape[1],
            transform=base_transform, nodata=np.nan,
        )
        out_path = os.path.join(args.out_dir, f"ndwi_avg_{year}.tif")
        with rasterio.open(out_path, "w", **out_profile) as dst:
            dst.write(averaged_ndwi.astype(np.float32), 1)

        print(f"  Averaged {len(arrays)} scenes -> {out_path}")
        log.append((year, "OK", len(arrays)))

    summary_path = os.path.join(args.out_dir, "_summary.csv")
    with open(summary_path, "w") as f:
        f.write("year,status,n_scenes_averaged\n")
        for year, status, n in log:
            f.write(f"{year},{status},{n}\n")

    ok = sum(1 for _, s, _ in log if s == "OK")
    print(f"\nDone. {ok}/{len(log)} years produced an averaged scene.")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
