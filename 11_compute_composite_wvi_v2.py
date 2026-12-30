"""
Operation Salt Lake — Composite WVI, Version 2 (Distance-from-Normal)
================================================================================
Version 1 (compute_composite_wvi.py) treated water extent monotonically
(less water = more vulnerable), which caused 2003 — a documented flood
year — to score as the LEAST vulnerable year in the whole series. That's
wrong: a flood spike is itself a vulnerability signal, not a sign of
wetland health.

This version fixes that by treating water extent as a "sweet spot"
variable: vulnerability is scored by how far a year's water extent is
from the historical MEDIAN, in EITHER direction. Too little water
(drought/shrinkage) and too much water (flood) both count as
vulnerable; only years close to the typical/normal extent score as
healthy.

The other 3 indicators (vegetation, turbidity, encroachment) remain
monotonic, since "sweet spot" framing doesn't apply to them the same
way — less vegetation, more turbidity, more encroachment are still
straightforwardly worse under any reasonable interpretation.

BOTH versions should be reported side by side in the paper, not one
replacing the other — see methodology Section 10-11 for why.

Run:
    python compute_composite_wvi_v2.py
"""
import argparse
import pandas as pd
import matplotlib.pyplot as plt


def normalize(series: pd.Series) -> pd.Series:
    return (series - series.min()) / (series.max() - series.min())


def distance_from_normal(series: pd.Series) -> pd.Series:
    """
    Scores vulnerability as distance from the historical median,
    normalized 0-1. A year exactly at the median gets 0 (least
    vulnerable); the year furthest from the median (in either
    direction) gets close to 1.
    """
    median = series.median()
    distance = (series - median).abs()
    return normalize(distance)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--water", default="wetland_area_timeseries.csv")
    parser.add_argument("--veg", default="vegetation_health_timeseries.csv")
    parser.add_argument("--turbidity", default="turbidity_timeseries.csv")
    parser.add_argument("--encroachment", default="encroachment_timeseries.csv")
    parser.add_argument("--out", default="composite_wvi_v2_timeseries.csv")
    parser.add_argument("--chart", default="composite_wvi_v2_chart.png")
    parser.add_argument("--compare-chart", default="wvi_v1_vs_v2_comparison.png")
    args = parser.parse_args()

    water = pd.read_csv(args.water)[["year", "water_pct"]]
    veg = pd.read_csv(args.veg)[["year", "mean_ndvi"]]
    turb = pd.read_csv(args.turbidity)[["year", "mean_ndti"]]
    enc = pd.read_csv(args.encroachment)[["year", "built_up_pct"]]

    df = water.merge(veg, on="year").merge(turb, on="year").merge(enc, on="year")
    print(f"Years with complete data: {len(df)} ({df['year'].min()}-{df['year'].max()})")

    # V1 (monotonic) — kept for the side-by-side comparison chart
    df["water_norm_v1"] = normalize(-df["water_pct"])
    df["veg_norm"] = normalize(-df["mean_ndvi"])
    df["turb_norm"] = normalize(df["mean_ndti"])
    df["enc_norm"] = normalize(df["built_up_pct"])
    df["WVI_v1"] = df[["water_norm_v1", "veg_norm", "turb_norm", "enc_norm"]].mean(axis=1)

    # V2 — water extent now scored by distance from the historical median
    df["water_norm_v2"] = distance_from_normal(df["water_pct"])
    df["WVI_v2"] = df[["water_norm_v2", "veg_norm", "turb_norm", "enc_norm"]].mean(axis=1)

    df.to_csv(args.out, index=False)
    print(f"\nCSV written: {args.out}")
    print(df[["year", "WVI_v1", "WVI_v2"]].to_string(index=False))

    # Highlight what changed for 2003 specifically, if present
    if 2003 in df["year"].values:
        row = df[df["year"] == 2003].iloc[0]
        print(f"\n2003 check — V1: {row['WVI_v1']:.3f}, V2: {row['WVI_v2']:.3f}")
        print("(V2 should now show 2003 as MORE vulnerable, matching the individual indicators)")

    # Chart: V2 alone
    plt.figure(figsize=(10, 5))
    plt.plot(df["year"], df["WVI_v2"], marker="o", color="darkorange")
    plt.title("East Kolkata Wetlands — Composite WVI v2 (Distance-from-Normal Water), 2000-2025")
    plt.xlabel("Year")
    plt.ylabel("WVI (0 = least vulnerable, 1 = most vulnerable)")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(args.chart, dpi=150)
    print(f"\nV2 chart written: {args.chart}")

    # Chart: V1 vs V2 side by side, so the 2003 correction is visible
    plt.figure(figsize=(11, 5))
    plt.plot(df["year"], df["WVI_v1"], marker="o", label="V1 (monotonic water)", color="darkred", alpha=0.7)
    plt.plot(df["year"], df["WVI_v2"], marker="s", label="V2 (distance-from-normal water)", color="darkorange", alpha=0.7)
    plt.title("Composite WVI — V1 vs V2 Comparison")
    plt.xlabel("Year")
    plt.ylabel("WVI")
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(args.compare_chart, dpi=150)
    print(f"Comparison chart written: {args.compare_chart}")


if __name__ == "__main__":
    main()
