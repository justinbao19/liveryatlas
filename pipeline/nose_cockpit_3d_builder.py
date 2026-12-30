#!/usr/bin/env python3
"""
LiveryAtlas v9.1 3D Sculpted Cockpit Windshields & 1:1 Air-Data Nose Probes Builder
===================================================================================
Upgrades the forward nose & flight-deck of all 25 commercial aircraft from flat low-res
painted textures to authentic sculpted 3D aerospace hardware locked 1:1 onto each airframe's
exact nose geometry and white-template cockpit windshield silhouette:
  1. Multi-Pane Compound-Curved 3D Cockpit Windshields (`Airframe3DCockpitAndProbes`):
     - Automatically computes true nose centerline `y_c` and runs barycentric UV sampling
       against `{code}_WHITE.png` to extract the exact `(z_lo(th), z_hi(th))` silhouette per
       angular column across port & starboard symmetry — zero forehead mohawks or floating!
     - Builds subdivided compound-curved 3D sapphire-obsidian glazing (`Mat 13`), raised
       anodized titanium structural mullions (`Mat 10`), matte-obsidian perimeter seal /
       A350 raccoon mask (`Mat 8`), and dual parked 3D windshield wiper arms (`Mat 8`).
     - Authentic per-family pane count: 4-pane wrap-around (`B788/B789/B78X`) vs 6-pane others.
  2. 1:1 Sculpted 3D Nose Air-Data Sensors (raycast around true centerline `y_c` relative to
     each aircraft's exact windshield front edge `z_ws_front`):
     - 3× Multi-Function / Pitot Airspeed L-Probes (teardrop base + swept strut + forward
       hollow titanium pitot cylinder + recessed dark inlet bore).
     - 2× Angle-of-Attack (AoA) Airflow Vanes (circular flange + swept airfoil delta blade).
     - 2× Total Air Temperature (TAT) / Sideslip Scoop Probes on lower nose cheeks.
     - 6× Flush Brushed-Aluminum Static Pressure Port Rings with recessed dark sensing orifices.
"""

import math
import os
import numpy as np
from PIL import Image
from airframe_3d_refinement import _norm3


MAT_BRIGHT_TI    = 1
MAT_DARK_SEAL    = 8
MAT_ANODIZED_ALU = 10
MAT_WINDOW_GLASS = 13

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WHITE_DIR = os.path.join(ROOT_DIR, "assets", "textures", "white")


def _compute_nose_center_y(prim_norm, max_z, min_z):
    """Computes robust fuselage nose centerline `y_c` behind the radome taper."""
    L = max(1e-4, max_z - min_z)
    ys = []
    z_hi = max_z - 0.10 * L
    z_lo = max_z - 0.22 * L
    for tri in prim_norm:
        for v in tri:
            x, y, z = v[0]
            if z_lo <= z <= z_hi and abs(x) < 0.35:
                ys.append(y)
    if len(ys) >= 12:
        return 0.5 * (float(np.percentile(ys, 2)) + float(np.percentile(ys, 98)))
    return 0.0


def _nose_raycast_skin(prim_norm, prim_fns, z_q, theta_rad, nose_z_min, y_c=0.0):
    """
    Casts a radial ray from true fuselage centerline `(0, y_c, z_q)` outward in the XY
    cross-section at angle `theta_rad` (`0 = +Y top crown`, `+pi/2 = +X port`,
    `-pi/2 = -X starboard`, `pi = -Y belly`) to find exact 3D outer nose skin point & normal.
    """
    dx = math.sin(theta_rad)
    dy = math.cos(theta_rad)
    best_r = -1.0
    best_hit = None

    for tri, fn in zip(prim_norm, prim_fns):
        zs = (tri[0][0][2], tri[1][0][2], tri[2][0][2])
        if z_q < min(zs) - 0.008 or z_q > max(zs) + 0.008:
            continue
        if max(abs(tri[0][0][0]), abs(tri[1][0][0]), abs(tri[2][0][0])) > 0.38:
            continue
        if max(zs) < nose_z_min:
            continue
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            pa, pb = tri[a][0], tri[b][0]
            dz = pb[2] - pa[2]
            if (pa[2] - z_q) * (pb[2] - z_q) <= 0 and abs(dz) > 1e-6:
                t = max(0.0, min(1.0, (z_q - pa[2]) / dz))
                pts.append((pa[0] + t * (pb[0] - pa[0]), pa[1] + t * (pb[1] - pa[1]) - y_c))
        if len(pts) < 2:
            continue
        (x0, y0), (x1, y1) = pts[0], pts[1]
        sx, sy = x1 - x0, y1 - y0
        den = dx * sy - dy * sx
        if abs(den) < 1e-7:
            continue
        r = (x0 * sy - y0 * sx) / den
        u = (x0 * dy - y0 * dx) / den
        if r > 0.01 and -0.05 <= u <= 1.05 and r > best_r:
            best_r = r
            nx, ny, nz = fn
            if nx * dx + ny * dy < 0:
                nx, ny, nz = -nx, -ny, -nz
            best_hit = ((r * dx, y_c + r * dy, z_q), _norm3(nx, ny, nz))

    return best_hit


