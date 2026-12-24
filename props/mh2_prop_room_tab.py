# -*- coding: utf-8 -*-
"""
Dedicated Standalone Prop, Particle FX & Architectural Room Studio Tab
Ported from Elvaerwyn_MH2's Prop & Emitter Suite for MH2_Creation_Archivist.
"""

import os
import json
import math
import random
import struct
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter, QColor, QBrush
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QGroupBox, QLabel, QPushButton, QComboBox, QCheckBox, QDoubleSpinBox,
    QListWidget, QListWidgetItem, QSplitter, QScrollArea, QFileDialog,
    QMessageBox
)

from core.mh2_standalone_core import get_app_folder
from ui.mh2_3d_viewer import parse_obj_raw, build_procedural_mannequin
from core.mh2_anim_prop_core import StandaloneProp
from animation.mh2_animation_widgets import StandaloneRoomLayoutMap, AnimatedStageViewport
from core.mh2_scene_exporters import export_animated_scene

# =====================================================================
# 1. BUILT-IN PROPS & PARTICLE FX MANIFEST
# =====================================================================
DEFAULT_PROPS_MANIFEST = {
    "cone": {
        "name": "Ethereal Flame Torch (Cone)", "type": "EMITTER", "mesh_path": "cone.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "hand_R",
        "max_particles": 450, "particle_draw_size": 27.0, "color_rgba": [1.0, 0.55, 0.1, 1.0],
        "physics": {"initialSpeed": {"min": 4.5, "max": 9.0}, "gravity": {"x": 0.0, "y": -2.5, "z": 0.0}}
    },
    "upward_shower_stream": {
        "name": "Upward Shower Stream", "type": "EMITTER", "mesh_path": "ball.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": False, "default_bone": "None",
        "max_particles": 800, "particle_draw_size": 20.0, "color_rgba": [0.4, 0.7, 1.0, 0.75],
        "spread_angle": 15.0,
        "physics": {"initialSpeed": {"min": 10.0, "max": 14.0}, "gravity": {"x": 0.0, "y": -9.8, "z": 0.0}}
    },
    "circle": {
        "name": "Rain Cloud Emitter", "type": "EMITTER", "mesh_path": "donut1.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "head",
        "max_particles": 500, "particle_draw_size": 24.0, "color_rgba": [0.6, 0.8, 1.0, 0.85],
        "physics": {"initialSpeed": {"min": 0.5, "max": 2.0}, "gravity": {"x": 0.0, "y": -9.8, "z": 0.0}}
    },
    "torch_01": {
        "name": "Fire Magic Torch", "type": "EMITTER", "mesh_path": "donut1.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "hand_R",
        "max_particles": 400, "particle_draw_size": 32.0, "color_rgba": [1.0, 0.4, 0.0, 1.0],
        "physics": {"initialSpeed": {"min": 6.0, "max": 12.0}, "gravity": {"x": 0.0, "y": -2.0, "z": 0.0}}
    },
    "wizard_wand_01": {
        "name": "Archmage Fire Wand", "type": "EMITTER", "mesh_path": "gear.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "hand_R",
        "max_particles": 350, "particle_draw_size": 16.0, "color_rgba": [1.0, 0.5, 0.1, 1.0],
        "physics": {"initialSpeed": {"min": 8.0, "max": 14.0}, "gravity": {"x": 0.0, "y": -1.2, "z": 0.0}}
    },
    "cosmic_staff": {
        "name": "Cosmic Void Staff", "type": "EMITTER", "mesh_path": "staff.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "hand_R",
        "max_particles": 250, "particle_draw_size": 34.0, "color_rgba": [0.55, 0.2, 1.0, 0.9],
        "physics": {"initialSpeed": {"min": 2.0, "max": 5.0}, "gravity": {"x": 0.0, "y": -6.5, "z": 0.0}}
    },
    "magic_shield": {
        "name": "Ethereal Energy Shield", "type": "EMITTER", "mesh_path": "plane.obj",
        "is_mesh_visible": True, "is_emitting": True, "use_parenting": True, "default_bone": "hand_L",
        "max_particles": 200, "particle_draw_size": 26.0, "color_rgba": [0.0, 0.85, 1.0, 0.7],
        "spread_angle": 75.0,
        "physics": {"initialSpeed": {"min": 1.0, "max": 2.5}, "gravity": {"x": 0.0, "y": 0.0, "z": 0.0}}
    },
    "healing_aura": {
        "name": "Ambient Healing Field", "type": "EMITTER", "mesh_path": "gear.obj",
        "is_mesh_visible": False, "is_emitting": True, "use_parenting": True, "default_bone": "pelvis",
        "max_particles": 220, "particle_draw_size": 18.0, "color_rgba": [0.2, 1.0, 0.4, 0.85],
        "spread_angle": 65.0,
        "physics": {"initialSpeed": {"min": 1.5, "max": 5.0}, "gravity": {"x": 0.0, "y": 0.4, "z": 0.0}}
    },
}

