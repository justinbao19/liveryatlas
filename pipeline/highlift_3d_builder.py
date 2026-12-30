#!/usr/bin/env python3
"""
LiveryAtlas v9.0 Ruled-Trapezoid 3D High-Lift Devices & Spoilers Engine
=======================================================================
Replaces naive vertex-slicing with a mathematically guaranteed, outlier-immune
**piecewise-linear ruled-trapezoid wing planform solver** across all 25 airframes:
  1. Strictly excludes engine nacelles, pylons, fuselage fairings, tailplanes & winglets.
  2. Fits two continuous straight-edge wing bays per side (`[x_root -> x_kink]` Yehudi inboard
     and `[x_kink -> x_tip]` tapered swept outboard) using robust median slopes — making
     zig-zag W-flaps and flying vertical V-slat tent spikes **mathematically impossible**.
  3. Sculpts true physical closed airfoil sections:
     - Single-slotted **Fowler Flaps** (`FlapInb`, `FlapOutb`) with rounded bullnose leading edge,
       cambered airfoil body, sharp trailing edge, end-cap ribs, recessed Fowler track arms,
       and dropped-hinge aft/downward translation creating a crisp daylight Fowler slot.
     - Crescent C-section **Leading-Edge Slats** (`Slat0`, `Slat1`, omitted on slatless `AT72`,
       split cleanly around engine pylons on wing-mounted jets) with anti-ice duralumin nose,
       concave rear cove, and curved steel roller slat tracks.
     - Uniform rear-spar **Multi-Panel Spoilers** (`SpoilerInb` ground, `SpoilerOutb` flight)
       with chrome hydraulic actuator rods & recessed titanium wing-box bays.
"""

import math
from airframe_3d_refinement import _norm3


MAT_WING_UV      = 0
MAT_CHROME_TRACK = 6
MAT_ALLOY_RIB    = 7
MAT_DARK_COVE    = 8
MAT_SLAT_METAL   = 10
MAT_TITANIUM_BAY = 11


