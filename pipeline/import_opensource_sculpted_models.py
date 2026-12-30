#!/usr/bin/env python3
"""
Winglet v4.0 Open-Source Sculpted 3D Airframe, Animated Sub-Systems & NavLights Compiler
========================================================================================
Compiles 25 real hand-sculpted open-source commercial aircraft models (`FlightGear fgdata/AI/Aircraft`):
  1. Multi-node articulated `.glb` export for interactive Flight Deck cockpit controls:
       - `AirframeBody`: primary sculpted fuselage, wings, horizontal & vertical stabilizers, nacelles
       - `NoseGear`: real sculpted 3D nose landing gear bogie/wheel hinged at nose gear bay roof
       - `PortMainGear` & `StarboardMainGear`: real sculpted 3D main landing gear bogies hinged at wing/belly wheel wells
       - `EngineRotor_L0`, `EngineRotor_R0` (+ `L1`, `R1` on 4-engine jets): real sculpted 3D turbofan/propeller
         blade disks centered on each engine's rotational axis for independent `ENG 1 / ENG 2` spool-up & shutdown!
  2. Mathematically exact 3D triangle-raycast & plane-slice Exterior Light Rig (`lights`):
       - `landingPort` / `landingStarboard`: exact Wing-Root Slat Leading-Edge airfoil nose (via triangle-edge plane slice)
       - `beaconTop` / `beaconBottom`: exact raycast Dorsal Fuselage Spine Crown & Ventral Belly surface heights
       - `wingInspectPort` / `wingInspectStarboard`: forward fuselage ice-inspection lights aimed at wings/engines
       - `navPort`, `navStarboard`, `navTail`, `strobePort`, `strobeStarboard`, `strobeTail`, `taxiNose`
  3. Extracts `engines` intake/exhaust 3D coordinates, `apuExhaust` tailcone nozzle, and 4-corner physical
     vertical stabilizer quads (`portTailQuadUV`, `starboardTailQuadUV`: `[RootLead, RootTrail, TipTrail, TipLead]`)
     for edge-to-edge full-bleed tail-fin projective homography!
"""

import os
import re
import json
import math
import struct
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from PIL import Image, ImageFile, ImageFilter

from airlines_registry import AIRLINES, FG_SUBFOLDER_TO_IATA
from gear_and_pbr_builder import (
    ensure_cc0_gear_pbr_textures,
    build_precision_3d_landing_gear,
    redraw_3d_projected_windows_doors_and_pbr,
)
from engine_1to1_builder import detect_and_excavate_jet_nacelles
from airframe_3d_refinement import (
    build_3d_wing_fuselage_karman_fillets,
    build_3d_sculpted_windows_and_doors,
    build_at72_3d_scimitar_propeller,
    build_3d_jet_rear_exhaust_nozzles,
    measure_exact_gear_bounds_25,
    build_3d_fuselage_title_decal_patches,
)
from highlift_3d_builder import build_3d_articulated_highlift_surfaces
from nose_cockpit_3d_builder import build_3d_cockpit_and_nose_probes

ImageFile.LOAD_TRUNCATED_IMAGES = True

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = "/tmp/fg_full_library"
UPSTREAM_INDEX_PATH = os.path.join(ROOT_DIR, "pipeline", "fg_upstream_index.json")

GLB_DIR = os.path.join(ROOT_DIR, "assets", "meshes", "glb")
WMESH_DIR = os.path.join(ROOT_DIR, "assets", "meshes", "wmesh")
WHITE_DIR = os.path.join(ROOT_DIR, "assets", "textures", "white")
LIV_DIR = os.path.join(ROOT_DIR, "assets", "textures", "liveries")
PBR_DIR = os.path.join(ROOT_DIR, "assets", "textures", "pbr")

os.makedirs(RAW_DIR, exist_ok=True)
for d in [GLB_DIR, WMESH_DIR, WHITE_DIR, LIV_DIR, PBR_DIR]:
    os.makedirs(d, exist_ok=True)

BASE_URL = "https://gitlab.com/flightgear/fgdata/-/raw/next/AI/Aircraft"

MAINLINE_PRIORITY = {
    "CathayPacific": 0, "Cathay": 1,
    "SingaporeAirlines": 0, "Singapore": 1,
    "KoreanAir": 0, "Korean": 1,
    "MalaysiaAirlines": 0, "Malaysia": 1,
    "AirAsia": 0, "AirAsiaX": 1,
    "GarudaIndonesia": 0, "Garuda": 1,
    "EtihadAirways": 0, "Etihad": 1,
    "QatarAirways": 0, "Qatar": 1,
    "SouthAfricanAirways": 0, "SouthAfrican": 1,
    "Lufthansa": 0, "LufthansaCityline": 2,
    "AirFrance": 0, "Hop": 2,
    "Swiss": 0, "SwissAir": 1,
    "SAS": 0, "ScandinavianAirlines": 1, "Scandinavian": 2,
    "Iberia": 0, "IberiaRegional": 2,
    "LOT": 0, "LOT-Nordica": 2,
    "Icelandair": 0, "IcelandAir": 1,
    "TurkishAirlines": 0, "Turkish": 1,
    "WizzAir": 0, "Wizz": 1,
    "Delta": 0, "DeltaConnection": 2,
    "UnitedAirlines": 0, "United": 1,
    "AmericanAirlines": 0, "American": 1, "AmericanEagle": 2,
    "AirCanada": 0, "AirCanadaExpress": 2,
    "AeroMexico": 0, "Aeromexico": 1, "AeroMexicoConnect": 2,
}

