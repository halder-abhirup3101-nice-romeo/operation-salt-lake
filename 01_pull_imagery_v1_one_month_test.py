"""
Operation Salt Lake — Imagery Pull via Microsoft Planetary Computer
=====================================================================
Replaces the Google Earth Engine step. No OAuth browser flow needed —
just a STAC API query. Works reliably on low-spec hardware.

Install first:
    pip install pystac-client planetary-computer rasterio numpy

This script:
  1. Searches for Sentinel-2 scenes over East Kolkata Wetlands for a
     given date range (low cloud cover only)
  2. Downloads the Green (B03) and NIR (B08) bands needed for NDWI
  3. Computes NDWI = (Green - NIR) / (Green + NIR)
  4. Saves the NDWI array as a GeoTIFF you can use in your WVI pipeline

Run:
    python pull_imagery.py --start 2020-01-01 --end 2020-03-01
"""
import argparse
import numpy as np
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds
import planetary_computer
from pystac_client import Client

# East Kolkata Wetlands approximate bounding box (lon_min, lat_min, lon_max, lat_max)
EKW_BBOX = [88.35, 22.45, 88.55, 22.65]

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"


def search_scenes(start_date: str, end_date: str, max_cloud: int = 20):
    catalog = Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)
    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=EKW_BBOX,
        datetime=f"{start_date}/{end_date}",
        query={"eo:cloud_cover": {"lt": max_cloud}},
    )
    items = list(search.item_collection())
    print(f"Found {len(items)} scenes with <{max_cloud}% cloud cover")
    return items


def compute_ndwi(item, bbox=EKW_BBOX):
    """
    NDWI (McFeeters 1996) = (Green - NIR) / (Green + NIR)
    Sentinel-2: Green = B03, NIR = B08
    """
    green_href = item.assets["B03"].href
    nir_href = item.assets["B08"].href

    with rasterio.open(green_href) as g_src, rasterio.open(nir_href) as n_src:
        # bbox is in lon/lat (EPSG:4326), but the satellite image is stored
        # in its own local grid (UTM, measured in meters) — convert the box
        # into that grid first, or the "cut here" instruction points outside
        # the image and you get a 0x0 result.
        bbox_native = transform_bounds("EPSG:4326", g_src.crs, *bbox)
        window = from_bounds(*bbox_native, transform=g_src.transform)
        green = g_src.read(1, window=window).astype(float)
        nir = n_src.read(1, window=window).astype(float)
        profile = g_src.profile
        transform = g_src.window_transform(window)

    denom = (green + nir)
    denom[denom == 0] = np.nan  # avoid divide-by-zero
    ndwi = (green - nir) / denom

    profile.update(
        dtype=rasterio.float32, count=1, height=ndwi.shape[0],
        width=ndwi.shape[1], transform=transform, nodata=np.nan,
    )
    return ndwi.astype(np.float32), profile


def save_ndwi(ndwi, profile, out_path):
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(ndwi, 1)
    print(f"Saved: {out_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--max-cloud", type=int, default=20)
    parser.add_argument("--out-dir", default="ndwi_output")
    args = parser.parse_args()

    import os
    os.makedirs(args.out_dir, exist_ok=True)

    items = search_scenes(args.start, args.end, args.max_cloud)
    if not items:
        print("No scenes found — try widening the date range or raising --max-cloud")
        return

    for item in items:
        date_str = item.datetime.strftime("%Y-%m-%d")
        print(f"Processing scene {date_str}...")
        try:
            ndwi, profile = compute_ndwi(item)
            out_path = os.path.join(args.out_dir, f"ndwi_{date_str}.tif")
            save_ndwi(ndwi, profile, out_path)
        except Exception as e:
            print(f"  Skipped {date_str}: {e}")

    print(f"\nDone. {len(items)} scene(s) attempted, check {args.out_dir}/ for output.")


if __name__ == "__main__":
    main()