# ---------------------------------------------------------------------------
# Fact-Researched Official FCOM Flap/Slat Detent & Angle Schedules (All 25 Models)
# ---------------------------------------------------------------------------
def get_fcom_highlift_schedule(code):
    if code in ("A359", "A35K"):
        return {
            "system": "Airbus A350 SFCC Adaptive Dropped-Hinge Flap (ADHF)",
            "transitDegPerSec": 2.2,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 52.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 18.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD"},
                {"label": "1+F",  "slatDeg": 18.0, "flapDeg": 8.0,  "fowler": 0.44, "usage": "T.O"},
                {"label": "2",    "slatDeg": 21.0, "flapDeg": 16.0, "fowler": 0.68, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 24.0, "flapDeg": 22.0, "fowler": 0.84, "usage": "APPR / LDG"},
                {"label": "FULL", "slatDeg": 27.0, "flapDeg": 34.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code == "A388":
        return {
            "system": "Airbus A380 SFCC Slotted Fowler High-Lift",
            "transitDegPerSec": 2.0,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 55.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 20.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD"},
                {"label": "1+F",  "slatDeg": 20.0, "flapDeg": 8.0,  "fowler": 0.45, "usage": "T.O"},
                {"label": "2",    "slatDeg": 20.0, "flapDeg": 17.0, "fowler": 0.72, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 23.0, "flapDeg": 26.0, "fowler": 0.88, "usage": "APPR / LDG"},
                {"label": "FULL", "slatDeg": 26.0, "flapDeg": 33.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code in ("A339", "A333", "A332", "A346"):
        return {
            "system": "Airbus A330/A340 FCOM SFCC Fowler High-Lift",
            "transitDegPerSec": 2.2,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 50.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 16.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD (240kt)"},
                {"label": "1+F",  "slatDeg": 16.0, "flapDeg": 8.0,  "fowler": 0.44, "usage": "T.O (215kt)"},
                {"label": "2",    "slatDeg": 20.0, "flapDeg": 14.0, "fowler": 0.68, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 23.0, "flapDeg": 22.0, "fowler": 0.85, "usage": "APPR / LDG"},
                {"label": "FULL", "slatDeg": 23.0, "flapDeg": 32.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code == "A321":
        return {
            "system": "Airbus A321 Double-Slotted Fowler Flap (25° Max)",
            "transitDegPerSec": 2.4,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 50.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 18.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD"},
                {"label": "1+F",  "slatDeg": 18.0, "flapDeg": 10.0, "fowler": 0.46, "usage": "T.O"},
                {"label": "2",    "slatDeg": 22.0, "flapDeg": 14.0, "fowler": 0.70, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 22.0, "flapDeg": 21.0, "fowler": 0.86, "usage": "APPR / LDG"},
                {"label": "FULL", "slatDeg": 27.0, "flapDeg": 25.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code in ("A320", "A319"):
        return {
            "system": "Airbus A320 Family SFCC Single-Slotted Fowler",
            "transitDegPerSec": 2.6,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 50.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 18.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD"},
                {"label": "1+F",  "slatDeg": 18.0, "flapDeg": 10.0, "fowler": 0.46, "usage": "T.O"},
                {"label": "2",    "slatDeg": 22.0, "flapDeg": 15.0, "fowler": 0.70, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 22.0, "flapDeg": 20.0, "fowler": 0.84, "usage": "APPR"},
                {"label": "FULL", "slatDeg": 27.0, "flapDeg": 35.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code == "C919":
        return {
            "system": "COMAC C919 FBW High-Lift Fowler & Slat System",
            "transitDegPerSec": 2.5,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 52.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 18.0, "flapDeg": 0.0,  "fowler": 0.04, "usage": "HOLD"},
                {"label": "1+F",  "slatDeg": 18.0, "flapDeg": 12.0, "fowler": 0.48, "usage": "T.O"},
                {"label": "2",    "slatDeg": 22.0, "flapDeg": 18.0, "fowler": 0.72, "usage": "T.O / APPR"},
                {"label": "3",    "slatDeg": 24.0, "flapDeg": 25.0, "fowler": 0.86, "usage": "APPR / LDG"},
                {"label": "FULL", "slatDeg": 27.0, "flapDeg": 36.0, "fowler": 1.00, "usage": "LANDING"},
            ],
        }
    if code == "A223":
        return {
            "system": "Airbus A220 / CSeries 6-Detent Electronic Skew-Protected Flaps",
            "transitDegPerSec": 2.6,
            "hasSlats": True,
            "maxSpoilerFltDeg": 34.0,
            "maxSpoilerGndDeg": 52.0,
            "detents": [
                {"label": "0", "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1", "slatDeg": 15.0, "flapDeg": 5.0,  "fowler": 0.35, "usage": "HOLD / T.O"},
                {"label": "2", "slatDeg": 18.0, "flapDeg": 12.0, "fowler": 0.56, "usage": "T.O"},
                {"label": "3", "slatDeg": 22.0, "flapDeg": 18.0, "fowler": 0.74, "usage": "T.O / APPR"},
                {"label": "4", "slatDeg": 25.0, "flapDeg": 25.0, "fowler": 0.88, "usage": "APPR / LDG"},
                {"label": "5", "slatDeg": 27.0, "flapDeg": 35.0, "fowler": 1.00, "usage": "FULL LDG"},
            ],
        }
    if code in ("B739", "B738"):
        return {
            "system": "Boeing 737NG/MAX 9-Detent Double-Slotted Fowler & Auto-Slat",
            "transitDegPerSec": 2.5,
            "hasSlats": True,
            "maxSpoilerFltDeg": 34.0,
            "maxSpoilerGndDeg": 56.0,
            "detents": [
                {"label": "UP", "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",  "slatDeg": 15.0, "flapDeg": 3.0,  "fowler": 0.32, "usage": "T.O / MANEUVER"},
                {"label": "2",  "slatDeg": 15.0, "flapDeg": 5.0,  "fowler": 0.44, "usage": "T.O"},
                {"label": "5",  "slatDeg": 15.0, "flapDeg": 10.0, "fowler": 0.58, "usage": "T.O"},
                {"label": "10", "slatDeg": 25.0, "flapDeg": 14.0, "fowler": 0.68, "usage": "APPROACH"},
                {"label": "15", "slatDeg": 25.0, "flapDeg": 19.0, "fowler": 0.78, "usage": "T.O / G.A"},
                {"label": "25", "slatDeg": 25.0, "flapDeg": 26.0, "fowler": 0.88, "usage": "APPROACH"},
                {"label": "30", "slatDeg": 25.0, "flapDeg": 32.0, "fowler": 0.95, "usage": "STD LANDING"},
                {"label": "40", "slatDeg": 25.0, "flapDeg": 40.0, "fowler": 1.00, "usage": "SHORT-FIELD LDG"},
            ],
        }
    if code in ("B789", "B788", "B78X"):
        return {
            "system": "Boeing 787 Dreamliner Variable-Camber Fowler & Spoil-Droop",
            "transitDegPerSec": 2.2,
            "hasSlats": True,
            "maxSpoilerFltDeg": 36.0,
            "maxSpoilerGndDeg": 55.0,
            "detents": [
                {"label": "UP", "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",  "slatDeg": 16.0, "flapDeg": 0.0,  "fowler": 0.05, "usage": "SLATS ONLY"},
                {"label": "5",  "slatDeg": 16.0, "flapDeg": 6.0,  "fowler": 0.48, "usage": "STD T.O"},
                {"label": "10", "slatDeg": 16.0, "flapDeg": 11.0, "fowler": 0.60, "usage": "T.O"},
                {"label": "15", "slatDeg": 18.0, "flapDeg": 16.0, "fowler": 0.72, "usage": "T.O / APPR"},
                {"label": "20", "slatDeg": 18.0, "flapDeg": 21.0, "fowler": 0.84, "usage": "HEAVY T.O / APPR"},
                {"label": "25", "slatDeg": 26.0, "flapDeg": 26.0, "fowler": 0.92, "usage": "LANDING"},
                {"label": "30", "slatDeg": 26.0, "flapDeg": 33.0, "fowler": 1.00, "usage": "FULL LANDING"},
            ],
        }
    if code in ("B748", "B744"):
        return {
            "system": "Boeing 747 Slotted Fowler Flaps & Variable-Camber Krueger LE",
            "transitDegPerSec": 2.0,
            "hasSlats": True,
            "maxSpoilerFltDeg": 35.0,
            "maxSpoilerGndDeg": 54.0,
            "detents": [
                {"label": "UP", "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",  "slatDeg": 18.0, "flapDeg": 0.0,  "fowler": 0.05, "usage": "LE FLAPS ONLY"},
                {"label": "5",  "slatDeg": 18.0, "flapDeg": 6.0,  "fowler": 0.46, "usage": "MANEUVER"},
                {"label": "10", "slatDeg": 22.0, "flapDeg": 11.0, "fowler": 0.64, "usage": "STD T.O"},
                {"label": "20", "slatDeg": 25.0, "flapDeg": 21.0, "fowler": 0.82, "usage": "HEAVY T.O / APPR"},
                {"label": "25", "slatDeg": 26.0, "flapDeg": 27.0, "fowler": 0.92, "usage": "LANDING"},
                {"label": "30", "slatDeg": 26.0, "flapDeg": 34.0, "fowler": 1.00, "usage": "FULL LANDING"},
            ],
        }
    if code in ("B77W", "B763", "B752"):
        return {
            "system": f"Boeing {code} Slotted Fowler High-Lift & Sealed/Gapped Slats",
            "transitDegPerSec": 2.2,
            "hasSlats": True,
            "maxSpoilerFltDeg": 36.0,
            "maxSpoilerGndDeg": 55.0,
            "detents": [
                {"label": "UP", "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",  "slatDeg": 17.0, "flapDeg": 0.0,  "fowler": 0.05, "usage": "SLATS ONLY"},
                {"label": "5",  "slatDeg": 17.0, "flapDeg": 6.0,  "fowler": 0.48, "usage": "STD T.O"},
                {"label": "15", "slatDeg": 19.0, "flapDeg": 16.0, "fowler": 0.72, "usage": "T.O / APPR"},
                {"label": "20", "slatDeg": 20.0, "flapDeg": 21.0, "fowler": 0.84, "usage": "HEAVY T.O / APPR"},
                {"label": "25", "slatDeg": 27.0, "flapDeg": 26.0, "fowler": 0.93, "usage": "LANDING"},
                {"label": "30", "slatDeg": 27.0, "flapDeg": 33.0, "fowler": 1.00, "usage": "FULL LANDING"},
            ],
        }
    if code == "E190":
        return {
            "system": "Embraer E190 FCOM Double-Slotted Fowler & 2-Stage Slats",
            "transitDegPerSec": 2.7,
            "hasSlats": True,
            "maxSpoilerFltDeg": 32.0,
            "maxSpoilerGndDeg": 50.0,
            "detents": [
                {"label": "0",    "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",    "slatDeg": 15.0, "flapDeg": 7.0,  "fowler": 0.42, "usage": "T.O / HOLD"},
                {"label": "2",    "slatDeg": 15.0, "flapDeg": 10.0, "fowler": 0.56, "usage": "STD T.O"},
                {"label": "3",    "slatDeg": 15.0, "flapDeg": 20.0, "fowler": 0.76, "usage": "APPROACH"},
                {"label": "4",    "slatDeg": 25.0, "flapDeg": 20.0, "fowler": 0.78, "usage": "SHORT T.O / G.A"},
                {"label": "5",    "slatDeg": 25.0, "flapDeg": 20.0, "fowler": 0.80, "usage": "LANDING (CAT II)"},
                {"label": "FULL", "slatDeg": 25.0, "flapDeg": 37.0, "fowler": 1.00, "usage": "STD LANDING"},
            ],
        }
    if code == "CRJ9":
        return {
            "system": "Bombardier CRJ900 Slotted Flaps & Leading-Edge Slats (45° Max)",
            "transitDegPerSec": 2.8,
            "hasSlats": True,
            "maxSpoilerFltDeg": 32.0,
            "maxSpoilerGndDeg": 48.0,
            "detents": [
                {"label": "0",  "slatDeg": 0.0,  "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
                {"label": "1",  "slatDeg": 20.0, "flapDeg": 0.0,  "fowler": 0.05, "usage": "SLATS ONLY"},
                {"label": "8",  "slatDeg": 20.0, "flapDeg": 8.0,  "fowler": 0.46, "usage": "STD T.O"},
                {"label": "20", "slatDeg": 20.0, "flapDeg": 20.0, "fowler": 0.74, "usage": "SHORT T.O / APPR"},
                {"label": "30", "slatDeg": 25.0, "flapDeg": 30.0, "fowler": 0.88, "usage": "APPROACH"},
                {"label": "45", "slatDeg": 25.0, "flapDeg": 45.0, "fowler": 1.00, "usage": "FULL LANDING"},
            ],
        }
    return {
        "system": "ATR 72-600 High-Wing Mechanical Single-Slotted Flaps (Slatless Wing)",
        "transitDegPerSec": 3.0,
        "hasSlats": False,
        "maxSpoilerFltDeg": 28.0,
        "maxSpoilerGndDeg": 42.0,
        "detents": [
            {"label": "0°",  "slatDeg": 0.0, "flapDeg": 0.0,  "fowler": 0.00, "usage": "CRUISE"},
            {"label": "15°", "slatDeg": 0.0, "flapDeg": 15.0, "fowler": 0.58, "usage": "TAKEOFF / APPR"},
            {"label": "30°", "slatDeg": 0.0, "flapDeg": 33.0, "fowler": 1.00, "usage": "FULL LANDING"},
        ],
    }


# ---------------------------------------------------------------------------
# Outlier-Immune Pure-Wing Trapezoid Planform Solver (ZERO Spikes / ZERO Zig-Zags!)
# ---------------------------------------------------------------------------
def _filter_pure_wing_tris(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta):
    x_min_wing = fus_radius * 1.15 + 0.03
    wing_tris = []
    for tri, fn in zip(prim_norm, prim_fns):
        # Strictly flat/shallow upper or lower wing skin (`|n_y| > 0.60`), excluding pylons/fairings/sharklets!
        if abs(fn[1]) < 0.60:
            continue
        pts = [p for p, _ in tri]
        xc = sum(p[0] for p in pts) / 3.0
        ax = abs(xc)
        yc = sum(p[1] for p in pts) / 3.0
        zc = sum(p[2] for p in pts) / 3.0
        if ax < x_min_wing or ax > max_x * 0.90:
            continue
        if zc < -0.45 * max_x:
            continue  # Exclude horizontal stabilizer
        if code == "AT72" and yc < 0.05:
            continue  # AT72 main wing is high wing
        if code == "CRJ9" and ax < 0.48 and zc < -0.22 and yc > -0.05:
            continue
        in_nacelle = False
        if code != "AT72":
            for eng in engines_meta:
                ex, ey = eng["intake"][0], eng["intake"][1]
                er = eng["radius"]
                if abs(xc - ex) < er * 1.28 and yc < ey + er * 1.18:
                    in_nacelle = True
                    break
        if not in_nacelle:
            wing_tris.append((tri, fn))
    return wing_tris


def _slice_raw_station(wing_tris, x_q):
    hits = []
    for tri, fn in wing_tris:
        xs = (tri[0][0][0], tri[1][0][0], tri[2][0][0])
        if min(xs) - 0.001 <= x_q <= max(xs) + 0.001:
            for a, b in ((0, 1), (1, 2), (2, 0)):
                pa, uva = tri[a]
                pb, uvb = tri[b]
                dx = pb[0] - pa[0]
                if (pa[0] - x_q) * (pb[0] - x_q) <= 0 and abs(dx) > 1e-6:
                    t = max(0.0, min(1.0, (x_q - pa[0]) / dx))
                    yh = pa[1] + t * (pb[1] - pa[1])
                    zh = pa[2] + t * (pb[2] - pa[2])
                    uvh = (uva[0] + t * (uvb[0] - uva[0]), uva[1] + t * (uvb[1] - uva[1]))
                    hits.append((yh, zh, uvh, fn))
    if len(hits) < 4:
        return None
    z_le = max(h[1] for h in hits)
    z_te = min(h[1] for h in hits)
    y_top = max(h[0] for h in hits)
    y_bot = min(h[0] for h in hits)
    if z_le - z_te < 0.08 or y_top - y_bot > 0.25:
        return None
    # Grab safe mid-wing upper/lower UV anchors at this slice
    up_h = max(hits, key=lambda h: h[0])
    lo_h = min(hits, key=lambda h: h[0])
    return {
        "x": abs(x_q),
        "zLE": z_le, "zTE": z_te,
        "yTop": y_top, "yBot": y_bot,
        "yMid": 0.5 * (y_top + y_bot),
        "thick": max(0.012, min(0.088, y_top - y_bot)),
        "uvTop": up_h[2], "uvBot": lo_h[2],
    }


def _fit_line_robust(pts_xy):
    """Median-slope (Theil-Sen) robust line fit `y = m*x + b` completely immune to single-station spikes."""
    if len(pts_xy) == 0:
        return 0.0, 0.0
    if len(pts_xy) == 1:
        return 0.0, pts_xy[0][1]
    slopes = []
    n = len(pts_xy)
    for i in range(n):
        for j in range(i + 1, n):
            dx = pts_xy[j][0] - pts_xy[i][0]
            if abs(dx) > 0.04:
                slopes.append((pts_xy[j][1] - pts_xy[i][1]) / dx)
    slopes.sort()
    m = slopes[len(slopes) // 2] if slopes else 0.0
    intercepts = sorted(y - m * x for x, y in pts_xy)
    b = intercepts[len(intercepts) // 2]
    return m, b


def _build_ruled_wing_model(code, wing_tris, side_s, x_root, x_kink, x_tip):
    """
    Fits a 100%-straight, mathematically continuous two-panel (inboard Yehudi + outboard swept taper)
    wing model for one wing half (`side_s = +1` Port / `-1` Starboard).
    """
    samples = []
    n_probe = 18
    for i in range(n_probe):
        xa = x_root + (x_tip - x_root) * (i / (n_probe - 1))
        st = _slice_raw_station(wing_tris, side_s * xa)
        if st is not None:
            samples.append(st)

    if len(samples) < 4:
        return None

    # Use clean outboard stations `[x_kink + 0.06 .. x_tip]` for rock-solid swept leading edge & dihedral!
    out_s = [s for s in samples if s["x"] >= x_kink + 0.05]
    if len(out_s) < 3:
        out_s = samples[len(samples) // 2:]

    m_le, b_le = _fit_line_robust([(s["x"], s["zLE"]) for s in samples])
    m_ytop, b_ytop = _fit_line_robust([(s["x"], s["yTop"]) for s in out_s])
    m_ybot, b_ybot = _fit_line_robust([(s["x"], s["yBot"]) for s in out_s])
    m_thk, b_thk = _fit_line_robust([(s["x"], s["thick"]) for s in samples])

    # Straight outboard trailing edge from `out_s`
    m_te_out, b_te_out = _fit_line_robust([(s["x"], s["zTE"]) for s in out_s])
    z_te_kink = m_te_out * x_kink + b_te_out

    # Straight inboard Yehudi trailing edge anchored continuously at `(x_kink, z_te_kink)`!
    in_s = [s for s in samples if s["x"] <= x_kink - 0.04]
    if in_s:
        z_te_root = sorted(s["zTE"] for s in in_s)[len(in_s) // 2]
        # Avoid unrealistic trailing-edge sweep anomalies at the root
        z_te_root = max(z_te_kink - 0.08, min(z_te_kink + 0.14, z_te_root))
    else:
        z_te_root = z_te_kink

    # Safe mid-wing UV anchor (guaranteed inside clean solid wing paint, never near fuselage/tail islands!)
    mid_st = min(out_s, key=lambda s: abs(s["x"] - 0.55 * (x_kink + x_tip)))
    safe_uv_top = mid_st["uvTop"]
    safe_uv_bot = mid_st["uvBot"]

    # Local Y centerline also smoothly fit from ALL samples (with dihedral continuity)
    m_ymid_all, b_ymid_all = _fit_line_robust([(s["x"], s["yMid"]) for s in samples])

    def eval_at(xa_abs):
        xa = max(x_root * 0.9, min(x_tip * 1.05, abs(xa_abs)))
        z_le = m_le * xa + b_le
        if xa <= x_kink:
            t_in = (xa - x_root) / max(0.05, x_kink - x_root)
            z_te = z_te_root + (z_te_kink - z_te_root) * max(0.0, min(1.0, t_in))
        else:
            z_te = m_te_out * xa + b_te_out
        chord = max(0.11, z_le - z_te)
        y_mid = m_ymid_all * xa + b_ymid_all
        # Smooth linear thickness taper (never spikes over pylons or wheel wells!)
        thk = max(0.014, min(0.075, m_thk * xa + b_thk))
        return {
            "x": side_s * xa,
            "xa": xa,
            "zLE": z_le,
            "zTE": z_te,
            "chord": chord,
            "yMid": y_mid,
            "thk": thk,
            "yTop": y_mid + 0.5 * thk,
            "yBot": y_mid - 0.5 * thk,
            "uvTop": safe_uv_top,
            "uvBot": safe_uv_bot,
        }

    return eval_at


# ---------------------------------------------------------------------------
# Mesh Emission Primitives (Outward-Verified Winding)
# ---------------------------------------------------------------------------
def _emit_quad(verts, idxs, p0, p1, p2, p3, nrm, uvs=None):
    if uvs is None:
        uvs = ((0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.5, 0.5))
    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    cx, cy, cz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    dot = cx * nrm[0] + cy * nrm[1] + cz * nrm[2]
    b = len(verts)
    for pt, uv in zip((p0, p1, p2, p3), uvs):
        verts.append((pt[0], pt[1], pt[2], nrm[0], nrm[1], nrm[2], uv[0], uv[1]))
    if dot >= 0:
        idxs.extend([b, b + 1, b + 2, b, b + 2, b + 3])
    else:
        idxs.extend([b, b + 3, b + 2, b, b + 2, b + 1])


def _emit_tri(verts, idxs, p0, p1, p2, nrm, uv=(0.5, 0.5)):
    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    cx, cy, cz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    dot = cx * nrm[0] + cy * nrm[1] + cz * nrm[2]
    b = len(verts)
    for pt in (p0, p1, p2):
        verts.append((pt[0], pt[1], pt[2], nrm[0], nrm[1], nrm[2], uv[0], uv[1]))
    if dot >= 0:
        idxs.extend([b, b + 1, b + 2])
    else:
        idxs.extend([b, b + 2, b + 1])


def _add_local_rod(verts, idxs, p0, p1, r, n_seg=6):
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-5:
        return
    ax, ay, az = dx / L, dy / L, dz / L
    tx, ty, tz = (1.0, 0.0, 0.0) if abs(ax) < 0.8 else (0.0, 1.0, 0.0)
    ux, uy, uz = _norm3(ay * tz - az * ty, az * tx - ax * tz, ax * ty - ay * tx)
    vx, vy, vz = _norm3(ay * uz - az * uy, az * ux - ax * uz, ax * uy - ay * ux)
    base = len(verts)
    for pt in (p0, p1):
        for si in range(n_seg + 1):
            ang = (si / n_seg) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny, nz = ux * ca + vx * sa, uy * ca + vy * sa, uz * ca + vz * sa
            verts.append((pt[0] + r * nx, pt[1] + r * ny, pt[2] + r * nz, nx, ny, nz, 0.5, 0.5))
    st = n_seg + 1
    for si in range(n_seg):
        a, b = base + si, base + si + 1
        c, d = base + st + si + 1, base + st + si
        idxs.extend([a, b, c, a, c, d])


def _r5(vec):
    return [round(float(v), 5) for v in vec]


# ---------------------------------------------------------------------------
# Main Builder: Zero-Spike, Zero-Clip Ruled-Trapezoid Flaps, Slats & Spoilers
# ---------------------------------------------------------------------------
def build_3d_articulated_highlift_surfaces(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta):
    schedule = get_fcom_highlift_schedule(code)
    has_slats = schedule["hasSlats"]
    is_wide = code in ("A359", "A35K", "A388", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X", "B748", "B744", "B763")

    wing_tris = _filter_pure_wing_tris(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta)
    x_root = fus_radius * 1.18 + (0.068 if is_wide else 0.048)
    x_tip  = max_x * 0.88
    x_flap_end = max_x * (0.72 if code != "AT72" else 0.70)

    port_engs = sorted(
        [(e["intake"][0], e["radius"]) for e in engines_meta if e["intake"][0] > fus_radius * 1.28],
        key=lambda item: item[0],
    )
    if port_engs:
        x_kink = max(x_root + 0.16, min(x_flap_end - 0.24, port_engs[0][0]))
    else:
        x_kink = x_root + 0.36 * (x_flap_end - x_root)

    parts = []
    surface_meta = {}
    cove_v, cove_i = [], []
    sp_bay_v, sp_bay_i = [], []

    for side_s, prefix in ((1.0, "Port"), (-1.0, "Starboard")):
        wing_fn = _build_ruled_wing_model(code, wing_tris, side_s, x_root, x_kink, x_tip)
        if wing_fn is None:
            continue

        # ===================================================================
        # 1. TRAILING-EDGE SLOTTED FOWLER FLAPS (Pure Straight Ruled Trapezoids!)
        # ===================================================================
        flap_spans = [
            ("FlapInb",  x_root + 0.015, x_kink - 0.025),
            ("FlapOutb", x_kink + 0.025, x_flap_end),
        ]
        for base_nm, xa_abs, xb_abs in flap_spans:
            if xb_abs - xa_abs < 0.09:
                continue
            s0 = wing_fn(xa_abs)
            s1 = wing_fn(xb_abs)
            # Ensure left->right ordering along `+X` so hinge axis `axis.x > 0` on BOTH wings!
            s_l, s_r = (s0, s1) if s0["x"] < s1["x"] else (s1, s0)

            avg_c = 0.5 * (s_l["chord"] + s_r["chord"])
            # Hinge line along `c = 0.78`, cleanly at lower shroud line
            h0 = (s_l["x"], s_l["yBot"] - 0.0025, s_l["zLE"] - 0.78 * s_l["chord"])
            h1 = (s_r["x"], s_r["yBot"] - 0.0025, s_r["zLE"] - 0.78 * s_r["chord"])
            origin = (0.5 * (h0[0] + h1[0]), 0.5 * (h0[1] + h1[1]), 0.5 * (h0[2] + h1[2]))
            axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
            if axis[0] < 0:
                axis = (-axis[0], -axis[1], -axis[2])

            # Authentic Fowler dropped-hinge translation: slides 21% chord aft & 9% chord downward!
            fowler_d = avg_c * 0.215
            fowler_vec = (0.0, -fowler_d * 0.39, -fowler_d * 0.92)

            uv_v, uv_i = [], []
            rib_v, rib_i = [], []

            def to_loc(pt):
                return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

            def build_flap_profile(st):
                xc = st["x"]
                c = st["chord"]
                # Closed streamlined Fowler airfoil cross-section (`z: 0.78c -> 1.00c`)
                z_nose = st["zLE"] - 0.77 * c
                z_sh   = st["zLE"] - 0.80 * c
                z_mid  = st["zLE"] - 0.90 * c
                z_te   = st["zTE"]
                yt_sh  = st["yMid"] + 0.24 * st["thk"]
                yb_sh  = st["yMid"] - 0.34 * st["thk"]
                yt_mid = st["yMid"] + 0.14 * st["thk"]
                yb_mid = st["yMid"] - 0.22 * st["thk"]
                y_te   = st["yMid"] - 0.04 * st["thk"]
                return {
                    "nose":   to_loc((xc, 0.5 * (yt_sh + yb_sh), z_nose)),
                    "topFwd": to_loc((xc, yt_sh, z_sh)),
                    "topMid": to_loc((xc, yt_mid, z_mid)),
                    "te":     to_loc((xc, y_te, z_te)),
                    "botMid": to_loc((xc, yb_mid, z_mid)),
                    "botFwd": to_loc((xc, yb_sh, z_sh)),
                    "coveUp": (xc, st["yMid"] + 0.22 * st["thk"], st["zLE"] - 0.81 * c),
                    "coveLo": (xc, st["yMid"] - 0.32 * st["thk"], st["zLE"] - 0.81 * c),
                    "uvTop":  st["uvTop"],
                    "uvBot":  st["uvBot"],
                }

            r_l = build_flap_profile(s_l)
            r_r = build_flap_profile(s_r)

            # Smooth closed upper & lower painted Fowler skin (`Mat 0`)
            _emit_quad(uv_v, uv_i, r_l["topFwd"], r_r["topFwd"], r_r["topMid"], r_l["topMid"], (0.0, 0.97, 0.22),
                       (r_l["uvTop"], r_r["uvTop"], r_r["uvTop"], r_l["uvTop"]))
            _emit_quad(uv_v, uv_i, r_l["topMid"], r_r["topMid"], r_r["te"], r_l["te"], (0.0, 0.97, 0.24),
                       (r_l["uvTop"], r_r["uvTop"], r_r["uvTop"], r_l["uvTop"]))
            _emit_quad(uv_v, uv_i, r_l["te"], r_r["te"], r_r["botMid"], r_l["botMid"], (0.0, -0.98, 0.14),
                       (r_l["uvBot"], r_r["uvBot"], r_r["uvBot"], r_l["uvBot"]))
            _emit_quad(uv_v, uv_i, r_l["botMid"], r_r["botMid"], r_r["botFwd"], r_l["botFwd"], (0.0, -0.98, 0.12),
                       (r_l["uvBot"], r_r["uvBot"], r_r["uvBot"], r_l["uvBot"]))
            # Smooth rounded Fowler bullnose leading edge (`Mat 7` brushed alloy)
            _emit_quad(rib_v, rib_i, r_l["nose"], r_r["nose"], r_r["topFwd"], r_l["topFwd"], (0.0, 0.62, 0.78))
            _emit_quad(rib_v, rib_i, r_l["botFwd"], r_r["botFwd"], r_r["nose"], r_l["nose"], (0.0, -0.62, 0.78))
            # Static recessed dark trailing-edge wing shroud cove (`HighLiftCoves`, `Mat 8`)
            _emit_quad(cove_v, cove_i, r_l["coveUp"], r_r["coveUp"], r_r["coveLo"], r_l["coveLo"], (0.0, 0.0, -1.0))

            # Clean flush airfoil end caps (`Mat 7`)
            for er, nx_e in ((r_l, -1.0), (r_r, 1.0)):
                _emit_quad(rib_v, rib_i, er["nose"], er["topFwd"], er["topMid"], er["botMid"], (nx_e, 0.0, 0.0))
                _emit_tri(rib_v, rib_i, er["topMid"], er["te"], er["botMid"], (nx_e, 0.0, 0.0))
                _emit_tri(rib_v, rib_i, er["nose"], er["botMid"], er["botFwd"], (nx_e, 0.0, 0.0))

            # Two sleek swept Fowler carriage drive rods recessed safely inside flap depth
            for t_tr in (0.18, 0.82):
                nx = r_l["nose"][0] + t_tr * (r_r["nose"][0] - r_l["nose"][0])
                ny = r_l["nose"][1] + t_tr * (r_r["nose"][1] - r_l["nose"][1]) - 0.002
                nz = r_l["nose"][2] + t_tr * (r_r["nose"][2] - r_l["nose"][2])
                _add_local_rod(rib_v, rib_i, (nx, ny, nz), (nx, ny + 0.012, nz + avg_c * 0.115), 0.0026, 6)

            node_nm = f"{prefix}{base_nm}"
            parts.append((node_nm, origin, [(uv_v, uv_i, MAT_WING_UV), (rib_v, rib_i, MAT_ALLOY_RIB)], None))
            surface_meta[node_nm] = {
                "kind": "flap",
                "origin": _r5(origin),
                "axis": _r5(axis),
                "fowlerVec": _r5(fowler_vec),
            }

        # ===================================================================
        # 2. LEADING-EDGE SLATS (Pure Straight Ruled Crescent Shells! Split Around Pylons!)
        # ===================================================================
        if has_slats:
            raw_start = x_root + 0.025
            raw_stop  = x_tip - 0.03
            intervals = [(raw_start, raw_stop)]
            if code != "AT72":
                for ex_p, er_p in port_engs:
                    # Generous pylon clearance so slat NEVER touches engine nacelle/pylon!
                    gap_a, gap_b = ex_p - er_p * 0.56, ex_p + er_p * 0.56
                    next_iv = []
                    for ia, ib in intervals:
                        if ib <= gap_a or ia >= gap_b:
                            next_iv.append((ia, ib))
                        else:
                            if gap_a - ia > 0.09:
                                next_iv.append((ia, gap_a))
                            if ib - gap_b > 0.09:
                                next_iv.append((gap_b, ib))
                    intervals = next_iv

            for seg_idx, (xa_abs, xb_abs) in enumerate(intervals[:3]):
                s0 = wing_fn(xa_abs)
                s1 = wing_fn(xb_abs)
                s_l, s_r = (s0, s1) if s0["x"] < s1["x"] else (s1, s0)

                avg_c = 0.5 * (s_l["chord"] + s_r["chord"])
                h0 = (s_l["x"], s_l["yMid"] + 0.16 * s_l["thk"], s_l["zLE"] - 0.07 * s_l["chord"])
                h1 = (s_r["x"], s_r["yMid"] + 0.16 * s_r["thk"], s_r["zLE"] - 0.07 * s_r["chord"])
                origin = (0.5 * (h0[0] + h1[0]), 0.5 * (h0[1] + h1[1]), 0.5 * (h0[2] + h1[2]))
                axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
                if axis[0] < 0:
                    axis = (-axis[0], -axis[1], -axis[2])

                # True curved slat track travel: forward +10.5% chord & downward -5.0% chord!
                slat_t = avg_c * 0.118
                slat_vec = (0.0, -slat_t * 0.43, slat_t * 0.903)

                met_v, met_i = [], []
                trk_v, trk_i = [], []

                def to_sl(pt):
                    return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

                def build_slat_profile(st):
                    xc = st["x"]
                    c = st["chord"]
                    thk = st["thk"]
                    # Sleek crescent C-section leading-edge slat shell strictly hugging front 8.5% chord!
                    z_aft = st["zLE"] - 0.085 * c
                    z_mid = st["zLE"] - 0.032 * c
                    z_le  = st["zLE"] + 0.004
                    return {
                        "topAft": to_sl((xc, st["yMid"] + 0.34 * thk, z_aft)),
                        "topMid": to_sl((xc, st["yMid"] + 0.28 * thk, z_mid)),
                        "le":     to_sl((xc, st["yMid"] - 0.04 * thk, z_le)),
                        "botMid": to_sl((xc, st["yMid"] - 0.22 * thk, z_mid)),
                        "cove":   to_sl((xc, st["yMid"] + 0.04 * thk, z_aft + 0.012 * c)),
                        "cvUp":   (xc, st["yMid"] + 0.26 * thk, z_aft),
                        "cvLo":   (xc, st["yMid"] - 0.20 * thk, z_aft),
                    }

                p_l = build_slat_profile(s_l)
                p_r = build_slat_profile(s_r)

                # Smooth polished anti-ice duralumin slat shell (`Mat 10`)
                _emit_quad(met_v, met_i, p_l["topAft"], p_r["topAft"], p_r["topMid"], p_l["topMid"], (0.0, 0.90, 0.42))
                _emit_quad(met_v, met_i, p_l["topMid"], p_r["topMid"], p_r["le"], p_l["le"], (0.0, 0.55, 0.83))
                _emit_quad(met_v, met_i, p_l["le"], p_r["le"], p_r["botMid"], p_l["botMid"], (0.0, -0.55, 0.83))
                _emit_quad(met_v, met_i, p_l["botMid"], p_r["botMid"], p_r["cove"], p_l["cove"], (0.0, -0.35, -0.93))
                _emit_quad(met_v, met_i, p_l["cove"], p_r["cove"], p_r["topAft"], p_l["topAft"], (0.0, 0.35, -0.93))
                # Flush end caps
                for ep, nx_e in ((p_l, -1.0), (p_r, 1.0)):
                    _emit_quad(met_v, met_i, ep["topAft"], ep["topMid"], ep["le"], ep["botMid"], (nx_e, 0.0, 0.0))
                    _emit_tri(met_v, met_i, ep["topAft"], ep["botMid"], ep["cove"], (nx_e, 0.0, 0.0))

                # Static dark slat-cove pocket on fixed wing leading edge (`HighLiftCoves`, `Mat 8`)
                _emit_quad(cove_v, cove_i, p_l["cvUp"], p_r["cvUp"], p_r["cvLo"], p_l["cvLo"], (0.0, 0.1, 0.99))

                # Dual arched chrome steel slat roller tracks extending cleanly into fixed wing!
                for t_tr in (0.20, 0.80):
                    tx = p_l["cove"][0] + t_tr * (p_r["cove"][0] - p_l["cove"][0])
                    ty = p_l["cove"][1] + t_tr * (p_r["cove"][1] - p_l["cove"][1])
                    tz = p_l["cove"][2] + t_tr * (p_r["cove"][2] - p_l["cove"][2])
                    _add_local_rod(trk_v, trk_i, (tx, ty, tz), (tx, ty + 0.008, tz - avg_c * 0.10), 0.0022, 6)

                node_nm = f"{prefix}Slat{seg_idx}"
                parts.append((node_nm, origin, [(met_v, met_i, MAT_SLAT_METAL), (trk_v, trk_i, MAT_CHROME_TRACK)], None))
                surface_meta[node_nm] = {
                    "kind": "slat",
                    "origin": _r5(origin),
                    "axis": _r5(axis),
                    "slatVec": _r5(slat_vec),
                }

        # ===================================================================
        # 3. REAR-SPAR MULTI-PANEL UPPER-WING SPOILERS (Straight Uniform Chord!)
        # ===================================================================
        ref_c = wing_fn(0.5 * (x_kink + x_flap_end))["chord"]
        sp_c_w = max(0.032, min(0.062 if is_wide else 0.046, ref_c * 0.155))
        spoiler_groups = [
            ("SpoilerInb",  "ground", x_root + 0.035, x_kink - 0.025, 3 if is_wide else 2),
            ("SpoilerOutb", "flight", x_kink + 0.025, x_flap_end - 0.02, 5 if is_wide else 4),
        ]

        for grp_nm, sp_role, xa_abs, xb_abs, n_panels in spoiler_groups:
            span_w = xb_abs - xa_abs
            if span_w < 0.08:
                continue
            s0 = wing_fn(xa_abs)
            s1 = wing_fn(xb_abs)
            s_l, s_r = (s0, s1) if s0["x"] < s1["x"] else (s1, s0)

            z_aft_l = s_l["zTE"] + min(s_l["chord"] * 0.23, ref_c * 0.26)
            z_aft_r = s_r["zTE"] + min(s_r["chord"] * 0.23, ref_c * 0.26)
            z_fwd_l = z_aft_l + sp_c_w
            z_fwd_r = z_aft_r + sp_c_w
            h0 = (s_l["x"], s_l["yTop"] + 0.001, z_fwd_l)
            h1 = (s_r["x"], s_r["yTop"] + 0.001, z_fwd_r)
            origin = (0.5 * (h0[0] + h1[0]), 0.5 * (h0[1] + h1[1]), 0.5 * (h0[2] + h1[2]))
            axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
            if axis[0] < 0:
                axis = (-axis[0], -axis[1], -axis[2])

            top_v, top_i = [], []
            und_v, und_i = [], []
            act_v, act_i = [], []

            def to_sp(pt):
                return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

            pitch = span_w / n_panels
            gap_h = min(0.0046, pitch * 0.075)
            x_span = max(1e-4, s_r["x"] - s_l["x"])

            for pi in range(n_panels):
                px0 = xa_abs + pi * pitch + gap_h
                px1 = xa_abs + (pi + 1) * pitch - gap_h
                pa = wing_fn(px0)
                pb = wing_fn(px1)
                if pa["x"] > pb["x"]:
                    pa, pb = pb, pa
                u0 = (pa["x"] - s_l["x"]) / x_span
                u1 = (pb["x"] - s_l["x"]) / x_span
                zf0 = z_fwd_l + u0 * (z_fwd_r - z_fwd_l)
                zf1 = z_fwd_l + u1 * (z_fwd_r - z_fwd_l)
                za0 = z_aft_l + u0 * (z_aft_r - z_aft_l)
                za1 = z_aft_l + u1 * (z_aft_r - z_aft_l)
                y0 = pa["yTop"] + 0.001
                y1 = pb["yTop"] + 0.001
                thk_p = 0.0028 if is_wide else 0.0022

                uf0, uf1 = to_sp((pa["x"], y0, zf0)), to_sp((pb["x"], y1, zf1))
                ua1, ua0 = to_sp((pb["x"], y1, za1)), to_sp((pa["x"], y0, za0))
                _emit_quad(top_v, top_i, uf0, uf1, ua1, ua0, (0.0, 1.0, 0.0),
                           (pa["uvTop"], pb["uvTop"], pb["uvTop"], pa["uvTop"]))

                lf0 = (uf0[0], uf0[1] - thk_p, uf0[2])
                lf1 = (uf1[0], uf1[1] - thk_p, uf1[2])
                la1 = (ua1[0], ua1[1] - thk_p * 0.7, ua1[2])
                la0 = (ua0[0], ua0[1] - thk_p * 0.7, ua0[2])
                _emit_quad(und_v, und_i, lf0, lf1, la1, la0, (0.0, -1.0, 0.0))
                _emit_quad(und_v, und_i, ua0, ua1, la1, la0, (0.0, 0.0, -1.0))
                _emit_quad(und_v, und_i, uf0, ua0, la0, lf0, (-1.0, 0.0, 0.0))
                _emit_quad(und_v, und_i, uf1, lf1, la1, ua1, (1.0, 0.0, 0.0))

                mx = 0.5 * (la0[0] + la1[0])
                my = 0.5 * (la0[1] + la1[1])
                mz = 0.65 * (0.5 * (la0[2] + la1[2])) + 0.35 * (0.5 * (lf0[2] + lf1[2]))
                _add_local_rod(act_v, act_i, (mx, my, mz), (mx, my - 0.018, mz + 0.008), 0.0018, 6)

                bay_y0 = y0 + 0.0016
                bay_y1 = y1 + 0.0016
                _emit_quad(sp_bay_v, sp_bay_i,
                           (pa["x"], bay_y0, zf0), (pb["x"], bay_y1, zf1),
                           (pb["x"], bay_y1, za1), (pa["x"], bay_y0, za0), (0.0, 1.0, 0.0))

            if top_v and top_i:
                node_nm = f"{prefix}{grp_nm}"
                parts.append((
                    node_nm,
                    origin,
                    [(top_v, top_i, MAT_WING_UV), (und_v, und_i, MAT_ALLOY_RIB), (act_v, act_i, MAT_CHROME_TRACK)],
                    None,
                ))
                surface_meta[node_nm] = {
                    "kind": "spoiler",
                    "role": sp_role,
                    "origin": _r5(origin),
                    "axis": _r5(axis),
                }

    if cove_v and cove_i:
        parts.append(("HighLiftCoves", (0.0, 0.0, 0.0), [(cove_v, cove_i, MAT_DARK_COVE)], None))
    if sp_bay_v and sp_bay_i:
        parts.append(("WingSpoilerBays", (0.0, 0.0, 0.0), [(sp_bay_v, sp_bay_i, MAT_TITANIUM_BAY)], None))

    return parts, {
        "system": schedule["system"],
        "hasSlats": has_slats,
        "transitDegPerSec": schedule["transitDegPerSec"],
        "maxSpoilerFltDeg": schedule["maxSpoilerFltDeg"],
        "maxSpoilerGndDeg": schedule["maxSpoilerGndDeg"],
        "detents": schedule["detents"],
        "surfaces": surface_meta,
    }
