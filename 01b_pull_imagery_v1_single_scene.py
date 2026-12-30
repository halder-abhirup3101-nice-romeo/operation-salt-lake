"""
Operation Salt Lake — Full 26-Year Imagery Pull (2000-2026)
================================================================
Builds on pull_imagery.py. Instead of one date range, this loops
year by year and grabs ONE clean (low-cloud) scene per year, so you
end up with a time series instead of a single snapshot.

Source switching:
  - 2000-2014: Landsat (Sentinel-2 didn't exist yet)
      Uses Landsat Collection 2 Level-2 (landsat-c2-l2)
      Bands: Green = B3, NIR = B5 (Landsat 5/7) or B3/B5 (Landsat 8/9 — same names)
  - 2015-2026: Sentinel-2 (better resolution, prefer it when available)
      Bands: Green = B03, NIR = B08

For each year, we search a wide window (Jan-Dec) and pick the SINGLE
lowest-cloud scene, rather than saving every scene — one representative
image per year is what you need for a time series, not a flood of files.

Run:
    python pull_imagery_timeseries.py --start-year 2000 --end-year 2026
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

# Which collection + band names to use depending on year
SENTINEL2_CUTOVER_YEAR = 2015


def get_source_config(year: int):
    if year >= SENTINEL2_CUTOVER_YEAR:
        return {
            "collection": "sentinel-2-l2a",
            "green_band": "B03",
            "nir_band": "B08",
        }
    else:
        return {
            "collection": "landsat-c2-l2",
            "green_band": "green",
            "nir_band": "nir08",
        }


def find_best_scene_for_year(catalog, year: int, max_cloud: int = 40):
    """Search the whole year, return the single lowest-cloud-cover scene."""
    cfg = get_source_config(year)
    search = catalog.search(
        collections=[cfg["collection"]],
        bbox=EKW_BBOX,
        datetime=f"{year}-01-01/{year}-12-31",
        query={"eo:cloud_cover": {"lt": max_cloud}},
    )
    items = list(search.item_collection())
    if not items:
        return None, cfg

    # pick lowest cloud cover
    best = min(items, key=lambda it: it.properties.get("eo:cloud_cover", 100))
    return best, cfg


def compute_ndwi(item, cfg, bbox=EKW_BBOX):
    green_href = item.assets[cfg["green_band"]].href
    nir_href = item.assets[cfg["nir_band"]].href

    with rasterio.open(green_href) as g_src, rasterio.open(nir_href) as n_src:
        bbox_native = transform_bounds("EPSG:4326", g_src.crs, *bbox)
        window = from_bounds(*bbox_native, transform=g_src.transform)
        green = g_src.read(1, window=window).astype(float)
        nir_window = from_bounds(*transform_bounds("EPSG:4326", n_src.crs, *bbox), transform=n_src.transform)
        nir = n_src.read(1, window=nir_window).astype(float)
        profile = g_src.profile
        transform = g_src.window_transform(window)

    # Landsat Collection 2 L2 surface reflectance is scaled — rescale to
    # reflectance units so it's comparable to Sentinel-2's native scale
    if "landsat" in item.collection_id:
        green = green * 0.0000275 - 0.2
        nir = nir * 0.0000275 - 0.2

    denom = green + nir
    denom[denom == 0] = np.nan
    ndwi = (green - nir) / denom

    profile.update(
        dtype=rasterio.float32, count=1, height=ndwi.shape[0],
        width=ndwi.shape[1], transform=transform, nodata=np.nan,
    )
    return ndwi.astype(np.float32), profile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-year", type=int, default=2000)
    parser.add_argument("--end-year", type=int, default=2026)
    parser.add_argument("--max-cloud", type=int, default=40)
    parser.add_argument("--out-dir", default="ndwi_timeseries")
    args = parser.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    catalog = Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    log = []
    for year in range(args.start_year, args.end_year + 1):
        print(f"\n--- {year} ---")
        item, cfg = find_best_scene_for_year(catalog, year, args.max_cloud)
        if item is None:
            print(f"  No usable scene found for {year} (try raising --max-cloud)")
            log.append((year, "NO DATA", None))
            continue

        cloud = item.properties.get("eo:cloud_cover", "?")
        date_str = item.datetime.strftime("%Y-%m-%d")
        print(f"  Best scene: {date_str} ({cfg['collection']}, {cloud}% cloud)")

        try:
            ndwi, profile = compute_ndwi(item, cfg)
            out_path = os.path.join(args.out_dir, f"ndwi_{year}_{date_str}.tif")
            with rasterio.open(out_path, "w", **profile) as dst:
                dst.write(ndwi, 1)
            print(f"  Saved: {out_path}")
            log.append((year, "OK", date_str))
        except Exception as e:
            print(f"  FAILED: {e}")
            log.append((year, f"ERROR: {e}", None))

    # Write a simple summary so you can see at a glance which years are missing
    summary_path = os.path.join(args.out_dir, "_summary.csv")
    with open(summary_path, "w") as f:
        f.write("year,status,scene_date\n")
        for year, status, date_str in log:
            f.write(f"{year},{status},{date_str or ''}\n")

    ok_count = sum(1 for _, s, _ in log if s == "OK")
    print(f"\nDone. {ok_count}/{len(log)} years successfully pulled.")
    print(f"Summary written to {summary_path} — check it for gap years.")


if __name__ == "__main__":
    main()