SCULPTED_AIRFRAMES = [
    {
        "code": "A359", "name": "Airbus A350-900", "manufacturer": "Airbus", "family": "A350 XWB",
        "bodyType": "widebody", "lengthM": 66.80, "wingspanM": 64.75, "heightM": 17.05,
        "cruiseMach": 0.85, "rangeKm": 15370, "enginesLabel": "2× Rolls-Royce Trent XWB-84", "engineCount": 2,
        "fgFolder": "A350", "acFile": "359.ac", "texFiles": ["359-tex.png"], "navLightsXml": "359-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A35K", "name": "Airbus A350-1000", "manufacturer": "Airbus", "family": "A350 XWB",
        "bodyType": "widebody", "lengthM": 73.79, "wingspanM": 64.75, "heightM": 17.08,
        "cruiseMach": 0.85, "rangeKm": 16100, "enginesLabel": "2× Rolls-Royce Trent XWB-97", "engineCount": 2,
        "fgFolder": "A350", "acFile": "359.ac", "texFiles": ["359-tex.png"], "navLightsXml": "359-NavLights.xml",
        "stretch": {"ratio": 73.79 / 66.80}, "autoUpstream": False,
        "manualUpstream": {"QR": ["Qatar"]},
    },
    {
        "code": "A388", "name": "Airbus A380-800", "manufacturer": "Airbus", "family": "A380",
        "bodyType": "superjumbo", "lengthM": 72.72, "wingspanM": 79.75, "heightM": 24.09,
        "cruiseMach": 0.85, "rangeKm": 14800, "enginesLabel": "4× GP7200 / Rolls-Royce Trent 900", "engineCount": 4,
        "fgFolder": "A380", "acFile": "388.ac", "texFiles": ["388-tex.png"], "navLightsXml": "388-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A339", "name": "Airbus A330-900neo", "manufacturer": "Airbus", "family": "A330neo",
        "bodyType": "widebody", "lengthM": 63.66, "wingspanM": 64.00, "heightM": 16.79,
        "cruiseMach": 0.82, "rangeKm": 13330, "enginesLabel": "2× Rolls-Royce Trent 7000", "engineCount": 2,
        "fgFolder": "339", "acFile": "339.ac", "texFiles": ["339-tex.png"], "navLightsXml": "339-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A333", "name": "Airbus A330-300", "manufacturer": "Airbus", "family": "A330",
        "bodyType": "widebody", "lengthM": 63.66, "wingspanM": 60.30, "heightM": 16.79,
        "cruiseMach": 0.82, "rangeKm": 11750, "enginesLabel": "2× Rolls-Royce Trent 772B", "engineCount": 2,
        "fgFolder": "A333", "acFile": "A333.ac", "texFiles": ["A333-tex.png"], "navLightsXml": "333-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A332", "name": "Airbus A330-200", "manufacturer": "Airbus", "family": "A330",
        "bodyType": "widebody", "lengthM": 58.82, "wingspanM": 60.30, "heightM": 17.39,
        "cruiseMach": 0.82, "rangeKm": 13450, "enginesLabel": "2× Rolls-Royce Trent 772 / CF6-80E1", "engineCount": 2,
        "fgFolder": "A332", "acFile": "A332.ac", "texFiles": ["A332-tex.png"], "navLightsXml": "332-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A346", "name": "Airbus A340-600", "manufacturer": "Airbus", "family": "A340",
        "bodyType": "widebody", "lengthM": 75.36, "wingspanM": 63.45, "heightM": 17.93,
        "cruiseMach": 0.83, "rangeKm": 14450, "enginesLabel": "4× Rolls-Royce Trent 556", "engineCount": 4,
        "fgFolder": "A346", "acFile": "A346.ac", "texFiles": ["A346-tex.png"], "navLightsXml": "346-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A321", "name": "Airbus A321-200 / neo", "manufacturer": "Airbus", "family": "A320 Family",
        "bodyType": "narrowbody", "lengthM": 44.51, "wingspanM": 35.80, "heightM": 11.76,
        "cruiseMach": 0.78, "rangeKm": 7400, "enginesLabel": "2× CFM LEAP-1A / IAE V2533", "engineCount": 2,
        "fgFolder": "A321", "acFile": "A321.ac", "texFiles": ["A321-tex.png"], "navLightsXml": "A321-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A320", "name": "Airbus A320-200 / neo", "manufacturer": "Airbus", "family": "A320 Family",
        "bodyType": "narrowbody", "lengthM": 37.57, "wingspanM": 35.80, "heightM": 11.76,
        "cruiseMach": 0.78, "rangeKm": 6300, "enginesLabel": "2× CFM LEAP-1A / CFM56-5B", "engineCount": 2,
        "fgFolder": "A320", "acFile": "A320.ac", "texFiles": ["A320-tex.png"], "navLightsXml": "A320-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A319", "name": "Airbus A319-100", "manufacturer": "Airbus", "family": "A320 Family",
        "bodyType": "narrowbody", "lengthM": 33.84, "wingspanM": 35.80, "heightM": 11.76,
        "cruiseMach": 0.78, "rangeKm": 6850, "enginesLabel": "2× CFM56-5B / IAE V2524", "engineCount": 2,
        "fgFolder": "A319", "acFile": "A319.ac", "texFiles": ["A319-tex.png"], "navLightsXml": "A319-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "A223", "name": "Airbus A220-300 (CS300)", "manufacturer": "Airbus", "family": "A220",
        "bodyType": "narrowbody", "lengthM": 38.70, "wingspanM": 35.10, "heightM": 11.50,
        "cruiseMach": 0.78, "rangeKm": 6700, "enginesLabel": "2× Pratt & Whitney PW1524G", "engineCount": 2,
        "fgFolder": "220", "acFile": "223.ac", "texFiles": ["223-tex.png"], "navLightsXml": "223-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "C919", "name": "COMAC C919-100ER", "manufacturer": "COMAC", "family": "C919",
        "bodyType": "narrowbody", "lengthM": 38.90, "wingspanM": 35.80, "heightM": 11.95,
        "cruiseMach": 0.78, "rangeKm": 5555, "enginesLabel": "2× CFM LEAP-1C", "engineCount": 2,
        "fgFolder": "220", "acFile": "223.ac", "texFiles": ["223-tex.png"], "navLightsXml": "223-NavLights.xml",
        "stretch": {"ratio": 1.015}, "autoUpstream": False, "manualUpstream": {},
    },
    {
        "code": "B77W", "name": "Boeing 777-300ER", "manufacturer": "Boeing", "family": "777",
        "bodyType": "widebody", "lengthM": 73.86, "wingspanM": 64.80, "heightM": 18.50,
        "cruiseMach": 0.84, "rangeKm": 13650, "enginesLabel": "2× GE90-115B", "engineCount": 2,
        "fgFolder": "777", "acFile": "77W.ac", "texFiles": ["77W-tex.png"], "navLightsXml": "77W-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B789", "name": "Boeing 787-9 Dreamliner", "manufacturer": "Boeing", "family": "787 Dreamliner",
        "bodyType": "widebody", "lengthM": 62.81, "wingspanM": 60.12, "heightM": 17.02,
        "cruiseMach": 0.85, "rangeKm": 14010, "enginesLabel": "2× GEnx-1B / Trent 1000", "engineCount": 2,
        "fgFolder": "787", "acFile": "789.ac", "texFiles": ["789-tex.png"], "navLightsXml": "789-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B788", "name": "Boeing 787-8 Dreamliner", "manufacturer": "Boeing", "family": "787 Dreamliner",
        "bodyType": "widebody", "lengthM": 56.72, "wingspanM": 60.12, "heightM": 16.92,
        "cruiseMach": 0.85, "rangeKm": 13530, "enginesLabel": "2× GEnx-1B64 / Trent 1000", "engineCount": 2,
        "fgFolder": "787", "acFile": "788.ac", "texFiles": ["788-tex.png"], "navLightsXml": "788-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B78X", "name": "Boeing 787-10 Dreamliner", "manufacturer": "Boeing", "family": "787 Dreamliner",
        "bodyType": "widebody", "lengthM": 68.28, "wingspanM": 60.12, "heightM": 17.02,
        "cruiseMach": 0.85, "rangeKm": 11730, "enginesLabel": "2× GEnx-1B76 / Trent 1000-TEN", "engineCount": 2,
        "fgFolder": "787", "acFile": "789.ac", "texFiles": ["789-tex.png"], "navLightsXml": "789-NavLights.xml",
        "stretch": {"ratio": 68.28 / 62.81}, "autoUpstream": False,
        "manualUpstream": {"NH": ["ANA"], "KL": ["KLM"], "UA": ["UnitedAirlines"], "BA": ["BritishAirways"]},
    },
    {
        "code": "B748", "name": "Boeing 747-8 Intercontinental", "manufacturer": "Boeing", "family": "747",
        "bodyType": "superjumbo", "lengthM": 76.25, "wingspanM": 68.40, "heightM": 19.35,
        "cruiseMach": 0.86, "rangeKm": 14320, "enginesLabel": "4× GEnx-2B67 (Chevron Nacelles)", "engineCount": 4,
        "fgFolder": "747", "acFile": "74N.ac", "texFiles": ["74N-tex.png"], "navLightsXml": "74N-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B744", "name": "Boeing 747-400 Passenger", "manufacturer": "Boeing", "family": "747",
        "bodyType": "superjumbo", "lengthM": 70.66, "wingspanM": 64.44, "heightM": 19.40,
        "cruiseMach": 0.85, "rangeKm": 13450, "enginesLabel": "4× PW4056 / CF6-80C2", "engineCount": 4,
        "fgFolder": "747", "acFile": "744.ac", "texFiles": ["744-tex.png"], "navLightsXml": "744-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B763", "name": "Boeing 767-300ER WL", "manufacturer": "Boeing", "family": "767",
        "bodyType": "widebody", "lengthM": 54.94, "wingspanM": 50.90, "heightM": 15.85,
        "cruiseMach": 0.80, "rangeKm": 11070, "enginesLabel": "2× CF6-80C2B7F", "engineCount": 2,
        "fgFolder": "767", "acFile": "76W.ac", "texFiles": ["763-tex.png", "76W-tex.png"], "navLightsXml": "76W-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B752", "name": "Boeing 757-200 WL", "manufacturer": "Boeing", "family": "757",
        "bodyType": "narrowbody", "lengthM": 47.32, "wingspanM": 41.10, "heightM": 13.56,
        "cruiseMach": 0.80, "rangeKm": 7222, "enginesLabel": "2× Rolls-Royce RB211-535E4", "engineCount": 2,
        "fgFolder": "757", "acFile": "757-200.ac", "texFiles": ["757-200-tex.png"], "navLightsXml": None,
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B739", "name": "Boeing 737-900ER / MAX Scimitar", "manufacturer": "Boeing", "family": "737 Split-Scimitar",
        "bodyType": "narrowbody", "lengthM": 42.11, "wingspanM": 35.79, "heightM": 12.55,
        "cruiseMach": 0.79, "rangeKm": 5925, "enginesLabel": "2× CFM56-7B27 / LEAP-1B", "engineCount": 2,
        "fgFolder": "739", "acFile": "73J.ac", "texFiles": ["73J-tex.png"], "navLightsXml": "739-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "B738", "name": "Boeing 737-800 NG", "manufacturer": "Boeing", "family": "737 NG",
        "bodyType": "narrowbody", "lengthM": 39.47, "wingspanM": 35.79, "heightM": 12.55,
        "cruiseMach": 0.78, "rangeKm": 5436, "enginesLabel": "2× CFM56-7B26", "engineCount": 2,
        "fgFolder": "738", "acFile": "737-800.ac", "texFiles": ["738-tex.png"], "navLightsXml": "738-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "E190", "name": "Embraer E190-100", "manufacturer": "Embraer", "family": "E-Jet",
        "bodyType": "regional", "lengthM": 36.24, "wingspanM": 28.72, "heightM": 10.57,
        "cruiseMach": 0.78, "rangeKm": 4537, "enginesLabel": "2× GE CF34-10E", "engineCount": 2,
        "fgFolder": "E90", "acFile": "E90.ac", "texFiles": ["E90-tex.png"], "navLightsXml": "E90-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "CRJ9", "name": "Bombardier CRJ-900 (T-Tail)", "manufacturer": "Bombardier", "family": "CRJ Series",
        "bodyType": "regional", "lengthM": 36.40, "wingspanM": 24.85, "heightM": 7.57,
        "cruiseMach": 0.78, "rangeKm": 2876, "enginesLabel": "2× GE CF34-8C5 (Rear Fuselage)", "engineCount": 2,
        "fgFolder": "CR9", "acFile": "CR9.ac", "texFiles": ["CR9-tex.png"], "navLightsXml": "CR9-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
    {
        "code": "AT72", "name": "ATR 72-600 Turboprop", "manufacturer": "ATR", "family": "ATR 72",
        "bodyType": "regional", "lengthM": 27.17, "wingspanM": 27.05, "heightM": 7.65,
        "cruiseMach": 0.45, "rangeKm": 1528, "enginesLabel": "2× Pratt & Whitney PW127M", "engineCount": 2,
        "fgFolder": "AT7", "acFile": "AT7.ac", "texFiles": ["AT7-tex.png"], "navLightsXml": "AT7-NavLights.xml",
        "stretch": None, "autoUpstream": True,
    },
]

RETRO_UPSTREAM_REMAP = {
    ("A320", "MU"): "A320_MU_CLASSIC90",
    ("B738", "MU"): "B738_MU_CLASSIC90",
    ("A346", "MU"): "A346_MU_CLASSIC90",
    ("A332", "MU"): "A332_MU_CLASSIC90",
}


def fetch_file(url, dest, min_bytes=400):
    if os.path.exists(dest) and os.path.getsize(dest) > min_bytes:
        return True
    subprocess.run(["curl", "-sfL", "--retry", "2", url, "-o", dest], check=False)
    if os.path.exists(dest) and os.path.getsize(dest) > min_bytes:
        with open(dest, "rb") as f:
            head = f.read(24)
        if b"<!DOCTYPE" in head or b"<html" in head:
            os.remove(dest)
            return False
        return True
    if os.path.exists(dest):
        os.remove(dest)
    return False


def debrand_house_paintkit(code, img):
    orig_w, orig_h = img.size
    work = img.resize((1024, 1024), Image.Resampling.LANCZOS) if (orig_w, orig_h) != (1024, 1024) else img.copy()
    arr = np.array(work, dtype=np.int32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = (r + g + b) // 3

    if code in ("A223", "C919", "A339", "B748", "CRJ9", "AT72"):
        blue_mask = ((b - r) >= 16) & ((b - np.minimum(r, g)) >= 11)
        red_house = ((r - g) >= 42) & ((r - b) >= 42) if code == "AT72" else np.zeros_like(blue_mask)
        house_mask = blue_mask | red_house
        m_img = Image.fromarray((house_mask * 255).astype(np.uint8), mode="L").filter(ImageFilter.MaxFilter(15))
        dilated = np.asarray(m_img) > 0
        replace = house_mask | (dilated & (lum > 152))
        # Match exact local fuselage vertical shading gradient instead of constant 230 so zero ghost letter silhouettes remain!
        clean_fill = arr[:, :, 0:3].copy()
        clean_fill[replace] = 226
        bg_smooth = np.asarray(
            Image.fromarray(clean_fill.astype(np.uint8), mode="RGB").filter(ImageFilter.GaussianBlur(radius=14)),
            dtype=np.int32,
        )
        arr[replace, 0:3] = bg_smooth[replace]

    erase_boxes = {
        "A223": [(665, 30, 762, 120), (665, 160, 762, 184), (256, 292, 345, 316), (150, 912, 500, 1018)],
        "C919": [(665, 30, 762, 120), (665, 160, 762, 184), (256, 292, 345, 316), (150, 912, 500, 1018)],
        "A339": [(745, 145, 808, 164), (215, 900, 268, 918), (362, 708, 515, 790)],
        "CRJ9": [(168, 110, 280, 156), (852, 128, 896, 154), (718, 895, 855, 942), (110, 905, 150, 936)],
        "B738": [(730, 920, 1023, 1023)],
        "A333": [(670, 0, 845, 36)],
        "A332": [(845, 945, 975, 1023)],
        "A346": [(120, 495, 195, 540), (110, 710, 185, 800)],
    }
    for (x0, y0, x1, y1) in erase_boxes.get(code, []):
        arr[y0:y1, x0:x1, 0:3] = 230

    cleaned = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    if (orig_w, orig_h) != (1024, 1024):
        cleaned = cleaned.resize((orig_w, orig_h), Image.Resampling.LANCZOS)
    return cleaned


def resolve_upstream_candidates(spec, upstream_index):
    if not spec.get("autoUpstream", True):
        return spec.get("manualUpstream", {})
    fg_subs = upstream_index.get(spec["fgFolder"], [])
    by_iata = {}
    for sub in fg_subs:
        iata = FG_SUBFOLDER_TO_IATA.get(sub)
        if iata:
            by_iata.setdefault(iata, []).append(sub)
    for iata in by_iata:
        by_iata[iata].sort(key=lambda s: (MAINLINE_PRIORITY.get(s, 1), s))
    return by_iata


def download_all_upstream_assets(only_codes=None):
    with open(UPSTREAM_INDEX_PATH, encoding="utf-8") as f:
        upstream_index = json.load(f)

    for spec in SCULPTED_AIRFRAMES:
        if only_codes and spec["code"] not in only_codes:
            continue
        ac_dest = os.path.join(RAW_DIR, spec["acFile"])
        fetch_file(f"{BASE_URL}/{spec['fgFolder']}/Models/{spec['acFile']}", ac_dest, min_bytes=1200)
        if spec.get("navLightsXml"):
            lx_dest = os.path.join(RAW_DIR, spec["navLightsXml"])
            fetch_file(f"{BASE_URL}/{spec['fgFolder']}/Lights/{spec['navLightsXml']}", lx_dest, min_bytes=200)

    tasks = []
    for spec in SCULPTED_AIRFRAMES:
        code = spec["code"]
        if only_codes and code not in only_codes:
            continue
        fg_folder = spec["fgFolder"]
        tex_files = spec["texFiles"]
        tasks.append((code, "WHITE", fg_folder, ["Default", "default"], tex_files))
        cand_map = resolve_upstream_candidates(spec, upstream_index)
        for iata, sub_list in cand_map.items():
            tasks.append((code, iata, fg_folder, sub_list, tex_files))

    def worker(item):
        code, tag, fg_folder, sub_list, tex_files = item
        chosen_raw = None
        for sub in sub_list:
            for tf in tex_files:
                raw_png = os.path.join(RAW_DIR, f"{fg_folder}_{sub}_{tf}")
                ok = fetch_file(f"{BASE_URL}/{fg_folder}/Textures/{sub}/{tf}", raw_png, min_bytes=1200)
                if not ok and tag == "WHITE":
                    ok = fetch_file(f"{BASE_URL}/{fg_folder}/Textures/{tf}", raw_png, min_bytes=1200)
                if ok:
                    try:
                        Image.open(raw_png).verify()
                        chosen_raw = raw_png
                        break
                    except Exception:
                        if os.path.exists(raw_png):
                            os.remove(raw_png)
            if chosen_raw:
                break

        if not chosen_raw:
            return (code, tag, False, None)

        img = Image.open(chosen_raw).convert("RGBA")
        if img.width < 1024:
            img = img.resize((1024, 1024), Image.Resampling.LANCZOS)
        elif img.width > 2048:
            img = img.resize((2048, 2048), Image.Resampling.LANCZOS)

        if tag == "WHITE":
            img = debrand_house_paintkit(code, img)
            if img.size != (2048, 2048):
                img = img.resize((2048, 2048), Image.Resampling.LANCZOS)
            img = img.filter(ImageFilter.UnsharpMask(radius=1.15, percent=85, threshold=3))
            img.save(os.path.join(WHITE_DIR, f"{code}_WHITE.png"), optimize=True)
            img.save(os.path.join(LIV_DIR, f"{code}_WHITE.png"), optimize=True)
            return (code, tag, True, f"{code}_WHITE")

        retro_id = RETRO_UPSTREAM_REMAP.get((code, tag))
        if retro_id:
            img.save(os.path.join(LIV_DIR, f"{retro_id}.png"), optimize=True)
            return (code, tag, True, retro_id)

        img.save(os.path.join(LIV_DIR, f"{code}_{tag}.png"), optimize=True)
        return (code, tag, True, f"{code}_{tag}")

    upstream_by_code = {s["code"]: [] for s in SCULPTED_AIRFRAMES}
    retro_saved = []
    ok_cnt = 0
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = [ex.submit(worker, t) for t in tasks]
        for fut in as_completed(futs):
            code, tag, ok, out_id = fut.result()
            if ok:
                ok_cnt += 1
                if tag != "WHITE":
                    if out_id and out_id.endswith("_CLASSIC90"):
                        retro_saved.append(out_id)
                    else:
                        upstream_by_code[code].append(tag)

    for code in upstream_by_code:
        upstream_by_code[code].sort()
    print(f"Downloaded & verified {ok_cnt} / {len(tasks)} upstream paintkits & airline liveries!")
    return upstream_by_code, sorted(retro_saved)


def parse_navlights_xml_raw(xml_path):
    if not xml_path or not os.path.exists(xml_path):
        return {}
    with open(xml_path, errors="ignore") as f:
        txt = f.read()
    out = {}
    for block in re.findall(r"<model>(.*?)</model>", txt, flags=re.S):
        nm_m = re.search(r"<name>\s*([^<\s]+)\s*</name>", block)
        xm_m = re.search(r"<x-m>\s*([-+0-9.eE]+)\s*</x-m>", block)
        ym_m = re.search(r"<y-m>\s*([-+0-9.eE]+)\s*</y-m>", block)
        zm_m = re.search(r"<z-m>\s*([-+0-9.eE]+)\s*</z-m>", block)
        if nm_m and xm_m and ym_m and zm_m:
            x_ac = float(xm_m.group(1))
            y_ac = float(zm_m.group(1))
            z_ac = -float(ym_m.group(1))
            out[nm_m.group(1)] = (z_ac, y_ac, -x_ac)
    return out


def ray_vertical_y(tris, x0, z0):
    """Exact Y surface intersections of vertical line (X=x0, Z=z0) with 3D triangles."""
    ys = []
    for tri in tris:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = [p for p, _ in tri]
        if min(x1, x2, x3) - 0.015 <= x0 <= max(x1, x2, x3) + 0.015 and min(z1, z2, z3) - 0.015 <= z0 <= max(z1, z2, z3) + 0.015:
            det = (z2 - z3) * (x1 - x3) + (x3 - x2) * (z1 - z3)
            if abs(det) < 1e-8:
                continue
            w1 = ((z2 - z3) * (x0 - x3) + (x3 - x2) * (z0 - z3)) / det
            w2 = ((z3 - z1) * (x0 - x3) + (x1 - x3) * (z0 - z3)) / det
            w3 = 1.0 - w1 - w2
            if w1 >= -0.03 and w2 >= -0.03 and w3 >= -0.03:
                ys.append(w1 * y1 + w2 * y2 + w3 * y3)
    return ys


def slice_plane_x(tris, x_slice):
    """Intersects all triangle edges with plane X = x_slice -> list of (y_int, z_int)."""
    hits = []
    for tri in tris:
        pts = [p for p, _ in tri]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, pb = pts[a], pts[b]
            if (pa[0] - x_slice) * (pb[0] - x_slice) <= 0 and abs(pb[0] - pa[0]) > 1e-6:
                t = (x_slice - pa[0]) / (pb[0] - pa[0])
                if 0.0 <= t <= 1.0:
                    hits.append((pa[1] + t * (pb[1] - pa[1]), pa[2] + t * (pb[2] - pa[2])))
    return hits


def slice_plane_z(tris, z_slice):
    """Intersects all triangle edges with plane Z = z_slice -> list of (x_int, y_int)."""
    hits = []
    for tri in tris:
        pts = [p for p, _ in tri]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, pb = pts[a], pts[b]
            if (pa[2] - z_slice) * (pb[2] - z_slice) <= 0 and abs(pb[2] - pa[2]) > 1e-6:
                t = (z_slice - pa[2]) / (pb[2] - pa[2])
                if 0.0 <= t <= 1.0:
                    hits.append((pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1])))
    return hits