def _detect_cockpit_silhouette(code, prim_norm, max_z, min_z, y_c):
    """
    Runs vectorized barycentric UV sampling on nose triangles against `{code}_WHITE.png`
    to lock the 3D windshield strictly onto the exact painted windshield outline.
    Returns `(z_ws_front, z_ws_aft, half_ang_rad, profile_fn(abs_th_rad) -> (z_lo, z_hi))`
    or `None` if unavailable.
    """
    wh_path = os.path.join(WHITE_DIR, f"{code}_WHITE.png")
    if not os.path.exists(wh_path):
        return None

    L = max(1e-4, max_z - min_z)
    sel_p, sel_u = [], []
    z_cut = max_z - 0.16 * L
    for tri in prim_norm:
        p0, p1, p2 = tri[0][0], tri[1][0], tri[2][0]
        if max(p0[2], p1[2], p2[2]) < z_cut:
            continue
        if min(abs(p0[0]), abs(p1[0]), abs(p2[0])) > 0.34:
            continue
        if max(p0[1], p1[1], p2[1]) <= y_c:
            continue
        sel_p.append((p0, p1, p2))
        sel_u.append((tri[0][1], tri[1][1], tri[2][1]))

    if len(sel_p) < 6:
        return None

    wh_lum = np.asarray(Image.open(wh_path).convert("L"))
    H, W = wh_lum.shape
    arr_p = np.asarray(sel_p, dtype=np.float32)  # (N,3,3)
    arr_u = np.asarray(sel_u, dtype=np.float32)  # (N,3,2)

    bcs = np.array([(i / 6.0, j / 6.0, 1.0 - (i + j) / 6.0) for i in range(7) for j in range(7 - i)], dtype=np.float32)
    samp_p = np.einsum("bk,nkd->nbd", bcs, arr_p).reshape(-1, 3)
    samp_u = np.einsum("bk,nkd->nbd", bcs, arr_u).reshape(-1, 2)

    px = np.clip((samp_u[:, 0] * (W - 1)).astype(np.int32), 0, W - 1)
    # Note: white PNG in UV space may use top-down V (matching glTF TEXCOORD_0)
    py = np.clip((samp_u[:, 1] * (H - 1)).astype(np.int32), 0, H - 1)
    lum = wh_lum[py, px]
    dm = (lum < 95) & (samp_p[:, 1] > y_c + 0.01) & (np.abs(samp_p[:, 0]) < 0.28)
    hits = samp_p[dm]
    if len(hits) < 20:
        return None

    # Keep the densest cockpit z-band to reject stray radome tips / door frames / cabin windows
    edges = np.linspace(max_z - 0.14 * L, max_z, 29)
    hist, _ = np.histogram(hits[:, 2], bins=edges)
    bi = int(np.argmax(hist))
    zc = 0.5 * (edges[bi] + edges[bi + 1])
    hits = hits[np.abs(hits[:, 2] - zc) < 0.038 * L]
    if len(hits) < 20:
        return None

    # Wait: on upper-deck hump jets (B744/B748), make sure we only keep hump brow points above mid-y
    ths = np.arctan2(np.abs(hits[:, 0]), np.maximum(1e-4, hits[:, 1] - y_c))
    half_ang = float(np.percentile(ths, 96))
    half_ang = max(math.radians(24.0), min(math.radians(78.0), half_ang))

    z_front = float(np.percentile(hits[:, 2], 97))
    z_aft   = float(np.percentile(hits[:, 2], 3))

    # Build smooth symmetric angular profile `(z_lo(a), z_hi(a))` where `a = |theta| in [0..half_ang]`
    n_bins = 10
    bin_a = np.linspace(0.0, half_ang, n_bins)
    step = half_ang / max(1, n_bins - 1)
    z_hi_arr = np.zeros(n_bins, dtype=np.float32)  # forward edge (larger z)
    z_lo_arr = np.zeros(n_bins, dtype=np.float32)  # aft edge (smaller z)
    valid = np.zeros(n_bins, dtype=bool)
    for i, ac in enumerate(bin_a):
        m = np.abs(ths - ac) <= step * 0.85
        if np.sum(m) >= 4:
            z_hi_arr[i] = float(np.percentile(hits[m, 2], 95))
            z_lo_arr[i] = float(np.percentile(hits[m, 2], 5))
            valid[i] = True

    if np.sum(valid) < 3:
        return None

    # Fill any empty bin by linear interpolation, then lightly smooth for silky aerodynamic curve
    xs_v = bin_a[valid]
    z_hi_arr = np.interp(bin_a, xs_v, z_hi_arr[valid])
    z_lo_arr = np.interp(bin_a, xs_v, z_lo_arr[valid])

    # Ensure sensible minimum glass chord height at every angle
    min_ch = 0.011 * L
    for i in range(n_bins):
        if z_hi_arr[i] - z_lo_arr[i] < min_ch:
            mid = 0.5 * (z_hi_arr[i] + z_lo_arr[i])
            z_hi_arr[i] = mid + 0.5 * min_ch
            z_lo_arr[i] = mid - 0.5 * min_ch

    # 3-tap smoothing kernel preserving endpoints
    if n_bins >= 4:
        sh = z_hi_arr.copy()
        sl = z_lo_arr.copy()
        for i in range(1, n_bins - 1):
            sh[i] = 0.25 * z_hi_arr[i - 1] + 0.5 * z_hi_arr[i] + 0.25 * z_hi_arr[i + 1]
            sl[i] = 0.25 * z_lo_arr[i - 1] + 0.5 * z_lo_arr[i] + 0.25 * z_lo_arr[i + 1]
        z_hi_arr, z_lo_arr = sh, sl

    def profile_fn(abs_th):
        a = max(0.0, min(half_ang, abs_th))
        return float(np.interp(a, bin_a, z_hi_arr)), float(np.interp(a, bin_a, z_lo_arr))

    return z_front, z_aft, half_ang, profile_fn


