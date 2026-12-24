# -*- coding: utf-8 -*-
"""
MakeStyle (Barber Chair) Hair Card & Feather Ribbon Extrusion Engine.
Contributed by Elvaerwyn_MH2 2026 for MH2_Creation_Archivist.
"""

import os
import math
from core.mh2_standalone_core import get_app_folder

_GEOMETRY_SOURCE_MAP = {}

STYLE_PRESETS = {
    "Buzz Cut Preset":        {"density": 650,  "length": 0.04, "width": 0.05, "droop": 0.02, "curl": 0.00, "taper": 0.40},
    "Classic Bob / Crop":     {"density": 420,  "length": 0.16, "width": 0.08, "droop": 0.12, "curl": 0.02, "taper": 0.25},
    "Long Layered Waves":     {"density": 500,  "length": 0.34, "width": 0.09, "droop": 0.28, "curl": 0.06, "taper": 0.15},
    "Undercut Slick-Back":    {"density": 360,  "length": 0.14, "width": 0.07, "droop": 0.06, "curl": 0.01, "taper": 0.20},
    "Feathered Wing Plumes":  {"density": 380,  "length": 0.28, "width": 0.12, "droop": 0.15, "curl": 0.02, "taper": 0.10},
    "Custom Sculpt":          {"density": 350,  "length": 0.15, "width": 0.08, "droop": 0.08, "curl": 0.00, "taper": 0.20},
}

BODY_SURFACE_REGIONS = {
    "surface:scalp": "Scalp (Upper/Back Head)",
    "surface:beard": "Beard / Jawline",
    "surface:back":  "Upper Back (Wings/Cape)",
    "surface:tail":  "Lower Back (Tail Base)",
}

def get_all_base_mesh_paths(app=None):
    """Recursively discovers all base .obj meshes inside data/bases/ and user folders."""
    paths_dict = {}
    search_roots = []

    for base in (get_app_folder(), os.getcwd()):
        if base:
            d = os.path.join(base, "data", "bases")
            if os.path.isdir(d) and d not in search_roots:
                search_roots.append(d)

    if app and hasattr(app, "env") and app.env:
        ud = getattr(app.env, "path_userdata", "")
        if ud and os.path.isdir(ud) and ud not in search_roots:
            search_roots.append(ud)

    for root in search_roots:
        for dirpath, _, filenames in os.walk(root):
            for fn in sorted(filenames):
                if fn.lower().endswith(".obj"):
                    full_p = os.path.join(dirpath, fn).replace("\\", "/")
                    parent = os.path.basename(dirpath)
                    stem = os.path.splitext(fn)[0]
                    key = f"{parent}/{stem}" if parent.lower() not in ("bases", "data") else stem
                    if key not in paths_dict:
                        paths_dict[key] = full_p
    return paths_dict

def scan_available_helpers(app=None):
    """Scans all discovered base .obj files for helper-* groups AND body surface zones (Scalp, Beard, etc.)."""
    global _GEOMETRY_SOURCE_MAP
    _GEOMETRY_SOURCE_MAP.clear()

    discovered = []
    base_files = get_all_base_mesh_paths(app)
    if not base_files:
        return ["Scalp (Upper/Back Head) (hm08)", "helper-hair (hm08)"]

    for base_name, file_path in base_files.items():
        for reg_key, reg_label in BODY_SURFACE_REGIONS.items():
            ui_lbl = f"{reg_label} ({base_name})"
            if ui_lbl not in _GEOMETRY_SOURCE_MAP:
                discovered.append(ui_lbl)
                _GEOMETRY_SOURCE_MAP[ui_lbl] = {
                    "file_path": file_path,
                    "real_group": reg_key,
                    "base_key": base_name,
                }

        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("g "):
                        parts = line.strip().split()
                        if len(parts) > 1:
                            gname = parts[1].strip()
                            if gname.lower().startswith("helper") or "cap" in gname.lower():
                                label = f"{gname} ({base_name})"
                                if label not in _GEOMETRY_SOURCE_MAP:
                                    discovered.append(label)
                                    _GEOMETRY_SOURCE_MAP[label] = {
                                        "file_path": file_path,
                                        "real_group": gname,
                                        "base_key": base_name,
                                    }
        except Exception as e:
            print(f"[MakeStyle Discovery] Error scanning {base_name}: {e}")

    discovered.sort()
    return discovered if discovered else ["Scalp (Upper/Back Head) (hm08)"]

