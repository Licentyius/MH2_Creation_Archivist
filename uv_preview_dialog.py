"""
MakeHuman 2 Uv Preview Dialog(to see uv from object)
Contributed by Elvaerwyn_MH2 2026
"""

import os
import sys
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def parse_obj_uvs_from_text(text):
    """Parse UV coordinates (vt) and face UV index loops from OBJ text."""
    uvs = []
    faces = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        tag = next(iter(parts), "")
        if tag == "vt" and len(parts) >= 3:
            _, su, sv, *_ = parts
            try:
                uvs.append((float(su), float(sv)))
            except ValueError:
                pass
        elif tag == "f" and len(parts) >= 4:
            loop = []
            for token in parts[1:]:
                _, sep1, rest = token.partition("/")
                if not sep1:
                    continue
                vt_str, _, _ = rest.partition("/")
                if vt_str:
                    try:
                        idx = int(vt_str)
                        loop.append(idx)
                    except ValueError:
                        pass
            if len(loop) >= 3:
                faces.append(loop)

    # Resolve 1-based and negative OBJ indices after all vt lines are loaded
    n_uv = len(uvs)
    resolved_faces = []
    for loop in faces:
        fixed = []
        for idx in loop:
            ri = (idx - 1) if idx > 0 else (n_uv + idx)
            if 0 <= ri < n_uv:
                fixed.append(ri)
        if len(fixed) >= 3:
            resolved_faces.append(fixed)

    return uvs, resolved_faces



def parse_obj_uvs(obj_path):
    if not obj_path or not os.path.isfile(obj_path):
        return [], []
    with open(obj_path, "r", encoding="utf-8", errors="ignore") as f:
        return parse_obj_uvs_from_text(f.read())


