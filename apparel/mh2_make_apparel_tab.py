# -*- coding: utf-8 -*-
"""
Slim Controller for MH2 Standalone MakeApparel & Sewing Studio.
Wires apparel_fabrics, apparel_project_gallery, apparel_sewing_widgets, and make_apparel_core.
"""

import os
import json
import math
import numpy as np
from scipy.spatial import cKDTree
from send2trash import send2trash
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QPushButton, QLabel,
    QLineEdit, QComboBox, QCheckBox, QSpinBox, QGroupBox, QFileDialog,
    QMessageBox, QSplitter, QTextEdit, QTabWidget, QSlider, QScrollArea
)

from core.mh2_standalone_core import get_app_folder
from ui.mh2_3d_viewer import parse_obj_raw, normalize_verts, build_procedural_mannequin
from ui.uv_preview_dialog import parse_obj_uvs
from apparel.make_apparel_core import StandaloneMesh, ApparelSanityChecker, StandaloneMakeApparel
from apparel.apparel_fabrics import FABRIC_PRESETS, generate_fabric_mhmat
from apparel.apparel_project_gallery import ApparelProjectGallery
from apparel.apparel_sewing_widgets import (
    PatternDraftingTableWidget, DedicatedUVMapWidget, InteractiveApparelViewport
)

