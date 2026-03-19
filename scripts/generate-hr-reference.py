#!/usr/bin/env python3
"""Generate HR diagram reference data from Hipparcos catalog.

Queries VizieR for Hipparcos stars with good parallax (>5 mas),
computes absolute magnitudes, and produces a 2D density grid
for the heatmap background in the HR diagram.

Output: frontend/src/modules/cosmic-queries/data/hr-reference.json
"""

import json
import sys
from pathlib import Path

import numpy as np

try:
    from astroquery.vizier import Vizier
except ImportError:
    print("[ERROR] astroquery not installed. Run: pip install astroquery")
    sys.exit(1)


def fetch_hipparcos() -> tuple[np.ndarray, np.ndarray]:
    """Fetch Hipparcos data from VizieR: B-V color index and absolute magnitude."""
    print("[INFO] Querying VizieR for Hipparcos catalog (I/239/hip_main)...")
    v = Vizier(
        columns=["Vmag", "Plx", "B-V"],
        row_limit=-1,
        column_filters={"Plx": ">5"},  # parallax > 5 mas -> d < 200 pc
    )
    result = v.get_catalogs("I/239/hip_main")

    if not result:
        print("[ERROR] No data returned from VizieR")
        sys.exit(1)

    table = result[0]
    print(f"[INFO] Retrieved {len(table)} rows")

    vmag = np.array(table["Vmag"], dtype=float)
    plx = np.array(table["Plx"], dtype=float)
    bv = np.array(table["B-V"], dtype=float)

    # Filter NaN values
    valid = np.isfinite(vmag) & np.isfinite(plx) & np.isfinite(bv) & (plx > 0)
    vmag = vmag[valid]
    plx = plx[valid]
    bv = bv[valid]

    # Compute absolute magnitude: M = m - 5*log10(1000/plx) + 5
    # = m + 5*log10(plx) - 10 + 5 = m + 5*log10(plx) - 5
    abs_mag = vmag + 5 * np.log10(plx / 1000) + 5

    print(f"[INFO] {len(bv)} valid stars after filtering")
    print(f"[INFO] B-V range: [{bv.min():.2f}, {bv.max():.2f}]")
    print(f"[INFO] Abs Mag range: [{abs_mag.min():.2f}, {abs_mag.max():.2f}]")

    return bv, abs_mag


def compute_density_grid(
    bv: np.ndarray,
    abs_mag: np.ndarray,
    x_bins: int = 100,
    y_bins: int = 100,
) -> dict:
    """Compute 2D histogram density grid."""
    x_range = (float(np.percentile(bv, 1)), float(np.percentile(bv, 99)))
    y_range = (float(np.percentile(abs_mag, 1)), float(np.percentile(abs_mag, 99)))

    grid, x_edges, y_edges = np.histogram2d(
        bv, abs_mag,
        bins=[x_bins, y_bins],
        range=[x_range, y_range],
    )

    # Normalize to [0, 1]
    max_val = grid.max()
    if max_val > 0:
        grid = grid / max_val

    return {
        "grid": grid.tolist(),
        "xRange": [float(x_edges[0]), float(x_edges[-1])],
        "yRange": [float(y_edges[0]), float(y_edges[-1])],
    }


def main():
    bv, abs_mag = fetch_hipparcos()
    data = compute_density_grid(bv, abs_mag)

    output_path = Path(__file__).parent.parent / "frontend" / "src" / "modules" / "cosmic-queries" / "data" / "hr-reference.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(data, f, separators=(",", ":"))

    size_kb = output_path.stat().st_size / 1024
    print(f"[OK] Saved to {output_path} ({size_kb:.1f} KB)")
    print(f"[INFO] Grid size: {len(data['grid'])}x{len(data['grid'][0])}")
    print(f"[INFO] X range (B-V): {data['xRange']}")
    print(f"[INFO] Y range (Abs Mag): {data['yRange']}")


if __name__ == "__main__":
    main()
