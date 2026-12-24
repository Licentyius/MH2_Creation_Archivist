import os
import json
import math
import numpy as np
from scipy.spatial.transform import Rotation, Slerp

# =====================================================================
# 1. PURE NUMPY / SCIPY ROTATION & QUATERNION MATH
# =====================================================================
def euler_to_matrix(rx_rad, ry_rad, rz_rad, order="yzx"):
    angles = [ry_rad, rz_rad, rx_rad] if order == "yzx" else [rx_rad, ry_rad, rz_rad]
    rot = Rotation.from_euler(order, angles, degrees=False)
    mat = np.eye(4, dtype=np.float32)
    mat[:3, :3] = rot.as_matrix().astype(np.float32)
    return mat

def euler_deg_to_matrix(deg_x, deg_y, deg_z, order="xyz"):
    rot = Rotation.from_euler(order, [deg_x, deg_y, deg_z], degrees=True)
    mat = np.eye(4, dtype=np.float32)
    mat[:3, :3] = rot.as_matrix().astype(np.float32)
    return mat

def interpolate_transform_matrices(mat_a, mat_b, alpha):
    a = np.asarray(mat_a, dtype=np.float64)
    b = np.asarray(mat_b, dtype=np.float64)
    t = max(0.0, min(1.0, float(alpha)))

    rots = Rotation.from_matrix([a[:3, :3], b[:3, :3]])
    slerp = Slerp([0.0, 1.0], rots)
    out = np.eye(4, dtype=np.float32)
    out[:3, :3] = slerp([t]).as_matrix()[0].astype(np.float32)
    out[:3, 3] = ((1.0 - t) * a[:3, 3] + t * b[:3, 3]).astype(np.float32)
    return out

def compute_easing_factor(t, curve_type="Linear"):
    t = max(0.0, min(1.0, float(t)))
    if curve_type == "Ease In-Out":
        return t * t * (3.0 - 2.0 * t)
    elif curve_type == "Fast Acceleration":
        return t * t * t
    elif curve_type == "Sudden Deceleration":
        return 1.0 - pow(1.0 - t, 3)
    elif curve_type == "Elastic Slam":
        if t == 1.0:
            return 1.0
        return 1.0 - pow(2.0, -10.0 * t) * math.sin((t * 10.0 - 0.75) * ((2.0 * math.pi) / 3.0))
    return t

