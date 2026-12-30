"""
Operation Salt Lake — Step 1: Turn NDWI photos into an actual number
========================================================================
Takes every ndwi_YEAR_DATE.tif file from pull_imagery_timeseries.py and
turns each one into a single number: how much land (in hectares) counted
as "water" that year. Stack those numbers up across 2000-2026 and you
get the core finding of the whole project — is the wetland shrinking,
and how fast.

How "is this pixel water" is decided:
    NDWI > 0  ->  probably water     (McFeeters 1996, the standard cutoff)
    NDWI <= 0 ->  probably not water
This 0 threshold is the normal starting point in the literature — not
something I invented. Worth flagging in the write-up as a choice that
could be tested/adjusted, not a proven constant.

Run:
    python compute_wetland_area.py --in-dir ndwi_timeseries --out wetland_area_timeseries.csv
"""
import argparse
import glob
import os
import re
import numpy as np
import rasterio
import matplotlib.pyplot as plt

NDWI_WATER_THRESHOLD = 0.0


def pixel_area_hectares(profile) -> float:
    """
    Figures out how much real ground one pixel covers, in hectares.
    Pulled straight from the file's own transform (resolution), not
    hardcoded — Sentinel-2 and Landsat have different pixel sizes
    (10m vs 30m), so this MUST be computed per file, not assumed fixed.
    """
    transform = profile["transform"]
    pixel_width_m = abs(transform.a)
    pixel_height_m = abs(transform.e)
    area_m2 = pixel_width_m * pixel_height_m
    return area_m2 / 10_000  # 1 hectare = 10,000 m^2


def compute_area_for_file(path: str) -> dict:
    with rasterio.open(path) as src:
        ndwi = src.read(1)
        profile = src.profile

    valid = ~np.isnan(ndwi)
    total_valid_pixels = int(valid.sum())
    water_pixels = int(np.sum((ndwi > NDWI_WATER_THRESHOLD) & valid))

    px_area_ha = pixel_area_hectares(profile)
    water_area_ha = water_pixels * px_area_ha
    total_area_ha = total_valid_pixels * px_area_ha
    water_pct = (water_pixels / total_valid_pixels * 100) if total_valid_pixels else float("nan")

    return {
        "water_area_ha": water_area_ha,
        "total_area_ha": total_area_ha,
        "water_pct": water_pct,
        "valid_pixels": total_valid_pixels,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", default="ndwi_timeseries")
    parser.add_argument("--out", default="wetland_area_timeseries.csv")
    parser.add_argument("--chart", default="wetland_area_chart.png")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.in_dir, "ndwi_*.tif")))
    if not files:
        print(f"No files found in {args.in_dir}/ — did the imagery pull finish?")
        return

    # matches both filename styles:
    #   v1: ndwi_YEAR_YYYY-MM-DD.tif   (one scene per year)
    #   v2: ndwi_avg_YEAR.tif          (averaged scenes per year)
    pattern = re.compile(r"ndwi_(?:avg_)?(\d{4})")

    rows = []
    for path in files:
        m = pattern.search(os.path.basename(path))
        if not m:
            print(f"  Skipping (unrecognized filename): {path}")
            continue
        year = int(m.group(1))

        try:
            stats = compute_area_for_file(path)
            stats["year"] = year
            stats["file"] = os.path.basename(path)
            rows.append(stats)
            print(f"{year}: {stats['water_area_ha']:.1f} ha water "
                  f"({stats['water_pct']:.1f}% of scene)")
        except Exception as e:
            print(f"  FAILED on {path}: {e}")

    if not rows:
        print("Nothing computed — check the input files.")
        return

    rows.sort(key=lambda r: r["year"])

    # write CSV
    with open(args.out, "w") as f:
        f.write("year,water_area_ha,water_pct,total_area_ha,file\n")
        for r in rows:
            f.write(f"{r['year']},{r['water_area_ha']:.2f},{r['water_pct']:.2f},"
                     f"{r['total_area_ha']:.2f},{r['file']}\n")
    print(f"\nCSV written: {args.out}")

    # quick chart — this is the actual headline figure for the paper
    years = [r["year"] for r in rows]
    areas = [r["water_area_ha"] for r in rows]

    plt.figure(figsize=(10, 5))
    plt.plot(years, areas, marker="o")
    plt.title("East Kolkata Wetlands — Estimated Water/Wetland Area, 2000-2026")
    plt.xlabel("Year")
    plt.ylabel("Water-classified area (hectares)")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(args.chart, dpi=150)
    print(f"Chart written: {args.chart}")

    # flag gap years so they don't get missed
    covered_years = set(years)
    all_years = set(range(min(years), max(years) + 1))
    missing = sorted(all_years - covered_years)
    if missing:
        print(f"\nHeads up — no data for these years: {missing}")
        print("Report these honestly as gaps, don't interpolate silently.")


if __name__ == "__main__":
    main()
