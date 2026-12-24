import os
import json
import struct
import numpy as np
from scipy.spatial.transform import Rotation

def export_animated_scene(
    filepath,
    format_type,
    skeleton=None,
    mesh_faces=None,
    mesh_uvs=None,
    props_list=None,
    anim_track=None,
    bvh=None,
    onground=True,
    force_ue_axis=False,
    scale=0.1,
    easing_type="Linear",
    nla_filter_fn=None
):
    """Master dispatcher for standalone scene exporting."""
    fmt = format_type.lower().strip().lstrip(".")
    os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)

    if fmt == "obj":
        return _export_obj(filepath, skeleton, mesh_faces, mesh_uvs, props_list, anim_track, bvh, onground, scale, easing_type, nla_filter_fn)
    elif fmt == "glb":
        return _export_glb(filepath, skeleton, mesh_faces, mesh_uvs, props_list, onground, scale)
    elif fmt == "fbx":
        return _export_fbx(filepath, skeleton, mesh_faces, mesh_uvs, props_list, anim_track, bvh, onground, force_ue_axis, scale, easing_type, nla_filter_fn)
    elif fmt == "dae":
        return _export_dae(filepath, skeleton, props_list, scale)
    return False, f"Unsupported export format: {format_type}"

def _get_ground_offset(verts, onground):
    if not onground or verts is None or len(verts) == 0:
        return 0.0
    return float(np.min(verts[:, 1]))

def _export_obj(filepath, skeleton, faces, uvs, props_list, anim_track, bvh, onground, scale, easing_type, nla_filter_fn):
    is_anim = (anim_track and len(anim_track.keyframes) > 0) or (bvh is not None and bvh.frameCount > 1)
    base_path, ext = os.path.splitext(filepath)

    if is_anim and skeleton is not None:
        total_frames = (max(anim_track.keyframes.keys()) + 1) if (anim_track and anim_track.keyframes) else bvh.frameCount
        for f in range(total_frames):
            if anim_track and anim_track.keyframes:
                anim_track.evaluate_frame(f, skeleton, easing_type, nla_filter_fn)
            elif bvh:
                skeleton.apply_bvh_frame(bvh, f, nla_filter_fn)
            frame_file = f"{base_path}_{f:03d}{ext}"
            ok, msg = _write_single_obj(frame_file, skeleton, faces, uvs, props_list, onground, scale)
            if not ok:
                return False, msg
        return True, f"Exported {total_frames} OBJ frames to {os.path.dirname(filepath)}"
    else:
        return _write_single_obj(filepath, skeleton, faces, uvs, props_list, onground, scale)

def _write_single_obj(filepath, skeleton, faces, uvs, props_list, onground, scale):
    lines = ["# Exported by MH2 Standalone Animation Studio\n"]
    v_offset = 1
    vt_offset = 1

    if skeleton is not None and skeleton.posed_verts is not None and len(skeleton.posed_verts) > 0:
        verts = skeleton.posed_verts
        y_off = _get_ground_offset(verts, onground)
        lines.append("g character_base\n")
        for v in verts:
            lines.append(f"v {v[0]*scale:.5f} {(v[1]-y_off)*scale:.5f} {v[2]*scale:.5f}\n")
        if uvs:
            for uv in uvs:
                lines.append(f"vt {uv[0]:.5f} {1.0 - uv[1]:.5f}\n")
        if faces:
            for (v_tri, uv_tri) in faces:
                if uvs and uv_tri[0] >= 0:
                    lines.append(f"f {v_tri[0]+v_offset}/{uv_tri[0]+vt_offset} {v_tri[1]+v_offset}/{uv_tri[1]+vt_offset} {v_tri[2]+v_offset}/{uv_tri[2]+vt_offset}\n")
                else:
                    lines.append(f"f {v_tri[0]+v_offset} {v_tri[1]+v_offset} {v_tri[2]+v_offset}\n")
        v_offset += len(verts)
        if uvs:
            vt_offset += len(uvs)

    if props_list:
        for prop in props_list:
            if not prop.visible:
                continue
            p_verts = prop.get_transformed_verts(skeleton)
            if not p_verts:
                continue
            lines.append(f"g prop_{prop.name}\n")
            for v in p_verts:
                lines.append(f"v {v[0]*scale:.5f} {v[1]*scale:.5f} {v[2]*scale:.5f}\n")
            for (v_tri, _) in prop.faces:
                lines.append(f"f {v_tri[0]+v_offset} {v_tri[1]+v_offset} {v_tri[2]+v_offset}\n")
            v_offset += len(p_verts)

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.writelines(lines)
        return True, f"Saved OBJ: {os.path.basename(filepath)}"
    except Exception as e:
        return False, str(e)

