"""Blender offline export of the existing studio model for interactive viewing.

blender -b model-studio.blend --python export_interactive_mesh.py -- --output model.mesh
Original source licenses also apply to these derived meshes.
"""
import argparse
import math
import struct
import sys
from pathlib import Path
import bpy

parser = argparse.ArgumentParser()
parser.add_argument('--output', required=True)
args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
records = []
radial = vertical = 0.0
for obj in list(bpy.context.scene.objects):
    if obj.type != 'MESH':
        continue
    mesh = obj.data
    mesh.calc_loop_triangles()
    print(f'Exporting {obj.name}: {len(mesh.loop_triangles)} triangles', flush=True)
    # Preserve sub-pixel fittings and engine contours without feeding the
    # runtime rasterizer the source models' duplicate simulation geometry.
    grid = .05 if len(mesh.loop_triangles)>9000 else 0
    normal_matrix = obj.matrix_world.to_3x3().inverted().transposed()
    positions, normals = [], []
    for vertex in mesh.vertices:
        p = obj.matrix_world @ vertex.co
        p.z -= 2.7
        if grid:
            p = type(p)(round(v/grid)*grid for v in p)
        positions.append(tuple(p))
        n = normal_matrix @ vertex.normal
        n.normalize()
        normals.append(tuple(n))
        radial = max(radial, math.hypot(p.x,p.y))
        vertical = max(vertical, abs(p.z))
    values = []
    for mat in mesh.materials:
        bsdf = mat.node_tree.nodes.get('Principled BSDF') if mat and mat.use_nodes else None
        values.append(sum(bsdf.inputs['Base Color'].default_value[:3])/3 if bsdf else .8)
    seen = set()
    for tri in mesh.loop_triangles:
        pts = tuple(positions[index] for index in tri.vertices)
        key = (tuple(sorted(pts)),tri.material_index)
        if len(set(pts))<3 or key in seen:
            continue
        seen.add(key)
        record = []
        for index in tri.vertices:
            n = normals[index] if tri.use_smooth else tuple(normal_matrix @ tri.normal)
            record.extend((*positions[index],*n))
        record.append(values[tri.material_index] if values else .8)
        records.append(record)
path = Path(args.output)
path.parent.mkdir(parents=True, exist_ok=True)
with path.open('wb') as stream:
    stream.write(struct.pack('<4sIff', b'LPM1', len(records), radial, vertical))
    for record in records:
        stream.write(struct.pack('<19f', *record))
print(f'{path}: {len(records)} triangles, {path.stat().st_size} bytes', flush=True)
