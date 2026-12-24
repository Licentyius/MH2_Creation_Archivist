# -*- coding: utf-8 -*-
"""
Separate 2D Pattern Drafting Table, Separate UV Layout Viewer, and Fast 3D Delete-Brush Viewport.
"""

import math
import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QPainter, QPen, QBrush, QColor, QPolygonF, QFont
from PySide6.QtWidgets import QWidget

from ui.mh2_3d_viewer import MH2MeshViewport
from ui.uv_preview_dialog import UVCanvasWidget

def triangulate_polygon_2d(pts):
    """Pure-Python ear-clipping triangulation for closed 2D pattern polygons."""
    n = len(pts)
    if n < 3:
        return []

    def area2(poly):
        a = 0.0
        for i in range(len(poly)):
            x1, y1 = poly[i]
            x2, y2 = poly[(i + 1) % len(poly)]
            a += x1 * y2 - x2 * y1
        return a

    idxs = list(range(n))
    if area2(pts) < 0:
        idxs.reverse()

    def point_in_tri(px, py, ax, ay, bx, by, cx, cy):
        d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
        d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
        d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
        return not (((d1 < 0) or (d2 < 0) or (d3 < 0)) and ((d1 > 0) or (d2 > 0) or (d3 > 0)))

    tris = []
    guard = 0
    while len(idxs) > 3 and guard < n * n:
        guard += 1
        ear_found = False
        m = len(idxs)
        for i in range(m):
            ip, ic, inx = idxs[(i - 1) % m], idxs[i], idxs[(i + 1) % m]
            ax, ay = pts[ip]
            bx, by = pts[ic]
            cx, cy = pts[inx]
            if (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) <= 1e-9:
                continue
            if any(
                o not in (ip, ic, inx) and point_in_tri(pts[o][0], pts[o][1], ax, ay, bx, by, cx, cy)
                for o in idxs
            ):
                continue
            tris.append((ip, ic, inx))
            idxs.pop(i)
            ear_found = True
            break
        if not ear_found:
            break

    if len(idxs) == 3:
        tris.append((idxs[0], idxs[1], idxs[2]))
    return tris

def subdivide_pattern_mesh(uv_pts, tris, passes=2):
    """Subdivides a 2D pattern triangle mesh so it drapes smoothly on the 3D mannequin."""
    pts = list(uv_pts)
    faces = list(tris)
    for _ in range(passes):
        edge_mid = {}
        new_faces = []

        def get_mid(a, b):
            key = (min(a, b), max(a, b))
            if key not in edge_mid:
                edge_mid[key] = len(pts)
                pts.append((0.5 * (pts[a][0] + pts[b][0]), 0.5 * (pts[a][1] + pts[b][1])))
            return edge_mid[key]

        for i0, i1, i2 in faces:
            m01, m12, m20 = get_mid(i0, i1), get_mid(i1, i2), get_mid(i2, i0)
            new_faces.extend([(i0, m01, m20), (i1, m12, m01), (i2, m20, m12), (m01, m12, m20)])
        faces = new_faces
    return pts, faces

