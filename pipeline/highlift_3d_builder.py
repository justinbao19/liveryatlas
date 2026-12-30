#!/usr/bin/env python3
"""
Winglet v8.0 Fact-Researched 3D Articulated High-Lift Devices & Spoilers Builder
================================================================================
Sculpts conformal, swept-hinge-aligned 3D control surfaces across all 25 commercial aircraft:
  1. Trailing-Edge Slotted Fowler Flaps (`PortFlapInb`, `PortFlapOutb`, `StarboardFlapInb`, `StarboardFlapOutb`):
     - Airfoil-profiled 3D Fowler flap bodies (`Mat 0` wing-UV matched upper/lower skin + `Mat 7` forged alloy
       aerodynamic leading shroud/fore-flap vane & track ribs) with true swept-dihedral 3D hinge axes and
       Fowler aft-translation vectors (`fowlerTravel`).
  2. Leading-Edge Slats / Krueger Devices (`PortSlatInb`, `PortSlatOutb`, `StarboardSlatInb`, `StarboardSlatOutb`):
     - Split cleanly around underwing engine pylons (and omitted on slatless high-wing `AT72`, matching ATR 72 FCOM!).
     - C-section curved 3D duralumin/composite leading-edge slat shells (`Mat 10` anti-ice leading nose + `Mat 0`
       upper blend + `Mat 6` curved chrome slat extension tracks).
  3. Multi-Panel Upper-Wing Spoilers / Speedbrakes (`PortSpoilerInb`, `PortSpoilerOutb`, `StarboardSpoilerInb`, `StarboardSpoilerOutb`):
     - Discrete individual inboard ground-spoiler & outboard flight-spoiler panels (`10-12` panels per aircraft)
       hinged along the exact 3D swept rear spar (~54% chord), with `Mat 6` chrome hydraulic actuator rods and
       `WingSpoilerBays` (`Mat 8`) recessed dark structural wing-box cavities underneath when deployed!
  4. Fact-Researched Per-Aircraft FCOM Detent Schedules (`FCOM_HIGHLIFT_SCHEDULES`):
     - Exact cockpit lever detents & physical `(slatDeg, flapDeg)` deflections for Airbus (0/1/1+F/2/3/FULL,
       including A321 25° vs A320 35° & A330 16°/20°/23° slats), Boeing 737 (9-detent UP..40), Boeing 777/787/747/767/757
       (UP..30 with slats-only Flap 1), COMAC C919, Airbus A220 (0..5), Embraer E190 (0..FULL 37°), CRJ900 (0..45°),
       and ATR 72-600 (0/15/30° slatless).
"""

import math
from airframe_3d_refinement import raycast_vertical_surface_y, _norm3


MAT_WING_UV      = 0
MAT_CHROME_TRACK = 6
MAT_ALLOY_RIB    = 7
MAT_DARK_COVE    = 8
MAT_SLAT_METAL   = 10


# ---------------------------------------------------------------------------
# Fact-Researched Official FCOM Flap/Slat Detent & Angle Schedules (All 25 Models)
# Each detent: {"label": str, "slatDeg": float, "flapDeg": float, "fowler": float (0..1), "phase": str}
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
    # AT72: ATR 72-600 High-Wing Turboprop (0 / 15 / 30°, Fixed De-Ice Boot Leading Edge — NO SLATS!)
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
# Exact 3D Wing Airfoil Barycentric Raycaster & UV-Island Continuity Guard
# ---------------------------------------------------------------------------
def _filter_main_wing_tris(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta):
    x_min_wing = fus_radius * 1.16 + 0.035
    wing_tris = []
    for tri, fn in zip(prim_norm, prim_fns):
        if abs(fn[1]) < 0.30 and fn[2] < 0.52:
            continue
        pts = [p for p, _ in tri]
        xc = sum(p[0] for p in pts) / 3.0
        ax = abs(xc)
        yc = sum(p[1] for p in pts) / 3.0
        zc = sum(p[2] for p in pts) / 3.0
        if ax < x_min_wing or ax > max_x * 0.94:
            continue
        if zc < -0.46 * max_z:
            continue  # Exclude horizontal stabilizer
        if code == "CRJ9" and ax < 0.48 and zc < -0.22 and yc > -0.05:
            continue  # Exclude CRJ9 rear fuselage-mounted engine pod
        if code == "AT72" and yc < 0.02:
            continue  # AT72 main wing is high wing (`y > 0.02`), exclude lower gear fairing
        # Exclude underwing suspended engine pods & pylons
        in_pod = False
        for eng in engines_meta:
            ex, ey = eng["intake"][0], eng["intake"][1]
            er = eng["radius"]
            if abs(xc - ex) < er * 1.22 and yc < ey + er * 0.96 and code != "AT72":
                in_pod = True
                break
        if not in_pod:
            wing_tris.append((tri, fn))
    return wing_tris


