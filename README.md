# LiveryAtlas

An open-source, interactive **3D commercial aircraft & global airline livery atlas** built with WebGL2 / Three.js, featuring articulated airframe systems, 28-stem hybrid aviation acoustics with real-world FCOM timings, and a live ICAO METAR volumetric weather engine.

> **Live Demo**: [liveryatlas.vercel.app](https://liveryatlas.vercel.app)

## Highlights

- **25 Articulated 3D Commercial Airframes** — `A359`, `A35K`, `A388`, `A339`, `A333`, `A332`, `A346`, `A321`, `A320`, `A319`, `A223`, `C919`, `B77W`, `B789`, `B788`, `B78X`, `B748`, `B744`, `B763`, `B752`, `B739`, `B738`, `E190`, `CRJ9`, and `AT72`.
  - Sculpted 3D Karman wing-to-fuselage fillets, 3-layer beveled cabin windows & curved passenger doors, `1:1` recessed acoustic fan ducts & rear exhaust nozzles, 6-blade scimitar propellers on `AT72`, and articulated multi-bogie landing gear with 3D wheel wells.
  - Per-aircraft fact-researched **high-lift devices**: slotted Fowler flaps, leading-edge slats (split around engine pylons; slatless high wing on `AT72`), and rear-spar multi-panel ground/flight spoilers with hydraulic actuator pistons.
- **130 Global & Chinese Airlines · 635 Liveries (`2048×2048` PBR)** — Curated standard fleets, 22 special & retro liveries, crisp `2048×256` conformal vector fuselage decals, and 25 clean white-model paintkits with an interactive UV Atlas inspector.
- **Open-Source Hybrid Acoustics & 1:1 FCOM Timings** — 28 normalized WAV stems sourced from FlightGear `fgdata/Sounds/` (`GPL-2.0+`) blended with real-time Web Audio DSP (stereo L/R spool panning, supersonic fan-tip buzz-saw harmonics, 787 electric VFSG start, LEAP/GTF bowed-rotor `DRY CRANK`, APU sweep, gear downlock clunk, flap screwjacks, and METAR wind/rain/thunder).
- **Live ICAO METAR Volumetric Weather Studio** — Parses standard ICAO/FAA METAR strings (wind/gusts, visibility `m`/`SM`/`CAVOK`, multi-layer `FEW/SCT/BKN/OVC/VV` + `CB/TCU`, precipitation, fog, temp/dewpoint, `QNH`/`Axxxx`) to drive 3-strata 3D clouds, solar-elevation PMREM sky reflections, `FogExp2` visibility fog, GPU wind-slanted rain, swirling 3D snow, CB sheet lightning, wet clearcoat response, and Tyndall light-beam scatter.
- **Authentic Overhead & Pedestal Flight Deck Controls** — Independent switches for `STROBE`, `BEACON`, `WING`, `NAV & LOGO`, `LAND`, `NOSE`, `CABIN`, `APU`, `ENG 1/2`, `CRZ/IDLE` thrust, `1×/4×` FCOM time-scale, hydraulic `LDG GEAR`, per-aircraft `FLAPS & SLATS` detents, and `SPEEDBRAKE / SPOILERS`.

## Local Development

Zero bundler required — static ES modules + Three.js:

```bash
./preview.sh 4173
# Open http://127.0.0.1:4173
```

Optional URL deep-links:
- `?variant=A359_CX` — select aircraft/livery
- `?cam=wing` — `hero | front | profile | wing | tail | wingtip | engine | gear | top`
- `?flaps=FULL&spoilers=gnd&gear=1` — set high-lift & gear configuration
- `?metar=storm_cb&metarPanel=1` — apply preset or raw ICAO METAR string

## Offline Asset Pipeline

Python 3 scripts under `pipeline/` rebuild the compiled assets:

```bash
python3 pipeline/import_opensource_sculpted_models.py   # Compile articulated .glb & PBR maps
python3 pipeline/composite_sculpted_liveries.py       # Composite 2048px liveries & catalog.json
python3 pipeline/package_opensource_audio.py          # Fetch & normalize FlightGear WAV stems
```

## Licensing & Attribution

- **Source Code & Project License**: **GNU GPL v2.0 or later (`GPL-2.0-or-later`)** — see [LICENSE](./LICENSE).
- **3D Airframe Meshes & Audio Stems**: Derived from [FlightGear `fgdata`](https://sourceforge.net/p/flightgear/fgdata/) (`AI/Aircraft/` and `Sounds/`), distributed under **GNU GPL v2.0+**. Each airframe's `meshOrigin` is recorded in `assets/catalog.json` and `docs/COMMERCIAL_LICENSE_AUDIT.md`.
- **Gear PBR Textures**: Sourced from CC0 open-source texture libraries (rubber tread & machined metal).
- **WebGL Engine**: [Three.js](https://threejs.org/) (`MIT`).
- **Airline Logos & Liveries**: Trademarks and livery designs remain the property of their respective airlines and are included strictly for non-commercial, educational aviation visualization and identification.