def _add_box_or_rod(verts, idxs, p0, p1, r0, r1=None, n_seg=8):
    if r1 is None:
        r1 = r0
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-5:
        return
    ax, ay, az = dx / L, dy / L, dz / L
    tx, ty, tz = (1.0, 0.0, 0.0) if abs(ax) < 0.8 else (0.0, 1.0, 0.0)
    ux, uy, uz = _norm3(ay * tz - az * ty, az * tx - ax * tz, ax * ty - ay * tx)
    vx, vy, vz = _norm3(ay * uz - az * uy, az * ux - ax * uz, ax * uy - ay * ux)
    base = len(verts)
    for pt, rr in ((p0, r0), (p1, r1)):
        for si in range(n_seg + 1):
            ang = (si / n_seg) * 2.0 * math.pi
            ca, sa = math.cos(ang), math.sin(ang)
            nx, ny, nz = ux * ca + vx * sa, uy * ca + vy * sa, uz * ca + vz * sa
            verts.append((pt[0] + rr * nx, pt[1] + rr * ny, pt[2] + rr * nz, nx, ny, nz, 0.5, 0.5))
    st = n_seg + 1
    for si in range(n_seg):
        a, b = base + si, base + si + 1
        c, d = base + st + si + 1, base + st + si
        idxs.extend([a, b, c, a, c, d])