def extract_4corner_tail_quad(tail_3d_uv_pairs):
    """
    Extracts the 4 physical corners of a vertical stabilizer in UV space:
    [RootLead, RootTrail, TipTrail, TipLead] -> enables exact 4-corner full-bleed homography!
    """
    if len(tail_3d_uv_pairs) < 4:
        return None
    ys = [p[1] for p, _ in tail_3d_uv_pairs]
    y0, y1 = min(ys), max(ys)
    h = max(0.01, y1 - y0)
    root_band = [(p, uv) for p, uv in tail_3d_uv_pairs if p[1] <= y0 + 0.22 * h]
    tip_band = [(p, uv) for p, uv in tail_3d_uv_pairs if p[1] >= y1 - 0.22 * h]
    if len(root_band) < 2 or len(tip_band) < 2:
        return None

    root_lead = max(root_band, key=lambda item: item[0][2])[1]
    root_trail = min(root_band, key=lambda item: item[0][2])[1]
    tip_trail = min(tip_band, key=lambda item: item[0][2])[1]
    tip_lead = max(tip_band, key=lambda item: item[0][2])[1]
    return [
        [round(root_lead[0], 4), round(root_lead[1], 4)],
        [round(root_trail[0], 4), round(root_trail[1], 4)],
        [round(tip_trail[0], 4), round(tip_trail[1], 4)],
        [round(tip_lead[0], 4), round(tip_lead[1], 4)],
    ]


def build_smooth_submesh(tris_list, face_normals_list, local_origin=(0.0, 0.0, 0.0)):
    """Builds smooth crease-angle vertex buffer & index buffer translated relative to `local_origin`."""
    if not tris_list:
        return [], []
    cos_crease = math.cos(math.radians(62.0))
    pos_to_faces = {}
    for fi, tri in enumerate(tris_list):
        for p, _ in tri:
            pos_to_faces.setdefault((round(p[0], 4), round(p[1], 4), round(p[2], 4)), []).append(fi)

    ox, oy, oz = local_origin
    unique_verts = {}
    out_verts = []
    out_indices = []
    for fi, tri in enumerate(tris_list):
        fn = face_normals_list[fi]
        for p, uv in tri:
            key = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
            sx = sy = sz = 0.0
            for nfi in pos_to_faces[key]:
                ofn = face_normals_list[nfi]
                if fn[0]*ofn[0] + fn[1]*ofn[1] + fn[2]*ofn[2] >= cos_crease:
                    sx += ofn[0]; sy += ofn[1]; sz += ofn[2]
            sl = math.sqrt(sx*sx + sy*sy + sz*sz) or 1.0
            sn = (sx/sl, sy/sl, sz/sl)
            vkey = (key, (round(sn[0], 3), round(sn[1], 3), round(sn[2], 3)), (round(uv[0], 4), round(uv[1], 4)))
            idx = unique_verts.get(vkey)
            if idx is None:
                idx = len(out_verts)
                unique_verts[vkey] = idx
                out_verts.append((p[0] - ox, p[1] - oy, p[2] - oz, sn[0], sn[1], sn[2], uv[0], uv[1]))
            out_indices.append(idx)
    return out_verts, out_indices


