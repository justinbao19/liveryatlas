# 3D Model Provenance & Commercial White-Model Remaster Roadmap

## 1. Current High-Precision Baseline (`v2.0`)
To deliver authentic, hand-sculpted aeronautical silhouettes (accurate nose-to-windshield brow geometry, wing-to-body fairings, sculpted pylons, turbofan disks, blended winglets, split-scimitars, and T-tails) rather than synthetic procedural approximations, `winglet-aircraft-library` reuses **20 real sculpted open-source 3D airframe models** and **107 real artist-illustrated UV paintkits** from `FlightGear fgdata/AI/Aircraft`, paired with **65 custom 2025–2026 & Special Liveries** composited onto each model's clean `Default` white paintkit using exact 3D mesh UV polygon masks.

## 2. Commercial Distribution & White-Model Replacement Architecture
- **Upstream Open-Source License**: `FlightGear fgdata` assets are distributed upstream under **GNU GPL v2.0** (the same upstream ecosystem referenced by `Flightradar24/fr24-3d-models`).
- **Decoupled Replacement Boundary for Proprietary App Store Commercialization**:
  1. Every airframe in `assets/catalog.json` explicitly tags `meshOrigin` (`FlightGear fgdata/AI/Aircraft/...`) and every livery explicitly tags `textureOrigin` (`upstream-artist-uv` vs `whitemodel-composited`).
  2. Geometry (`.glb` / `.wmesh` + `assets/uv_manifest.json`) and Livery Paintkits (`assets/textures/white/<CODE>_WHITE.png` + `assets/textures/liveries/<ID>.png`) are completely decoupled from UI and rendering code.
  3. As your 3D modeling team remasters proprietary white models in Blender one airframe at a time, simply export `<CODE>.glb` + `<CODE>.wmesh` + `<CODE>_WHITE.png` + updated tail/fuselage UV coordinates in `uv_manifest.json` and re-run `python3 pipeline/composite_sculpted_liveries.py` to migrate that airframe to 100% proprietary IP with zero client code changes.
