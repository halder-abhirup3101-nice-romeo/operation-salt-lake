"""
Operation Salt Lake — Indicator 2: Turn NDVI photos into a vegetation health number
=======================================================================================
Same idea as compute_wetland_area.py (Indicator 1), but instead of
counting "how many pixels are water," this computes the AVERAGE NDVI
value across the whole scene each year — a single number representing
overall vegetation health/density, not a yes/no water count.

Why average instead of a threshold count here:
NDWI (Indicator 1) has a natural yes/no split (water vs not-water) at
0. NDVI doesn't have as clean a universal cutoff — vegetation health
is a spectrum, not a binary. So the mean NDVI value itself IS the
metric: higher mean = healthier/denser vegetation overall that year.

Run:
    python compute_vegetation_health.py --in-dir ndvi_averaged
"""
import argparse
import glob
import os
import re
import numpy as np
import rasterio
import matplotlib.pyplot as plt


def compute_mean_ndvi(path: str) -> dict:
    with rasterio.open(path) as src:
        ndvi = src.read(1)

    valid = ~np.isnan(ndvi)
    valid_pixels = int(valid.sum())
    mean_ndvi = float(np.nanmean(ndvi))
    median_ndvi = float(np.nanmedian(ndvi))
    # fraction of scene that's "clearly vegetated" (NDVI > 0.2 is a
    # common loose cutoff in remote sensing literature for this)
    vegetated_frac = float(np.sum((ndvi > 0.2) & valid) / valid_pixels) if valid_pixels else float("nan")

    return {
        "mean_ndvi": mean_ndvi,
        "median_ndvi": median_ndvi,
        "vegetated_pct": vegetated_frac * 100,
        "valid_pixels": valid_pixels,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", default="ndvi_averaged")
    parser.add_argument("--out", default="vegetation_health_timeseries.csv")
    parser.add_argument("--chart", default="vegetation_health_chart.png")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.in_dir, "ndvi_*.tif")))
    if not files:
        print(f"No files found in {args.in_dir}/ — did the NDVI pull finish?")
        return

    pattern = re.compile(r"ndvi_(?:avg_)?(\d{4})")

    rows = []
    for path in files:
        m = pattern.search(os.path.basename(path))
        if not m:
            print(f"  Skipping (unrecognized filename): {path}")
            continue
        year = int(m.group(1))

        try:
            stats = compute_mean_ndvi(path)
            stats["year"] = year
            stats["file"] = os.path.basename(path)
            rows.append(stats)
            print(f"{year}: mean NDVI {stats['mean_ndvi']:.3f}, "
                  f"{stats['vegetated_pct']:.1f}% clearly vegetated")
        except Exception as e:
            print(f"  FAILED on {path}: {e}")

    if not rows:
        print("Nothing computed — check the input files.")
        return

    rows.sort(key=lambda r: r["year"])

    with open(args.out, "w") as f:
        f.write("year,mean_ndvi,median_ndvi,vegetated_pct,file\n")
        for r in rows:
            f.write(f"{r['year']},{r['mean_ndvi']:.4f},{r['median_ndvi']:.4f},"
                     f"{r['vegetated_pct']:.2f},{r['file']}\n")
    print(f"\nCSV written: {args.out}")

    years = [r["year"] for r in rows]
    means = [r["mean_ndvi"] for r in rows]

    plt.figure(figsize=(10, 5))
    plt.plot(years, means, marker="o", color="green")
    plt.title("East Kolkata Wetlands — Mean NDVI (Vegetation Health), 2000-2026")
    plt.xlabel("Year")
    plt.ylabel("Mean NDVI")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(args.chart, dpi=150)
    print(f"Chart written: {args.chart}")

    covered_years = set(years)
    all_years = set(range(min(years), max(years) + 1))
    missing = sorted(all_years - covered_years)
    if missing:
        print(f"\nHeads up — no data for these years: {missing}")


if __name__ == "__main__":
    main()
