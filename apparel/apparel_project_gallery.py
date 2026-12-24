# -*- coding: utf-8 -*-
"""
MH2-Style Clickable Thumbnail Browser & Saved Sewing Table Project Manager.
"""

import os
import json
from send2trash import send2trash
from PySide6.QtCore import Qt, QSize, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
    QListWidget, QListWidgetItem, QMessageBox
)

def make_placeholder_thumbnail(title, accent_hex="#f97316"):
    """Generates a clean 128x128 MH2-style thumbnail card when no .png/.thumb exists yet."""
    pm = QPixmap(128, 128)
    pm.fill(QColor("#1e242b"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(QColor(accent_hex))
    p.drawRect(3, 3, 121, 121)
    p.setPen(QColor("#e2e8f0"))
    p.setFont(QFont("Segoe UI", 9, QFont.Bold))
    p.drawText(pm.rect().adjusted(8, 8, -8, -8), Qt.AlignCenter | Qt.TextWordWrap, title)
    p.end()
    return pm

class ApparelProjectGallery(QWidget):
    """Clickable MH2 thumbnail grid for Saved Sewing Projects & Exported Clothes."""
    project_selected = Signal(dict)   # Emits loaded project metadata dict
    save_requested = Signal()         # Emits when user clicks 'Save Project'

    def __init__(self, userdata_dir, parent=None):
        super().__init__(parent)
        self.userdata_dir = userdata_dir
        self._init_ui()

    def _projects_root(self):
        root = os.path.join(self.userdata_dir, "sewing_projects")
        os.makedirs(root, exist_ok=True)
        return root

    def _init_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)

        top_bar = QHBoxLayout()
        btn_save_proj = QPushButton("💾 Save Project + Thumb")
        btn_save_proj.setToolTip("Save current pattern, pins, seams, fabric, and 3D thumbnail")
        btn_save_proj.clicked.connect(self.save_requested.emit)

        btn_refresh = QPushButton("🔄 Refresh")
        btn_refresh.clicked.connect(self.refresh_gallery)

        btn_trash = QPushButton("🗑️")
        btn_trash.setFixedWidth(30)
        btn_trash.setToolTip("Move selected project/garment to Recycle Bin")
        btn_trash.clicked.connect(self._trash_selected)

        top_bar.addWidget(btn_save_proj, 1)
        top_bar.addWidget(btn_refresh)
        top_bar.addWidget(btn_trash)
        lay.addLayout(top_bar)

        self.thumb_list = QListWidget()
        self.thumb_list.setViewMode(QListWidget.IconMode)
        self.thumb_list.setIconSize(QSize(96, 96))
        self.thumb_list.setGridSize(QSize(116, 126))
        self.thumb_list.setResizeMode(QListWidget.Adjust)
        self.thumb_list.setMovement(QListWidget.Static)
        self.thumb_list.setWordWrap(True)
        self.thumb_list.setMinimumHeight(165)
        self.thumb_list.setStyleSheet(
            "QListWidget { background-color: #14181d; border: 1px solid #2d3748; }"
            "QListWidget::item { color: #e2e8f0; padding: 4px; border-radius: 4px; }"
            "QListWidget::item:selected { background-color: #ea580c; color: #ffffff; }"
        )
        self.thumb_list.itemClicked.connect(self._on_item_clicked)
        lay.addWidget(self.thumb_list, 1)

        self.refresh_gallery()

    def refresh_gallery(self):
        self.thumb_list.clear()

        # 1. Scan Saved Sewing Projects (sewing_projects/<name>/project.json)
        proj_root = self._projects_root()
        for folder in sorted(os.listdir(proj_root)):
            pdir = os.path.join(proj_root, folder)
            pjson = os.path.join(pdir, "project.json")
            if not os.path.isfile(pjson):
                continue
            try:
                with open(pjson, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                meta["_kind"] = "project"
                meta["_dir"] = pdir
                thumb_p = os.path.join(pdir, "thumb.png")
                pm = QPixmap(thumb_p) if os.path.isfile(thumb_p) else make_placeholder_thumbnail(meta.get("name", folder), "#f97316")
                item = QListWidgetItem(QIcon(pm), f"🧵 {meta.get('name', folder)}")
                item.setData(Qt.UserRole, meta)
                item.setToolTip(f"Project: {meta.get('name', folder)}\nFabric: {meta.get('fabric', 'Cotton')}")
                self.thumb_list.addItem(item)
            except Exception:
                pass

        # 2. Scan Exported Clothes/Hair/etc. in userdata (e.g., clothes/hm08/<item>/<item>.mhclo)
        for sub in ("clothes", "hair", "eyes", "eyebrows", "eyelashes", "teeth", "tongue"):
            sub_dir = os.path.join(self.userdata_dir, sub)
            if not os.path.isdir(sub_dir):
                continue
            for dirpath, _, filenames in os.walk(sub_dir):
                mhclo_fn = next((fn for fn in filenames if fn.lower().endswith(".mhclo")), None)
                if not mhclo_fn:
                    continue
                stem = os.path.splitext(mhclo_fn)[0]
                obj_p = os.path.join(dirpath, f"{stem}.obj")
                if not os.path.isfile(obj_p):
                    continue
                thumb_p = next(
                    (os.path.join(dirpath, fn) for fn in filenames if fn.lower().endswith((".thumb", ".png", ".jpg"))),
                    ""
                )
                pm = QPixmap(thumb_p) if thumb_p and os.path.isfile(thumb_p) else make_placeholder_thumbnail(stem, "#38bdf8")
                meta = {
                    "_kind": "mhclo",
                    "_dir": dirpath,
                    "name": stem,
                    "subdir": sub,
                    "obj_path": obj_p,
                    "mhclo_path": os.path.join(dirpath, mhclo_fn),
                }
                item = QListWidgetItem(QIcon(pm), stem)
                item.setData(Qt.UserRole, meta)
                item.setToolTip(f"Exported Asset ({sub}): {stem}\nClick to load onto Sewing Table")
                self.thumb_list.addItem(item)

    def _on_item_clicked(self, item):
        meta = item.data(Qt.UserRole)
        if isinstance(meta, dict):
            self.project_selected.emit(meta)

    def _trash_selected(self):
        item = self.thumb_list.currentItem()
        if not item:
            return
        meta = item.data(Qt.UserRole)
        target_dir = meta.get("_dir", "")
        if not target_dir or not os.path.exists(target_dir):
            return
        if QMessageBox.question(
            self, "Move to Recycle Bin?",
            f"Throw away '{meta.get('name', '')}'?\n\n{target_dir}",
            QMessageBox.Yes | QMessageBox.No
        ) == QMessageBox.Yes:
            send2trash(os.path.normpath(target_dir))
            self.refresh_gallery()