def resolve_asset_obj_and_texture(asset_path):
    """Given a .mhclo, .mhmat, or .obj file, resolve (obj_path, diffuse_texture_path)."""
    if not asset_path or not os.path.isfile(asset_path):
        return None, None

    base_dir = os.path.dirname(asset_path)
    low = asset_path.lower()
    obj_path = asset_path if low.endswith(".obj") else None
    mat_path = asset_path if low.endswith(".mhmat") else None
    tex_path = None

    if low.endswith(".mhclo"):
        with open(asset_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s.startswith("obj_file "):
                    parts = s.split(None, 1)
                    if len(parts) == 2:
                        cand = os.path.join(base_dir, parts.strip())
                        if os.path.isfile(cand):
                            obj_path = cand
                elif s.startswith("material "):
                    parts = s.split(None, 1)
                    if len(parts) == 2:
                        cand = os.path.join(base_dir, parts.strip())
                        if os.path.isfile(cand):
                            mat_path = cand

    if not mat_path and obj_path:
        for fname in sorted(os.listdir(base_dir)):
            if fname.lower().endswith(".mhmat"):
                mat_path = os.path.join(base_dir, fname)
                break

    if mat_path and os.path.isfile(mat_path):
        mat_dir = os.path.dirname(mat_path)
        with open(mat_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s.startswith("diffuseTexture "):
                    parts = s.split(None, 1)
                    if len(parts) == 2:
                        cand = os.path.join(mat_dir, parts.strip())
                        if os.path.isfile(cand):
                            tex_path = cand
                            break

    return obj_path, tex_path


class UVCanvasWidget(QWidget):
    """Blender-style square [0..1] UV wireframe + optional texture backdrop canvas."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(420, 420)
        self.uvs = []
        self.faces = []
        self.bg_pixmap = None
        self.wire_color = QColor("#f69038")
        self.show_texture = True
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self._last_drag = None

    def set_uv_data(self, uvs, faces, texture_path=None, texture_bytes=None):
        self.uvs = uvs
        self.faces = faces
        self.zoom = 1.0
        self.pan = QPointF(0.0, 0.0)
        self.bg_pixmap = None

        if texture_bytes:
            pix = QPixmap()
            if pix.loadFromData(texture_bytes):
                self.bg_pixmap = pix
        elif texture_path and os.path.isfile(texture_path):
            pix = QPixmap(texture_path)
            if not pix.isNull():
                self.bg_pixmap = pix
        self.update()

    def _uv_square_rect(self):
        margin = 18.0
        avail_w = max(64.0, self.width() - margin * 2.0)
        avail_h = max(64.0, self.height() - margin * 2.0)
        side = min(avail_w, avail_h) * self.zoom
        cx = self.width() * 0.5 + self.pan.x()
        cy = self.height() * 0.5 + self.pan.y()
        return QRectF(cx - side * 0.5, cy - side * 0.5, side, side)

    def render_uv_to_painter(self, painter, target_rect, export_mode=False):
        painter.setRenderHint(QPainter.Antialiasing, True)

        if not export_mode:
            painter.fillRect(self.rect(), QColor("#181a1f"))

        if self.bg_pixmap and self.show_texture:
            painter.drawPixmap(target_rect.toRect(), self.bg_pixmap)
            painter.fillRect(target_rect, QColor(0, 0, 0, 75))
        elif not export_mode:
            painter.fillRect(target_rect, QColor("#22252c"))
            cells = 8
            cw = target_rect.width() / cells
            ch = target_rect.height() / cells
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#282c34"))
            for r in range(cells):
                for c in range(cells):
                    if (r + c) % 2 == 0:
                        painter.drawRect(
                            QRectF(
                                target_rect.left() + c * cw,
                                target_rect.top() + r * ch,
                                cw,
                                ch,
                            )
                        )

        if not export_mode:
            painter.setPen(QPen(QColor("#363b46"), 1.0))
            for i in range(1, 8):
                t = i / 8.0
                gx = target_rect.left() + t * target_rect.width()
                gy = target_rect.top() + t * target_rect.height()
                painter.drawLine(QPointF(gx, target_rect.top()), QPointF(gx, target_rect.bottom()))
                painter.drawLine(QPointF(target_rect.left(), gy), QPointF(target_rect.right(), gy))

        painter.setPen(QPen(QColor("#6c7589"), 1.5))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(target_rect)

        if not self.uvs or not self.faces:
            if not export_mode:
                painter.setPen(QColor("#9aa3b2"))
                painter.drawText(target_rect, Qt.AlignCenter, "No UV coordinates found")
            return

        path = QPainterPath()
        n_uv = len(self.uvs)
        x0, y0 = target_rect.left(), target_rect.top()
        w, h = target_rect.width(), target_rect.height()

        for loop in self.faces:
            pts = []
            for idx in loop:
                if 0 <= idx < n_uv:
                    u, v = self.uvs[idx]
                    pts.append(QPointF(x0 + u * w, y0 + (1.0 - v) * h))
            if len(pts) >= 3:
                first_pt, *rest_pts = pts
                path.moveTo(first_pt)
                for pt in rest_pts:
                    path.lineTo(pt)
                path.closeSubpath()

        wire_pen = QPen(self.wire_color, 1.0)
        wire_pen.setCosmetic(True)
        painter.setPen(wire_pen)
        painter.setBrush(QColor(self.wire_color.red(), self.wire_color.green(), self.wire_color.blue(), 28))
        painter.drawPath(path)


    def paintEvent(self, event):
        painter = QPainter(self)
        self.render_uv_to_painter(painter, self._uv_square_rect(), export_mode=False)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else (1.0 / 1.15)
        self.zoom = max(0.25, min(12.0, self.zoom * factor))
        self.update()

    def mousePressEvent(self, event):
        if event.button() in (Qt.LeftButton, Qt.MiddleButton):
            self._last_drag = event.position()

    def mouseMoveEvent(self, event):
        if self._last_drag is not None:
            self.pan += event.position() - self._last_drag
            self._last_drag = event.position()
            self.update()

    def mouseReleaseEvent(self, event):
        self._last_drag = None

    def export_png(self, out_path, size=1024, include_texture=False):
        """Exports a 1024x1024 transparent PNG of the UV wireframe (or wireframe + texture if requested)."""
        img = QImage(size, size, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        painter = QPainter(img)

        saved_show_tex = self.show_texture
        self.show_texture = bool(include_texture)
        self.render_uv_to_painter(painter, QRectF(0, 0, size, size), export_mode=True)
        self.show_texture = saved_show_tex

        painter.end()
        return img.save(out_path, "PNG")

    def export_clean_texture_png(self, tex_out_path):
        """Saves the clean, unmodified diffuse texture image as a separate PNG."""
        if not self.bg_pixmap or self.bg_pixmap.isNull():
            return False
        return self.bg_pixmap.save(tex_out_path, "PNG")

class UVPreviewDialog(QDialog):
    """Pop-out or standalone Blender-style square UV Inspector window."""

    def __init__(self, parent=None, asset_path=None):
        super().__init__(parent)
        self.setWindowTitle("MakeHuman 2 — UV Map Inspector")
        self.resize(620, 680)

        layout = QVBoxLayout(self)
        top = QHBoxLayout()

        self.lbl_info = QLabel("UV Map: No mesh loaded")
        self.btn_open = QPushButton("Open .obj / .mhclo...")
        self.btn_tex = QPushButton("Toggle Texture")
        self.btn_reset = QPushButton("Reset View")
        self.btn_export = QPushButton("Export UV PNG...")

        self.btn_open.clicked.connect(self._browse_asset)
        self.btn_tex.clicked.connect(self._toggle_tex)
        self.btn_reset.clicked.connect(self._reset_view)
        self.btn_export.clicked.connect(self._export_uv)

        top.addWidget(self.lbl_info, 1)
        top.addWidget(self.btn_open)
        top.addWidget(self.btn_tex)
        top.addWidget(self.btn_reset)
        top.addWidget(self.btn_export)
        layout.addLayout(top)

        self.canvas = UVCanvasWidget(self)
        layout.addWidget(self.canvas, 1)

        if asset_path:
            self.load_asset(asset_path)

    def load_asset(self, asset_path):
        obj_path, tex_path = resolve_asset_obj_and_texture(asset_path)
        uvs, faces = parse_obj_uvs(obj_path)
        self.canvas.set_uv_data(uvs, faces, texture_path=tex_path)
        name = os.path.basename(obj_path) if obj_path else os.path.basename(asset_path)
        self.lbl_info.setText(f"{name}  ({len(uvs)} UVs, {len(faces)} faces)")

    def load_from_bytes(self, obj_bytes, tex_bytes=None, label="Mesh"):
        text = obj_bytes.decode("utf-8", errors="ignore") if isinstance(obj_bytes, (bytes, bytearray)) else str(obj_bytes)
        uvs, faces = parse_obj_uvs_from_text(text)
        self.canvas.set_uv_data(uvs, faces, texture_bytes=tex_bytes)
        self.lbl_info.setText(f"{os.path.basename(label)}  ({len(uvs)} UVs, {len(faces)} faces)")

    def _browse_asset(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select MakeHuman Asset or OBJ",
            "",
            "MakeHuman / OBJ Files (*.mhclo *.obj *.mhmat);;All Files (*.*)",
        )
        if path:
            self.load_asset(path)

    def _toggle_tex(self):
        self.canvas.show_texture = not self.canvas.show_texture
        self.canvas.update()

    def _reset_view(self):
        self.canvas.zoom = 1.0
        self.canvas.pan = QPointF(0.0, 0.0)
        self.canvas.update()
    def _export_uv(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export UV Layout & Texture PNGs", "uv_layout.png", "PNG Images (*.png)"
        )
        if not path:
            return

        root, _ = os.path.splitext(path)
        uv_only_path = f"{root}_uv_wireframe.png"
        tex_only_path = f"{root}_texture.png"

        # 1. Always export the pure transparent UV wireframe overlay
        self.canvas.export_png(uv_only_path, size=1024, include_texture=False)

        # 2. If a texture is loaded, export the clean texture as its own separate PNG
        if self.canvas.bg_pixmap and not self.canvas.bg_pixmap.isNull():
            self.canvas.export_clean_texture_png(tex_only_path)
            self.lbl_info.setText(
                f"Saved 2 files: {os.path.basename(uv_only_path)} + {os.path.basename(tex_only_path)}"
            )
        else:
            self.lbl_info.setText(f"Saved transparent UV PNG: {os.path.basename(uv_only_path)}")



def show_uv_preview(parent=None, asset_path=None):
    dlg = UVPreviewDialog(parent=parent, asset_path=asset_path)
    dlg.show()
    return dlg


def show_uv_preview_bytes(parent=None, obj_bytes=None, tex_bytes=None, label="Mesh"):
    dlg = UVPreviewDialog(parent=parent)
    if obj_bytes:
        dlg.load_from_bytes(obj_bytes, tex_bytes=tex_bytes, label=label)
    dlg.show()
    return dlg


if __name__ == "__main__":
    app = QApplication(sys.argv)
    initial_file = sys.argv[1] if len(sys.argv) > 1 else None
    win = UVPreviewDialog(asset_path=initial_file)
    win.show()
    sys.exit(app.exec())
