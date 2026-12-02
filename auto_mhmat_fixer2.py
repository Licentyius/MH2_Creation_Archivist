"""
MakeHuman 2 Auto MHMAT converter V1.1 (PBR material converter from deprecrated Phong)
Contributed to the MH2 Community by Elvaerwyn_MH2 2026 with suggestions added from Punkduck
"""

import os
import glob


def _load_diffuse_luminance(diffuse_path):
    """Loads diffuse image via QImage and returns (w, h, lum_float32_0_to_1) or (0, 0, None)."""
    if not diffuse_path or not os.path.isfile(diffuse_path):
        return 0, 0, None

    import numpy as np
    from PySide6.QtGui import QImage

    img = QImage(diffuse_path)
    if img.isNull():
        return 0, 0, None

    img = img.convertToFormat(QImage.Format_RGBA8888)
    w, h = img.width(), img.height()
    if w < 2 or h < 2:
        return 0, 0, None

    ptr = img.constBits()
    arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, img.bytesPerLine() // 4, 4))[:, :w, :3].astype(np.float32)
    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]) / 255.0
    return w, h, lum


def _box_blur_2d(arr, radius=4):
    """Fast separable integral-image box blur in pure NumPy."""
    import numpy as np

    h, w = arr.shape
    pad_y = min(radius, h - 1)
    pad_x = min(radius, w - 1)
    padded = np.pad(arr, ((pad_y, pad_y), (pad_x, pad_x)), mode="edge")

    # Horizontal pass
    csum_x = np.cumsum(padded, axis=1, dtype=np.float64)
    csum_x = np.pad(csum_x, ((0, 0), (1, 0)), mode="constant")
    win_w = 2 * pad_x + 1
    blur_x = (csum_x[:, win_w:] - csum_x[:, :-win_w]) / float(win_w)

    # Vertical pass
    csum_y = np.cumsum(blur_x, axis=0, dtype=np.float64)
    csum_y = np.pad(csum_y, ((1, 0), (0, 0)), mode="constant")
    win_h = 2 * pad_y + 1
    blur_xy = (csum_y[win_h:, :] - csum_y[:-win_h, :]) / float(win_h)
    return blur_xy.astype(np.float32)


