"""Offline aircraft studio renders using Blender Cycles (no display/GPU needed).

blender -b -t 4 --python blender_aircraft.py -- --output render-review --frames 0,30,60,90
Only writes review assets; never replaces the app's production atlas.
Original model license/source: assets/aircraft/idg-a320/PROVENANCE.md.
737-800 license/source: assets/aircraft/fg-b738/PROVENANCE.md.
"""
import argparse
import math
from pathlib import Path
import sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from build_aircraft_mesh import read_ac
from aircraft_models import MODELS, BLENDER_KINDS, visible, shade


def material(name, value, metallic=0, roughness=.38):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (value, value, value, 1)
    node.inputs["Roughness"].default_value = roughness
    node.inputs["Metallic"].default_value = metallic
    return mat


def aim(obj, point=(0, 0, 0)):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def cabin_windows(triangles, dark, scene):
    """Illustrative MAX cabin glazing, ray-fitted to the actual fuselage skin."""
    vertices = [Vector(p) for tri in triangles for p in tri]
    faces = [(i,i+1,i+2) for i in range(0,len(vertices),3)]
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)
    lo, hi = min(v.x for v in vertices), max(v.x for v in vertices)
    bottom, top = min(v.z for v in vertices), max(v.z for v in vertices)
    z = bottom + (top-bottom)*.65
    verts, polys = [], []
    for side in (-1,1):
        for index in range(48):
            if index in (0,23,24,47):
                continue
            x = lo + (hi-lo)*(.13 + .72*index/47)
            ring = []
            for step in range(12):
                angle = 2*math.pi*step/12
                location, normal, _, _ = tree.ray_cast(
                    Vector((x+.145*math.cos(angle),side*100,z+.20*math.sin(angle))),
                    Vector((0,-side,0)))
                if location is None:
                    break
                ring.append(tuple(location+Vector((0,side*.012,0))))
            if len(ring) == 12:
                base = len(verts)
                verts.extend(ring)
                polys.extend((base,base+i,base+i+1) for i in range(1,11))
    mesh = bpy.data.meshes.new('Illustrative MAX cabin glazing')
    mesh.from_pydata(verts, [], polys)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(dark)


