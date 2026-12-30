"""
Operation Salt Lake — Indicator 4: Turn NDBI photos into an encroachment number
================================================================================
Same pattern as Indicators 2 and 3. Mean NDBI across the scene each
year IS the metric — higher mean = more built-up/urbanized land
within the study area that year.

Also tracks "clearly built-up %" (NDBI > 0 is a common loose cutoff)
as a second, more interpretable number alongside the raw mean.

Run:
    python compute_encroachment.py --in-dir ndbi_averaged
"""
import argparse
import glob
import os
import re
import numpy as np
import rasterio
import matplotlib.pyplot as plt


def compute_mean_ndbi(path: str) -> dict:
    with rasterio.open(path) as src:
        ndbi = src.read(1)

    valid = ~np.isnan(ndbi)
    valid_pixels = int(valid.sum())
    mean_ndbi = float(np.nanmean(ndbi))
    median_ndbi = float(np.nanmedian(ndbi))
    built_up_frac = float(np.sum((ndbi > 0) & valid) / valid_pixels) if valid_pixels else float("nan")

    return {
        "mean_ndbi": mean_ndbi,
        "median_ndbi": median_ndbi,
        "built_up_pct": built_up_frac * 100,
        "valid_pixels": valid_pixels,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in-dir", default="ndbi_averaged")
    parser.add_argument("--out", default="encroachment_timeseries.csv")
    parser.add_argument("--chart", default="encroachment_chart.png")
    args = parser.parse_args()

    files = sorted(glob.glob(os.path.join(args.in_dir, "ndbi_*.tif")))
    if not files:
        print(f"No files found in {args.in_dir}/ — did the NDBI pull finish?")
        return

    pattern = re.compile(r"ndbi_(?:avg_)?(\d{4})")

    rows = []
    for path in files:
        m = pattern.search(os.path.basename(path))
        if not m:
            print(f"  Skipping (unrecognized filename): {path}")
            continue
        year = int(m.group(1))

        try:
            stats = compute_mean_ndbi(path)
            stats["year"] = year
            stats["file"] = os.path.basename(path)
            rows.append(stats)
            print(f"{year}: mean NDBI {stats['mean_ndbi']:.4f}, "
                  f"{stats['built_up_pct']:.1f}% built-up")
        except Exception as e:
            print(f"  FAILED on {path}: {e}")

    if not rows:
        print("Nothing computed — check the input files.")
        return

    rows.sort(key=lambda r: r["year"])

    with open(args.out, "w") as f:
        f.write("year,mean_ndbi,median_ndbi,built_up_pct,file\n")
        for r in rows:
            f.write(f"{r['year']},{r['mean_ndbi']:.4f},{r['median_ndbi']:.4f},"
                     f"{r['built_up_pct']:.2f},{r['file']}\n")
    print(f"\nCSV written: {args.out}")

    years = [r["year"] for r in rows]
    built_up = [r["built_up_pct"] for r in rows]

    plt.figure(figsize=(10, 5))
    plt.plot(years, built_up, marker="o", color="gray")
    plt.title("East Kolkata Wetlands — Built-up Land %, 2000-2026")
    plt.xlabel("Year")
    plt.ylabel("Built-up land (% of scene, NDBI > 0)")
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