def _export_glb(filepath, skeleton, faces, uvs, props_list, onground, scale):
    """Exports static or posed scene to binary glTF 2.0 (.glb)."""
    bin_chunks = bytearray()
    buffer_views = []
    accessors = []
    meshes = []
    nodes = []

    def add_bv(data_bytes, target=None):
        offset = len(bin_chunks)
        bin_chunks.extend(data_bytes)
        pad = (4 - (len(bin_chunks) % 4)) % 4
        bin_chunks.extend(b"\x00" * pad)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data_bytes)}
        if target:
            bv["target"] = target
        buffer_views.append(bv)
        return len(buffer_views) - 1

    def add_mesh_node(name, verts_arr, faces_list, y_shift=0.0):
        if len(verts_arr) == 0 or not faces_list:
            return
        v_scaled = verts_arr.copy().astype(np.float32)
        v_scaled[:, 1] -= y_shift
        v_scaled *= scale

        ind_list = []
        for (v_tri, _) in faces_list:
            ind_list.extend([v_tri[0], v_tri[1], v_tri[2]])
        ind_arr = np.array(ind_list, dtype=np.uint32)

        bv_pos = add_bv(v_scaled.tobytes(), 34962)
        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos, "componentType": 5126, "count": len(v_scaled), "type": "VEC3",
            "min": v_scaled.min(axis=0).tolist(), "max": v_scaled.max(axis=0).tolist()
        })

        bv_ind = add_bv(ind_arr.tobytes(), 34963)
        acc_ind = len(accessors)
        accessors.append({
            "bufferView": bv_ind, "componentType": 5125, "count": len(ind_arr), "type": "SCALAR",
            "min": [int(ind_arr.min())], "max": [int(ind_arr.max())]
        })

        mesh_idx = len(meshes)
        meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": acc_pos}, "indices": acc_ind, "mode": 4}]})
        nodes.append({"name": name, "mesh": mesh_idx})

    if skeleton is not None and skeleton.posed_verts is not None and faces:
        y_off = _get_ground_offset(skeleton.posed_verts, onground)
        add_mesh_node("Character_Base", skeleton.posed_verts, faces, y_shift=y_off)

    if props_list:
        for prop in props_list:
            if prop.visible:
                pv = np.array(prop.get_transformed_verts(skeleton), dtype=np.float32)
                add_mesh_node(prop.name, pv, prop.faces, y_shift=0.0)

    if not nodes:
        return False, "No visible geometry to export to GLB."

    gltf = {
        "asset": {"version": "2.0", "generator": "MH2 Standalone Animation Studio"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_chunks)}]
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_chunks)
    try:
        with open(filepath, "wb") as f:
            f.write(b"glTF")
            f.write(struct.pack("<II", 2, total_len))
            f.write(struct.pack("<I", len(json_bytes)) + b"JSON" + json_bytes)
            f.write(struct.pack("<I", len(bin_chunks)) + b"BIN\x00" + bytes(bin_chunks))
        return True, f"Saved GLB: {os.path.basename(filepath)}"
    except Exception as e:
        return False, str(e)