def _emit_outward_quad(verts, idxs, p0, p1, p2, p3, nrm):
    ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    bx, by, bz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
    cx, cy, cz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    dot = cx * nrm[0] + cy * nrm[1] + cz * nrm[2]
    b = len(verts)
    for pt in (p0, p1, p2, p3):
        verts.append((pt[0], pt[1], pt[2], nrm[0], nrm[1], nrm[2], 0.5, 0.5))
    if dot >= 0:
        idxs.extend([b, b + 1, b + 2, b, b + 2, b + 3])
    else:
        idxs.extend([b, b + 3, b + 2, b, b + 2, b + 1])


def _local_basis(nrm):
    nx, ny, nz = nrm
    dot_z = nz
    fx, fy, fz = -nx * dot_z, -ny * dot_z, 1.0 - nz * dot_z
    f_len = math.sqrt(fx * fx + fy * fy + fz * fz)
    t_fwd = (0.0, 0.0, 1.0) if f_len < 1e-4 else (fx / f_len, fy / f_len, fz / f_len)
    t_up = _norm3(
        ny * t_fwd[2] - nz * t_fwd[1],
        nz * t_fwd[0] - nx * t_fwd[2],
        nx * t_fwd[1] - ny * t_fwd[0],
    )
    return t_fwd, t_up


