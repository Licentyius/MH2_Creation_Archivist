#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import json
import uuid
import numpy as np
from scipy.spatial import cKDTree


class StandaloneMesh:
    """Pure Python + NumPy replacement for Blender's Mesh & MHMesh."""

    def __init__(self, obj_path=None, config_path=None):
        self.obj_path = obj_path
        self.vertices = []          # [[x, y, z], ...] (internal Z-up)
        self.polygons = []          # [[v0, v1, v2, ...], ...]
        self.uvs = []               # [[u, v], ...]
        self.poly_uvs = []          # [[uv0, uv1, ...], ...]
        self.vertex_groups = {}     # {group_name: set(vert_indices)}
        self.mesh_type = "hm08"
        self.config = {}

        if obj_path:
            self.load_obj(obj_path)
        if config_path:
            self.load_config(config_path)

        self._rebuild_indices()

    def load_obj(self, filepath):
        self.vertices.clear()
        self.polygons.clear()
        self.uvs.clear()
        self.poly_uvs.clear()
        self.vertex_groups.clear()

        current_group = "default"
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                parts = line.strip().split()
                if not parts or parts[0].startswith("#"):
                    continue
                tag = parts[0]
                if tag == "v":
                    x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
                    self.vertices.append([x, -z, y])
                elif tag == "vt":
                    self.uvs.append([float(parts[1]), float(parts[2])])
                elif tag in ("g", "o"):
                    current_group = parts[1] if len(parts) > 1 else "default"
                    if current_group.startswith("_mesh_"):
                        self.mesh_type = current_group[6:]
                    self.vertex_groups.setdefault(current_group, set())
                elif tag == "f":
                    v_idx_list = []
                    uv_idx_list = []
                    for token in parts[1:]:
                        vals = token.split("/")
                        v_idx = int(vals[0]) - 1
                        v_idx_list.append(v_idx)
                        self.vertex_groups.setdefault(current_group, set()).add(v_idx)
                        if len(vals) > 1 and vals[1]:
                            uv_idx_list.append(int(vals[1]) - 1)
                    self.polygons.append(v_idx_list)
                    self.poly_uvs.append(uv_idx_list)

    def load_config(self, config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = json.load(f)

        self.mesh_type = os.path.splitext(os.path.basename(config_path))[0]

        if "groups_by_range" in self.config:
            max_v = len(self.vertices)
            for grp_name, (start, end) in self.config["groups_by_range"].items():
                self.vertex_groups[grp_name] = set(range(start, min(end + 1, max_v)))

        if "select_groups" in self.config:
            for sel_name, sub_groups in self.config["select_groups"].items():
                combined = set()
                for sg in sub_groups:
                    combined.update(self.vertex_groups.get(sg, set()))
                if combined:
                    self.vertex_groups[sel_name] = combined

    def _rebuild_indices(self):
        self.coords = np.array(self.vertices, dtype=np.float64) if self.vertices else np.zeros((0, 3))
        self.vert_polygons = {i: [] for i in range(len(self.vertices))}
        self.vert_edges = {i: set() for i in range(len(self.vertices))}

        for p_idx, poly in enumerate(self.polygons):
            n = len(poly)
            for i in range(n):
                v0 = poly[i]
                v1 = poly[(i + 1) % n]
                self.vert_polygons[v0].append(p_idx)
                edge = (min(v0, v1), max(v0, v1))
                self.vert_edges[v0].add(edge)
                self.vert_edges[v1].add(edge)

        self.max_poles = max((len(e) for e in self.vert_edges.values()), default=0)

    def get_scale(self, idx1, idx2, dim):
        try:
            val = abs(self.coords[idx1][dim] - self.coords[idx2][dim])
            return float(val) if val != 0 else 1.0
        except IndexError:
            return 1.0

    def get_kdtree(self, group_name):
        if group_name not in self.vertex_groups:
            return (0, None, None)
        indices = np.array(sorted(self.vertex_groups[group_name]), dtype=np.int32)
        size = len(indices)
        if size < 3:
            return (size, None, None)
        if size == 3:
            return (size, None, indices)
        tree = cKDTree(self.coords[indices])
        return (size, tree, indices)

    def delete_helpers(self):
        """Official MakeApparel 'Delete helpers': keeps only 'body' vertices."""
        if "body" not in self.vertex_groups:
            return False, "No 'body' vertex group found on base mesh."
        keep = sorted(self.vertex_groups["body"])
        remap = {old: new for new, old in enumerate(keep)}
        self.vertices = [self.vertices[i] for i in keep]
        self.polygons = [[remap[v] for v in p] for p in self.polygons if all(v in remap for v in p)]
        self.vertex_groups = {"body": set(range(len(self.vertices)))}
        self._rebuild_indices()
        return True, f"Deleted helpers ({len(self.vertices)} body vertices kept)."

    def extract_from_helper(self, select_group_key):
        """Official MakeApparel 'Extract from Helper': extracts SKIRT, TIGHTS, HAIR, WINGS, etc. as clothes."""
        sel_map = self.config.get("select_groups", {})
        if select_group_key not in sel_map:
            return None, f"Group '{select_group_key}' not defined in config."
        sub_groups = sel_map[select_group_key]
        keep_set = set()
        for sg in sub_groups:
            keep_set.update(self.vertex_groups.get(sg, set()))
        if not keep_set:
            return None, f"No vertices found for helper '{select_group_key}'."

        keep = sorted(keep_set)
        remap = {old: new for new, old in enumerate(keep)}

        cloth = StandaloneMesh()
        cloth.vertices = [self.vertices[i] for i in keep]
        cloth.uvs = list(self.uvs)
        for p_idx, p in enumerate(self.polygons):
            if all(v in remap for v in p):
                cloth.polygons.append([remap[v] for v in p])
                if p_idx < len(self.poly_uvs):
                    cloth.poly_uvs.append(list(self.poly_uvs[p_idx]))

        for sg in sub_groups:
            mapped = {remap[v] for v in self.vertex_groups.get(sg, set()) if v in remap}
            if mapped:
                cloth.vertex_groups[sg] = mapped
        cloth._rebuild_indices()
        return cloth, f"Extracted '{select_group_key}' ({len(cloth.vertices)} verts)."


class ApparelSanityChecker:
    """Standalone mesh validator matching Official_MH2-Make_Apparel sanitychecks.py."""

    @staticmethod
    def check_clothes(clothes: StandaloneMesh, human: StandaloneMesh = None):
        errors = []
        warnings = []
        highlights = {"bad_verts": set(), "bad_faces": set()}

        stray = [i for i, polys in clothes.vert_polygons.items() if len(polys) == 0]
        if stray:
            errors.append(f"Object has {len(stray)} stray vertices.")
            highlights["bad_verts"].update(stray)

        active_groups = {k: v for k, v in clothes.vertex_groups.items() if not k.startswith("_mesh_")}
        if not active_groups:
            errors.append("Clothing mesh has no vertex groups assigned.")
        else:
            vert_group_counts = {i: 0 for i in range(len(clothes.vertices))}
            for gname, vset in active_groups.items():
                for v in vset:
                    vert_group_counts[v] += 1
                if human and gname not in human.vertex_groups:
                    errors.append(f"Vertex group '{gname}' does not exist on target human mesh.")

            unassigned = [v for v, c in vert_group_counts.items() if c == 0]
            multi = [v for v, c in vert_group_counts.items() if c > 1]
            if unassigned:
                errors.append(f"{len(unassigned)} vertices do not belong to any vertex group.")
                highlights["bad_verts"].update(unassigned)
            if multi:
                errors.append(f"{len(multi)} vertices belong to multiple vertex groups.")
                highlights["bad_verts"].update(multi)

        if not clothes.uvs:
            warnings.append("Object has no UV coordinates.")
        high_poles = [v for v, edges in clothes.vert_edges.items() if len(edges) > 8]
        if high_poles:
            warnings.append(f"{len(high_poles)} vertices have more than 8 edges attached (poles).")

        return (len(errors) == 0, errors, warnings, highlights)


class StandaloneMakeApparel:
    """
    Headless .mhclo + .obj compiler matching Official_MH2-Make_Apparel core_functionality.py.
    Supports 'identity' scaling, rigid groups (size == 3 + area check), and findExactNeighbors().
    """

    def __init__(self, human: StandaloneMesh, clothes: StandaloneMesh):
        self.human = human
        self.clothes = clothes

    def compile(
        self,
        export_name: str,
        export_root: str,
        body_part: str = "Torso",
        rigid_group: str = "not rigid",
        delete_group: str = "Delete",
        tags: list = None,
        z_depth: int = 50,
        author: str = "unknown",
        license_str: str = "CC0",
        description: str = "No description",
        overwrite: bool = True,
    ):
        cleaned_name = re.sub(r'[^a-z0-9_+=-]', "_", export_name.lower())
        out_dir = os.path.join(export_root, cleaned_name)
        mhclo_path = os.path.join(out_dir, f"{cleaned_name}.mhclo")

        if not overwrite and os.path.isfile(mhclo_path):
            return (False, f"File already exists (enable Overwrite to replace):\n{mhclo_path}")

        dims_map = self.human.config.get("dimensions", {})
        if body_part != "identity" and body_part not in dims_map:
            return (False, f"Scaling zone '{body_part}' not found in {self.human.mesh_type}.config")

        if body_part != "identity":
            dims = dims_map[body_part]
            scales = [
                self.human.get_scale(dims["xmin"], dims["xmax"], 0),
                self.human.get_scale(dims["zmin"], dims["zmax"], 2),
                self.human.get_scale(dims["ymin"], dims["ymax"], 1),
            ]
        else:
            dims = None
            scales = [1.0, 1.0, 1.0]

        n_verts = len(self.clothes.vertices)
        exact_matches = [None] * n_verts
        tri_indices = [None] * n_verts
        optimize_flag = [True] * n_verts

        # 1. Rigid Group Override (Official MhRigid behavior)
        if rigid_group and rigid_group != "not rigid":
            size, _, h_indices = self.human.get_kdtree(rigid_group)
            if size != 3:
                return (False, f"Rigid group '{rigid_group}' must have exact 3 vertices on base (found {size}).")
            a, b, c = self.human.coords[h_indices]
            area = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
            if area < 0.0001:
                return (False, f"Group '{rigid_group}': triangle area < 0.0001 (degenerate triangle).")
            for v_idx in range(n_verts):
                tri_indices[v_idx] = tuple(int(x) for x in h_indices)
                optimize_flag[v_idx] = False
        else:
            # 2. Per-Vertex-Group KDTree Matching
            non_triangle = 0
            for grp_name, v_set in self.clothes.vertex_groups.items():
                if grp_name.startswith("_mesh_") or not v_set:
                    continue
                size, tree, h_indices = self.human.get_kdtree(grp_name)
                if size < 3:
                    return (False, f"Group '{grp_name}' on human has fewer than 3 vertices.")

                if size == 3:
                    a, b, c = self.human.coords[h_indices]
                    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a))
                    if area < 0.0001:
                        return (False, f"Group '{grp_name}': triangle area < 0.0001.")
                    for v_idx in v_set:
                        tri_indices[v_idx] = tuple(int(x) for x in h_indices)
                        optimize_flag[v_idx] = False
                    continue

                non_triangle += 1
                for v_idx in v_set:
                    q = self.clothes.coords[v_idx]
                    dists, local_idxs = tree.query(q, k=3)
                    if dists[0] < 0.0001:
                        exact_matches[v_idx] = int(h_indices[local_idxs[0]])
                    else:
                        tri_indices[v_idx] = tuple(int(h_indices[idx]) for idx in local_idxs)

            # 3. findBestFaces & findExactNeighbors (Official seam-lock optimization)
            if non_triangle > 0:
                for v_idx in range(n_verts):
                    if exact_matches[v_idx] is None and optimize_flag[v_idx]:
                        tri_indices[v_idx] = self._find_best_face(tri_indices[v_idx], self.clothes.coords[v_idx])

                # findExactNeighbors: snap edge-adjacent vertices to shared base polygon
                for v_idx in range(n_verts):
                    if exact_matches[v_idx] is not None or not optimize_flag[v_idx]:
                        continue
                    symverts = []
                    for e0, e1 in self.clothes.vert_edges[v_idx]:
                        other = e1 if e0 == v_idx else e0
                        if exact_matches[other] is not None:
                            symverts.append(exact_matches[other])
                            if len(symverts) == 2:
                                break
                    if len(symverts) == 2:
                        for p_idx in self.human.vert_polygons[symverts[0]]:
                            poly = self.human.polygons[p_idx]
                            if symverts[1] in poly:
                                third = next((v for v in poly if v not in symverts), None)
                                if third is not None:
                                    tri_indices[v_idx] = (symverts[0], symverts[1], third)
                                    break

        # 4. Compute Barycentric Weights & Distances
        vertex_lines = []
        for v_idx in range(n_verts):
            if exact_matches[v_idx] is not None:
                vertex_lines.append(str(exact_matches[v_idx]))
            else:
                v1, v2, v3 = tri_indices[v_idx]
                q = self.clothes.coords[v_idx]
                wa, wb, wc, d = self._barycentric_offset(v1, v2, v3, q, scales)
                vertex_lines.append(f"{v1} {v2} {v3} {wa:.4f} {wb:.4f} {wc:.4f} {d[0]:.4f} {d[2]:.4f} {-d[1]:.4f}")

        os.makedirs(out_dir, exist_ok=True)
        mhbin_path = os.path.join(out_dir, f"{cleaned_name}.mhbin")
        if os.path.exists(mhbin_path):
            os.remove(mhbin_path)

        delete_str = self._format_delete_verts(delete_group)

        with open(mhclo_path, "w", encoding="utf-8") as f:
            f.write("# This is a clothes file for MakeHuman Community, exported by MakeApparel\n#\n")
            f.write(f"# author: {author}\n# license: {license_str}\n#\n")
            f.write(f"# description: {description}\n#\n")
            f.write(f"basemesh {self.human.mesh_type}\n\n")
            f.write(f"name {export_name}\n")
            for t in (tags or []):
                if t.strip():
                    f.write(f"tag {t.strip()}\n")
            f.write(f"obj_file {cleaned_name}.obj\n")
            f.write(f"material {cleaned_name}.mhmat\n\n")
            f.write(f"uuid {uuid.uuid4()}\n")
            if dims is not None:
                f.write(f"x_scale {dims['xmin']} {dims['xmax']} {round(scales[0], 4)}\n")
                f.write(f"y_scale {dims['zmin']} {dims['zmax']} {round(scales[1], 4)}\n")
                f.write(f"z_scale {dims['ymin']} {dims['ymax']} {round(scales[2], 4)}\n")
            f.write(f"max_pole {self.clothes.max_poles}\n")
            f.write(f"z_depth {z_depth}\n\n")
            f.write("verts 0\n")
            for line in vertex_lines:
                f.write(line + "\n")
            if delete_str:
                f.write(f"\ndelete_verts\n{delete_str}\n")

        obj_out = os.path.join(out_dir, f"{cleaned_name}.obj")
        with open(obj_out, "w", encoding="utf-8") as f:
            f.write("# This is a clothes file for MakeHuman Community, exported by MakeApparel\n#\n")
            f.write(f"# author: {author}\n# license: {license_str}\n#\n")
            for v in self.clothes.coords:
                f.write(f"v {v[0]:.4f} {v[2]:.4f} {-v[1]:.4f}\n")
            for uv in self.clothes.uvs:
                f.write(f"vt {uv[0]:.4f} {uv[1]:.4f}\n")
            for p_idx, poly in enumerate(self.clothes.polygons):
                uvs = self.clothes.poly_uvs[p_idx] if p_idx < len(self.clothes.poly_uvs) else []
                if uvs and len(uvs) == len(poly):
                    tokens = [f"{v+1}/{vt+1}" for v, vt in zip(poly, uvs)]
                else:
                    tokens = [str(v + 1) for v in poly]
                f.write("f " + " ".join(tokens) + "\n")

        return (True, mhclo_path)

    def _find_best_face(self, candidate_verts, q_coord):
        v0, v1, v2 = candidate_verts
        for p_idx in self.human.vert_polygons[v0]:
            poly = self.human.polygons[p_idx]
            if v1 in poly and v2 in poly:
                return (v0, v1, v2)

        face_scores = {}
        for v in candidate_verts:
            for p_idx in self.human.vert_polygons[v]:
                face_scores[p_idx] = face_scores.get(p_idx, 0) + 1

        max_score = max(face_scores.values())
        best_faces = [p for p, s in face_scores.items() if s == max_score]

        best_poly = None
        best_dist = float("inf")
        for p_idx in best_faces:
            poly = self.human.polygons[p_idx]
            median = self.human.coords[poly].mean(axis=0)
            dist = np.linalg.norm(median - q_coord)
            if dist < best_dist:
                best_dist = dist
                best_poly = poly

        return (best_poly[0], best_poly[1], best_poly[2])

    def _barycentric_offset(self, i1, i2, i3, q, scales):
        a, b, c = self.human.coords[i1], self.human.coords[i2], self.human.coords[i3]
        n = np.cross(b - a, c - a)
        norm_n = np.linalg.norm(n)
        if norm_n > 0:
            n = n / norm_n

        r = q - n * np.dot(q - a, n)
        ba = b - a
        norm_ba = np.linalg.norm(ba)
        if norm_ba > 0:
            ba = ba / norm_ba
        nba = np.cross(n, ba)
        norm_nba = np.linalg.norm(nba)
        if norm_nba > 0:
            nba = nba / norm_nba

        ac, bc, rc = a - c, b - c, r - c
        a00, a01 = np.dot(ac, ba), np.dot(bc, ba)
        a10, a11 = np.dot(ac, nba), np.dot(bc, nba)
        b0, b1 = np.dot(rc, ba), np.dot(rc, nba)

        det = a00 * a11 - a01 * a10
        if abs(det) < 1e-12:
            wa = wb = wc = 1.0 / 3.0
        else:
            wa = (a11 * b0 - a01 * b1) / det
            wb = (-a10 * b0 + a00 * b1) / det
            wc = 1.0 - wa - wb

        d = q - (wa * a + wb * b + wc * c)
        return wa, wb, wc, [d[0] * scales[0], d[1] * scales[1], d[2] * scales[2]]

    def _format_delete_verts(self, delete_group):
        if not delete_group or delete_group not in self.human.vertex_groups:
            return ""
        indices = sorted(self.human.vertex_groups[delete_group])
        if not indices:
            return ""
        out = []
        col = 0
        i = 0
        n = len(indices)
        while i < n:
            start = indices[i]
            end = start
            while i + 1 < n and indices[i + 1] == end + 1:
                end = indices[i + 1]
                i += 1
            token = f"{start} - {end}" if end > start else f"{start}"
            out.append(token)
            col += 1
            if col > 8:
                out.append("\n")
                col = 0
            i += 1
        return " ".join(out).replace(" \n ", "\n")