def cabin_window_frames(fuselage_triangles, window_triangles, finish, scene):
    """Add slim, surface-fitted bezels around native E175 cabin glazing."""
    vertices = [Vector(p) for tri in fuselage_triangles for p in tri]
    faces = [(i, i + 1, i + 2) for i in range(0, len(vertices), 3)]
    tree = BVHTree.FromPolygons(vertices, faces, all_triangles=True)

    # Native windows share exact edge vertices. Group their disconnected
    # components so every bezel follows the authored location and dimensions.
    parent = {}

    def find(value):
        parent.setdefault(value, value)
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a

    for tri in window_triangles:
        points = [tuple(p) for p in tri]
        union(points[0], points[1])
        union(points[1], points[2])
    components = {}
    for point in parent:
        components.setdefault(find(point), []).append(Vector(point))

    verts, polys = [], []
    for points in components.values():
        lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
        hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
        # Only frame the 38 individual side-cabin windows. Cockpit glazing and
        # transparent lights are separate source objects.
        if hi.x - lo.x < .25 or hi.x - lo.x > .5 or abs((lo.y + hi.y) / 2) < 1:
            continue
        center_x, center_y, center_z = ((lo.x + hi.x) / 2,
                                        (lo.y + hi.y) / 2,
                                        (lo.z + hi.z) / 2)
        side = -1 if (lo.y + hi.y) < 0 else 1
        inner_x, inner_z = (hi.x - lo.x) / 2, (hi.z - lo.z) / 2
        rings = []
        for expand in (.045, .005):
            ring = []
            for step in range(16):
                angle = 2 * math.pi * step / 16
                x = center_x + (inner_x + expand) * math.cos(angle)
                z = center_z + (inner_z + expand) * math.sin(angle)
                location, _, _, _ = tree.ray_cast(Vector((x, side * 100, z)),
                                                   Vector((0, -side, 0)))
                if location is None:
                    location, _, _, _ = tree.find_nearest(Vector((x, center_y, z)), .6)
                if location is None:
                    ring = []
                    break
                ring.append(tuple(location + Vector((0, side * .018, 0))))
            rings.append(ring)
        if not all(len(ring) == 16 for ring in rings):
            continue
        base = len(verts)
        verts.extend(rings[0] + rings[1])
        for step in range(16):
            nxt = (step + 1) % 16
            polys.extend(((base + step, base + nxt, base + 16 + nxt),
                          (base + step, base + 16 + nxt, base + 16 + step)))
    mesh = bpy.data.meshes.new('E175 cabin window bezels')
    mesh.from_pydata(verts, [], polys)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(finish)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--frames', default='0,30,60,90')
    parser.add_argument('--samples', type=int, default=24)
    parser.add_argument('--model', choices=BLENDER_KINDS, default='a320')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 4
    scene.render.resolution_x = 720
    scene.render.resolution_y = 288
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = True
    scene.view_settings.view_transform = 'Standard'
    scene.world.use_nodes = True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.18,.18,.18,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value = .3
    white = material('Aircraft paint', .8, .04, .24)
    dark = material('Glazing, rubber and engine shadow', .018, .08, .11)
    metal = material('Polished engine metal', .5, .72, .17)
    secondary = material('Control surfaces and access panels', .58, .02, .46)
    glass = material('Reflective aircraft glazing', .028, .16, .07)
    glass_node = glass.node_tree.nodes.get('Principled BSDF')
    if glass_node and 'Coat Weight' in glass_node.inputs:
        glass_node.inputs['Coat Weight'].default_value = .42
    parts = [('fuselage', (0,0,0)), ('wings',(15.280,-1.06019,0)),
             ('hstab',(34.1512207,0,0)), ('vstab',(32.2535728,0,0)),
             ('nacelle',(13.6412088,-2.0771987,-5.755)),
             ('nacelle',(13.6412088,-2.0771987,5.755)),
             ('pylon-left',(13.6412088,-2.0771987,-5.755)),
             ('pylon-right',(13.6412088,-2.0771987,5.755))]
    parts += [('winglets',(15.280,-1.06019,0)),
              ('cfm56',(14.5822088,-2.0771987,-5.755)),
              ('cfm56',(14.5822088,-2.0771987,5.755))]
    source = ROOT/'assets/aircraft/idg-a320/source'
    if args.model == 'b738':
        source = ROOT/'assets/aircraft/fg-b738/source'
        parts = [(name, (0,0,0)) for name in
                 ('737-800', 'LWing', 'RWing', 'HorzStab', 'VertStab', 'winglet')]
    if args.model in MODELS:
        directory, names = MODELS[args.model]
        source = ROOT/'assets/aircraft'/directory/'source'
        parts = [(name, (0,0,0)) for name in names]
    def point(p):
        # Convert AC3D y-up to Blender z-up, centred on the complete aircraft.
        return (p[0]-(21.3 if args.model == 'a320' else 0), p[2], p[1])
    cabin_triangles = []
    cabin_window_triangles = []
    for index,(name,offset) in enumerate(parts):
        print(f'Importing {name}', flush=True)
        filtered = args.model in MODELS
        triangles = read_ac(source/f'{name}.ac', offset, named=True, metadata=True,
                            object_filter=(lambda n: visible(args.model, n)) if filtered else None)
        verts, faces, lookup, shades, smooth = [], [], {}, [], []
        for record in triangles:
            object_name, tri, source_material = record
            lower = object_name.lower()
            if args.model == 'b38m' and lower == 'fuselage':
                cabin_triangles.append([point(p) for p in tri])
            if args.model == 'e175' and lower == 'fuselage.001':
                cabin_triangles.append([point(p) for p in tri])
            if args.model == 'e175' and lower in ('cylinder.003', 'cylinder.004'):
                cabin_window_triangles.append([point(p) for p in tri])
            if args.model == 'b738' and any(token in lower for token in
                    ('strut', 'mglh', 'mgrh', 'geardoor', 'gdmid', 'gdouter', 'mgdouter')):
                continue  # Clean in-flight presentation, no extended landing gear.
            face = []
            for p in tri:
                p = point(p)
                if p not in lookup:
                    lookup[p] = len(verts)
                    verts.append(p)
                face.append(lookup[p])
            faces.append(face)
            shades.append(shade(args.model, object_name, source_material))
            smooth.append(not any(token in lower for token in
                                  ('fan', 'blade', 'exhaust', 'enginecore', 'propeller',
                                   'wheel', 'strut', 'hinge', 'pitot')))
        print(f'Parsed {name}: {len(verts)} vertices / {len(faces)} triangles', flush=True)
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        # Swapping the up axis reverses handedness; reverse source winding.
        # Retain authored normals rather than flood-filling this non-manifold
        # simulation mesh (doors and duplicate internal surfaces share edges).
        mesh.flip_normals()
        obj = bpy.data.objects.new(f'{name}-{index}', mesh)
        scene.collection.objects.link(obj)
        obj.data.materials.append(white)
        obj.data.materials.append(dark)
        obj.data.materials.append(metal)
        obj.data.materials.append(secondary)
        obj.data.materials.append(glass)
        for polygon, material_index, use_smooth in zip(mesh.polygons, shades, smooth):
            polygon.use_smooth = use_smooth
            polygon.material_index = material_index
        print(f'Imported {name}: {len(faces)} faces', flush=True)

    if args.model == 'b38m' and cabin_triangles:
        cabin_windows(cabin_triangles, glass, scene)
    if args.model == 'e175' and cabin_triangles and cabin_window_triangles:
        cabin_window_frames(cabin_triangles, cabin_window_triangles, secondary, scene)
    if args.model in MODELS:
        # Normalize build-stage presentation size and center, not aircraft data.
        # Keeping geometry near the original studio scale also normalizes light.
        meshes = [obj.data for obj in scene.objects if obj.type == 'MESH']
        coords = [v.co.copy() for mesh in meshes for v in mesh.vertices]
        low = [min(v[i] for v in coords) for i in range(3)]
        high = [max(v[i] for v in coords) for i in range(3)]
        scale = 38 / (high[0]-low[0])
        center = Vector(((low[0]+high[0])/2, (low[1]+high[1])/2, (low[2]+high[2])/2))
        for mesh in meshes:
            for v in mesh.vertices:
                v.co = (v.co-center)*scale + Vector((0,0,2.7))
            mesh.update()

    bpy.ops.object.camera_add(location=(-35,-60,35))
    camera = bpy.context.object
    camera.data.type = 'ORTHO'
    coords = [v.co for obj in scene.objects if obj.type == 'MESH' for v in obj.data.vertices]
    elevation = math.radians(27)
    radial_extent = max(math.hypot(v.x,v.y) for v in coords)
    vertical_extent = max(abs(v.z-2.7)*math.cos(elevation)
                          + math.hypot(v.x,v.y)*math.sin(elevation) for v in coords)
    camera.data.ortho_scale = max(radial_extent*2, vertical_extent*5) * 1.06
    print(f'Full-rotation camera scale: {camera.data.ortho_scale:.2f}', flush=True)
    scene.camera = camera
    for name,loc,power,size in [('Key',(-20,-25,45),15000,25),
                               ('Fill',(10,30,25),6000,20),
                               ('Rim',(30,5,35),11000,18)]:
        bpy.ops.object.light_add(type='AREA', location=loc)
        light = bpy.context.object
        light.name = name
        light.data.energy = power
        light.data.shape = 'DISK'
        light.data.size = size
        aim(light)
    frames = range(120) if args.frames == 'all' else [int(v) for v in args.frames.split(',')]
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    for frame in frames:
        print(f'Rendering frame {frame}', flush=True)
        angle = math.radians(35 + frame*3)
        elevation = math.radians(27)
        camera.location = (-70*math.sin(angle)*math.cos(elevation),
                            70*math.cos(angle)*math.cos(elevation),70*math.sin(elevation)+2.7)
        aim(camera, (0,0,2.7))
        scene.render.filepath = str(output / f'{args.model}-{frame:03d}.png')
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output/f'{args.model}-studio.blend'))


if __name__ == '__main__':
    main()
