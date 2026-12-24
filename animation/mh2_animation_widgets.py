import math
import numpy as np
from PySide6.QtCore import Qt, QSize, QPointF, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QBrush, QFont, QPolygonF
from PySide6.QtWidgets import QWidget

from mh2_3d_viewer import MH2MeshViewport
from mh2_anim_prop_core import compute_easing_factor

# =====================================================================
# 1. INTERPOLATION EASING CURVE PREVIEW WIDGET
# =====================================================================
class MiniCurvePreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(110, 110)
        self.curve_type = "Linear"

    def set_curve_type(self, type_name):
        self.curve_type = type_name
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), QColor("#111111"))

        w, h = self.width(), self.height()
        painter.setPen(QPen(QColor("#442200"), 1, Qt.DashLine))
        painter.drawLine(0, h // 2, w, h // 2)
        painter.drawLine(w // 2, 0, w // 2, h)

        painter.setPen(QPen(QColor("#ff9900"), 2))
        last_pt = None
        for x in range(w):
            t = x / max(w - 1, 1)
            yf = compute_easing_factor(t, self.curve_type)
            y = max(5, min(h - 5, h - int(yf * (h - 10)) - 5))
            if last_pt is not None:
                painter.drawLine(last_pt[0], last_pt[1], x, y)
            last_pt = (x, y)

# =====================================================================
# 2. STANDALONE 2D ARCHITECTURAL ROOM FLOOR PLANNER
# =====================================================================
class StandaloneRoomLayoutMap(QWidget):
    coordinatesChanged = Signal(float, float)
    roomResized = Signal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(QSize(250, 250))
        self.setMaximumSize(QSize(340, 340))
        self.prop_x = 0.0
        self.prop_z = 0.0
        self.room_width = 8.0
        self.room_length = 8.0
        self.props_ref = []
        self.selected_prop = None
        self.active_drag_mode = "NONE"
        self.is_dragging = False

    def set_prop_coordinates(self, x, z):
        self.prop_x = float(x)
        self.prop_z = float(z)
        self.update()

    def set_room_dimensions(self, w, l):
        self.room_width = max(1.0, min(100.0, float(w)))
        self.room_length = max(1.0, min(100.0, float(l)))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.5

        painter.setBrush(QBrush(QColor("#0b1d3a")))
        painter.setPen(QPen(QColor("#1e3a8a"), 2))
        painter.drawRect(0, 0, w - 1, h - 1)

        painter.setPen(QPen(QColor("#172554"), 1))
        for i in range(1, 16):
            painter.drawLine(int((w / 16) * i), 0, int((w / 16) * i), h)
            painter.drawLine(0, int((h / 16) * i), w, int((h / 16) * i))

        scale_x = (w - 36) / max(self.room_width, 1.0)
        scale_y = (h - 36) / max(self.room_length, 1.0)
        box_w = self.room_width * scale_x
        box_h = self.room_length * scale_y
        x0, y0 = int(cx - box_w * 0.5), int(cy - box_h * 0.5)
        x1, y1 = int(cx + box_w * 0.5), int(cy + box_h * 0.5)

        painter.setBrush(QBrush(QColor("#0f284f")))
        painter.setPen(QPen(QColor("#38bdf8"), 1.5))
        painter.drawRect(x0, y0, int(box_w), int(box_h))

        # Draggable orange room resize walls
        painter.setPen(QPen(QColor("#f97316"), 3))
        painter.drawLine(x1, y0, x1, y1)
        painter.drawLine(x0, y1, x1, y1)

        # Character center stage marker
        painter.setBrush(QBrush(QColor("#3b82f6")))
        painter.setPen(QPen(QColor("#ffffff"), 1.5))
        painter.drawEllipse(int(cx) - 5, int(cy) - 5, 10, 10)

        # Draw all active props on the floor plan
        for prop in self.props_ref:
            if not getattr(prop, "visible", True):
                continue
            px, pz = float(prop.position[0]), float(prop.position[2])
            ox = cx + px * scale_x
            oz = cy + pz * scale_y
            sw = max(12.0, float(prop.scale[0]) * scale_x)
            sh = max(12.0, float(prop.scale[2]) * scale_y)

            is_sel = (prop is self.selected_prop)
            painter.setPen(QPen(QColor("#f97316" if is_sel else "#38bdf8"), 2.0 if is_sel else 1.2))
            painter.setBrush(QBrush(QColor(249, 115, 22, 80) if is_sel else QColor(56, 189, 248, 35)))

            painter.save()
            painter.translate(ox, oz)
            painter.rotate(-float(prop.rotation[1]))
            painter.drawRect(int(-sw * 0.5), int(-sh * 0.5), int(sw), int(sh))
            painter.setPen(QPen(QColor("#f97316"), 2))
            painter.drawLine(0, 0, 0, int(-sh * 0.7))
            painter.restore()

        painter.setPen(QColor("#7dd3fc"))
        painter.setFont(QFont("Consolas", 8))
        painter.drawText(8, h - 8, f"Room: {self.room_width:.1f}m x {self.room_length:.1f}m | Prop: ({self.prop_x:.2f}, {self.prop_z:.2f})")

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        self.is_dragging = True
        pos = event.position()
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.5
        scale_x = (w - 36) / max(self.room_width, 1.0)
        scale_y = (h - 36) / max(self.room_length, 1.0)
        x1 = cx + self.room_width * scale_x * 0.5
        y1 = cy + self.room_length * scale_y * 0.5

        if abs(pos.x() - x1) < 14:
            self.active_drag_mode = "WALL_W"
        elif abs(pos.y() - y1) < 14:
            self.active_drag_mode = "WALL_L"
        else:
            self.active_drag_mode = "PROP"
        self._handle_drag(pos)

    def mouseMoveEvent(self, event):
        if self.is_dragging:
            self._handle_drag(event.position())

    def mouseReleaseEvent(self, event):
        self.is_dragging = False
        self.active_drag_mode = "NONE"

    def _handle_drag(self, pos):
        w, h = self.width(), self.height()
        cx, cy = w * 0.5, h * 0.5
        scale_x = (w - 36) / max(self.room_width, 1.0)
        scale_y = (h - 36) / max(self.room_length, 1.0)

        if self.active_drag_mode == "WALL_W":
            raw_w = abs((pos.x() - cx) / max(scale_x, 1e-4)) * 2.0
            self.room_width = max(2.0, min(100.0, round(raw_w * 2.0) / 2.0))
            self.roomResized.emit(self.room_width, self.room_length)
        elif self.active_drag_mode == "WALL_L":
            raw_l = abs((pos.y() - cy) / max(scale_y, 1e-4)) * 2.0
            self.room_length = max(2.0, min(100.0, round(raw_l * 2.0) / 2.0))
            self.roomResized.emit(self.room_width, self.room_length)
        elif self.active_drag_mode == "PROP":
            wx = round(((pos.x() - cx) / max(scale_x, 1e-4)) * 4.0) / 4.0
            wz = round(((pos.y() - cy) / max(scale_y, 1e-4)) * 4.0) / 4.0
            hw, hl = self.room_width * 0.5, self.room_length * 0.5
            self.prop_x = max(-hw, min(hw, wx))
            self.prop_z = max(-hl, min(hl, wz))
            self.coordinatesChanged.emit(self.prop_x, self.prop_z)
        self.update()

# =====================================================================
# 3. 3D STAGE VIEWPORT WITH SKELETON & PROP OVERLAYS
# =====================================================================
class AnimatedStageViewport(MH2MeshViewport):
    """Extends MH2MeshViewport with Diamond/Stick Skeleton & Floor Grid rendering."""
    def __init__(self, label="3D Animation & Prop Stage", yaw=0.45, pitch=0.22):
        super().__init__(label, yaw, pitch)
        self.skeleton_lines = []    # List of ((x0,y0,z0), (x1,y1,z1), color_rgba, is_control)
        self.show_skeleton = True
        self.diamond_skeleton = True
        self.show_floor_grid = True
        self.floor_size = 8.0
        self.norm_center = (0.0, 0.0, 0.0)
        self.norm_scale = 1.0

    def set_normalization_params(self, center, scale):
        self.norm_center = center
        self.norm_scale = scale

    def _to_norm_pts(self, raw_pts):
        if not raw_pts:
            return []
        cx, cy, cz = self.norm_center
        s = self.norm_scale
        return [((x - cx) * s, (y - cy) * s, (z - cz) * s) for (x, y, z) in raw_pts]

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isVisible():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, not self._is_dragging)
        w, h = self.width(), self.height()
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        scale = min(w, h) * 0.38 * self.zoom
        cx, center_y = w * 0.5, h * 0.52

        # 1. Draw Floor Grid at bottom of normalized character
        if self.show_floor_grid:
            floor_y = -0.88
            half = min(3.5, self.floor_size * 0.25)
            steps = 8
            grid_pts = []
            for i in range(steps + 1):
                t = -half + (2.0 * half * i) / steps
                grid_pts.append((t, floor_y, -half))
                grid_pts.append((t, floor_y, half))
                grid_pts.append((-half, floor_y, t))
                grid_pts.append((half, floor_y, t))
            g_proj, _ = self._project_points(grid_pts, cy, sy, cp, sp, scale, cx, center_y)
            painter.setPen(QPen(QColor(70, 90, 115, 110), 1.0))
            for i in range(0, len(g_proj), 2):
                painter.drawLine(g_proj[i], g_proj[i + 1])

        # 2. Draw Skeleton Overlay (Stick or Diamond Bones)
        if self.show_skeleton and self.skeleton_lines:
            raw_endpoints = []
            for p0, p1, _, _ in self.skeleton_lines:
                raw_endpoints.append(p0)
                raw_endpoints.append(p1)
            norm_pts = self._to_norm_pts(raw_endpoints)
            s_proj, _ = self._project_points(norm_pts, cy, sy, cp, sp, scale, cx, center_y)

            for idx, (_, _, rgba, is_ctrl) in enumerate(self.skeleton_lines):
                a = s_proj[idx * 2]
                b = s_proj[idx * 2 + 1]
                r, g, bl = int(rgba[0] * 255), int(rgba[1] * 255), int(rgba[2] * 255)
                col = QColor("#facc15") if is_ctrl else QColor(r, g, bl, 230)

                if self.diamond_skeleton:
                    dx, dy = b.x() - a.x(), b.y() - a.y()
                    length = math.hypot(dx, dy)
                    if length > 3.0:
                        ux, uy = dx / length, dy / length
                        px, py = -uy * min(6.0, length * 0.18), ux * min(6.0, length * 0.18)
                        mid = QPointF(a.x() + dx * 0.22, a.y() + dy * 0.22)
                        diamond = QPolygonF([a, QPointF(mid.x() + px, mid.y() + py), b, QPointF(mid.x() - px, mid.y() - py)])
                        painter.setPen(QPen(col, 1.3))
                        painter.setBrush(QBrush(QColor(col.red(), col.green(), col.blue(), 65)))
                        painter.drawPolygon(diamond)
                    else:
                        painter.setPen(QPen(col, 2.0))
                        painter.drawLine(a, b)
                else:
                    painter.setPen(QPen(col, 2.2))
                    painter.drawLine(a, b)

                painter.setBrush(QBrush(QColor("#ffffff")))
                painter.setPen(Qt.NoPen)
                painter.drawEllipse(a, 2.5, 2.5)