def parse_and_compile_sculpted_ac(spec, upstream_tags, retro_ids=None, meshes_only=False):
    code = spec["code"]
    ac_path = os.path.join(RAW_DIR, spec["acFile"])
    with open(ac_path, errors="ignore") as f:
        lines = [l.strip() for l in f]

    body_all_tris = []
    body_prim_tris = []
    gear_all_tris = []
    prop_all_tris = []

    i = 0
    while i < len(lines):
        if lines[i] == "OBJECT poly":
            name = ""
            loc = [0.0, 0.0, 0.0]
            verts = []
            surfs = []
            i += 1
            while i < len(lines) and not lines[i].startswith("OBJECT "):
                s = lines[i]
                if s.startswith("name "):
                    name = s[5:].strip('"')
                elif s.startswith("loc "):
                    loc = [float(x) for x in s.split()[1:4]]
                elif s.startswith("numvert "):
                    nv = int(s.split()[1])
                    for k in range(1, nv + 1):
                        vx, vy, vz = [float(x) for x in lines[i + k].split()[:3]]
                        x_ac, y_ac, z_ac = vx + loc[0], vy + loc[1], vz + loc[2]
                        verts.append((z_ac, y_ac, -x_ac))
                    i += nv
                elif s.startswith("SURF "):
                    flags = int(s.split()[1], 16)
                    two_sided = (flags & 0x20) != 0
                    while i + 1 < len(lines) and not lines[i + 1].startswith("refs "):
                        i += 1
                    i += 1
                    nr = int(lines[i].split()[1])
                    poly = []
                    for k in range(1, nr + 1):
                        parts = lines[i + k].split()
                        poly.append((int(parts[0]), float(parts[1]), 1.0 - float(parts[2])))
                    surfs.append((poly, two_sided))
                    i += nr
                i += 1

            low_name = name.lower()
            if any(g in low_name for g in ("lowerbecon", "cylinder.001")):
                continue
            is_gear = any(g in low_name for g in ("gear", "wheel", "tyre"))
            is_prop = ("prop" in low_name)

            for poly, two_sided in surfs:
                if len(poly) < 3:
                    continue
                for t in range(1, len(poly) - 1):
                    p0, p1, p2 = poly[0], poly[t], poly[t + 1]
                    tri = [
                        (verts[p0[0]], (p0[1], p0[2])),
                        (verts[p1[0]], (p1[1], p1[2])),
                        (verts[p2[0]], (p2[1], p2[2])),
                    ]
                    if is_prop:
                        prop_all_tris.append(tri)
                    elif is_gear:
                        gear_all_tris.append(tri)
                        if two_sided:
                            gear_all_tris.append([tri[0], tri[2], tri[1]])
                    else:
                        body_prim_tris.append(tri)
                        body_all_tris.append(tri)
                        if two_sided:
                            body_all_tris.append([tri[0], tri[2], tri[1]])
        else:
            i += 1

    stretch_cfg = spec.get("stretch")
    stretch_fn = lambda p: p
    if stretch_cfg:
        ratio = stretch_cfg["ratio"]
        zs_raw = [c[0][2] for tri in body_all_tris for c in tri]
        z_mid_raw = (min(zs_raw) + max(zs_raw)) * 0.5
        raw_len = max(zs_raw) - min(zs_raw)
        delta_half = raw_len * (ratio - 1.0) * 0.5
        wing_zone = raw_len * 0.16

        def stretch_pt(p):
            x, y, z = p
            dz = z - z_mid_raw
            if dz > wing_zone:
                t = min(1.0, (dz - wing_zone) / (raw_len * 0.18))
                return (x, y, z + delta_half * t)
            elif dz < -wing_zone:
                t = min(1.0, (-dz - wing_zone) / (raw_len * 0.18))
                return (x, y, z - delta_half * t)
            return p

        stretch_fn = stretch_pt
        body_all_tris = [[(stretch_pt(p), uv) for p, uv in tri] for tri in body_all_tris]
        body_prim_tris = [[(stretch_pt(p), uv) for p, uv in tri] for tri in body_prim_tris]
        gear_all_tris = [[(stretch_pt(p), uv) for p, uv in tri] for tri in gear_all_tris]
        prop_all_tris = [[(stretch_pt(p), uv) for p, uv in tri] for tri in prop_all_tris]

    # Normalize based on retracted cruise airframe dimensions so scale stays 100% consistent!
    xs = [c[0][0] for tri in body_all_tris for c in tri]
    ys = [c[0][1] for tri in body_all_tris for c in tri]
    zs = [c[0][2] for tri in body_all_tris for c in tri]
    cx = (min(xs) + max(xs)) * 0.5
    cy = (min(ys) + max(ys)) * 0.36
    cz = (min(zs) + max(zs)) * 0.5
    max_dim = max(max(xs) - min(xs), max(zs) - min(zs))
    scale = 4.65 / max(1.0, max_dim)

    def to_norm(p):
        sp = stretch_fn(p)
        return ((sp[0] - cx) * scale, (sp[1] - cy) * scale, (sp[2] - cz) * scale)

    def normalize_tri_list(tlist):
        nt, fns = [], []
        for tri in tlist:
            pts = [((p[0] - cx) * scale, (p[1] - cy) * scale, (p[2] - cz) * scale) for p, _ in tri]
            uvs = [uv for _, uv in tri]
            ax, ay, az = pts[1][0]-pts[0][0], pts[1][1]-pts[0][1], pts[1][2]-pts[0][2]
            bx, by, bz = pts[2][0]-pts[0][0], pts[2][1]-pts[0][1], pts[2][2]-pts[0][2]
            nx, ny, nz = ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx
            nl = math.sqrt(nx*nx + ny*ny + nz*nz)
            if nl < 1e-9:
                continue
            nt.append(list(zip(pts, uvs)))
            fns.append((nx / nl, ny / nl, nz / nl))
        return nt, fns

    norm_tris, face_normals = normalize_tri_list(body_all_tris)
    prim_norm, prim_fns = normalize_tri_list(body_prim_tris)
    gear_norm, gear_fns = normalize_tri_list(gear_all_tris)
    prop_norm, _ = normalize_tri_list(prop_all_tris)

    nxs = [c[0][0] for tri in prim_norm for c in tri]
    nys = [c[0][1] for tri in prim_norm for c in tri]
    nzs = [c[0][2] for tri in prim_norm for c in tri]
    min_x, max_x = min(nxs), max(nxs)
    min_y, max_y = min(nys), max(nys)
    min_z, max_z = min(nzs), max(nzs)

    # Exact Fuselage Half-Width via Z-plane slice across pure forward cabin (0.45 * max_z)
    fwd_cabin_slice = slice_plane_z(prim_norm, 0.45 * max_z)
    fus_radius = max((abs(hx) for hx, _ in fwd_cabin_slice), default=0.21)

    y_fin_base = min_y + (0.38 if code in ("CRJ9", "AT72") else 0.48) * (max_y - min_y)
    z_fin_aft = min_z + 0.38 * (max_z - min_z)

    tip_ys = [p[1] for tri in prim_norm for p, _ in tri if abs(p[0]) > 0.90 * max_x]
    tip_y_min = min(tip_ys) if tip_ys else 0.0
    tip_y_span = (max(tip_ys) - min(tip_ys)) if tip_ys else 0.0
    has_vertical_winglets = tip_y_span > 0.095 and code not in ("B77W", "B789", "B788", "B78X", "B748", "AT72")

    port_tail_polys, star_tail_polys = [], []
    port_tail_pairs, star_tail_pairs = [], []
    port_fus_polys, star_fus_polys = [], []
    port_fus_pts, star_fus_pts = [], []
    port_wl_polys, star_wl_polys = [], []

    for tri, fn in zip(prim_norm, prim_fns):
        pts = [p for p, _ in tri]
        uvs = [uv for _, uv in tri]
        u_span = max(u for u, _ in uvs) - min(u for u, _ in uvs)
        v_span = max(v for _, v in uvs) - min(v for _, v in uvs)
        yc = sum(p[1] for p in pts) / 3.0
        zc = sum(p[2] for p in pts) / 3.0
        xc = sum(abs(p[0]) for p in pts) / 3.0
        raw_x_avg = sum(p[0] for p in pts) / 3.0
        poly_uv = [[round(u, 4), round(v, 4)] for u, v in uvs]

        if u_span <= 0.38 and v_span <= 0.42 and yc > y_fin_base and zc < z_fin_aft and xc < 0.18 and abs(fn[0]) > 0.75:
            if fn[0] > 0:
                port_tail_polys.append(poly_uv)
                port_tail_pairs.extend(tri)
            else:
                star_tail_polys.append(poly_uv)
                star_tail_pairs.extend(tri)

        if has_vertical_winglets and u_span <= 0.35 and v_span <= 0.35 and xc > 0.90 * max_x and yc > tip_y_min + 0.025 and abs(fn[0]) > 0.72:
            if raw_x_avg > 0:
                port_wl_polys.append(poly_uv)
            else:
                star_wl_polys.append(poly_uv)

        if u_span <= 0.95 and v_span <= 0.28 and all(abs(p[0]) <= fus_radius * 1.16 for p in pts) and abs(fn[0]) > 0.34 and yc < y_fin_base * 0.97:
            if fn[0] > 0:
                port_fus_polys.append(poly_uv)
            else:
                star_fus_polys.append(poly_uv)
            if abs(fn[0]) > 0.50 and 0.14 <= fn[1] <= 0.76:
                for e0, e1 in ((0, 1), (1, 2), (2, 0)):
                    p_a, uv_a = tri[e0]
                    p_b, uv_b = tri[e1]
                    for step in range(7):
                        t_l = step / 6.0
                        pz = p_a[2] + (p_b[2] - p_a[2]) * t_l
                        py = p_a[1] + (p_b[1] - p_a[1]) * t_l
                        pu = uv_a[0] + (uv_b[0] - uv_a[0]) * t_l
                        pv = uv_a[1] + (uv_b[1] - uv_a[1]) * t_l
                        if -0.55 * max_z <= pz <= 0.78 * max_z:
                            if fn[0] > 0:
                                port_fus_pts.append((pz, py, pu, pv))
                            else:
                                star_fus_pts.append((pz, py, pu, pv))

    def clean_poly_cluster(polys, max_u_spread=0.25, max_v_spread=0.25):
        if not polys:
            return [], None
        med_u = sorted(sum(pt[0] for pt in poly)/3.0 for poly in polys)[len(polys)//2]
        med_v = sorted(sum(pt[1] for pt in poly)/3.0 for poly in polys)[len(polys)//2]
        kept = [
            poly for poly in polys
            if abs(sum(pt[0] for pt in poly)/3.0 - med_u) < max_u_spread
            and abs(sum(pt[1] for pt in poly)/3.0 - med_v) < max_v_spread
        ]
        if not kept:
            kept = polys
        us = [pt[0] for poly in kept for pt in poly]
        vs = [pt[1] for poly in kept for pt in poly]
        return kept, {
            "uMin": round(min(us), 4), "uMax": round(max(us), 4),
            "vMin": round(min(vs), 4), "vMax": round(max(vs), 4),
        }

    pt_polys, pt_box = clean_poly_cluster(port_tail_polys, 0.24, 0.25)
    st_polys, st_box = clean_poly_cluster(star_tail_polys, 0.24, 0.25)
    pf_polys, pf_box = clean_poly_cluster(port_fus_polys, 0.98, 0.17)
    sf_polys, sf_box = clean_poly_cluster(star_fus_polys, 0.98, 0.17)

    # Filter tail 3D-UV pairs to cluster box so 4-corner homography never picks an outlier vertex
    if pt_box:
        port_tail_pairs = [(p, uv) for p, uv in port_tail_pairs if pt_box["uMin"] - 0.02 <= uv[0] <= pt_box["uMax"] + 0.02 and pt_box["vMin"] - 0.02 <= uv[1] <= pt_box["vMax"] + 0.02]
    if st_box:
        star_tail_pairs = [(p, uv) for p, uv in star_tail_pairs if st_box["uMin"] - 0.02 <= uv[0] <= st_box["uMax"] + 0.02 and st_box["vMin"] - 0.02 <= uv[1] <= st_box["vMax"] + 0.02]

    pt_quad_uv = extract_4corner_tail_quad(port_tail_pairs)
    st_quad_uv = extract_4corner_tail_quad(star_tail_pairs)

    def extract_title_zone(fpts):
        if len(fpts) < 6:
            return None
        fwd = [u for z, y, u, v in fpts if z > 0.22 * max_z]
        aft = [u for z, y, u, v in fpts if z < -0.10 * max_z]
        if not fwd or not aft:
            return None
        nose_dir = 1 if (sum(fwd)/len(fwd)) > (sum(aft)/len(aft)) else -1
        band = [(z, y, u, v) for z, y, u, v in fpts if 0.10 * max_z <= z <= 0.70 * max_z]
        if not band:
            return None
        med_v = sorted(v for _, _, _, v in band)[len(band)//2]
        band = [(z, y, u, v) for z, y, u, v in band if abs(v - med_v) < 0.09]
        us = [u for _, _, u, _ in band]
        vs = sorted(v for _, _, _, v in band)
        return {
            "uMin": round(min(us), 4), "uMax": round(max(us), 4),
            "vMin": round(vs[int(len(vs)*0.28)], 4), "vMax": round(vs[int(len(vs)*0.68)], 4),
            "noseDirU": nose_dir,
        }

    port_title = extract_title_zone(port_fus_pts)
    star_title = extract_title_zone(star_fus_pts)

    # -----------------------------------------------------------------------
    # Detect Exact 3D Engine Nacelle Bores, Remove 100% of Old Flat Painted Fan Disks
    # & Extract Exact Full-Bore 3D Titanium Turbofan Sub-Meshes!
    # -----------------------------------------------------------------------
    def r3(pt): return [round(pt[0], 4), round(pt[1], 4), round(pt[2], 4)]

    exp_half = spec["engineCount"] // 2
    engines_meta = []
    rotor_defs = []  # [name, center_xyz, radius_er, tris, fns] for AT72 turboprop
    jet_rotor_parts = []
    static_duct_prims = []
    static_body_tris, static_body_fns = [], []

    if code == "AT72":
        # Exact turboprop propeller hub & radius from excluded `Prop_L / Prop_Blur_L` objects (ZERO old prop-blur cones left on body!)
        p_pts = [p for tri in prop_norm for p, _ in tri if p[0] > 0.08]
        if p_pts:
            ex = 0.5 * (min(p[0] for p in p_pts) + max(p[0] for p in p_pts))
            ey = 0.5 * (min(p[1] for p in p_pts) + max(p[1] for p in p_pts))
            er = 0.25 * ((max(p[0] for p in p_pts) - min(p[0] for p in p_pts)) + (max(p[1] for p in p_pts) - min(p[1] for p in p_pts)))
            # Anchor spinner base flush against front of turboprop nacelle cowling
            nac_front_zs = [
                p[2] for tri in prim_norm for p, _ in tri
                if math.hypot(p[0] - ex, p[1] - ey) <= er * 0.42 and p[2] > 0.0
            ]
            ez_fan = (max(nac_front_zs) + 0.025) if nac_front_zs else (sum(p[2] for p in p_pts) / len(p_pts))
        else:
            ex, ey, ez_fan, er = 0.68, 0.05, 0.42, 0.34
        ez_exh = ez_fan - er * 2.6
        engines_meta.append({"id": "ENG_L1", "side": "L", "index": 0, "intake": r3((ex, ey, ez_fan)), "exhaust": r3((ex, ey, ez_exh)), "radius": round(er, 4)})
        engines_meta.append({"id": "ENG_R1", "side": "R", "index": 0, "intake": r3((-ex, ey, ez_fan)), "exhaust": r3((-ex, ey, ez_exh)), "radius": round(er, 4)})
        rotor_defs.append(["EngineRotor_L0", (ex, ey, ez_fan), er, [], []])
        rotor_defs.append(["EngineRotor_R0", (-ex, ey, ez_fan), er, [], []])
        static_body_tris = list(norm_tris)
        static_body_fns = list(face_normals)
    else:
        # 1:1 Prototype Commercial Turbofan Architecture (Deep 4-Zone Acoustic Intake Barrel + OGV + Zero-Clipping Recessed Fan!)
        (
            static_body_tris,
            static_body_fns,
            static_duct_prims,
            engines_meta,
            jet_rotor_parts,
        ) = detect_and_excavate_jet_nacelles(
            code, exp_half, prim_norm, prim_fns, norm_tris, face_normals
        )

    # 1. Exact Z-Slice Dorsal Spine Crown & Ventral Belly Red Anti-Collision Beacons!
    z_btop = 0.22 * max_z
    crown_hits = [hy for hx, hy in slice_plane_z(prim_norm, z_btop) if abs(hx) < 0.09]
    y_crown_exact = max(crown_hits) if crown_hits else 0.14
    beacon_top = (0.0, y_crown_exact + 0.012, z_btop)

    z_bbot = 0.04 * max_z
    belly_hits = [hy for hx, hy in slice_plane_z(prim_norm, z_bbot) if abs(hx) < 0.09]
    y_belly_exact = min(belly_hits) if belly_hits else -0.32
    beacon_bottom = (0.0, y_belly_exact - 0.012, z_bbot)

    # Exact 3D vertical raycast landing gear bounds (0.0mm wing/belly trunnion gap + unified horizontal runway plane!)
    nose_bounds, main_bounds = measure_exact_gear_bounds_25(
        code, gear_norm, prim_norm, prim_fns, fus_radius, max_z, y_belly_exact
    )
    nose_hinge = (0.0, nose_bounds[2], nose_bounds[0])
    nose_g_tris = [1]

    # -----------------------------------------------------------------------
    # Exact Raycast & Plane-Sliced Commercial Aviation Exterior Light Rig
    # -----------------------------------------------------------------------
    all_pts = [p for tri in prim_norm for p, _ in tri]
    port_tip_pts = [p for p in all_pts if p[0] > max_x * 0.95]
    star_tip_pts = [p for p in all_pts if p[0] < min_x * 0.95]

    port_fwd_tip = max(port_tip_pts, key=lambda p: p[2])
    port_aft_tip = min(port_tip_pts, key=lambda p: p[2] - 0.5 * p[1])
    star_fwd_tip = max(star_tip_pts, key=lambda p: p[2])
    star_aft_tip = min(star_tip_pts, key=lambda p: p[2] - 0.5 * p[1])

    # Exact Symmetry-Plane X=0 Slice for Fuselage Tailcone Apex (never grabs rudder/T-tail trailing edge!)
    center_yz = [
        (hy, hz) for hy, hz in slice_plane_x(prim_norm, 0.0)
        if (y_belly_exact * 0.72) <= hy <= (y_crown_exact + 0.03) and hz < 0.55 * min_z
    ]
    if center_yz:
        tc_y, tc_z = min(center_yz, key=lambda item: item[1])
        tailcone_tip = (0.0, tc_y, tc_z)
    else:
        tailcone_pts = [p for p in all_pts if abs(p[0]) < 0.06 and p[1] < y_fin_base]
        tailcone_tip = min(tailcone_pts, key=lambda p: p[2]) if tailcone_pts else (0.0, 0.02, min_z)
    apu_exhaust = (0.0, tailcone_tip[1] - 0.004, tailcone_tip[2] - 0.010)

    # Flush Horizontal Stabilizer Surface Logo Light Mount Position
    x_hstab = fus_radius + 0.16
    hstab_yz = [
        (hy, hz) for hy, hz in slice_plane_x(prim_norm, x_hstab)
        if hz < 0.52 * min_z and hy < y_crown_exact + 0.18
    ]
    if hstab_yz:
        hy_med = sum(it[0] for it in hstab_yz) / len(hstab_yz)
        hz_mid = sum(it[1] for it in hstab_yz) / len(hstab_yz)
        logo_lamp_port = (x_hstab + 0.06, hy_med + 0.012, hz_mid)
    else:
        logo_lamp_port = (0.24, tailcone_tip[1] + 0.05, tailcone_tip[2] + 0.24)

    xml_lights = {}
    if spec.get("navLightsXml"):
        xml_raw = parse_navlights_xml_raw(os.path.join(RAW_DIR, spec["navLightsXml"]))
        xml_lights = {k: to_norm(v) for k, v in xml_raw.items()}

    nav_port = xml_lights.get("nav-left", port_fwd_tip)
    nav_star = xml_lights.get("nav-right", star_fwd_tip)
    nav_tail = (0.0, tailcone_tip[1], tailcone_tip[2] - 0.004)
    strobe_port = xml_lights.get("strobe-left", port_aft_tip)
    strobe_star = xml_lights.get("strobe-right", star_aft_tip)
    strobe_tail = (0.0, tailcone_tip[1], tailcone_tip[2] - 0.008)

    # 2. Exact Wing-Root Slat Leading-Edge Landing Lights via Triangle-Edge Plane Slicing!
    # Low-wing jets slice at X = R_fus + 0.095 (just outside wing-to-body fairing right on the inboard slat nose!);
    # High-wing ATR-72 slices at X = R_fus + 0.045 on lower belly gear sponson fairing (`hy < 0.0`).
    dx_slat = 0.045 if code == "AT72" else 0.095
    x_slat = fus_radius + dx_slat
    y_max_slat = -0.02 if code == "AT72" else (y_crown_exact - 0.045)
    airfoil_yz = [
        (hy, hz) for hy, hz in slice_plane_x(prim_norm, x_slat)
        if hz > -0.30 * max_z and hy < y_max_slat
    ]
    if airfoil_yz:
        y_le, z_le = max(airfoil_yz, key=lambda item: item[1])
        landing_port = (x_slat, y_le - 0.004, z_le + 0.014)
        landing_star = (-x_slat, y_le - 0.004, z_le + 0.014)
    else:
        landing_port = (x_slat, -0.18, 0.52 * max_z)
        landing_star = (-x_slat, -0.18, 0.52 * max_z)

    # 3. Forward Fuselage Wing & Engine Ice-Inspection Lights (mounted on fuselage skin ahead of wing leading edge)
    wing_insp_port = (fus_radius + 0.012, landing_port[1] + 0.05, landing_port[2] + 0.22)
    wing_insp_star = (-(fus_radius + 0.012), landing_star[1] + 0.05, landing_star[2] + 0.22)

    # 4. Nose Taxi / Takeoff Light (aligned with nose gear strut location!)
    z_nose_taxi = nose_hinge[2] + 0.04 if nose_g_tris else 0.72 * max_z
    nt_hits = [hy for hx, hy in slice_plane_z(prim_norm, z_nose_taxi) if abs(hx) < 0.09]
    y_nt_belly = min(nt_hits) if nt_hits else y_belly_exact * 0.85
    taxi_nose = (0.0, y_nt_belly - 0.035, z_nose_taxi + 0.025)

    lights_rig = {
        "navPort": r3(nav_port),
        "navStarboard": r3(nav_star),
        "navTail": r3(nav_tail),
        "strobePort": r3(strobe_port),
        "strobeStarboard": r3(strobe_star),
        "strobeTail": r3(strobe_tail),
        "beaconTop": r3(beacon_top),
        "beaconBottom": r3(beacon_bottom),
        "landingPort": r3(landing_port),
        "landingStarboard": r3(landing_star),
        "wingInspectPort": r3(wing_insp_port),
        "wingInspectStarboard": r3(wing_insp_star),
        "taxiNose": r3(taxi_nose),
        "logoPort": r3(logo_lamp_port),
        "logoStarboard": r3((-logo_lamp_port[0], logo_lamp_port[1], logo_lamp_port[2])),
    }

    # -----------------------------------------------------------------------
    # v6.0 3D Geometry Enhancement: Under-Wing Aerodynamic Flap-Track Canoes
    # -----------------------------------------------------------------------
    if code not in ("AT72", "CRJ9"):
        canoe_tris, canoe_fns = build_underwing_flap_canoes(
            prim_norm, prim_fns, fus_radius, max_x, engines_meta, code
        )
        static_body_tris.extend(canoe_tris)
        static_body_fns.extend(canoe_fns)

    # Prepare entry metadata first so PBR + 3D Windows/Doors/TitleDecals builder has exact metric bounds & UV zones
    entry = {
        "code": code,
        "name": spec["name"],
        "manufacturer": spec["manufacturer"],
        "family": spec["family"],
        "bodyType": spec["bodyType"],
        "lengthM": spec["lengthM"],
        "wingspanM": spec["wingspanM"],
        "heightM": spec["heightM"],
        "cruiseMach": spec["cruiseMach"],
        "rangeKm": spec["rangeKm"],
        "enginesLabel": spec["enginesLabel"],
        "engineCount": spec["engineCount"],
        "meshOrigin": f"FlightGear fgdata/AI/Aircraft/{spec['fgFolder']}/Models/{spec['acFile']}",
        "upstreamTags": upstream_tags,
        "vertices": 0,
        "triangles": 0,
        "bounds": {
            "xMin": round(min_x, 3), "xMax": round(max_x, 3),
            "yMin": round(min_y, 3), "yMax": round(max_y, 3),
            "zMin": round(min_z, 3), "zMax": round(max_z, 3),
        },
        "portWingtip": r3(nav_port),
        "starboardWingtip": r3(nav_star),
        "lights": lights_rig,
        "engines": engines_meta,
        "apuExhaust": r3(apu_exhaust),
        "portTailUV": pt_box,
        "starboardTailUV": st_box,
        "portTailQuadUV": pt_quad_uv,
        "starboardTailQuadUV": st_quad_uv,
        "portTailPolys": pt_polys,
        "starboardTailPolys": st_polys,
        "portWingletPolys": port_wl_polys,
        "starboardWingletPolys": star_wl_polys,
        "portFuselageUV": pf_box,
        "starboardFuselageUV": sf_box,
        "portFuselagePolys": pf_polys,
        "starboardFuselagePolys": sf_polys,
        "portTitleUV": port_title,
        "starboardTitleUV": star_title,
        "retroUpstreamIds": list(retro_ids or []),
    }

    # When PBR_REBUILD=1 is set, also regenerate spotless `<CODE>_WHITE.png` (without 2D window duplicates)
    # and cockpit-only `<CODE>_EMISSIVE.png` while preserving all existing livery PNGs!
    pbr_rebuild = os.environ.get("PBR_REBUILD") == "1"
    win_items, doors_per_side = redraw_3d_projected_windows_doors_and_pbr(
        code, entry, prim_norm, prim_fns, fus_radius, WHITE_DIR, LIV_DIR, PBR_DIR,
        detect_only=(meshes_only and not pbr_rebuild)
    )

    # v7.0 Sculpted 3D Aerodynamic Wing-to-Body Karman Fillets (eliminates 90-degree wing-fuselage cut crease!)
    fillet_v, fillet_i = build_3d_wing_fuselage_karman_fillets(code, prim_norm, prim_fns, fus_radius, max_z)

    # Build buffers:
    # 1) Full static cruise mesh for Apple SceneKit `.wmesh` compatibility (including 3D Karman wing-root fillets!)
    wmesh_verts, wmesh_indices = build_smooth_submesh(static_body_tris, static_body_fns, (0.0, 0.0, 0.0))
    if fillet_v and fillet_i:
        f_off = len(wmesh_verts)
        wmesh_verts = list(wmesh_verts) + list(fillet_v)
        wmesh_indices = list(wmesh_indices) + [f_off + idx_f for idx_f in fillet_i]
    wmesh_path = os.path.join(WMESH_DIR, f"{code}.wmesh")
    with open(wmesh_path, "wb") as wf:
        wf.write(b"WMSH")
        wf.write(struct.pack("<II", len(wmesh_verts), len(wmesh_indices)))
        wf.write(np.array(wmesh_verts, dtype=np.float32).tobytes())
        wf.write(np.array(wmesh_indices, dtype=np.uint32).tobytes())

    # 2) Articulated Multi-Node `.glb` (AirframeBody + Karman Fillets + 3D Windows/Doors + 3D Conformal Decal Strip + 1:1 Engines & Exhausts + CAD Gear!)
    glb_parts = []
    b_v, b_i = build_smooth_submesh(static_body_tris, static_body_fns, (0.0, 0.0, 0.0))
    body_prims = [(b_v, b_i, 0)]
    if fillet_v and fillet_i:
        body_prims.append((fillet_v, fillet_i, 0))
    glb_parts.append(("AirframeBody", (0.0, 0.0, 0.0), body_prims, None))

    # True 3D Sculpted Cabin Windows (20-seg beveled silver bezels + dark seal reveals + sapphire mirror glass + shades) & 3D Curved Doors!
    win_door_3d_prims = build_3d_sculpted_windows_and_doors(
        code, entry, prim_norm, prim_fns, fus_radius, win_items, doors_per_side
    )
    if win_door_3d_prims:
        glb_parts.append(("Airframe3DWindowsDoors", (0.0, 0.0, 0.0), win_door_3d_prims, None))

    # v9.0 True 3D Multi-Pane Curved Cockpit Windshields, Raccoon Mask, Wipers & 1:1 Pitot/AoA/TAT/Static Probes!
    cockpit_probes_prims = build_3d_cockpit_and_nose_probes(
        code, entry, prim_norm, prim_fns, fus_radius
    )
    if cockpit_probes_prims:
        glb_parts.append(("Airframe3DCockpitAndProbes", (0.0, 0.0, 0.0), cockpit_probes_prims, None))

    # Conformal 3D Curved Fuselage Title & Airline Logo Decal Meshes (`2048x256` 32K-equivalent vector crispness!)
    decal_prims, decal_aspect = build_3d_fuselage_title_decal_patches(
        code, entry, prim_norm, prim_fns, fus_radius, win_items
    )
    entry["titleDecalAspect"] = decal_aspect
    if decal_prims:
        glb_parts.append(("AirframeTitleDecals", (0.0, 0.0, 0.0), decal_prims, None))

    if static_duct_prims:
        glb_parts.append(("EngineIntakeDucts", (0.0, 0.0, 0.0), static_duct_prims, None))

    # 3D Sculpted Brushed-Inconel Core Exhaust Nozzles & Central Stainless Plug Cones on all 24 jet airframes
    exhaust_3d_prims = build_3d_jet_rear_exhaust_nozzles(code, engines_meta, prim_norm, prim_fns)
    if exhaust_3d_prims:
        glb_parts.append(("EngineExhaustNozzles", (0.0, 0.0, 0.0), exhaust_3d_prims, None))

    if jet_rotor_parts:
        glb_parts.extend(jet_rotor_parts)
    else:
        for rname, rcenter, rrad, rtris, rfns in rotor_defs:
            prop_prims = build_at72_3d_scimitar_propeller(rrad)
            glb_parts.append((rname, rcenter, prop_prims, None))

    # Append High-Detail Multi-Material 3D CAD Landing Gear, 3D Wheel-Well Bays, Articulated Multi-Axle Bogies & Animated Wheel-Bay Doors!
    gear_cad_parts = build_precision_3d_landing_gear(code, nose_bounds, main_bounds, fus_radius)
    glb_parts.extend(gear_cad_parts)

    # Append v8.0 Fact-Researched FCOM 3D Articulated Slotted Fowler Flaps, Leading-Edge Slats & Multi-Panel Wing Spoilers!
    highlift_parts, highlift_meta = build_3d_articulated_highlift_surfaces(
        code, prim_norm, prim_fns, fus_radius, max_x, max_z, engines_meta
    )
    glb_parts.extend(highlift_parts)
    entry["highLift"] = highlift_meta

    export_articulated_glb(os.path.join(GLB_DIR, f"{code}.glb"), code, glb_parts)

    total_verts = sum(len(pr[0]) for p in glb_parts for pr in p[2])
    total_tris = sum(len(pr[1]) // 3 for p in glb_parts for pr in p[2])
    entry["vertices"] = total_verts
    entry["triangles"] = total_tris

    print(f"Compiled {code:4s} | tris={total_tris:5d} | HighLift={len(highlift_meta['surfaces']):2d} + 3D-Wins/{len(win_items):3d} + 1:1-Eng&Gear | engs={len(engines_meta)}")
    return entry


def build_sculpted_3d_turbofan_primitives(er):
    """
    Constructs a real 3D multi-material sculpted aerospace turbofan assembly centered at rotor origin (0,0,0):
      - Mat 1 (`RotorPBR_TitaniumBlades`): 22 twisted 3D wide-chord swept titanium fan blades filling 100% bore
      - Mat 2 (`RotorPBR_SpinnerCone`): 3D parabolic obsidian nose cone
      - Mat 3 (`RotorPBR_WhiteSpiral`): 3D raised white hawk-spiral rotation indicator ribbon on the spinner cone
      - Mat 8 (`RotorPBR_AcousticDuct`): Matte carbon-black acoustic backing cavity disk (zero mirror glare!)
    """
    # 1. Matte Carbon-Black Acoustic Backing Cavity Disk (Mat 8)
    duct_verts = []
    duct_idx = []
    n_disc = 28
    z_back = -0.36 * er
    r_back = 0.99 * er
    duct_verts.append((0.0, 0.0, z_back, 0.0, 0.0, 1.0, 0.5, 0.5))
    for k in range(n_disc):
        ang = (k / n_disc) * 2.0 * math.pi
        duct_verts.append((r_back * math.cos(ang), r_back * math.sin(ang), z_back, 0.0, 0.0, 1.0, 0.5, 0.5))
    for k in range(n_disc):
        duct_idx.extend([0, 1 + k, 1 + ((k + 1) % n_disc)])

    # 2. Parabolic 3D Spinner Cone from z = -0.08*er (r = 0.27*er) to apex z = +0.30*er (r = 0) (Mat 2)
    cone_verts = []
    cone_idx = []
    n_rings = 6
    n_seg = 22
    r_hub = 0.27 * er
    z_hub = -0.08 * er
    z_tip = 0.30 * er
    ring_start = 0
    for ri in range(n_rings + 1):
        t = ri / n_rings  # 0 at base -> 1 at apex
        rad = r_hub * math.sqrt(max(0.0, 1.0 - t * t * 0.999)) if t < 1.0 else 0.0
        zz = z_hub + (z_tip - z_hub) * t
        for si in range(n_seg):
            ang = (si / n_seg) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny, nz = ca * 0.82, sa * 0.82, 0.57
            if t >= 0.999:
                nx, ny, nz = 0.0, 0.0, 1.0
            cone_verts.append((rad * ca, rad * sa, zz, nx, ny, nz, 0.5, 0.5))
    for ri in range(n_rings):
        for si in range(n_seg):
            s_next = (si + 1) % n_seg
            a = ring_start + ri * n_seg + si
            b = ring_start + ri * n_seg + s_next
            c = ring_start + (ri + 1) * n_seg + s_next
            d = ring_start + (ri + 1) * n_seg + si
            cone_idx.extend([a, b, c, a, c, d])

    # 2. Raised 3D White Safety Spiral Ribbon on Spinner Cone (Mat 3)
    swirl_verts = []
    swirl_idx = []
    n_sw = 28
    for step in range(n_sw + 1):
        u = 0.10 + 0.78 * (step / n_sw)  # base -> near tip
        rad = r_hub * math.sqrt(max(0.0, 1.0 - u * u)) + 0.0022
        zz = z_hub + (z_tip - z_hub) * u + 0.0018
        phi_c = u * 3.0 * math.pi
        half_w = 0.24 * (1.0 - 0.35 * u)
        for side in (-1.0, 1.0):
            ang = phi_c + side * half_w
            ca, sa = math.cos(ang), math.sin(ang)
            swirl_verts.append((rad * ca, rad * sa, zz, ca * 0.80, sa * 0.80, 0.60, 0.5, 0.5))
    for step in range(n_sw):
        b0 = step * 2
        swirl_idx.extend([b0, b0 + 1, b0 + 3, b0, b0 + 3, b0 + 2])

    # 3. 22 Sculpted 3D Twisted Wide-Chord Swept Titanium Fan Blades (Mat 1)
    blade_verts = []
    blade_idx = []
    n_blades = 22
    n_span = 4
    r_in = 0.24 * er
    r_out = 0.98 * er
    z_mid_plane = -0.11 * er

    for bi in range(n_blades):
        base_theta = (bi / n_blades) * 2.0 * math.pi
        grid_pts = []
        for si in range(n_span + 1):
            s = si / n_span
            r = r_in + (r_out - r_in) * s
            chord = er * (0.19 + 0.11 * s)
            pitch = math.radians(33.0 + 27.0 * s)  # root-to-tip aerodynamic twist
            sweep = 0.15 * (s ** 1.55)             # modern scimitar forward sweep
            d_arc = (0.5 * chord * math.sin(pitch)) / max(0.01, r)
            dz = 0.5 * chord * math.cos(pitch)
            th_le = base_theta + sweep + d_arc
            th_te = base_theta + sweep - d_arc
            p_le = (r * math.cos(th_le), r * math.sin(th_le), z_mid_plane + dz)
            p_te = (r * math.cos(th_te), r * math.sin(th_te), z_mid_plane - dz * 1.15)
            # Blade face normal perpendicular to radial & chord vectors
            rx_v, ry_v = math.cos(base_theta + sweep), math.sin(base_theta + sweep)
            cx_v, cy_v, cz_v = p_le[0] - p_te[0], p_le[1] - p_te[1], p_le[2] - p_te[2]
            nx = ry_v * cz_v
            ny = -rx_v * cz_v
            nz = rx_v * cy_v - ry_v * cx_v
            nl = math.sqrt(nx*nx + ny*ny + nz*nz) or 1.0
            if nz < 0:
                nx, ny, nz = -nx, -ny, -nz
            fn_front = (nx / nl, ny / nl, nz / nl)
            grid_pts.append((p_le, p_te, fn_front))

        # Front pressure surface
        f_base = len(blade_verts)
        for p_le, p_te, fn_f in grid_pts:
            blade_verts.append((*p_le, *fn_f, 0.5, 0.5))
            blade_verts.append((*p_te, *fn_f, 0.5, 0.5))
        for si in range(n_span):
            k0 = f_base + si * 2
            blade_idx.extend([k0, k0 + 1, k0 + 3, k0, k0 + 3, k0 + 2])

        # Back suction surface (slightly offset so two-sided lighting is crisp with zero self-shadowing)
        b_base = len(blade_verts)
        for p_le, p_te, fn_f in grid_pts:
            fn_b = (-fn_f[0], -fn_f[1], -fn_f[2])
            blade_verts.append((p_le[0] + fn_b[0]*0.0012, p_le[1] + fn_b[1]*0.0012, p_le[2] + fn_b[2]*0.0012, *fn_b, 0.5, 0.5))
            blade_verts.append((p_te[0] + fn_b[0]*0.0012, p_te[1] + fn_b[1]*0.0012, p_te[2] + fn_b[2]*0.0012, *fn_b, 0.5, 0.5))
        for si in range(n_span):
            k0 = b_base + si * 2
            blade_idx.extend([k0, k0 + 3, k0 + 1, k0, k0 + 2, k0 + 3])

    return [
        (blade_verts, blade_idx, 1),
        (cone_verts, cone_idx, 2),
        (swirl_verts, swirl_idx, 3),
        (duct_verts, duct_idx, 8),
    ]


def build_underwing_flap_canoes(prim_norm, prim_fns, fus_radius, max_x, engines_meta, code):
    """
    Sculpts 3 streamlined aerodynamic teardrop Flap-Track Fairings ('flap canoes') underneath each wing,
    UV-mapped directly to the aircraft's own lower-wing neutral paint pixel!
    """
    is_wide = code in ("A359", "A35K", "A388", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X", "B748", "B744", "B763")
    eng_xs = [abs(e["intake"][0]) for e in engines_meta if e["side"] == "L"]
    fracs = (0.27, 0.44, 0.62, 0.76) if code in ("A388", "B748", "B744") else (0.28, 0.46, 0.64)

    out_tris = []
    out_fns = []

    for frac in fracs:
        x_st = fus_radius + frac * (max_x - fus_radius)
        for ex in eng_xs:
            if abs(x_st - ex) < 0.10:
                x_st += 0.105
        if x_st > max_x * 0.84:
            continue

        yz_hits = slice_plane_x(prim_norm, x_st)
        # Filter to main wing hits (away from tailplanes)
        wing_hits = [(hy, hz) for hy, hz in yz_hits if hz > -0.45 * max_x]
        if len(wing_hits) < 4:
            continue
        z_le = max(hz for _, hz in wing_hits)
        z_te = min(hz for _, hz in wing_hits)
        chord = z_le - z_te
        if chord < 0.10:
            continue

        aft_band = [hy for hy, hz in wing_hits if z_te <= hz <= z_te + 0.42 * chord]
        y_under = min(aft_band) if aft_band else min(hy for hy, _ in wing_hits)

        # Sample authentic lower-wing UV pixel right near (x_st, z_te + 0.3*chord)
        best_uv = (0.5, 0.5)
        best_d = 999.0
        for tri, fn in zip(prim_norm, prim_fns):
            if fn[1] < -0.45:
                for p, uv in tri:
                    d = abs(p[0] - x_st) + abs(p[2] - (z_te + 0.3 * chord))
                    if d < best_d:
                        best_d = d
                        best_uv = uv

        hw = (0.0105 if is_wide else 0.0082) * (1.06 - 0.30 * frac)
        hd = (0.0185 if is_wide else 0.0145) * (1.06 - 0.30 * frac)
        z_front = z_te + 0.44 * chord
        z_back = z_te - 0.08 * chord

        for sign_x in (1.0, -1.0):
            xc = sign_x * x_st
            # Flush with lower wing box at front (`y_under + 0.002`), tapering gently downward behind `z_te`
            # so canoes look solidly mounted under the wing while clearing deployed Fowler flaps cleanly!
            n_ax = 6
            n_th = 8
            rings = []
            for ai in range(n_ax + 1):
                t = ai / n_ax  # 0 front -> 1 rear tip
                zz = z_front + (z_back - z_front) * t
                prof = math.sin(math.pi * (t ** 0.72))
                aft_frac = max(0.0, (t - 0.62) / 0.38)
                y_top = (y_under + 0.002) - aft_frac * aft_frac * (0.022 if is_wide else 0.015)
                rings.append((zz, y_top, hw * prof, hd * prof))

            for ai in range(n_ax):
                z0, yt0, w0, d0 = rings[ai]
                z1, yt1, w1, d1 = rings[ai + 1]
                for ti in range(n_th):
                    a0 = math.pi + (ti / n_th) * math.pi       # pi .. 2*pi (lower half-ellipse!)
                    a1 = math.pi + ((ti + 1) / n_th) * math.pi
                    p00 = (xc + w0 * math.cos(a0), yt0 + d0 * math.sin(a0), z0)
                    p01 = (xc + w0 * math.cos(a1), yt0 + d0 * math.sin(a1), z0)
                    p11 = (xc + w1 * math.cos(a1), yt1 + d1 * math.sin(a1), z1)
                    p10 = (xc + w1 * math.cos(a0), yt1 + d1 * math.sin(a0), z1)
                    for tri_pts in ((p00, p10, p11), (p00, p11, p01)):
                        ax, ay, az = tri_pts[1][0]-tri_pts[0][0], tri_pts[1][1]-tri_pts[0][1], tri_pts[1][2]-tri_pts[0][2]
                        bx, by, bz = tri_pts[2][0]-tri_pts[0][0], tri_pts[2][1]-tri_pts[0][1], tri_pts[2][2]-tri_pts[0][2]
                        nx, ny, nz = ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx
                        nl = math.sqrt(nx*nx + ny*ny + nz*nz)
                        if nl > 1e-10:
                            out_tris.append([(pt, best_uv) for pt in tri_pts])
                            out_fns.append((nx / nl, ny / nl, nz / nl))
    return out_tris, out_fns


def export_articulated_glb(path, code, parts):
    bin_chunks = bytearray()
    buffer_views = []
    accessors = []
    meshes = []
    nodes = []

    def add_bv(raw, target):
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        off = len(bin_chunks)
        bin_chunks.extend(raw)
        buffer_views.append({"buffer": 0, "byteOffset": off, "byteLength": len(raw), "target": target})
        return len(buffer_views) - 1

    node_index_by_name = {}
    parent_links = []
    root_node_indices = []

    for part_tuple in parts:
        if len(part_tuple) == 4:
            part_name, origin, prim_list, parent_name = part_tuple
        else:
            part_name, origin, prim_list = part_tuple
            parent_name = None

        gltf_prims = []
        for verts, indices, mat_idx in prim_list:
            if not verts or not indices:
                continue
            arr = np.array(verts, dtype=np.float32)
            pos = np.ascontiguousarray(arr[:, 0:3])
            nrm = np.ascontiguousarray(arr[:, 3:6])
            uvs = np.ascontiguousarray(arr[:, 6:8])
            idx_arr = np.array(indices, dtype=np.uint32)

            bv_pos = add_bv(pos.tobytes(), 34962)
            bv_nrm = add_bv(nrm.tobytes(), 34962)
            bv_uv  = add_bv(uvs.tobytes(), 34962)
            bv_idx = add_bv(idx_arr.tobytes(), 34963)

            acc_base = len(accessors)
            accessors.extend([
                {"bufferView": bv_pos, "componentType": 5126, "count": len(verts), "type": "VEC3",
                 "min": pos.min(axis=0).tolist(), "max": pos.max(axis=0).tolist()},
                {"bufferView": bv_nrm, "componentType": 5126, "count": len(verts), "type": "VEC3"},
                {"bufferView": bv_uv,  "componentType": 5126, "count": len(verts), "type": "VEC2"},
                {"bufferView": bv_idx, "componentType": 5125, "count": len(indices), "type": "SCALAR"},
            ])
            gltf_prims.append({
                "attributes": {"POSITION": acc_base, "NORMAL": acc_base + 1, "TEXCOORD_0": acc_base + 2},
                "indices": acc_base + 3,
                "material": mat_idx,
            })

        if not gltf_prims:
            continue
        mesh_idx = len(meshes)
        meshes.append({"name": f"{part_name}_Mesh", "primitives": gltf_prims})
        node_obj = {"name": part_name, "mesh": mesh_idx}
        if any(abs(v) > 1e-6 for v in origin):
            node_obj["translation"] = [round(origin[0], 5), round(origin[1], 5), round(origin[2], 5)]
        n_idx = len(nodes)
        nodes.append(node_obj)
        node_index_by_name[part_name] = n_idx
        if parent_name:
            parent_links.append((parent_name, n_idx))
        else:
            root_node_indices.append(n_idx)

    for p_name, c_idx in parent_links:
        p_idx = node_index_by_name.get(p_name)
        if p_idx is not None:
            nodes[p_idx].setdefault("children", []).append(c_idx)
        else:
            root_node_indices.append(c_idx)

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)

    gltf = {
        "asset": {"version": "2.0", "generator": "Winglet Sculpted 3D Aerospace PBR Pipeline v6.0"},
        "scene": 0,
        "scenes": [{"name": code, "nodes": root_node_indices}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [
            {
                "name": f"{code}_Mat",
                "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0.08, "roughnessFactor": 0.20},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_TitaniumBlades",
                "pbrMetallicRoughness": {"baseColorFactor": [0.84, 0.88, 0.93, 1], "metallicFactor": 0.94, "roughnessFactor": 0.16},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_SpinnerCone",
                "pbrMetallicRoughness": {"baseColorFactor": [0.075, 0.088, 0.11, 1], "metallicFactor": 0.24, "roughnessFactor": 0.23},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_WhiteSpiral",
                "pbrMetallicRoughness": {"baseColorFactor": [0.96, 0.97, 0.99, 1], "metallicFactor": 0.06, "roughnessFactor": 0.24},
                "doubleSided": True,
            },
            {
                "name": "GearPBR_TireRubber",
                "pbrMetallicRoughness": {"baseColorFactor": [0.12, 0.13, 0.15, 1], "metallicFactor": 0.03, "roughnessFactor": 0.88},
                "doubleSided": False,
            },
            {
                "name": "GearPBR_WheelRimBrake",
                "pbrMetallicRoughness": {"baseColorFactor": [0.76, 0.79, 0.83, 1], "metallicFactor": 0.84, "roughnessFactor": 0.28},
                "doubleSided": True,
            },
            {
                "name": "GearPBR_OleoChrome",
                "pbrMetallicRoughness": {"baseColorFactor": [0.94, 0.96, 0.99, 1], "metallicFactor": 0.99, "roughnessFactor": 0.05},
                "doubleSided": False,
            },
            {
                "name": "GearPBR_ForgedStrut",
                "pbrMetallicRoughness": {"baseColorFactor": [0.84, 0.87, 0.90, 1], "metallicFactor": 0.48, "roughnessFactor": 0.32},
                "doubleSided": True,
            },
            {
                "name": "RotorPBR_AcousticDuct",
                "pbrMetallicRoughness": {"baseColorFactor": [0.045, 0.052, 0.065, 1], "metallicFactor": 0.05, "roughnessFactor": 0.92},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_CarbonBlade",
                "pbrMetallicRoughness": {"baseColorFactor": [0.105, 0.125, 0.155, 1], "metallicFactor": 0.26, "roughnessFactor": 0.33},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_InletDiffuser",
                "pbrMetallicRoughness": {"baseColorFactor": [0.74, 0.78, 0.83, 1], "metallicFactor": 0.82, "roughnessFactor": 0.27},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_AcousticBarrel",
                "pbrMetallicRoughness": {"baseColorFactor": [0.145, 0.17, 0.205, 1], "metallicFactor": 0.18, "roughnessFactor": 0.74},
                "doubleSided": False,
            },
            {
                "name": "RotorPBR_BrushedTitanium",
                "pbrMetallicRoughness": {"baseColorFactor": [0.46, 0.50, 0.56, 1], "metallicFactor": 0.86, "roughnessFactor": 0.24},
                "doubleSided": False,
            },
            {
                "name": "AirframePBR_WindowGlass",
                "pbrMetallicRoughness": {"baseColorFactor": [0.045, 0.072, 0.112, 1], "metallicFactor": 0.18, "roughnessFactor": 0.035},
                "doubleSided": False,
            },
            {
                "name": "AirframePBR_WindowShade",
                "pbrMetallicRoughness": {"baseColorFactor": [0.85, 0.83, 0.79, 1], "metallicFactor": 0.02, "roughnessFactor": 0.58},
                "doubleSided": False,
            },
            {
                "name": "AirframePBR_DoorStencil",
                "pbrMetallicRoughness": {"baseColorFactor": [0.78, 0.16, 0.16, 1], "metallicFactor": 0.05, "roughnessFactor": 0.36},
                "doubleSided": False,
            },
            {
                "name": "AirframePBR_TitleDecalPort",
                "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0], "metallicFactor": 0.06, "roughnessFactor": 0.17},
                "alphaMode": "BLEND",
                "doubleSided": False,
            },
            {
                "name": "AirframePBR_TitleDecalStarboard",
                "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 0], "metallicFactor": 0.06, "roughnessFactor": 0.17},
                "alphaMode": "BLEND",
                "doubleSided": False,
            },
        ],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_chunks)}],
    }

    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0:
        jb += b" "
    total = 12 + 8 + len(jb) + 8 + len(bin_chunks)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(jb), 0x4E4F534A))
        f.write(jb)
        f.write(struct.pack("<II", len(bin_chunks), 0x004E4942))
        f.write(bin_chunks)


