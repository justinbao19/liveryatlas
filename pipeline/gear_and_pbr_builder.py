#!/usr/bin/env python3
"""
Winglet v6.0 Aerospace CAD Landing Gear, CC0 PBR Material Packager & 3D-Metric Vector Window/Door Builder
=========================================================================================================
Solves:
  1. High-detail multi-material 3D Sculpted Landing Gear (`NoseGear`, `PortMainGear`, `StarboardMainGear` +
     animated `NoseGearDoorL/R`, `PortMainGearDoor`, `StarboardMainGearDoor`) with authentic bogie configs:
       - Twin-wheel Nose Gear with chrome oleo piston, torque-link scissors, steering actuators, drag brace & taxi lamps
       - 2-wheel single-axle / 4-wheel dual-tandem bogie / 6-wheel triple-axle bogie (`A35K`, `B77W`) /
         16-wheel & 20-wheel quad-bogie (`B748`, `B744`, `A388`) Main Gear with forged trunnions, A-frame braces,
         bogie pitch actuators, deep forged aluminum wheel rims, multi-disc carbon brake packs & 26-seg ribbed tires!
  2. Packages genuine CC0 PolyHaven scanned rubber & machined aerospace metal PBR textures (`gear_rubber_*`,
     `gear_metal_*`) enhanced with 4-rib Bridgestone/Michelin aviation hydroplaning tire tread grooves.
  3. True 3D-to-UV Barycentric Metric SDF Redraw of Cabin Windows & ACAP Passenger Doors at `2048x2048`:
       - Completely erases old blurry low-res raster window dots & fuzzy doors on `_WHITE.png`
       - Projects razor-sharp, geometrically undistorted Rounded-Oval Layered Glass Cabin Windows & Vector Doors
       - Eliminates melted cockpit normal-map warping and eliminates low-poly wing metallic blotches via per-pixel
         3D barycentric coordinate shading!
"""

import os
import math
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

CC0_CACHE_DIR = "/tmp/pbr_cc0_cache"