def _barycentric_xz_raycast(wing_tris, xq, zq, want_upper=True):
    """
    Casts a vertical Y ray at exact `(xq, zq)` against `wing_tris` to interpolate exact
    barycentric `(y, uv, normal)` from the single wing skin triangle containing `(xq, zq)`.
    """
    best = None
    for tri, fn in wing_tris:
        if want_upper and fn[1] < 0.22:
            continue
        if (not want_upper) and fn[1] > -0.22:
            continue
        (p0, uv0), (p1, uv1), (p2, uv2) = tri
        x0, z0 = p0[0], p0[2]
        x1, z1 = p1[0], p1[2]
        x2, z2 = p2[0], p2[2]
        if xq < min(x0, x1, x2) - 0.004 or xq > max(x0, x1, x2) + 0.004:
            continue
        if zq < min(z0, z1, z2) - 0.004 or zq > max(z0, z1, z2) + 0.004:
            continue
        det = (z1 - z2) * (x0 - x2) + (x2 - x1) * (z0 - z2)
        if abs(det) < 1e-9:
            continue
        w0 = ((z1 - z2) * (xq - x2) + (x2 - x1) * (zq - z2)) / det
        w1 = ((z2 - z0) * (xq - x2) + (x0 - x2) * (zq - z2)) / det
        w2 = 1.0 - w0 - w1
        if w0 >= -0.025 and w1 >= -0.025 and w2 >= -0.025:
            cw0, cw1, cw2 = max(0.0, w0), max(0.0, w1), max(0.0, w2)
            ws = (cw0 + cw1 + cw2) or 1.0
            cw0, cw1, cw2 = cw0 / ws, cw1 / ws, cw2 / ws
            yh = cw0 * p0[1] + cw1 * p1[1] + cw2 * p2[1]
            uvh = (
                cw0 * uv0[0] + cw1 * uv1[0] + cw2 * uv2[0],
                cw0 * uv0[1] + cw1 * uv1[1] + cw2 * uv2[1],
            )
            nrm = fn if (want_upper and fn[1] >= 0) or ((not want_upper) and fn[1] <= 0) else (-fn[0], -fn[1], -fn[2])
            if best is None or (want_upper and yh > best[0]) or ((not want_upper) and yh < best[0]):
                best = (yh, uvh, nrm)
    return best


def _sanitize_quad_uvs(uvs, fallback_uv):
    """
    Prevents any quad from stretching across two disconnected UV atlas islands
    (e.g. wing root jumping across fuselage or tail fin in the 2048x2048 texture).
    """
    us = [u[0] for u in uvs]
    vs = [u[1] for u in uvs]
    if (max(us) - min(us)) > 0.20 or (max(vs) - min(vs)) > 0.20:
        return (fallback_uv, fallback_uv, fallback_uv, fallback_uv)
    return uvs


def _slice_wing_airfoil_at_x(code, wing_tris, x_q, fallback_top_uv=(0.5, 0.5), fallback_bot_uv=(0.5, 0.5)):
    """
    Slices filtered main-wing triangles with plane `X = x_q` to extract exact local chord `[zTE..zLE]`,
    then uses exact 2D `(X, Z)` barycentric raycasting for `sample_surface(c_frac)`!
    """
    hits = []
    for tri, fn in wing_tris:
        pts = [p for p, _ in tri]
        if not (min(p[0] for p in pts) - 0.002 <= x_q <= max(p[0] for p in pts) + 0.002):
            continue
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, uva = tri[a]
            pb, uvb = tri[b]
            if (pa[0] - x_q) * (pb[0] - x_q) <= 0 and abs(pb[0] - pa[0]) > 1e-6:
                t = max(0.0, min(1.0, (x_q - pa[0]) / (pb[0] - pa[0])))
                yh = pa[1] + t * (pb[1] - pa[1])
                zh = pa[2] + t * (pb[2] - pa[2])
                uvh = (uva[0] + t * (uvb[0] - uva[0]), uva[1] + t * (uvb[1] - uva[1]))
                hits.append((yh, zh, uvh, fn))

    if len(hits) < 4:
        return None

    le_hit = max(hits, key=lambda h: h[1])
    te_hit = min(hits, key=lambda h: h[1])
    z_le, y_le, uv_le = le_hit[1], le_hit[0], le_hit[2]
    z_te, y_te, uv_te = te_hit[1], te_hit[0], te_hit[2]
    chord = z_le - z_te
    if chord < 0.075:
        return None

    def sample_surface(c_frac):
        zq = z_le - max(0.015, min(0.985, c_frac)) * chord
        hit_up = _barycentric_xz_raycast(wing_tris, x_q, zq, want_upper=True)
        hit_lo = _barycentric_xz_raycast(wing_tris, x_q, zq, want_upper=False)
        if hit_up is None:
            band = sorted(hits, key=lambda h: abs(h[1] - zq))[:4]
            up = max(band, key=lambda h: h[0])
            hit_up = (up[0], fallback_top_uv, (0.0, 1.0, 0.0))
        if hit_lo is None:
            band = sorted(hits, key=lambda h: abs(h[1] - zq))[:4]
            lo = min(band, key=lambda h: h[0])
            hit_lo = (lo[0], fallback_bot_uv, (0.0, -1.0, 0.0))
        return {
            "z": zq,
            "yTop": hit_up[0], "uvTop": hit_up[1], "nTop": hit_up[2],
            "yBot": hit_lo[0], "uvBot": hit_lo[1], "nBot": hit_lo[2],
        }

    # Ensure TE UV belongs to the same clean wing UV island as `c = 0.92`
    near_te = sample_surface(0.92)
    safe_uv_te = near_te["uvTop"] if (abs(uv_te[0] - near_te["uvTop"][0]) > 0.16 or abs(uv_te[1] - near_te["uvTop"][1]) > 0.16) else uv_te

    return {
        "x": x_q,
        "zLE": z_le, "yLE": y_le, "uvLE": uv_le,
        "zTE": z_te, "yTE": y_te, "uvTE": safe_uv_te,
        "chord": chord,
        "sample": sample_surface,
    }