def generate_pbr_and_window_maps_2048(code, entry, prim_norm, prim_fns, fus_radius):
    """
    Bakes 2048x2048 Aerospace Multi-Channel PBR Maps & 3D Layered Glass Windows:
      - `<CODE>_WHITE.png` (2048x2048): crisp silver-bezeled sapphire-glass cabin windows & gleaming slat leading edges
      - `<CODE>_WINOVERLAY.png` (2048x2048 RGBA): standalone window glass + anodized silver bezel overlay for liveries
      - `<CODE>_NORMAL.png` (2048x2048 RGB): tangent-space 3D normal map (recessed windows, door/panel seams, wing slats/flaps/spoilers)
      - `<CODE>_ORM.png` (2048x2048 RGB): glTF R=AO, G=Roughness, B=Metalness (0.03 mirror-glass windows, 0.95 chrome engine lips, 0.89 aluminum wing leading-edge slats, 0.45 satin Corogard wing box)
      - `<CODE>_EMISSIVE.png` (2048x2048 RGB): high-DPI realistic passenger window glow with natural shade variation
    """
    from PIL import ImageDraw

    white_path = os.path.join(WHITE_DIR, f"{code}_WHITE.png")
    if not os.path.exists(white_path):
        return
    P = 2048
    base_rgba = Image.open(white_path).convert("RGBA")
    if base_rgba.size != (P, P):
        base_rgba = base_rgba.resize((P, P), Image.Resampling.LANCZOS)

    rgb_img = base_rgba.convert("RGB")
    lum_img = rgb_img.convert("L")
    lum = np.asarray(lum_img, dtype=np.float32)
    lum_blur = np.asarray(lum_img.filter(ImageFilter.GaussianBlur(radius=4.5)), dtype=np.float32)
    # High-pass structural seam relief with 6.0 deadzone so faint de-branded text noise never creates ghost normal bumps!
    raw_diff = lum_blur - lum
    panel_grooves = np.where(raw_diff > 6.0, np.clip((raw_diff - 6.0) / 34.0, 0.0, 1.0), 0.0)

    # 1. Detect & Smooth Sub-Pixel Oval Cabin Windows + Cockpit Windshields at 2048x2048
    raw_win = np.zeros((P, P), dtype=np.uint8)
    for fbox in [entry.get("portFuselageUV"), entry.get("starboardFuselageUV")]:
        if not fbox:
            continue
        x0 = max(16, int(fbox["uMin"] * P))
        x1 = min(P - 16, int(fbox["uMax"] * P))
        y0 = max(16, int(fbox["vMin"] * P))
        y1 = min(P - 16, int(fbox["vMax"] * P))
        if y1 <= y0 or x1 <= x0:
            continue
        sub = lum[y0:y1, x0:x1]
        above = lum[y0 - 14:y1 - 14, x0:x1]
        below = lum[y0 + 14:y1 + 14, x0:x1]
        wmask = (sub < 116.0) & (above > 168.0) & (below > 168.0)
        raw_win[y0:y1, x0:x1] = np.where(wmask, 255, raw_win[y0:y1, x0:x1])

    win_smooth_img = Image.fromarray(raw_win, mode="L").filter(ImageFilter.GaussianBlur(radius=1.3))
    win_smooth = np.asarray(win_smooth_img, dtype=np.float32) / 255.0
    win_glass = win_smooth > 0.46

    win_dil_img = Image.fromarray((win_glass.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MaxFilter(5))
    win_bezel = (np.asarray(win_dil_img) > 127) & (~win_glass)

    # Build 2048x2048 Layered Glass + Anodized Silver Bezel Window Overlay (`_WINOVERLAY.png`)
    win_ov = np.zeros((P, P, 4), dtype=np.uint8)
    # Brushed silver window gasket bezel
    win_ov[win_bezel] = (204, 210, 217, 175)
    # Layered recessed glass interior (top recess shadow -> sapphire tinted glass -> lower warm interior glint)
    sh_down2 = np.roll(win_glass, 2, axis=0)
    sh_down5 = np.roll(win_glass, 5, axis=0)
    sh_up2 = np.roll(win_glass, -2, axis=0)
    top_rim = win_glass & (~sh_down2)
    upper_mid = win_glass & sh_down2 & (~sh_down5)
    lower_pane = win_glass & sh_down5
    bot_glint = lower_pane & (~sh_up2)

    win_ov[win_glass] = (30, 42, 58, 228)
    win_ov[top_rim] = (15, 20, 28, 240)
    win_ov[upper_mid] = (26, 37, 52, 232)
    win_ov[lower_pane] = (50, 64, 82, 224)
    win_ov[bot_glint] = (116, 130, 146, 218)

    win_ov_img = Image.fromarray(win_ov, mode="RGBA")
    win_ov_img.save(os.path.join(PBR_DIR, f"{code}_WINOVERLAY.png"), optimize=True)

    # Composite crisp 2048 glass windows onto `<CODE>_WHITE.png` too!
    upgraded_white = Image.alpha_composite(base_rgba, win_ov_img)
    upgraded_white.save(white_path, optimize=True)
    upgraded_white.save(os.path.join(LIV_DIR, f"{code}_WHITE.png"), optimize=True)

    # 2. Rasterize 3D Mesh Aerospace Material Zones (512x512 -> smooth 2048x2048 ORM & Wing Structural Lines)
    S5 = 512
    max_x = max(0.5, entry["bounds"]["xMax"])
    max_z = max(0.5, entry["bounds"]["zMax"])

    # Pre-bin local wing leading/trailing edge Z across 24 span bins
    span_bins = {}
    for tri, fn in zip(prim_norm, prim_fns):
        if abs(fn[1]) > 0.50:
            for p, _ in tri:
                ax = abs(p[0])
                if ax > fus_radius * 1.01 and p[2] > -0.55 * max_z:
                    b_idx = int((ax / max_x) * 24)
                    z_lo, z_hi = span_bins.get(b_idx, (999.0, -999.0))
                    span_bins[b_idx] = (min(z_lo, p[2]), max(z_hi, p[2]))

    orm_512 = Image.new("RGB", (S5, S5), (255, 44, 15))  # Default glossy painted fuselage: AO=255, Rough=0.17, Metal=0.06
    d_orm = ImageDraw.Draw(orm_512)
    groove_512 = Image.new("L", (S5, S5), 0)
    d_grv = ImageDraw.Draw(groove_512)
    ckp_512 = Image.new("L", (S5, S5), 0)
    d_ckp = ImageDraw.Draw(ckp_512)

    engs = entry.get("engines") or []

    for tri, fn in zip(prim_norm, prim_fns):
        pts = [p for p, _ in tri]
        uvs = [(uv[0] * S5, uv[1] * S5) for _, uv in tri]
        u_sp = max(u for u, _ in uvs) - min(u for u, _ in uvs)
        v_sp = max(v for _, v in uvs) - min(v for _, v in uvs)
        if u_sp > S5 * 0.65 or v_sp > S5 * 0.65:
            continue
        xc = sum(abs(p[0]) for p in pts) / 3.0
        yc = sum(p[1] for p in pts) / 3.0
        zc = sum(p[2] for p in pts) / 3.0

        # Forward cockpit windshield zone candidate
        if zc > 0.66 * max_z and yc > -0.05 and xc < fus_radius * 0.92:
            d_ckp.polygon(uvs, fill=255)

        # Check engine nacelle proximity (chrome inlet lip vs brushed titanium exhaust vs cowling)
        in_nacelle = False
        for eng in engs:
            ex, ey, ez_in = abs(eng["intake"][0]), eng["intake"][1], eng["intake"][2]
            ez_ex = eng["exhaust"][2]
            er = eng["radius"]
            dist_xy = math.hypot(xc - ex, yc - ey)
            if dist_xy <= er * 1.36 and (ez_ex - 0.16) <= zc <= (ez_in + 0.12):
                in_nacelle = True
                if zc >= ez_in - 0.048:
                    # Mirror-Polished Chrome Engine Inlet Lip!
                    d_orm.polygon(uvs, fill=(250, 28, 242))
                    d_grv.polygon(uvs, outline=130)
                elif zc <= ez_ex + 0.14:
                    # Heat-Tinted Brushed Titanium Exhaust Cone!
                    d_orm.polygon(uvs, fill=(230, 58, 218))
                else:
                    # Glossy Painted Nacelle Cowling with subtle pylon under-wing AO
                    ao_nac = 212 if yc > ey + er * 0.45 else 248
                    d_orm.polygon(uvs, fill=(ao_nac, 42, 22))
                break
        if in_nacelle:
            continue

        # Wing & Horizontal Stabilizer PBR Zones
        if xc > fus_radius * 1.02 and abs(fn[1]) > 0.48:
            b_idx = int((xc / max_x) * 24)
            z_lo, z_hi = span_bins.get(b_idx, (-0.3, 0.4))
            ch = max(0.08, z_hi - z_lo)
            is_main_wing = zc > -0.55 * max_z
            c_frac = (z_hi - zc) / ch if is_main_wing else 0.5  # 0 at Leading Edge -> 1 at Trailing Edge

            # Root fairing & under-wing ambient occlusion
            root_ao = 196 if xc < fus_radius * 1.24 else (228 if fn[1] < 0 else 246)

            if (is_main_wing and c_frac <= 0.15) or fn[2] > 0.52:
                # Bare Polished Aerospace Duralumin Anti-Ice Slat Leading Edge!
                d_orm.polygon(uvs, fill=(252, 36, 226))
                d_grv.line(uvs + [uvs[0]], fill=120, width=1)
            elif is_main_wing and 0.24 <= c_frac <= 0.74 and fn[1] > 0:
                # Satin-Matte Corogard Central Wing Torque Box & Spoilers!
                d_orm.polygon(uvs, fill=(root_ao, 114, 62))
                d_grv.line(uvs + [uvs[0]], fill=85, width=1)
            else:
                # Painted Wing Flaps / Ailerons / Lower Wing Skin with structural seam relief
                d_orm.polygon(uvs, fill=(root_ao, 64, 30))
                if is_main_wing and c_frac >= 0.72:
                    d_grv.line(uvs + [uvs[0]], fill=95, width=1)

    # Smooth 512x512 ORM before 2048 upscale so nacelle chrome lips & metal wing leading-edge slats have smooth continuous borders!
    orm_512_smooth = orm_512.filter(ImageFilter.GaussianBlur(radius=1.85))
    orm_2k = np.array(orm_512_smooth.resize((P, P), Image.Resampling.BICUBIC), dtype=np.uint8)
    wing_grv_2k = np.asarray(
        groove_512.resize((P, P), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(radius=1.2)),
        dtype=np.float32,
    ) / 255.0
    ckp_zone_2k = np.asarray(ckp_512.resize((P, P), Image.Resampling.BILINEAR)) > 127
    cockpit_glass = ckp_zone_2k & (lum < 92.0)

    # Bake panel-line micro-AO into R channel, and mirror-glass Roughness=0.03 into cabin & cockpit windows!
    ao_chan = np.clip(orm_2k[:, :, 0].astype(np.float32) - panel_grooves * 38.0 - wing_grv_2k * 24.0, 90, 255).astype(np.uint8)
    rough_chan = orm_2k[:, :, 1].copy()
    metal_chan = orm_2k[:, :, 2].copy()

    rough_chan[win_bezel] = 56
    metal_chan[win_bezel] = 186
    rough_chan[win_glass] = 8       # 0.03 mirror optical glass cabin windows!
    metal_chan[win_glass] = 38
    rough_chan[cockpit_glass] = 8   # 0.03 mirror optical glass flight-deck windshields!
    metal_chan[cockpit_glass] = 44

    orm_final = np.stack([ao_chan, rough_chan, metal_chan], axis=-1)
    Image.fromarray(orm_final, mode="RGB").save(os.path.join(PBR_DIR, f"{code}_ORM.png"), optimize=True)

    # 3. Bake 2048x2048 Tangent-Space Normal Map (`_NORMAL.png`)
    ckp_smooth = np.asarray(
        Image.fromarray((cockpit_glass.astype(np.uint8) * 255), mode="L").filter(ImageFilter.GaussianBlur(radius=1.4)),
        dtype=np.float32,
    ) / 255.0
    bezel_float = win_bezel.astype(np.float32)

    height_field = (
        -0.42 * panel_grooves
        -0.48 * wing_grv_2k
        -0.95 * win_smooth
        -0.85 * ckp_smooth
        +0.26 * bezel_float
    )
    gy, gx = np.gradient(height_field)
    strength = 2.35
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(nx)
    nlen = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm_rgb = np.zeros((P, P, 3), dtype=np.uint8)
    nrm_rgb[:, :, 0] = np.clip((nx / nlen * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    nrm_rgb[:, :, 1] = np.clip((ny / nlen * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    nrm_rgb[:, :, 2] = np.clip((nz / nlen * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(nrm_rgb, mode="RGB").save(os.path.join(PBR_DIR, f"{code}_NORMAL.png"), optimize=True)

    # 4. Bake 2048x2048 High-DPI Realistic Cabin Window Emissive Map (`_EMISSIVE.png`)
    emit = np.zeros((P, P, 3), dtype=np.uint8)
    ys, xs = np.where(win_glass)
    if len(xs) > 0:
        # Hash window column (~every 10px at 2048) so each window has a cohesive passenger shade state!
        col_hash = ((xs // 10) * 37 + (ys // 24) * 13) % 16
        c_r = np.where(col_hash == 0, 28, np.where(col_hash <= 2, 168, 252))
        c_g = np.where(col_hash == 0, 22, np.where(col_hash <= 2, 126, 206))
        c_b = np.where(col_hash == 0, 14, np.where(col_hash <= 2, 72, 138))
        emit[ys, xs, 0] = c_r.astype(np.uint8)
        emit[ys, xs, 1] = c_g.astype(np.uint8)
        emit[ys, xs, 2] = c_b.astype(np.uint8)
    # Subtle warm-cyan flight deck instrument glow behind cockpit windshields at night
    cys, cxs = np.where(cockpit_glass)
    if len(cxs) > 0:
        emit[cys, cxs] = (38, 56, 62)
    Image.fromarray(emit, mode="RGB").save(os.path.join(PBR_DIR, f"{code}_EMISSIVE.png"), optimize=True)


def main():
    import sys
    only_codes = None
    meshes_only = "--meshes-only" in sys.argv
    if "--only" in sys.argv:
        idx_o = sys.argv.index("--only")
        if idx_o + 1 < len(sys.argv):
            only_codes = set(c.strip().upper() for c in sys.argv[idx_o + 1].split(",") if c.strip())

    if not only_codes and not meshes_only:
        for d in [GLB_DIR, WMESH_DIR, WHITE_DIR, LIV_DIR, PBR_DIR]:
            for fname in os.listdir(d):
                fpath = os.path.join(d, fname)
                if os.path.isfile(fpath):
                    os.remove(fpath)

    # Package open-source CC0 PolyHaven vulcanized tire-tread rubber & machined aerospace metal PBR textures
    ensure_cc0_gear_pbr_textures(PBR_DIR)

    man_path = os.path.join(ROOT_DIR, "assets", "uv_manifest.json")
    manifest = {}
    if (only_codes or meshes_only) and os.path.exists(man_path):
        with open(man_path, encoding="utf-8") as f:
            manifest = json.load(f)

    if meshes_only and manifest:
        upstream_by_code = {c: manifest.get(c, {}).get("upstreamTags", []) for c in manifest}
        retro_saved = [r for c in manifest for r in manifest.get(c, {}).get("retroUpstreamIds", [])]
    else:
        upstream_by_code, retro_saved = download_all_upstream_assets(only_codes=only_codes)

    for spec in SCULPTED_AIRFRAMES:
        code = spec["code"]
        if only_codes and code not in only_codes:
            continue
        r_ids = [r for r in retro_saved if r.startswith(code + "_")]
        entry = parse_and_compile_sculpted_ac(spec, upstream_by_code.get(code, []), r_ids, meshes_only=meshes_only)
        manifest[code] = entry

    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"\nAll {len(manifest)} articulated v6.0 sculpted airframes + Full-Bore 3D Fans + CAD PBR Gear + 2048 Vector Windows compiled!")


if __name__ == "__main__":
    main()