def generate_normal_map_from_diffuse(diffuse_path, out_normal_path=None, strength=2.2):
    """Generates an OpenGL tangent-space normal map PNG from a diffuse texture."""
    import numpy as np
    from PySide6.QtGui import QImage

    w, h, lum = _load_diffuse_luminance(diffuse_path)
    if lum is None:
        return ""

    p = np.pad(lum, 1, mode="edge")
    dx = (
        (p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[1:-1, :-2] + p[2:, :-2])
    ) * (strength * 0.25)
    dy = (
        (p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[:-2, 1:-1] + p[:-2, 2:])
    ) * (strength * 0.25)

    nx = -dx
    ny = -dy
    nz = np.ones_like(nx, dtype=np.float32)

    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    out_rgb = np.empty((h, w, 3), dtype=np.uint8)
    out_rgb[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out_rgb[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    out_rgb[:, :, 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)

    if not out_normal_path:
        stem, _ = os.path.splitext(diffuse_path)
        out_normal_path = f"{stem}_normal.png"

    out_img = QImage(out_rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
    return out_normal_path.replace("\\", "/") if out_img.save(out_normal_path, "PNG") else ""


def generate_ao_and_roughness_from_diffuse(diffuse_path, base_roughness=0.55, base_metallic=0.0):
    """
    Generates cavity Ambient Occlusion (<stem>_ao.png) and glTF/MH2 channel-packed
    Metallic-Roughness (<stem>_mr.png: R=AO, G=Roughness, B=Metallic) from diffuse.
    Returns (ao_path, mr_path).
    """
    import numpy as np
    from PySide6.QtGui import QImage

    w, h, lum = _load_diffuse_luminance(diffuse_path)
    if lum is None:
        return "", ""

    stem, _ = os.path.splitext(diffuse_path)
    ao_path = f"{stem}_ao.png"
    mr_path = f"{stem}_mr.png"

    # Cavity AO: creases darker than surrounding neighborhood become occluded
    local_avg = _box_blur_2d(lum, radius=max(3, min(w, h) // 64))
    cavity = np.clip(1.0 - np.maximum(0.0, local_avg - lum) * 2.4, 0.25, 1.0)
    ao_u8 = np.clip(cavity * 255.0, 0, 255).astype(np.uint8)

    ao_rgb = np.stack([ao_u8, ao_u8, ao_u8], axis=-1)
    ao_img = QImage(ao_rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
    saved_ao = ao_path.replace("\\", "/") if ao_img.save(ao_path, "PNG") else ""

    # Roughness (Green channel): high-frequency detail increases roughness; highlights decrease it
    detail = np.abs(lum - local_avg)
    rough = np.clip(base_roughness + detail * 0.85 - (lum - 0.5) * 0.25, 0.08, 0.98)
    rough_u8 = np.clip(rough * 255.0, 0, 255).astype(np.uint8)
    metal_u8 = np.full((h, w), int(np.clip(base_metallic, 0.0, 1.0) * 255.0), dtype=np.uint8)

    mr_rgb = np.stack([ao_u8, rough_u8, metal_u8], axis=-1)
    mr_img = QImage(mr_rgb.data, w, h, w * 3, QImage.Format_RGB888).copy()
    saved_mr = mr_path.replace("\\", "/") if mr_img.save(mr_path, "PNG") else ""

    return saved_ao, saved_mr


def convert_mhmat_to_pbr(filepath, generate_normal=False):
    """
    Converts a legacy .mhmat file to MakeHuman 2 PBR shader format.
    Returns (converted_bool, summary_line).
    """
    accepted_keys = [
        "diffuseTexture", "normalmapTexture", "aomapTexture", "metallicRoughnessTexture",
        "emissiveTexture", "maskTexture",
        "name", "description", "tag", "transparent", "alphaToCoverage", "backfaceCull",
        "ambientColor", "diffuseColor", "emissiveColor", "specularColor", "colorationColor",
        "glassColor", "colorationMethod",
        "normalmapIntensity", "roughnessFactor", "metallicFactor", "emissiveFactor",
        "transmission", "glassRoughness", "ior", "aomapIntensity"
    ]

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    if any(line.strip().lower() == "shader pbr" for line in lines):
        return False, f"Skipped (already PBR): {os.path.basename(filepath)}"

    ambient_change = not any("aomapTexture" in line for line in lines)
    has_normal = any(line.strip().startswith("normalmapTexture ") for line in lines)
    diffuse_rel = ""

    final_lines = ["# Automatic converted mhmat file for PBR shader\n#\n"]
    maps = []

    for line in lines:
        stripped = line.strip()
        for key in accepted_keys:
            if stripped.startswith(key + " ") or stripped == key:
                if key == "diffuseTexture" and stripped.startswith("diffuseTexture "):
                    _, _, diffuse_rel = stripped.partition(" ")
                    diffuse_rel = diffuse_rel.strip().strip('"').strip("'")
                if key == "ambientColor" and ambient_change:
                    final_lines.append("ambientColor 1.0 1.0 1.0\n")
                else:
                    final_lines.append(stripped + "\n")
                if key.endswith("Texture"):
                    maps.append(key)
                break

    if generate_normal and not has_normal and diffuse_rel:
        mat_dir = os.path.dirname(os.path.abspath(filepath))
        diff_abs = os.path.join(mat_dir, diffuse_rel)
        if os.path.isfile(diff_abs):
            out_norm_abs = generate_normal_map_from_diffuse(diff_abs, strength=2.0)
            if out_norm_abs:
                norm_rel = os.path.relpath(out_norm_abs, mat_dir).replace("\\", "/")
                final_lines.append(f"normalmapTexture {norm_rel}\n")
                final_lines.append("normalmapIntensity 1.0\n")
                maps.append("normalmapTexture(auto)")

    final_lines.append("\nshader pbr\n")

    with open(filepath, "w", encoding="utf-8") as f:
        f.writelines(final_lines)

    mapline = " [" + " ".join(maps) + "]" if maps else " [no textures]"
    msg = f"Converted: {os.path.basename(filepath)}{mapline} (ambient fixed: {ambient_change})"
    print(msg)
    return True, msg


def convert_folder_mhmats_to_pbr(root_folder, generate_normal=False):
    """Recursively converts all .mhmat files under root_folder to PBR."""
    pattern = os.path.join(root_folder, "**", "*.mhmat")
    converted = 0
    skipped = 0
    logs = []
    for mhmat_file in glob.glob(pattern, recursive=True):
        ok, msg = convert_mhmat_to_pbr(mhmat_file, generate_normal=generate_normal)
        if ok:
            converted += 1
            logs.append(msg)
        else:
            skipped += 1
    return converted, skipped, logs


if __name__ == "__main__":
    c, s, _ = convert_folder_mhmats_to_pbr(".")
    print(f"Done. Converted: {c}, Skipped: {s}")