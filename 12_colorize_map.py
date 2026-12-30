"""
Operation Salt Lake — Colorize a single-band GeoTIFF for the paper
================================================================================
Your GeoTIFFs are single-band arrays of numbers (one NDWI/NDVI/etc.
value per pixel), so opening them in a normal image viewer just shows
grayscale. This script applies a colormap for visualization ONLY —
it does not change your underlying data at all, just how it's drawn
as a picture for a figure in your paper.

Colormap choice depends on the index:
    NDWI (water)         -> 'Blues'   (light = less water, dark blue = more water)
    NDVI (vegetation)    -> 'RdYlGn'  (red = unhealthy, green = healthy)
    NDTI (turbidity)     -> 'YlOrBr'  (light = clear, dark = turbid)
    NDBI (built-up)      -> 'Greys'   (light = natural, dark = built-up)
These are just visually intuitive choices, not a scientific rule —
feel free to pick different ones if you prefer.

Run (single file):
    python colorize_map.py --in ndwi_averaged/ndwi_avg_2003.tif --index ndwi --out map_2003_ndwi.png

Run (side-by-side comparison, e.g. normal year vs 2003 flood year):
    python colorize_map.py --in ndwi_averaged/ndwi_avg_2002.tif --compare ndwi_averaged/ndwi_avg_2003.tif --index ndwi --out compare_2002_vs_2003.png
"""
import argparse
import numpy as np
import rasterio
import matplotlib.pyplot as plt

COLORMAPS = {
    "ndwi": "Blues",
    "ndvi": "RdYlGn",
    "ndti": "YlOrBr",
    "ndbi": "Greys",
}


def load_raster(path):
    with rasterio.open(path) as src:
        arr = src.read(1)
    return arr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="in_path", required=True, help="Path to the GeoTIFF to visualize")
    parser.add_argument("--compare", default=None, help="Optional second GeoTIFF for a side-by-side comparison")
    parser.add_argument("--index", required=True, choices=["ndwi", "ndvi", "ndti", "ndbi"])
    parser.add_argument("--out", default="map_output.png")
    parser.add_argument("--label1", default=None, help="Label for the first map (e.g. a year)")
    parser.add_argument("--label2", default=None, help="Label for the second map, if using --compare")
    args = parser.parse_args()

    cmap = COLORMAPS[args.index]
    arr1 = load_raster(args.in_path)

    if args.compare:
        arr2 = load_raster(args.compare)
        # use the SAME color scale for both maps so they're honestly
        # comparable side by side — not two independently-stretched scales
        vmin = min(np.nanmin(arr1), np.nanmin(arr2))
        vmax = max(np.nanmax(arr1), np.nanmax(arr2))

        fig, axes = plt.subplots(1, 2, figsize=(12, 5))
        im0 = axes[0].imshow(arr1, cmap=cmap, vmin=vmin, vmax=vmax)
        axes[0].set_title(args.label1 or "Map 1")
        axes[0].axis("off")

        im1 = axes[1].imshow(arr2, cmap=cmap, vmin=vmin, vmax=vmax)
        axes[1].set_title(args.label2 or "Map 2")
        axes[1].axis("off")

        fig.colorbar(im1, ax=axes, shrink=0.7, label=args.index.upper())
        plt.savefig(args.out, dpi=150, bbox_inches="tight")
        print(f"Comparison map written: {args.out}")
    else:
        plt.figure(figsize=(7, 6))
        im = plt.imshow(arr1, cmap=cmap)
        plt.title(args.label1 or args.index.upper())
        plt.axis("off")
        plt.colorbar(im, label=args.index.upper())
        plt.savefig(args.out, dpi=150, bbox_inches="tight")
        print(f"Map written: {args.out}")


if __name__ == "__main__":
    main()
