"""
Operation Salt Lake — Composite Wetland Vulnerability Index (WVI)
================================================================================
Combines the 4 completed indicators (water extent, vegetation health,
turbidity, built-up encroachment) into ONE composite score per year,
while keeping all 4 individual indicators fully visible in the output
— nothing is hidden or blurred together, the composite is an ADDITION
to the 4 separate charts, not a replacement for them.

METHOD — why equal-weighted normalized average, not invented weights:
Each indicator is on a completely different scale (percentages, raw
NDVI/NDTI values). To combine them fairly:
  1. Normalize each indicator to a 0-1 scale (min-max normalization
     across the 26-year period) so no single indicator dominates just
     because its raw numbers happen to be bigger.
  2. Average the 4 normalized values with EQUAL weight (25% each).

This is the most transparent, least-arbitrary combination method
available without a literature-backed reason to weight one indicator
more than another. It is explicitly NOT claimed to be the objectively
"correct" weighting — just the simplest defensible baseline. This
should be stated plainly in the write-up, not hidden.

DIRECTION OF "VULNERABILITY":
Higher composite score = MORE vulnerable (worse condition). To make
this consistent, each indicator is oriented so that a HIGHER
normalized value means WORSE wetland condition:
  - Water extent:      higher water% during dry season can indicate
                        either healthy wetland OR flood damage,
                        context-dependent — see note below
  - Vegetation health:  LOWER NDVI = worse (less healthy vegetation)
                        -> inverted so higher score = more vulnerable
  - Turbidity:          HIGHER NDTI = worse (more sediment/pollution)
                        -> used as-is
  - Encroachment:       HIGHER built-up% = worse (more habitat loss)
                        -> used as-is

IMPORTANT CAVEAT on water extent's direction: unlike the other three,
"more water" is NOT straightforwardly "more vulnerable" for a wetland
— water extent naturally fluctuates and a healthy wetland needs water.
This script defaults to treating LOWER water extent as more vulnerable
(a shrinking wetland is the conventional degradation signal), but this
is a judgment call, not a settled fact — flag this explicitly in the
paper as an assumption, and consider showing results both ways if
there's time.

Run:
    python compute_composite_wvi.py
(reads all 4 existing timeseries CSVs from the current directory —
run this from the folder containing wetland_area_timeseries.csv,
vegetation_health_timeseries.csv, turbidity_timeseries.csv,
encroachment_timeseries.csv)
"""
import argparse
import pandas as pd
import matplotlib.pyplot as plt


def normalize(series: pd.Series) -> pd.Series:
    """Min-max normalize to 0-1 range."""
    return (series - series.min()) / (series.max() - series.min())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--water", default="wetland_area_timeseries.csv")
    parser.add_argument("--veg", default="vegetation_health_timeseries.csv")
    parser.add_argument("--turbidity", default="turbidity_timeseries.csv")
    parser.add_argument("--encroachment", default="encroachment_timeseries.csv")
    parser.add_argument("--out", default="composite_wvi_timeseries.csv")
    parser.add_argument("--chart", default="composite_wvi_chart.png")
    parser.add_argument("--panel-chart", default="all_indicators_panel.png")
    args = parser.parse_args()

    water = pd.read_csv(args.water)[["year", "water_pct"]]
    veg = pd.read_csv(args.veg)[["year", "mean_ndvi"]]
    turb = pd.read_csv(args.turbidity)[["year", "mean_ndti"]]
    enc = pd.read_csv(args.encroachment)[["year", "built_up_pct"]]

    # merge on year — only years present in ALL FOUR datasets are used,
    # so the composite is never computed from partial/missing data
    df = water.merge(veg, on="year").merge(turb, on="year").merge(enc, on="year")
    print(f"Years with complete data across all 4 indicators: {len(df)} "
          f"({df['year'].min()}-{df['year'].max()})")

    # normalize each, orienting so higher = more vulnerable
    df["water_norm"] = normalize(-df["water_pct"])       # lower water = more vulnerable (see caveat above)
    df["veg_norm"] = normalize(-df["mean_ndvi"])          # lower NDVI = more vulnerable
    df["turb_norm"] = normalize(df["mean_ndti"])          # higher turbidity = more vulnerable
    df["enc_norm"] = normalize(df["built_up_pct"])        # higher built-up = more vulnerable

    df["WVI"] = df[["water_norm", "veg_norm", "turb_norm", "enc_norm"]].mean(axis=1)

    df.to_csv(args.out, index=False)
    print(f"\nCSV written: {args.out}")
    print(df[["year", "WVI"]].to_string(index=False))

    # Chart 1: the composite score alone
    plt.figure(figsize=(10, 5))
    plt.plot(df["year"], df["WVI"], marker="o", color="darkred")
    plt.title("East Kolkata Wetlands — Composite Wetland Vulnerability Index, 2000-2025")
    plt.xlabel("Year")
    plt.ylabel("WVI (0 = least vulnerable, 1 = most vulnerable)")
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.savefig(args.chart, dpi=150)
    print(f"Composite chart written: {args.chart}")

    # Chart 2: all 4 indicators + composite, as separate panels —
    # nothing hidden, everything visible alongside the summary score
    fig, axes = plt.subplots(3, 2, figsize=(13, 12))
    axes = axes.flatten()

    axes[0].plot(df["year"], df["water_pct"], marker="o", color="steelblue")
    axes[0].set_title("Water Extent (%)")
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(df["year"], df["mean_ndvi"], marker="o", color="green")
    axes[1].set_title("Vegetation Health (mean NDVI)")
    axes[1].grid(True, alpha=0.3)

    axes[2].plot(df["year"], df["mean_ndti"], marker="o", color="brown")
    axes[2].set_title("Turbidity (mean NDTI)")
    axes[2].grid(True, alpha=0.3)

    axes[3].plot(df["year"], df["built_up_pct"], marker="o", color="gray")
    axes[3].set_title("Built-up Land (%)")
    axes[3].grid(True, alpha=0.3)

    axes[4].plot(df["year"], df["WVI"], marker="o", color="darkred", linewidth=2)
    axes[4].set_title("Composite WVI (all 4, equal-weighted)")
    axes[4].grid(True, alpha=0.3)

    axes[5].axis("off")  # empty panel, keeps the grid tidy

    fig.suptitle("East Kolkata Wetlands — All Indicators + Composite, 2000-2025", fontsize=14)
    plt.tight_layout()
    plt.savefig(args.panel_chart, dpi=150)
    print(f"Full panel chart written: {args.panel_chart}")


if __name__ == "__main__":
    main()