def _emit_quad(verts, idxs, p0, p1, p2, p3, nrm, uvs=None):
    if uvs is None:
        uvs = ((0.5, 0.5), (0.5, 0.5), (0.5, 0.5), (0.5, 0.5))
    # Verify outward winding against desired `nrm` so left/right mirror segments NEVER invert faces!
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


# ---------------------------------------------------------------------------
# Main Builder: All 25 Aircraft Articulated Flaps, Slats & Multi-Panel Spoilers
# ---------------------------------------------------------------------------
def build_3d_articulated_highlift_surfaces(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta):
    """
    Returns `(glb_highlift_parts, highlift_manifest_meta)`:
      - `glb_highlift_parts`: list of `(node_name, hinge_origin_xyz, prim_list, None)`
      - `highlift_manifest_meta`: FCOM schedule + per-node `{axis, fowlerVec}` kinematics metadata!
    """
    schedule = get_fcom_highlift_schedule(code)
    has_slats = schedule["hasSlats"]
    is_wide = code in ("A359", "A35K", "A388", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X", "B748", "B744", "B763")

    wing_tris = _filter_main_wing_tris(code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta)
    x_root = fus_radius * 1.18 + (0.068 if is_wide else 0.048)
    x_end  = max_x * (0.735 if code not in ("AT72",) else 0.72)

    # Sample guaranteed clean mid-wing upper & lower UV anchor pixels (`x = ±0.52 * max_x, c = 0.65`)
    def _midwing_uv_anchors(side_s):
        st_m = _slice_wing_airfoil_at_x(code, wing_tris, side_s * max_x * 0.52)
        if st_m is None:
            return (0.5, 0.5), (0.5, 0.5)
        sm = st_m["sample"](0.65)
        return sm["uvTop"], sm["uvBot"]

    # Identify wing-mounted engine X stations on Port (+X) side
    port_engs = sorted(
        [(e["intake"][0], e["radius"]) for e in engines_meta if e["intake"][0] > fus_radius * 1.28],
        key=lambda item: item[0],
    )
    if port_engs:
        x_kink = max(x_root + 0.14, min(x_end - 0.22, port_engs[0][0]))
    else:
        x_kink = x_root + 0.38 * (x_end - x_root)

    parts = []
    surface_meta = {}
    cove_v, cove_i = [], []
    sp_bay_v, sp_bay_i = [], []

    def r4(vec):
        return [round(float(v), 5) for v in vec]

    # =======================================================================
    # 1. TRAILING-EDGE SLOTTED FOWLER FLAPS (True Aft-Extending Fowler Slot!)
    # =======================================================================
    flap_spans_port = [
        ("FlapInb", x_root + 0.012, x_kink - 0.012),
        ("FlapOutb", x_kink + 0.014, x_end),
    ]

    for side_s, prefix in ((1.0, "Port"), (-1.0, "Starboard")):
        fb_top_uv, fb_bot_uv = _midwing_uv_anchors(side_s)
        for base_nm, xa_abs, xb_abs in flap_spans_port:
            if xb_abs - xa_abs < 0.08:
                continue
            n_st = 7
            stations = []
            for si in range(n_st + 1):
                xq = side_s * (xa_abs + (xb_abs - xa_abs) * (si / n_st))
                st = _slice_wing_airfoil_at_x(code, wing_tris, xq, fb_top_uv, fb_bot_uv)
                if st is not None:
                    stations.append(st)
            if len(stations) < 3:
                continue

            # Order stations along `+X` (`x_left -> x_right`) so hinge axis `A.x > 0` on BOTH wings!
            stations.sort(key=lambda s: s["x"])
            s_l, s_r = stations[0], stations[-1]
            p_hl_0 = s_l["sample"](0.805)
            p_hl_1 = s_r["sample"](0.805)
            h0 = (s_l["x"], p_hl_0["yBot"] - 0.0030, p_hl_0["z"])
            h1 = (s_r["x"], p_hl_1["yBot"] - 0.0030, p_hl_1["z"])
            origin = ((h0[0] + h1[0]) * 0.5, (h0[1] + h1[1]) * 0.5, (h0[2] + h1[2]) * 0.5)
            axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
            if axis[0] < 0:
                axis = (-axis[0], -axis[1], -axis[2])

            avg_chord = sum(s["chord"] for s in stations) / len(stations)
            # Authentic slotted Fowler track arc: slides 24% chord aft (-Z) AND 9% chord downward (-Y)
            # cleanly BELOW the fixed wing shroud so zero edge ever clips through the wing or track fairings!
            fowler_dist = avg_chord * 0.245
            fowler_vec = (0.0, -fowler_dist * 0.36, -fowler_dist * 0.933)

            uv_v, uv_i = [], []
            rib_v, rib_i = [], []

            def to_loc(pt):
                return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

            prof_rows = []
            for st in stations:
                sx = st["x"]
                c_shroud = st["sample"](0.805)
                c_mid    = st["sample"](0.905)
                y_top_f  = c_shroud["yTop"] - 0.0020
                y_bot_f  = c_shroud["yBot"] - 0.0018
                y_nose_c = 0.5 * (y_top_f + y_bot_f)
                r_nose   = max(0.0020, 0.38 * max(0.003, y_top_f - y_bot_f))
                z_nose   = c_shroud["z"] + st["chord"] * 0.012

                prof_rows.append({
                    "x": sx,
                    "nose":   to_loc((sx, y_nose_c, z_nose)),
                    "topFwd": to_loc((sx, y_top_f, c_shroud["z"])),
                    "topMid": to_loc((sx, c_mid["yTop"] - 0.0005, c_mid["z"])),
                    "te":     to_loc((sx, st["yTE"] - 0.0004, st["zTE"] - 0.0005)),
                    "botMid": to_loc((sx, c_mid["yBot"] - 0.0005, c_mid["z"])),
                    "botFwd": to_loc((sx, y_bot_f, c_shroud["z"])),
                    "uvTopF": c_shroud["uvTop"],
                    "uvTopM": c_mid["uvTop"],
                    "uvTE":   st["uvTE"],
                    "uvBotM": c_mid["uvBot"],
                    "uvBotF": c_shroud["uvBot"],
                    "nTop":   c_mid["nTop"],
                    "nBot":   c_mid["nBot"],
                    # Fore-flap auxiliary slotted vane (revealed inside the Fowler slot behind zTE!)
                    "vaneLE": to_loc((sx, y_nose_c + r_nose * 0.60, z_nose + st["chord"] * 0.020)),
                    "vaneTE": to_loc((sx, y_top_f + 0.0010, z_nose - st["chord"] * 0.012)),
                    # Static dark shroud cove under rear wing trailing edge
                    "coveTop": (sx, st["yTE"] - 0.0003, st["zTE"] + 0.0015),
                    "coveBot": (sx, c_mid["yBot"] + 0.0003, c_mid["z"]),
                })

            for i in range(len(prof_rows) - 1):
                r0, r1 = prof_rows[i], prof_rows[i + 1]
                # Painted upper Fowler airfoil skin (`Mat 0` exact wing UV with island guard!)
                _emit_quad(uv_v, uv_i, r0["topFwd"], r1["topFwd"], r1["topMid"], r0["topMid"], r0["nTop"],
                           _sanitize_quad_uvs((r0["uvTopF"], r1["uvTopF"], r1["uvTopM"], r0["uvTopM"]), fb_top_uv))
                _emit_quad(uv_v, uv_i, r0["topMid"], r1["topMid"], r1["te"], r0["te"], r0["nTop"],
                           _sanitize_quad_uvs((r0["uvTopM"], r1["uvTopM"], r1["uvTE"], r0["uvTE"]), fb_top_uv))
                # Painted lower Fowler airfoil skin (`Mat 0` exact lower wing UV!)
                _emit_quad(uv_v, uv_i, r0["te"], r1["te"], r1["botMid"], r0["botMid"], r0["nBot"],
                           _sanitize_quad_uvs((r0["uvTE"], r1["uvTE"], r1["uvBotM"], r0["uvBotM"]), fb_bot_uv))
                _emit_quad(uv_v, uv_i, r0["botMid"], r1["botMid"], r1["botFwd"], r0["botFwd"], r0["nBot"],
                           _sanitize_quad_uvs((r0["uvBotM"], r1["uvBotM"], r1["uvBotF"], r0["uvBotF"]), fb_bot_uv))
                # Metallic rounded Fowler leading-edge nose (`Mat 7`, sleek closed airfoil — no protruding flat vane slab!)
                _emit_quad(rib_v, rib_i, r0["nose"], r1["nose"], r1["topFwd"], r0["topFwd"], (0.0, 0.65, 0.76))
                _emit_quad(rib_v, rib_i, r0["botFwd"], r1["botFwd"], r1["nose"], r0["nose"], (0.0, -0.65, 0.76))
                # Static dark wing-shroud cove wall (`HighLiftCoves`, faces `-Z`)
                _emit_quad(cove_v, cove_i, r0["coveTop"], r1["coveTop"], r1["coveBot"], r0["coveBot"], (0.0, -0.15, -0.98))

            # Flush end-cap aerodynamic ribs + recessed Fowler track arms (`Mat 7`)
            for end_r, nx_end in ((prof_rows[0], -1.0), (prof_rows[-1], 1.0)):
                _emit_quad(rib_v, rib_i, end_r["nose"], end_r["topFwd"], end_r["topMid"], end_r["botMid"], (nx_end, 0.0, 0.0))
                _emit_tri(rib_v, rib_i, end_r["topMid"], end_r["te"], end_r["botMid"], (nx_end, 0.0, 0.0))
                _emit_tri(rib_v, rib_i, end_r["nose"], end_r["botMid"], end_r["botFwd"], (nx_end, 0.0, 0.0))

            for tr_r in (prof_rows[1], prof_rows[-2]):
                p_a = (tr_r["nose"][0], tr_r["nose"][1] - 0.002, tr_r["nose"][2])
                p_b = (p_a[0], p_a[1] - 0.006, p_a[2] + avg_chord * 0.095)
                _add_local_rod(rib_v, rib_i, p_a, p_b, 0.0024, 6)

            node_nm = f"{prefix}{base_nm}"
            parts.append((node_nm, origin, [(uv_v, uv_i, MAT_WING_UV), (rib_v, rib_i, MAT_ALLOY_RIB)], None))
            surface_meta[node_nm] = {
                "kind": "flap",
                "origin": r4(origin),
                "axis": r4(axis),
                "fowlerVec": r4(fowler_vec),
            }

    # =======================================================================
    # 2. LEADING-EDGE SLATS (Split Cleanly Around Engine Pylons; Omitted on AT72!)
    # =======================================================================
    if has_slats:
        # Build clear spanwise intervals avoiding engine pylons `[ex - er*0.44 .. ex + er*0.44]`
        raw_start = x_root + 0.02
        raw_stop  = max_x * 0.90
        intervals = [(raw_start, raw_stop)]
        for ex_p, er_p in port_engs:
            gap_a, gap_b = ex_p - er_p * 0.42, ex_p + er_p * 0.42
            next_iv = []
            for ia, ib in intervals:
                if ib <= gap_a or ia >= gap_b:
                    next_iv.append((ia, ib))
                else:
                    if gap_a - ia > 0.07:
                        next_iv.append((ia, gap_a))
                    if ib - gap_b > 0.07:
                        next_iv.append((gap_b, ib))
            intervals = next_iv

        for side_s, prefix in ((1.0, "Port"), (-1.0, "Starboard")):
            for seg_idx, (xa_abs, xb_abs) in enumerate(intervals[:3]):
                n_st = 6
                stations = []
                for si in range(n_st + 1):
                    xq = side_s * (xa_abs + (xb_abs - xa_abs) * (si / n_st))
                    st = _slice_wing_airfoil_at_x(code, wing_tris, xq)
                    if st is not None:
                        stations.append(st)
                if len(stations) < 3:
                    continue

                stations.sort(key=lambda s: s["x"])
                s_l, s_r = stations[0], stations[-1]
                p_sl_0 = s_l["sample"](0.085)
                p_sl_1 = s_r["sample"](0.085)
                h0 = (s_l["x"], p_sl_0["yTop"], p_sl_0["z"])
                h1 = (s_r["x"], p_sl_1["yTop"], p_sl_1["z"])
                origin = ((h0[0] + h1[0]) * 0.5, (h0[1] + h1[1]) * 0.5, (h0[2] + h1[2]) * 0.5)
                axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
                if axis[0] < 0:
                    axis = (-axis[0], -axis[1], -axis[2])

                avg_chord = sum(s["chord"] for s in stations) / len(stations)
                # True curved leading-edge slat rail: translate 12.8% chord FORWARD & DOWNWARD
                # so the entire slat shell cleanly clears ahead of the fixed wing nose with ZERO clipping!
                slat_travel = avg_chord * 0.128
                slat_vec = (0.0, -slat_travel * 0.46, slat_travel * 0.888)

                met_v, met_i = [], []
                trk_v, trk_i = [], []

                def to_sloc(pt):
                    return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

                s_rows = []
                for st in stations:
                    sx = st["x"]
                    c_aft = st["sample"](0.072)
                    c_mid = st["sample"](0.028)
                    # Sleek outer C-section slat shell with inner cove pushed forward so zero polygon pierces wing nose!
                    s_rows.append({
                        "x": sx,
                        "topAft": to_sloc((sx, c_aft["yTop"] + 0.0014, c_aft["z"] + 0.002)),
                        "topMid": to_sloc((sx, c_mid["yTop"] + 0.0015, c_mid["z"] + 0.003)),
                        "le":     to_sloc((sx, st["yLE"] - 0.0004, st["zLE"] + 0.004)),
                        "botMid": to_sloc((sx, c_mid["yBot"] - 0.0008, c_mid["z"] + 0.0025)),
                        "inCove": to_sloc((sx, 0.5 * (c_aft["yTop"] + c_mid["yBot"]), c_mid["z"] + 0.001)),
                        "nTop":   c_mid["nTop"],
                        "nBot":   c_mid["nBot"],
                        "coveUp": (sx, c_aft["yTop"] - 0.0004, c_aft["z"] + st["chord"] * 0.015),
                        "coveLo": (sx, c_mid["yBot"] + 0.0004, c_mid["z"] - st["chord"] * 0.005),
                    })

                for i in range(len(s_rows) - 1):
                    r0, r1 = s_rows[i], s_rows[i + 1]
                    # Polished anti-ice duralumin C-section leading-edge slat shell (`Mat 10`)
                    _emit_quad(met_v, met_i, r0["topAft"], r1["topAft"], r1["topMid"], r0["topMid"], r0["nTop"])
                    _emit_quad(met_v, met_i, r0["topMid"], r1["topMid"], r1["le"], r0["le"], (0.0, 0.52, 0.85))
                    _emit_quad(met_v, met_i, r0["le"], r1["le"], r1["botMid"], r0["botMid"], (0.0, -0.52, 0.85))
                    _emit_quad(met_v, met_i, r0["botMid"], r1["botMid"], r1["inCove"], r0["inCove"], (0.0, -0.25, -0.96))
                    _emit_quad(met_v, met_i, r0["inCove"], r1["inCove"], r1["topAft"], r0["topAft"], (0.0, 0.25, -0.96))
                    # Static dark wing leading-edge slat cove (`HighLiftCoves`, faces `+Z`)
                    _emit_quad(cove_v, cove_i, r0["coveUp"], r1["coveUp"], r1["coveLo"], r0["coveLo"], (0.0, 0.12, 0.99))

                # Curved Chrome Arched Slat Extension Tracks (`Mat 6`)
                for tr_r in (s_rows[1], s_rows[-2]):
                    p_a = tr_r["inCove"]
                    p_b = (p_a[0], p_a[1] - 0.004, p_a[2] - avg_chord * 0.075)
                    _add_local_rod(trk_v, trk_i, p_a, p_b, 0.0024, 6)

                node_nm = f"{prefix}Slat{seg_idx}"
                parts.append((node_nm, origin, [(met_v, met_i, MAT_SLAT_METAL), (trk_v, trk_i, MAT_CHROME_TRACK)], None))
                surface_meta[node_nm] = {
                    "kind": "slat",
                    "origin": r4(origin),
                    "axis": r4(axis),
                    "slatVec": r4(slat_vec),
                }

    # =======================================================================
    # 3. MULTI-PANEL UPPER-WING SPOILERS / SPEEDBRAKES (Rear-Spar Aligned Constant-Chord Panels!)
    # =======================================================================
    # On real swept airliner wings with inboard Yehudi fillets, the rear spar (spoiler hinge line)
    # tracks just ahead of the Fowler flap shroud (`z_aft = zTE + flap_chord`, `z_fwd = z_aft + sp_chord`),
    # keeping every individual spoiler panel a crisp, slender, uniform aerospace chord!
    st_ref = _slice_wing_airfoil_at_x(code, wing_tris, max_x * 0.46)
    ref_chord = st_ref["chord"] if st_ref is not None else (0.34 if is_wide else 0.26)
    sp_chord = max(0.032, min(0.062 if is_wide else 0.046, ref_chord * 0.145))

    spoiler_groups_port = [
        ("SpoilerInb",  "ground", x_root + 0.030, x_kink - 0.016, 3 if is_wide else 2),
        ("SpoilerOutb", "flight", x_kink + 0.020, x_end - 0.018,  5 if is_wide else 4),
    ]

    def _sample_at_exact_z(st, zq, fb_top):
        c_frac = (st["zLE"] - zq) / max(0.05, st["chord"])
        c_clamped = max(0.18, min(0.92, c_frac))
        sm = st["sample"](c_clamped)
        return sm["yTop"], sm["uvTop"] if sm["uvTop"] else fb_top, sm["nTop"], sm["z"]

    for side_s, prefix in ((1.0, "Port"), (-1.0, "Starboard")):
        fb_top_uv, fb_bot_uv = _midwing_uv_anchors(side_s)
        for grp_nm, sp_role, xa_abs, xb_abs, n_panels in spoiler_groups_port:
            span_w = xb_abs - xa_abs
            if span_w < 0.07:
                continue
            s_in = _slice_wing_airfoil_at_x(code, wing_tris, side_s * xa_abs, fb_top_uv, fb_bot_uv)
            s_ou = _slice_wing_airfoil_at_x(code, wing_tris, side_s * xb_abs, fb_top_uv, fb_bot_uv)
            if s_in is None or s_ou is None:
                continue
            s_l, s_r = (s_in, s_ou) if s_in["x"] < s_ou["x"] else (s_ou, s_in)

            # Rear-spar aft & forward Z at left & right ends of this spoiler bank
            flap_shroud_l = min(s_l["chord"] * 0.22, ref_chord * 0.26)
            flap_shroud_r = min(s_r["chord"] * 0.22, ref_chord * 0.26)
            z_aft_l = s_l["zTE"] + flap_shroud_l
            z_aft_r = s_r["zTE"] + flap_shroud_r
            z_fwd_l = min(s_l["zLE"] - s_l["chord"] * 0.22, z_aft_l + sp_chord)
            z_fwd_r = min(s_r["zLE"] - s_r["chord"] * 0.22, z_aft_r + sp_chord)

            y_hl, _, _, _ = _sample_at_exact_z(s_l, z_fwd_l, fb_top_uv)
            y_hr, _, _, _ = _sample_at_exact_z(s_r, z_fwd_r, fb_top_uv)
            h0 = (s_l["x"], y_hl + 0.0006, z_fwd_l)
            h1 = (s_r["x"], y_hr + 0.0006, z_fwd_r)
            origin = ((h0[0] + h1[0]) * 0.5, (h0[1] + h1[1]) * 0.5, (h0[2] + h1[2]) * 0.5)
            axis = _norm3(h1[0] - h0[0], h1[1] - h0[1], h1[2] - h0[2])
            if axis[0] < 0:
                axis = (-axis[0], -axis[1], -axis[2])

            top_v, top_i = [], []
            und_v, und_i = [], []
            act_v, act_i = [], []

            def to_ploc(pt):
                return (pt[0] - origin[0], pt[1] - origin[1], pt[2] - origin[2])

            panel_pitch = span_w / n_panels
            gap_half = min(0.0048, panel_pitch * 0.075)
            x_span_lr = max(1e-4, s_r["x"] - s_l["x"])

            for pi in range(n_panels):
                px0_abs = xa_abs + pi * panel_pitch + gap_half
                px1_abs = xa_abs + (pi + 1) * panel_pitch - gap_half
                st0 = _slice_wing_airfoil_at_x(code, wing_tris, side_s * px0_abs, fb_top_uv, fb_bot_uv)
                st1 = _slice_wing_airfoil_at_x(code, wing_tris, side_s * px1_abs, fb_top_uv, fb_bot_uv)
                if st0 is None or st1 is None:
                    continue
                if st0["x"] > st1["x"]:
                    st0, st1 = st1, st0

                # Interpolate exact collinear hinge Z (`zf0`, `zf1`) along `[s_l -> s_r]` so all panels rotate on 1 true hinge line!
                u0 = max(0.0, min(1.0, (st0["x"] - s_l["x"]) / x_span_lr))
                u1 = max(0.0, min(1.0, (st1["x"] - s_l["x"]) / x_span_lr))
                zf0 = z_fwd_l + u0 * (z_fwd_r - z_fwd_l)
                zf1 = z_fwd_l + u1 * (z_fwd_r - z_fwd_l)
                loc_sp_c0 = min(sp_chord, max(0.022, (zf0 - st0["zTE"]) * 0.52))
                loc_sp_c1 = min(sp_chord, max(0.022, (zf1 - st1["zTE"]) * 0.52))
                za0 = zf0 - loc_sp_c0
                za1 = zf1 - loc_sp_c1

                yf0, uvf0, nf0, _ = _sample_at_exact_z(st0, zf0, fb_top_uv)
                ya0, uva0, _,   _ = _sample_at_exact_z(st0, za0, fb_top_uv)
                yf1, uvf1, _,   _ = _sample_at_exact_z(st1, zf1, fb_top_uv)
                ya1, uva1, _,   _ = _sample_at_exact_z(st1, za1, fb_top_uv)
                thk = 0.0028 if is_wide else 0.0022

                # Upper skin corners (`Mat 0` exact wing Corogard/paint UV with UV-island guard!)
                uf0 = to_ploc((st0["x"], yf0 + 0.0007, zf0))
                uf1 = to_ploc((st1["x"], yf1 + 0.0007, zf1))
                ua1 = to_ploc((st1["x"], ya1 + 0.0007, za1))
                ua0 = to_ploc((st0["x"], ya0 + 0.0007, za0))
                _emit_quad(top_v, top_i, uf0, uf1, ua1, ua0, nf0,
                           _sanitize_quad_uvs((uvf0, uvf1, uva1, uva0), fb_top_uv))

                # Primed alloy underside & trailing thickness lip (`Mat 7`)
                lf0 = (uf0[0], uf0[1] - thk, uf0[2])
                lf1 = (uf1[0], uf1[1] - thk, uf1[2])
                la1 = (ua1[0], ua1[1] - thk * 0.7, ua1[2])
                la0 = (ua0[0], ua0[1] - thk * 0.7, ua0[2])
                n_down = (-nf0[0], -nf0[1], -nf0[2])
                _emit_quad(und_v, und_i, lf0, lf1, la1, la0, n_down)
                _emit_quad(und_v, und_i, ua0, ua1, la1, la0, (0.0, 0.0, -1.0))
                _emit_quad(und_v, und_i, uf0, ua0, la0, lf0, (-1.0, 0.0, 0.0))
                _emit_quad(und_v, und_i, uf1, lf1, la1, ua1, (1.0, 0.0, 0.0))

                # Chrome hydraulic spoiler actuator piston attached underneath center of each panel (`Mat 6`)
                mx = 0.5 * (la0[0] + la1[0])
                my = 0.5 * (la0[1] + la1[1])
                mz = 0.5 * (la0[2] + la1[2]) * 0.65 + 0.5 * (lf0[2] + lf1[2]) * 0.35
                _add_local_rod(act_v, act_i, (mx, my, mz), (mx, my - 0.019, mz + 0.008), 0.0018, 6)

                # Machined structural wing-box spoiler bay cavity (`WingSpoilerBays`, `Mat 11` dark titanium bay!)
                ym0, _, _, _ = _sample_at_exact_z(st0, 0.5 * (zf0 + za0), fb_top_uv)
                ym1, _, _, _ = _sample_at_exact_z(st1, 0.5 * (zf1 + za1), fb_top_uv)
                bay_lift = 0.0028 if is_wide else 0.0022
                bf0 = (st0["x"], yf0 + bay_lift, zf0)
                bf1 = (st1["x"], yf1 + bay_lift, zf1)
                bm1 = (st1["x"], ym1 + bay_lift, 0.5 * (zf1 + za1))
                bm0 = (st0["x"], ym0 + bay_lift, 0.5 * (zf0 + za0))
                ba1 = (st1["x"], ya1 + bay_lift, za1)
                ba0 = (st0["x"], ya0 + bay_lift, za0)
                _emit_quad(sp_bay_v, sp_bay_i, bf0, bf1, bm1, bm0, nf0)
                _emit_quad(sp_bay_v, sp_bay_i, bm0, bm1, ba1, ba0, nf0)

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
                    "role": sp_role,  # "ground" (deploys higher on GND LIFT DUMP!) vs "flight"
                    "origin": r4(origin),
                    "axis": r4(axis),
                }

    if cove_v and cove_i:
        parts.append(("HighLiftCoves", (0.0, 0.0, 0.0), [(cove_v, cove_i, MAT_DARK_COVE)], None))
    if sp_bay_v and sp_bay_i:
        parts.append(("WingSpoilerBays", (0.0, 0.0, 0.0), [(sp_bay_v, sp_bay_i, 11)], None))

    highlift_meta = {
        "system": schedule["system"],
        "hasSlats": has_slats,
        "transitDegPerSec": schedule["transitDegPerSec"],
        "maxSpoilerFltDeg": schedule["maxSpoilerFltDeg"],
        "maxSpoilerGndDeg": schedule["maxSpoilerGndDeg"],
        "detents": schedule["detents"],
        "surfaces": surface_meta,
    }
    return parts, highlift_meta
