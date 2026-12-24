# -*- coding: utf-8 -*-
"""
MakeStyle (Barber Chair) — Hair Card, Feather & Fur Strand Studio Tab
Contributed by Elvaerwyn_MH2 2026 for MH2_Creation_Archivist.
"""

import os
import random
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QLabel,
    QPushButton, QLineEdit, QComboBox, QSlider, QSplitter, QTextEdit,
    QFileDialog, QMessageBox, QScrollArea
)

from ui.mh2_3d_viewer import parse_obj_raw, normalize_verts, build_procedural_mannequin
from apparel.make_apparel_core import StandaloneMesh, StandaloneMakeApparel
from apparel.apparel_sewing_widgets import InteractiveApparelViewport
from make_style import card_engine
from ui.uv_preview_dialog import UVCanvasWidget

STRAND_COLORS = {
    "Natural Brunette": ("#5c3a21", [0.36, 0.23, 0.13]),
    "Golden Blonde":    ("#e6c27a", [0.90, 0.76, 0.48]),
    "Raven Black":      ("#1f242b", [0.12, 0.14, 0.17]),
    "Copper Auburn":    ("#9c3d1e", [0.61, 0.24, 0.12]),
    "Silver / Frost":   ("#cbd5e1", [0.80, 0.84, 0.88]),
    "Elven Teal":       ("#2dd4bf", [0.18, 0.83, 0.75]),
    "Arcane Violet":    ("#a855f7", [0.66, 0.33, 0.97]),
}