# =====================================================================
# 2. BINARY GLB & PROCEDURAL PRIMITIVE LOADER
# =====================================================================
def load_glb_raw(filepath):
    with open(filepath, "rb") as f:
        magic, _, _ = struct.unpack("<4sII", f.read(12))
        if magic != b"glTF":
            raise ValueError("Invalid GLB magic header")
        c0_len, _ = struct.unpack("<II", f.read(8))
        gltf = json.loads(f.read(c0_len).decode("utf-8"))
        c1_len, _ = struct.unpack("<II", f.read(8))
        bin_buf = f.read(c1_len)

    accessors = gltf.get("accessors", [])
    views = gltf.get("bufferViews", [])
    verts, faces = [], []
    v_off = 0

    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            attrs = prim.get("attributes", {})
            if "POSITION" not in attrs:
                continue
            pa = accessors[attrs["POSITION"]]
            pv = views[pa["bufferView"]]
            stride = pv.get("byteStride", 12)
            off = pv.get("byteOffset", 0) + pa.get("byteOffset", 0)
            count = pa["count"]
            seg = bin_buf[off:off + count * stride]
            if stride == 12:
                arr = np.frombuffer(seg, dtype=np.float32).reshape(-1, 3)
            else:
                flat = np.frombuffer(seg, dtype=np.float32)
                sf = stride // 4
                arr = np.array([flat[i * sf:i * sf + 3] for i in range(count)], dtype=np.float32)
            verts.extend([(float(x), float(y), float(z)) for x, y, z in arr])

            if "indices" in prim:
                ia = accessors[prim["indices"]]
                iv = views[ia["bufferView"]]
                ioff = iv.get("byteOffset", 0) + ia.get("byteOffset", 0)
                dt = np.uint16 if ia.get("componentType") == 5123 else np.uint32
                idxs = np.frombuffer(bin_buf[ioff:ioff + iv["byteLength"]], dtype=dt)[:ia["count"]]
                for i in range(0, len(idxs) - 2, 3):
                    faces.append(((int(idxs[i]) + v_off, int(idxs[i + 1]) + v_off, int(idxs[i + 2]) + v_off), (-1, -1, -1)))
            v_off += len(arr)
    return verts, [], faces

def make_fallback_primitive(shape_hint="cube", scale=0.18):
    s = scale
    if "cone" in shape_hint or "torch" in shape_hint or "staff" in shape_hint:
        segs = 12
        verts = [(0.0, s * 1.4, 0.0), (0.0, -s * 0.6, 0.0)]
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            verts.append((math.cos(a) * s * 0.5, -s * 0.6, math.sin(a) * s * 0.5))
        faces = []
        for i in range(segs):
            nxt = (i + 1) % segs
            faces.append(((0, 2 + i, 2 + nxt), (-1, -1, -1)))
            faces.append(((1, 2 + nxt, 2 + i), (-1, -1, -1)))
        return verts, [], faces
    verts = [
        (-s, -s, -s), (s, -s, -s), (s, s, -s), (-s, s, -s),
        (-s, -s, s), (s, -s, s), (s, s, s), (-s, s, s)
    ]
    tris = [
        (0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7),
        (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6),
        (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)
    ]
    return verts, [], [(t, (-1, -1, -1)) for t in tris]

# =====================================================================
# 3. STANDALONE EMITTER PROP & PARTICLE VIEWPORT
# =====================================================================
class StandaloneEmitterProp(StandaloneProp):
    def __init__(self, name, obj_path, verts, uvs, faces, profile=None):
        super().__init__(name, obj_path, verts, uvs, faces)
        p = profile or {}
        self.prop_id = str(p.get("id", name)).lower().strip()
        self.object_type = str(p.get("type", "STATIC")).upper().strip()
        self.is_mesh_visible = bool(p.get("is_mesh_visible", True))
        self.is_emitting = bool(p.get("is_emitting", self.object_type == "EMITTER"))
        self.max_particles = int(p.get("max_particles", p.get("particle_count", 300)))
        self.particle_draw_size = float(p.get("particle_draw_size", 24.0))
        self.particle_color = list(p.get("color_rgba", p.get("particle_color", [1.0, 0.5, 0.1, 1.0])))
        while len(self.particle_color) < 4:
            self.particle_color.append(1.0)

        phys = p.get("physics", {})
        spd = phys.get("initialSpeed", {})
        self.speed_min = float(p.get("speed_min", spd.get("min", 2.0)))
        self.speed_max = float(p.get("speed_max", spd.get("max", 5.0)))
        grav = phys.get("gravity", p.get("gravity", [0.0, -2.5, 0.0]))
        if isinstance(grav, dict):
            self.gravity = [float(grav.get("x", 0.0)), float(grav.get("y", -2.5)), float(grav.get("z", 0.0))]
        else:
            self.gravity = [float(grav[0]), float(grav[1]), float(grav[2])]
        self.spread_angle = float(p.get("spread_angle", 20.0))
        self.pool = []

    def step_particles(self, dt, skeleton=None):
        if self.object_type != "EMITTER" or not self.is_emitting:
            return
        world_m = self.get_world_matrix(skeleton)
        origin = world_m[:3, 3].copy()

        unit_scale = 0.08
        rad_spread = math.radians(self.spread_angle)
        burst = 4 if self.max_particles > 300 else 2

        if len(self.pool) < self.max_particles:
            for _ in range(burst):
                ang = random.uniform(-rad_spread, rad_spread)
                az = random.uniform(0.0, 2.0 * math.pi)
                spd = random.uniform(self.speed_min, self.speed_max) * unit_scale
                vy = math.cos(ang) * spd
                horiz = math.sin(ang) * spd
                vx = math.cos(az) * horiz
                vz = math.sin(az) * horiz
                self.pool.append({
                    "pos": origin.copy(),
                    "vel": np.array([vx, vy, vz], dtype=np.float32),
                    "age": 0.0,
                    "life": random.uniform(0.55, 1.35)
                })

        g_vec = np.array(self.gravity, dtype=np.float32) * unit_scale
        alive = []
        for pt in self.pool:
            pt["age"] += dt
            if pt["age"] < pt["life"]:
                pt["pos"] += pt["vel"] * dt
                pt["vel"] += g_vec * dt
                alive.append(pt)
        self.pool = alive