# =====================================================================
# 1. SEPARATE 2D PATTERN DRAFTING, PINNING & SEAM STITCHING TABLE (TOP)
# =====================================================================
class PatternDraftingTableWidget(QWidget):
    """Clean 2D Sewing Table (Top Pane): Pattern silhouette, Pin Points & Seam Bridges."""
    seam_added = Signal(int)
    pattern_drawn = Signal(list, list)
    pins_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(180)
        self.setMouseTracking(True)
        self.tool_mode = "VIEW"       # "VIEW", "DRAW", "PIN", "STITCH"
        self.fabric_hex = "#94a3b8"

        self.pts_2d = []              # [(u, v), ...]
        self.poly_loops = []          # [[idx0, idx1, idx2], ...]
        self.boundary_edges = []      # [(u0, u1, v0, v1), ...]
        self.draft_points = []
        self._draft_cursor = None

        self.pinned_uv_indices = set()
        self.pinned_vert_indices = set()
        self._uv_to_vert = {}

        self.pending_edge = None
        self.seam_pairs = []
        self.hover_edge = None

    def set_fabric_color(self, hex_color):
        self.fabric_hex = hex_color or "#94a3b8"
        self.update()

    def set_pattern_data(self, uvs, uv_faces, raw_faces):
        self.pts_2d = list(uvs) if uvs else []
        self.poly_loops = list(uv_faces) if uv_faces else []
        self.pending_edge = None
        self.seam_pairs.clear()
        self.hover_edge = None
        self.boundary_edges.clear()
        self.pinned_uv_indices.clear()
        self.pinned_vert_indices.clear()
        self._uv_to_vert.clear()

        if not self.pts_2d or not self.poly_loops or len(self.poly_loops) != len(raw_faces):
            self.update()
            return

        edge_counts = {}
        edge_vert_map = {}
        for f_uv, (f_v, _) in zip(self.poly_loops, raw_faces):
            n = len(f_uv)
            for i in range(n):
                u0, u1 = f_uv[i], f_uv[(i + 1) % n]
                v0, v1 = f_v[i], f_v[(i + 1) % n]
                self._uv_to_vert[u0] = v0
                key = (min(u0, u1), max(u0, u1))
                edge_counts[key] = edge_counts.get(key, 0) + 1
                edge_vert_map[key] = (u0, u1, v0, v1)

        for key, count in edge_counts.items():
            if count == 1:
                self.boundary_edges.append(edge_vert_map[key])
        self.update()

    def _board_rect(self):
        w, h = self.width(), self.height()
        side = max(40.0, min(w - 24.0, h - 28.0))
        return QRectF((w - side) * 0.5, (h - side) * 0.5 + 8.0, side, side)

    def _uv_to_screen(self, u, v, rect):
        return QPointF(rect.left() + u * rect.width(), rect.top() + (1.0 - v) * rect.height())

    def _screen_to_uv(self, pos, rect):
        u = (pos.x() - rect.left()) / max(rect.width(), 1.0)
        v = 1.0 - (pos.y() - rect.top()) / max(rect.height(), 1.0)
        return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))

    def _find_nearest_vertex(self, pos, max_dist=14.0):
        if not self.pts_2d:
            return None
        rect = self._board_rect()
        best_i, best_d = None, max_dist
        for i, (u, v) in enumerate(self.pts_2d):
            pt = self._uv_to_screen(u, v, rect)
            d = math.hypot(pos.x() - pt.x(), pos.y() - pt.y())
            if d < best_d:
                best_d, best_i = d, i
        return best_i

    def _find_nearest_boundary(self, pos, max_dist=14.0):
        if not self.boundary_edges or not self.pts_2d:
            return None
        rect = self._board_rect()
        best_e, best_d = None, max_dist
        px, py = pos.x(), pos.y()
        for edge in self.boundary_edges:
            u0_i, u1_i, _, _ = edge
            if u0_i >= len(self.pts_2d) or u1_i >= len(self.pts_2d):
                continue
            p0 = self._uv_to_screen(*self.pts_2d[u0_i], rect)
            p1 = self._uv_to_screen(*self.pts_2d[u1_i], rect)
            dx, dy = p1.x() - p0.x(), p1.y() - p0.y()
            l2 = dx * dx + dy * dy
            t = 0.0 if l2 < 1e-6 else max(0.0, min(1.0, ((px - p0.x()) * dx + (py - p0.y()) * dy) / l2))
            d = math.hypot(px - (p0.x() + t * dx), py - (p0.y() + t * dy))
            if d < best_d:
                best_d, best_e = d, edge
        return best_e

    def finish_drawn_pattern(self):
        if len(self.draft_points) < 3:
            self.draft_points.clear()
            self.update()
            return
        tris = triangulate_polygon_2d(self.draft_points)
        if tris:
            sub_uvs, sub_tris = subdivide_pattern_mesh(self.draft_points, tris, passes=2)
            self.draft_points.clear()
            self.pattern_drawn.emit(sub_uvs, sub_tris)
        else:
            self.draft_points.clear()
        self.update()

    def mouseMoveEvent(self, event):
        rect = self._board_rect()
        if self.tool_mode == "DRAW":
            self._draft_cursor = self._screen_to_uv(event.position(), rect)
            self.update()
        elif self.tool_mode == "STITCH":
            self.hover_edge = self._find_nearest_boundary(event.position())
            self.update()

    def mousePressEvent(self, event):
        rect = self._board_rect()
        if self.tool_mode == "DRAW":
            if event.button() == Qt.LeftButton:
                uv_pt = self._screen_to_uv(event.position(), rect)
                if len(self.draft_points) >= 3:
                    p0 = self._uv_to_screen(*self.draft_points[0], rect)
                    if math.hypot(event.position().x() - p0.x(), event.position().y() - p0.y()) < 14.0:
                        self.finish_drawn_pattern()
                        return
                self.draft_points.append(uv_pt)
                self.update()
            elif event.button() == Qt.RightButton:
                self.finish_drawn_pattern()
        elif self.tool_mode == "PIN" and event.button() == Qt.LeftButton:
            hit = self._find_nearest_vertex(event.position())
            if hit is not None:
                v_idx = self._uv_to_vert.get(hit, hit)
                if hit in self.pinned_uv_indices:
                    self.pinned_uv_indices.remove(hit)
                    self.pinned_vert_indices.discard(v_idx)
                else:
                    self.pinned_uv_indices.add(hit)
                    self.pinned_vert_indices.add(v_idx)
                self.pins_changed.emit(len(self.pinned_vert_indices))
                self.update()
        elif self.tool_mode == "STITCH" and event.button() == Qt.LeftButton:
            hit = self._find_nearest_boundary(event.position())
            if hit is not None:
                if self.pending_edge is None:
                    self.pending_edge = hit
                elif self.pending_edge != hit:
                    self.seam_pairs.append((self.pending_edge, hit))
                    self.pending_edge = None
                    self.seam_added.emit(len(self.seam_pairs))
                else:
                    self.pending_edge = None
                self.update()

    def mouseDoubleClickEvent(self, event):
        if self.tool_mode == "DRAW":
            self.finish_drawn_pattern()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#12171d"))

        rect = self._board_rect()
        # Cutting mat grid
        painter.setPen(QPen(QColor("#1e293b"), 1))
        for i in range(9):
            x = rect.left() + (rect.width() * i) / 8.0
            y = rect.top() + (rect.height() * i) / 8.0
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        painter.setPen(QPen(QColor("#334155"), 1.5))
        painter.drawRect(rect)

        # Fabric-colored pattern silhouette fill (clean, no messy internal UV mesh lines)
        if self.pts_2d and self.poly_loops:
            fill_col = QColor(self.fabric_hex)
            fill_col.setAlpha(95)
            painter.setBrush(QBrush(fill_col))
            painter.setPen(Qt.NoPen)
            n_pts = len(self.pts_2d)
            for loop in self.poly_loops:
                if all(0 <= idx < n_pts for idx in loop):
                    painter.drawPolygon(QPolygonF([self._uv_to_screen(*self.pts_2d[i], rect) for i in loop]))

            # Pattern outer seam border
            border_col = QColor("#38bdf8") if self.tool_mode == "STITCH" else QColor(self.fabric_hex).lighter(140)
            painter.setPen(QPen(border_col, 2.0))
            for u0_i, u1_i, _, _ in self.boundary_edges:
                if u0_i < n_pts and u1_i < n_pts:
                    painter.drawLine(self._uv_to_screen(*self.pts_2d[u0_i], rect), self._uv_to_screen(*self.pts_2d[u1_i], rect))

        # In-progress freehand pattern polygon
        if self.draft_points:
            painter.setPen(QPen(QColor("#22c55e"), 2.2))
            painter.setBrush(QColor(34, 197, 94, 55))
            poly_pts = [self._uv_to_screen(u, v, rect) for (u, v) in self.draft_points]
            if self._draft_cursor:
                poly_pts.append(self._uv_to_screen(*self._draft_cursor, rect))
            painter.drawPolygon(QPolygonF(poly_pts))
            for idx, pt in enumerate(poly_pts[:len(self.draft_points)]):
                painter.setBrush(QColor("#facc15") if idx == 0 else QColor("#22c55e"))
                painter.drawEllipse(pt, 5.0 if idx == 0 else 3.5, 5.0 if idx == 0 else 3.5)

        if self.pending_edge and self.pts_2d:
            u0_i, u1_i, _, _ = self.pending_edge
            painter.setPen(QPen(QColor("#facc15"), 3.5))
            painter.drawLine(self._uv_to_screen(*self.pts_2d[u0_i], rect), self._uv_to_screen(*self.pts_2d[u1_i], rect))

        if self.tool_mode == "STITCH" and self.hover_edge and self.pts_2d:
            u0_i, u1_i, _, _ = self.hover_edge
            painter.setPen(QPen(QColor("#ffffff"), 3.0))
            painter.drawLine(self._uv_to_screen(*self.pts_2d[u0_i], rect), self._uv_to_screen(*self.pts_2d[u1_i], rect))

        # Stitched seam bridges
        if self.pts_2d and self.seam_pairs:
            painter.setPen(QPen(QColor("#f43f5e"), 1.8, Qt.DashLine))
            for edge_a, edge_b in self.seam_pairs:
                a0, a1 = self._uv_to_screen(*self.pts_2d[edge_a[0]], rect), self._uv_to_screen(*self.pts_2d[edge_a[1]], rect)
                b0, b1 = self._uv_to_screen(*self.pts_2d[edge_b[0]], rect), self._uv_to_screen(*self.pts_2d[edge_b[1]], rect)
                if math.hypot(a0.x() - b0.x(), a0.y() - b0.y()) <= math.hypot(a0.x() - b1.x(), a0.y() - b1.y()):
                    painter.drawLine(a0, b0)
                    painter.drawLine(a1, b1)
                else:
                    painter.drawLine(a0, b1)
                    painter.drawLine(a1, b0)

        # Pin points
        if self.pts_2d and self.pinned_uv_indices:
            painter.setPen(QPen(QColor("#000000"), 1.2))
            painter.setBrush(QBrush(QColor("#f59e0b")))
            for u_idx in self.pinned_uv_indices:
                if u_idx < len(self.pts_2d):
                    painter.drawEllipse(self._uv_to_screen(*self.pts_2d[u_idx], rect), 5.0, 5.0)

        painter.setPen(QColor("#94a3b8"))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(8, 14, f"2D Sewing Table | Mode: {self.tool_mode} | Pins: {len(self.pinned_vert_indices)} | Seams: {len(self.seam_pairs)}")

