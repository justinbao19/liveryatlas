#!/usr/bin/env python3
"""
Winglet v8.0 Open-Source Aviation Audio Packager
================================================
Downloads and verifies real recorded open-source aviation sound stems from the official
FlightGear `fgdata/Sounds/` repository (`https://gitlab.com/flightgear/fgdata/-/tree/next/Sounds`, GPLv2+):
  - Engine Pneumatic / Electric Starter: `starter_start.wav`, `starter_loop.wav`, `starter_stop.wav`
  - Gas-Turbine Core & APU:             `turbine_start.wav`, `turbine_loop.wav`, `turbine_shutdown.wav`, `whine.wav`
  - Combustor Light-Off & Jet Exhaust:  `exhaust_start.wav`, `exhaust_loop.wav`, `exhaust_shutdown.wav`, `jet.wav`
  - High-Bypass Fan & Buzz-Saw:         `fan.wav`, `turbojet_fan.wav`
  - Turboprop PW127M 6-Blade Chop:      `turboprop1.wav`, `prop.wav`, `blade_vortex.wav`
  - Hydraulic Landing Gear & Locks:     `gear.wav`, `gear-lck.wav`, `door_close.wav`
  - High-Lift Flaps/Slats & Spoilers:   `flaps.wav`, `rumble.wav`
  - Flight Deck & Avionics:             `avionics-400Hz.wav`, `click.wav`, `beep.wav`
  - METAR Weather Acoustics:            `rain-windshield.wav`, `wind.wav`, `thunder1.wav`, `thunder2.wav`
"""

import os
import json
import wave
import subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO_DIR = os.path.join(ROOT_DIR, "assets", "audio")
RAW_CACHE_DIR = "/tmp/fg_audio_cache"
BASE_URL = "https://gitlab.com/flightgear/fgdata/-/raw/next/Sounds"

os.makedirs(AUDIO_DIR, exist_ok=True)
os.makedirs(RAW_CACHE_DIR, exist_ok=True)

AUDIO_STEMS = [
    "starter_start.wav",
    "starter_loop.wav",
    "starter_stop.wav",
    "turbine_start.wav",
    "turbine_loop.wav",
    "turbine_shutdown.wav",
    "whine.wav",
    "exhaust_start.wav",
    "exhaust_loop.wav",
    "exhaust_shutdown.wav",
    "jet.wav",
    "fan.wav",
    "turbojet_fan.wav",
    "turboprop1.wav",
    "prop.wav",
    "blade_vortex.wav",
    "gear.wav",
    "gear-lck.wav",
    "door_close.wav",
    "flaps.wav",
    "rumble.wav",
    "avionics-400Hz.wav",
    "click.wav",
    "beep.wav",
    "rain-windshield.wav",
    "wind.wav",
    "thunder1.wav",
    "thunder2.wav",
]


def fetch_and_verify_stem(fname):
    cache_p = os.path.join(RAW_CACHE_DIR, fname)
    out_p = os.path.join(AUDIO_DIR, fname)
    url = f"{BASE_URL}/{fname}"

    if not os.path.exists(cache_p) or os.path.getsize(cache_p) < 256:
        subprocess.run(
            ["curl", "-sLf", "--retry", "3", "-o", cache_p, url],
            check=True,
        )

    # Convert/normalize via macOS `afconvert` to clean standard 16-bit LEI16 PCM WAV (22050Hz mono)
    # so Web Audio `decodeAudioData` decodes 100% of files across Safari, Chrome & Firefox with compact size!
    subprocess.run(
        [
            "afconvert",
            "-f", "WAVE",
            "-d", "LEI16@22050",
            "-c", "1",
            cache_p,
            out_p,
        ],
        check=True,
    )

    with wave.open(out_p, "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        dur = round(frames / float(rate), 3)
    sz_kb = round(os.path.getsize(out_p) / 1024.0, 1)
    return fname, {"file": f"assets/audio/{fname}", "durationSec": dur, "sizeKB": sz_kb, "source": url}


def main():
    manifest = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(fetch_and_verify_stem, AUDIO_STEMS))

    total_kb = 0.0
    for fname, meta in results:
        manifest[fname] = meta
        total_kb += meta["sizeKB"]
        print(f"Packaged {fname:22s} | {meta['durationSec']:6.2f}s | {meta['sizeKB']:6.1f} KB")

    man_path = os.path.join(AUDIO_DIR, "audio_manifest.json")
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "license": "GPL-2.0-or-later (FlightGear fgdata/Sounds Official Open-Source Aviation Audio)",
                "totalStems": len(manifest),
                "totalSizeKB": round(total_kb, 1),
                "stems": manifest,
            },
            f,
            indent=2,
        )
    print(f"\nPackaged all {len(manifest)} open-source aviation audio stems ({total_kb / 1024.0:.2f} MB total) -> {man_path}")


if __name__ == "__main__":
    main()