class PropRoomViewport(AnimatedStageViewport):
    def __init__(self, label="3D Prop & Particle FX Stage", yaw=0.45, pitch=0.22):
        super().__init__(label, yaw, pitch)
        self.active_props = []

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.isVisible() or not self.active_props:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        cy, sy = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        scale = min(w, h) * 0.38 * self.zoom
        cx, center_y = w * 0.5, h * 0.52

        for prop in self.active_props:
            if not prop.visible or prop.object_type != "EMITTER" or not prop.pool:
                continue
            raw_pts = [tuple(p["pos"]) for p in prop.pool]
            norm_pts = self._to_norm_pts(raw_pts)
            proj_pts, _ = self._project_points(norm_pts, cy, sy, cp, sp, scale, cx, center_y)

            r = int(min(255, max(0, prop.particle_color[0] * 255)))
            g = int(min(255, max(0, prop.particle_color[1] * 255)))
            b = int(min(255, max(0, prop.particle_color[2] * 255)))
            base_a = int(min(255, max(40, prop.particle_color[3] * 220)))
            rad = max(2.0, min(18.0, prop.particle_draw_size * 0.14 * self.zoom))

            painter.setPen(Qt.NoPen)
            for pt_2d, p_obj in zip(proj_pts, prop.pool):
                fade = max(0.15, 1.0 - (p_obj["age"] / max(p_obj["life"], 0.01)))
                painter.setBrush(QBrush(QColor(r, g, b, int(base_a * fade))))
                painter.drawEllipse(pt_2d, rad * fade, rad * fade)