# =====================================================================
# 2. SEPARATE UV MAP INSPECTOR WIDGET (BOTTOM)
# =====================================================================
class DedicatedUVMapWidget(UVCanvasWidget):
    """Separate UV Layout Viewer (Bottom Pane) so UV islands never overlap the Sewing Table."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(160)

# =====================================================================
# 3. FAST 3D VIEWPORT WITH DELETE-GROUP BRUSH & FABRIC TINT
# =====================================================================
class InteractiveApparelViewport(MH2MeshViewport):
    """High-speed 3D viewport with NumPy brush painting & solid crimson face highlighting."""
    delete_verts_changed = Signal(int)

    def __init__(self, label="3D View", yaw=0.45, pitch=0.25):
        super().__init__(label, yaw, pitch)
        self.brush_mode = False
        self.erase_mode = False
        self.brush_radius = 26.0
        self.delete_verts = set()
        self.garment_tint = QColor("#86efac")
        self._brush_cursor = None
        self._is_painting = False
        self._cached_proj_xy = None
        self._cached_rot_z = None
        self._cache_key = None
        self.setMouseTracking(True)

    def set_garment_tint(self, hex_color):
        self.garment_tint = QColor(hex_color or "#86efac")
        self.update()

    def _invalidate_cache(self):
        self._cache_key = None

    def set_mesh(self, verts, uvs, faces, tex_image=None, body_verts=None, body_faces=None):
        self._invalidate_cache()
        super().set_mesh(verts, uvs, faces, tex_image, body_verts, body_faces)

    def set_angles(self, yaw, pitch, zoom=1.0):
        self._invalidate_cache()
        super().set_angles(yaw, pitch, zoom)

    def wheelEvent(self, event):
        self._invalidate_cache()
        super().wheelEvent(event)

    def _get_body_screen_cache(self):
        if not self.body_verts:
            return None, None
        key = (self.width(), self.height(), round(self.yaw, 5), round(self.pitch, 5), round(self.zoom, 5), len(self.body_verts))
        if self._cache_key == key and self._cached_proj_xy is not None:
            return self._cached_proj_xy, self._cached_rot_z

        w, h = self.width(), self.height()
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        scale = min(w, h) * 0.38 * self.zoom
        cx, center_y = w * 0.5, h * 0.52

        pts = np.asarray(self.body_verts, dtype=np.float64)
        x, y, z = pts[:, 0], pts[:, 1], pts[:, 2]
        rx = x * cy - z * sy
        rz = x * sy + z * cy
        ry = y * cp - rz * sp
        rz2 = y * sp + rz * cp
        persp = 3.2 / np.maximum(0.5, 3.2 - rz2)

        self._cached_proj_xy = np.column_stack((cx + rx * scale * persp, center_y - ry * scale * persp))
        self._cached_rot_z = rz2
        self._cache_key = key
        return self._cached_proj_xy, self._cached_rot_z

    def _paint_body_at(self, pos, erase=False):
        proj_xy, rot_z = self._get_body_screen_cache()
        if proj_xy is None:
            return
        dx = proj_xy[:, 0] - pos.x()
        dy = proj_xy[:, 1] - pos.y()
        mask = (rot_z >= -0.05) & ((dx * dx + dy * dy) <= (self.brush_radius * self.brush_radius))
        hits = np.nonzero(mask)[0]
        if len(hits) == 0:
            return
        before = len(self.delete_verts)
        if erase:
            self.delete_verts.difference_update(hits.tolist())
        else:
            self.delete_verts.update(hits.tolist())
        if len(self.delete_verts) != before:
            self.delete_verts_changed.emit(len(self.delete_verts))
            self.update()

    def mousePressEvent(self, event):
        if self.brush_mode and event.button() == Qt.LeftButton:
            self._is_painting = True
            self.fast_mode = True
            self._brush_cursor = event.position()
            self._paint_body_at(event.position(), erase=self.erase_mode or bool(event.modifiers() & Qt.ShiftModifier))
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.brush_mode:
            self._brush_cursor = event.position()
            if self._is_painting and (event.buttons() & Qt.LeftButton):
                self._paint_body_at(event.position(), erase=self.erase_mode or bool(event.modifiers() & Qt.ShiftModifier))
            else:
                self.update()
            return
        if self._last_pos is not None:
            self._invalidate_cache()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._is_painting:
            self._is_painting = False
            self.fast_mode = False
            self.update()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        low_detail = self._is_dragging or self._is_painting or self.fast_mode
        painter.setRenderHint(QPainter.Antialiasing, not low_detail)
        w, h = self.width(), self.height()
        painter.fillRect(0, 0, w, h, QColor("#181818"))

        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        scale = min(w, h) * 0.38 * self.zoom
        cx, center_y = w * 0.5, h * 0.52

        b_proj, b_z = self._project_points(self.body_verts, cy, sy, cp, sp, scale, cx, center_y)
        m_proj, m_z = self._project_points(self.verts, cy, sy, cp, sp, scale, cx, center_y)

        render_tris = []
        del_set = self.delete_verts

        def _collect(proj_pts, z_list, face_list, norm_list, is_body):
            v_len = len(proj_pts)
            for ((i0, i1, i2), _), (nx0, ny0, nz0) in zip(face_list, norm_list):
                if i0 >= v_len or i1 >= v_len or i2 >= v_len:
                    continue
                rx = nx0 * cy - nz0 * sy
                rz = nx0 * sy + nz0 * cy
                ry = ny0 * cp - rz * sp
                rz2 = ny0 * sp + rz * cp
                if rz2 < 0.0:
                    rx, ry, rz2 = -rx, -ry, -rz2
                light = min(1.25, 0.32 + max(0.0, rx * 0.35 + ry * 0.55 + rz2 * 0.76) * 0.78)
                avg_z = (z_list[i0] + z_list[i1] + z_list[i2]) * 0.3333
                is_deleted = is_body and bool(del_set) and (i0 in del_set or i1 in del_set or i2 in del_set)
                render_tris.append((avg_z, is_body, is_deleted, i0, i1, i2, light))

        _collect(b_proj, b_z, self.body_faces, self._body_normals, True)
        _collect(m_proj, m_z, self.faces, self._face_normals, False)
        render_tris.sort(key=lambda t: t[0])

        tr, tg, tb = self.garment_tint.red(), self.garment_tint.green(), self.garment_tint.blue()

        for (_, is_body, is_deleted, i0, i1, i2, light) in render_tris:
            pts = b_proj if is_body else m_proj
            poly = QPolygonF([pts[i0], pts[i1], pts[i2]])
            if self.wireframe:
                col = QColor("#ef4444") if is_deleted else (QColor("#666666") if is_body else self.garment_tint)
                painter.setPen(QPen(col, 0.8))
                painter.setBrush(Qt.NoBrush)
                painter.drawPolygon(poly)
                continue

            if is_body:
                if is_deleted:
                    col = QColor(min(255, int(130 + light * 115)), int(22 + light * 25), int(22 + light * 25))
                else:
                    shade = min(195, int(50 + light * 105))
                    col = QColor(shade, int(shade * 0.96), int(shade * 0.94))
                painter.setPen(QPen(col, 0.6) if not low_detail else Qt.NoPen)
                painter.setBrush(QBrush(col))
                painter.drawPolygon(poly)
            else:
                alpha = 145 if self.brush_mode else 255
                col = QColor(min(255, int(tr * light)), min(255, int(tg * light)), min(255, int(tb * light)), alpha)
                painter.setPen(QPen(QColor(20, 30, 35, 110), 0.5) if not low_detail else Qt.NoPen)
                painter.setBrush(QBrush(col))
                painter.drawPolygon(poly)

        if self.brush_mode and self._brush_cursor is not None:
            ring_col = QColor("#38bdf8") if self.erase_mode else QColor("#ef4444")
            painter.setPen(QPen(ring_col, 2.0, Qt.DashLine))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(self._brush_cursor, self.brush_radius, self.brush_radius)

        painter.setPen(QColor("#CCCCCC"))
        painter.drawText(8, 16, f"{self.view_label} | Delete Verts: {len(self.delete_verts)}")