def get_source_info(ui_label_token):
    return _GEOMETRY_SOURCE_MAP.get(ui_label_token)

def extract_scalp_from_file(ui_label_token, app=None):
    """Extracts vertices & normals in native Y-up coordinates matching parse_obj_raw."""
    if ui_label_token not in _GEOMETRY_SOURCE_MAP:
        scan_available_helpers(app)
    meta = _GEOMETRY_SOURCE_MAP.get(ui_label_token)
    if not meta:
        return []

    target_file = meta["file_path"]
    match_name = meta["real_group"].strip().lower()

    try:
        raw_v = []
        raw_vn = []
        target_v_indices = set()
        in_target = False

        with open(target_file, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.startswith("v "):
                    p = line.split()
                    if len(p) >= 4:
                        raw_v.append((float(p[1]), float(p[2]), float(p[3])))
                elif line.startswith("vn "):
                    p = line.split()
                    if len(p) >= 4:
                        raw_vn.append((float(p[1]), float(p[2]), float(p[3])))
                elif line.startswith("g "):
                    p = line.split()
                    in_target = (len(p) > 1 and p[1].strip().lower() == match_name)
                elif line.startswith("f ") and in_target and not match_name.startswith("surface:"):
                    for part in line.split()[1:]:
                        vi = int(part.split("/")[0]) - 1
                        if 0 <= vi < len(raw_v):
                            target_v_indices.add(vi)

        if not raw_v:
            return []

        ys = [v[1] for v in raw_v]
        ymin, ymax = min(ys), max(ys)
        h = max(ymax - ymin, 1e-4)
        xs = [v[0] for v in raw_v]
        cx = (min(xs) + max(xs)) * 0.5

        if match_name.startswith("surface:"):
            region = match_name.split(":", 1)[1]
            out_nodes = []
            for vi, pos in enumerate(raw_v):
                fy = (pos[1] - ymin) / h
                dx = abs(pos[0] - cx) / h
                keep = False
                if region == "scalp":
                    keep = (dx < 0.075) and ((fy >= 0.925) or (fy >= 0.885 and pos[2] <= 0.015 * h))
                elif region == "beard":
                    keep = (dx < 0.065) and (0.835 <= fy <= 0.885) and (pos[2] > 0.02 * h)
                elif region == "back":
                    keep = (dx < 0.090) and (0.680 <= fy <= 0.800) and (pos[2] < -0.02 * h)
                elif region == "tail":
                    keep = (dx < 0.050) and (0.490 <= fy <= 0.550) and (pos[2] < -0.03 * h)

                if keep:
                    if vi < len(raw_vn):
                        norm = raw_vn[vi]
                    else:
                        nx, ny, nz = pos[0] - cx, max(0.05, pos[1] - (ymin + 0.88 * h)), pos[2]
                        ln = max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-5)
                        norm = (nx / ln, ny / ln, nz / ln)
                    out_nodes.append({"index": vi, "position": pos, "normal": norm})
            return out_nodes

        scalp_points = []
        for vi in sorted(target_v_indices):
            pos = raw_v[vi]
            if vi < len(raw_vn):
                norm = raw_vn[vi]
            else:
                nx, ny, nz = pos[0] - cx, max(0.05, pos[1] - (ymin + 0.88 * h)), pos[2]
                ln = max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-5)
                norm = (nx / ln, ny / ln, nz / ln)
            scalp_points.append({"index": vi, "position": pos, "normal": norm})
        return scalp_points

    except Exception as e:
        print(f"[MakeStyle Engine] Extraction error: {e}")
        return []