def ensure_cc0_gear_pbr_textures(pbr_dir):
    """
    Fetches CC0 PolyHaven open-source scanned rubber & machined metal 1K PBR textures and compiles
    physically calibrated seamless 1024x1024 tire-tread rubber & forged aerospace metal PBR sets.
    """
    os.makedirs(CC0_CACHE_DIR, exist_ok=True)
    os.makedirs(pbr_dir, exist_ok=True)

    out_files = [
        "gear_rubber_albedo.jpg", "gear_rubber_normal.jpg", "gear_rubber_rough.jpg",
        "gear_metal_albedo.jpg", "gear_metal_normal.jpg", "gear_metal_rough.jpg",
    ]
    if all(os.path.exists(os.path.join(pbr_dir, fn)) and os.path.getsize(os.path.join(pbr_dir, fn)) > 5000 for fn in out_files):
        return

    ph_sources = {
        "rub_diff":  "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/rubber_tiles/rubber_tiles_diff_1k.jpg",
        "rub_rough": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/rubber_tiles/rubber_tiles_rough_1k.jpg",
        "met_diff":  "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/metal_plate/metal_plate_diff_1k.jpg",
        "met_nor":   "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/metal_plate/metal_plate_nor_gl_1k.jpg",
        "met_rough": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/1k/metal_plate/metal_plate_rough_1k.jpg",
    }
    for key, url in ph_sources.items():
        dst = os.path.join(CC0_CACHE_DIR, f"{key}.jpg")
        if not (os.path.exists(dst) and os.path.getsize(dst) > 8000):
            subprocess.run(["curl", "-sfL", "--max-time", "10", url, "-o", dst], check=False)

    S = 512
    # 1. Vulcanized Aviation Tire Rubber (Circumferential 4-Rib Hydroplaning Tread + CC0 Rubber Micro-Grain)
    rub_d_path = os.path.join(CC0_CACHE_DIR, "rub_diff.jpg")
    if os.path.exists(rub_d_path) and os.path.getsize(rub_d_path) > 8000:
        grain = np.asarray(Image.open(rub_d_path).convert("L").resize((S, S), Image.Resampling.BILINEAR), dtype=np.float32)
        grain = (grain - np.mean(grain)) * 0.22
    else:
        rng = np.random.default_rng(42)
        grain = rng.normal(0.0, 4.5, (S, S)).astype(np.float32)

    # UV layout on tire: U = circumference [0..1], V = cross-section [0..1] (tread crown is V in [0.28..0.72])
    v_grid = np.linspace(0.0, 1.0, S, dtype=np.float32)[:, None]
    u_grid = np.linspace(0.0, 1.0, S, dtype=np.float32)[None, :]

    # 4 deep circumferential hydroplaning grooves at V = 0.36, 0.45, 0.55, 0.64
    groove_depth = np.zeros((S, S), dtype=np.float32)
    for gv in (0.36, 0.455, 0.545, 0.64):
        d = np.abs(v_grid - gv)
        groove_depth += np.clip(1.0 - d / 0.018, 0.0, 1.0) ** 1.6

    # Subtle sidewall radial mold ribs (`V < 0.25` or `V > 0.75`)
    sw_mask = np.clip((0.25 - v_grid) / 0.08, 0.0, 1.0) + np.clip((v_grid - 0.75) / 0.08, 0.0, 1.0)
    radial_ribs = 0.18 * sw_mask * np.sin(u_grid * 2.0 * math.pi * 48.0)

    # Center tread wear band slightly lighter charcoal (#22252A) vs deep groove black (#0E1012)
    crown_wear = np.exp(-((v_grid - 0.5) / 0.18) ** 2) * 8.0
    alb_val = np.clip(27.0 + crown_wear + grain - groove_depth * 17.0 + radial_ribs * 4.0, 10, 58)
    rub_alb = np.stack([alb_val * 0.98, alb_val * 1.0, alb_val * 1.04], axis=-1).astype(np.uint8)
    Image.fromarray(rub_alb, mode="RGB").save(os.path.join(pbr_dir, "gear_rubber_albedo.jpg"), quality=88)

    # Tire Roughness: matte vulcanized rubber (0.76 on worn tread ribs, 0.94 in grooves, 0.83 on sidewalls)
    rub_rgh = np.clip(210.0 - crown_wear * 2.2 + groove_depth * 34.0 + grain * 1.1, 175, 246).astype(np.uint8)
    Image.fromarray(np.stack([rub_rgh]*3, axis=-1), mode="RGB").save(os.path.join(pbr_dir, "gear_rubber_rough.jpg"), quality=88)

    # Tire Tangent-Space Normal Map from tread groove + sidewall rib + micro-grain heightfield
    h_rub = -1.15 * groove_depth + 0.22 * radial_ribs + 0.035 * grain
    gy, gx = np.gradient(h_rub)
    nx, ny = -gx * 3.2, -gy * 3.2
    nz = np.ones_like(nx)
    nl = np.sqrt(nx*nx + ny*ny + nz*nz)
    rub_nrm = np.stack([
        np.clip((nx/nl*0.5 + 0.5)*255, 0, 255),
        np.clip((ny/nl*0.5 + 0.5)*255, 0, 255),
        np.clip((nz/nl*0.5 + 0.5)*255, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(rub_nrm, mode="RGB").save(os.path.join(pbr_dir, "gear_rubber_normal.jpg"), quality=90)

    # 2. Forged Aerospace Steel / Brushed Aluminum PBR Set (from CC0 PolyHaven `metal_plate`)
    md_p = os.path.join(CC0_CACHE_DIR, "met_diff.jpg")
    mn_p = os.path.join(CC0_CACHE_DIR, "met_nor.jpg")
    mr_p = os.path.join(CC0_CACHE_DIR, "met_rough.jpg")
    if os.path.exists(md_p) and os.path.getsize(md_p) > 8000:
        m_diff = np.asarray(Image.open(md_p).convert("RGB").resize((S, S), Image.Resampling.BILINEAR), dtype=np.float32)
        # Brighten to clean aerospace forged steel/aluminum silver-grey (#CFD6DE)
        m_lum = np.mean(m_diff, axis=-1, keepdims=True)
        m_clean = np.clip(208.0 + (m_lum - np.mean(m_lum)) * 0.45, 165, 242)
        met_alb = np.concatenate([m_clean * 0.98, m_clean * 1.0, m_clean * 1.03], axis=-1).clip(0, 255).astype(np.uint8)
    else:
        met_alb = np.full((S, S, 3), (208, 214, 222), dtype=np.uint8)
    Image.fromarray(met_alb, mode="RGB").save(os.path.join(pbr_dir, "gear_metal_albedo.jpg"), quality=88)

    if os.path.exists(mn_p) and os.path.getsize(mn_p) > 8000:
        m_nor = np.asarray(Image.open(mn_p).convert("RGB").resize((S, S), Image.Resampling.BILINEAR), dtype=np.float32)
        # Blend 45% toward flat (128,128,255) so machined grain is refined aerospace scale, never rusty/pitted
        m_nor = np.clip(m_nor * 0.45 + np.array([128.0, 128.0, 255.0]) * 0.55, 0, 255).astype(np.uint8)
    else:
        m_nor = np.full((S, S, 3), (128, 128, 255), dtype=np.uint8)
    Image.fromarray(m_nor, mode="RGB").save(os.path.join(pbr_dir, "gear_metal_normal.jpg"), quality=88)

    if os.path.exists(mr_p) and os.path.getsize(mr_p) > 8000:
        m_rgh = np.asarray(Image.open(mr_p).convert("L").resize((S, S), Image.Resampling.BILINEAR), dtype=np.float32)
        m_rgh = np.clip(68.0 + (m_rgh - np.mean(m_rgh)) * 0.35, 42, 110).astype(np.uint8)
    else:
        m_rgh = np.full((S, S), 68, dtype=np.uint8)
    Image.fromarray(np.stack([m_rgh]*3, axis=-1), mode="RGB").save(os.path.join(pbr_dir, "gear_metal_rough.jpg"), quality=88)


# ---------------------------------------------------------------------------
# High-Detail Multi-Material 3D CAD Landing Gear Builder (Materials 4..7)
#   Mat 4: GearPBR_TireRubber
#   Mat 5: GearPBR_WheelRimBrake
#   Mat 6: GearPBR_OleoChrome
#   Mat 7: GearPBR_ForgedStrut
# ---------------------------------------------------------------------------
class GearSubMeshCollector:
    def __init__(self):
        self.buckets = {4: ([], []), 5: ([], []), 6: ([], []), 7: ([], []), 8: ([], [])}

    def add_tube(self, p0, p1, r0, r1, n_seg, mat_idx, cap_ends=True):
        verts, idxs = self.buckets[mat_idx]
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        L = math.sqrt(dx*dx + dy*dy + dz*dz)
        if L < 1e-6:
            return
        ax, ay, az = dx / L, dy / L, dz / L
        # Orthonormal basis (ux, uy, uz), (vx, vy, vz) perpendicular to axis
        if abs(ax) < 0.85:
            tx, ty, tz = 1.0, 0.0, 0.0
        else:
            tx, ty, tz = 0.0, 1.0, 0.0
        ux, uy, uz = ay*tz - az*ty, az*tx - ax*tz, ax*ty - ay*tx
        ul = math.sqrt(ux*ux + uy*uy + uz*uz) or 1.0
        ux, uy, uz = ux/ul, uy/ul, uz/ul
        vx, vy, vz = ay*uz - az*uy, az*ux - ax*uz, ax*uy - ay*ux

        base = len(verts)
        for ring_i, (pt, rad) in enumerate(((p0, r0), (p1, r1))):
            for si in range(n_seg + 1):
                ang = (si / n_seg) * 2.0 * math.pi
                ca, sa = math.cos(ang), math.sin(ang)
                nx = ux * ca + vx * sa
                ny = uy * ca + vy * sa
                nz = uz * ca + vz * sa
                px = pt[0] + rad * nx
                py = pt[1] + rad * ny
                pz = pt[2] + rad * nz
                verts.append((px, py, pz, nx, ny, nz, si / n_seg, float(ring_i)))

        stride = n_seg + 1
        for si in range(n_seg):
            a = base + si
            b = base + si + 1
            c = base + stride + si + 1
            d = base + stride + si
            idxs.extend([a, b, c, a, c, d])

        if cap_ends:
            for end_i, (pt, rad, sign_n) in enumerate(((p0, r0, -1.0), (p1, r1, 1.0))):
                if rad < 1e-5:
                    continue
                c_idx = len(verts)
                cnx, cny, cnz = ax * sign_n, ay * sign_n, az * sign_n
                verts.append((pt[0], pt[1], pt[2], cnx, cny, cnz, 0.5, 0.5))
                ring_base = len(verts)
                for si in range(n_seg):
                    ang = (si / n_seg) * 2.0 * math.pi
                    ca, sa = math.cos(ang), math.sin(ang)
                    px = pt[0] + rad * (ux * ca + vx * sa)
                    py = pt[1] + rad * (uy * ca + vy * sa)
                    pz = pt[2] + rad * (uz * ca + vz * sa)
                    verts.append((px, py, pz, cnx, cny, cnz, 0.5 + 0.4*ca, 0.5 + 0.4*sa))
                for si in range(n_seg):
                    s_next = (si + 1) % n_seg
                    if sign_n > 0:
                        idxs.extend([c_idx, ring_base + si, ring_base + s_next])
                    else:
                        idxs.extend([c_idx, ring_base + s_next, ring_base + si])

    def add_panel_door(self, p_top_fwd, p_top_aft, p_bot_aft, p_bot_fwd, thickness, mat_idx=7):
        """Builds a solid 3D double-sided curved/angled wheel-bay door slab."""
        verts, idxs = self.buckets[mat_idx]
        ax, ay, az = p_top_aft[0]-p_top_fwd[0], p_top_aft[1]-p_top_fwd[1], p_top_aft[2]-p_top_fwd[2]
        bx, by, bz = p_bot_fwd[0]-p_top_fwd[0], p_bot_fwd[1]-p_top_fwd[1], p_bot_fwd[2]-p_top_fwd[2]
        nx, ny, nz = ay*bz - az*by, az*bx - ax*bz, ax*by - ay*bx
        nl = math.sqrt(nx*nx + ny*ny + nz*nz) or 1.0
        nx, ny, nz = nx/nl, ny/nl, nz/nl
        ht = thickness * 0.5

        front_pts = [(p[0] + nx*ht, p[1] + ny*ht, p[2] + nz*ht) for p in (p_top_fwd, p_top_aft, p_bot_aft, p_bot_fwd)]
        back_pts  = [(p[0] - nx*ht, p[1] - ny*ht, p[2] - nz*ht) for p in (p_top_fwd, p_top_aft, p_bot_aft, p_bot_fwd)]
        uvs = [(0, 0), (1, 0), (1, 1), (0, 1)]

        b_f = len(verts)
        for p, uv in zip(front_pts, uvs):
            verts.append((*p, nx, ny, nz, *uv))
        idxs.extend([b_f, b_f+1, b_f+2, b_f, b_f+2, b_f+3])

        b_b = len(verts)
        for p, uv in zip(back_pts, uvs):
            verts.append((*p, -nx, -ny, -nz, *uv))
        idxs.extend([b_b, b_b+2, b_b+1, b_b, b_b+3, b_b+2])

    def add_aircraft_wheel(self, cx, cy, cz, tire_r, tire_w, outer_dir_x):
        """
        Sculpts a high-craft aviation tire & wheel assembly rotated around X axis:
          - 26-segment x 11-profile rounded-shoulder Bridgestone/Michelin radial tire (Mat 4)
          - Deep-dish forged aluminum wheel rim + hubcap + bolt flange on outer face (Mat 5)
          - Multi-disc carbon brake stator pack & hydraulic caliper block on inner face (Mat 5)
        """
        t_verts, t_idxs = self.buckets[4]
        r_verts, r_idxs = self.buckets[5]

        r_rim = tire_r * 0.53
        hw = tire_w * 0.5
        sw_bulge = tire_w * 0.56

        # Cross-section (dx_local, radial_r, normal_x, normal_r, v_tex) from inner bead (-1) -> crown -> outer bead (+1)
        profile = [
            (-hw * 0.80, r_rim,             -0.92, -0.38, 0.04),
            (-sw_bulge,  tire_r * 0.72,     -0.98,  0.18, 0.14),
            (-hw * 0.96, tire_r * 0.90,     -0.78,  0.62, 0.24),
            (-hw * 0.74, tire_r * 0.985,    -0.34,  0.94, 0.32),
            (-hw * 0.36, tire_r,            -0.08,  0.99, 0.41),
            ( 0.0,       tire_r * 1.005,     0.00,  1.00, 0.50),
            ( hw * 0.36, tire_r,             0.08,  0.99, 0.59),
            ( hw * 0.74, tire_r * 0.985,     0.34,  0.94, 0.68),
            ( hw * 0.96, tire_r * 0.90,      0.78,  0.62, 0.76),
            ( sw_bulge,  tire_r * 0.72,      0.98,  0.18, 0.86),
            ( hw * 0.80, r_rim,              0.92, -0.38, 0.96),
        ]

        n_circ = 26
        n_prof = len(profile)
        base_t = len(t_verts)
        for ci in range(n_circ + 1):
            u = ci / n_circ
            ang = u * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            for dx_l, rr, nx_l, nr_l, v_t in profile:
                px = cx + dx_l
                py = cy + rr * sa
                pz = cz + rr * ca
                nx = nx_l
                ny = nr_l * sa
                nz = nr_l * ca
                t_verts.append((px, py, pz, nx, ny, nz, u * 2.0, v_t))

        for ci in range(n_circ):
            for pi in range(n_prof - 1):
                a = base_t + ci * n_prof + pi
                b = base_t + (ci + 1) * n_prof + pi
                c = base_t + (ci + 1) * n_prof + pi + 1
                d = base_t + ci * n_prof + pi + 1
                t_idxs.extend([a, d, c, a, c, b])

        # Deep-dish Forged Aluminum Outer Rim + Hubcap (facing `outer_dir_x`)
        od = 1.0 if outer_dir_x >= 0 else -1.0
        rim_profile = [
            (od * hw * 0.80, r_rim,          od * 0.85,  0.52),
            (od * hw * 0.84, r_rim * 0.90,   od * 0.98,  0.15),
            (od * hw * 0.44, r_rim * 0.62,   od * 0.72, -0.68),
            (od * hw * 0.56, r_rim * 0.34,   od * 0.95,  0.30),
            (od * hw * 0.74, r_rim * 0.24,   od * 0.96,  0.28),
            (od * hw * 0.74, 0.0,            od * 1.00,  0.00),
        ]
        n_rp = len(rim_profile)
        base_r = len(r_verts)
        for ci in range(n_circ + 1):
            u = ci / n_circ
            ang = u * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            for dx_l, rr, nx_l, nr_l in rim_profile:
                r_verts.append((
                    cx + dx_l, cy + rr * sa, cz + rr * ca,
                    nx_l, nr_l * sa, nr_l * ca,
                    0.5 + 0.45 * ca, 0.5 + 0.45 * sa,
                ))
        for ci in range(n_circ):
            for pi in range(n_rp - 1):
                a = base_r + ci * n_rp + pi
                b = base_r + (ci + 1) * n_rp + pi
                c = base_r + (ci + 1) * n_rp + pi + 1
                d = base_r + ci * n_rp + pi + 1
                if od > 0:
                    r_idxs.extend([a, b, c, a, c, d])
                else:
                    r_idxs.extend([a, d, c, a, c, b])

        # 10 Forged Stainless Rim Tie-Bolts around 0.68 * r_rim bolt circle (Mat 6)
        r_bolt_ring = r_rim * 0.66
        x_bolt = cx + od * hw * 0.56
        for bi in range(10):
            ba = (bi / 10.0) * 2.0 * math.pi
            by_b = cy + r_bolt_ring * math.sin(ba)
            bz_b = cz + r_bolt_ring * math.cos(ba)
            self.add_tube(
                (x_bolt, by_b, bz_b),
                (x_bolt + od * hw * 0.14, by_b, bz_b),
                r_rim * 0.046, r_rim * 0.042, 6, 6, cap_ends=True
            )

        # Inboard Multi-Disc Carbon Brake Pack & Twin Hydraulic Caliper Housings (facing `-od`)
        self.add_tube(
            (cx - od * hw * 0.25, cy, cz),
            (cx - od * hw * 0.92, cy, cz),
            r_rim * 0.80, r_rim * 0.74, 18, 5, cap_ends=True
        )
        for cal_ang in (0.35 * math.pi, 1.35 * math.pi):
            cy_c = cy + r_rim * 0.68 * math.sin(cal_ang)
            cz_c = cz + r_rim * 0.68 * math.cos(cal_ang)
            self.add_tube(
                (cx - od * hw * 0.30, cy_c, cz_c),
                (cx - od * hw * 0.98, cy_c, cz_c),
                r_rim * 0.18, r_rim * 0.16, 8, 7, cap_ends=True
            )

    def to_primitives(self):
        out = []
        for mat_idx in (4, 5, 6, 7, 8):
            v, i = self.buckets[mat_idx]
            if v and i:
                out.append((v, i, mat_idx))
        return out


def get_bogie_spec(code):
    """Returns `(main_bogie_type, has_body_bogie)` matching real commercial ACAP specs."""
    if code == "A388":
        return ("4w_wing_6w_body", True)
    if code in ("B748", "B744"):
        return ("4w_wing_4w_body", True)
    if code in ("A35K", "B77W"):
        return ("6w", False)
    if code in ("A359", "A339", "A333", "A332", "A346", "B789", "B788", "B78X", "B763", "B752"):
        return ("4w", False)
    return ("2w", False)


def build_precision_3d_landing_gear(code, nose_bounds, main_bounds, fus_radius):
    """
    Builds articulated high-detail 3D CAD Landing Gear & Wheel-Bay Door parts in local hinge coordinates:
      Returns list of `(node_name, hinge_origin_xyz, prim_list)`.
    """
    parts = []
    nz_c, ny_bot, ny_top = nose_bounds
    mx_c, mz_c, my_bot, my_top = main_bounds

    # Ensure clean minimum strut travel
    n_len = max(0.15, ny_top - ny_bot)
    m_len = max(0.20, my_top - my_bot)
    is_wide = code in ("A359", "A35K", "A388", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X", "B748", "B744", "B763")

    # ---------------- 1. NOSE LANDING GEAR + CLAMSHELL BAY DOORS ----------------
    n_hinge = (0.0, ny_top, nz_c)
    nc = GearSubMeshCollector()
    r_ntire = min(0.044 if is_wide else 0.036, n_len * 0.21)
    w_ntire = r_ntire * 0.54
    y_naxle = -n_len + r_ntire
    r_nstrut = r_ntire * 0.30
    x_noff = w_ntire * 0.92

    # Upper Forged Shock Strut Cylinder + Steering Collar + Drag Brace (Mat 7)
    y_nmid = y_naxle * 0.56
    nc.add_tube((0.0, 0.015, 0.0), (0.0, y_nmid, 0.0), r_nstrut * 1.12, r_nstrut * 1.04, 14, 7)
    nc.add_tube((-r_nstrut*1.6, y_nmid*0.55, r_nstrut*0.9), (r_nstrut*1.6, y_nmid*0.55, r_nstrut*0.9), r_nstrut*0.36, r_nstrut*0.36, 10, 7)
    nc.add_tube((0.0, y_nmid * 0.72, 0.0), (0.0, -0.01, -n_len * 0.38), r_nstrut * 0.44, r_nstrut * 0.38, 10, 7)

    # Twin Strut-Mounted Taxi / Takeoff Lamp Bezels (Mat 6 Chrome)
    for lx in (-r_nstrut * 0.95, r_nstrut * 0.95):
        nc.add_tube((lx, y_nmid * 0.80, r_nstrut * 0.6), (lx, y_nmid * 0.80, r_nstrut * 1.65), r_nstrut * 0.36, r_nstrut * 0.42, 10, 6)

    # Lower Mirror-Polished Hard-Chrome Oleo Piston (Mat 6)
    nc.add_tube((0.0, y_nmid + 0.01, 0.0), (0.0, y_naxle, 0.0), r_nstrut * 0.76, r_nstrut * 0.74, 14, 6)

    # Forward V-Shaped Torque-Link Scissors (扭力臂剪刀叉, Mat 7)
    z_knee = -r_nstrut * 2.15
    y_knee = (y_nmid + y_naxle) * 0.52
    nc.add_tube((0.0, y_nmid + 0.01, -r_nstrut * 0.7), (0.0, y_knee, z_knee), r_nstrut * 0.26, r_nstrut * 0.24, 8, 7)
    nc.add_tube((0.0, y_knee, z_knee), (0.0, y_naxle + r_nstrut * 0.4, -r_nstrut * 0.6), r_nstrut * 0.24, r_nstrut * 0.26, 8, 7)

    # Axle & Twin Nose Wheels
    nc.add_tube((-x_noff * 1.15, y_naxle, 0.0), (x_noff * 1.15, y_naxle, 0.0), r_nstrut * 0.52, r_nstrut * 0.52, 10, 5)
    nc.add_aircraft_wheel( x_noff, y_naxle, 0.0, r_ntire, w_ntire,  1.0)
    nc.add_aircraft_wheel(-x_noff, y_naxle, 0.0, r_ntire, w_ntire, -1.0)
    parts.append(("NoseGear", n_hinge, nc.to_primitives(), None))

    # Animated Left & Right Clamshell Nose Wheel-Bay Doors
    nd_w = max(0.042, x_noff * 1.48)
    nd_len = n_len * 0.92
    for d_name, sx in (("NoseGearDoorL", 1.0), ("NoseGearDoorR", -1.0)):
        dc = GearSubMeshCollector()
        d_hinge = (sx * nd_w, ny_top - 0.008, nz_c)
        dc.add_panel_door(
            (0.0, 0.0,  nd_len * 0.46),
            (0.0, 0.0, -nd_len * 0.54),
            (-sx * nd_w * 0.96, -0.006, -nd_len * 0.54),
            (-sx * nd_w * 0.96, -0.006,  nd_len * 0.46),
            0.0055, 7
        )
        parts.append((d_name, d_hinge, dc.to_primitives(), None))

    # ---------------- 2. PORT & STARBOARD MAIN LANDING GEAR + BAY DOORS ----------------
    bogie_mode, has_body_bogie = get_bogie_spec(code)
    r_mtire = min(0.062 if is_wide else 0.050, m_len * 0.215)
    w_mtire = r_mtire * 0.55
    r_mstrut = r_mtire * 0.34
    x_moff = w_mtire * 1.02

    def build_main_leg_unto_collector(mc, bc, side_sign, local_x_shift, local_z_shift, leg_height, axle_count, bogie_local_y):
        y_axle = -leg_height + r_mtire
        y_mid = y_axle * 0.54
        lx = local_x_shift
        lz = local_z_shift

        # Forged Upper Trunnion Cylinder + Pintle + Hydraulic Retraction Jack + Inboard A-Brace (Mat 7 & Mat 6)
        mc.add_tube((lx, 0.015, lz), (lx, y_mid, lz), r_mstrut * 1.20, r_mstrut * 1.10, 16, 7)
        mc.add_tube((lx - r_mstrut*1.65, 0.0, lz), (lx + r_mstrut*1.65, 0.0, lz), r_mstrut * 0.64, r_mstrut * 0.64, 12, 7)
        # Forward/Aft Pintle Trunnion Yoke Arms
        mc.add_tube((lx, -0.02, lz), (lx, 0.01, lz + r_mstrut * 2.1), r_mstrut * 0.48, r_mstrut * 0.42, 10, 7)
        mc.add_tube((lx, -0.02, lz), (lx, 0.01, lz - r_mstrut * 2.1), r_mstrut * 0.48, r_mstrut * 0.42, 10, 7)

        inb_x = lx - side_sign * leg_height * 0.50
        # Upper & Lower Folding Side-Stay Struts + Chrome Hydraulic Side-Actuator Ram
        mc.add_tube((lx, y_mid * 0.78, lz), (inb_x, -0.01, lz + 0.03), r_mstrut * 0.46, r_mstrut * 0.38, 10, 7)
        mc.add_tube((lx, y_mid * 0.38, lz), (inb_x * 0.72, -0.01, lz - 0.04), r_mstrut * 0.34, r_mstrut * 0.32, 10, 6)
        # Parallel Dark Hydraulic Brake Conduit Line down Strut (Mat 4 dark rubber/braided hose)
        mc.add_tube((lx - side_sign * r_mstrut * 1.05, -0.02, lz - r_mstrut * 0.5),
                    (lx - side_sign * r_mstrut * 0.95, y_axle + r_mstrut * 0.5, lz - r_mstrut * 0.5),
                    r_mstrut * 0.13, r_mstrut * 0.13, 6, 4)

        # Outer Wing-Mounted Strut Fairing Shield Plate (moves with strut, Mat 7)
        fx_out = lx + side_sign * (x_moff + w_mtire * 0.60)
        mc.add_panel_door(
            (fx_out, -0.015, lz + r_mtire * 1.08),
            (fx_out, -0.015, lz - r_mtire * 1.08),
            (fx_out, y_mid * 1.08, lz - r_mtire * 0.88),
            (fx_out, y_mid * 1.08, lz + r_mtire * 0.88),
            0.006, 7
        )

        # Mirror-Polished Hard-Chrome Lower Oleo Shock Piston (Mat 6)
        mc.add_tube((lx, y_mid + 0.012, lz), (lx, y_axle, lz), r_mstrut * 0.82, r_mstrut * 0.80, 16, 6)

        # Aft V-Shaped Torque-Link Scissors (扭力臂剪刀叉, Mat 7)
        zk = lz - r_mstrut * 2.45
        yk = (y_mid + y_axle) * 0.52
        mc.add_tube((lx, y_mid + 0.01, lz - r_mstrut*0.8), (lx, yk, zk), r_mstrut * 0.30, r_mstrut * 0.26, 8, 7)
        mc.add_tube((lx, yk, zk), (lx, y_axle + r_mstrut*0.45, lz - r_mstrut*0.7), r_mstrut * 0.26, r_mstrut * 0.30, 8, 7)
        # Chrome Bogie Pitch-Trim Damper Cylinder on Multi-Axle Struts
        if axle_count >= 2:
            mc.add_tube((lx, y_mid + 0.03, lz + r_mstrut*0.85), (lx, y_axle + r_mstrut*0.45, lz + r_mtire * 1.05), r_mstrut * 0.30, r_mstrut * 0.26, 8, 6)

        # Bogie Beam & Multi-Axle Wheel Sets placed on `bc` (local to bogie pivot `y = bogie_local_y` so multi-wheel bogies pitch realistically!)
        by = y_axle - bogie_local_y
        if axle_count == 1:
            axle_zs = [lz]
        elif axle_count == 2:
            dz_b = r_mtire * 1.25
            axle_zs = [lz + dz_b, lz - dz_b]
            bc.add_tube((lx, by, lz + dz_b * 1.14), (lx, by, lz - dz_b * 1.14), r_mstrut * 0.70, r_mstrut * 0.70, 12, 7)
        else:
            dz_b = r_mtire * 2.30
            axle_zs = [lz + dz_b, lz, lz - dz_b]
            bc.add_tube((lx, by, lz + dz_b * 1.09), (lx, by, lz - dz_b * 1.09), r_mstrut * 0.76, r_mstrut * 0.76, 12, 7)

        for az in axle_zs:
            bc.add_tube((lx - x_moff * 1.16, by, az), (lx + x_moff * 1.16, by, az), r_mstrut * 0.56, r_mstrut * 0.56, 10, 5)
            bc.add_aircraft_wheel(lx + x_moff, by, az, r_mtire, w_mtire,  1.0)
            bc.add_aircraft_wheel(lx - x_moff, by, az, r_mtire, w_mtire, -1.0)

    for g_name, b_name, d_name, sx in (
        ("PortMainGear", "PortMainGearBogie", "PortMainGearDoor", 1.0),
        ("StarboardMainGear", "StarboardMainGearBogie", "StarboardMainGearDoor", -1.0),
    ):
        mc = GearSubMeshCollector()
        bc = GearSubMeshCollector()
        y_bogie_pivot = -m_len + r_mtire
        if has_body_bogie:
            # Wing bogie outboard + Body bogie inboard (747-8 / 747-400 18-wheel total, A380 22-wheel total — ALL level on runway!)
            x_wing_h = sx * max(mx_c * 1.32, fus_radius * 1.28)
            m_hinge = (x_wing_h, my_top, mz_c + 0.06)
            build_main_leg_unto_collector(mc, bc, sx, 0.0, 0.0, m_len, 2, y_bogie_pivot)
            dx_body = -sx * (abs(x_wing_h) - fus_radius * 0.62)
            body_axles = 3 if bogie_mode == "4w_wing_6w_body" else 2
            build_main_leg_unto_collector(mc, bc, sx, dx_body, -0.15, m_len, body_axles, y_bogie_pivot)
            has_multi_axle = True
        else:
            m_hinge = (sx * mx_c, my_top, mz_c)
            n_ax = 3 if bogie_mode == "6w" else (2 if bogie_mode == "4w" else 1)
            build_main_leg_unto_collector(mc, bc, sx, 0.0, 0.0, m_len, n_ax, y_bogie_pivot)
            has_multi_axle = (n_ax >= 2)

        parts.append((g_name, m_hinge, mc.to_primitives(), None))
        parts.append((b_name, (0.0, y_bogie_pivot, 0.0), bc.to_primitives(), g_name if has_multi_axle else g_name))

        # Animated Inboard Belly Wheel-Bay Door (opens during hydraulic transit, closes after 3-Green lock!)
        dc = GearSubMeshCollector()
        inb_hinge_x = sx * max(0.05, fus_radius * 0.22)
        door_span = max(0.12, abs(m_hinge[0]) - abs(inb_hinge_x) * 0.85)
        door_z_half = r_mtire * (3.2 if "6w" in bogie_mode else (2.2 if "4w" in bogie_mode else 1.35))
        d_hinge = (inb_hinge_x, my_top - 0.035, mz_c)
        dc.add_panel_door(
            (0.0, 0.0,  door_z_half),
            (0.0, 0.0, -door_z_half),
            (sx * door_span, 0.012, -door_z_half),
            (sx * door_span, 0.012,  door_z_half),
            0.0065, 7
        )
        parts.append((d_name, d_hinge, dc.to_primitives(), None))

    # ---------------- 3. 3D RECESSED DARK WHEEL-WELL BAY COLLARS (Visible When Gear Extends) ----------------
    wc = GearSubMeshCollector()
    # Nose wheel-well recessed dark cavity + structural rim flush on forward fuselage belly (`ny_top - 0.0205`)
    ny_bay = ny_top - 0.0205
    wc.add_panel_door(
        (-nd_w * 0.92, ny_bay, nz_c + nd_len * 0.44),
        (-nd_w * 0.92, ny_bay, nz_c - nd_len * 0.52),
        ( nd_w * 0.92, ny_bay, nz_c - nd_len * 0.52),
        ( nd_w * 0.92, ny_bay, nz_c + nd_len * 0.44),
        0.0022, 8
    )
    # Port & Starboard main trunnion dark wheel-well collars right where struts emerge from the wing/belly
    my_bay = my_top - 0.0220
    for sx in (1.0, -1.0):
        xh_m = (sx * max(mx_c * 1.32, fus_radius * 1.28)) if has_body_bogie else (sx * mx_c)
        zh_m = (mz_c + 0.06) if has_body_bogie else mz_c
        wc.add_tube((xh_m, my_bay + 0.018, zh_m), (xh_m, my_bay - 0.001, zh_m), r_mstrut * 2.25, r_mstrut * 2.35, 18, 8, cap_ends=True)
        if has_body_bogie:
            xb_m = sx * fus_radius * 0.62
            wc.add_tube((xb_m, ny_bay + 0.018, zh_m - 0.15), (xb_m, ny_bay + 0.002, zh_m - 0.15), r_mstrut * 2.20, r_mstrut * 2.30, 18, 8, cap_ends=True)
    parts.append(("WheelWellGearBays", (0.0, 0.0, 0.0), wc.to_primitives(), None))

    return parts


# ---------------------------------------------------------------------------
# True 3D-to-UV Barycentric Metric Vector Cabin Windows, Doors & Clean PBR Baker
# ---------------------------------------------------------------------------
def _sd_round_box(px, py, bx, by, r):
    """Vectorized Signed Distance Function for a rounded rectangle centered at (0,0) with half-extents (bx, by)."""
    qx = np.abs(px) - (bx - r)
    qy = np.abs(py) - (by - r)
    out_d = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
    in_d = np.minimum(np.maximum(qx, qy), 0.0)
    return out_d + in_d - r


def _rasterize_fuselage_3d_coords(P, prim_norm, prim_fns, fus_radius):
    """
    Vectorized barycentric triangle rasterizer mapping every (v_px, u_px) on the port & starboard
    fuselage UV islands to exact interpolated 3D `(X, Y, Z)` coordinates!
    """
    X_map = np.zeros((P, P), dtype=np.float32)
    Y_map = np.zeros((P, P), dtype=np.float32)
    Z_map = np.zeros((P, P), dtype=np.float32)
    side_map = np.zeros((P, P), dtype=np.int8)  # +1 port, -1 starboard

    for tri, fn in zip(prim_norm, prim_fns):
        if abs(fn[0]) < 0.32:
            continue
        pts = [p for p, _ in tri]
        if not all(abs(p[0]) <= fus_radius * 1.18 for p in pts):
            continue
        uvs = [(uv[0] * P, uv[1] * P) for _, uv in tri]
        us = [u for u, _ in uvs]
        vs = [v for _, v in uvs]
        if (max(us) - min(us)) > P * 0.85 or (max(vs) - min(vs)) > P * 0.35:
            continue

        x0 = max(0, int(math.floor(min(us))))
        x1 = min(P - 1, int(math.ceil(max(us))))
        y0 = max(0, int(math.floor(min(vs))))
        y1 = min(P - 1, int(math.ceil(max(vs))))
        if x1 < x0 or y1 < y0:
            continue

        (u0, v0), (u1, v1), (u2, v2) = uvs
        denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
        if abs(denom) < 1e-5:
            continue

        gx, gy = np.meshgrid(
            np.arange(x0, x1 + 1, dtype=np.float32) + 0.5,
            np.arange(y0, y1 + 1, dtype=np.float32) + 0.5,
        )
        w0 = ((v1 - v2) * (gx - u2) + (u2 - u1) * (gy - v2)) / denom
        w1 = ((v2 - v0) * (gx - u2) + (u0 - u2) * (gy - v2)) / denom
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.002) & (w1 >= -0.002) & (w2 >= -0.002)
        if not np.any(inside):
            continue

        p0, p1, p2 = pts
        xi = w0 * p0[0] + w1 * p1[0] + w2 * p2[0]
        yi = w0 * p0[1] + w1 * p1[1] + w2 * p2[1]
        zi = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]

        sub_s = side_map[y0:y1+1, x0:x1+1]
        sub_x = X_map[y0:y1+1, x0:x1+1]
        sub_y = Y_map[y0:y1+1, x0:x1+1]
        sub_z = Z_map[y0:y1+1, x0:x1+1]

        s_val = 1 if fn[0] > 0 else -1
        sub_s[inside] = s_val
        sub_x[inside] = xi[inside]
        sub_y[inside] = yi[inside]
        sub_z[inside] = zi[inside]

    return X_map, Y_map, Z_map, side_map


def redraw_3d_projected_windows_doors_and_pbr(
    code, entry, prim_norm, prim_fns, fus_radius, white_dir, liv_dir, pbr_dir, detect_only=False
):
    """
    1. Erases old blurry raster cabin windows & blurry low-res doors from `<CODE>_WHITE.png` (preserving cockpit & nose).
    2. Projects razor-sharp, geometrically undistorted 3D-Metric SDF Passenger Doors (`L1..L5 / R1..R5` + Overwing Exits)
       & Layered Optical Glass Cabin Windows directly from real meters `(Z_m, Y_m)` onto `2048x2048` `(U, V)`!
    3. Bakes distortion-free `_NORMAL.png` (ZERO melted cockpit normal crater!) and blotch-free per-pixel barycentric
       `_ORM.png` (clean front 7%-chord duralumin wing leading edge, smooth chrome nacelle lip, 0.04 mirror-glass windows).
    """
    import json
    cache_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows_cache.json")
    w_cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as cf:
                w_cache = json.load(cf)
        except Exception:
            w_cache = {}

    if detect_only and code in w_cache:
        cd = w_cache[code]
        return [tuple(x) for x in cd["wins"]], {int(k): [tuple(v) for v in vs] for k, vs in cd["doors"].items()}

    white_path = os.path.join(white_dir, f"{code}_WHITE.png")
    if not os.path.exists(white_path):
        return [], {}
    P = 2048
    base_rgba = Image.open(white_path).convert("RGBA")
    if base_rgba.size != (P, P):
        base_rgba = base_rgba.resize((P, P), Image.Resampling.LANCZOS)

    arr_rgba = np.array(base_rgba, dtype=np.uint8)
    rgb_orig = arr_rgba[:, :, :3].copy()
    lum_orig = np.mean(rgb_orig.astype(np.float32), axis=-1)

    min_z = entry["bounds"]["zMin"]
    max_z = entry["bounds"]["zMax"]
    max_x = max(0.5, entry["bounds"]["xMax"])
    length_m = float(entry["lengthM"])
    m_per_unit = length_m / max(0.5, max_z - min_z)

    # 1. Compute Exact Per-Pixel 3D Fuselage Coordinates (X, Y, Z) at 2048x2048
    _, Y_3d, Z_3d, side_3d = _rasterize_fuselage_3d_coords(P, prim_norm, prim_fns, fus_radius)
    valid_fus = side_3d != 0

    # Detect exact 3D cabin window belt centerline `y_main_3d` and forward cockpit cutoff `z_cockpit_cut`
    # from the original paintkit's dark window pixels (excluding forward 11% nose/windshield!)
    z_nose_guard = max_z - (0.115 if length_m > 52 else 0.145) * (max_z - min_z)
    z_tail_guard = min_z + 0.15 * (max_z - min_z)

    cand_orig_win = valid_fus & (lum_orig < 116.0) & (Z_3d < z_nose_guard) & (Z_3d > z_tail_guard)
    is_double_full = (code == "A388")
    is_747_hump = code in ("B748", "B744")

    if np.sum(cand_orig_win) > 120:
        wy_vals = Y_3d[cand_orig_win]
        wz_vals = Z_3d[cand_orig_win]
        z_cab_fwd = min(z_nose_guard, float(np.percentile(wz_vals, 98.5)) + 0.04)
        z_cab_aft = max(z_tail_guard, float(np.percentile(wz_vals, 1.5)) - 0.03)
        if is_double_full or is_747_hump:
            y_med_split = float(np.median(wy_vals))
            lower_ys = wy_vals[wy_vals <= y_med_split + 0.02]
            upper_ys = wy_vals[wy_vals > y_med_split + 0.035]
            y_main_3d = float(np.median(lower_ys)) if len(lower_ys) > 30 else y_med_split
            y_upper_3d = float(np.median(upper_ys)) if len(upper_ys) > 20 else (y_main_3d + 3.1 / m_per_unit)
        else:
            y_main_3d = float(np.median(wy_vals))
            y_upper_3d = None
    else:
        z_cab_fwd = max_z - 0.15 * (max_z - min_z)
        z_cab_aft = min_z + 0.22 * (max_z - min_z)
        y_main_3d = 0.02
        y_upper_3d = (y_main_3d + 3.0 / m_per_unit) if (is_double_full or is_747_hump) else None

    # 2. Smoothly Inpaint Old Blurry Raster Cabin Windows, Blurry Doors & Any Demo Cheek Graphics (`223-tex.png`) on `<CODE>_WHITE.png`
    #    using True Normalized Convolution so Erased Regions Match 100.0% Exact Local Fuselage Skin RGB!
    y_scrub_lo = (y_main_3d - 2.95 / m_per_unit) if code in ("C919", "A223") else (y_main_3d - 1.55 / m_per_unit)
    cabin_scrub_zone = (
        valid_fus
        & (Z_3d <= z_cab_fwd + (0.14 if code in ("C919", "A223") else 0.045))
        & (Z_3d >= z_cab_aft - 0.08)
        & (Y_3d >= y_scrub_lo)
        & (Y_3d <= (y_upper_3d if y_upper_3d is not None else y_main_3d) + 1.55 / m_per_unit)
    )
    bg_lum_est = np.asarray(
        Image.fromarray(lum_orig.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=20)),
        dtype=np.float32,
    )
    if code in ("C919", "A223"):
        # `223-tex.png` has smooth neutral fuselage shading around lum~224 plus A220 teal demo graphics;
        # avoid slicing neutral shading at `lum < 224` (which created contour rings) while scrubbing 100% of teal & dark features!
        rf_o = rgb_orig[:, :, 0].astype(np.float32)
        gf_o = rgb_orig[:, :, 1].astype(np.float32)
        bf_o = rgb_orig[:, :, 2].astype(np.float32)
        is_demo_tint = ((bf_o - rf_o) > 4.5) | ((gf_o - rf_o) > 4.5) | ((rf_o - bf_o) > 6.0)
        old_features = (valid_fus & is_demo_tint & (Z_3d <= z_cab_fwd + 0.03)) | (
            cabin_scrub_zone & ((lum_orig < 188.0) | ((bg_lum_est - lum_orig) > 6.5))
        )
    else:
        old_features = cabin_scrub_zone & ((lum_orig < 224.0) | ((bg_lum_est - lum_orig) > 3.0))
    old_dil = np.asarray(
        Image.fromarray((old_features.astype(np.uint8) * 255), mode="L").filter(ImageFilter.MaxFilter(13))
    ) > 127
    erase_mask = cabin_scrub_zone & old_dil

    valid_skin_w = (~erase_mask).astype(np.float32) * 255.0
    w_blur = np.asarray(
        Image.fromarray(valid_skin_w.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=18)),
        dtype=np.float32,
    ) / 255.0
    clean_rgb = rgb_orig.copy()
    for ch_i in range(3):
        ch_prem = (rgb_orig[:, :, ch_i].astype(np.float32) * (~erase_mask).astype(np.float32)).astype(np.uint8)
        ch_blur = np.asarray(
            Image.fromarray(ch_prem, mode="L").filter(ImageFilter.GaussianBlur(radius=18)),
            dtype=np.float32,
        )
        ch_filled = np.where(w_blur > 1e-3, ch_blur / np.maximum(w_blur, 1e-3), 235.0)
        clean_rgb[:, :, ch_i] = np.where(erase_mask, np.clip(ch_filled, 0, 255), rgb_orig[:, :, ch_i]).astype(np.uint8)

    # Gently sharpen cockpit windshield area only (`Z_3d > z_cab_fwd + 0.03`) so cockpit glass mullions are crisp!
    sharp_all = np.asarray(
        Image.fromarray(clean_rgb, mode="RGB").filter(ImageFilter.UnsharpMask(radius=1.1, percent=120, threshold=2)),
        dtype=np.uint8,
    )
    ckp_nose_mask = valid_fus & (Z_3d > z_cab_fwd + 0.03)
    clean_rgb[ckp_nose_mask] = sharp_all[ckp_nose_mask]

    # 3. Evaluate True 3D-Metric SDF Rounded-Oval Cabin Windows & ACAP Vector Passenger Doors!
    Z_m = Z_3d * m_per_unit
    Y_m = Y_3d * m_per_unit
    zf_m = z_cab_fwd * m_per_unit
    za_m = z_cab_aft * m_per_unit
    cab_span_m = max(6.0, zf_m - za_m)
    ym_main = y_main_3d * m_per_unit

    is_pano = code in ("A359", "A35K", "B789", "B788", "B78X")
    win_hw = 0.135 if is_pano else 0.122   # half-width in meters (27cm vs 24.4cm)
    win_hh = 0.215 if is_pano else 0.175   # half-height in meters (43cm vs 35cm)
    win_cr = 0.112 if is_pano else 0.102   # corner radius in meters
    win_pitch = 0.56 if is_pano else 0.535

    # Extract Exact Paintkit Window & Door 3D Centroids per Fuselage Side (`+1` port, `-1` starboard)
    # so 100% of upstream artist liveries AND composited liveries align pixel-for-pixel!
    def _extract_comps_sub(mask_2d):
        H_s, W_s = mask_2d.shape
        vis = np.zeros_like(mask_2d, dtype=bool)
        ys_s, xs_s = np.where(mask_2d)
        out_c = []
        for y0_s, x0_s in zip(ys_s, xs_s):
            if vis[y0_s, x0_s]:
                continue
            q = [(int(y0_s), int(x0_s))]
            vis[y0_s, x0_s] = True
            py_l, px_l = [], []
            while q:
                cy_s, cx_s = q.pop()
                py_l.append(cy_s); px_l.append(cx_s)
                for ny_s in (cy_s - 1, cy_s, cy_s + 1):
                    if 0 <= ny_s < H_s:
                        for nx_s in (cx_s - 1, cx_s, cx_s + 1):
                            if 0 <= nx_s < W_s and mask_2d[ny_s, nx_s] and not vis[ny_s, nx_s]:
                                vis[ny_s, nx_s] = True
                                q.append((ny_s, nx_s))
            out_c.append((px_l, py_l))
        return out_c

    detected_wins_by_side = {1: [], -1: []}
    detected_doors_by_side = {1: [], -1: []}

    if code not in ("B748", "A35K", "C919"):
        for s_val, fbox_key in ((1, "portFuselageUV"), (-1, "starboardFuselageUV")):
            fbox = entry.get(fbox_key)
            if not fbox:
                continue
            bx0 = max(0, int(fbox["uMin"] * P))
            bx1 = min(P, int(fbox["uMax"] * P))
            by0 = max(0, int(fbox["vMin"] * P))
            by1 = min(P, int(fbox["vMax"] * P))
            if bx1 <= bx0 + 20 or by1 <= by0 + 16:
                continue
            sub_l = lum_orig[by0:by1, bx0:bx1]
            sub_z = Z_3d[by0:by1, bx0:bx1]
            sub_zm = Z_m[by0:by1, bx0:bx1]
            sub_ym = Y_m[by0:by1, bx0:bx1]
            sub_s = side_3d[by0:by1, bx0:bx1]
            sub_blur = np.asarray(
                Image.fromarray(sub_l.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(7)),
                dtype=np.float32,
            )
            hp = sub_blur - sub_l
            valid_sub = (sub_s == s_val) & (sub_z < z_nose_guard) & (sub_z > z_tail_guard)
            w_comps = _extract_comps_sub(valid_sub & (sub_l < 108.0) & (hp > 20.0))

            win_rows_y = []
            for px_l, py_l in w_comps:
                bw = max(px_l) - min(px_l) + 1
                bh = max(py_l) - min(py_l) + 1
                area = len(px_l)
                if 3 <= bw <= 18 and 5 <= bh <= 24 and 11 <= area <= 265:
                    wzm = float(np.mean(sub_zm[py_l, px_l]))
                    wym = float(np.mean(sub_ym[py_l, px_l]))
                    if abs(wym - ym_main) < 0.85 or (y_upper_3d is not None and abs(wym - y_upper_3d * m_per_unit) < 0.85):
                        detected_wins_by_side[s_val].append((wzm, wym, py_l, px_l, by0, bx0))
                        if abs(wym - ym_main) < 0.85:
                            win_rows_y.append(float(np.mean(py_l)))

            # Detect vertical door jamb pairs below main window belt on this UV island
            if win_rows_y:
                med_py = float(np.median(win_rows_y))
                ry0 = max(0, int(med_py + 10))
                ry1 = min(by1 - by0, int(med_py + 28))
                if ry1 > ry0 + 4:
                    jamb_mask = (hp[ry0:ry1, :] > 8.5) & valid_sub[ry0:ry1, :]
                    j_cols = np.where(np.mean(jamb_mask, axis=0) > 0.44)[0]
                    j_cl = []
                    for c_i in j_cols:
                        if not j_cl or c_i - j_cl[-1][-1] > 4:
                            j_cl.append([int(c_i)])
                        else:
                            j_cl[-1].append(int(c_i))
                    j_pos = [0.5 * (cl[0] + cl[-1]) for cl in j_cl]
                    ji = 0
                    while ji + 1 < len(j_pos):
                        dw_px = j_pos[ji + 1] - j_pos[ji]
                        if 15 <= dw_px <= 54:
                            c_left = max(0, min(bx1 - bx0 - 1, int(round(j_pos[ji]))))
                            c_right = max(0, min(bx1 - bx0 - 1, int(round(j_pos[ji + 1]))))
                            cx_sub = int(round(0.5 * (j_pos[ji] + j_pos[ji + 1])))
                            cy_sub = int(round(med_py + 4))
                            if 0 <= cy_sub < (by1 - by0) and 0 <= cx_sub < (bx1 - bx0) and valid_sub[cy_sub, cx_sub]:
                                if valid_sub[cy_sub, c_left] and valid_sub[cy_sub, c_right]:
                                    zl_m = float(sub_zm[cy_sub, c_left])
                                    zr_m = float(sub_zm[cy_sub, c_right])
                                    dz_val = 0.5 * (zl_m + zr_m)
                                    dhw_v = max(0.22, min(0.54, 0.5 * abs(zl_m - zr_m)))
                                else:
                                    dz_val = float(sub_zm[cy_sub, cx_sub])
                                    dhw_v = 0.26 if dw_px < 23.5 else (0.45 if length_m > 52 else 0.41)
                                is_ow = dw_px < 23.5
                                dhh_v = (0.50 if is_ow else (0.93 if length_m > 52 else 0.86))
                                dy_v = ym_main - (0.03 if is_ow else 0.11)
                                detected_doors_by_side[s_val].append((dz_val, dy_v, dhw_v, dhh_v, is_ow))
                            ji += 2
                        else:
                            ji += 1

    # Fallback ACAP Door Layout `(z_m, y_center_m, door_hw_m, door_hh_m, is_overwing)`
    acap_doors = []
    def z_at(frac_from_fwd):
        return zf_m - frac_from_fwd * cab_span_m

    if code == "A388":
        for fr in (0.015, 0.22, 0.48, 0.74, 0.97):
            acap_doors.append((z_at(fr), ym_main - 0.12, 0.46, 0.94, False))
        ym_up = y_upper_3d * m_per_unit
        for fr in (0.08, 0.46, 0.88):
            acap_doors.append((z_at(fr), ym_up - 0.12, 0.44, 0.90, False))
    elif is_747_hump:
        for fr in (0.02, 0.23, 0.48, 0.74, 0.97):
            acap_doors.append((z_at(fr), ym_main - 0.12, 0.46, 0.94, False))
        ym_up = y_upper_3d * m_per_unit
        acap_doors.append((z_at(0.18), ym_up - 0.10, 0.42, 0.86, False))
    elif code in ("A359", "A35K", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X"):
        for fr in (0.01, 0.29, 0.67, 0.97):
            acap_doors.append((z_at(fr), ym_main - 0.12, 0.46, 0.94, False))
    elif code in ("A321", "B752", "B763"):
        for fr in (0.01, 0.31, 0.64, 0.97):
            acap_doors.append((z_at(fr), ym_main - 0.10, 0.42, 0.88, False))
    elif code in ("A320", "B738", "B739", "C919", "A223"):
        acap_doors.append((z_at(0.01), ym_main - 0.10, 0.41, 0.86, False))
        acap_doors.append((z_at(0.45), ym_main - 0.03, 0.26, 0.50, True))
        acap_doors.append((z_at(0.50), ym_main - 0.03, 0.26, 0.50, True))
        acap_doors.append((z_at(0.97), ym_main - 0.10, 0.41, 0.86, False))
    else:
        acap_doors.append((z_at(0.01), ym_main - 0.08, 0.38, 0.80, False))
        acap_doors.append((z_at(0.48), ym_main - 0.02, 0.25, 0.48, True))
        acap_doors.append((z_at(0.97), ym_main - 0.08, 0.38, 0.80, False))

    # Resolve final per-side doors `(side_s, dz, dy, dhw, dhh, is_ow)` & ruler-straight aligned 3D windows `(side_s, wz, wy, wid)`
    use_detected = (len(detected_wins_by_side[1]) >= 16 and len(detected_wins_by_side[-1]) >= 16)
    doors_per_side = {}
    for s_val in (1, -1):
        det_d = list(detected_doors_by_side[s_val])
        if len(det_d) >= 2:
            if code == "A388" and y_upper_3d is not None:
                ym_up = y_upper_3d * m_per_unit
                for fr in (0.08, 0.46, 0.88):
                    det_d.append((z_at(fr), ym_up - 0.12, 0.44, 0.90, False))
            elif code == "B744" and y_upper_3d is not None:
                det_d.append((z_at(0.18), y_upper_3d * m_per_unit - 0.10, 0.42, 0.86, False))
            doors_per_side[s_val] = det_d
        else:
            doors_per_side[s_val] = list(acap_doors)

    win_items = []  # (side_s, wz_m, wy_m, wid)
    w_serial = 0
    if use_detected:
        for s_val in (1, -1):
            raw_side = sorted(detected_wins_by_side[s_val], key=lambda x: -x[0])
            # Cluster into discrete horizontal cabin decks (main vs upper) & snap every window
            # to a razor-straight deck centerline `y_deck_line` — ZERO vertical wobble!
            deck_clusters = []
            for wzm, wym, *_ in raw_side:
                if abs(wym - ym_main) < 0.95:
                    deck_clusters.append((0, wzm, wym))
                elif y_upper_3d is not None and abs(wym - y_upper_3d * m_per_unit) < 0.95:
                    deck_clusters.append((1, wzm, wym))
            deck_y_snap = {0: ym_main}
            if y_upper_3d is not None:
                deck_y_snap[1] = y_upper_3d * m_per_unit
            for dk_id in (0, 1):
                ys_dk = [it[2] for it in deck_clusters if it[0] == dk_id]
                if len(ys_dk) >= 4:
                    deck_y_snap[dk_id] = float(np.median(ys_dk))

            kept_z_by_dk = {0: [], 1: []}
            for dk_id, wzm, _ in deck_clusters:
                wym = deck_y_snap[dk_id]
                # Reject overlapping duplicates closer than 0.34m on same deck
                if any(abs(wzm - kz) < 0.34 for kz in kept_z_by_dk[dk_id]):
                    continue
                on_door = any(abs(wzm - dz) < (dhw * 0.92) and abs(wym - dy) < (dhh * 0.95)
                              for dz, dy, dhw, dhh, _ in doors_per_side[s_val])
                if not on_door:
                    kept_z_by_dk[dk_id].append(wzm)
                    win_items.append((s_val, wzm, wym, w_serial))
                    w_serial += 1

            # Backfill ANY skipped mid-cabin 3D window slots (where gap = 1.55x..2.65x median pitch & NOT a door!)
            for dk_id in (0, 1):
                zs_dk = sorted(kept_z_by_dk[dk_id], reverse=True)
                if len(zs_dk) < 6:
                    continue
                diffs = [zs_dk[i] - zs_dk[i + 1] for i in range(len(zs_dk) - 1) if 0.36 <= (zs_dk[i] - zs_dk[i + 1]) <= 0.85]
                if not diffs:
                    continue
                p_med = float(np.median(diffs))
                wym = deck_y_snap[dk_id]
                for i in range(len(zs_dk) - 1):
                    za, zb = zs_dk[i], zs_dk[i + 1]
                    gap = za - zb
                    if 1.55 * p_med <= gap <= 2.65 * p_med:
                        n_slots = max(2, int(round(gap / p_med)))
                        for k in range(1, n_slots):
                            z_ins = za - (gap * k) / n_slots
                            on_door = any(abs(z_ins - dz) < (dhw * 0.92) and abs(wym - dy) < (dhh * 0.95)
                                          for dz, dy, dhw, dhh, _ in doors_per_side[s_val])
                            if not on_door:
                                win_items.append((s_val, z_ins, wym, w_serial))
                                w_serial += 1
    else:
        decks = [(ym_main, zf_m - 0.55, za_m + 0.55)]
        if is_double_full:
            decks.append((y_upper_3d * m_per_unit, zf_m - 1.4, za_m + 1.8))
        elif is_747_hump:
            decks.append((y_upper_3d * m_per_unit, zf_m - 0.8, zf_m - min(14.5, cab_span_m * 0.34)))

        acap_wins = []
        for y_dk, z_start, z_end in decks:
            zc = z_start
            while zc >= z_end:
                blocked = False
                for dz, dy, dhw, _, is_ow in acap_doors:
                    if abs(dy - y_dk) < 1.2 and abs(zc - dz) < ((dhw + 0.34) if is_ow else (dhw + 0.54)):
                        blocked = True
                        break
                if not blocked:
                    acap_wins.append((zc, y_dk, w_serial))
                    w_serial += 1
                zc -= win_pitch
        for s_val in (1, -1):
            for zc, y_dk, ws in acap_wins:
                win_items.append((s_val, zc, y_dk, ws))

    # Persist exact ruler-straight 3D window & door layout so future `--meshes-only` rebuilds stay 100% idempotent!
    w_cache[code] = {
        "wins": [list(x) for x in win_items],
        "doors": {str(k): [list(v) for v in vs] for k, vs in doors_per_side.items()},
    }
    try:
        with open(cache_path, "w", encoding="utf-8") as cf:
            json.dump(w_cache, cf)
    except Exception:
        pass

    if detect_only:
        return win_items, doors_per_side

    # Evaluate Vector SDF Overlay Layer (`win_door_ov`: RGBA 2048x2048) only on active cabin pixels!
    active_band = (
        valid_fus
        & (Z_m <= zf_m + 1.2)
        & (Z_m >= za_m - 1.2)
        & (Y_m >= ym_main - 1.35)
        & (Y_m <= ((y_upper_3d * m_per_unit) if y_upper_3d is not None else ym_main) + 1.35)
    )
    ay_idx, ax_idx = np.where(active_band)

    ov_rgba = np.zeros((P, P, 4), dtype=np.uint8)
    win_glass_mask = np.zeros((P, P), dtype=bool)
    win_bezel_mask = np.zeros((P, P), dtype=bool)
    door_seam_float = np.zeros((P, P), dtype=np.float32)
    win_emit_id = np.full((P, P), -1, dtype=np.int32)
    pixel_win_uid = np.full((P, P), -1, dtype=np.int32)
    pixel_is_door = np.zeros((P, P), dtype=bool)

    if len(ax_idx) > 0:
        zm_pts = Z_m[ay_idx, ax_idx]
        ym_pts = Y_m[ay_idx, ax_idx]
        sm_pts = side_3d[ay_idx, ax_idx]
        aa_m = max(0.016, length_m / 2400.0)

        ov_r = np.zeros(len(ax_idx), dtype=np.float32)
        ov_g = np.zeros(len(ax_idx), dtype=np.float32)
        ov_b = np.zeros(len(ax_idx), dtype=np.float32)
        ov_a = np.zeros(len(ax_idx), dtype=np.float32)
        g_flag = np.zeros(len(ax_idx), dtype=bool)
        b_flag = np.zeros(len(ax_idx), dtype=bool)
        d_flag = np.zeros(len(ax_idx), dtype=bool)
        seam_v = np.zeros(len(ax_idx), dtype=np.float32)
        em_id = np.full(len(ax_idx), -1, dtype=np.int32)
        w_uid = np.full(len(ax_idx), -1, dtype=np.int32)

        def blend_rgba(mask_sub, alpha_arr, cr, cg, cb):
            src_a = np.clip(alpha_arr, 0.0, 1.0)
            inv = 1.0 - src_a
            ov_r[mask_sub] = ov_r[mask_sub] * inv + cr * src_a
            ov_g[mask_sub] = ov_g[mask_sub] * inv + cg * src_a
            ov_b[mask_sub] = ov_b[mask_sub] * inv + cb * src_a
            ov_a[mask_sub] = ov_a[mask_sub] * inv + 255.0 * src_a

        # A) Render Crisp Vector ACAP Passenger Doors & Overwing Exits (per fuselage side!)
        for s_val in (1, -1):
            for dz, dy, dhw, dhh, is_ow in doors_per_side[s_val]:
                near = (sm_pts == s_val) & (np.abs(zm_pts - dz) <= dhw + 0.10) & (np.abs(ym_pts - dy) <= dhh + 0.10)
                if not np.any(near):
                    continue
                idx_n = np.where(near)[0]
                lz = zm_pts[idx_n] - dz
                ly = ym_pts[idx_n] - dy
                cr_d = 0.11 if is_ow else 0.19
                sd = _sd_round_box(lz, ly, dhw, dhh, cr_d)

                # Door pressure-seal cutout outline (tucked cleanly inside 3D sculpted door channel so zero 2D blur halo peeks out!)
                seam_alpha = np.clip(1.0 - np.abs(sd) / (aa_m * 0.95), 0.0, 1.0) * 0.76
                blend_rgba(idx_n, seam_alpha, 78.0, 84.0, 92.0)
                seam_v[idx_n] = np.maximum(seam_v[idx_n], seam_alpha)
                d_flag[idx_n[seam_alpha > 0.04]] = True

                # Subtle lower door sill scuff plate
                sill_sd = _sd_round_box(lz, ly + dhh - 0.038, dhw * 0.80, 0.020, 0.008)
                sill_a = np.clip(-sill_sd / aa_m, 0.0, 1.0) * 0.50
                blend_rgba(idx_n, sill_a, 168.0, 174.0, 182.0)
                d_flag[idx_n[sill_a > 0.04]] = True

                # Door upper observation window
                wy_off = 0.13 if is_ow else 0.33
                whw, whh = (0.078, 0.106) if is_ow else (0.088, 0.124)
                wsd = _sd_round_box(lz, ly - wy_off, whw, whh, 0.060)
                wbz_a = np.clip((0.020 - np.abs(wsd)) / aa_m, 0.0, 1.0) * 0.82
                blend_rgba(idx_n, wbz_a, 198.0, 204.0, 212.0)
                wgl_a = np.clip(-wsd / aa_m, 0.0, 1.0) * 0.95
                blend_rgba(idx_n, wgl_a, 24.0, 34.0, 46.0)
                g_flag[idx_n[wsd < 0.0]] = True
                d_flag[idx_n[(wbz_a > 0.04) | (wgl_a > 0.04)]] = True

                # Silver assist handle bar + tiny red slide-arming stencil
                if not is_ow:
                    hsd = _sd_round_box(lz + 0.07, ly + 0.04, 0.095, 0.016, 0.006)
                    ha = np.clip(-hsd / aa_m, 0.0, 1.0) * 0.78
                    blend_rgba(idx_n, ha, 182.0, 188.0, 196.0)
                    rsd = _sd_round_box(lz, ly - wy_off + 0.18, 0.095, 0.012, 0.004)
                    ra = np.clip(-rsd / aa_m, 0.0, 1.0) * 0.70
                    blend_rgba(idx_n, ra, 196.0, 44.0, 42.0)
                    d_flag[idx_n[(ha > 0.04) | (ra > 0.04)]] = True

        # B) Render Crisp 3D-Projected Rounded-Oval Multi-Layered Glass Cabin Windows
        for uid_idx, (s_val, wz, wy, wid) in enumerate(win_items):
            near = (sm_pts == s_val) & (np.abs(zm_pts - wz) <= win_hw + 0.06) & (np.abs(ym_pts - wy) <= win_hh + 0.06)
            if not np.any(near):
                continue
            idx_n = np.where(near)[0]
            lz = zm_pts[idx_n] - wz
            ly = ym_pts[idx_n] - wy
            sd = _sd_round_box(lz, ly, win_hw, win_hh, win_cr)

            # 1) Anodized Silver-White Flush Window Bezel Ring (`sd in [0 .. +0.028m]`)
            bz_a = np.clip((0.028 - np.abs(sd - 0.012)) / aa_m, 0.0, 1.0) * 0.78
            blend_rgba(idx_n, bz_a, 206.0, 212.0, 218.0)
            b_flag[idx_n[(sd >= -0.004) & (sd <= 0.030)]] = True
            w_uid[idx_n[sd <= 0.034]] = uid_idx

            # 2) Multi-Layered Optical Sapphire-Obsidian Glass Pane (`sd < 0`)
            gl_a = np.clip(-sd / aa_m, 0.0, 1.0) * 0.97
            if not np.any(gl_a > 0.01):
                continue
            yn = np.clip(ly / max(0.05, win_hh), -1.0, 1.0)
            gr = 28.0 - 13.0 * np.clip(yn, 0.0, 1.0) + 28.0 * np.clip(-yn - 0.35, 0.0, 1.0)
            gg = 39.0 - 17.0 * np.clip(yn, 0.0, 1.0) + 32.0 * np.clip(-yn - 0.35, 0.0, 1.0)
            gb = 54.0 - 21.0 * np.clip(yn, 0.0, 1.0) + 36.0 * np.clip(-yn - 0.35, 0.0, 1.0)

            glint = np.exp(-((lz * 3.5 + ly * 2.2 - 0.10) / 0.16) ** 2) * 26.0
            gr += glint; gg += glint * 1.05; gb += glint * 1.12

            shade_hash = (wid * 37 + 11) % 19
            if shade_hash == 0:
                sh_m = yn > -0.88
                gr = np.where(sh_m, 194.0 - 14.0 * yn, gr)
                gg = np.where(sh_m, 190.0 - 14.0 * yn, gg)
                gb = np.where(sh_m, 184.0 - 14.0 * yn, gb)
            elif shade_hash in (3, 9):
                sh_m = yn > 0.05
                gr = np.where(sh_m, 202.0 - 12.0 * yn, gr)
                gg = np.where(sh_m, 198.0 - 12.0 * yn, gg)
                gb = np.where(sh_m, 190.0 - 12.0 * yn, gb)

            blend_rgba(idx_n, gl_a, gr, gg, gb)
            inside_g = sd < 0.0
            g_flag[idx_n[inside_g]] = True
            em_id[idx_n[inside_g]] = wid

        ov_rgba[ay_idx, ax_idx, 0] = np.clip(ov_r, 0, 255).astype(np.uint8)
        ov_rgba[ay_idx, ax_idx, 1] = np.clip(ov_g, 0, 255).astype(np.uint8)
        ov_rgba[ay_idx, ax_idx, 2] = np.clip(ov_b, 0, 255).astype(np.uint8)
        ov_rgba[ay_idx, ax_idx, 3] = np.clip(ov_a, 0, 255).astype(np.uint8)
        win_glass_mask[ay_idx, ax_idx] = g_flag
        win_bezel_mask[ay_idx, ax_idx] = b_flag & (~g_flag)
        door_seam_float[ay_idx, ax_idx] = seam_v
        win_emit_id[ay_idx, ax_idx] = em_id
        pixel_win_uid[ay_idx, ax_idx] = w_uid
        pixel_is_door[ay_idx, ax_idx] = d_flag

    win_ov_img = Image.fromarray(ov_rgba, mode="RGBA")
    win_ov_img.save(os.path.join(pbr_dir, f"{code}_WINOVERLAY.png"), optimize=True)

    # Upgrade All Upstream Artist Liveries (`{code}_{iata}.png` + `retroUpstreamIds`) to Crisp 2048x2048
    # with Exact Centroid-Matched Vector Windows & Crisp Vector Doors (preserving plugged windows & cheatlines!)
    # Remove legacy 2D window/door stamping on upstream liveries so ONLY crisp 3D `Airframe3DWindowsDoors` render!
    if False and use_detected:
        up_ids = [f"{code}_{tag}" for tag in (entry.get("upstreamTags") or [])] + list(entry.get("retroUpstreamIds") or [])
        # Pre-index pixel coordinates per window uid for fast per-livery plugged-window check
        uid_ys, uid_xs = np.where(pixel_win_uid >= 0)
        uid_vals = pixel_win_uid[uid_ys, uid_xs]
        order = np.argsort(uid_vals)
        uid_ys, uid_xs, uid_vals = uid_ys[order], uid_xs[order], uid_vals[order]
        uniq_uids, split_pts = np.unique(uid_vals, return_index=True)
        ys_groups = np.split(uid_ys, split_pts[1:])
        xs_groups = np.split(uid_xs, split_pts[1:])
        door_ys, door_xs = np.where(pixel_is_door)

        for up_id in up_ids:
            up_path = os.path.join(liv_dir, f"{up_id}.png")
            if not os.path.exists(up_path):
                continue
            try:
                up_im = Image.open(up_path).convert("RGB")
            except Exception:
                continue
            if up_im.size != (P, P):
                up_im = up_im.resize((P, P), Image.Resampling.LANCZOS)
            # Crisp unsharp pass on airline titles, logos & cockpit mullions
            up_im = up_im.filter(ImageFilter.UnsharpMask(radius=1.0, percent=85, threshold=3))
            up_arr = np.array(up_im, dtype=np.float32)
            up_lum = np.mean(up_arr, axis=-1)

            # Stamp only active (un-plugged) windows so airline-specific plugged windows & decals stay 100% intact!
            for gy_w, gx_w in zip(ys_groups, xs_groups):
                if len(gx_w) == 0:
                    continue
                min_in = float(np.min(up_lum[gy_w, gx_w]))
                # Sample background luminance 5px above & below window bbox
                y_top = max(0, int(np.min(gy_w)) - 4)
                y_bot = min(P - 1, int(np.max(gy_w)) + 4)
                x_mid = int(np.mean(gx_w))
                bg_lum = 0.5 * (float(up_lum[y_top, x_mid]) + float(up_lum[y_bot, x_mid]))
                if min_in < bg_lum - 20.0:
                    a_w = ov_rgba[gy_w, gx_w, 3:4].astype(np.float32) / 255.0
                    up_arr[gy_w, gx_w] = up_arr[gy_w, gx_w] * (1.0 - a_w) + ov_rgba[gy_w, gx_w, :3].astype(np.float32) * a_w

            # Stamp crisp vector door outlines & door observation windows
            if len(door_xs) > 0:
                a_d = ov_rgba[door_ys, door_xs, 3:4].astype(np.float32) / 255.0
                up_arr[door_ys, door_xs] = up_arr[door_ys, door_xs] * (1.0 - a_d) + ov_rgba[door_ys, door_xs, :3].astype(np.float32) * a_d

            out_up = Image.fromarray(np.clip(up_arr, 0, 255).astype(np.uint8), mode="RGB")
            out_up.quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG).save(
                up_path, optimize=True
            )

    # Save Spotless 2048x2048 `<CODE>_WHITE.png` with window/door duplicates cleanly scrubbed!
    # (`Airframe3DWindowsDoors` renders razor-sharp 3D beveled windows & doors directly on the curved skin;
    #  keeping `_WHITE.png` free of 2D painted windows completely eliminates double-stacking & ghost windows!)
    clean_rgba = np.dstack([clean_rgb, np.full((P, P), 255, dtype=np.uint8)])
    final_white = Image.fromarray(clean_rgba, mode="RGBA")
    final_white.save(white_path, optimize=True)
    final_white.save(os.path.join(liv_dir, f"{code}_WHITE.png"), optimize=True)

    # 4. Per-Pixel Barycentric Wing & Nacelle ORM Rasterization (1024x1024 -> 2048x2048, ZERO Wing Blotches!)
    S1 = 1024
    # Pre-bin local main wing chord [z_te, z_le] across 32 span bins
    span_bins = {}
    for tri, fn in zip(prim_norm, prim_fns):
        if abs(fn[1]) > 0.48:
            for p, _ in tri:
                ax = abs(p[0])
                if ax > fus_radius * 1.01 and p[2] > -0.55 * max_z:
                    bi = min(31, int((ax / max_x) * 32))
                    zlo, zhi = span_bins.get(bi, (999.0, -999.0))
                    span_bins[bi] = (min(zlo, p[2]), max(zhi, p[2]))

    # Default glossy polyurethane airline paint: AO=255, Roughness=0.17 (44), Metalness=0.06 (15)
    ao_1k = np.full((S1, S1), 255, dtype=np.uint8)
    rgh_1k = np.full((S1, S1), 44, dtype=np.uint8)
    met_1k = np.full((S1, S1), 15, dtype=np.uint8)
    ckp_1k = np.zeros((S1, S1), dtype=bool)
    engs = entry.get("engines") or []

    for tri, fn in zip(prim_norm, prim_fns):
        pts = [p for p, _ in tri]
        uvs = [(uv[0] * S1, uv[1] * S1) for _, uv in tri]
        us = [u for u, _ in uvs]; vs = [v for _, v in uvs]
        if (max(us) - min(us)) > S1 * 0.65 or (max(vs) - min(vs)) > S1 * 0.65:
            continue

        xc = sum(abs(p[0]) for p in pts) / 3.0
        yc = sum(p[1] for p in pts) / 3.0
        zc = sum(p[2] for p in pts) / 3.0

        is_ckp_cand = (zc > z_cab_fwd + 0.02) and (yc > -0.05) and (xc < fus_radius * 0.92)
        is_wing_cand = (xc > fus_radius * 1.01) and (abs(fn[1]) > 0.45)
        near_eng = None
        for eng in engs:
            ex, ey, ez_in = abs(eng["intake"][0]), eng["intake"][1], eng["intake"][2]
            if math.hypot(xc - ex, yc - ey) <= eng["radius"] * 1.42 and (eng["exhaust"][2] - 0.16) <= zc <= (ez_in + 0.14):
                near_eng = eng
                break

        if not (is_ckp_cand or is_wing_cand or near_eng):
            continue

        x0 = max(0, int(math.floor(min(us)))); x1 = min(S1 - 1, int(math.ceil(max(us))))
        y0 = max(0, int(math.floor(min(vs)))); y1 = min(S1 - 1, int(math.ceil(max(vs))))
        if x1 < x0 or y1 < y0:
            continue
        (u0, v0), (u1, v1), (u2, v2) = uvs
        denom = (v1 - v2) * (u0 - u2) + (u2 - u1) * (v0 - v2)
        if abs(denom) < 1e-5:
            continue

        gx, gy = np.meshgrid(
            np.arange(x0, x1 + 1, dtype=np.float32) + 0.5,
            np.arange(y0, y1 + 1, dtype=np.float32) + 0.5,
        )
        w0 = ((v1 - v2) * (gx - u2) + (u2 - u1) * (gy - v2)) / denom
        w1 = ((v2 - v0) * (gx - u2) + (u0 - u2) * (gy - v2)) / denom
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -0.002) & (w1 >= -0.002) & (w2 >= -0.002)
        if not np.any(ins):
            continue

        p0, p1, p2 = pts
        ax_i = np.abs(w0 * p0[0] + w1 * p1[0] + w2 * p2[0])
        zi = w0 * p0[2] + w1 * p1[2] + w2 * p2[2]

        sub_ao = ao_1k[y0:y1+1, x0:x1+1]
        sub_rg = rgh_1k[y0:y1+1, x0:x1+1]
        sub_mt = met_1k[y0:y1+1, x0:x1+1]

        if is_ckp_cand:
            ckp_1k[y0:y1+1, x0:x1+1][ins] = True
        elif near_eng is not None:
            ez_in = near_eng["intake"][2]
            ez_ex = near_eng["exhaust"][2]
            # Smooth per-pixel front chrome nacelle lip (`zi >= ez_in - 0.036`) & rear titanium exhaust cone!
            lip_m = ins & (zi >= ez_in - 0.036)
            exh_m = ins & (zi <= ez_ex + 0.12)
            mid_m = ins & (~lip_m) & (~exh_m)
            sub_rg[lip_m] = 30; sub_mt[lip_m] = 228  # Smooth aerodynamic chrome intake lip
            sub_rg[exh_m] = 58; sub_mt[exh_m] = 198  # Brushed titanium exhaust nozzle
            sub_rg[mid_m] = 44; sub_mt[mid_m] = 16   # Clean glossy painted outer cowling!
        elif is_wing_cand:
            # Per-pixel interpolated chord fraction -> ZERO whole-triangle dark metallic blotches!
            bi = np.clip((ax_i / max_x * 32.0).astype(np.int32), 0, 31)
            zlo_arr = np.array([span_bins.get(int(b), (-0.3, 0.4))[0] for b in bi.ravel()], dtype=np.float32).reshape(bi.shape)
            zhi_arr = np.array([span_bins.get(int(b), (-0.3, 0.4))[1] for b in bi.ravel()], dtype=np.float32).reshape(bi.shape)
            ch_arr = np.maximum(0.08, zhi_arr - zlo_arr)
            is_mw = zi > -0.55 * max_z
            c_frac = np.where(is_mw, (zhi_arr - zi) / ch_arr, 0.5)

            # Smoothly feather wing PBR outboard of the 3D Karman wing-root composite fairing (`ax_i <= fus_radius + 0.095` stays fuselage clearcoat!)
            w_fade = np.clip((ax_i - (fus_radius + 0.090)) / 0.080, 0.0, 1.0)
            le_slat = ins & is_mw & (c_frac <= 0.075) & (ax_i > fus_radius + 0.105)
            corogard = ins & is_mw & (fn[1] > 0) & (c_frac >= 0.24) & (c_frac <= 0.72) & (ax_i > fus_radius + 0.115)
            rest_w = ins & (~le_slat) & (~corogard)

            tgt_rg = np.where(le_slat, 46.0, np.where(corogard, 92.0, 66.0))
            tgt_mt = np.where(le_slat, 138.0, np.where(corogard, 28.0, 19.0))
            sub_rg[ins] = np.clip(44.0 * (1.0 - w_fade[ins]) + tgt_rg[ins] * w_fade[ins], 0, 255).astype(np.uint8)
            sub_mt[ins] = np.clip(15.0 * (1.0 - w_fade[ins]) + tgt_mt[ins] * w_fade[ins], 0, 255).astype(np.uint8)
            # Gentle ambient occlusion only under the lower wing (`fn[1] < 0`), ZERO dark grey cut-band on upper Karman fairing!
            under_m = ins & (fn[1] < -0.15) & (ax_i < fus_radius * 1.24)
            sub_ao[under_m] = 232

    orm_1k = Image.fromarray(np.stack([ao_1k, rgh_1k, met_1k], axis=-1), mode="RGB")
    orm_2k = np.array(orm_1k.resize((P, P), Image.Resampling.BILINEAR), dtype=np.uint8)
    ckp_2k = np.asarray(Image.fromarray((ckp_1k.astype(np.uint8) * 255), mode="L").resize((P, P), Image.Resampling.BILINEAR)) > 127

    # High-pass structural seam relief from CLEANED fuselage/wing paintkit (zero erased text or window smudges!)
    clean_lum = np.mean(clean_rgb.astype(np.float32), axis=-1)
    clean_blur = np.asarray(
        Image.fromarray(clean_lum.astype(np.uint8), mode="L").filter(ImageFilter.GaussianBlur(radius=4.0)),
        dtype=np.float32,
    )
    raw_diff = clean_blur - clean_lum
    # Exclude cockpit dark mask from panel_grooves so black A350 raccoon mask NEVER creates normal-map craters!
    panel_grooves = np.where((raw_diff > 6.5) & (~ckp_2k), np.clip((raw_diff - 6.5) / 38.0, 0.0, 0.75), 0.0)

    cockpit_glass = ckp_2k & (lum_orig < 86.0)
    ao_ch = np.clip(orm_2k[:, :, 0].astype(np.float32) - panel_grooves * 26.0 - door_seam_float * 32.0, 120, 255).astype(np.uint8)
    rgh_ch = orm_2k[:, :, 1].copy()
    met_ch = orm_2k[:, :, 2].copy()

    rgh_ch[win_bezel_mask] = 56; met_ch[win_bezel_mask] = 178
    rgh_ch[win_glass_mask] = 10; met_ch[win_glass_mask] = 36    # 0.04 mirror optical glass cabin windows!
    rgh_ch[cockpit_glass]  = 12; met_ch[cockpit_glass]  = 38    # 0.05 optical laminated cockpit windshields!

    Image.fromarray(np.stack([ao_ch, rgh_ch, met_ch], axis=-1), mode="RGB").save(
        os.path.join(pbr_dir, f"{code}_ORM.png"), optimize=True
    )

    # 5. Distortion-Free 2048x2048 Tangent-Space Normal Map (`_NORMAL.png`)
    #    ZERO cockpit mask dent; delicate crisp micro-bevel on vector door seams & window bezels only!
    win_well = np.asarray(
        Image.fromarray((win_glass_mask.astype(np.uint8) * 255), mode="L").filter(ImageFilter.GaussianBlur(radius=0.8)),
        dtype=np.float32,
    ) / 255.0
    height_field = (
        -0.30 * panel_grooves
        -0.38 * door_seam_float
        -0.28 * win_well
        +0.14 * win_bezel_mask.astype(np.float32)
    )
    gy, gx = np.gradient(height_field)
    strength = 1.65
    nx, ny = -gx * strength, -gy * strength
    nz = np.ones_like(nx)
    nl = np.sqrt(nx*nx + ny*ny + nz*nz)
    nrm_rgb = np.stack([
        np.clip((nx/nl * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((ny/nl * 0.5 + 0.5) * 255.0, 0, 255),
        np.clip((nz/nl * 0.5 + 0.5) * 255.0, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(nrm_rgb, mode="RGB").save(os.path.join(pbr_dir, f"{code}_NORMAL.png"), optimize=True)

    # 6. High-DPI 2048x2048 Cockpit-Only Emissive Map (`_EMISSIVE.png`)
    #    Cabin windows glow strictly via the real 3D `AirframePBR_WindowGlass` & `AirframePBR_WindowShade`
    #    geometry meshes — ZERO 2D blurry window blobs or Karman-fillet emissive streaks!
    emit = np.zeros((P, P, 3), dtype=np.uint8)
    cys, cxs = np.where(cockpit_glass)
    if len(cxs) > 0:
        emit[cys, cxs] = (38, 56, 64)
    Image.fromarray(emit, mode="RGB").save(os.path.join(pbr_dir, f"{code}_EMISSIVE.png"), optimize=True)
    return win_items, doors_per_side