class MH2MakeStyleTab(QWidget):
    """Native PySide6 MakeStyle (Barber Chair) Studio Tab."""

    def __init__(self, mh_glob):
        super().__init__()
        self.mh_glob = mh_glob
        self.base_verts = []
        self.base_faces = []
        self.active_base_path = ""
        self.card_verts = []
        self.card_uvs = []
        self.card_faces = []
        self.show_base_model = True
        self._init_ui()
        self._scan_helpers_and_load_base()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        splitter = QSplitter(Qt.Horizontal)

        # =========================================================
        # LEFT PANE: MakeStyle Controls
        # =========================================================
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_w = QWidget()
        l_lay = QVBoxLayout(left_w)
        l_lay.setSpacing(6)

        # 1. Target Base Helpers & Body Surfaces
        grp_helper = QGroupBox("1. Target Helper or Body Surface (Scalp, Back, etc.)")
        lay_helper = QGridLayout(grp_helper)

        self.helper_select = QComboBox()
        self.helper_select.currentTextChanged.connect(self._on_helper_changed)
        btn_rescan = QPushButton("🔄 Scan")
        btn_rescan.setFixedWidth(64)
        btn_rescan.clicked.connect(self._scan_helpers_and_load_base)

        lay_helper.addWidget(QLabel("Target Layer:"), 0, 0)
        lay_helper.addWidget(self.helper_select, 0, 1)
        lay_helper.addWidget(btn_rescan, 0, 2)
        l_lay.addWidget(grp_helper)

        # 2. Style Presets & Naming
        grp_preset = QGroupBox("2. Style Presets & Asset Identifier")
        lay_preset = QGridLayout(grp_preset)

        self.style_select = QComboBox()
        self.style_select.addItems(list(card_engine.STYLE_PRESETS.keys()))
        self.style_select.currentTextChanged.connect(self._apply_style_preset)

        self.color_select = QComboBox()
        self.color_select.addItems(list(STRAND_COLORS.keys()))
        self.color_select.currentTextChanged.connect(self._on_color_changed)

        self.asset_name_input = QLineEdit("custom_hair_cards")
        self.asset_name_input.setPlaceholderText("e.g., MyCustomElvenWings_01")

        self.subdir_combo = QComboBox()
        self.subdir_combo.addItems(["hair", "clothes", "eyebrows", "eyelashes"])

        lay_preset.addWidget(QLabel("Style Preset:"), 0, 0)
        lay_preset.addWidget(self.style_select, 0, 1)
        lay_preset.addWidget(QLabel("Strand Tint:"), 1, 0)
        lay_preset.addWidget(self.color_select, 1, 1)
        lay_preset.addWidget(QLabel("Asset Name:"), 2, 0)
        lay_preset.addWidget(self.asset_name_input, 2, 1)
        lay_preset.addWidget(QLabel("Export Subdir:"), 3, 0)
        lay_preset.addWidget(self.subdir_combo, 3, 1)
        l_lay.addWidget(grp_preset)

        # 3. Card Configuration Matrix Sliders
        grp_sliders = QGroupBox("3. Card Configuration Matrix")
        lay_sl = QGridLayout(grp_sliders)

        self.density_slider = QSlider(Qt.Horizontal)
        self.density_slider.setRange(25, 2500)
        self.density_slider.setValue(350)
        self.density_lbl = QLabel("350")

        self.length_slider = QSlider(Qt.Horizontal)
        self.length_slider.setRange(1, 100)
        self.length_slider.setValue(16)
        self.length_lbl = QLabel("0.16")

        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(1, 50)
        self.width_slider.setValue(8)
        self.width_lbl = QLabel("0.08")

        self.droop_slider = QSlider(Qt.Horizontal)
        self.droop_slider.setRange(0, 80)
        self.droop_slider.setValue(12)
        self.droop_lbl = QLabel("0.12")

        self.curl_slider = QSlider(Qt.Horizontal)
        self.curl_slider.setRange(0, 30)
        self.curl_slider.setValue(2)
        self.curl_lbl = QLabel("0.02")

        for row, (title, sl, lbl, fmt) in enumerate([
            ("Card Density:", self.density_slider, self.density_lbl, lambda v: f"{v}"),
            ("Strand Length:", self.length_slider, self.length_lbl, lambda v: f"{v/100:.2f}"),
            ("Ribbon Width:", self.width_slider, self.width_lbl, lambda v: f"{v/100:.2f}"),
            ("Gravity Droop:", self.droop_slider, self.droop_lbl, lambda v: f"{v/100:.2f}"),
            ("Wave Curl:", self.curl_slider, self.curl_lbl, lambda v: f"{v/100:.2f}"),
        ]):
            sl.valueChanged.connect(lambda val, l=lbl, f=fmt: l.setText(f(val)))
            lay_sl.addWidget(QLabel(title), row, 0)
            lay_sl.addWidget(sl, row, 1)
            lay_sl.addWidget(lbl, row, 2)

        l_lay.addWidget(grp_sliders)

        # 4. Actions & Export
        grp_act = QGroupBox("4. Generation & MH2 / Unreal Export")
        lay_act = QVBoxLayout(grp_act)

        btn_gen = QPushButton("⚡ Generate / Update MakeStyle Cards")
        btn_gen.setStyleSheet("font-weight: bold; padding: 6px;")
        btn_gen.clicked.connect(self.trigger_generation_preview)

        row_btns = QHBoxLayout()
        btn_clear = QPushButton("🧹 Clear Strands")
        btn_clear.clicked.connect(self.trigger_clear_strands)
        btn_obj = QPushButton("📤 Export .OBJ")
        btn_obj.clicked.connect(self.export_cards_obj)
        row_btns.addWidget(btn_clear)
        row_btns.addWidget(btn_obj)

        btn_mhclo = QPushButton("🚀 Compile to MH2 Asset (.mhclo + .obj + .mhmat)")
        btn_mhclo.setStyleSheet("font-weight: bold; padding: 6px;")
        btn_mhclo.clicked.connect(self.compile_to_mhclo)

        lay_act.addWidget(btn_gen)
        lay_act.addLayout(row_btns)
        lay_act.addWidget(btn_mhclo)
        l_lay.addWidget(grp_act)

        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setMaximumHeight(95)
        self.log_box.setStyleSheet("font-family: monospace; font-size: 11px;")
        l_lay.addWidget(self.log_box)
        l_lay.addStretch()

        left_scroll.setWidget(left_w)
        splitter.addWidget(left_scroll)

        # 5. Real-Time Hair Card Texture Atlas Preview
        grp_atlas = QGroupBox("5. Real-Time Hair Card Texture Atlas")
        lay_atlas = QHBoxLayout(grp_atlas)
        self.atlas_lbl = QLabel()
        self.atlas_lbl.setFixedSize(116, 116)
        self.atlas_lbl.setStyleSheet("background-color: #11161d; border: 1px solid #334155;")
        self.atlas_lbl.setScaledContents(True)
        self.uv_preview = UVCanvasWidget()
        self.uv_preview.setFixedSize(116, 116)
        lay_atlas.addWidget(self.uv_preview)
        atlas_btns = QVBoxLayout()

        btn_regen_tex = QPushButton("🎨 Regenerate Atlas")
        btn_regen_tex.clicked.connect(self._regenerate_hair_atlas)
        btn_load_tex = QPushButton("📂 Load Custom PNG")
        btn_load_tex.clicked.connect(self._load_custom_atlas_png)
        atlas_btns.addWidget(btn_regen_tex)
        atlas_btns.addWidget(btn_load_tex)
        atlas_btns.addStretch()

        lay_atlas.addWidget(self.atlas_lbl)
        lay_atlas.addLayout(atlas_btns, 1)
        l_lay.addWidget(grp_atlas)

        # =========================================================
        # RIGHT PANE: Live 3D MakeStyle Viewport
        # =========================================================
        right_w = QWidget()
        r_lay = QVBoxLayout(right_w)
        r_lay.setContentsMargins(4, 0, 0, 0)

        cam_bar = QHBoxLayout()
        for lbl, yaw, pitch in [("Front", 0.0, 0.0), ("Side", 1.57, 0.0), ("Back", 3.14, 0.0), ("3/4", 0.45, 0.22)]:
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, y=yaw, p=pitch: self.viewport.set_angles(y, p, 1.0))
            cam_bar.addWidget(b)

        chk_wire = QPushButton("Wire")
        chk_wire.setCheckable(True)
        chk_wire.toggled.connect(lambda c: (setattr(self.viewport, "wireframe", c), self.viewport.update()))
        cam_bar.addWidget(chk_wire)

        self.btn_toggle_model = QPushButton("👁️ Show Base Model")
        self.btn_toggle_model.setCheckable(True)
        self.btn_toggle_model.setChecked(True)
        self.btn_toggle_model.toggled.connect(self._on_toggle_base_model)
        cam_bar.addWidget(self.btn_toggle_model)

        cam_bar.addStretch()
        r_lay.addLayout(cam_bar)

        self.viewport = InteractiveApparelViewport("MakeStyle 3D Viewport", 0.45, 0.22)
        self.viewport.set_garment_tint(STRAND_COLORS["Natural Brunette"][0])
        r_lay.addWidget(self.viewport, 1)

        splitter.addWidget(right_w)
        splitter.setSizes([390, 650])
        root.addWidget(splitter, 1)

    def _log(self, msg):
        self.log_box.append(msg)

    def _on_toggle_base_model(self, checked):
        self.show_base_model = checked
        self.btn_toggle_model.setText("👁️ Show Base Model" if checked else "🙈 Base Model Hidden")
        self._refresh_viewport()

    def _scan_helpers_and_load_base(self):
        items = card_engine.scan_available_helpers(self.mh_glob)
        self.helper_select.blockSignals(True)
        self.helper_select.clear()
        self.helper_select.addItems(items)
        idx = self.helper_select.findText("Scalp", Qt.MatchContains)
        if idx < 0:
            idx = self.helper_select.findText("helper-hair", Qt.MatchContains)
        if idx >= 0:
            self.helper_select.setCurrentIndex(idx)
        self.helper_select.blockSignals(False)
        self._on_helper_changed(self.helper_select.currentText())

    def _on_helper_changed(self, token):
        meta = card_engine.get_source_info(token)
        if meta and os.path.isfile(meta["file_path"]):
            if meta["file_path"] != self.active_base_path:
                self.active_base_path = meta["file_path"]
                with open(self.active_base_path, "rb") as f:
                    self.base_verts, _, self.base_faces = parse_obj_raw(f.read())
                self._log(f"Loaded base mesh: {os.path.basename(self.active_base_path)}")
        elif not self.base_verts:
            self.base_verts, self.base_faces = build_procedural_mannequin("unisex", prefer_real_mh2=True)
        self._refresh_viewport()

    def _apply_style_preset(self, preset_name):
        p = card_engine.STYLE_PRESETS.get(preset_name)
        if not p:
            return
        self.density_slider.setValue(p["density"])
        self.length_slider.setValue(int(p["length"] * 100))
        self.width_slider.setValue(int(p["width"] * 100))
        self.droop_slider.setValue(int(p["droop"] * 100))
        self.curl_slider.setValue(int(p["curl"] * 100))

    def _on_color_changed(self, color_name):
        hex_col, _ = STRAND_COLORS.get(color_name, ("#5c3a21", [0.36, 0.23, 0.13]))
        self.viewport.set_garment_tint(hex_col)

    def _regenerate_hair_atlas(self):
        _, rgb_f = STRAND_COLORS.get(self.color_select.currentText(), ("#5c3a21", [0.36, 0.23, 0.13]))
        rgb_255 = (int(rgb_f[0] * 255), int(rgb_f[1] * 255), int(rgb_f[2] * 255))
        curl_px = 4.0 + (self.curl_slider.value() * 0.45)
        self.current_atlas_img = card_engine.generate_hair_atlas_qimage(
            size=512, base_rgb=rgb_255, strand_count=280, wave_amp=curl_px
        )
        from PySide6.QtGui import QPixmap
        self.atlas_lbl.setPixmap(QPixmap.fromImage(self.current_atlas_img))

    def _load_custom_atlas_png(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Hair Card Atlas PNG", self.mh_glob.env.path_userdata, "Images (*.png *.jpg *.tga)")
        if not path:
            return
        from PySide6.QtGui import QImage, QPixmap
        img = QImage(path)
        if not img.isNull():
            self.current_atlas_img = img
            self.atlas_lbl.setPixmap(QPixmap.fromImage(img))
            self._log(f"Loaded custom hair atlas: {os.path.basename(path)}")

    def _get_unit_scale(self):
        """Auto-detects whether base mesh is in meters (~1.7) or decimeters (~17.0)."""
        if not self.base_verts:
            return 1.0
        ys = [v[1] for v in self.base_verts]
        h = max(ys) - min(ys)
        return (h / 1.72) if h > 0.1 else 1.0

    def trigger_generation_preview(self):
        token = self.helper_select.currentText()
        scalp_nodes = card_engine.extract_scalp_from_file(token, self.mh_glob)
        if not scalp_nodes:
            self._log(f"[WARN] No vertices found for '{token}'.")
            return

        count = min(self.density_slider.value(), len(scalp_nodes))
        sampled = random.sample(scalp_nodes, count) if count < len(scalp_nodes) else scalp_nodes

        u_scale = self._get_unit_scale()
        length_val = (self.length_slider.value() / 100.0) * u_scale
        width_val = (self.width_slider.value() / 100.0) * u_scale
        droop_val = (self.droop_slider.value() / 100.0)
        curl_val = (self.curl_slider.value() / 100.0) * u_scale
        taper_val = card_engine.STYLE_PRESETS.get(self.style_select.currentText(), {}).get("taper", 0.2)

        verts, uvs, faces = [], [], []
        v_off = 0
        for node in sampled:
            u_range = random.choice(card_engine.ATLAS_UV_COLUMNS)
            rv, ruv = card_engine.generate_ribbon_quads(
                node["position"], node["normal"],
                length_val, width_val, droop_val, curl_val, taper_val,
                uv_u_range=u_range
           )

            # Keep exact (x, y, z) Y-up coordinates matching base_verts (fixes 90-deg tilt!)
            verts.extend(rv)
            uvs.extend(ruv)
            for seg in range(4):
                r0 = v_off + seg * 2
                faces.append(((r0, r0 + 1, r0 + 3), (r0, r0 + 1, r0 + 3)))
                faces.append(((r0, r0 + 3, r0 + 2), (r0, r0 + 3, r0 + 2)))
            v_off += len(rv)

        self.card_verts = verts
        self.card_uvs = uvs
        self.card_faces = faces
        self._refresh_viewport()
        self._log(f"⚡ Generated {len(sampled)} MakeStyle ribbons ({len(verts)} verts) on '{token}'.")

    def trigger_clear_strands(self):
        self.card_verts.clear()
        self.card_uvs.clear()
        self.card_faces.clear()
        self._refresh_viewport()
        self._log("🧹 Cleared active MakeStyle strands.")

    def _refresh_viewport(self):
        if self.card_verts and self.base_verts:
            ref = self.base_verts + self.card_verts
            ng = normalize_verts(self.card_verts, ref_verts=ref)
            nb = normalize_verts(self.base_verts, ref_verts=ref) if self.show_base_model else []
        elif self.base_verts:
            ng = []
            nb = normalize_verts(self.base_verts) if self.show_base_model else []
        else:
            ng, nb = [], []

        b_faces = self.base_faces if self.show_base_model else []
        tex = getattr(self, "current_atlas_img", None) if self.card_verts else None
        self.viewport.set_mesh(ng, self.card_uvs, self.card_faces, tex, nb, b_faces)

        # Update the 2D UV Layout Inspector
        if hasattr(self, "uv_preview"):
            uv_loops = [[t0, t1, t2] for (_, (t0, t1, t2)) in self.card_faces]
            self.uv_preview.set_uv_data(self.card_uvs, uv_loops)


    def export_cards_obj(self):
        if not self.card_verts:
            QMessageBox.information(self, "Nothing to Export", "Generate MakeStyle strands first.")
            return
        name = self.asset_name_input.text().strip().replace(" ", "_") or "custom_hair_cards"
        out_dir = os.path.join(self.mh_glob.env.path_userdata, "exports")
        os.makedirs(out_dir, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export MakeStyle OBJ", os.path.join(out_dir, f"{name}.obj"), "OBJ Files (*.obj)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as out:
            out.write(f"# MakeStyle Export: {name}\no {name}\ng {name}\n")
            for (vx, vy, vz) in self.card_verts:
                out.write(f"v {vx:.6f} {vy:.6f} {vz:.6f}\n")
            for (uu, uv) in self.card_uvs:
                out.write(f"vt {uu:.4f} {uv:.4f}\n")
            for (a, b, c), (ta, tb, tc) in self.card_faces:
                out.write(f"f {a+1}/{ta+1} {b+1}/{tb+1} {c+1}/{tc+1}\n")
        self._log(f"📤 Exported OBJ: {path}")

    def compile_to_mhclo(self):
        if not self.card_verts or not self.active_base_path or not os.path.isfile(self.active_base_path):
            QMessageBox.warning(self, "Missing Data", "Generate MakeStyle strands on a loaded base mesh first.")
            return

        cfg_path = os.path.splitext(self.active_base_path)[0] + ".config"
        if not os.path.isfile(cfg_path):
            QMessageBox.warning(self, "Missing Config", f"Matching .config not found next to {os.path.basename(self.active_base_path)}.")
            return

        human_mesh = StandaloneMesh(self.active_base_path, cfg_path)
        hair_mesh = StandaloneMesh()
        hair_mesh.vertices = [[x, y, z] for (x, y, z) in self.card_verts]
        hair_mesh.uvs = [[u, v] for (u, v) in self.card_uvs]
        hair_mesh.polygons = [[a, b, c] for ((a, b, c), _) in self.card_faces]
        hair_mesh.poly_uvs = [[a, b, c] for (_, (a, b, c)) in self.card_faces]
        zone = "Head" if self.subdir_combo.currentText() in ("hair", "eyebrows", "eyelashes") else "Torso"
        hair_mesh.vertex_groups = {zone: set(range(len(self.card_verts)))}
        hair_mesh._rebuild_indices()

        name = self.asset_name_input.text().strip().replace(" ", "_") or "custom_hair_cards"
        target_root = os.path.join(self.mh_glob.env.path_userdata, self.subdir_combo.currentText(), human_mesh.mesh_type)
        compiler = StandaloneMakeApparel(human_mesh, hair_mesh)

        ok, result = compiler.compile(
            export_name=name,
            export_root=target_root,
            body_part=zone,
            rigid_group="not rigid",
            delete_group="",
            tags=["unisex", "hair", "makestyle"],
            z_depth=50,
            author="Elvaerwyn_MH2",
            license_str="CC0",
            description="Generated with MakeStyle Studio",
            overwrite=True,
        )

        if ok:
            if getattr(self, "current_atlas_img", None) is None:
                self._regenerate_hair_atlas()

            atlas_fn = f"{name}_atlas.png"
            atlas_path = os.path.join(os.path.dirname(result), atlas_fn)
            if getattr(self, "current_atlas_img", None) is not None:
                self.current_atlas_img.save(atlas_path, "PNG")

            mhmat_p = os.path.splitext(result)[0] + ".mhmat"
            with open(mhmat_p, "w", encoding="utf-8") as mf:
                mf.write(
                    f"# Generated by MakeStyle Studio\n"
                    f"name {name}\n"
                    f"diffuseColor 1.000 1.000 1.000\n"
                    f"diffuseTexture {atlas_fn}\n"
                    f"alphaToCoverage True\n"
                    f"transparent True\n"
                    f"backfaceCull False\n"
                    f"roughnessFactor 0.55\n"
                    f"metallicFactor 0.0\n"
                    f"shader pbr\n"
                )

            thumb_p = os.path.splitext(result)[0] + ".thumb"
            pm = self.viewport.grab()
            if not pm.isNull():
                pm.scaled(128, 128, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(thumb_p, "PNG")

            self._log(f"🚀 Compiled MakeStyle MH2 asset + texture atlas: {result}")
            QMessageBox.information(self, "MakeStyle Export Complete", f"Compiled to:\n{result}")
        else:
            QMessageBox.critical(self, "Compile Failed", result)