class MH2MakeApparelTab(QWidget):
    """Modular Make Apparel, Fabric Physics & 2D/3D Sewing Studio Tab."""

    DEFAULT_MH2_TAGS = {
        "Gender-Age": ["male", "female", "unisex", "child", "baby"],
        "Era": ["contemporary", "future", "past", "medieval", "victorian"],
        "Genre": ["realistic", "comic", "fantasy", "sci-fi", "historical"],
        "Garment-Type": ["shirt", "t-shirt", "pants", "shorts", "skirt", "dress", "jacket", "coat", "shoes", "boots", "gloves", "hat"],
        "Fantasy-Parts": ["wings", "tail", "fishtail", "horns", "elf-ears"],
    }

    def __init__(self, mh_glob, app_dir="."):
        super().__init__()
        self.mh_glob = mh_glob
        self.app_dir = app_dir
        self.human_mesh = None
        self.clothes_mesh = None
        self.active_garment_verts = []
        self.active_garment_faces = []
        self.active_garment_uvs = []
        self.last_exported_dir = None
        self.tags_catalog = {}
        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        splitter = QSplitter(Qt.Horizontal)

        # =========================================================
        # LEFT PANE: Bundled Bases, Sewing Table, Fabrics & Projects
        # =========================================================
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_pane = QWidget()
        left_lay = QVBoxLayout(left_pane)
        left_lay.setContentsMargins(0, 0, 4, 0)
        left_lay.setSpacing(6)

        # 1. Base Human & Garment Inputs
        file_grp = QGroupBox("1. Base Human, Helpers & Garment")
        file_grid = QGridLayout(file_grp)
        file_grid.setSpacing(4)

        self.bundled_base_combo = QComboBox()
        self.bundled_base_combo.currentIndexChanged.connect(self._on_bundled_base_selected)
        btn_rescan = QPushButton("🔄 Scan")
        btn_rescan.setFixedWidth(64)
        btn_rescan.clicked.connect(self._populate_bundled_bases)

        file_grid.addWidget(QLabel("Bundled Base:"), 0, 0)
        file_grid.addWidget(self.bundled_base_combo, 0, 1, 1, 2)
        file_grid.addWidget(btn_rescan, 0, 3)

        self.human_obj_edit = QLineEdit()
        btn_h_obj = QPushButton("...")
        btn_h_obj.setFixedWidth(28)
        btn_h_obj.clicked.connect(lambda: self._pick_file(self.human_obj_edit, "OBJ (*.obj)", self._on_base_loaded))
        btn_h_clr = QPushButton("✕")
        btn_h_clr.setFixedWidth(26)
        btn_h_clr.clicked.connect(lambda: (self.human_obj_edit.clear(), setattr(self, "human_mesh", None), self._refresh_3d_preview()))

        self.config_edit = QLineEdit()
        btn_cfg = QPushButton("...")
        btn_cfg.setFixedWidth(28)
        btn_cfg.clicked.connect(lambda: self._pick_file(self.config_edit, "Config (*.config)", self._on_config_loaded))
        btn_cfg_clr = QPushButton("✕")
        btn_cfg_clr.setFixedWidth(26)
        btn_cfg_clr.clicked.connect(self.config_edit.clear)

        helper_row = QHBoxLayout()
        self.helper_combo = QComboBox()
        self.helper_combo.addItems(["SKIRT", "TIGHTS", "HAIR", "WINGS", "EARS", "FISHTAIL", "TAIL"])
        btn_ext_h = QPushButton("Extract Helper")
        btn_ext_h.clicked.connect(self._extract_helper_clicked)
        btn_del_h = QPushButton("Delete Helpers")
        btn_del_h.clicked.connect(self._delete_helpers_clicked)
        helper_row.addWidget(self.helper_combo)
        helper_row.addWidget(btn_ext_h)
        helper_row.addWidget(btn_del_h)

        self.clothes_obj_edit = QLineEdit()
        btn_c_obj = QPushButton("...")
        btn_c_obj.setFixedWidth(28)
        btn_c_obj.clicked.connect(lambda: self._pick_file(self.clothes_obj_edit, "OBJ (*.obj)", self._on_garment_file_loaded))
        btn_c_clr = QPushButton("✕")
        btn_c_clr.setFixedWidth(26)
        btn_c_clr.clicked.connect(self._discard_garment)

        file_grid.addWidget(QLabel("Base (.obj):"), 1, 0)
        file_grid.addWidget(self.human_obj_edit, 1, 1)
        file_grid.addWidget(btn_h_obj, 1, 2)
        file_grid.addWidget(btn_h_clr, 1, 3)

        file_grid.addWidget(QLabel("Config:"), 2, 0)
        file_grid.addWidget(self.config_edit, 2, 1)
        file_grid.addWidget(btn_cfg, 2, 2)
        file_grid.addWidget(btn_cfg_clr, 2, 3)

        file_grid.addLayout(helper_row, 3, 0, 1, 4)

        file_grid.addWidget(QLabel("Garment:"), 4, 0)
        file_grid.addWidget(self.clothes_obj_edit, 4, 1)
        file_grid.addWidget(btn_c_obj, 4, 2)
        file_grid.addWidget(btn_c_clr, 4, 3)

        trash_row = QHBoxLayout()
        btn_clr_all = QPushButton("🗑️ Clear Workbench")
        btn_clr_all.clicked.connect(self._discard_all)
        self.btn_trash_export = QPushButton("🗑️ Trash Last Export")
        self.btn_trash_export.setEnabled(False)
        self.btn_trash_export.clicked.connect(self._trash_last_export)
        trash_row.addWidget(btn_clr_all)
        trash_row.addWidget(self.btn_trash_export)
        file_grid.addLayout(trash_row, 5, 0, 1, 4)

        left_lay.addWidget(file_grp)

        # 2. Sub-Tabs: Sewing Studio | Saved Projects & Thumbs | MakeApparel Compiler
        self.sub_tabs = QTabWidget()

        # --- SUB-TAB A: SEWING & FABRIC STUDIO ---
        sew_tab = QWidget()
        sew_lay = QVBoxLayout(sew_tab)
        sew_lay.setSpacing(6)

        blk_grp = QGroupBox("Starter Garment Templates")
        blk_grid = QGridLayout(blk_grp)
        for idx, (label, key) in enumerate([
            ("👕 T-Shirt", "tshirt"), ("👖 Pants", "pants"), ("🩳 Shorts", "shorts"),
            ("👗 Dress", "dress"), ("▭ Flat Panel", "vertical_plane"), ("⭕ Circle Skirt", "circle")
        ]):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, k=key: self._spawn_pattern_block(k))
            blk_grid.addWidget(b, idx // 3, idx % 3)
        sew_lay.addWidget(blk_grp)

        # --- Wrap / Ribbon / Band Generator ---
        wrap_grp = QGroupBox("🎀 Wrap / Ribbon / Band Generator")
        wrap_lay = QGridLayout(wrap_grp)

        self.wrap_zone_combo = QComboBox()
        self.wrap_zone_combo.addItems([
            "Waist Belt / Sash", "Torso Spiral Wrap", "Neck Choker / Collar",
            "Headband / Crown", "Left Arm Wrap", "Right Arm Wrap",
            "Left Leg Binding", "Right Leg Binding"
        ])

        self.wrap_turns_spin = QSpinBox()
        self.wrap_turns_spin.setRange(1, 12)
        self.wrap_turns_spin.setValue(2)
        self.wrap_turns_spin.setSuffix(" turns")

        self.wrap_width_spin = QSpinBox()
        self.wrap_width_spin.setRange(5, 120)
        self.wrap_width_spin.setValue(22)
        self.wrap_width_spin.setSuffix(" mm")

        btn_gen_wrap = QPushButton("🎀 Wrap onto Body")
        btn_gen_wrap.setStyleSheet("font-weight: bold;")
        btn_gen_wrap.clicked.connect(self._generate_body_wrap)

        wrap_lay.addWidget(QLabel("Zone:"), 0, 0)
        wrap_lay.addWidget(self.wrap_zone_combo, 0, 1)
        wrap_lay.addWidget(QLabel("Turns:"), 1, 0)
        wrap_lay.addWidget(self.wrap_turns_spin, 1, 1)
        wrap_lay.addWidget(QLabel("Width:"), 2, 0)
        wrap_lay.addWidget(self.wrap_width_spin, 2, 1)
        wrap_lay.addWidget(btn_gen_wrap, 3, 0, 1, 2)
        sew_lay.addWidget(wrap_grp)

        # Fabric Selector & Physics
        fab_grp = QGroupBox("Fabric Type & Cloth Physics")
        fab_lay = QGridLayout(fab_grp)
        self.fabric_combo = QComboBox()
        self.fabric_combo.addItems(list(FABRIC_PRESETS.keys()))
        self.fabric_combo.currentTextChanged.connect(self._on_fabric_changed)
        self.lbl_fabric_desc = QLabel(FABRIC_PRESETS["Cotton (Balanced Standard)"]["description"])
        self.lbl_fabric_desc.setWordWrap(True)
        self.lbl_fabric_desc.setStyleSheet("color: #94a3b8; font-size: 11px;")

        self.shrink_slider = QSlider(Qt.Horizontal)
        self.shrink_slider.setRange(10, 100)
        self.shrink_slider.setValue(55)

        self.gravity_slider = QSlider(Qt.Horizontal)
        self.gravity_slider.setRange(0, 100)
        self.gravity_slider.setValue(18)

        self.offset_spin = QSpinBox()
        self.offset_spin.setRange(1, 50)
        self.offset_spin.setValue(8)

        fab_lay.addWidget(QLabel("Fabric:"), 0, 0)
        fab_lay.addWidget(self.fabric_combo, 0, 1)
        fab_lay.addWidget(self.lbl_fabric_desc, 1, 0, 1, 2)
        fab_lay.addWidget(QLabel("Tightness:"), 2, 0)
        fab_lay.addWidget(self.shrink_slider, 2, 1)
        fab_lay.addWidget(QLabel("Gravity Sag:"), 3, 0)
        fab_lay.addWidget(self.gravity_slider, 3, 1)
        fab_lay.addWidget(QLabel("Offset (mm):"), 4, 0)
        fab_lay.addWidget(self.offset_spin, 4, 1)
        sew_lay.addWidget(fab_grp)

        # 2D Drafting, Pinning & Simulation Actions
        tool_grp = QGroupBox("2D Drafting, Pinning & Drape")
        tool_lay = QVBoxLayout(tool_grp)

        r_draw = QHBoxLayout()
        self.btn_draw = QPushButton("✏️ Draw 2D")
        self.btn_draw.setCheckable(True)
        self.btn_draw.toggled.connect(lambda c: self._set_table_mode("DRAW", c))

        self.spawn_side_combo = QComboBox()
        self.spawn_side_combo.addItems(["Front Torso", "Back Torso", "Left Side", "Right Side"])

        self.btn_pin = QPushButton("📌 Pins (0)")
        self.btn_pin.setCheckable(True)
        self.btn_pin.toggled.connect(lambda c: self._set_table_mode("PIN", c))

        self.btn_stitch = QPushButton("🪡 Stitch")
        self.btn_stitch.setCheckable(True)
        self.btn_stitch.toggled.connect(lambda c: self._set_table_mode("STITCH", c))

        r_draw.addWidget(self.btn_draw)
        r_draw.addWidget(self.spawn_side_combo)
        r_draw.addWidget(self.btn_pin)
        r_draw.addWidget(self.btn_stitch)
        tool_lay.addLayout(r_draw)

        r_sim = QHBoxLayout()
        btn_drape = QPushButton("🧲 Sew & Drape")
        btn_drape.clicked.connect(self._drape_and_sew_to_mannequin)
        btn_step = QPushButton("▶️ Step Physics (+10)")
        btn_step.setStyleSheet("font-weight: bold;")
        btn_step.clicked.connect(self._step_cloth_physics)
        btn_subdiv = QPushButton("✨ Subdivide")
        btn_subdiv.clicked.connect(self._subdivide_active_garment)
        r_sim.addWidget(btn_drape)
        r_sim.addWidget(btn_step)
        r_sim.addWidget(btn_subdiv)
        tool_lay.addLayout(r_sim)

        sew_lay.addWidget(tool_grp)
        sew_lay.addStretch()
        self.sub_tabs.addTab(sew_tab, "🧵 Sewing & Fabrics")

        # --- SUB-TAB B: SAVED PROJECTS & CLICKABLE THUMBNAILS ---
        self.gallery_widget = ApparelProjectGallery(self.mh_glob.env.path_userdata)
        self.gallery_widget.save_requested.connect(self._save_sewing_project)
        self.gallery_widget.project_selected.connect(self._load_project_from_gallery)
        self.sub_tabs.addTab(self.gallery_widget, "🖼️ Projects & Thumbs")

        # --- SUB-TAB C: OFFICIAL MAKEAPPAREL COMPILER SETTINGS ---
        meta_tab = QWidget()
        meta_lay = QGridLayout(meta_tab)
        meta_lay.setSpacing(4)

        self.name_edit = QLineEdit("newcloth")
        self.author_edit = QLineEdit("Elvaerwyn_MH2")
        self.license_combo = QComboBox()
        self.license_combo.addItems(["CC0", "CC-BY", "AGPL"])
        self.desc_edit = QLineEdit("Created with MH2 Standalone MakeApparel")

        tag_box = QHBoxLayout()
        self.tags_edit = QLineEdit("unisex, casual")
        self.tag_cat_combo = QComboBox()
        self.tag_cat_combo.currentTextChanged.connect(self._on_tag_category_changed)
        self.tag_preset_combo = QComboBox()
        btn_add_tag = QPushButton("+ Tag")
        btn_add_tag.setFixedWidth(50)
        btn_add_tag.clicked.connect(self._append_selected_tag)
        tag_box.addWidget(self.tags_edit, 1)
        tag_box.addWidget(self.tag_cat_combo)
        tag_box.addWidget(self.tag_preset_combo)
        tag_box.addWidget(btn_add_tag)

        self.zone_combo = QComboBox()
        self.zone_combo.addItems(["identity", "Body", "Torso", "Head", "Arm", "Hand", "Leg", "Foot", "Eye", "Teeth", "Genital"])
        self.zone_combo.setCurrentText("Torso")

        self.subdir_combo = QComboBox()
        self.subdir_combo.addItems(["clothes", "hair", "teeth", "eyebrows", "eyelashes", "tongue"])
        self.rigid_group_edit = QLineEdit("not rigid")
        self.del_group_edit = QLineEdit("Delete")
        self.zdepth_spin = QSpinBox()
        self.zdepth_spin.setRange(1, 200)
        self.zdepth_spin.setValue(50)
        self.chk_overwrite = QCheckBox("Overwrite existent (.mhclo/.obj)")
        self.chk_overwrite.setChecked(True)

        meta_lay.addWidget(QLabel("Name:"), 0, 0)
        meta_lay.addWidget(self.name_edit, 0, 1)
        meta_lay.addWidget(QLabel("Author:"), 1, 0)
        meta_lay.addWidget(self.author_edit, 1, 1)
        meta_lay.addWidget(QLabel("License:"), 2, 0)
        meta_lay.addWidget(self.license_combo, 2, 1)
        meta_lay.addWidget(QLabel("Description:"), 3, 0)
        meta_lay.addWidget(self.desc_edit, 3, 1)
        meta_lay.addWidget(QLabel("Tags:"), 4, 0)
        meta_lay.addLayout(tag_box, 4, 1)
        meta_lay.addWidget(QLabel("Scaling:"), 5, 0)
        meta_lay.addWidget(self.zone_combo, 5, 1)
        meta_lay.addWidget(QLabel("Rigid Grp:"), 6, 0)
        meta_lay.addWidget(self.rigid_group_edit, 6, 1)
        meta_lay.addWidget(QLabel("Subdir:"), 7, 0)
        meta_lay.addWidget(self.subdir_combo, 7, 1)
        meta_lay.addWidget(QLabel("Delete Grp:"), 8, 0)
        meta_lay.addWidget(self.del_group_edit, 8, 1)
        meta_lay.addWidget(QLabel("Z-Depth:"), 9, 0)
        meta_lay.addWidget(self.zdepth_spin, 9, 1)
        meta_lay.addWidget(self.chk_overwrite, 10, 0, 1, 2)

        self.sub_tabs.addTab(meta_tab, "⚙️ Compiler")
        left_lay.addWidget(self.sub_tabs, 1)

        btn_row = QHBoxLayout()
        btn_check = QPushButton("🔍 Check Clothes")
        btn_check.clicked.connect(self._run_sanity_check)
        btn_build = QPushButton("🚀 Make Clothes (.mhclo + .obj + .mhmat)")
        btn_build.setStyleSheet("font-weight: bold; padding: 6px;")
        btn_build.clicked.connect(self._build_garment)
        btn_row.addWidget(btn_check)
        btn_row.addWidget(btn_build)
        left_lay.addLayout(btn_row)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(80)
        self.log_box.setStyleSheet("font-family: monospace; font-size: 11px;")
        left_lay.addWidget(self.log_box)

        left_scroll.setWidget(left_pane)
        splitter.addWidget(left_scroll)

        # =========================================================
        # CENTER PANE: Separate 2D Sewing Table (Top) + UV Map (Bottom)
        # =========================================================
        center_split = QSplitter(Qt.Vertical)
        self.sewing_table = PatternDraftingTableWidget()
        self.sewing_table.seam_added.connect(lambda n: self._log(f"🪡 Stitched seam #{n}"))
        self.sewing_table.pattern_drawn.connect(self._on_2d_pattern_drawn)
        self.sewing_table.pins_changed.connect(lambda n: self.btn_pin.setText(f"📌 Pins ({n})"))

        self.uv_viewer = DedicatedUVMapWidget()
        center_split.addWidget(self.sewing_table)
        center_split.addWidget(self.uv_viewer)
        center_split.setSizes([280, 240])
        splitter.addWidget(center_split)

        # =========================================================
        # RIGHT PANE: 3D Avatar + Delete-Group Brush Viewport
        # =========================================================
        right_pane = QWidget()
        right_lay = QVBoxLayout(right_pane)
        right_lay.setContentsMargins(4, 0, 0, 0)

        cam_bar = QHBoxLayout()
        for label, yaw, pitch in [("Front", 0.0, 0.0), ("Side", 1.57, 0.0), ("Back", 3.14, 0.0)]:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, y=yaw, p=pitch: self.viewport.set_angles(y, p, 1.0))
            cam_bar.addWidget(b)

        btn_wire = QPushButton("Wire")
        btn_wire.setCheckable(True)
        btn_wire.toggled.connect(lambda c: (setattr(self.viewport, "wireframe", c), self.viewport.update()))
        cam_bar.addWidget(btn_wire)

        self.btn_paint_del = QPushButton("🖌️ Paint Delete")
        self.btn_paint_del.setCheckable(True)
        self.btn_paint_del.toggled.connect(self._toggle_paint_delete)
        cam_bar.addWidget(self.btn_paint_del)

        self.btn_clear_del = QPushButton("Clear (0)")
        self.btn_clear_del.clicked.connect(self._clear_delete_group)
        cam_bar.addWidget(self.btn_clear_del)

        self.btn_save_del = QPushButton("💾 Save (0)")
        self.btn_save_del.clicked.connect(self._save_delete_group_to_disk)
        cam_bar.addWidget(self.btn_save_del)
        cam_bar.addStretch()
        right_lay.addLayout(cam_bar)

        self.viewport = InteractiveApparelViewport("3D Workbench", 0.45, 0.2)
        self.viewport.delete_verts_changed.connect(self._on_delete_count_updated)
        right_lay.addWidget(self.viewport, 1)
        splitter.addWidget(right_pane)

        splitter.setSizes([380, 300, 420])
        main_layout.addWidget(splitter, 1)

        self._populate_tags_from_json()
        self._populate_bundled_bases()
    # =====================================================================
    # LOGGING, FILE PICKERS & BUNDLED DATA SCANNERS
    # =====================================================================
    def _log(self, text):
        self.log_box.append(text)

    def _pick_file(self, line_edit, file_filter, callback=None):
        path, _ = QFileDialog.getOpenFileName(self, "Select File", self.mh_glob.env.path_userdata, file_filter)
        if path:
            line_edit.setText(path)
            if callback:
                callback()

    def _scan_data_folder(self, sub_folder, extensions):
        roots = []
        for base in (self.app_dir, get_app_folder(), os.getcwd()):
            if base:
                d = os.path.join(base, "data", sub_folder) if sub_folder else os.path.join(base, "data")
                norm_d = os.path.normpath(d)
                if os.path.isdir(norm_d) and norm_d not in roots:
                    roots.append(norm_d)
        exts = tuple(e.lower() for e in extensions)
        found = []
        for root in roots:
            for dirpath, _, filenames in os.walk(root):
                for fn in sorted(filenames):
                    if fn.lower().endswith(exts):
                        full = os.path.join(dirpath, fn)
                        if full not in found:
                            found.append(full)
        return found

    def _populate_bundled_bases(self):
        objs = self._scan_data_folder("bases", (".obj",))
        cfgs = self._scan_data_folder("bases", (".config",))
        self.bundled_base_combo.blockSignals(True)
        self.bundled_base_combo.clear()
        if not objs:
            self.bundled_base_combo.addItem("(No .obj found in data/bases/)", ("", ""))
            self.bundled_base_combo.blockSignals(False)
            return

        default_idx = 0
        for idx, obj_p in enumerate(objs):
            stem = os.path.splitext(os.path.basename(obj_p))[0].lower()
            parent = os.path.basename(os.path.dirname(obj_p))
            matched_cfg = next((c for c in cfgs if os.path.splitext(os.path.basename(c))[0].lower() == stem), cfgs[0] if cfgs else "")
            label = f"{parent}/{os.path.basename(obj_p)}" if parent.lower() != "bases" else os.path.basename(obj_p)
            self.bundled_base_combo.addItem(label, (obj_p, matched_cfg))
            if "hm08" in stem:
                default_idx = idx

        self.bundled_base_combo.setCurrentIndex(default_idx)
        self.bundled_base_combo.blockSignals(False)
        self._on_bundled_base_selected(default_idx)

    def _on_bundled_base_selected(self, index):
        data = self.bundled_base_combo.itemData(index)
        if not data or not isinstance(data, tuple):
            return
        obj_p, cfg_p = data
        if obj_p and os.path.isfile(obj_p):
            self.human_obj_edit.setText(obj_p)
            if cfg_p and os.path.isfile(cfg_p):
                self.config_edit.setText(cfg_p)
                self._on_config_loaded()
            self._on_base_loaded()

    def _populate_tags_from_json(self):
        self.tags_catalog = {k: list(v) for k, v in self.DEFAULT_MH2_TAGS.items()}
        for fp in self._scan_data_folder("", (".json",)):
            if os.path.basename(fp).lower() not in ("selection_filter.json", "tags.json"):
                continue
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, dict):
                    continue
                for cat, items in data.items():
                    if not isinstance(items, list):
                        continue
                    if cat.lower() == "shortcut":
                        bucket = self.tags_catalog.setdefault("Shortcuts", [])
                        for entry in items:
                            if isinstance(entry, list) and len(entry) >= 2:
                                tv = str(entry[1]).strip().lower()
                                if tv and tv not in bucket:
                                    bucket.append(tv)
                    else:
                        bucket = self.tags_catalog.setdefault(str(cat), [])
                        for entry in items:
                            if isinstance(entry, str):
                                tv = entry.strip().lower()
                                if tv and tv not in bucket:
                                    bucket.append(tv)
            except Exception as e:
                self._log(f"[WARN] Tag parse error: {e}")

        self.tag_cat_combo.blockSignals(True)
        self.tag_cat_combo.clear()
        self.tag_cat_combo.addItem("All Categories")
        self.tag_cat_combo.addItems(list(self.tags_catalog.keys()))
        self.tag_cat_combo.blockSignals(False)
        self._on_tag_category_changed("All Categories")

    def _on_tag_category_changed(self, category):
        self.tag_preset_combo.clear()
        if category == "All Categories":
            for cat, items in self.tags_catalog.items():
                for t in items:
                    self.tag_preset_combo.addItem(f"{t} ({cat})", t)
        else:
            for t in self.tags_catalog.get(category, []):
                self.tag_preset_combo.addItem(t, t)

    def _append_selected_tag(self):
        tag = self.tag_preset_combo.currentData() or self.tag_preset_combo.currentText().split(" (")[0].strip()
        if not tag:
            return
        existing = [t.strip() for t in self.tags_edit.text().split(",") if t.strip()]
        if tag not in existing:
            existing.append(tag)
            self.tags_edit.setText(", ".join(existing))

    # =====================================================================
    # FABRIC PRESETS & PROJECT GALLERY SAVE / LOAD
    # =====================================================================
    def _on_fabric_changed(self, fabric_key):
        spec = FABRIC_PRESETS.get(fabric_key)
        if not spec:
            return
        self.lbl_fabric_desc.setText(spec["description"])
        self.shrink_slider.setValue(int(spec["shrink"] * 100))
        self.gravity_slider.setValue(int(spec["gravity"] * 100))
        self.offset_spin.setValue(int(spec["offset_mm"]))
        self.sewing_table.set_fabric_color(spec["preview_hex"])
        self.viewport.set_garment_tint(spec["preview_hex"])

    def _save_sewing_project(self):
        if not self.active_garment_verts:
            QMessageBox.information(self, "Nothing to Save", "Create or load a garment first.")
            return
        name = self.name_edit.text().strip() or "newcloth"
        proj_dir = os.path.join(self.mh_glob.env.path_userdata, "sewing_projects", name)
        os.makedirs(proj_dir, exist_ok=True)

        obj_path = os.path.join(proj_dir, f"{name}.obj")
        with open(obj_path, "w", encoding="utf-8") as f:
            for (x, y, z) in self.active_garment_verts:
                f.write(f"v {x:.5f} {y:.5f} {z:.5f}\n")
            for (u, v) in self.active_garment_uvs:
                f.write(f"vt {u:.5f} {v:.5f}\n")
            for (v0, v1, v2), (t0, t1, t2) in self.active_garment_faces:
                if t0 >= 0:
                    f.write(f"f {v0+1}/{t0+1} {v1+1}/{t1+1} {v2+1}/{t2+1}\n")
                else:
                    f.write(f"f {v0+1} {v1+1} {v2+1}\n")

        # Grab live 3D viewport snapshot for MH2-style thumbnail
        thumb_path = os.path.join(proj_dir, "thumb.png")
        pm = self.viewport.grab()
        if not pm.isNull():
            pm.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(thumb_path, "PNG")

        meta = {
            "name": name,
            "obj_path": obj_path,
            "fabric": self.fabric_combo.currentText(),
            "zone": self.zone_combo.currentText(),
            "tags": self.tags_edit.text(),
            "pinned_verts": sorted(self.sewing_table.pinned_vert_indices),
            "seam_pairs": [[list(a), list(b)] for a, b in self.sewing_table.seam_pairs],
        }
        with open(os.path.join(proj_dir, "project.json"), "w", encoding="utf-8") as jf:
            json.dump(meta, jf, indent=2)

        self.gallery_widget.refresh_gallery()
        self._log(f"💾 Saved Sewing Project '{name}' with thumbnail.")

    def _load_project_from_gallery(self, meta):
        obj_p = meta.get("obj_path", "")
        if not os.path.isfile(obj_p):
            return
        self.clothes_obj_edit.setText(obj_p)
        self.name_edit.setText(meta.get("name", "newcloth"))
        if "fabric" in meta and meta["fabric"] in FABRIC_PRESETS:
            self.fabric_combo.setCurrentText(meta["fabric"])
        if "zone" in meta:
            self.zone_combo.setCurrentText(meta["zone"])
        if "tags" in meta:
            self.tags_edit.setText(meta["tags"])
        self._on_garment_file_loaded()

        if "pinned_verts" in meta:
            self.sewing_table.pinned_vert_indices = set(meta["pinned_verts"])
            self.sewing_table.pinned_uv_indices = set(meta["pinned_verts"])
            self.btn_pin.setText(f"📌 Pins ({len(meta['pinned_verts'])})")
        if "seam_pairs" in meta:
            self.sewing_table.seam_pairs = [(tuple(a), tuple(b)) for a, b in meta["seam_pairs"]]
        self.sewing_table.update()
        self._log(f"📂 Loaded '{meta.get('name')}' onto Sewing Table.")

    # =====================================================================
    # BASE HUMAN, HELPERS, DELETE BRUSH & GARMENT SYNC
    # =====================================================================
    def _set_table_mode(self, mode, checked):
        if checked:
            for m_key, btn in (("DRAW", self.btn_draw), ("PIN", self.btn_pin), ("STITCH", self.btn_stitch)):
                if m_key != mode:
                    btn.setChecked(False)
            self.sewing_table.tool_mode = mode
        else:
            self.sewing_table.tool_mode = "VIEW"
        self.sewing_table.draft_points.clear()
        self.sewing_table.update()

    def _toggle_paint_delete(self, checked):
        self.viewport.brush_mode = checked
        self.viewport.setCursor(Qt.CrossCursor if checked else Qt.ArrowCursor)
        self.viewport.update()

    def _on_delete_count_updated(self, count):
        self.btn_clear_del.setText(f"Clear ({count})")
        self.btn_save_del.setText(f"💾 Save ({count})*")

    def _clear_delete_group(self):
        self.viewport.delete_verts.clear()
        self.btn_clear_del.setText("Clear (0)")
        self.btn_save_del.setText("💾 Save (0)")
        self.viewport.update()

    def _delete_sidecar_path(self):
        h_path = self.human_obj_edit.text().strip()
        if os.path.isfile(h_path):
            return os.path.splitext(h_path)[0] + "_delete_groups.json"
        return os.path.join(self.mh_glob.env.path_userdata, "default_delete_groups.json")

    def _save_delete_group_to_disk(self):
        del_grp = self.del_group_edit.text().strip() or "Delete"
        sidecar = self._delete_sidecar_path()
        data = {}
        if os.path.isfile(sidecar):
            try:
                with open(sidecar, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        data[del_grp] = sorted(self.viewport.delete_verts)
        with open(sidecar, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        if self.human_mesh is not None:
            self.human_mesh.vertex_groups[del_grp] = set(self.viewport.delete_verts)
        self.btn_save_del.setText(f"💾 Saved ({len(self.viewport.delete_verts)}) ✓")

    def _load_delete_group_from_disk(self):
        del_grp = self.del_group_edit.text().strip() or "Delete"
        sidecar = self._delete_sidecar_path()
        if os.path.isfile(sidecar):
            try:
                with open(sidecar, "r", encoding="utf-8") as f:
                    verts = json.load(f).get(del_grp, [])
                self.viewport.delete_verts = set(verts)
                self.btn_clear_del.setText(f"Clear ({len(verts)})")
                self.btn_save_del.setText(f"💾 Saved ({len(verts)}) ✓")
            except Exception:
                pass

    def _on_base_loaded(self):
        h_path = self.human_obj_edit.text().strip()
        cfg_path = self.config_edit.text().strip()
        if os.path.isfile(h_path):
            self.human_mesh = StandaloneMesh(h_path, cfg_path if os.path.isfile(cfg_path) else None)
            self._log(f"Loaded base: {os.path.basename(h_path)} ({len(self.human_mesh.vertices)} verts)")
            self._load_delete_group_from_disk()
        self._refresh_3d_preview()

    def _on_config_loaded(self):
        cfg_path = self.config_edit.text().strip()
        if not os.path.isfile(cfg_path):
            return
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            zones = ["identity"] + list(cfg.get("dimensions", {}).keys())
            self.zone_combo.clear()
            self.zone_combo.addItems(zones)
            if "Torso" in zones:
                self.zone_combo.setCurrentText("Torso")
            if "select_groups" in cfg:
                self.helper_combo.clear()
                self.helper_combo.addItems(list(cfg["select_groups"].keys()))
            if self.human_mesh:
                self.human_mesh.load_config(cfg_path)
        except Exception as e:
            self._log(f"[ERROR] Config error: {e}")

    def _extract_helper_clicked(self):
        if not self._ensure_base_loaded():
            return
        extracted, msg = self.human_mesh.extract_from_helper(self.helper_combo.currentText())
        if extracted is None:
            QMessageBox.warning(self, "Extract Helper", msg)
            return
        self.clothes_mesh = extracted
        self.active_garment_verts = [(v[0], v[2], -v[1]) for v in extracted.vertices]
        self.active_garment_uvs = [tuple(uv) for uv in extracted.uvs]
        self.active_garment_faces = []
        uv_loops = []
        for p_idx, p in enumerate(extracted.polygons):
            uv_p = extracted.poly_uvs[p_idx] if p_idx < len(extracted.poly_uvs) else [-1] * len(p)
            uv_loops.append(uv_p)
            for k in range(1, len(p) - 1):
                self.active_garment_faces.append(((p[0], p[k], p[k + 1]), (uv_p[0], uv_p[k], uv_p[k + 1])))
        self._sync_2d_views(uv_loops)
        self._refresh_3d_preview()
        self._log(f"✅ {msg}")

    def _delete_helpers_clicked(self):
        if not self._ensure_base_loaded():
            return
        ok, msg = self.human_mesh.delete_helpers()
        if ok:
            self._log(f"✅ {msg}")
            self._refresh_3d_preview()

    def _discard_garment(self):
        self.clothes_obj_edit.clear()
        self.clothes_mesh = None
        self.active_garment_verts = []
        self.active_garment_faces = []
        self.active_garment_uvs = []
        self._sync_2d_views([])
        self._refresh_3d_preview()

    def _discard_all(self):
        self.human_obj_edit.clear()
        self.config_edit.clear()
        self.human_mesh = None
        self._clear_delete_group()
        self._discard_garment()

    def _trash_last_export(self):
        if self.last_exported_dir and os.path.exists(self.last_exported_dir):
            if QMessageBox.question(self, "Trash Export?", f"Move to Recycle Bin?\n{self.last_exported_dir}", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
                send2trash(os.path.normpath(self.last_exported_dir))
                self.last_exported_dir = None
                self.btn_trash_export.setEnabled(False)
                self.gallery_widget.refresh_gallery()

    def _on_garment_file_loaded(self):
        c_path = self.clothes_obj_edit.text().strip()
        if not os.path.isfile(c_path):
            return
        self.clothes_mesh = StandaloneMesh(c_path)
        with open(c_path, "rb") as f:
            self.active_garment_verts, self.active_garment_uvs, self.active_garment_faces = parse_obj_raw(f.read())
        uvs_2d, faces_2d = parse_obj_uvs(c_path)
        self.sewing_table.set_pattern_data(uvs_2d, faces_2d, self.active_garment_faces)
        self.uv_viewer.set_uv_data(uvs_2d, faces_2d)
        self._refresh_3d_preview()

    def _sync_2d_views(self, uv_loops):
        self.sewing_table.set_pattern_data(self.active_garment_uvs, uv_loops, self.active_garment_faces)
        self.uv_viewer.set_uv_data(self.active_garment_uvs, uv_loops)

    # =====================================================================
    # STARTER GARMENTS, 2D DRAWING & CLOTH PHYSICS SIMULATION
    # =====================================================================
    def _get_body_metrics(self):
        b_verts, _ = self._get_active_base_verts()
        if not b_verts:
            return {"cx": 0.0, "cz": 0.0, "y_min": -0.85, "y_max": 0.85, "height": 1.7, "width": 0.24, "depth": 0.16}
        pts = np.asarray(b_verts, dtype=np.float64)
        if self.human_mesh is not None and "body" in self.human_mesh.vertex_groups:
            body_idxs = [i for i in self.human_mesh.vertex_groups["body"] if i < len(pts)]
            if body_idxs:
                pts = pts[body_idxs]
        ymin, ymax = float(pts[:, 1].min()), float(pts[:, 1].max())
        height = max(ymax - ymin, 1e-4)
        head_slice = pts[(pts[:, 1] >= ymin + height * 0.85) & (pts[:, 1] <= ymin + height * 0.95)]
        cx = float(np.median(head_slice[:, 0])) if len(head_slice) >= 4 else float(np.median(pts[:, 0]))
        cz = float(np.median(head_slice[:, 2])) if len(head_slice) >= 4 else float(np.median(pts[:, 2]))
        waist_slice = pts[(pts[:, 1] >= ymin + height * 0.56) & (pts[:, 1] <= ymin + height * 0.64)]
        core_waist = waist_slice[np.abs(waist_slice[:, 0] - cx) < (height * 0.09)]
        if len(core_waist) >= 8:
            waist_w = float(core_waist[:, 0].max() - core_waist[:, 0].min())
            waist_d = float(core_waist[:, 2].max() - core_waist[:, 2].min())
            cz = float((core_waist[:, 2].max() + core_waist[:, 2].min()) * 0.5)
        else:
            waist_w, waist_d = height * 0.13, height * 0.09
        return {"cx": cx, "cz": cz, "y_min": ymin, "y_max": ymax, "height": height, "width": waist_w, "depth": waist_d}

    def _on_2d_pattern_drawn(self, sub_uvs, sub_tris):
        self.btn_draw.setChecked(False)
        side = self.spawn_side_combo.currentText()
        m = self._get_body_metrics()
        h, cx, cz = m["height"], m["cx"], m["cz"]
        y_low, y_span = m["y_min"] + h * 0.45, h * 0.38
        panel_w, off_z, off_x = m["width"] * 1.05, m["depth"] * 0.56, m["width"] * 0.60

        verts_3d = []
        for (u, v) in sub_uvs:
            wc, hc = (u - 0.5) * panel_w, y_low + v * y_span
            if side == "Front Torso":
                verts_3d.append((cx + wc, hc, cz + off_z))
            elif side == "Back Torso":
                verts_3d.append((cx - wc, hc, cz - off_z))
            elif side == "Left Side":
                verts_3d.append((cx + off_x, hc, cz - wc))
            else:
                verts_3d.append((cx - off_x, hc, cz + wc))

        v_off, uv_off = len(self.active_garment_verts), len(self.active_garment_uvs)
        self.active_garment_verts.extend(verts_3d)
        self.active_garment_uvs.extend(sub_uvs)
        for (i0, i1, i2) in sub_tris:
            self.active_garment_faces.append(((i0 + v_off, i1 + v_off, i2 + v_off), (i0 + uv_off, i1 + uv_off, i2 + uv_off)))

        self._rebuild_clothes_mesh_from_active()
        self._refresh_3d_preview()

    def _spawn_pattern_block(self, shape_type):
        m = self._get_body_metrics()
        h, cx, cz, y0 = m["height"], m["cx"], m["cz"], m["y_min"]
        ankle_y, knee_y, thigh_y = y0 + h * 0.06, y0 + h * 0.28, y0 + h * 0.39
        crotch_y, hip_y, waist_y, chest_y, shoulder_y = y0 + h * 0.48, y0 + h * 0.53, y0 + h * 0.58, y0 + h * 0.74, y0 + h * 0.81
        verts, uvs, faces = [], [], []

        def _add_tube(ring_specs, segs=24, ux=(0.0, 1.0), uy=(0.0, 1.0)):
            bv = len(verts)
            for ri, (rcx, ry, rcz, rx, rz) in enumerate(ring_specs):
                vf = ri / max(len(ring_specs) - 1, 1)
                for s in range(segs + 1):
                    uf = s / float(segs)
                    ang = uf * 2.0 * math.pi
                    verts.append((rcx + math.sin(ang) * rx, ry, rcz + math.cos(ang) * rz))
                    uvs.append((ux[0] + uf * (ux[1] - ux[0]), uy[0] + vf * (uy[1] - uy[0])))
            st = segs + 1
            for ri in range(len(ring_specs) - 1):
                for s in range(segs):
                    i0 = bv + ri * st + s
                    faces.extend([((i0, i0 + 1, i0 + st + 1), (i0, i0 + 1, i0 + st + 1)), ((i0, i0 + st + 1, i0 + st), (i0, i0 + st + 1, i0 + st))])

        wrx, wrz = m["width"] * 0.56, m["depth"] * 0.60
        if shape_type == "tshirt":
            _add_tube([(cx, hip_y, cz, wrx * 1.05, wrz * 1.05), (cx, waist_y, cz, wrx, wrz), (cx, chest_y, cz, wrx * 1.12, wrz * 1.12), (cx, shoulder_y, cz, wrx * 0.55, wrz * 0.65)], 26, (0.05, 0.65), (0.10, 0.90))
            arm_r, slen = h * 0.036, h * 0.12
            for sign, uy0 in ((1.0, 0.55), (-1.0, 0.15)):
                sx0, sy0 = cx + sign * (wrx * 0.95), shoulder_y - h * 0.025
                dx, dy = sign * math.cos(0.65) * slen, -math.sin(0.65) * slen
                bs = len(verts)
                for ri in range(5):
                    t = ri / 4.0
                    for si in range(17):
                        uf = si / 16.0
                        ang = uf * 2.0 * math.pi
                        verts.append((sx0 + dx * t - math.sin(0.65) * math.cos(ang) * arm_r, sy0 + dy * t + math.cos(0.65) * math.cos(ang) * arm_r, cz + math.sin(ang) * arm_r))
                        uvs.append((0.70 + t * 0.25, uy0 + uf * 0.30))
                for ri in range(4):
                    for si in range(16):
                        i0 = bs + ri * 17 + si
                        faces.extend([((i0, i0 + 1, i0 + 18), (i0, i0 + 1, i0 + 18)), ((i0, i0 + 18, i0 + 17), (i0, i0 + 18, i0 + 17))])
        elif shape_type in ("pants", "shorts"):
            ey = ankle_y if shape_type == "pants" else thigh_y
            ers = 0.72 if shape_type == "pants" else 0.95
            _add_tube([(cx, crotch_y, cz, wrx * 1.12, wrz * 1.12), (cx, hip_y, cz, wrx * 1.10, wrz * 1.10), (cx, waist_y, cz, wrx, wrz)], 26, (0.10, 0.90), (0.72, 0.95))
            tr = wrx * 0.54
            for sign, ux0, ux1 in ((1.0, 0.08, 0.46), (-1.0, 0.54, 0.92)):
                lcx = cx + sign * wrx * 0.52
                _add_tube([(lcx, ey, cz, tr * ers, tr * ers), (lcx, (ey + crotch_y) * 0.5, cz, tr * 0.88, tr * 0.88), (lcx, crotch_y + h * 0.01, cz, tr, tr)], 18, (ux0, ux1), (0.05, 0.70))
        elif shape_type == "dress":
            _add_tube([(cx, knee_y, cz, wrx * 1.55, wrz * 1.45), (cx, crotch_y, cz, wrx * 1.25, wrz * 1.20), (cx, hip_y, cz, wrx * 1.12, wrz * 1.10), (cx, waist_y, cz, wrx * 0.98, wrz), (cx, chest_y, cz, wrx * 1.10, wrz * 1.12), (cx, shoulder_y, cz, wrx * 0.58, wrz * 0.65)], 28, (0.05, 0.95), (0.05, 0.95))
        elif shape_type == "vertical_plane":
            for r in range(10):
                for c in range(10):
                    u, v = c / 9.0, r / 9.0
                    verts.append((cx + (u - 0.5) * m["width"] * 1.05, waist_y + v * (chest_y - waist_y), cz + m["depth"] * 0.60))
                    uvs.append((u, v))
            for r in range(9):
                for c in range(9):
                    i0 = r * 10 + c
                    faces.extend([((i0, i0 + 1, i0 + 11), (i0, i0 + 1, i0 + 11)), ((i0, i0 + 11, i0 + 10), (i0, i0 + 11, i0 + 10))])
        elif shape_type == "circle":
            for r in range(8):
                frac = r / 7.0
                rx, rz = wrx * (0.98 + 0.57 * frac), wrz * (0.98 + 0.57 * frac)
                y, ur = hip_y - frac * (hip_y - knee_y), 0.14 + frac * 0.34
                for s in range(32):
                    ang = (s / 32.0) * 2.0 * math.pi
                    verts.append((cx + math.sin(ang) * rx, y, cz + math.cos(ang) * rz))
                    uvs.append((0.5 + math.cos(ang) * ur, 0.5 + math.sin(ang) * ur))
            for r in range(7):
                for s in range(32):
                    sn = (s + 1) % 32
                    i0, i1, i2, i3 = r * 32 + s, r * 32 + sn, (r + 1) * 32 + sn, (r + 1) * 32 + s
                    faces.extend([((i0, i1, i2), (i0, i1, i2)), ((i0, i2, i3), (i0, i2, i3))])

        self.active_garment_verts, self.active_garment_uvs, self.active_garment_faces = verts, uvs, faces
        self.name_edit.setText(f"new_{shape_type}")
        self._rebuild_clothes_mesh_from_active()
        self._refresh_3d_preview()

    def _generate_body_wrap(self):
        """Generates a continuous spiral ribbon, belt, choker, or limb wrap hugged to the mannequin."""
        b_verts, _ = self._get_active_base_verts()
        if not b_verts:
            return

        m = self._get_body_metrics()
        h, cx, cz, y0 = m["height"], m["cx"], m["cz"], m["y_min"]
        b_arr = np.asarray(b_verts, dtype=np.float64)
        tree = cKDTree(b_arr)

        zone = self.wrap_zone_combo.currentText()
        turns = float(self.wrap_turns_spin.value())
        half_w = (self.wrap_width_spin.value() * 0.001) * 0.5
        gap = max(self.offset_spin.value() * 0.001, 0.005)

        # Configure spiral center axis, height span, and search radius per body zone
        if zone == "Waist Belt / Sash":
            y_start, y_end = y0 + h * 0.56, y0 + h * 0.60
            axis_x, axis_z, search_r, grp = cx, cz, m["width"] * 0.9, "Torso"
            turns = 1.05
        elif zone == "Torso Spiral Wrap":
            y_start, y_end = y0 + h * 0.53, y0 + h * 0.76
            axis_x, axis_z, search_r, grp = cx, cz, m["width"] * 1.1, "Torso"
        elif zone == "Neck Choker / Collar":
            y_start, y_end = y0 + h * 0.82, y0 + h * 0.85
            axis_x, axis_z, search_r, grp = cx, cz, h * 0.07, "Head"
            turns = 1.05
        elif zone == "Headband / Crown":
            y_start, y_end = y0 + h * 0.92, y0 + h * 0.94
            axis_x, axis_z, search_r, grp = cx, cz, h * 0.09, "Head"
            turns = 1.05
        elif "Arm" in zone:
            sign = 1.0 if "Left" in zone else -1.0
            # Diagonal A-pose arm axis from shoulder to wrist
            p_start = np.array([cx + sign * h * 0.11, y0 + h * 0.79, cz])
            p_end = np.array([cx + sign * h * 0.31, y0 + h * 0.58, cz])
            grp = "Arm"
            self._build_limb_spiral_wrap(b_arr, tree, p_start, p_end, turns, half_w, gap, grp, zone)
            return
        else:  # Left or Right Leg Binding
            sign = 1.0 if "Left" in zone else -1.0
            p_start = np.array([cx + sign * m["width"] * 0.28, y0 + h * 0.08, cz])
            p_end = np.array([cx + sign * m["width"] * 0.28, y0 + h * 0.44, cz])
            grp = "Leg"
            self._build_limb_spiral_wrap(b_arr, tree, p_start, p_end, turns, half_w, gap, grp, zone)
            return

        # Vertical-axis spiral wrap (Waist, Torso, Neck, Head)
        steps = int(max(36, turns * 36))
        verts, uvs, faces = [], [], []
        for i in range(steps + 1):
            t = i / float(steps)
            ang = t * turns * 2.0 * math.pi
            y_mid = y_start + t * (y_end - y_start)
            dir_vec = np.array([math.sin(ang), 0.0, math.cos(ang)])

            for edge_idx, dy in enumerate((-half_w, half_w)):
                probe = np.array([axis_x, y_mid + dy, axis_z]) + dir_vec * search_r
                _, idx = tree.query(probe, k=1)
                surf = b_arr[idx]
                radial = np.array([surf[0] - axis_x, 0.0, surf[2] - axis_z])
                rn = np.linalg.norm(radial)
                out_dir = (radial / rn) if rn > 1e-6 else dir_vec
                pt = surf + out_dir * gap
                verts.append((float(pt[0]), float(pt[1]), float(pt[2])))
                uvs.append((t, float(edge_idx)))

        for i in range(steps):
            i0 = i * 2
            faces.append(((i0, i0 + 2, i0 + 3), (i0, i0 + 2, i0 + 3)))
            faces.append(((i0, i0 + 3, i0 + 1), (i0, i0 + 3, i0 + 1)))

        self._commit_generated_wrap(verts, uvs, faces, grp, zone)

    def _build_limb_spiral_wrap(self, b_arr, tree, p_start, p_end, turns, half_w, gap, grp, zone):
        """Sweeps a spiral bandage/ribbon along an angled arm or leg bone vector."""
        axis = p_end - p_start
        length = max(float(np.linalg.norm(axis)), 1e-5)
        tangent = axis / length
        ref_up = np.array([0.0, 0.0, 1.0]) if abs(tangent[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        u_axis = np.cross(tangent, ref_up)
        u_axis /= np.linalg.norm(u_axis)
        v_axis = np.cross(tangent, u_axis)

        steps = int(max(32, turns * 32))
        verts, uvs, faces = [], [], []
        for i in range(steps + 1):
            t = i / float(steps)
            ang = t * turns * 2.0 * math.pi
            center = p_start + tangent * (t * length)
            rad_dir = math.cos(ang) * u_axis + math.sin(ang) * v_axis

            for edge_idx, shift in enumerate((-half_w, half_w)):
                c_edge = center + tangent * shift
                probe = c_edge + rad_dir * 0.14
                _, idx = tree.query(probe, k=1)
                surf = b_arr[idx]
                out_v = surf - c_edge
                on = np.linalg.norm(out_v)
                out_dir = (out_v / on) if on > 1e-6 else rad_dir
                pt = surf + out_dir * gap
                verts.append((float(pt[0]), float(pt[1]), float(pt[2])))
                uvs.append((t, float(edge_idx)))

        for i in range(steps):
            i0 = i * 2
            faces.append(((i0, i0 + 2, i0 + 3), (i0, i0 + 2, i0 + 3)))
            faces.append(((i0, i0 + 3, i0 + 1), (i0, i0 + 3, i0 + 1)))

        self._commit_generated_wrap(verts, uvs, faces, grp, zone)

    def _commit_generated_wrap(self, verts, uvs, faces, grp, zone):
        # Append if a garment is already on the table, or start fresh
        v_off = len(self.active_garment_verts)
        uv_off = len(self.active_garment_uvs)
        self.active_garment_verts.extend(verts)
        self.active_garment_uvs.extend(uvs)
        for (a, b, c), (ta, tb, tc) in faces:
            self.active_garment_faces.append(((a + v_off, b + v_off, c + v_off), (ta + uv_off, tb + uv_off, tc + uv_off)))

        self.zone_combo.setCurrentText(grp)
        if not v_off:
            clean_name = zone.lower().split("/")[0].strip().replace(" ", "_")
            self.name_edit.setText(clean_name)

        self._rebuild_clothes_mesh_from_active()
        self._refresh_3d_preview()
        self._log(f"🎀 Wrapped '{zone}' ({len(verts)} verts) onto mannequin!")

    def _rebuild_clothes_mesh_from_active(self):
        mesh = StandaloneMesh()
        mesh.vertices = [[x, -z, y] for (x, y, z) in self.active_garment_verts]
        mesh.uvs = [[u, v] for (u, v) in self.active_garment_uvs]
        mesh.polygons = [[a, b, c] for ((a, b, c), _) in self.active_garment_faces]
        mesh.poly_uvs = [[a, b, c] for (_, (a, b, c)) in self.active_garment_faces]
        mesh.vertex_groups = {"Torso": set(range(len(self.active_garment_verts)))}
        mesh._rebuild_indices()
        self.clothes_mesh = mesh
        self._sync_2d_views([[t0, t1, t2] for (_, (t0, t1, t2)) in self.active_garment_faces])

    def _drape_and_sew_to_mannequin(self):
        self._step_cloth_physics()

    def _step_cloth_physics(self):
        if not self.active_garment_verts:
            return
        b_verts, _ = self._get_active_base_verts()
        if not b_verts:
            return

        g_arr = np.asarray(self.active_garment_verts, dtype=np.float64).copy()
        b_arr = np.asarray(b_verts, dtype=np.float64)
        tree = cKDTree(b_arr)

        pinned = self.sewing_table.pinned_vert_indices
        orig = g_arr.copy()
        shrink = self.shrink_slider.value() / 100.0
        grav = (self.gravity_slider.value() / 100.0) * 0.015
        gap = self.offset_spin.value() * 0.001

        unpinned = np.ones(len(g_arr), dtype=bool)
        if pinned:
            valid_pins = [p for p in pinned if 0 <= p < len(g_arr)]
            unpinned[valid_pins] = False

        seam_pairs = self.sewing_table.seam_pairs

        for _ in range(10):
            # 1. Gravity sag on unpinned vertices
            g_arr[unpinned, 1] -= grav

            # 2. Seam stitching contraction
            for ea, eb in seam_pairs:
                va0, va1, vb0, vb1 = ea[2], ea[3], eb[2], eb[3]
                if max(va0, va1, vb0, vb1) < len(g_arr):
                    m0 = 0.5 * (g_arr[va0] + g_arr[vb0])
                    m1 = 0.5 * (g_arr[va1] + g_arr[vb1])
                    g_arr[va0] = g_arr[va0] * 0.35 + m0 * 0.65
                    g_arr[vb0] = g_arr[vb0] * 0.35 + m0 * 0.65
                    g_arr[va1] = g_arr[va1] * 0.35 + m1 * 0.65
                    g_arr[vb1] = g_arr[vb1] * 0.35 + m1 * 0.65

            # 3. Multi-core nearest-skin query + vectorized push/pull
            dists, idxs = tree.query(g_arr, k=1, workers=-1)
            closest = b_arr[idxs]
            vecs = g_arr - closest
            norms = vecs / np.maximum(dists, 1e-6)[:, None]

            push_out = unpinned & (dists < gap)
            pull_in = unpinned & (dists > gap)

            if np.any(push_out):
                g_arr[push_out] = closest[push_out] + norms[push_out] * gap
            if np.any(pull_in):
                targets = closest[pull_in] + norms[pull_in] * gap
                g_arr[pull_in] = g_arr[pull_in] * (1.0 - shrink * 0.25) + targets * (shrink * 0.25)

            # 4. Keep pinned anchor vertices locked
            g_arr[~unpinned] = orig[~unpinned]

        self.active_garment_verts = [tuple(r) for r in g_arr]
        if self.clothes_mesh is not None:
            self.clothes_mesh.vertices = [[x, -z, y] for (x, y, z) in self.active_garment_verts]
            self.clothes_mesh._rebuild_indices()
        self._refresh_3d_preview()

    def _subdivide_active_garment(self):
        if not self.active_garment_verts or not self.active_garment_faces:
            return
        verts, uvs, new_faces, em_v, em_uv = list(self.active_garment_verts), list(self.active_garment_uvs), [], {}, {}
        def get_mid(v0, v1, t0, t1):
            k = (min(v0, v1), max(v0, v1))
            if k not in em_v:
                em_v[k] = len(verts)
                verts.append((0.5 * (verts[v0][0] + verts[v1][0]), 0.5 * (verts[v0][1] + verts[v1][1]), 0.5 * (verts[v0][2] + verts[v1][2])))
                if 0 <= t0 < len(uvs) and 0 <= t1 < len(uvs):
                    em_uv[k] = len(uvs)
                    uvs.append((0.5 * (uvs[t0][0] + uvs[t1][0]), 0.5 * (uvs[t0][1] + uvs[t1][1])))
                else:
                    em_uv[k] = -1
            return em_v[k], em_uv[k]
        for (v0, v1, v2), (t0, t1, t2) in self.active_garment_faces:
            mv01, mt01 = get_mid(v0, v1, t0, t1)
            mv12, mt12 = get_mid(v1, v2, t1, t2)
            mv20, mt20 = get_mid(v2, v0, t2, t0)
            new_faces.extend([((v0, mv01, mv20), (t0, mt01, mt20)), ((v1, mv12, mv01), (t1, mt12, mt01)), ((v2, mv20, mv12), (t2, mt20, mt12)), ((mv01, mv12, mv20), (mt01, mt12, mt20))])
        self.active_garment_verts, self.active_garment_uvs, self.active_garment_faces = verts, uvs, new_faces
        self._rebuild_clothes_mesh_from_active()
        self._refresh_3d_preview()

    # =====================================================================
    # 3D PREVIEW & MAKEAPPAREL COMPILER
    # =====================================================================
    def _get_active_base_verts(self):
        if self.human_mesh is not None and len(self.human_mesh.vertices) > 0:
            bv = [(v[0], v[2], -v[1]) for v in self.human_mesh.vertices]
            bf = [((p[0], p[k], p[k + 1]), (-1, -1, -1)) for p in self.human_mesh.polygons for k in range(1, len(p) - 1)]
            return bv, bf
        return build_procedural_mannequin("unisex", garment_verts=self.active_garment_verts or None, prefer_real_mh2=False)

    def _refresh_3d_preview(self):
        b_verts, b_faces = self._get_active_base_verts()
        g_verts, g_uvs, g_faces = self.active_garment_verts, self.active_garment_uvs, self.active_garment_faces
        if g_verts and b_verts:
            ref = b_verts + g_verts
            ng, nb = normalize_verts(g_verts, ref_verts=ref), normalize_verts(b_verts, ref_verts=ref)
        elif g_verts:
            ng, nb = normalize_verts(g_verts), []
        else:
            ng, nb = [], normalize_verts(b_verts)
        self.viewport.set_mesh(ng, g_uvs, g_faces, None, nb, b_faces)

    def _ensure_base_loaded(self):
        if self.human_mesh is not None:
            return True
        h_path = self.human_obj_edit.text().strip()
        if not os.path.isfile(h_path):
            QMessageBox.warning(self, "Missing Base", "Select a Base Human (.obj) first.")
            return False
        self.human_mesh = StandaloneMesh(h_path, self.config_edit.text().strip() or None)
        return True

    def _load_core_meshes(self):
        if not self._ensure_base_loaded():
            return False
        if not self.human_mesh.config and os.path.isfile(self.config_edit.text().strip()):
            self.human_mesh.load_config(self.config_edit.text().strip())
        if not self.human_mesh.config:
            QMessageBox.warning(self, "Missing Config", "Select a Base Config (.config) file.")
            return False
        if self.clothes_mesh is None:
            c_path = self.clothes_obj_edit.text().strip()
            if not os.path.isfile(c_path):
                QMessageBox.warning(self, "Missing Garment", "Create or load a garment first.")
                return False
            self.clothes_mesh = StandaloneMesh(c_path)
        del_grp = self.del_group_edit.text().strip()
        if del_grp and self.viewport.delete_verts:
            self.human_mesh.vertex_groups[del_grp] = set(self.viewport.delete_verts)
        return True

    def _run_sanity_check(self):
        if not self._load_core_meshes():
            return
        ok, errors, warnings, _ = ApparelSanityChecker.check_clothes(self.clothes_mesh, self.human_mesh)
        for w in warnings:
            self._log(f"[WARN] {w}")
        if ok:
            QMessageBox.information(self, "Check Clothes", "All checks passed!")
        else:
            QMessageBox.critical(self, "Check Clothes Failed", "\n".join(errors))

    def _build_garment(self):
        if not self._load_core_meshes():
            return
        rigid_grp = self.rigid_group_edit.text().strip() or "not rigid"
        if rigid_grp == "not rigid":
            ok, errors, _, _ = ApparelSanityChecker.check_clothes(self.clothes_mesh, self.human_mesh)
            if not ok:
                QMessageBox.critical(self, "Cannot Build", "\n".join(errors))
                return

        target_root = os.path.join(self.mh_glob.env.path_userdata, self.subdir_combo.currentText(), self.human_mesh.mesh_type)
        compiler = StandaloneMakeApparel(self.human_mesh, self.clothes_mesh)
        tags = [t.strip() for t in self.tags_edit.text().split(",") if t.strip()]

        success, result = compiler.compile(
            export_name=self.name_edit.text().strip() or "newcloth",
            export_root=target_root,
            body_part=self.zone_combo.currentText(),
            rigid_group=rigid_grp,
            delete_group=self.del_group_edit.text().strip(),
            tags=tags,
            z_depth=self.zdepth_spin.value(),
            author=self.author_edit.text().strip(),
            license_str=self.license_combo.currentText(),
            description=self.desc_edit.text().strip(),
            overwrite=self.chk_overwrite.isChecked(),
        )

        if success:
            self.last_exported_dir = os.path.dirname(result)
            self.btn_trash_export.setEnabled(True)
            mhmat_path = os.path.splitext(result)[0] + ".mhmat"
            with open(mhmat_path, "w", encoding="utf-8") as mf:
                mf.write(generate_fabric_mhmat(
                    self.name_edit.text().strip(),
                    self.fabric_combo.currentText(),
                    self.author_edit.text().strip(),
                    self.license_combo.currentText()
                ))
            thumb_p = os.path.splitext(result)[0] + ".thumb"
            pm = self.viewport.grab()
            if not pm.isNull():
                pm.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(thumb_p, "PNG")
            self.gallery_widget.refresh_gallery()
            self._log(f"[SUCCESS] Compiled .mhclo + .obj + fabric .mhmat + .thumb:\n{result}")
            QMessageBox.information(self, "Make Clothes Complete", f"Garment & PBR Fabric exported to:\n{result}")
        else:
            QMessageBox.critical(self, "Build Failed", result)