# =====================================================================
# 4. MASTER PROP, PARTICLE FX & ROOM STUDIO TAB
# =====================================================================
class MH2PropRoomTab(QWidget):
    """Dedicated Standalone Prop, Particle FX & Room Floor Studio Tab."""

    def __init__(self, mh_glob, anim_tab_ref=None):
        super().__init__()
        self.mh_glob = mh_glob
        self.anim_tab_ref = anim_tab_ref
        self.manifest = self._load_manifest()
        self.props_list = []
        self.current_prop = None
        self.is_syncing_ui = False
        self.show_body_model = True

        self.base_verts = []
        self.base_uvs = []
        self.base_faces = []

        self._init_ui()
        self._populate_prop_base_meshes()

        self.fx_timer = QTimer(self)
        self.fx_timer.timeout.connect(self._tick_fx_loop)
        self.fx_timer.start(33)

    def _scan_data_files(self, sub_folder, extensions):
        roots = []
        for base in (get_app_folder(), os.getcwd()):
            if base:
                d = os.path.join(base, "data", sub_folder) if sub_folder else os.path.join(base, "data")
                if os.path.isdir(d) and d not in roots:
                    roots.append(d)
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

    def _manifest_path(self):
        # Check bundled data/props/props_config.json first, then userdata
        bundled = [p for p in self._scan_data_files("props", (".json",)) if os.path.basename(p).lower() == "props_config.json"]
        if bundled:
            return bundled[0]
        return os.path.join(self.mh_glob.env.path_userdata, "props_config.json")

    def _load_manifest(self):
        p = self._manifest_path()
        if os.path.isfile(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and data:
                    return data
            except Exception:
                pass
        return dict(DEFAULT_PROPS_MANIFEST)

    def _save_manifest(self):
        out_p = os.path.join(self.mh_glob.env.path_userdata, "props_config.json")
        try:
            with open(out_p, "w", encoding="utf-8") as f:
                json.dump(self.manifest, f, indent=4)
        except Exception:
            pass

    def _get_live_skeleton(self):
        if self.anim_tab_ref and getattr(self.anim_tab_ref, "skeleton", None):
            return self.anim_tab_ref.skeleton
        return None

    def _populate_prop_base_meshes(self):
        objs = self._scan_data_files("bases", (".obj",))
        self.prop_base_combo.blockSignals(True)
        self.prop_base_combo.clear()
        self.prop_base_combo.addItem("Live Animation Rig", "")
        default_idx = 0
        for i, obj_p in enumerate(objs, start=1):
            parent = os.path.basename(os.path.dirname(obj_p))
            lbl = f"{parent}/{os.path.basename(obj_p)}" if parent.lower() != "bases" else os.path.basename(obj_p)
            self.prop_base_combo.addItem(lbl, obj_p)
            if "hm08" in os.path.basename(obj_p).lower() and default_idx == 0:
                default_idx = i
        if default_idx == 0 and objs:
            default_idx = 1
        self.prop_base_combo.setCurrentIndex(default_idx)
        self.prop_base_combo.blockSignals(False)
        self._on_prop_base_selected(default_idx)

    def _on_prop_base_selected(self, idx):
        obj_p = self.prop_base_combo.itemData(idx)
        if obj_p and os.path.isfile(obj_p):
            with open(obj_p, "rb") as f:
                self.base_verts, self.base_uvs, self.base_faces = parse_obj_raw(f.read())
            self._refresh_3d_stage()
        else:
            self._load_stage_character()

    def _load_stage_character(self):
        skel = self._get_live_skeleton()
        if skel and skel.posed_verts is not None and len(skel.posed_verts) > 0:
            self.base_verts = skel.posed_verts.tolist()
            self.base_faces = self.anim_tab_ref.base_faces
        else:
            self.base_verts, self.base_faces = build_procedural_mannequin("unisex", prefer_real_mh2=True)
        self._refresh_3d_stage()

    def _on_toggle_body_visible(self, checked):
        self.show_body_model = checked
        self.btn_toggle_body.setText("👁️ Show Body" if checked else "🙈 Body Hidden")
        self._refresh_3d_stage()

    def _init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        splitter = QSplitter(Qt.Horizontal)

        # =========================================================
        # LEFT PANE: Prop/FX Catalog + Transform + 2D Room Map
        # =========================================================
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_w = QWidget()
        l_lay = QVBoxLayout(left_w)
        l_lay.setSpacing(6)

        cat_grp = QGroupBox("1. Props & Particle FX Presets")
        cat_lay = QVBoxLayout(cat_grp)
        self.preset_list = QListWidget()
        self.preset_list.setMaximumHeight(120)
        for key, info in self.manifest.items():
            if not isinstance(info, dict):
                continue
            tag = "🔥 FX" if str(info.get("type", "")).upper() == "EMITTER" else "📦 Prop"
            item = QListWidgetItem(f"[{tag}] {info.get('name', key)}")
            item.setData(Qt.UserRole, key)
            self.preset_list.addItem(item)
        self.preset_list.itemDoubleClicked.connect(self._deploy_selected_preset)
        cat_lay.addWidget(self.preset_list)

        cat_btns = QHBoxLayout()
        btn_deploy = QPushButton("➕ Deploy Preset")
        btn_deploy.clicked.connect(lambda: self._deploy_selected_preset(self.preset_list.currentItem()))
        btn_import_mesh = QPushButton("📂 Import .OBJ / .GLB")
        btn_import_mesh.clicked.connect(self._import_external_prop)
        cat_btns.addWidget(btn_deploy)
        cat_btns.addWidget(btn_import_mesh)
        cat_lay.addLayout(cat_btns)
        l_lay.addWidget(cat_grp)

        # Transform Sliders
        tf_grp = QGroupBox("2. Prop Transform (Position / Rotation / Scale)")
        tf_form = QFormLayout(tf_grp)
        self.tf_spins = {}
        for key, mn, mx, step, val in [
            ("Pos X", -50.0, 50.0, 0.1, 0.0), ("Pos Y", -50.0, 50.0, 0.1, 0.0), ("Pos Z", -50.0, 50.0, 0.1, 0.0),
            ("Pitch (X)", -360.0, 360.0, 5.0, 0.0), ("Yaw (Y)", -360.0, 360.0, 5.0, 0.0), ("Roll (Z)", -360.0, 360.0, 5.0, 0.0),
            ("Scale", 0.01, 50.0, 0.1, 1.0)
        ]:
            sb = QDoubleSpinBox()
            sb.setRange(mn, mx)
            sb.setSingleStep(step)
            sb.setValue(val)
            sb.setDecimals(2)
            sb.valueChanged.connect(self._on_transform_changed)
            tf_form.addRow(key + ":", sb)
            self.tf_spins[key] = sb
        l_lay.addWidget(tf_grp)

        # 2D Room Boundary Planner Map
        map_grp = QGroupBox("3. 2D Room Floor Planner (Drag Prop or Orange Walls)")
        map_lay = QVBoxLayout(map_grp)
        self.room_map = StandaloneRoomLayoutMap()
        self.room_map.coordinatesChanged.connect(self._on_map_moved_prop)
        self.room_map.roomResized.connect(self._on_map_resized_room)
        map_lay.addWidget(self.room_map, alignment=Qt.AlignCenter)
        l_lay.addWidget(map_grp)
        l_lay.addStretch()

        left_scroll.setWidget(left_w)
        splitter.addWidget(left_scroll)

        # =========================================================
        # CENTER PANE: 3D Prop & Particle FX Stage Viewport
        # =========================================================
        center_w = QWidget()
        c_lay = QVBoxLayout(center_w)
        c_lay.setSpacing(4)

        vbar = QHBoxLayout()
        for lbl, yaw, pitch in [("Front", 0.0, 0.0), ("Side", 1.57, 0.0), ("Back", 3.14, 0.0), ("3/4", 0.45, 0.22)]:
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, y=yaw, p=pitch: self.viewport.set_angles(y, p, 1.0))
            vbar.addWidget(b)

        self.prop_base_combo = QComboBox()
        self.prop_base_combo.setMinimumWidth(140)
        self.prop_base_combo.currentIndexChanged.connect(self._on_prop_base_selected)
        vbar.addWidget(self.prop_base_combo)

        btn_sync_char = QPushButton("🔄 Sync Anim")
        btn_sync_char.setToolTip("Sync live posed mesh & skeleton from Animation Studio")
        btn_sync_char.clicked.connect(lambda: (self.prop_base_combo.setCurrentIndex(0), self._load_stage_character()))
        vbar.addWidget(btn_sync_char)

        self.btn_toggle_body = QPushButton("👁️ Show Body")
        self.btn_toggle_body.setCheckable(True)
        self.btn_toggle_body.setChecked(True)
        self.btn_toggle_body.toggled.connect(self._on_toggle_body_visible)
        vbar.addWidget(self.btn_toggle_body)

        vbar.addStretch()
        c_lay.addLayout(vbar)

        self.viewport = PropRoomViewport("3D Prop & Particle FX Stage", 0.45, 0.22)
        c_lay.addWidget(self.viewport, 1)
        splitter.addWidget(center_w)

        # =========================================================
        # RIGHT PANE: Active Scene Props, Bone Parenting & FX Mixer
        # =========================================================
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_w = QWidget()
        r_lay = QVBoxLayout(right_w)
        r_lay.setSpacing(6)

        act_grp = QGroupBox("Active Room Props & Socket Parenting")
        a_lay = QVBoxLayout(act_grp)
        self.active_list = QListWidget()
        self.active_list.setMaximumHeight(90)
        self.active_list.currentRowChanged.connect(self._on_active_prop_selected)
        a_lay.addWidget(self.active_list)

        self.chk_prop_vis = QCheckBox("Prop Visible in Scene")
        self.chk_prop_vis.setChecked(True)
        self.chk_prop_vis.toggled.connect(self._on_vis_toggled)
        a_lay.addWidget(self.chk_prop_vis)

        self.chk_parenting = QCheckBox("Enable Bone Socket Parenting")
        self.chk_parenting.toggled.connect(self._on_parenting_toggled)
        a_lay.addWidget(self.chk_parenting)

        bone_row = QHBoxLayout()
        bone_row.addWidget(QLabel("Target Bone:"))
        self.cmb_bone = QComboBox()
        self.cmb_bone.addItems(["hand_R", "hand_L", "head", "pelvis", "spine03", "foot_R", "foot_L"])
        self.cmb_bone.currentTextChanged.connect(self._on_parenting_toggled)
        bone_row.addWidget(self.cmb_bone, 1)
        a_lay.addLayout(bone_row)

        act_btns = QHBoxLayout()
        btn_equip = QPushButton("⚡ Equip to Hand")
        btn_equip.clicked.connect(lambda: (self.cmb_bone.setCurrentText("hand_R"), self.chk_parenting.setChecked(True)))
        btn_drop = QPushButton("💥 Drop All")
        btn_drop.clicked.connect(self._drop_all_props)
        btn_rem = QPushButton("❌ Remove")
        btn_rem.clicked.connect(self._remove_selected_prop)
        act_btns.addWidget(btn_equip)
        act_btns.addWidget(btn_drop)
        act_btns.addWidget(btn_rem)
        a_lay.addLayout(act_btns)
        r_lay.addWidget(act_grp)

        # Particle Emitter & Physics Mixer
        fx_grp = QGroupBox("Particle Emitter & Physics Mixer")
        fx_lay = QVBoxLayout(fx_grp)

        fx_top = QHBoxLayout()
        btn_add_fx = QPushButton("✨ Convert to FX")
        btn_add_fx.clicked.connect(self._convert_to_emitter)
        btn_rem_fx = QPushButton("Stop FX")
        btn_rem_fx.clicked.connect(self._strip_emitter)
        fx_top.addWidget(btn_add_fx)
        fx_top.addWidget(btn_rem_fx)
        fx_lay.addLayout(fx_top)

        self.chk_ghost = QCheckBox("👻 Ghost Mode (Hide Mesh, Show Particles Only)")
        self.chk_ghost.toggled.connect(self._on_ghost_toggled)
        fx_lay.addWidget(self.chk_ghost)

        self.chk_emitting = QCheckBox("Enable Active Particle Emission Loop")
        self.chk_emitting.setChecked(True)
        self.chk_emitting.toggled.connect(self._on_emit_toggled)
        fx_lay.addWidget(self.chk_emitting)

        fx_form = QFormLayout()
        self.fx_spins = {}
        for lbl, mn, mx, step, val in [
            ("Max Particles", 10, 2000, 25, 300),
            ("Draw Size", 1.0, 200.0, 2.0, 24.0),
            ("Gravity Y", -50.0, 50.0, 0.5, -2.5),
            ("Gravity X", -50.0, 50.0, 0.5, 0.0),
            ("Spread Angle", 0.0, 180.0, 5.0, 20.0),
        ]:
            sb = QDoubleSpinBox()
            sb.setRange(mn, mx)
            sb.setSingleStep(step)
            sb.setValue(val)
            sb.valueChanged.connect(self._on_fx_mixer_changed)
            fx_form.addRow(lbl + ":", sb)
            self.fx_spins[lbl] = sb
        fx_lay.addLayout(fx_form)

        fx_btns = QHBoxLayout()
        btn_flush = QPushButton("🧹 Flush Particles")
        btn_flush.clicked.connect(self._flush_particles)
        btn_save_json = QPushButton("💾 Save Preset JSON")
        btn_save_json.clicked.connect(self._save_current_prop_json)
        fx_btns.addWidget(btn_flush)
        fx_btns.addWidget(btn_save_json)
        fx_lay.addLayout(fx_btns)
        r_lay.addWidget(fx_grp)

        # Scene Exporter
        exp_grp = QGroupBox("Export Combined Prop Scene")
        exp_lay = QHBoxLayout(exp_grp)
        self.cmb_exp_fmt = QComboBox()
        self.cmb_exp_fmt.addItems([".glb", ".obj", ".dae"])
        btn_exp = QPushButton("📦 Export Room Scene")
        btn_exp.setStyleSheet("font-weight: bold; padding: 5px;")
        btn_exp.clicked.connect(self._export_room_scene)
        exp_lay.addWidget(self.cmb_exp_fmt)
        exp_lay.addWidget(btn_exp, 1)
        r_lay.addWidget(exp_grp)
        r_lay.addStretch()

        right_scroll.setWidget(right_w)
        splitter.addWidget(right_scroll)

        splitter.setSizes([320, 540, 320])
        root.addWidget(splitter, 1)

    # =================================================================
    # INTERACTIVE HANDLERS
    # =================================================================
    def _deploy_selected_preset(self, item):
        if not item:
            return
        key = item.data(Qt.UserRole)
        profile = self.manifest.get(key, {})
        name = profile.get("name", key)
        raw_mesh = profile.get("mesh_path", "")
        target_bn = os.path.basename(raw_mesh).lower()

        # Recursively find matching .obj or .glb inside data/props/ (and subfolders)
        all_prop_files = self._scan_data_files("props", (".obj", ".glb"))
        found_path = next((p for p in all_prop_files if os.path.basename(p).lower() == target_bn), "")

        if found_path:
            if found_path.lower().endswith(".glb"):
                verts, uvs, faces = load_glb_raw(found_path)
            else:
                with open(found_path, "rb") as f:
                    verts, uvs, faces = parse_obj_raw(f.read())
        else:
            verts, uvs, faces = make_fallback_primitive(key, scale=0.14)

        prop = StandaloneEmitterProp(name, found_path or key, verts, uvs, faces, profile)
        if profile.get("use_parenting"):
            prop.equip_to_bone(profile.get("default_bone", "hand_R"), self._get_live_skeleton())

        self.props_list.append(prop)
        self.active_list.addItem(name)
        self.active_list.setCurrentRow(len(self.props_list) - 1)
        self.room_map.props_ref = self.props_list
        self.viewport.active_props = self.props_list
        self._refresh_3d_stage()

    def _import_external_prop(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Prop (.OBJ or .GLB)", self.mh_glob.env.path_userdata, "3D Props (*.obj *.glb)")
        if not path:
            return
        if path.lower().endswith(".glb"):
            verts, uvs, faces = load_glb_raw(path)
        else:
            with open(path, "rb") as f:
                verts, uvs, faces = parse_obj_raw(f.read())
        name = os.path.splitext(os.path.basename(path))[0]
        prop = StandaloneEmitterProp(name, path, verts, uvs, faces, {"type": "STATIC"})
        self.props_list.append(prop)
        self.active_list.addItem(name)
        self.active_list.setCurrentRow(len(self.props_list) - 1)
        self.room_map.props_ref = self.props_list
        self.viewport.active_props = self.props_list
        self._refresh_3d_stage()

    def _on_active_prop_selected(self, row):
        if not (0 <= row < len(self.props_list)):
            self.current_prop = None
            return
        self.current_prop = self.props_list[row]
        self.room_map.selected_prop = self.current_prop
        self._sync_ui_from_prop(self.current_prop)
        self.room_map.update()

    def _sync_ui_from_prop(self, p: StandaloneEmitterProp):
        self.is_syncing_ui = True
        for sb in self.tf_spins.values():
            sb.blockSignals(True)
        self.tf_spins["Pos X"].setValue(float(p.position[0]))
        self.tf_spins["Pos Y"].setValue(float(p.position[1]))
        self.tf_spins["Pos Z"].setValue(float(p.position[2]))
        self.tf_spins["Pitch (X)"].setValue(float(p.rotation[0]))
        self.tf_spins["Yaw (Y)"].setValue(float(p.rotation[1]))
        self.tf_spins["Roll (Z)"].setValue(float(p.rotation[2]))
        self.tf_spins["Scale"].setValue(float(p.scale[0]))
        for sb in self.tf_spins.values():
            sb.blockSignals(False)

        self.chk_prop_vis.setChecked(p.visible)
        self.chk_parenting.setChecked(p.use_parenting)
        if p.parent_bone != "None":
            self.cmb_bone.setCurrentText(p.parent_bone)

        self.chk_ghost.setChecked(not p.is_mesh_visible)
        self.chk_emitting.setChecked(p.is_emitting)

        for sb in self.fx_spins.values():
            sb.blockSignals(True)
        self.fx_spins["Max Particles"].setValue(float(p.max_particles))
        self.fx_spins["Draw Size"].setValue(float(p.particle_draw_size))
        self.fx_spins["Gravity Y"].setValue(float(p.gravity[1]))
        self.fx_spins["Gravity X"].setValue(float(p.gravity[0]))
        self.fx_spins["Spread Angle"].setValue(float(p.spread_angle))
        for sb in self.fx_spins.values():
            sb.blockSignals(False)

        self.room_map.set_prop_coordinates(p.position[0], p.position[2])
        self.is_syncing_ui = False

    def _on_transform_changed(self):
        if self.is_syncing_ui or not self.current_prop:
            return
        p = self.current_prop
        p.position[:] = [self.tf_spins["Pos X"].value(), self.tf_spins["Pos Y"].value(), self.tf_spins["Pos Z"].value()]
        p.rotation[:] = [self.tf_spins["Pitch (X)"].value(), self.tf_spins["Yaw (Y)"].value(), self.tf_spins["Roll (Z)"].value()]
        s = self.tf_spins["Scale"].value()
        p.scale[:] = [s, s, s]
        self.room_map.set_prop_coordinates(p.position[0], p.position[2])
        self._refresh_3d_stage()

    def _on_vis_toggled(self, checked):
        if not self.is_syncing_ui and self.current_prop:
            self.current_prop.visible = checked
            self._refresh_3d_stage()

    def _on_parenting_toggled(self):
        if self.is_syncing_ui or not self.current_prop:
            return
        if self.chk_parenting.isChecked():
            self.current_prop.equip_to_bone(self.cmb_bone.currentText(), self._get_live_skeleton())
        else:
            self.current_prop.unequip(self._get_live_skeleton())
        self._refresh_3d_stage()

    def _on_ghost_toggled(self, checked):
        if not self.is_syncing_ui and self.current_prop:
            self.current_prop.is_mesh_visible = not checked
            self._refresh_3d_stage()

    def _on_emit_toggled(self, checked):
        if not self.is_syncing_ui and self.current_prop:
            self.current_prop.is_emitting = checked

    def _on_fx_mixer_changed(self):
        if self.is_syncing_ui or not self.current_prop:
            return
        p = self.current_prop
        p.max_particles = int(self.fx_spins["Max Particles"].value())
        p.particle_draw_size = float(self.fx_spins["Draw Size"].value())
        p.gravity[1] = float(self.fx_spins["Gravity Y"].value())
        p.gravity[0] = float(self.fx_spins["Gravity X"].value())
        p.spread_angle = float(self.fx_spins["Spread Angle"].value())

    def _convert_to_emitter(self):
        if self.current_prop:
            self.current_prop.object_type = "EMITTER"
            self.current_prop.is_emitting = True
            self.chk_emitting.setChecked(True)

    def _strip_emitter(self):
        if self.current_prop:
            self.current_prop.object_type = "STATIC"
            self.current_prop.is_emitting = False
            self.current_prop.pool.clear()
            self.chk_emitting.setChecked(False)
            self.viewport.update()

    def _flush_particles(self):
        if self.current_prop:
            self.current_prop.pool.clear()
            self.viewport.update()

    def _drop_all_props(self):
        skel = self._get_live_skeleton()
        for p in self.props_list:
            p.unequip(skel)
        self.chk_parenting.setChecked(False)
        self._refresh_3d_stage()

    def _remove_selected_prop(self):
        row = self.active_list.currentRow()
        if 0 <= row < len(self.props_list):
            self.props_list.pop(row)
            self.active_list.takeItem(row)
            self.current_prop = self.props_list[0] if self.props_list else None
            self.room_map.props_ref = self.props_list
            self.room_map.selected_prop = self.current_prop
            self.viewport.active_props = self.props_list
            self.room_map.update()
            self._refresh_3d_stage()

    def _on_map_moved_prop(self, x, z):
        if self.current_prop:
            self.current_prop.position[0] = x
            self.current_prop.position[2] = z
            self._sync_ui_from_prop(self.current_prop)
            self._refresh_3d_stage()

    def _on_map_resized_room(self, w, l):
        self.viewport.floor_size = max(w, l)
        self.viewport.update()

    def _save_current_prop_json(self):
        if not self.current_prop:
            return
        p = self.current_prop
        self.manifest[p.prop_id] = {
            "id": p.prop_id, "name": p.name, "type": p.object_type, "mesh_path": p.path,
            "is_mesh_visible": p.is_mesh_visible, "is_emitting": p.is_emitting,
            "use_parenting": p.use_parenting, "default_bone": p.parent_bone,
            "max_particles": p.max_particles, "particle_draw_size": p.particle_draw_size,
            "color_rgba": p.particle_color, "spread_angle": p.spread_angle,
            "physics": {"initialSpeed": {"min": p.speed_min, "max": p.speed_max}, "gravity": {"x": p.gravity[0], "y": p.gravity[1], "z": p.gravity[2]}}
        }
        self._save_manifest()
        QMessageBox.information(self, "Saved Preset", f"Saved '{p.name}' to props_config.json!")

    def _tick_fx_loop(self):
        if not self.isVisible() or not self.props_list:
            return
        skel = self._get_live_skeleton()
        any_active = False
        for prop in self.props_list:
            if prop.visible and prop.object_type == "EMITTER" and prop.is_emitting:
                prop.step_particles(0.033, skel)
                any_active = True
        if any_active:
            self.viewport.update()

    def _refresh_3d_stage(self):
        skel = self._get_live_skeleton()
        use_live_rig = (self.prop_base_combo.currentIndex() == 0)

        if use_live_rig and skel and skel.posed_verts is not None and len(skel.posed_verts) > 0:
            char_verts = skel.posed_verts.tolist()
            char_faces = self.anim_tab_ref.base_faces
        else:
            char_verts = self.base_verts
            char_faces = self.base_faces

        all_verts = list(char_verts) if (self.show_body_model and char_verts) else []
        all_faces = list(char_faces) if (self.show_body_model and char_faces) else []

        for prop in self.props_list:
            if not prop.visible or not prop.is_mesh_visible:
                continue
            pv = prop.get_transformed_verts(skel)
            if not pv:
                continue
            v_off = len(all_verts)
            all_verts.extend(pv)
            for (v_tri, _) in prop.faces:
                all_faces.append(((v_tri[0] + v_off, v_tri[1] + v_off, v_tri[2] + v_off), (-1, -1, -1)))

        ref_verts = char_verts if char_verts else all_verts
        if not ref_verts:
            self.viewport.set_mesh([], [], [], None, [], [])
            return

        pts = np.asarray(ref_verts, dtype=np.float64)
        vmin, vmax = pts.min(axis=0), pts.max(axis=0)
        center = ((vmin + vmax) * 0.5).tolist()
        span = max(float((vmax - vmin).max()), 1e-4)
        scale = 1.8 / span

        self.viewport.set_normalization_params(center, scale)
        norm_all = [((x - center[0]) * scale, (y - center[1]) * scale, (z - center[2]) * scale) for (x, y, z) in all_verts]
        self.viewport.skeleton_lines = skel.get_skeleton_lines() if (skel and self.show_body_model) else []
        self.viewport.set_mesh(norm_all, [], all_faces, None, [], [])

    def _export_room_scene(self):
        ext = self.cmb_exp_fmt.currentText()
        out_dir = os.path.join(self.mh_glob.env.path_userdata, "exports")
        os.makedirs(out_dir, exist_ok=True)
        path, _ = QFileDialog.getSaveFileName(self, "Export Prop Room Scene", os.path.join(out_dir, f"prop_room_scene{ext}"), f"3D Scene (*{ext})")
        if not path:
            return
        ok, msg = export_animated_scene(
            filepath=path,
            format_type=ext,
            skeleton=self._get_live_skeleton(),
            mesh_faces=self.base_faces,
            props_list=self.props_list,
            scale=0.1,
        )
        if ok:
            QMessageBox.information(self, "Export Complete", msg)
        else:
            QMessageBox.critical(self, "Export Failed", msg)