# =====================================================================
# 2. BLENDER BVH -> MH2 DECIMETER SCALER
# =====================================================================
def scale_blender_bvh_file(source_filename, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    base_name = os.path.basename(source_filename)
    dest_filename = os.path.join(out_dir, "scaled_" + base_name)
    start_x = None
    start_z = None

    try:
        with open(source_filename, "r", encoding="utf-8", errors="ignore") as source, open(dest_filename, "w", encoding="utf-8") as dest:
            for line in source:
                words = line.split()
                if not words:
                    dest.write(line)
                    continue

                if len(words) > 1 and words[1].upper() == "OFFSET":
                    vx = float(words[2]) * 10.0
                    vy = float(words[3]) * 10.0
                    vz = float(words[4]) * 10.0
                    dest.write(f"  OFFSET {vx:.4f} {vy:.4f} {vz:.4f}\n")
                    continue

                is_frame = False
                try:
                    float(words[0])
                    is_frame = True
                except (ValueError, IndexError):
                    pass

                if is_frame:
                    if start_x is None:
                        start_x = float(words[0])
                        start_z = float(words[2])
                    scaled_words = []
                    for i, word in enumerate(words):
                        val = float(word)
                        if i == 0:
                            val = (val - start_x) * 10.0
                        elif i == 1:
                            val *= -10.0
                        elif i == 2:
                            val = (val - start_z) * 10.0
                        scaled_words.append(f"{val:.4f}")
                    dest.write(" ".join(scaled_words) + "\n")
                    continue

                dest.write(line)

        return True, dest_filename
    except Exception as e:
        return False, str(e)

# =====================================================================
# 3. STANDALONE BVH LOADER
# =====================================================================
class StandaloneBVHJoint:
    def __init__(self, name):
        self.name = name
        self.end = name is None
        self.parent = None
        self.nChannels = 0
        self.children = []
        self.channelorder = [-1, -1, -1, -1, -1, -1]
        self.offset = np.zeros(3, dtype=np.float32)
        self.animdata = None
        self.matrixPoses = None
        self.finalPoses = None

    def initFrames(self, count):
        self.animdata = np.zeros((count, 6), dtype=np.float32)
        self.matrixPoses = np.zeros((count, 4, 4), dtype=np.float32)
        self.matrixPoses[:, :3, :3] = np.eye(3, dtype=np.float32)
        self.matrixPoses[:, 3, 3] = 1.0
        self.finalPoses = self.matrixPoses

class StandaloneBVH:
    def __init__(self, name="bvh_clip"):
        self.name = name
        self.filename = None
        self.joint_order = []
        self.joints = {}
        self.frameCount = 1
        self.frameTime = 1.0 / 24.0
        self.currentFrame = 0
        self.z_up = True
        self.rotationorder = "yzx"

    def load(self, filepath):
        self.filename = filepath
        self.name = os.path.splitext(os.path.basename(filepath))[0]
        self.joint_order.clear()
        self.joints.clear()

        try:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as fp:
                lines = [l.strip() for l in fp if l.strip()]
        except Exception as e:
            return False, str(e)

        idx = 0
        if not lines or lines[idx] != "HIERARCHY":
            return False, "Invalid BVH: missing HIERARCHY header."
        idx += 1

        channel_map = {"Xposition": 0, "Yposition": 1, "Zposition": 2, "Xrotation": 3, "Yrotation": 4, "Zrotation": 5}

        def parse_joint(parent, is_end=False):
            nonlocal idx
            header = lines[idx].split()
            jname = None if is_end else header[1]
            joint = StandaloneBVHJoint(jname)
            joint.parent = parent
            if parent:
                parent.children.append(joint)
            if jname:
                self.joints[jname] = joint
            self.joint_order.append(joint)
            idx += 1

            if lines[idx] != "{":
                raise ValueError("Expected '{' in BVH hierarchy")
            idx += 1

            off_parts = lines[idx].split()
            ox, oy, oz = float(off_parts[1]), float(off_parts[2]), float(off_parts[3])
            joint.offset = np.array([ox, oz, oy] if self.z_up else [ox, oy, oz], dtype=np.float32)
            idx += 1

            if not is_end:
                ch_parts = lines[idx].split()
                n_ch = int(ch_parts[1])
                joint.nChannels = n_ch
                for c_i, ch_name in enumerate(ch_parts[2:2 + n_ch]):
                    if ch_name in channel_map:
                        joint.channelorder[channel_map[ch_name]] = c_i
                idx += 1

            while idx < len(lines):
                tok = lines[idx].split()[0]
                if tok == "JOINT":
                    parse_joint(joint, is_end=False)
                elif tok == "End":
                    parse_joint(joint, is_end=True)
                elif tok == "}":
                    idx += 1
                    break
                else:
                    idx += 1

        try:
            parse_joint(None, is_end=False)
            while idx < len(lines) and lines[idx] != "MOTION":
                idx += 1
            idx += 1
            self.frameCount = int(lines[idx].split()[1])
            idx += 1
            self.frameTime = float(lines[idx].split()[2])
            idx += 1

            for j in self.joint_order:
                j.initFrames(self.frameCount)

            pi_mult = math.pi / 180.0
            for f in range(self.frameCount):
                if idx + f >= len(lines):
                    break
                vals = [float(x) for x in lines[idx + f].split()]
                ptr = 0
                for j in self.joint_order:
                    if j.nChannels > 0:
                        for ch_slot, m in enumerate(j.channelorder):
                            if m >= 0 and (ptr + m) < len(vals):
                                r = vals[ptr + m]
                                j.animdata[f, ch_slot] = 0.0 if -1e-4 < r < 1e-4 else r
                        ptr += j.nChannels

                        rx = pi_mult * j.animdata[f, 3]
                        ry = (-pi_mult if self.z_up else pi_mult) * j.animdata[f, 4]
                        rz = pi_mult * j.animdata[f, 5]
                        j.matrixPoses[f, :3, :3] = euler_to_matrix(rx, ry, rz, self.rotationorder)[:3, :3]
                        if j.parent is None:
                            j.matrixPoses[f, :3, 3] = j.animdata[f, :3]

            return True, f"Loaded {self.name} ({self.frameCount} frames)"
        except Exception as e:
            return False, f"BVH parse error: {e}"
# =====================================================================
# 4. STANDALONE SKELETON & LINEAR BLEND SKINNING
# =====================================================================
class StandaloneBone:
    def __init__(self, skel, name, parent_name, head_key, tail_key, localplane=0):
        self.skeleton = skel
        self.name = name
        self.parentname = parent_name
        self.parent = skel.bones[parent_name] if parent_name else None
        if self.parent:
            self.parent.children.append(self)
        self.children = []
        self.head = head_key
        self.tail = tail_key
        self.localplane = localplane

        self.bone_type = "DEFORM"
        self.color_group = None
        self.viewport_color = [0.5, 0.85, 1.0, 1.0]
        self.orientation = None

        self.headPos = np.zeros(3, dtype=np.float32)
        self.tailPos = np.zeros(3, dtype=np.float32)
        self.poseheadPos = np.zeros(3, dtype=np.float32)
        self.posetailPos = np.zeros(3, dtype=np.float32)

        self.matRestGlobal = np.eye(4, dtype=np.float32)
        self.invRestGlobal = np.eye(4, dtype=np.float32)
        self.matRestLocal = np.eye(4, dtype=np.float32)
        self.matPoseLocal = np.eye(4, dtype=np.float32)
        self.matPoseGlobal = np.eye(4, dtype=np.float32)
        self.matPoseVerts = np.eye(4, dtype=np.float32)
        self.length = 0.0
        self.fk_euler_deg = [0.0, 0.0, 0.0]

    def calc_rest_matrix(self, normal):
        diff = self.tailPos - self.headPos
        self.length = float(np.linalg.norm(diff))
        bone_dir = diff / self.length if self.length > 1e-6 else np.array([0.0, 1.0, 0.0], dtype=np.float32)

        if self.bone_type == "CONTROL":
            mat = np.eye(4, dtype=np.float32)
            mat[:3, 3] = self.headPos
            self.matRestGlobal = mat
        else:
            cross = np.cross(normal, bone_dir)
            nrm = np.linalg.norm(cross)
            z_axis = cross / nrm if nrm > 1e-6 else np.array([0.0, 0.0, 1.0], dtype=np.float32)
            x_axis = np.cross(bone_dir, z_axis)
            x_nrm = np.linalg.norm(x_axis)
            x_axis = x_axis / x_nrm if x_nrm > 1e-6 else np.array([1.0, 0.0, 0.0], dtype=np.float32)

            mat = np.eye(4, dtype=np.float32)
            mat[:3, 0] = x_axis
            mat[:3, 1] = bone_dir
            mat[:3, 2] = z_axis
            mat[:3, 3] = self.headPos
            self.matRestGlobal = mat

        self.invRestGlobal = np.linalg.inv(self.matRestGlobal)
        if self.parent:
            self.matRestLocal = np.dot(np.linalg.inv(self.parent.matRestGlobal), self.matRestGlobal)
        else:
            self.matRestLocal = self.matRestGlobal.copy()

    def calc_local_pose_mat(self, pose_mat):
        self.matPoseLocal = np.eye(4, dtype=np.float32)
        self.matPoseLocal[:3, :3] = pose_mat[:3, :3]
        self.matPoseLocal = np.dot(np.dot(self.invRestGlobal, self.matPoseLocal), self.matRestGlobal)
        if pose_mat.shape[1] == 4:
            trans = pose_mat[:3, 3]
            self.matPoseLocal[:3, 3] = np.dot(self.invRestGlobal[:3, :3], trans)

    def calc_global_pose_mat(self):
        if self.parent:
            self.matPoseGlobal = np.dot(self.parent.matPoseGlobal, np.dot(self.matRestLocal, self.matPoseLocal))
        else:
            self.matPoseGlobal = np.dot(self.matRestLocal, self.matPoseLocal)
        self.matPoseVerts = np.dot(self.matPoseGlobal, self.invRestGlobal)

    def update_posed_endpoints(self):
        h4 = np.array([self.headPos[0], self.headPos[1], self.headPos[2], 1.0], dtype=np.float32)
        t4 = np.array([self.tailPos[0], self.tailPos[1], self.tailPos[2], 1.0], dtype=np.float32)
        self.poseheadPos = np.dot(self.matPoseVerts, h4)[:3]
        self.posetailPos = np.dot(self.matPoseVerts, t4)[:3]

class StandaloneSkeleton:
    def __init__(self, name="default"):
        self.name = name
        self.filename = None
        self.bones = {}
        self.root = None
        self.joint_verts = {}
        self.planes = {}
        self.weights = {}
        self.rest_verts = None
        self.posed_verts = None

    def load_skeleton_and_weights(self, skel_path, weights_path, base_verts_yup):
        self.rest_verts = np.asarray(base_verts_yup, dtype=np.float32)
        self.posed_verts = self.rest_verts.copy()
        self.bones.clear()
        self.joint_verts.clear()
        self.planes.clear()
        self.weights.clear()
        self.root = None

        try:
            with open(skel_path, "r", encoding="utf-8") as f:
                sdata = json.load(f)
        except Exception as e:
            return False, f"Cannot read skeleton JSON: {e}"

        self.name = sdata.get("name", os.path.splitext(os.path.basename(skel_path))[0])
        self.joint_verts = sdata.get("joints", {})
        self.planes = sdata.get("planes", {})
        bdict = sdata.get("bones", {})

        for bname, val in bdict.items():
            if not val.get("parent"):
                self.root = bname
                break
        if not self.root:
            return False, "Skeleton JSON has no root bone."

        ordered = [self.root]
        idx = 0
        while idx < len(ordered):
            curr = ordered[idx]
            for bname, val in bdict.items():
                if bname not in ordered and val.get("parent") == curr:
                    ordered.append(bname)
            idx += 1

        color_themes = sdata.get("color_themes", {})
        for bname in ordered:
            val = bdict[bname]
            bone = StandaloneBone(self, bname, val.get("parent"), val["head"], val["tail"], val.get("rotation_plane", 0))
            bone.bone_type = val.get("type", "DEFORM")
            bone.color_group = val.get("color_group")
            bone.orientation = val.get("orientation")
            if bone.color_group and bone.color_group in color_themes:
                bone.viewport_color = color_themes[bone.color_group]
            bone.headPos = self._joint_mean(bone.head)
            bone.tailPos = self._joint_mean(bone.tail)
            self.bones[bname] = bone

        for bone in self.bones.values():
            bone.calc_rest_matrix(self._plane_normal(bone.localplane))

        if not weights_path or not os.path.isfile(weights_path):
            w_name = sdata.get("weights_file", "default_weights.mhw")
            candidate = os.path.join(os.path.dirname(skel_path), w_name)
            if os.path.isfile(candidate):
                weights_path = candidate

        if weights_path and os.path.isfile(weights_path):
            try:
                with open(weights_path, "r", encoding="utf-8") as wf:
                    wdata = json.load(wf)
                self._build_weight_arrays(wdata.get("weights", {}))
            except Exception as e:
                return False, f"Cannot read weights file: {e}"

        self.filename = skel_path
        self.rest_pose()
        return True, f"Loaded skeleton '{self.name}' ({len(self.bones)} bones, {len(self.weights)} weighted groups)."

    def _joint_mean(self, key):
        if isinstance(key, list) and len(key) == 3 and all(isinstance(x, float) for x in key):
            return np.array(key, dtype=np.float32)
        v_list = self.joint_verts.get(key, [])
        if not v_list or self.rest_verts is None:
            return np.zeros(3, dtype=np.float32)
        valid = [i for i in v_list if 0 <= i < len(self.rest_verts)]
        if not valid:
            return np.zeros(3, dtype=np.float32)
        return self.rest_verts[valid].mean(axis=0).astype(np.float32)

    def _plane_normal(self, plane_name):
        if isinstance(plane_name, str) and plane_name in self.planes:
            jnames = self.planes[plane_name][:3]
            v0, v1, v2 = self._joint_mean(jnames[0]), self._joint_mean(jnames[1]), self._joint_mean(jnames[2])
            d1, d2 = v1 - v0, v2 - v1
            n1, n2 = np.linalg.norm(d1), np.linalg.norm(d2)
            if n1 > 1e-6 and n2 > 1e-6:
                cross = np.cross(d2 / n2, d1 / n1)
                cn = np.linalg.norm(cross)
                if cn > 1e-6:
                    return (cross / cn).astype(np.float32)
        return np.array([0.0, 1.0, 0.0], dtype=np.float32)

    def _build_weight_arrays(self, raw_wdict):
        if self.rest_verts is None:
            return
        n_v = len(self.rest_verts)
        wtot = np.zeros(n_v, dtype=np.float32)
        for bname, pairs in raw_wdict.items():
            for vn, w in pairs:
                if 0 <= vn < n_v:
                    wtot[vn] += float(w)

        for bname, pairs in raw_wdict.items():
            if not pairs:
                continue
            vs, ws = [], []
            for vn, w in pairs:
                if 0 <= vn < n_v and wtot[vn] > 0:
                    nw = float(w) / wtot[vn]
                    if nw > 1e-4:
                        vs.append(vn)
                        ws.append(nw)
            if vs:
                v_arr = np.asarray(vs, dtype=np.int32)
                w_arr = np.asarray(ws, dtype=np.float32)
                order = np.argsort(v_arr)
                self.weights[bname] = (v_arr[order], w_arr[order])

        unweighted = np.nonzero(wtot == 0.0)[0]
        if len(unweighted) > 0:
            fallback = self.root
            if self.bones.get(self.root) and self.bones[self.root].bone_type == "CONTROL":
                for cand in ("hips", "pelvis", "spine", "spine01"):
                    if cand in self.bones:
                        fallback = cand
                        break
            if fallback in self.weights:
                ev, ew = self.weights[fallback]
                self.weights[fallback] = (
                    np.concatenate([ev, unweighted.astype(np.int32)]),
                    np.concatenate([ew, np.ones(len(unweighted), dtype=np.float32)])
                )
            else:
                self.weights[fallback] = (unweighted.astype(np.int32), np.ones(len(unweighted), dtype=np.float32))

    def rest_pose(self):
        for bone in self.bones.values():
            bone.matPoseLocal = np.eye(4, dtype=np.float32)
            bone.fk_euler_deg = [0.0, 0.0, 0.0]
            bone.calc_global_pose_mat()
            bone.update_posed_endpoints()
        self.update_skinning()

    def set_bone_fk_rotation(self, bone_name, deg_x, deg_y, deg_z):
        if bone_name not in self.bones:
            return
        bone = self.bones[bone_name]
        bone.fk_euler_deg = [float(deg_x), float(deg_y), float(deg_z)]
        bone.matPoseLocal = euler_deg_to_matrix(deg_x, deg_y, deg_z, order="xyz")
        self.recompute_hierarchy()

    def recompute_hierarchy(self):
        for bone in self.bones.values():
            bone.calc_global_pose_mat()
        for bone in self.bones.values():
            if bone.orientation and bone.orientation.get("align_to_axis") == "BONE_VECTOR":
                tname = bone.orientation.get("target_bone_tail")
                if tname in self.bones:
                    tbone = self.bones[tname]
                    tbone.matPoseLocal[:3, :3] = bone.matPoseLocal[:3, :3]
                    tbone.calc_global_pose_mat()
        for bone in self.bones.values():
            bone.update_posed_endpoints()
        self.update_skinning()

    def apply_bvh_frame(self, bvh: StandaloneBVH, frame: int, nla_filter_fn=None):
        f = max(0, min(frame, bvh.frameCount - 1))
        for bname, bone in self.bones.items():
            if nla_filter_fn and not nla_filter_fn(bname):
                bone.matPoseLocal = np.eye(4, dtype=np.float32)
            elif bname in bvh.joints:
                anim_mat = bvh.joints[bname].finalPoses[f].copy()
                if bname == self.root:
                    anim_mat[0, 3] = 0.0
                    forward_stride = anim_mat[1, 3]
                    anim_mat[2, 3] = forward_stride
                    anim_mat[1, 3] = 0.0
                bone.calc_local_pose_mat(anim_mat)
        self.recompute_hierarchy()

    def update_skinning(self):
        if self.rest_verts is None:
            return
        if not self.weights:
            self.posed_verts = self.rest_verts.copy()
            return
        n_v = len(self.rest_verts)
        out = np.zeros((n_v, 3), dtype=np.float32)
        homo = np.ones((n_v, 4), dtype=np.float32)
        homo[:, :3] = self.rest_verts
        for bname, (v_idxs, w_vals) in self.weights.items():
            bone = self.bones.get(bname)
            if bone is None or bone.bone_type == "CONTROL":
                continue
            transformed = np.dot(homo[v_idxs], bone.matPoseVerts.T)[:, :3]
            out[v_idxs] += transformed * w_vals[:, None]
        self.posed_verts = out

    def get_skeleton_lines(self):
        lines = []
        for bone in self.bones.values():
            p0 = tuple(float(x) for x in bone.poseheadPos)
            p1 = tuple(float(x) for x in bone.posetailPos)
            lines.append((p0, p1, bone.viewport_color, bone.bone_type == "CONTROL"))
        return lines

# =====================================================================
# 5. MHANIM TIMELINE & KEYFRAME INTERPOLATOR
# =====================================================================
class StandaloneMHAnimTrack:
    def __init__(self, name="studio_layout_walk", fps=24):
        self.name = name
        self.fps = fps
        self.keyframes = {}

    def clear(self):
        self.keyframes.clear()

    def set_keyframe(self, frame_number, skeleton: StandaloneSkeleton):
        frame_data = {bname: bone.matPoseLocal.tolist() for bname, bone in skeleton.bones.items()}
        self.keyframes[int(frame_number)] = frame_data

    def remove_keyframe(self, frame_number):
        self.keyframes.pop(int(frame_number), None)

    def evaluate_frame(self, frame_number, skeleton: StandaloneSkeleton, easing_type="Linear", nla_filter_fn=None):
        if not self.keyframes:
            return False
        keys = sorted(self.keyframes.keys())
        f = int(frame_number)

        if f <= keys[0] or f >= keys[-1]:
            pose_dict = self.keyframes[keys[0] if f <= keys[0] else keys[-1]]
            for bname, bone in skeleton.bones.items():
                if nla_filter_fn and not nla_filter_fn(bname):
                    bone.matPoseLocal = np.eye(4, dtype=np.float32)
                elif bname in pose_dict:
                    bone.matPoseLocal = np.array(pose_dict[bname], dtype=np.float32)
        else:
            prev_k = max(k for k in keys if k <= f)
            next_k = min(k for k in keys if k >= f)
            raw_t = 0.0 if prev_k == next_k else (f - prev_k) / float(next_k - prev_k)
            eased_t = compute_easing_factor(raw_t, easing_type)
            pose_a, pose_b = self.keyframes[prev_k], self.keyframes[next_k]
            for bname, bone in skeleton.bones.items():
                if nla_filter_fn and not nla_filter_fn(bname):
                    bone.matPoseLocal = np.eye(4, dtype=np.float32)
                elif bname in pose_a and bname in pose_b:
                    bone.matPoseLocal = interpolate_transform_matrices(pose_a[bname], pose_b[bname], eased_t)
                elif bname in pose_a:
                    bone.matPoseLocal = np.array(pose_a[bname], dtype=np.float32)

        skeleton.recompute_hierarchy()
        return True

    def save_mhanim(self, filename):
        if not self.keyframes:
            return False, "Timeline is empty. Insert at least one keyframe first."
        sorted_frames = sorted(self.keyframes.keys())
        timeline_list = [{"frame": fn, "bones": self.keyframes[fn]} for fn in sorted_frames]
        payload = {"animation_name": self.name, "fps": self.fps, "total_frames": len(timeline_list), "timeline": timeline_list}
        try:
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4, ensure_ascii=False)
            return True, f"Saved {os.path.basename(filename)}"
        except Exception as e:
            return False, str(e)

    def load_mhanim(self, filename):
        try:
            with open(filename, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.name = data.get("animation_name", os.path.splitext(os.path.basename(filename))[0])
            self.fps = int(data.get("fps", 24))
            self.keyframes.clear()
            for entry in data.get("timeline", []):
                self.keyframes[int(entry["frame"])] = entry["bones"]
            return True, f"Loaded '{self.name}' ({len(self.keyframes)} keyframes)."
        except Exception as e:
            return False, str(e)

# =====================================================================
# 6. STANDALONE PROP & STATE MACHINE
# =====================================================================
class StandaloneProp:
    def __init__(self, name, obj_path, verts, uvs, faces):
        self.name = name
        self.path = obj_path
        self.rest_verts = np.asarray(verts, dtype=np.float32)
        self.uvs = uvs
        self.faces = faces
        self.visible = True
        self.use_parenting = False
        self.parent_bone = "None"
        self.state = "IDLE"
        self.position = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        self.rotation = np.array([0.0, 0.0, 0.0], dtype=np.float32)
        self.scale = np.array([1.0, 1.0, 1.0], dtype=np.float32)
        self.local_offset_pos = np.array([0.0, 0.0, 0.0], dtype=np.float32)

    def get_world_matrix(self, skeleton: StandaloneSkeleton = None):
        local_m = euler_deg_to_matrix(self.rotation[0], self.rotation[1], self.rotation[2])
        if self.use_parenting and self.parent_bone != "None" and skeleton and self.parent_bone in skeleton.bones:
            bone = skeleton.bones[self.parent_bone]
            local_m[:3, 3] = self.local_offset_pos
            bone_m = np.eye(4, dtype=np.float32)
            bone_m[:3, :3] = bone.matPoseVerts[:3, :3]
            bone_m[:3, 3] = bone.poseheadPos
            return np.dot(bone_m, local_m)
        local_m[:3, 3] = self.position
        return local_m

    def get_transformed_verts(self, skeleton: StandaloneSkeleton = None):
        if len(self.rest_verts) == 0:
            return []
        scaled = self.rest_verts * self.scale
        world_m = self.get_world_matrix(skeleton)
        homo = np.ones((len(scaled), 4), dtype=np.float32)
        homo[:, :3] = scaled
        out = np.dot(homo, world_m.T)[:, :3]
        return [tuple(row) for row in out]

    def equip_to_bone(self, bone_name, skeleton: StandaloneSkeleton = None):
        self.use_parenting = True
        self.parent_bone = bone_name
        self.state = "USING"
        if skeleton and bone_name in skeleton.bones:
            bpos = skeleton.bones[bone_name].poseheadPos
            self.local_offset_pos = self.position - bpos
        else:
            self.local_offset_pos = np.array([0.0, 0.05, 0.0], dtype=np.float32)

    def unequip(self, skeleton: StandaloneSkeleton = None):
        if self.use_parenting and skeleton and self.parent_bone in skeleton.bones:
            world_m = self.get_world_matrix(skeleton)
            self.position = world_m[:3, 3].copy()
        self.use_parenting = False
        self.parent_bone = "None"
        self.state = "IDLE"
