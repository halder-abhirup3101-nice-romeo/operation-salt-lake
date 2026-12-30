"""
Operation Salt Lake — Indicator 2: Environmental (NDVI / Vegetation Health)
================================================================================
WHY THIS INDICATOR:
Indicator 1 (NDWI) measures water extent. This one measures a
different thing entirely: how healthy/dense the VEGETATION is around
and within the wetland (reed beds, aquaculture vegetation, etc).
A wetland can lose water extent AND lose vegetation health at the
same time, or one without the other — they're separate signals.

THE MATH — NDVI (Normalized Difference Vegetation Index):
    NDVI = (NIR - Red) / (NIR + Red)
Healthy plants reflect a LOT of near-infrared light (cell structure)
and absorb red light heavily (for photosynthesis). So:
    NDVI close to +1  -> dense, healthy vegetation
    NDVI close to 0   -> bare soil / sparse vegetation
    NDVI negative     -> water or non-vegetated surface
This is the same idea as NDWI (Indicator 1), just swapping which two
bands go into the formula and what the sign means.

REUSED FROM INDICATOR 1 (proven to work, not re-invented):
  - Same seasonal window (Dec-Feb), same reasoning: comparing "like
    to like" across years instead of letting season variation fake
    a trend
  - Same multi-scene averaging + retry-on-server-error logic
  - Same Landsat/Sentinel-2 source switch at 2015
  - Same CRS-mismatch fix and shape-mismatch fix from Indicator 1 —
    those bugs would apply here too, so the fixes are already baked in

Run:
    python compute_ndvi.py --start-year 2000 --end-year 2025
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
    """
    NDVI needs Red + NIR bands (different pair from NDWI's Green + NIR).
    Sentinel-2: Red = B04, NIR = B08
    Landsat:    Red = 'red', NIR = 'nir08' (same naming as Indicator 1's NIR)
    """
    if year >= SENTINEL2_CUTOVER_YEAR:
        return {"collection": "sentinel-2-l2a", "red_band": "B04", "nir_band": "B08"}
    else:
        return {"collection": "landsat-c2-l2", "red_band": "red", "nir_band": "nir08"}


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


def read_ndvi_array(item, cfg, bbox=EKW_BBOX):
    red_href = item.assets[cfg["red_band"]].href
    nir_href = item.assets[cfg["nir_band"]].href

    with rasterio.open(red_href) as r_src, rasterio.open(nir_href) as n_src:
        bbox_r = transform_bounds("EPSG:4326", r_src.crs, *bbox)
        window_r = from_bounds(*bbox_r, transform=r_src.transform)
        red = r_src.read(1, window=window_r).astype(float)

        bbox_n = transform_bounds("EPSG:4326", n_src.crs, *bbox)
        window_n = from_bounds(*bbox_n, transform=n_src.transform)
        nir = n_src.read(1, window=window_n).astype(float)

        profile = r_src.profile
        transform = r_src.window_transform(window_r)

    if "landsat" in item.collection_id:
        # same Landsat Collection 2 L2 scaling as Indicator 1 — converts
        # the stored scaled integers back to real 0-1 reflectance
        red = red * 0.0000275 - 0.2
        nir = nir * 0.0000275 - 0.2

    min_h = min(red.shape[0], nir.shape[0])
    min_w = min(red.shape[1], nir.shape[1])
    red = red[:min_h, :min_w]
    nir = nir[:min_h, :min_w]

    denom = nir + red
    denom[denom == 0] = np.nan
    ndvi = (nir - red) / denom
    return ndvi.astype(np.float32), profile, transform


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--max-cloud", type=int, default=40)
    parser.add_argument("--max-scenes-per-year", type=int, default=8)
    parser.add_argument("--out-dir", default="ndvi_averaged")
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
                ndvi, profile, transform = read_ndvi_array(item, cfg)
                if base_profile is None:
                    base_profile, base_transform = profile, transform
                arrays.append(ndvi)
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
        averaged_ndvi = np.nanmean(stacked, axis=0)

        out_profile = base_profile.copy()
        out_profile.update(
            dtype=rasterio.float32, count=1,
            height=averaged_ndvi.shape[0], width=averaged_ndvi.shape[1],
            transform=base_transform, nodata=np.nan,
        )
        out_path = os.path.join(args.out_dir, f"ndvi_avg_{year}.tif")
        with rasterio.open(out_path, "w", **out_profile) as dst:
            dst.write(averaged_ndvi.astype(np.float32), 1)

        print(f"  Averaged {len(arrays)} scenes -> {out_path}")
        log.append((year, "OK", len(arrays)))

    summary_path = os.path.join(args.out_dir, "_summary.csv")
    with open(summary_path, "w") as f:
        f.write("year,status,n_scenes_averaged\n")
        for year, status, n in log:
            f.write(f"{year},{status},{n}\n")

    ok = sum(1 for _, s, _ in log if s == "OK")
    print(f"\nDone. {ok}/{len(log)} years produced an averaged NDVI scene.")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
