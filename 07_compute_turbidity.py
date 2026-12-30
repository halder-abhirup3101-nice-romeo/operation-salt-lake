"""
Operation Salt Lake — Indicator 3: Turn NDTI photos into a turbidity number
================================================================================
Same pattern as Indicators 1 and 2. NDTI (like NDVI) is a spectrum,
not a clean yes/no split, so the mean value across the scene each
year IS the metric — higher mean = more turbid/sediment-heavy water
that year, on average.

Run:
    python compute_turbidity.py --in-dir ndti_averaged
"""
import argparse
import glob
import os
import re
import numpy as np
import rasterio
import matplotlib.pyplot as plt


def compute_mean_ndti(path: str) -> dict:
    with rasterio.open(path) as src:
        ndti = src.read(1)

    valid = ~np.isnan(ndti)
    valid_pixels = int(valid.sum())
    mean_ndti = float(np.nanmean(ndti))
    median_ndti = float(np.nanmedian(ndti))

    return {
        "mean_ndti": mean_ndti,
        "median_ndti": median_ndti,
        "valid_pixels": valid_pixels,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", default="ndti_averaged")
    parser.add_argument("--out", default="turbidity_timeseries.csv")
    parser.add_argument("--chart", default="turbidity_chart.png")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.in_dir, "ndti_*.tif")))
    if not files:
        print(f"No files found in {args.in_dir}/ — did the NDTI pull finish?")
        return

    pattern = re.compile(r"ndti_(?:avg_)?(\d{4})")

    rows = []
    for path in files:
        m = pattern.search(os.path.basename(path))
        if not m:
            print(f"  Skipping (unrecognized filename): {path}")
            continue
        year = int(m.group(1))

        try:
            stats = compute_mean_ndti(path)
            stats["year"] = year
            stats["file"] = os.path.basename(path)
            rows.append(stats)
            print(f"{year}: mean NDTI {stats['mean_ndti']:.4f}")
        except Exception as e:
            print(f"  FAILED on {path}: {e}")

    if not rows:
        print("Nothing computed — check the input files.")
        return

    rows.sort(key=lambda r: r["year"])

    with open(args.out, "w") as f:
        f.write("year,mean_ndti,median_ndti,file\n")
        for r in rows:
            f.write(f"{r['year']},{r['mean_ndti']:.4f},{r['median_ndti']:.4f},{r['file']}\n")
    print(f"\nCSV written: {args.out}")

    years = [r["year"] for r in rows]
    means = [r["mean_ndti"] for r in rows]

    plt.figure(figsize=(10, 5))
    plt.plot(years, means, marker="o", color="brown")
    plt.title("East Kolkata Wetlands — Mean NDTI (Water Turbidity Proxy), 2000-2026")
    plt.xlabel("Year")
    plt.ylabel("Mean NDTI (higher = more turbid)")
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