def _export_fbx(filepath, skeleton, faces, uvs, props_list, anim_track, bvh, onground, force_ue_axis, scale, easing_type, nla_filter_fn):
    """Exports ASCII FBX 7.4 with optional UE5 +Z axis swap and AnimationStack."""
    lines = [
        "; FBX 7.4.0 project file\n",
        "FBXHeaderExtension: {\n\tFBXHeaderVersion: 1003\n\tFBXVersion: 7400\n}\n",
        "GlobalSettings: {\n\tVersion: 1000\n\tProperties70: {\n"
    ]
    if force_ue_axis:
        lines.append('\t\tP: "UpAxis", "int", "Integer", "",2\n\t\tP: "FrontAxis", "int", "Integer", "",1\n\t\tP: "FrontAxisSign", "int", "Integer", "",-1\n')
    else:
        lines.append('\t\tP: "UpAxis", "int", "Integer", "",1\n\t\tP: "FrontAxis", "int", "Integer", "",2\n\t\tP: "FrontAxisSign", "int", "Integer", "",1\n')
    lines.append('\t\tP: "CoordAxis", "int", "Integer", "",0\n\t}\n}\nObjects: {\n')
    conns = []

    if skeleton is not None and skeleton.posed_verts is not None and faces:
        verts = skeleton.posed_verts
        y_off = _get_ground_offset(verts, onground)
        scaled = []
        for v in verts:
            if force_ue_axis:
                scaled.extend([v[0]*scale, v[2]*scale, (v[1]-y_off)*scale])
            else:
                scaled.extend([v[0]*scale, (v[1]-y_off)*scale, v[2]*scale])
        poly_idx = []
        for (v_tri, _) in faces:
            poly_idx.extend([v_tri[0], v_tri[1], ~v_tri[2]])

        lines.append('\tModel: 22000001, "Model::Character_Base", "Mesh" {\n\t\tVersion: 232\n\t}\n')
        lines.append('\tGeometry: 11000001, "Geometry::", "Mesh" {\n')
        lines.append(f'\t\tVertices: *{len(scaled)} {{\n\t\t\ta: {",".join(f"{x:.5f}" for x in scaled)}\n\t\t}}\n')
        lines.append(f'\t\tPolygonVertexIndex: *{len(poly_idx)} {{\n\t\t\ta: {",".join(str(i) for i in poly_idx)}\n\t\t}}\n\t}}\n')
        conns.append('\tC: "OO", 11000001, 22000001\n\tC: "OO", 22000001, 0\n')

        # Export Bones
        bone_ids = {}
        for idx, (bname, bone) in enumerate(skeleton.bones.items()):
            bid = 66000000 + idx
            bone_ids[bname] = bid
            hp = bone.poseheadPos * scale
            bx, by, bz = (hp[0], hp[2], hp[1]-y_off*scale) if force_ue_axis else (hp[0], hp[1]-y_off*scale, hp[2])
            lines.append(f'\tModel: {bid}, "Model::{bname}", "LimbNode" {{\n\t\tVersion: 232\n\t\tProperties70: {{\n')
            lines.append(f'\t\t\tP: "Lcl Translation", "LclTranslation", "", "A",{bx:.5f},{by:.5f},{bz:.5f}\n\t\t}}\n\t}}\n')
            if bone.parentname and bone.parentname in bone_ids:
                conns.append(f'\tC: "OO", {bid}, {bone_ids[bone.parentname]}\n')
            else:
                conns.append(f'\tC: "OO", {bid}, 0\n')

    lines.append("}\nConnections: {\n")
    lines.extend(conns)
    lines.append("}\n")

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.writelines(lines)
        return True, f"Saved FBX: {os.path.basename(filepath)}"
    except Exception as e:
        return False, str(e)

def _export_dae(filepath, skeleton, props_list, scale):
    xml = [
        '<?xml version="1.0" encoding="utf-8"?>',
        '<COLLADA xmlns="http://collada.org" version="1.4.1">',
        '  <asset><up_axis>Y_UP</up_axis></asset>',
        '  <library_visual_scenes><visual_scene id="Scene" name="Scene">'
    ]
    if props_list:
        for prop in props_list:
            if not prop.visible:
                continue
            m = prop.get_world_matrix(skeleton).copy()
            m[:3, 3] *= scale
            flat = " ".join(f"{x:.5f}" for x in m.flatten())
            xml.append(f'    <node id="Prop_{prop.name}" name="{prop.name}" type="NODE">')
            xml.append(f'      <matrix sid="transform">{flat}</matrix>')
            xml.append('    </node>')
    xml.append('  </visual_scene></library_visual_scenes>')
    xml.append('  <scene><instance_visual_scene url="#Scene"/></scene></COLLADA>')
    try:
        with open(filepath, "w", encoding="utf-8") as f:
            f.write("\n".join(xml))
        return True, f"Saved COLLADA DAE: {os.path.basename(filepath)}"
    except Exception as e:
        return False, str(e)
