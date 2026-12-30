"""
Operation Salt Lake — Indicator 4: Physical (NDBI / Built-up Encroachment)
================================================================================
WHY THIS INDICATOR:
Indicators 1-3 all measure conditions WITHIN the wetland (water,
vegetation, turbidity). This one measures pressure FROM OUTSIDE —
how much urban/built-up land is encroaching into and around the
wetland boundary. This is one of the most direct, well-documented
threats to East Kolkata Wetlands specifically (Kolkata's eastward
urban expansion).

THE MATH — NDBI (Normalized Difference Built-up Index):
    NDBI = (SWIR - NIR) / (SWIR + NIR)
Built-up surfaces (concrete, asphalt, rooftops) reflect shortwave
infrared (SWIR) strongly while reflecting near-infrared weakly — the
OPPOSITE pattern from vegetation (which is high-NIR, low-SWIR). So:
    NDBI higher (closer to +1) -> more built-up/urbanized
    NDBI lower (more negative)  -> more natural land/vegetation/water
Standard index in urban remote-sensing literature (Zha et al. 2003).

NEW BAND NEEDED — SWIR (not used in Indicators 1-3):
    Sentinel-2: SWIR = B11
    Landsat:    SWIR = 'swir16' (Landsat Collection 2 L2 band name)

REUSED FROM INDICATORS 1-3 (same proven structure):
  - Same Dec-Feb seasonal window
  - Same multi-scene averaging + retry-on-server-error logic
  - Same Landsat/Sentinel-2 source switch at 2015
  - Same CRS-mismatch and shape-mismatch fixes already baked in

CAVEAT FOR THE WRITE-UP:
NDBI can be confused by bare soil or dry vegetation, which sometimes
reflects SWIR similarly to built-up land. Worth a quick visual sanity
check against known development (e.g. does the trend match known
Kolkata expansion areas) rather than trusting the index blindly.

Run:
    python compute_ndbi.py --start-year 2000 --end-year 2025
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
    """NDBI needs SWIR + NIR bands."""
    if year >= SENTINEL2_CUTOVER_YEAR:
        return {"collection": "sentinel-2-l2a", "swir_band": "B11", "nir_band": "B08"}
    else:
        return {"collection": "landsat-c2-l2", "swir_band": "swir16", "nir_band": "nir08"}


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


def read_ndbi_array(item, cfg, bbox=EKW_BBOX):
    swir_href = item.assets[cfg["swir_band"]].href
    nir_href = item.assets[cfg["nir_band"]].href

    with rasterio.open(swir_href) as s_src, rasterio.open(nir_href) as n_src:
        bbox_s = transform_bounds("EPSG:4326", s_src.crs, *bbox)
        window_s = from_bounds(*bbox_s, transform=s_src.transform)
        swir = s_src.read(1, window=window_s).astype(float)

        bbox_n = transform_bounds("EPSG:4326", n_src.crs, *bbox)
        window_n = from_bounds(*bbox_n, transform=n_src.transform)
        nir = n_src.read(1, window=window_n).astype(float)

        profile = s_src.profile
        transform = s_src.window_transform(window_s)

        # SWIR band (B11 / swir16) is often stored at a coarser native
        # resolution (20m for Sentinel-2) than NIR/Red/Green (10m) — if
        # so, this window read will already come back at SWIR's native
        # grid; the min-shape trim below still handles any mismatch.

    if "landsat" in item.collection_id:
        swir = swir * 0.0000275 - 0.2
        nir = nir * 0.0000275 - 0.2

    min_h = min(swir.shape[0], nir.shape[0])
    min_w = min(swir.shape[1], nir.shape[1])
    swir = swir[:min_h, :min_w]
    nir = nir[:min_h, :min_w]

    denom = swir + nir
    denom[denom == 0] = np.nan
    ndbi = (swir - nir) / denom
    return ndbi.astype(np.float32), profile, transform


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2025)
    parser.add_argument("--max-cloud", type=int, default=40)
    parser.add_argument("--max-scenes-per-year", type=int, default=8)
    parser.add_argument("--out-dir", default="ndbi_averaged")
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
                ndbi, profile, transform = read_ndbi_array(item, cfg)
                if base_profile is None:
                    base_profile, base_transform = profile, transform
                arrays.append(ndbi)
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
        averaged_ndbi = np.nanmean(stacked, axis=0)

        out_profile = base_profile.copy()
        out_profile.update(
            dtype=rasterio.float32, count=1,
            height=averaged_ndbi.shape[0], width=averaged_ndbi.shape[1],
            transform=base_transform, nodata=np.nan,
        )
        out_path = os.path.join(args.out_dir, f"ndbi_avg_{year}.tif")
        with rasterio.open(out_path, "w", **out_profile) as dst:
            dst.write(averaged_ndbi.astype(np.float32), 1)

        print(f"  Averaged {len(arrays)} scenes -> {out_path}")
        log.append((year, "OK", len(arrays)))

    summary_path = os.path.join(args.out_dir, "_summary.csv")
    with open(summary_path, "w") as f:
        f.write("year,status,n_scenes_averaged\n")
        for year, status, n in log:
            f.write(f"{year},{status},{n}\n")

    ok = sum(1 for _, s, _ in log if s == "OK")
    print(f"\nDone. {ok}/{len(log)} years produced an averaged NDBI scene.")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