def generate_ribbon_quads(start_point, normal_vector, length_mult, ribbon_width, droop_mult=0.08, curl_amp=0.0, tip_taper=0.2, uv_u_range=(0.0, 1.0)):
    """Extrudes a 4-segment tapered hair/feather card ribbon that launches off the root normal and drapes naturally."""
    px, py, pz = start_point
    nx, ny, nz = normal_vector
    n_len = max(math.sqrt(nx * nx + ny * ny + nz * nz), 1e-6)
    nx, ny, nz = nx / n_len, ny / n_len, nz / n_len

    sx, sz = nz, -nx
    s_len = math.sqrt(sx * sx + sz * sz)
    if s_len < 1e-4:
        sx, sz, s_len = 1.0, 0.0, 1.0
    ux, uz = sx / s_len, sz / s_len

    vertices = []
    uvs = []
    segments = 4
    seg_len = length_mult / segments
    cx, cy, cz = px, py, pz

    grav_pull = min(1.0, droop_mult * 3.2)

    for seg in range(segments + 1):
        t = seg / float(segments)
        w_scale = 1.0 - (1.0 - tip_taper) * (t ** 1.3)
        half_w = (ribbon_width * 0.5) * w_scale
        wave = math.sin(t * math.pi * 2.0) * curl_amp * t

        wx = cx + ux * wave
        wz = cz + uz * wave
        wy = cy

        vertices.append((wx - ux * half_w, wy, wz - uz * half_w))
        vertices.append((wx + ux * half_w, wy, wz + uz * half_w))
        uvs.append((uv_u_range[0], t))
        uvs.append((uv_u_range[1], t))

        bend = min(1.0, (t + 0.2) * grav_pull)
        dx = nx * (1.0 - bend * 0.85)
        dy = ny * (1.0 - bend) - bend
        dz = nz * (1.0 - bend * 0.85) - (bend * 0.12)
        d_len = max(math.sqrt(dx * dx + dy * dy + dz * dz), 1e-6)

        cx += (dx / d_len) * seg_len
        cy += (dy / d_len) * seg_len
        cz += (dz / d_len) * seg_len

    return vertices, uvs
# UV column regions matching standard Hair Card Atlases (Wisps, Medium Clumps, Dense Locks)
ATLAS_UV_COLUMNS = [
    (0.02, 0.14),  # Left-top/bottom dense short clumps
    (0.15, 0.27),  # Second column short clumps
    (0.30, 0.36),  # Thin flyaway wisps
    (0.37, 0.46),  # Medium wispy strands
    (0.49, 0.63),  # Long medium-density lock 1
    (0.65, 0.79),  # Long medium-density lock 2
    (0.81, 0.98),  # Full-density main hair lock
]

def generate_hair_atlas_qimage(size=512, base_rgb=(92, 58, 33), strand_count=260, wave_amp=6.0, seed=42):
    """Generates a transparent RGBA Hair Card Texture Atlas in real time using QPainter."""
    from PySide6.QtCore import Qt, QPointF
    from PySide6.QtGui import QImage, QPainter, QPen, QColor, QPainterPath
    import random as _rnd

    rng = _rnd.Random(seed)
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)

    r0, g0, b0 = base_rgb
    # Distribute strands across the 7 atlas columns (wisps -> dense locks)
    col_weights = [0.12, 0.12, 0.06, 0.10, 0.18, 0.18, 0.24]

    for idx in range(strand_count):
        col_idx = rng.choices(range(len(ATLAS_UV_COLUMNS)), weights=col_weights, k=1)[0]
        u_min, u_max = ATLAS_UV_COLUMNS[col_idx]

        # Left two columns are tiered short/medium clusters like hair2048.png
        if col_idx in (0, 1):
            tier = rng.randint(0, 3)
            y_top = size * (0.02 + tier * 0.245)
            y_bot = y_top + size * rng.uniform(0.18, 0.23)
        else:
            y_top = size * rng.uniform(0.01, 0.05)
            y_bot = size * rng.uniform(0.92, 0.99)

        x_start = size * rng.uniform(u_min + 0.01, u_max - 0.01)
        shade = rng.uniform(0.45, 1.35)
        alpha = rng.randint(135, 245)
        col = QColor(
            max(0, min(255, int(r0 * shade))),
            max(0, min(255, int(g0 * shade))),
            max(0, min(255, int(b0 * shade))),
            alpha
        )
        pen_w = rng.uniform(1.0, 2.6) * (size / 512.0)
        p.setPen(QPen(col, pen_w, Qt.SolidLine, Qt.RoundCap))

        path = QPainterPath(QPointF(x_start, y_top))
        steps = 6
        phase = rng.uniform(0, math.pi * 2.0)
        freq = rng.uniform(1.0, 2.5)
        amp = (wave_amp * (size / 512.0)) * rng.uniform(0.4, 1.3)

        for s in range(1, steps + 1):
            tf = s / float(steps)
            # Taper wave back toward column center at root & tip
            env = math.sin(tf * math.pi)
            cx = x_start + math.sin(tf * math.pi * freq + phase) * amp * env
            cx = max(size * u_min, min(size * u_max, cx))
            cy = y_top + tf * (y_bot - y_top)
            path.lineTo(QPointF(cx, cy))

        p.drawPath(path)

    p.end()
    return img

