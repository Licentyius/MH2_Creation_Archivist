import os
import json
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QGroupBox, QLabel,
    QPushButton, QLineEdit, QComboBox, QCheckBox, QSlider, QSpinBox,
    QDoubleSpinBox, QSplitter, QPlainTextEdit, QFileDialog, QMessageBox,
    QScrollArea, QListWidget
)

from mh2_3d_viewer import parse_obj_raw, build_procedural_mannequin
from mh2_anim_prop_core import (
    StandaloneSkeleton, StandaloneBVH, StandaloneMHAnimTrack,
    StandaloneProp, scale_blender_bvh_file
)
from mh2_animation_widgets import (
    MiniCurvePreview, StandaloneRoomLayoutMap, AnimatedStageViewport
)
from mh2_scene_exporters import export_animated_scene

class MH2AnimationStudioTab(QWidget):
    """
    Standalone Animation, Rigging, Prop State Machine & Multi-Format Export Studio
    for MH2_Creation_Archivist.
    """

    def __init__(self, mh_glob):
        super().__init__()
        self.mh_glob = mh_glob
        self.skeleton = StandaloneSkeleton("default")
        self.bvh = None
        self.anim_track = StandaloneMHAnimTrack("studio_layout_walk", fps=24)

        self.base_verts = []
        self.base_uvs = []
        self.base_faces = []

        self.props_list = []
        self.current_prop = None
        self.keyring_storage = {}

        self.looping = False
        self.current_frame = 0
        self.total_frames = 100
        self.playback_timer = QTimer(self)
        self.playback_timer.timeout.connect(self._playback_tick)

        self._load_keyring_from_disk()
        self._init_ui()
        self._load_default_mannequin()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        splitter = QSplitter(Qt.Horizontal)

        # =========================================================
        # LEFT PANE: Rigging, FK Bone Rotator, NLA Masks & Easing
        # =========================================================
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_w = QWidget()
        l_lay = QVBoxLayout(left_w)
        l_lay.setSpacing(6)

        # 1. Character & Rig Loaders
        rig_grp = QGroupBox("1. Character Mesh & Skeleton Rig")
        rig_grid = QGridLayout(rig_grp)
        btn_load_char = QPushButton("Load Base .OBJ")
        btn_load_char.clicked.connect(self._pick_base_obj)
        btn_load_skel = QPushButton("Load .Skeleton + .MHW")
        btn_load_skel.clicked.connect(self._pick_skeleton_files)
        btn_load_anim = QPushButton("📂 Load .BVH / .MHANIM")
        btn_load_anim.clicked.connect(self._pick_animation_file)
        btn_scale_bvh = QPushButton("📐 Scale Blender BVH (10x)")
        btn_scale_bvh.clicked.connect(self._run_bvh_scaler)

        rig_grid.addWidget(btn_load_char, 0, 0)
        rig_grid.addWidget(btn_load_skel, 0, 1)
        rig_grid.addWidget(btn_load_anim, 1, 0)
        rig_grid.addWidget(btn_scale_bvh, 1, 1)
        l_lay.addWidget(rig_grp)

        # 2. Manual FK Bone Rotator
        fk_grp = QGroupBox("2. Direct FK Bone Poser")
        fk_lay = QGridLayout(fk_grp)
        self.bone_picker = QComboBox()
        self.bone_picker.currentTextChanged.connect(self._on_fk_bone_selected)
        fk_lay.addWidget(QLabel("Active Joint:"), 0, 0)
        fk_lay.addWidget(self.bone_picker, 0, 1)

        self.fk_sliders = {}
        for row_i, axis in enumerate(("Pitch (X)", "Yaw (Y)", "Roll (Z)"), start=1):
            sl = QSlider(Qt.Horizontal)
            sl.setRange(-180, 180)
            sl.setValue(0)
            sl.valueChanged.connect(self._on_fk_slider_changed)
            fk_lay.addWidget(QLabel(axis + ":"), row_i, 0)
            fk_lay.addWidget(sl, row_i, 1)
            self.fk_sliders[axis] = sl
        l_lay.addWidget(fk_grp)

        # 3. Minimalist NLA Track Masking
        nla_grp = QGroupBox("3. Track Masking Isolation (NLA)")
        nla_lay = QVBoxLayout(nla_grp)
        self.track_toggles = {}
        for grp_name in ("Hips & Legs", "Spine & Neck", "Arms & Hands"):
            cb = QCheckBox(f"👁️ View {grp_name}")
            cb.setChecked(True)
            cb.toggled.connect(lambda: self._set_frame(self.current_frame))
            nla_lay.addWidget(cb)
            self.track_toggles[grp_name] = cb
        l_lay.addWidget(nla_grp)

        # 4. Interpolation Easing Graph
        ease_grp = QGroupBox("4. Keyframe Easing Graph")
        ease_lay = QHBoxLayout(ease_grp)
        ease_left = QVBoxLayout()
        ease_left.addWidget(QLabel("Interpolation:"))
        self.cmb_easing = QComboBox()
        self.cmb_easing.addItems(["Linear", "Ease In-Out", "Fast Acceleration", "Sudden Deceleration", "Elastic Slam"])
        self.cmb_easing.currentTextChanged.connect(lambda txt: (self.curve_preview.set_curve_type(txt), self._set_frame(self.current_frame)))
        ease_left.addWidget(self.cmb_easing)
        ease_left.addStretch()
        self.curve_preview = MiniCurvePreview()
        ease_lay.addLayout(ease_left, 1)
        ease_lay.addWidget(self.curve_preview)
        l_lay.addWidget(ease_grp)

        # 5. Keyring Stance Library
        kr_grp = QGroupBox("5. Keyring Stance Library")
        kr_lay = QGridLayout(kr_grp)
        self.txt_stance = QLineEdit("custom_stance")
        btn_cap_stance = QPushButton("🔑 Capture")
        btn_cap_stance.clicked.connect(self._capture_keyring_stance)
        self.cmb_stances = QComboBox()
        btn_apply_stance = QPushButton("🎯 Apply")
        btn_apply_stance.clicked.connect(self._apply_keyring_stance)

        kr_lay.addWidget(self.txt_stance, 0, 0)
        kr_lay.addWidget(btn_cap_stance, 0, 1)
        kr_lay.addWidget(self.cmb_stances, 1, 0)
        kr_lay.addWidget(btn_apply_stance, 1, 1)
        l_lay.addWidget(kr_grp)
        l_lay.addStretch()

        left_scroll.setWidget(left_w)
        splitter.addWidget(left_scroll)

        # =========================================================
        # CENTER PANE: 3D Stage Viewport & Timeline Dopesheet
        # =========================================================
        center_w = QWidget()
        c_lay = QVBoxLayout(center_w)
        c_lay.setSpacing(6)

        # Viewport Top Controls
        vbar = QHBoxLayout()
        for lbl, yaw, pitch in [("Front", 0.0, 0.0), ("Side", 1.57, 0.0), ("3/4", 0.45, 0.22)]:
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, y=yaw, p=pitch: self.viewport.set_angles(y, p, 1.0))
            vbar.addWidget(b)

        chk_skel = QCheckBox("Skeleton")
        chk_skel.setChecked(True)
        chk_skel.toggled.connect(lambda c: (setattr(self.viewport, "show_skeleton", c), self.viewport.update()))
        chk_diam = QCheckBox("Diamond")
        chk_diam.setChecked(True)
        chk_diam.toggled.connect(lambda c: (setattr(self.viewport, "diamond_skeleton", c), self.viewport.update()))
        vbar.addWidget(chk_skel)
        vbar.addWidget(chk_diam)
        vbar.addStretch()
        c_lay.addLayout(vbar)

        self.viewport = AnimatedStageViewport("3D Animation & Prop Stage", 0.45, 0.22)
        c_lay.addWidget(self.viewport, 2)

        # Timeline Transport & Dopesheet
        tl_grp = QGroupBox("Timeline & Dopesheet Recorder")
        tl_lay = QVBoxLayout(tl_grp)

        f_row = QHBoxLayout()
        self.lbl_frame = QLabel("Frame: 0 / 99")
        self.frame_slider = QSlider(Qt.Horizontal)
        self.frame_slider.setRange(0, 99)
        self.frame_slider.valueChanged.connect(self._set_frame)
        self.fps_spin = QSpinBox()
        self.fps_spin.setRange(1, 120)
        self.fps_spin.setValue(24)
        self.fps_spin.setPrefix("FPS: ")
        f_row.addWidget(self.lbl_frame)
        f_row.addWidget(self.frame_slider, 1)
        f_row.addWidget(self.fps_spin)
        tl_lay.addLayout(f_row)

        t_btns = QHBoxLayout()
        btn_first = QPushButton("⏮")
        btn_first.clicked.connect(lambda: self._set_frame(0))
        btn_prev = QPushButton("◀")
        btn_prev.clicked.connect(lambda: self._set_frame(self.current_frame - 1))
        self.btn_play = QPushButton("▶ Play Loop")
        self.btn_play.setCheckable(True)
        self.btn_play.toggled.connect(self._toggle_playback)
        btn_next = QPushButton("▶")
        btn_next.clicked.connect(lambda: self._set_frame(self.current_frame + 1))
        btn_last = QPushButton("⏭")
        btn_last.clicked.connect(lambda: self._set_frame(self.total_frames - 1))

        btn_ins_key = QPushButton("◆ Insert Key")
        btn_ins_key.clicked.connect(self._insert_keyframe)
        btn_del_key = QPushButton("◇ Delete Key")
        btn_del_key.clicked.connect(self._delete_keyframe)
        btn_save_anim = QPushButton("💾 Compile .mhanim")
        btn_save_anim.clicked.connect(self._save_mhanim_dialog)
        btn_reset_pose = QPushButton("🔄 Rest Pose")
        btn_reset_pose.clicked.connect(self._reset_to_rest_pose)

        for w_btn in (btn_first, btn_prev, self.btn_play, btn_next, btn_last, btn_ins_key, btn_del_key, btn_save_anim, btn_reset_pose):
            t_btns.addWidget(w_btn)
        tl_lay.addLayout(t_btns)

        self.dopesheet_log = QPlainTextEdit()
        self.dopesheet_log.setReadOnly(True)
        self.dopesheet_log.setMaximumHeight(95)
        self.dopesheet_log.setStyleSheet("background-color: #111111; color: #00ff00; font-family: monospace; font-size: 11px;")
        tl_lay.addWidget(self.dopesheet_log)

        c_lay.addWidget(tl_grp, 1)
        splitter.addWidget(center_w)

        # =========================================================
        # RIGHT PANE: Prop Manager, 2D Room Map & Scene Exporter
        # =========================================================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_w = QWidget()
        r_lay = QVBoxLayout(right_w)
        r_lay.setSpacing(6)

        prop_grp = QGroupBox("Prop Manager & Socket Parenting")
        p_lay = QVBoxLayout(prop_grp)

        p_top = QHBoxLayout()
        btn_add_prop = QPushButton("+ Add Prop .OBJ")
        btn_add_prop.clicked.connect(self._add_prop_dialog)
        btn_drop_props = QPushButton("💥 Drop All")
        btn_drop_props.clicked.connect(self._drop_all_props)
        btn_rem_prop = QPushButton("❌ Remove")
        btn_rem_prop.clicked.connect(self._remove_selected_prop)
        p_top.addWidget(btn_add_prop)
        p_top.addWidget(btn_drop_props)
        p_top.addWidget(btn_rem_prop)
        p_lay.addLayout(p_top)

        self.prop_list_widget = QListWidget()
        self.prop_list_widget.setMaximumHeight(65)
        self.prop_list_widget.currentRowChanged.connect(self._on_prop_selected)
        p_lay.addWidget(self.prop_list_widget)

        sock_row = QHBoxLayout()
        self.chk_prop_parent = QCheckBox("Attach to Bone:")
        self.chk_prop_parent.toggled.connect(self._on_prop_parent_toggled)
        self.cmb_prop_bone = QComboBox()
        self.cmb_prop_bone.addItems(["hand_R", "hand_L", "head", "foot_L", "foot_R", "spine_03"])
        self.cmb_prop_bone.currentTextChanged.connect(self._on_prop_parent_toggled)
        sock_row.addWidget(self.chk_prop_parent)
        sock_row.addWidget(self.cmb_prop_bone, 1)
        p_lay.addLayout(sock_row)

        tf_grid = QGridLayout()
        self.prop_spins = {}
        for idx, (lbl, mn, mx, step, default) in enumerate([
            ("Pos X", -50.0, 50.0, 0.1, 0.0), ("Pos Y", -50.0, 50.0, 0.1, 0.0), ("Pos Z", -50.0, 50.0, 0.1, 0.0),
            ("Rot X", -360.0, 360.0, 5.0, 0.0), ("Rot Y", -360.0, 360.0, 5.0, 0.0), ("Rot Z", -360.0, 360.0, 5.0, 0.0),
            ("Scale", 0.01, 100.0, 0.1, 1.0)
        ]):
            sb = QDoubleSpinBox()
            sb.setRange(mn, mx)
            sb.setSingleStep(step)
            sb.setValue(default)
            sb.setDecimals(2)
            sb.valueChanged.connect(self._on_prop_spin_changed)
            tf_grid.addWidget(QLabel(lbl + ":"), idx // 2, (idx % 2) * 2)
            tf_grid.addWidget(sb, idx // 2, (idx % 2) * 2 + 1)
            self.prop_spins[lbl] = sb
        p_lay.addLayout(tf_grid)

        self.room_map = StandaloneRoomLayoutMap()
        self.room_map.coordinatesChanged.connect(self._on_map_prop_moved)
        self.room_map.roomResized.connect(self._on_map_room_resized)
        p_lay.addWidget(self.room_map, alignment=Qt.AlignCenter)
        r_lay.addWidget(prop_grp)

        # Multi-Format Scene Exporter
        exp_grp = QGroupBox("Multi-Format Animation & Prop Exporter")
        e_lay = QGridLayout(exp_grp)
        self.cmb_exp_fmt = QComboBox()
        self.cmb_exp_fmt.addItems([".glb", ".fbx", ".obj", ".dae"])
        self.chk_exp_ground = QCheckBox("Feet on Ground")
        self.chk_exp_ground.setChecked(True)
        self.chk_exp_ue = QCheckBox("Force +Z Up (UE5)")
        btn_export = QPushButton("🚀 Export Scene / Animation")
        btn_export.setStyleSheet("font-weight: bold; padding: 6px;")
        btn_export.clicked.connect(self._export_scene_dialog)

        e_lay.addWidget(QLabel("Format:"), 0, 0)
        e_lay.addWidget(self.cmb_exp_fmt, 0, 1)
        e_lay.addWidget(self.chk_exp_ground, 1, 0)
        e_lay.addWidget(self.chk_exp_ue, 1, 1)
        e_lay.addWidget(btn_export, 2, 0, 1, 2)
        r_lay.addWidget(exp_grp)
        r_lay.addStretch()

        right_scroll.setWidget(right_w)
        splitter.addWidget(right_scroll)

        splitter.setSizes([310, 480, 310])
        root.addWidget(splitter, 1)
        self._refresh_keyring_combo()
    # =====================================================================
    # CHARACTER, SKELETON & BVH LOADING
    # =====================================================================
    def _load_default_mannequin(self):
        verts, faces = build_procedural_mannequin("unisex", prefer_real_mh2=True)
        self.base_verts = verts
        self.base_uvs = []
        self.base_faces = faces
        self.skeleton.rest_verts = np.asarray(verts, dtype=np.float32)
        self.skeleton.posed_verts = self.skeleton.rest_verts.copy()
        self._refresh_stage()

    def _pick_base_obj(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Base Character .OBJ", self.mh_glob.env.path_userdata, "OBJ Files (*.obj)")
        if not path:
            return
        with open(path, "rb") as f:
            verts, uvs, faces = parse_obj_raw(f.read())
        self.base_verts = verts
        self.base_uvs = uvs
        self.base_faces = faces
        self.skeleton.rest_verts = np.asarray(verts, dtype=np.float32)
        self.skeleton.posed_verts = self.skeleton.rest_verts.copy()
        self.dopesheet_log.appendPlainText(f"Loaded character mesh: {os.path.basename(path)} ({len(verts)} verts)")
        self._refresh_stage()

    def _pick_skeleton_files(self):
        if not self.base_verts:
            QMessageBox.warning(self, "No Base Mesh", "Load a Base Character .OBJ first.")
            return
        skel_path, _ = QFileDialog.getOpenFileName(self, "Select .skeleton JSON", self.mh_glob.env.path_userdata, "Skeleton (*.skeleton *.json)")
        if not skel_path:
            return
        w_path, _ = QFileDialog.getOpenFileName(self, "Select Weights .mhw JSON (or Cancel for auto)", os.path.dirname(skel_path), "Weights (*.mhw *.json)")
        ok, msg = self.skeleton.load_skeleton_and_weights(skel_path, w_path, self.base_verts)
        if ok:
            self.bone_picker.blockSignals(True)
            self.bone_picker.clear()
            self.bone_picker.addItems(list(self.skeleton.bones.keys()))
            self.bone_picker.blockSignals(False)
            self.dopesheet_log.appendPlainText(msg)
            self._refresh_stage()
        else:
            QMessageBox.critical(self, "Skeleton Error", msg)

    def _pick_animation_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open Animation (.bvh or .mhanim)", self.mh_glob.env.path_userdata, "Animations (*.bvh *.mhanim)")
        if not path:
            return
        if path.lower().endswith(".bvh"):
            bvh = StandaloneBVH()
            ok, msg = bvh.load(path)
            if ok:
                self.bvh = bvh
                self.anim_track.clear()
                self.total_frames = max(1, bvh.frameCount)
                self.frame_slider.setRange(0, self.total_frames - 1)
                self._set_frame(0)
                self.dopesheet_log.appendPlainText(msg)
            else:
                QMessageBox.critical(self, "BVH Error", msg)
        else:
            ok, msg = self.anim_track.load_mhanim(path)
            if ok:
                self.bvh = None
                max_f = max(self.anim_track.keyframes.keys()) if self.anim_track.keyframes else 99
                self.total_frames = max(100, max_f + 1)
                self.frame_slider.setRange(0, self.total_frames - 1)
                self._set_frame(0)
                self.dopesheet_log.appendPlainText(msg)
            else:
                QMessageBox.critical(self, "MHAnim Error", msg)

    def _run_bvh_scaler(self):
        src, _ = QFileDialog.getOpenFileName(self, "Select Blender BVH to Scale (10x)", self.mh_glob.env.path_userdata, "BVH Files (*.bvh)")
        if not src:
            return
        out_dir = os.path.join(self.mh_glob.env.path_userdata, "animations")
        ok, res = scale_blender_bvh_file(src, out_dir)
        if ok:
            self.dopesheet_log.appendPlainText(f"Scaled BVH saved to: {res}")
            QMessageBox.information(self, "BVH Scaled", f"Created decimeter BVH:\n{res}")
        else:
            QMessageBox.critical(self, "Scale Failed", res)

    # =====================================================================
    # FK BONE POSING, NLA MASKS & TIMELINE PLAYBACK
    # =====================================================================
    def _is_bone_allowed_by_nla(self, bone_name):
        low = bone_name.lower()
        if any(k in low for k in ("root", "pelvis", "hip", "thigh", "shin", "calf", "foot", "toe")):
            return self.track_toggles["Hips & Legs"].isChecked()
        if any(k in low for k in ("spine", "chest", "neck", "head", "jaw", "eye")):
            return self.track_toggles["Spine & Neck"].isChecked()
        if any(k in low for k in ("clavicle", "shoulder", "upperarm", "forearm", "arm", "wrist", "hand", "finger", "thumb")):
            return self.track_toggles["Arms & Hands"].isChecked()
        return True

    def _on_fk_bone_selected(self, bname):
        bone = self.skeleton.bones.get(bname)
        if not bone:
            return
        deg = bone.fk_euler_deg
        for axis, val in zip(("Pitch (X)", "Yaw (Y)", "Roll (Z)"), deg):
            self.fk_sliders[axis].blockSignals(True)
            self.fk_sliders[axis].setValue(int(val))
            self.fk_sliders[axis].blockSignals(False)

    def _on_fk_slider_changed(self):
        bname = self.bone_picker.currentText()
        if not bname or bname not in self.skeleton.bones:
            return
        rx = self.fk_sliders["Pitch (X)"].value()
        ry = self.fk_sliders["Yaw (Y)"].value()
        rz = self.fk_sliders["Roll (Z)"].value()
        self.skeleton.set_bone_fk_rotation(bname, rx, ry, rz)
        self._refresh_stage()

    def _set_frame(self, frame_num):
        f = max(0, min(int(frame_num), max(0, self.total_frames - 1)))
        self.current_frame = f
        self.lbl_frame.setText(f"Frame: {f} / {self.total_frames - 1}")
        self.frame_slider.blockSignals(True)
        self.frame_slider.setValue(f)
        self.frame_slider.blockSignals(False)

        if self.skeleton.bones:
            if self.anim_track.keyframes:
                self.anim_track.evaluate_frame(f, self.skeleton, self.cmb_easing.currentText(), self._is_bone_allowed_by_nla)
            elif self.bvh:
                self.skeleton.apply_bvh_frame(self.bvh, f, self._is_bone_allowed_by_nla)
        self._refresh_stage()

    def _toggle_playback(self, playing):
        self.looping = playing
        if playing:
            self.btn_play.setText("⏸ Pause")
            self.playback_timer.start(int(1000 / max(1, self.fps_spin.value())))
        else:
            self.btn_play.setText("▶ Play Loop")
            self.playback_timer.stop()

    def _playback_tick(self):
        if not self.looping:
            return
        nxt = (self.current_frame + 1) % max(1, self.total_frames)
        self._set_frame(nxt)

    def _insert_keyframe(self):
        if not self.skeleton.bones:
            QMessageBox.information(self, "No Skeleton", "Load a .skeleton file first to record bone keyframes.")
            return
        self.anim_track.set_keyframe(self.current_frame, self.skeleton)
        self._update_dopesheet_display()

    def _delete_keyframe(self):
        self.anim_track.remove_keyframe(self.current_frame)
        self._update_dopesheet_display()

    def _update_dopesheet_display(self):
        keys = sorted(self.anim_track.keyframes.keys())
        if not keys:
            self.dopesheet_log.setPlainText("◆ Dopesheet Buffer Empty.")
            return
        lines = [f"=== {self.anim_track.name} ({len(keys)} Keyframes) ==="]
        for k in keys:
            lines.append(f" Frame {k:03d}: [◆ KEYFRAME DEPLOYED] ({len(self.anim_track.keyframes[k])} joints)")
        self.dopesheet_log.setPlainText("\n".join(lines))

    def _save_mhanim_dialog(self):
        out_dir = os.path.join(self.mh_glob.env.path_userdata, "animations")
        os.makedirs(out_dir, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Save .mhanim Sequence", os.path.join(out_dir, "sequence.mhanim"), "MHAnim (*.mhanim)")
        if path:
            self.anim_track.fps = self.fps_spin.value()
            ok, msg = self.anim_track.save_mhanim(path)
            if ok:
                self.dopesheet_log.appendPlainText(msg)
            else:
                QMessageBox.warning(self, "Save Failed", msg)

    def _reset_to_rest_pose(self):
        self.btn_play.setChecked(False)
        self.bvh = None
        if self.skeleton.bones:
            self.skeleton.rest_pose()
            for sl in self.fk_sliders.values():
                sl.blockSignals(True)
                sl.setValue(0)
                sl.blockSignals(False)
        self._refresh_stage()

    # =====================================================================
    # KEYRING STANCE PALETTE
    # =====================================================================
    def _keyring_path(self):
        return os.path.join(self.mh_glob.env.path_userdata, "studio_keyring_palette.json")

    def _load_keyring_from_disk(self):
        p = self._keyring_path()
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    self.keyring_storage = json.load(f)
            except Exception:
                self.keyring_storage = {}

    def _refresh_keyring_combo(self):
        self.cmb_stances.clear()
        self.cmb_stances.addItems(sorted(self.keyring_storage.keys()))

    def _capture_keyring_stance(self):
        if not self.skeleton.bones:
            return
        name = self.txt_stance.text().strip().lower().replace(" ", "_") or "custom_stance"
        self.keyring_storage[name] = {b: bone.matPoseLocal.tolist() for b, bone in self.skeleton.bones.items()}
        with open(self._keyring_path(), "w", encoding="utf-8") as f:
            json.dump(self.keyring_storage, f, indent=2)
        self._refresh_keyring_combo()
        self.dopesheet_log.appendPlainText(f"🔑 Captured stance '{name}' to keyring.")

    def _apply_keyring_stance(self):
        name = self.cmb_stances.currentText()
        if name in self.keyring_storage and self.skeleton.bones:
            self.anim_track.keyframes[self.current_frame] = self.keyring_storage[name]
            self._set_frame(self.current_frame)
            self._update_dopesheet_display()

    # =====================================================================
    # PROP MANAGER, BONE PARENTING & 2D ROOM MAP
    # =====================================================================
    def _add_prop_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select Prop .OBJ", self.mh_glob.env.path_userdata, "OBJ Files (*.obj)")
        if not path:
            return
        with open(path, "rb") as f:
            verts, uvs, faces = parse_obj_raw(f.read())
        name = os.path.splitext(os.path.basename(path))[0]
        prop = StandaloneProp(name, path, verts, uvs, faces)
        self.props_list.append(prop)
        self.prop_list_widget.addItem(name)
        self.prop_list_widget.setCurrentRow(len(self.props_list) - 1)
        self.room_map.props_ref = self.props_list
        self._refresh_stage()

    def _on_prop_selected(self, row):
        if 0 <= row < len(self.props_list):
            self.current_prop = self.props_list[row]
            self.room_map.selected_prop = self.current_prop
            self._sync_prop_ui_from_obj()
            self.room_map.update()

    def _sync_prop_ui_from_obj(self):
        p = self.current_prop
        if not p:
            return
        for sb in self.prop_spins.values():
            sb.blockSignals(True)
        self.prop_spins["Pos X"].setValue(float(p.position[0]))
        self.prop_spins["Pos Y"].setValue(float(p.position[1]))
        self.prop_spins["Pos Z"].setValue(float(p.position[2]))
        self.prop_spins["Rot X"].setValue(float(p.rotation[0]))
        self.prop_spins["Rot Y"].setValue(float(p.rotation[1]))
        self.prop_spins["Rot Z"].setValue(float(p.rotation[2]))
        self.prop_spins["Scale"].setValue(float(p.scale[0]))
        for sb in self.prop_spins.values():
            sb.blockSignals(False)

        self.chk_prop_parent.blockSignals(True)
        self.chk_prop_parent.setChecked(p.use_parenting)
        self.chk_prop_parent.blockSignals(False)
        self.room_map.set_prop_coordinates(p.position[0], p.position[2])

    def _on_prop_spin_changed(self):
        p = self.current_prop
        if not p:
            return
        p.position[:] = [self.prop_spins["Pos X"].value(), self.prop_spins["Pos Y"].value(), self.prop_spins["Pos Z"].value()]
        p.rotation[:] = [self.prop_spins["Rot X"].value(), self.prop_spins["Rot Y"].value(), self.prop_spins["Rot Z"].value()]
        s = self.prop_spins["Scale"].value()
        p.scale[:] = [s, s, s]
        self.room_map.set_prop_coordinates(p.position[0], p.position[2])
        self._refresh_stage()

    def _on_prop_parent_toggled(self):
        p = self.current_prop
        if not p:
            return
        if self.chk_prop_parent.isChecked():
            p.equip_to_bone(self.cmb_prop_bone.currentText(), self.skeleton)
        else:
            p.unequip(self.skeleton)
        self._refresh_stage()

    def _on_map_prop_moved(self, x, z):
        if self.current_prop:
            self.current_prop.position[0] = x
            self.current_prop.position[2] = z
            self._sync_prop_ui_from_obj()
            self._refresh_stage()

    def _on_map_room_resized(self, w, l):
        self.viewport.floor_size = max(w, l)
        self.viewport.update()

    def _drop_all_props(self):
        for p in self.props_list:
            p.unequip(self.skeleton)
        self.chk_prop_parent.setChecked(False)
        self._refresh_stage()

    def _remove_selected_prop(self):
        row = self.prop_list_widget.currentRow()
        if 0 <= row < len(self.props_list):
            self.props_list.pop(row)
            self.prop_list_widget.takeItem(row)
            self.current_prop = self.props_list[0] if self.props_list else None
            self.room_map.props_ref = self.props_list
            self.room_map.selected_prop = self.current_prop
            self.room_map.update()
            self._refresh_stage()

    # =====================================================================
    # 3D STAGE REFRESH & SCENE EXPORTER
    # =====================================================================
    def _refresh_stage(self):
        char_verts = self.skeleton.posed_verts.tolist() if self.skeleton.posed_verts is not None else self.base_verts
        if not char_verts:
            return

        # Combine character + active props into unified 3D buffers
        all_verts = list(char_verts)
        all_faces = list(self.base_faces)

        for prop in self.props_list:
            if not prop.visible:
                continue
            pv = prop.get_transformed_verts(self.skeleton)
            if not pv:
                continue
            v_off = len(all_verts)
            all_verts.extend(pv)
            for (v_tri, uv_tri) in prop.faces:
                all_faces.append(((v_tri[0] + v_off, v_tri[1] + v_off, v_tri[2] + v_off), (-1, -1, -1)))

        pts = np.asarray(char_verts, dtype=np.float64)
        vmin, vmax = pts.min(axis=0), pts.max(axis=0)
        center = ((vmin + vmax) * 0.5).tolist()
        span = max(float((vmax - vmin).max()), 1e-4)
        scale = 1.8 / span

        self.viewport.set_normalization_params(center, scale)
        norm_all = [((x - center[0]) * scale, (y - center[1]) * scale, (z - center[2]) * scale) for (x, y, z) in all_verts]
        self.viewport.skeleton_lines = self.skeleton.get_skeleton_lines()
        self.viewport.set_mesh(norm_all, self.base_uvs, all_faces, None, [], [])

    def _export_scene_dialog(self):
        ext = self.cmb_exp_fmt.currentText()
        out_dir = os.path.join(self.mh_glob.env.path_userdata, "exports")
        os.makedirs(out_dir, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export Animated Scene", os.path.join(out_dir, f"scene_export{ext}"), f"3D Scene (*{ext})")
        if not path:
            return
        ok, msg = export_animated_scene(
            filepath=path,
            format_type=ext,
            skeleton=self.skeleton,
            mesh_faces=self.base_faces,
            mesh_uvs=self.base_uvs,
            props_list=self.props_list,
            anim_track=self.anim_track,
            bvh=self.bvh,
            onground=self.chk_exp_ground.isChecked(),
            force_ue_axis=self.chk_exp_ue.isChecked(),
            scale=0.1,
            easing_type=self.cmb_easing.currentText(),
            nla_filter_fn=self._is_bone_allowed_by_nla,
        )
        if ok:
            QMessageBox.information(self, "Export Complete", msg)
        else:
            QMessageBox.critical(self, "Export Failed", msg)