def build_3d_cockpit_and_nose_probes(code, entry, prim_norm, prim_fns, fus_radius):
    """
    Constructs `Airframe3DCockpitAndProbes` primitives for any of the 25 commercial aircraft:
      - Multi-pane curved 3D cockpit windshield glazing + anodized mullions + raccoon mask + wipers
      - 3× 3D Pitot/MFP L-probes, 2× 3D AoA delta vanes, 2× 3D TAT scoops, 6× 3D static port plates
    """
    max_z = float(entry["bounds"]["zMax"])
    min_z = float(entry["bounds"]["zMin"])
    L = max(1e-4, max_z - min_z)
    length_m = float(entry["lengthM"])
    u_per_m = L / max(10.0, length_m)
    nose_z_min = max_z - (0.20 if length_m > 50 else 0.24) * L
    y_c = _compute_nose_center_y(prim_norm, max_z, min_z)

    glass_v, glass_i = [], []
    mask_v, mask_i   = [], []
    alu_v, alu_i     = [], []
    ti_v, ti_i       = [], []

    def add_pt(p, n, d):
        return (p[0] + n[0] * d, p[1] + n[1] * d, p[2] + n[2] * d)

    is_wide = code in ("A359", "A35K", "A388", "A339", "A333", "A332", "A346", "B77W", "B789", "B788", "B78X", "B748", "B744", "B763")
    pr_sc = (0.0145 if is_wide else 0.0128) * max(0.88, min(1.30, u_per_m / 0.068))

    # =======================================================================
    # 1. TRUE 3D MULTI-PANE COMPOUND-CURVED COCKPIT WINDSHIELD (UV-LOCKED!)
    # =======================================================================
    detected = _detect_cockpit_silhouette(code, prim_norm, max_z, min_z, y_c)
    n_panes = 4 if code in ("B789", "B788", "B78X") else 6
    use_raccoon = code in ("A359", "A35K")

    if detected is not None:
        z_ws_front, z_ws_aft, half_ang, profile_fn = detected
        # Build subdivided curved 3D glass & bezel directly along the exact detected silhouette!
        mask_pad_ang = math.radians(5.2 if use_raccoon else 1.8)
        mask_pad_z   = (0.0055 if use_raccoon else 0.0020) * L

        def sample_ws(th, v_z):
            z_hi, z_lo = profile_fn(abs(th))
            zq = z_lo + v_z * (z_hi - z_lo)
            return _nose_raycast_skin(prim_norm, prim_fns, zq, th, nose_z_min, y_c=y_c)

        # Outer dark wrap-around matte bezel / iconic A350 "raccoon mask" (`Mat 8`, +0.0018)
        n_u_m, n_v_m = 28, 3
        m_ang_max = half_ang + mask_pad_ang
        for ui in range(n_u_m):
            th0 = -m_ang_max + (ui / n_u_m) * (2.0 * m_ang_max)
            th1 = -m_ang_max + ((ui + 1) / n_u_m) * (2.0 * m_ang_max)
            zh0, zl0 = profile_fn(min(half_ang, abs(th0)))
            zh1, zl1 = profile_fn(min(half_ang, abs(th1)))
            zh0 += mask_pad_z; zl0 -= mask_pad_z * 0.85
            zh1 += mask_pad_z; zl1 -= mask_pad_z * 0.85
            for vi in range(n_v_m):
                va, vb = vi / n_v_m, (vi + 1) / n_v_m
                p00 = _nose_raycast_skin(prim_norm, prim_fns, zl0 + va * (zh0 - zl0), th0, nose_z_min, y_c=y_c)
                p10 = _nose_raycast_skin(prim_norm, prim_fns, zl1 + va * (zh1 - zl1), th1, nose_z_min, y_c=y_c)
                p11 = _nose_raycast_skin(prim_norm, prim_fns, zl1 + vb * (zh1 - zl1), th1, nose_z_min, y_c=y_c)
                p01 = _nose_raycast_skin(prim_norm, prim_fns, zl0 + vb * (zh0 - zl0), th0, nose_z_min, y_c=y_c)
                if p00 and p10 and p11 and p01:
                    _emit_outward_quad(
                        mask_v, mask_i,
                        add_pt(p00[0], p00[1], 0.0018),
                        add_pt(p10[0], p10[1], 0.0018),
                        add_pt(p11[0], p11[1], 0.0018),
                        add_pt(p01[0], p01[1], 0.0018),
                        p00[1],
                    )

        # Compound-curved 3D sapphire-obsidian glass panes (`Mat 13`, +0.0028, 5×3 grid per pane!)
        pane_gap = 0.018
        for pi in range(n_panes):
            ua = pi / n_panes + pane_gap * 0.5
            ub = (pi + 1) / n_panes - pane_gap * 0.5
            tha = -half_ang + ua * (2.0 * half_ang)
            thb = -half_ang + ub * (2.0 * half_ang)
            nu_p, nv_p = 5, 3
            for ui in range(nu_p):
                t0 = tha + (ui / nu_p) * (thb - tha)
                t1 = tha + ((ui + 1) / nu_p) * (thb - tha)
                for vi in range(nv_p):
                    v0 = 0.06 + (vi / nv_p) * 0.88
                    v1 = 0.06 + ((vi + 1) / nv_p) * 0.88
                    g00 = sample_ws(t0, v0)
                    g10 = sample_ws(t1, v0)
                    g11 = sample_ws(t1, v1)
                    g01 = sample_ws(t0, v1)
                    if g00 and g10 and g11 and g01:
                        _emit_outward_quad(
                            glass_v, glass_i,
                            add_pt(g00[0], g00[1], 0.0028),
                            add_pt(g10[0], g10[1], 0.0028),
                            add_pt(g11[0], g11[1], 0.0028),
                            add_pt(g01[0], g01[1], 0.0028),
                            _norm3(g00[1][0] + g10[1][0], g00[1][1] + g10[1][1], g00[1][2] + g10[1][2]),
                        )

            # Raised 3D structural titanium mullion bar along every divider
            th_div = -half_ang + (pi / n_panes) * (2.0 * half_ang)
            d0 = sample_ws(th_div, 0.03)
            d1 = sample_ws(th_div, 0.97)
            if d0 and d1:
                _add_box_or_rod(alu_v, alu_i, add_pt(d0[0], d0[1], 0.0033), add_pt(d1[0], d1[1], 0.0033), pr_sc * 0.16, pr_sc * 0.14, 6)

        # Final far-right outer pillar mullion
        d0 = sample_ws(half_ang, 0.03)
        d1 = sample_ws(half_ang, 0.97)
        if d0 and d1:
            _add_box_or_rod(alu_v, alu_i, add_pt(d0[0], d0[1], 0.0033), add_pt(d1[0], d1[1], 0.0033), pr_sc * 0.16, pr_sc * 0.14, 6)

        # Upper & lower horizontal window frame trim bars (`Mat 10`, +0.0031)
        for v_edge in (0.04, 0.96):
            prev_pt = None
            for ui in range(21):
                th = -half_ang + (ui / 20.0) * (2.0 * half_ang)
                hp = sample_ws(th, v_edge)
                if hp:
                    cur = add_pt(hp[0], hp[1], 0.0030)
                    if prev_pt:
                        _add_box_or_rod(alu_v, alu_i, prev_pt, cur, pr_sc * 0.12, pr_sc * 0.12, 6)
                    prev_pt = cur
                else:
                    prev_pt = None

        # Dual parked 3D windshield wiper arms resting cleanly on Captain & FO lower windshields (`Mat 8`)
        for w_u0, w_u1 in ((0.30, 0.44), (0.70, 0.56)):
            th0 = -half_ang + w_u0 * (2.0 * half_ang)
            th1 = -half_ang + w_u1 * (2.0 * half_ang)
            w0 = sample_ws(th0, 0.90)
            w1 = sample_ws(th1, 0.62)
            if w0 and w1:
                _add_box_or_rod(mask_v, mask_i, add_pt(w0[0], w0[1], 0.0042), add_pt(w1[0], w1[1], 0.0042), pr_sc * 0.11, pr_sc * 0.08, 6)
    else:
        # Fallback if white template unavailable (e.g. CRJ9)
        z_ws_front = max_z - 0.044 * L
        z_ws_aft = max_z - 0.072 * L

    # =======================================================================
    # 2. TRUE 3D SCULPTED AIR-DATA PROBES (Anchored to exact nose cheeks & y_c!)
    # =======================================================================
    def place_pitot_mfp(z_q, th_deg):
        hit = _nose_raycast_skin(prim_norm, prim_fns, z_q, math.radians(th_deg), nose_z_min, y_c=y_c)
        if not hit:
            return
        pt, nrm = hit
        t_fwd, _ = _local_basis(nrm)
        p_base0 = add_pt(pt, nrm, -0.0005)
        p_base1 = add_pt(pt, nrm, pr_sc * 0.28)
        _add_box_or_rod(alu_v, alu_i, p_base0, p_base1, pr_sc * 0.46, pr_sc * 0.36, 10)
        p_knee = (
            p_base1[0] + nrm[0] * pr_sc * 1.18 - t_fwd[0] * pr_sc * 0.28,
            p_base1[1] + nrm[1] * pr_sc * 1.18 - t_fwd[1] * pr_sc * 0.28,
            p_base1[2] + nrm[2] * pr_sc * 1.18 - t_fwd[2] * pr_sc * 0.28,
        )
        _add_box_or_rod(ti_v, ti_i, p_base1, p_knee, pr_sc * 0.17, pr_sc * 0.12, 8)
        p_tip = (p_knee[0], p_knee[1], p_knee[2] + pr_sc * 1.65)
        p_aft = (p_knee[0], p_knee[1], p_knee[2] - pr_sc * 0.48)
        _add_box_or_rod(ti_v, ti_i, p_aft, p_tip, pr_sc * 0.14, pr_sc * 0.125, 10)
        _add_box_or_rod(mask_v, mask_i, p_tip, (p_tip[0], p_tip[1], p_tip[2] + pr_sc * 0.10), pr_sc * 0.095, pr_sc * 0.085, 8)

    def place_aoa_vane(z_q, th_deg):
        hit = _nose_raycast_skin(prim_norm, prim_fns, z_q, math.radians(th_deg), nose_z_min, y_c=y_c)
        if not hit:
            return
        pt, nrm = hit
        t_fwd, _ = _local_basis(nrm)
        p0 = add_pt(pt, nrm, -0.0004)
        p1 = add_pt(pt, nrm, pr_sc * 0.24)
        _add_box_or_rod(alu_v, alu_i, p0, p1, pr_sc * 0.50, pr_sc * 0.46, 12)
        p_rf = (p1[0] + t_fwd[0] * pr_sc * 0.28, p1[1] + t_fwd[1] * pr_sc * 0.28, p1[2] + t_fwd[2] * pr_sc * 0.28)
        p_ra = (p1[0] - t_fwd[0] * pr_sc * 0.48, p1[1] - t_fwd[1] * pr_sc * 0.48, p1[2] - t_fwd[2] * pr_sc * 0.48)
        p_tf = add_pt(p_rf, nrm, pr_sc * 0.92)
        p_ta = add_pt((p_ra[0] - t_fwd[0] * pr_sc * 0.26, p_ra[1] - t_fwd[1] * pr_sc * 0.26, p_ra[2] - t_fwd[2] * pr_sc * 0.26), nrm, pr_sc * 0.78)
        _emit_outward_quad(ti_v, ti_i, p_rf, p_ra, p_ta, p_tf, (0.0, 1.0, 0.0))
        _emit_outward_quad(ti_v, ti_i, p_ra, p_rf, p_tf, p_ta, (0.0, -1.0, 0.0))

    def place_tat_scoop(z_q, th_deg):
        hit = _nose_raycast_skin(prim_norm, prim_fns, z_q, math.radians(th_deg), nose_z_min, y_c=y_c)
        if not hit:
            return
        pt, nrm = hit
        p0 = add_pt(pt, nrm, -0.0004)
        p1 = add_pt(pt, nrm, pr_sc * 0.78)
        _add_box_or_rod(alu_v, alu_i, p0, p1, pr_sc * 0.28, pr_sc * 0.24, 8)
        _add_box_or_rod(ti_v, ti_i, (p1[0], p1[1], p1[2] - pr_sc * 0.36), (p1[0], p1[1], p1[2] + pr_sc * 0.54), pr_sc * 0.22, pr_sc * 0.19, 8)
        _add_box_or_rod(mask_v, mask_i, (p1[0], p1[1], p1[2] + pr_sc * 0.54), (p1[0], p1[1], p1[2] + pr_sc * 0.60), pr_sc * 0.14, pr_sc * 0.13, 8)

    def place_static_port(z_q, th_deg):
        hit = _nose_raycast_skin(prim_norm, prim_fns, z_q, math.radians(th_deg), nose_z_min, y_c=y_c)
        if not hit:
            return
        pt, nrm = hit
        p0 = add_pt(pt, nrm, 0.0002)
        p1 = add_pt(pt, nrm, 0.0022)
        _add_box_or_rod(alu_v, alu_i, p0, p1, pr_sc * 0.38, pr_sc * 0.38, 12)
        _add_box_or_rod(mask_v, mask_i, add_pt(pt, nrm, 0.0018), add_pt(pt, nrm, 0.0026), pr_sc * 0.16, pr_sc * 0.16, 10)

    # Anchor probes directly below/aft of each aircraft's exact windshield front edge (`z_ws_front`)!
    z_anchor = z_ws_front if code not in ("B744", "B748") else (max_z - 0.048 * L)
    place_pitot_mfp(z_anchor - 0.006 * L,  96.0)
    place_pitot_mfp(z_anchor - 0.006 * L, -96.0)
    place_pitot_mfp(z_anchor - 0.020 * L, -112.0)  # Standby ISIS pitot
    place_aoa_vane(z_anchor - 0.019 * L,  112.0)
    place_aoa_vane(z_anchor - 0.019 * L,  -86.0)
    place_tat_scoop(z_anchor - 0.032 * L,  128.0)
    place_tat_scoop(z_anchor - 0.032 * L, -128.0)
    for df in (0.042, 0.055, 0.068):
        place_static_port(z_anchor - df * L,  94.0)
        place_static_port(z_anchor - df * L, -94.0)

    out = []
    for v, i, m_id in (
        (mask_v, mask_i, MAT_DARK_SEAL),
        (glass_v, glass_i, MAT_WINDOW_GLASS),
        (alu_v, alu_i, MAT_ANODIZED_ALU),
        (ti_v, ti_i, MAT_BRIGHT_TI),
    ):
        if v and i:
            out.append((v, i, m_id))
    return out
