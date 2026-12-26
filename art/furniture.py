"""
Models the furniture, guitar and plants. Run with Blender 5.3:

    blender -b -P art/furniture.py -- <output folder> [model,model] [preview]

Each model is saved as <name>.glb with its details baked into textures, ready
for art/pack.mjs. Shapes are written in the room's own axes: x right, y up and
z towards the viewer, in metres, with the origin on the floor.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]
MODELS = args[1].split(",") if len(args) > 1 else ["beanbag", "guitar", "desk", "chair", "plants", "bookshelf", "lounge"]
PREVIEW = len(args) > 2
rng = np.random.default_rng(3)
parts = []


def srgb(c):
    return (*[pow(int(c[i:i + 2], 16) / 255, 2.2) for i in (1, 3, 5)], 1)


# ---------- materials ----------

def base(name, rough=0.6, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    return m, m.node_tree, b


def grain_coords(nt, scale):
    """The 'grain' attribute holds each part's own coordinates, with x along the wood."""
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_name = "grain"
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = scale
    nt.links.new(a.outputs["Vector"], mapping.inputs["Vector"])
    return mapping.outputs["Vector"]


def noise(nt, vector, scale, detail=6, rough=0.6, distortion=0.0):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = distortion
    nt.links.new(vector, n.inputs["Vector"])
    return n.outputs["Fac"]


def ramp(nt, fac, stops):
    r = nt.nodes.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    while len(e) < len(stops):
        e.new(0.5)
    for i, (at, color) in enumerate(stops):
        e[i].position = at
        e[i].color = srgb(color) if isinstance(color, str) else (color, color, color, 1)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def math_node(nt, op, a, b):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, v in enumerate((a, b)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            nt.links.new(v, n.inputs[i])
    return n.outputs[0]


def bump(nt, b, height, strength, distance=0.002):
    n = nt.nodes.new("ShaderNodeBump")
    n.inputs["Strength"].default_value = strength
    n.inputs["Distance"].default_value = distance
    nt.links.new(height, n.inputs["Height"])
    nt.links.new(n.outputs["Normal"], b.inputs["Normal"])


def wood(name, dark, mid, light, rough=0.45, rings=11, fine=0.5):
    """Growth rings stretched along the grain, with fine pores on top."""
    m, nt, b = base(name, rough)
    broad = noise(nt, grain_coords(nt, (0.55, 5, 5)), rings * 0.22, 3, 0.5, 0.6)
    bands = math_node(nt, "FRACT", math_node(nt, "MULTIPLY", broad, rings), 0)
    pores = noise(nt, grain_coords(nt, (3, 150, 150)), 1.6, 4, 0.7)
    tone = math_node(nt, "ADD", math_node(nt, "MULTIPLY", bands, 1 - fine), math_node(nt, "MULTIPLY", pores, fine))
    nt.links.new(ramp(nt, tone, [(0.12, dark), (0.45, mid), (0.85, light)]), b.inputs["Base Color"])
    nt.links.new(ramp(nt, pores, [(0.3, min(1, rough + 0.18)), (0.65, rough)]), b.inputs["Roughness"])
    bump(nt, b, pores, 0.35, 0.0006)
    return m


def plain(name, color, rough=0.5, metal=0.0, vary=None, scale=30, bumpy=0.0):
    m, nt, b = base(name, rough, metal)
    if vary:
        n = noise(nt, grain_coords(nt, (1, 1, 1)), scale, 6)
        nt.links.new(ramp(nt, n, [(0.3, color), (0.7, vary)]), b.inputs["Base Color"])
        if bumpy:
            bump(nt, b, n, bumpy)
    else:
        b.inputs["Base Color"].default_value = srgb(color)
    return m


def cloth(name, dark, light, rib=0.0, scale=700, strength=0.5):
    """Woven cloth. rib adds corduroy lines that far apart, running up a bag whose grain circles around z."""
    m, nt, b = base(name, 0.95)
    coords = grain_coords(nt, (1, 1, 1))
    soft = noise(nt, coords, 5, 5, 0.6)
    fuzz = noise(nt, coords, scale, 2, 0.6)
    height = fuzz
    if rib:
        w = nt.nodes.new("ShaderNodeTexWave")
        w.bands_direction = "X"
        w.inputs["Scale"].default_value = 0.314 / rib
        w.inputs["Distortion"].default_value = 0.0
        around = nt.nodes.new("ShaderNodeCombineXYZ")
        split = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(coords, split.inputs[0])
        nt.links.new(math_node(nt, "MULTIPLY", math_node(nt, "ARCTAN2", split.outputs[0], split.outputs[1]), 0.52), around.inputs[0])
        nt.links.new(around.outputs[0], w.inputs["Vector"])
        height = math_node(nt, "ADD", math_node(nt, "MULTIPLY", w.outputs["Fac"], 0.8), math_node(nt, "MULTIPLY", fuzz, 0.35))
    tone = math_node(nt, "ADD", math_node(nt, "MULTIPLY", soft, 0.6), math_node(nt, "MULTIPLY", height, 0.4))
    nt.links.new(ramp(nt, tone, [(0.25, dark), (0.75, light)]), b.inputs["Base Color"])
    bump(nt, b, height, strength, 0.003)
    return m


def boucle(name, dark, light, loops=46):
    """Thick curly wool: round loops of uneven size, packed close together."""
    m, nt, b = base(name, 1.0)
    coords = grain_coords(nt, (1, 1, 1))
    wobble = nt.nodes.new("ShaderNodeTexNoise")
    wobble.inputs["Scale"].default_value = 34
    nt.links.new(coords, wobble.inputs["Vector"])
    shift = nt.nodes.new("ShaderNodeVectorMath")
    shift.operation = "MULTIPLY_ADD"
    shift.inputs[1].default_value = (0.022, 0.022, 0.022)
    nt.links.new(wobble.outputs["Color"], shift.inputs[0])
    nt.links.new(coords, shift.inputs[2])
    cells = nt.nodes.new("ShaderNodeTexVoronoi")
    cells.feature = "SMOOTH_F1"
    cells.inputs["Smoothness"].default_value = 0.35
    cells.inputs["Scale"].default_value = loops
    nt.links.new(shift.outputs[0], cells.inputs["Vector"])
    dome = math_node(nt, "SUBTRACT", 1, math_node(nt, "MULTIPLY", math_node(nt, "POWER", cells.outputs["Distance"], 2), 1.7))
    fuzz = noise(nt, coords, 260, 2, 0.6)
    height = math_node(nt, "ADD", math_node(nt, "MULTIPLY", dome, 0.9), math_node(nt, "MULTIPLY", fuzz, 0.12))
    soft = noise(nt, coords, 4, 4, 0.6)
    tone = math_node(nt, "ADD", math_node(nt, "MULTIPLY", height, 0.75), math_node(nt, "MULTIPLY", soft, 0.3))
    nt.links.new(ramp(nt, tone, [(0.3, dark), (0.82, light)]), b.inputs["Base Color"])
    bump(nt, b, height, 0.8, 0.012)
    return m


# ---------- shapes ----------

def part(verts, faces, mat, grain=None, axis=0, smooth=True, keep=False):
    """One piece of a model. axis is the direction the wood grain runs."""
    me = bpy.data.meshes.new("p")
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(map(int, f)) for f in faces])
    me.update()
    o = bpy.data.objects.new("p", me)
    bpy.context.scene.collection.objects.link(o)
    set_grain(o, grain if grain is not None else np.asarray(verts, float), axis)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if not keep:
        parts.append(o)
    return o


def set_grain(o, coords, axis=0):
    order = [axis, (axis + 1) % 3, (axis + 2) % 3] if axis is not None else [0, 1, 2]
    g = np.asarray(coords, np.float32)[:, order] + (rng.random(3) * 9 if axis is not None else 0)
    a = o.data.attributes.get("grain") or o.data.attributes.new("grain", "FLOAT_VECTOR", "POINT")
    a.data.foreach_set("vector", g.astype(np.float32).ravel())


def place(o, at=(0, 0, 0), turn=(0, 0, 0)):
    m = Matrix.Translation(at) @ Matrix.Rotation(turn[1], 4, "Y") @ Matrix.Rotation(turn[0], 4, "X") @ Matrix.Rotation(turn[2], 4, "Z")
    o.data.transform(m)
    return o


def board(size, at, mat, axis=0, bevel=0.004, turn=(0, 0, 0), segments=3, taper=None):
    """A box with rounded edges. taper shrinks the lower end, given as a share of its width."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        k = taper if taper and v.co.y < 0 else 1
        v.co = (v.co.x * size[0] * k, v.co.y * size[1], v.co.z * size[2] * k)
    if bevel:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(bevel, min(size) * 0.45), segments=segments, profile=0.5, affect="EDGES")
    me = bpy.data.meshes.new("b")
    bm.to_mesh(me)
    bm.free()
    verts = [tuple(v.co) for v in me.vertices]
    faces = [tuple(p.vertices) for p in me.polygons]
    bpy.data.meshes.remove(me)
    o = part(verts, faces, mat, axis=axis)
    return place(o, at, turn)


def lathe(profile, at, mat, sides=32, turn=(0, 0, 0), axis=1):
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    v = [(r * np.cos(t), y, r * np.sin(t)) for r, y in profile for t in a]
    f = [(i * sides + j, (i + 1) * sides + j, (i + 1) * sides + (j + 1) % sides, i * sides + (j + 1) % sides)
         for i in range(len(profile) - 1) for j in range(sides)]
    o = part(v, f, mat, axis=axis)
    # A profile that starts at the top middle runs the other way, so its faces would point inwards
    if profile[0][0] < 0.001 and profile[0][1] > profile[-1][1]:
        o.data.flip_normals()
    return place(o, at, turn)


def tube(points, radius, mat, sides=8, closed=False, grain_along=True):
    """radius may be one number or one per point."""
    p = np.asarray(points, float)
    n = len(p)
    r = np.broadcast_to(radius, (n,))
    d = np.roll(p, -1, 0) - np.roll(p, 1, 0) if closed else np.gradient(p, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None] + 1e-12
    u = np.cross(d[0], [0, 0, 1] if abs(d[0][2]) < 0.9 else [1, 0, 0])
    verts, grain = [], []
    length = 0
    for i in range(n):
        u = u - d[i] * np.dot(u, d[i])
        u /= np.linalg.norm(u) + 1e-12
        w = np.cross(d[i], u)
        length += np.linalg.norm(p[i] - p[i - 1]) if i else 0
        for t in np.linspace(0, 2 * np.pi, sides, endpoint=False):
            verts.append(p[i] + r[i] * (np.cos(t) * u + np.sin(t) * w))
            grain.append((length, r[i] * np.cos(t), r[i] * np.sin(t)))
    rows = n if closed else n - 1
    f = [(i * sides + j, i * sides + (j + 1) % sides, ((i + 1) % n) * sides + (j + 1) % sides, ((i + 1) % n) * sides + j)
         for i in range(rows) for j in range(sides)]
    if not closed:
        f += [tuple(range(sides))[::-1], tuple((n - 1) * sides + j for j in range(sides))]
    return part(verts, f, mat, grain)


def sheet(grid, mat, grain=None, axis=0, closed=False):
    """A surface through a grid of points, rows by columns."""
    g = np.asarray(grid, float)
    rows, cols = g.shape[:2]
    f = [(i * cols + j, i * cols + (j + 1) % cols, (i + 1) * cols + (j + 1) % cols, (i + 1) * cols + j)
         for i in range(rows - 1) for j in range(cols if closed else cols - 1)]
    return part(g.reshape(-1, 3), f, mat, None if grain is None else np.asarray(grain).reshape(-1, 3), axis)


def bezier(points, steps=16):
    """Points: start, then groups of (control, control, end)."""
    out = [np.array(points[0], float)]
    for i in range(1, len(points), 3):
        p0, p1, p2, p3 = out[-1], *[np.array(p, float) for p in points[i:i + 3]]
        for t in np.linspace(0, 1, steps + 1)[1:]:
            out.append((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3)
    return np.array(out)


def plate(outline, holes, z0, z1, mat, axis=1, bevel=0.0):
    """A flat shape with holes, given thickness."""
    c = bpy.data.curves.new("c", "CURVE")
    c.dimensions = "2D"
    c.fill_mode = "BOTH"
    c.extrude = (z1 - z0) / 2 - bevel
    c.bevel_depth = bevel
    c.bevel_resolution = 2
    c.offset = -bevel
    for loop in [outline, *holes]:
        s = c.splines.new("POLY")
        s.points.add(len(loop) - 1)
        for p, q in zip(s.points, loop):
            p.co = (q[0], q[1], 0, 1)
        s.use_cyclic_u = True
    o = bpy.data.objects.new("c", c)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    v = [(x.co.x, x.co.y, x.co.z + (z0 + z1) / 2) for x in me.vertices]
    f = [tuple(p.vertices) for p in me.polygons]
    made = part(v, f, mat, axis=axis, smooth=False)
    bpy.data.meshes.remove(me)
    weld(made)
    return made


def weld(o, distance=1e-5, outwards=True):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=distance)
    if outwards:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()


def pad(size, at, mat, puff=2.6, turn=(0, 0, 0), n=20):
    """A stuffed cushion with a seam around its edge."""
    s = np.linspace(-1, 1, n)
    top, bottom = [], []
    for v in s:
        for u in s:
            edge = max(0.0, 1 - abs(u) ** puff) ** 0.5 * max(0.0, 1 - abs(v) ** puff) ** 0.5
            # Rounded corners
            x, z = u * math.sqrt(1 - 0.3 * v * v) * size[0] / 2, v * math.sqrt(1 - 0.3 * u * u) * size[2] / 2
            top.append((x, edge * size[1] / 2, z))
            bottom.append((x, -edge * size[1] / 2, z))
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    verts = top + bottom
    o = part(verts, f + [tuple(i + n * n for i in q[::-1]) for q in f], mat, axis=0)
    weld(o, outwards=False)
    border = [top[j] for j in range(n)] + [top[i * n + n - 1] for i in range(1, n)] + [top[(n - 1) * n + j] for j in range(n - 2, -1, -1)] + [top[i * n] for i in range(n - 2, 0, -1)]
    piping = tube(border, 0.005, mat, 6, True)
    place(o, at, turn)
    place(piping, at, turn)
    return o


# ---------- baking and saving ----------

def to_blender(o):
    o.data.transform(Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))))


def join(objects, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    if len(objects) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o


def unwrap(o, margin=0.003):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=margin, area_weight=0.4)
    bpy.ops.object.mode_set(mode="OBJECT")


def pixels(image):
    p = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(p)
    return p.reshape(-1, 4)


def bake(low, size, high=None, shade=0.62):
    """Bakes colour, normals, roughness and soft contact shading of low (or of high onto low)."""
    s = bpy.context.scene
    source = high or low
    images = {}
    mats = [m for m in {slot.material for o in {low, source} for slot in o.material_slots}]
    bpy.ops.object.select_all(action="DESELECT")
    if high:
        high.select_set(True)
        carrier = bpy.data.materials.new("carrier")
        carrier.use_nodes = True
        low.data.materials.clear()
        low.data.materials.append(carrier)
        mats.append(carrier)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low

    def run(name, kind, samples, color=False):
        image = bpy.data.images.new(name, size, size, alpha=False)
        image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        for m in mats:
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = image
            m.node_tree.nodes.active = n
        s.cycles.samples = samples
        s.render.bake.margin = 8
        bpy.ops.object.bake(type=kind, use_selected_to_active=bool(high), cage_extrusion=0.012 if high else 0, max_ray_distance=0.04 if high else 0)
        images[name] = image

    for name, socket, color in (("color", "Base Color", True), ("rough", "Roughness", False), ("metal", "Metallic", False)):
        undo = []
        for m in mats:
            nt = m.node_tree
            b = nt.nodes["Principled BSDF"]
            out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
            e = nt.nodes.new("ShaderNodeEmission")
            i = b.inputs[socket]
            if i.links:
                nt.links.new(i.links[0].from_socket, e.inputs["Color"])
            else:
                v = i.default_value
                e.inputs["Color"].default_value = tuple(v) if color else (v, v, v, 1)
            nt.links.new(e.outputs[0], out.inputs["Surface"])
            undo.append((nt, b, out))
        run(name, "EMIT", 4 if not color else 8, color)
        for nt, b, out in undo:
            nt.links.new(b.outputs[0], out.inputs["Surface"])
    run("normal", "NORMAL", 8)
    run("shade", "AO", 96)

    ao = pixels(images["shade"])[:, :1]
    color = pixels(images["color"])
    color[:, :3] *= (1 - shade + shade * ao) ** 0.75
    images["color"].pixels.foreach_set(color.ravel())
    packed = np.ones_like(color)
    packed[:, 1] = pixels(images["rough"])[:, 0]
    packed[:, 2] = pixels(images["metal"])[:, 0]
    surface = bpy.data.images.new("surface", size, size, alpha=False)
    surface.colorspace_settings.name = "Non-Color"
    surface.pixels.foreach_set(packed.ravel())

    m = bpy.data.materials.new(low.name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    for image in (images["color"], surface, images["normal"]):
        image.pack()
    tex = lambda image: (lambda n: (setattr(n, "image", image), n)[1])(nt.nodes.new("ShaderNodeTexImage"))
    nt.links.new(tex(images["color"]).outputs[0], b.inputs["Base Color"])
    split = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex(surface).outputs[0], split.inputs[0])
    nt.links.new(split.outputs[1], b.inputs["Roughness"])
    nt.links.new(split.outputs[2], b.inputs["Metallic"])
    normal = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(images["normal"]).outputs[0], normal.inputs["Color"])
    nt.links.new(normal.outputs[0], b.inputs["Normal"])
    low.data.materials.clear()
    low.data.materials.append(m)
    low.data.polygons.foreach_set("material_index", [0] * len(low.data.polygons))
    grain = low.data.attributes.get("grain")
    if grain:
        low.data.attributes.remove(grain)


def save(name, objects):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objects:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, name + ".glb"), export_format="GLB", use_selection=True, export_apply=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print(name, "triangles", sum(len(p.vertices) - 2 for o in objects for p in o.data.polygons))
    if PREVIEW:
        preview(name, objects)


def preview(name, objects):
    s = bpy.context.scene
    for o in s.objects:
        o.hide_render = o not in objects
    points = np.array([o.matrix_world @ Vector(c) for o in objects for c in o.bound_box])
    middle, size = Vector((points.min(0) + points.max(0)) / 2), np.linalg.norm(np.ptp(points, 0))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    s.collection.objects.link(cam)
    cam.location = middle + Vector((0.6, -1, 0.55)).normalized() * size * 1.9
    cam.rotation_euler = (middle - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(33)
    s.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.4
    sun.data.angle = 0.12
    sun.rotation_euler = Vector((0.7, -0.6, 1)).to_track_quat("Z", "Y").to_euler()
    s.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=20)
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.72, 0.62, 1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.7
    s.cycles.samples = 40
    s.render.resolution_x = s.render.resolution_y = 800
    s.render.filepath = os.path.join(OUT, name + "-preview.png")
    bpy.ops.render.render(write_still=True)


def finish(name, size):
    o = join(parts, name)
    to_blender(o)
    unwrap(o)
    bake(o, size)
    save(name, [o])


# ---------- models ----------

def simulate(o, frames, **settings):
    mod = o.modifiers.new("cloth", "CLOTH")
    for key, value in settings.items():
        target = mod.collision_settings if key in ("distance_min", "use_self_collision", "self_distance_min", "collision_quality") else mod.settings
        setattr(target, key, value)
    mod.point_cache.frame_end = frames
    s = bpy.context.scene
    s.frame_end = frames
    for f in range(1, frames + 1):
        s.frame_set(f)
        if f % 10 == 0:
            print("cloth frame", f, flush=True)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    old = o.data
    o.modifiers.clear()
    o.data = me
    bpy.data.meshes.remove(old)


def collider(o, thickness=0.01):
    o.modifiers.new("collision", "COLLISION")
    o.collision.thickness_outer = thickness
    o.collision.cloth_friction = 30


def beanbag():
    """A sewn bag of six panels, filled, dropped on the floor and sat in."""
    fabric = boucle("fabric", "#d3ba93", "#f5e8d1")
    piping = plain("piping", "#bd8e60", 0.7, vary="#cfa478", scale=120, bumpy=0.2)
    throw = cloth("throw", "#a94f34", "#d07a55", scale=420, strength=0.7)

    around, up, panels = 96, 52, 6
    t = np.linspace(0, 1, up)
    outline = bezier([(0.02, 0.0), (0.35, 0.0), (0.55, 0.0), (0.6, 0.14), (0.66, 0.34), (0.5, 0.62), (0.3, 0.86), (0.2, 0.97), (0.1, 1.04), (0.02, 1.05)], 60)
    steps = np.r_[0, np.cumsum(np.linalg.norm(np.diff(outline, axis=0), axis=1))]
    r = np.interp(t * steps[-1], steps, outline[:, 0])
    z = np.interp(t * steps[-1], steps, outline[:, 1]) + 0.03
    a = np.linspace(0, 2 * np.pi, around, endpoint=False)
    lean = -0.16 * np.clip(z - 0.3, 0, None)
    v = [(r[i] * math.sin(k), -r[i] * math.cos(k) - lean[i], z[i]) for i in range(up) for k in a]
    f = [(i * around + j, i * around + (j + 1) % around, (i + 1) * around + (j + 1) % around, (i + 1) * around + j) for i in range(up - 1) for j in range(around)]
    f += [tuple(range(around))[::-1], tuple((up - 1) * around + j for j in range(around))]
    grain = [(math.sin(k) * 0.52, math.cos(k) * 0.52, steps[-1] * t[i]) for i in range(up) for k in a]
    bag = part(v, f, fabric, grain, None, keep=True)
    seam = [j * around // panels for j in range(panels)]
    group = bag.vertex_groups.new(name="gather")
    for j in range(around):
        away = min(abs(j - q) if abs(j - q) < around / 2 else around - abs(j - q) for q in seam)
        if away < 2:
            group.add([i * around + j for i in range(3, up - 1)], 1 - away / 2, "REPLACE")

    bpy.ops.mesh.primitive_plane_add(size=6)
    floor = bpy.context.object
    collider(floor)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1)
    sitter = bpy.context.object
    sitter.scale = (0.36, 0.36, 0.3)
    collider(sitter, 0.012)
    for frame, at in ((1, (0, -0.2, 1.5)), (16, (0, -0.2, 1.4)), (62, (0, -0.17, 0.66)), (90, (0, -0.17, 0.66))):
        sitter.location = at
        sitter.keyframe_insert("location", frame=frame)
    # Filled to 95% of its cut size, so it slumps without going flat
    solid = bmesh.new()
    solid.from_mesh(bag.data)
    bmesh.ops.triangulate(solid, faces=solid.faces)
    volume = abs(solid.calc_volume())
    solid.free()
    bpy.context.scene.gravity = (0, 0, -4.9)
    simulate(bag, 70, quality=5, mass=0.1, tension_stiffness=18, compression_stiffness=12, shear_stiffness=8, bending_stiffness=0.25,
             use_pressure=True, uniform_pressure_force=15, use_pressure_volume=True, target_volume=volume * 0.95, vertex_group_shrink="gather", shrink_min=0.0, shrink_max=0.12, air_damping=2.5,
             distance_min=0.008, collision_quality=2)
    for o in (floor, sitter):
        bpy.data.objects.remove(o)

    co = np.array([v.co[:] for v in bag.data.vertices])
    print("bean bag size", np.ptp(co, 0), "floor", co[:, 2].min())
    bag.data.transform(Matrix.Translation((-(co[:, 0].min() + co[:, 0].max()) / 2, -(co[:, 1].min() + co[:, 1].max()) / 2, -co[:, 2].min())))
    scale = 1.18 / max(np.ptp(co[:, 0]), np.ptp(co[:, 1]))
    bag.data.transform(Matrix.Scale(scale, 4))
    co = np.array([v.co[:] for v in bag.data.vertices])
    center = co.mean(0)

    cords = []
    skin = BVHTree.FromPolygons([v.co for v in bag.data.vertices], [tuple(p.vertices) for p in bag.data.polygons])
    for j in seam:
        line = co[[i * around + j for i in range(2, up)]]
        for _ in range(5):
            line[1:-1] = (line[:-2] + 2 * line[1:-1] + line[2:]) / 4
            # Straighter, but still lying on the cloth
            line = np.array([skin.find_nearest(p)[0] for p in line])
        out = line - center
        line = line + out / np.linalg.norm(out, axis=1)[:, None] * 0.0035
        cords.append(tube(line, 0.0065, piping, 6))
    top = co[(up - 1) * around:(up - 1) * around + around].mean(0)
    k = np.linspace(-0.4, math.pi + 0.4, 18)
    cords.append(tube(np.stack([np.cos(k) * 0.05 + top[0], np.full(18, top[1]), top[2] + np.sin(k) * 0.055 + 0.01], 1), 0.011, piping, 8))
    parts.clear()

    # Smoother than the simulated cloth, for the baked folds
    fine = bag.modifiers.new("fine", "SUBSURF")
    fine.levels = fine.render_levels = 2
    bpy.context.view_layer.objects.active = bag
    bpy.ops.object.select_all(action="DESELECT")
    bag.select_set(True)

    # A plump throw pillow against the back. It keeps its shape, and the soft bag gives way under it.
    size, plump = 0.35, 0.15
    pillow = pad((size, plump, size), (0, 0, 0), throw, 2.4, n=26)
    cords.append(parts[-1])
    parts.clear()
    flat = [(v.co.x, v.co.z) for v in pillow.data.vertices]
    facing_up = [p.normal.y > 0 for p in pillow.data.polygons]
    facing = Vector((-0.14, -0.72, 0.68)).normalized()
    across = Vector((1, 0, 0.12))
    across = (across - facing * across.dot(facing)).normalized()
    turn = Matrix((across, facing, across.cross(facing))).transposed() @ Matrix.Rotation(0.3, 3, "Y")
    surface = BVHTree.FromPolygons([v.co for v in bag.data.vertices], [tuple(p.vertices) for p in bag.data.polygons])
    aim = Vector((0.04, 0.12, 0.5))
    grid = np.linspace(-size * 0.42, size * 0.42, 9)
    gaps = [surface.ray_cast(aim + facing * 0.6 + turn @ Vector((x, 0, z)), -facing)[3] for x in grid for z in grid]
    center = aim + facing * (0.6 - float(np.percentile([g for g in gaps if g], 38)) + plump * 0.36)
    deepest = 0
    for o in (bag, *cords[:-1]):
        for v in o.data.vertices:
            p = turn.transposed() @ (v.co - center)
            u, w = abs(p.x) / (size / 2), abs(p.z) / (size / 2)
            reach = max(u, w)
            if reach > 1.35 or p.y > 0.22:
                continue
            under = -plump / 2 * max(0.0, 1 - min(u, 1) ** 2.4) ** 0.5 * max(0.0, 1 - min(w, 1) ** 2.4) ** 0.5 - 0.009
            if p.y > under:
                k = min(1, max(0, (1.35 - reach) / 0.33))
                push = (p.y - under) * k * k * (3 - 2 * k)
                deepest = max(deepest, push)
                v.co -= facing * push
    for o in (pillow, cords[-1]):
        o.data.transform(Matrix.Translation(center) @ turn.to_4x4())
    print("the pillow dents the bag by up to", round(deepest, 3), "m")
    for o in (bag, pillow):
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))

    copies = []
    for o in (bag, pillow, *cords):
        c = o.copy()
        c.data = o.data.copy()
        c.modifiers.clear()
        bpy.context.scene.collection.objects.link(c)
        copies.append(c)
    # Texture layout: the bag is unrolled along its panels, with the pillow and the piping above it.
    def lay_out(o, corner):
        uv = (o.data.uv_layers.get("UVMap") or o.data.uv_layers.new(name="UVMap")).data
        for face in o.data.polygons:
            for loop, at in zip(face.loop_indices, corner(face)):
                uv[loop].uv = at

    def unrolled(sides, rows, box, turned=False):
        x0, y0, x1, y1 = box

        def corner(face):
            index = [divmod(v, sides) for v in face.vertices]
            wraps = max(c for _, c in index) - min(c for _, c in index) > sides / 2
            closes = max(q for q, _ in index) - min(q for q, _ in index) > rows / 2
            for row, col in index:
                row = rows - 1 if closes and row == 0 else row
                a, b = (col + (sides if wraps and col == 0 else 0)) / sides, row / (rows - 1)
                yield (x0 + (x1 - x0) * (b if turned else a), y0 + (y1 - y0) * (a if turned else b))
        return corner

    lay_out(copies[0], unrolled(around, up, (0.002, 0.002, 0.998, 0.7)))
    lay_out(copies[1], lambda face: [((0.14 if facing_up[face.index] else 0.42) + flat[v][0] * 0.76, 0.853 + flat[v][1] * 0.76) for v in face.vertices])
    for i, c in enumerate(copies[2:]):
        sides = 8 if i == panels else 6
        lay_out(c, unrolled(sides, len(c.data.vertices) // sides, (0.57, 0.715 + i * 0.035, 0.995, 0.74 + i * 0.035), True))
    low = join(copies, "beanbag")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = bag
    bag.select_set(True)
    bpy.ops.object.modifier_apply(modifier="fine")
    high = join([bag, pillow, *cords], "high")
    bake(low, 2048, high, 0.7)
    bpy.data.objects.remove(high)
    save("beanbag", [low])


def guitar():
    """A classical guitar with real proportions, on a wooden stand."""
    spruce = wood("spruce", "#d9953f", "#eab462", "#f3c67c", 0.3, 30, 0.35)
    rosewood = wood("rosewood", "#3a1710", "#6e3020", "#93472c", 0.24, 15, 0.4)
    ebony = wood("ebony", "#1d1210", "#2b1b17", "#3b2822", 0.42, 9, 0.6)
    mahogany = wood("mahogany", "#5e2a18", "#84432a", "#a35c3b", 0.3, 9, 0.5)
    maple = wood("maple", "#d8b27a", "#ecd09c", "#f6e2b8", 0.35, 8, 0.5)
    walnut = wood("walnut", "#4a2c1c", "#6e4630", "#8a5d42", 0.5, 9, 0.5)
    bone = plain("bone", "#f7ecd4", 0.3)
    nylon = plain("nylon", "#fff3d6", 0.25)
    wound = plain("wound", "#d9c39a", 0.3, 0.75)
    brass = plain("brass", "#d9a94f", 0.25, 0.95)
    leather = plain("leather", "#5a3422", 0.7, vary="#744a32", scale=160, bumpy=0.3)
    dark = plain("inside", "#120a07", 0.95)

    saddle, scale, face = 0.175, 0.65, 0.096
    nut = saddle + scale
    half = [(0, 0), (0.12, 0), (0.185, 0.05), (0.185, 0.14), (0.185, 0.22), (0.1175, 0.235), (0.1175, 0.3), (0.1175, 0.345), (0.14, 0.35), (0.14, 0.4), (0.14, 0.465), (0.09, 0.49), (0, 0.49)]
    right = bezier(half, 18)
    line = np.concatenate([right, (right[1:-1] * [-1, 1])[::-1]])
    n = len(line)
    d = np.roll(line, -1, 0) - np.roll(line, 1, 0)
    normal = np.stack([d[:, 1], -d[:, 0]], 1)
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    ring = lambda inset, z: np.concatenate([line - normal * inset, np.full((n, 1), z)], 1)
    before = len(parts)

    # Sides, with the edges rolled over, and a gently domed back
    sheet([ring(0.003, 0.0), ring(0.0008, 0.0012), ring(0, 0.004), *[ring(0, z) for z in np.linspace(0.012, 0.085, 6)], ring(0, 0.0905)], rosewood, axis=1, closed=True)
    middle = np.array([0, 0.24])
    domed = []
    for k in np.linspace(1, 0.02, 12):
        flat = middle + (line - normal * 0.003 - middle) * k
        domed.append(np.concatenate([flat, np.full((n, 1), -0.011 * (1 - k ** 2.4))], 1))
    sheet(domed[::-1], rosewood, axis=1, closed=True)
    # Binding: a pale strip and two dark lines around the top
    for a, b, z0, z1, mat in ((0, 0.0009, 0.0905, 0.0948, maple), (0.0009, 0.0042, 0.0948, 0.096, maple), (0.0042, 0.0058, 0.096, 0.0961, ebony), (0.0058, 0.0072, 0.0961, 0.0961, maple), (0.0072, 0.0084, 0.0961, 0.0961, ebony)):
        sheet([ring(a, z0), ring(b, z1)], mat, closed=True)
    hole_at, hole = (0, 0.335), 0.043
    circle = lambda r, k=64: [(hole_at[0] + r * math.cos(t), hole_at[1] + r * math.sin(t)) for t in np.linspace(0, 2 * np.pi, k, endpoint=False)]
    plate(line - normal * 0.0084, [circle(hole)], 0.0935, face, spruce, 1)
    lathe([(0.001, 0), (0.1, 0)], (0, 0.335, 0.03), dark, 24, (math.pi / 2, 0, 0))
    # Rosette
    m, nt, b = base("rosette", 0.35)
    checker = nt.nodes.new("ShaderNodeTexChecker")
    checker.inputs["Scale"].default_value = 1
    checker.inputs["Color1"].default_value = srgb("#7c2d1a")
    checker.inputs["Color2"].default_value = srgb("#e8c179")
    nt.links.new(grain_coords(nt, (1, 1, 1)), checker.inputs["Vector"])
    nt.links.new(checker.outputs[0], b.inputs["Base Color"])
    for r0, r1, mat, lift in ((0.0435, 0.0465, ebony, 0.0003), (0.0465, 0.0478, maple, 0.0003), (0.0478, 0.0492, ebony, 0.0003), (0.0492, 0.0572, m, 0.0003), (0.0572, 0.0586, ebony, 0.0003), (0.0586, 0.0599, maple, 0.0003), (0.0599, 0.0625, ebony, 0.0003)):
        k = 96
        t = np.linspace(0, 2 * np.pi, k + 1)
        rows = [np.stack([hole_at[0] + r * np.cos(t), hole_at[1] + r * np.sin(t), np.full(k + 1, face + lift)], 1) for r in (r1, r0)]
        o = sheet(rows, mat)
        if mat is m:
            g = np.concatenate([np.stack([t * 96 / (2 * np.pi) + 0.01, np.full(k + 1, q), np.full(k + 1, 0.5)], 1) for q in (4.0, 0.01)])
            o.data.attributes["grain"].data.foreach_set("vector", g.astype(np.float32).ravel())

    # Bridge
    board((0.186, 0.028, 0.0045), (0, saddle - 0.006, face + 0.0022), ebony, 0, 0.0018)
    board((0.082, 0.028, 0.0088), (0, saddle - 0.006, face + 0.0045), ebony, 0, 0.002)
    board((0.078, 0.0085, 0.0035), (0, saddle - 0.0145, face + 0.0095), maple, 0, 0.001)
    board((0.074, 0.0028, 0.007), (0, saddle, face + 0.0095), bone, 0, 0.0008)

    # Neck: a half round that swells into the heel
    rows = []
    for y in np.linspace(0.47, nut + 0.004, 26):
        k = (y - 0.47) / (nut - 0.47)
        w = 0.031 - 0.0055 * k
        deep = 0.0215 - 0.002 * k + 0.055 * max(0, 1 - (y - 0.47) / 0.055) ** 2
        rows.append([(w * math.cos(t), y, 0.0965 - deep * math.sin(t) ** 0.9) for t in np.linspace(0, math.pi, 15)])
    sheet(np.array(rows)[::-1], mahogany, axis=1)
    top = 0.1028
    w0, w1 = 0.031, 0.026
    foot = 0.386
    outline = [(-w0, foot), (w0, foot), (w1, nut), (-w1, nut)]
    plate(outline, [], 0.0962, top, ebony, 1, 0.0008)
    for i in range(1, 20):
        y = nut - scale * (1 - 2 ** (-i / 12))
        if y < foot + 0.006:
            break
        w = w1 + (w0 - w1) * (nut - y) / (nut - foot) - 0.0004
        tube([(-w, y, top), (w, y, top)], 0.0011, brass, 6)
    board((0.053, 0.0055, 0.0095), (0, nut + 0.0025, 0.101), bone, 0, 0.0012)

    # Slotted head
    slot = lambda x: [(x - 0.0062, 0.045), (x - 0.0062, 0.155), (x + 0.0062, 0.155), (x + 0.0062, 0.045)]
    shape = [(-0.026, 0), (0.026, 0), (0.036, 0.035), (0.0365, 0.175), (0.022, 0.1765), (0.013, 0.188), (0, 0.193), (-0.013, 0.188), (-0.022, 0.1765), (-0.0365, 0.175), (-0.036, 0.035)]
    head = [plate(shape, [slot(-0.0175), slot(0.0175)], 0, 0.0165, mahogany, 1, 0.0012), plate(shape, [slot(-0.0175), slot(0.0175)], 0.0165, 0.0195, rosewood, 1, 0.0008)]
    rollers = {}
    for side in (-1, 1):
        head.append(board((0.0018, 0.118, 0.0125), (side * 0.0372, 0.1, 0.0095), brass, 1, 0.0006))
        for j, y in enumerate((0.065, 0.1, 0.135)):
            head.append(lathe([(0.0001, -0.0072), (0.0043, -0.0072), (0.0043, 0.0072), (0.0001, 0.0072)], (side * 0.0175, y, 0.0095), bone, 14, (0, 0, math.pi / 2)))
            head.append(tube([(side * 0.024, y, 0.0095), (side * 0.049, y, 0.0095)], 0.0017, brass, 8))
            head.append(lathe([(0.0001, -0.0015), (0.0058, -0.0015), (0.0058, 0.0015), (0.0001, 0.0015)], (side * 0.0398, y - 0.0065, 0.0095), brass, 14, (0, 0, math.pi / 2)))
            head.append(board((0.0135, 0.0175, 0.0085), (side * 0.0545, y, 0.0095), bone, 1, 0.0035))
            rollers[(side, j)] = (side * 0.0175, y)
    tilt = -0.22
    for o in head:
        place(o, (0, nut + 0.004, 0.0805), (tilt, 0, 0))

    # Strings, from the bridge to the nut and on to their rollers
    spread = np.linspace(-0.0215, 0.0215, 6)
    order = [(-1, 0), (-1, 1), (-1, 2), (1, 2), (1, 1), (1, 0)]
    for i, x in enumerate(spread):
        rx, ry = rollers[order[i]]
        end = Matrix.Rotation(tilt, 4, "X") @ Vector((rx + (0.004 if rx < 0 else -0.004), ry, 0.0135)) + Vector((0, nut + 0.004, 0.0805))
        nut_x = x * 0.93
        size = [0.00125, 0.00108, 0.00092, 0.00095, 0.00085, 0.00075][i]
        tube([(x * 1.32, saddle - 0.0115, face + 0.011), (x * 1.32, saddle, face + 0.0138), (nut_x, nut, 0.1062), tuple(end)], size, wound if i < 3 else nylon, 5)
        tube([(x * 1.32 - 0.002, saddle - 0.019, face + 0.0105), (x * 1.32 + 0.002, saddle - 0.0115, face + 0.0125)], size * 1.4, wound if i < 3 else nylon, 5)

    for o in parts[before:]:
        place(o, (0, 0.055, 0.03), (-0.17, 0, 0))

    # Stand
    for side in (-1, 1):
        x = side * 0.115
        board((0.026, 0.026, 0.43), (x, 0.02, 0.0), walnut, 2, 0.007)
        board((0.026, 0.05, 0.026), (x, 0.055, 0.185), walnut, 1, 0.007)
        lathe([(0.0001, -0.017), (0.0145, -0.017), (0.0165, -0.012), (0.0165, 0.012), (0.0145, 0.017), (0.0001, 0.017)], (x, 0.09, 0.185), leather, 18, (0, 0, math.pi / 2))
        board((0.026, 0.4, 0.026), (x, 0.21, -0.145), walnut, 1, 0.007, (-0.2, 0, 0))
        board((0.03, 0.05, 0.034), (x, 0.4, -0.172), leather, 1, 0.009, (-0.2, 0, 0))
        for z in (-0.18, 0.18):
            lathe([(0.0001, 0), (0.011, 0), (0.012, 0.004), (0.011, 0.008)], (x, 0, z), leather, 14)
        lathe([(0.0001, -0.002), (0.006, -0.002), (0.0075, 0), (0.0001, 0.002)], (x + side * 0.0145, 0.02, 0.19), brass, 12, (0, 0, -side * math.pi / 2))
    board((0.23, 0.024, 0.024), (0, 0.035, 0.03), walnut, 0, 0.007)
    board((0.23, 0.024, 0.024), (0, 0.3, -0.163), walnut, 0, 0.007, (-0.2, 0, 0))
    finish("guitar", 2048)


def desk():
    """A modern desk: a thin walnut top with round corners on two bent steel frames."""
    walnut = wood("walnut", "#7a4a2c", "#a2683f", "#bd8252", 0.4, 12, 0.45)
    steel = plain("steel", "#8a7461", 0.5, 0.3, vary="#947d69", scale=300)
    brass = plain("brass", "#d8a955", 0.28, 0.95)
    rubber = plain("rubber", "#5a4b40", 0.8)
    top = 0.75

    def rounded(w, d, r, n=10):
        out = []
        for x, z, a in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
            for t in np.linspace(0, math.pi / 2, n):
                out.append((x * (w / 2 - r) + r * math.cos(t + a * math.pi / 2), z * (d / 2 - r) + r * math.sin(t + a * math.pi / 2)))
        return out

    # Two layers, the lower one set back, so the top looks thin
    grommet = [(-0.6 + 0.032 * math.cos(t), 0.29 + 0.032 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 28, endpoint=False)]
    place(plate(rounded(1.8, 0.75, 0.07), [grommet], -0.012, 0.012, walnut, 0, 0.0055), (0, top - 0.012, 0), (-math.pi / 2, 0, 0))
    place(plate(rounded(1.7, 0.65, 0.05), [], -0.005, 0.005, steel, 0, 0.002), (0, top - 0.0295, 0), (-math.pi / 2, 0, 0))
    lathe([(0.0325, -0.02), (0.0325, 0.001), (0.037, 0.0022), (0.0375, 0.0005), (0.031, 0.0005), (0.0305, -0.02)], (-0.6, top, -0.29), brass, 28)
    lathe([(0.0001, -0.012), (0.031, -0.012)], (-0.6, top, -0.29), rubber, 24)

    # A closed loop of round tube at each end, leaning outwards
    for side in (-1, 1):
        corners = [(0.7, top - 0.052, 0.235), (0.8, 0.02, 0.325), (0.8, 0.02, -0.325), (0.7, top - 0.052, -0.235)]
        corners = [np.array([side * x, y, z]) for x, y, z in corners]
        loop = []
        for i, c in enumerate(corners):
            before, after = corners[i - 1] - c, corners[(i + 1) % 4] - c
            p, q = c + before / np.linalg.norm(before) * 0.06, c + after / np.linalg.norm(after) * 0.06
            for t in np.linspace(0, 1, 9):
                loop.append((1 - t) ** 2 * p + 2 * (1 - t) * t * c + t * t * q)
        tube(loop, 0.0155, steel, 14, True)
        for z in (-1, 1):
            foot, knee = corners[1 if z > 0 else 2], corners[0 if z > 0 else 3]
            along = (knee - foot) / np.linalg.norm(knee - foot)
            tube([foot + along * 0.085, foot + along * 0.15], 0.0172, brass, 16)
            lathe([(0.0001, -0.02), (0.014, -0.02), (0.016, -0.014), (0.012, 0.0), (0.0001, 0.0)], (side * 0.8, 0.02, z * 0.24), rubber, 16)
            board((0.09, 0.006, 0.05), (side * 0.7, top - 0.0375, z * 0.16), steel, 0, 0.002)
    # A brace and a cable tray along the back
    tube([(-0.755, 0.34, -0.281), (0.755, 0.34, -0.281)], 0.0115, steel, 14)
    board((1.1, 0.004, 0.13), (0, top - 0.125, -0.24), steel, 0, 0.0015)
    for z in (-0.305, -0.175):
        board((1.1, 0.05, 0.004), (0, top - 0.102, z), steel, 0, 0.0015)
    for x in (-0.5, 0.5):
        board((0.02, 0.09, 0.004), (x, top - 0.08, -0.309), steel, 1, 0.0015)
    finish("desk", 2048)


def chair():
    """A soft gaming chair on wheels, in the room's warm colours."""
    cream = cloth("cream", "#d9c19c", "#f3e4c8", scale=520, strength=0.45)
    caramel = plain("caramel", "#a35f36", 0.5, vary="#bb7446", scale=190, bumpy=0.22)
    trim = plain("trim", "#6d3d24", 0.5)
    steel = plain("steel", "#8a7461", 0.5, 0.3, vary="#947d69", scale=300)
    chrome = plain("chrome", "#c9c2b8", 0.18, 0.95)
    brass = plain("brass", "#d8a955", 0.28, 0.95)
    rubber = plain("rubber", "#66564a", 0.7)

    def shell(length, width, thick, wing, channels, inner=0.62, rows=46, around=44):
        """A padded shape running along y and facing +z. Its sides curl forward, and its middle panel has stitched channels."""
        def point(v, t):
            c, s = math.cos(t), math.sin(t)
            end = max(1e-4, 1 - abs(2 * v - 1) ** 9) ** 0.5
            u = math.copysign(abs(c) ** 0.55, c)
            deep = math.copysign(abs(s) ** 0.6, s)
            x = width(v) / 2 * u * (0.86 + 0.14 * end)
            z = thick(v) / 2 * deep * end + wing(v) * max(0.0, (abs(u) - 0.45) / 0.55) ** 2
            if s > 0:
                middle = 1 / (1 + math.exp((abs(u) - inner + 0.04) * 60))
                line = (v * channels) % 1
                z -= 0.011 * end * math.exp(-(min(line, 1 - line) / 0.13) ** 2) * middle
                z -= 0.009 * end * math.exp(-((abs(u) - inner) / 0.035) ** 2)
            return (x, v * length, z)

        turns = np.linspace(0, 2 * np.pi, around, endpoint=False) + 0.001
        o = sheet([[point(v, t) for t in turns] for v in np.linspace(0.0, 1, rows)], caramel, closed=True)
        # Faces wind the other way round here
        o.data.flip_normals()
        o.data.materials.append(cream)
        for face in o.data.polygons:
            t = turns[(face.index % around)] + math.pi / around
            if math.sin(t) > 0 and abs(math.cos(t)) ** 0.55 < inner:
                face.material_index = 1
        made = [o]
        t = math.acos(inner ** (1 / 0.55))
        for a in (t, math.pi - t):
            made.append(tube([np.array(point(v, a)) + [0, 0, 0.005] for v in np.linspace(0.03, 0.97, 30)], 0.0042, trim, 5))
        return made

    knots = lambda *pairs: (lambda v: float(np.interp(v, [p[0] for p in pairs], [p[1] for p in pairs])))
    smooth = lambda f: (lambda v: sum(f(min(1, max(0, v + d))) for d in np.linspace(-0.09, 0.09, 9)) / 9)

    # Seat: the front edge is at v = 0
    for o in shell(0.52, smooth(knots((0, 0.5), (0.6, 0.52), (1, 0.44))), lambda v: 0.105, smooth(knots((0, 0.018), (0.4, 0.045), (1, 0.05))), 6):
        place(o, (0, 0.452, 0.275), (-math.pi / 2 + 0.05, 0, 0))
    # Back: narrow at the waist, wide at the shoulders, with a rounded headrest
    recline = -0.17
    pivot = (0, 0.47, -0.2)
    back = shell(0.72, smooth(knots((0, 0.42), (0.18, 0.43), (0.42, 0.45), (0.62, 0.5), (0.74, 0.47), (0.86, 0.33), (1, 0.29))),
                 lambda v: 0.095, smooth(knots((0, 0.055), (0.3, 0.07), (0.62, 0.075), (0.78, 0.03), (0.9, 0.012), (1, 0.0))), 9)
    for o in back:
        place(o, pivot, (recline, 0, 0))
    # A small pillow on a strap for the head, and one for the lower back
    for y, w, h, z in ((0.625, 0.235, 0.12, 0.066), (0.15, 0.285, 0.155, 0.07)):
        before = len(parts)
        pad((w, 0.075, h), (0, y, z), caramel, 2.8, (math.pi / 2, 0, 0), 14)
        for o in parts[before:]:
            place(o, pivot, (recline, 0, 0))

    # Hinges and armrests
    for side in (-1, 1):
        lathe([(0.0001, -0.014), (0.04, -0.014), (0.045, -0.008), (0.045, 0.008), (0.04, 0.014), (0.0001, 0.014)], (side * 0.232, 0.462, -0.2), steel, 26, (0, 0, math.pi / 2))
        lathe([(0.0001, 0), (0.016, 0), (0.016, 0.004), (0.0001, 0.005)], (side * 0.2465, 0.462, -0.2), brass, 18, (0, 0, -side * math.pi / 2))
        bracket = [(side * 0.15, 0.398, 0.0), (side * 0.25, 0.398, 0.0), (side * 0.292, 0.41, 0.0), (side * 0.303, 0.45, 0.0), (side * 0.303, 0.55, 0.0), (side * 0.303, 0.64, 0.0)]
        curved = bezier([bracket[0], bracket[1], bracket[2], bracket[3], bracket[4], bracket[4], bracket[5]], 9)
        tube(curved, 0.0145, steel, 14)
        tube([(side * 0.303, 0.545, 0), (side * 0.303, 0.625, 0)], 0.0195, steel, 16)
        tube([(side * 0.303, 0.54, 0), (side * 0.303, 0.546, 0)], 0.0205, brass, 16)
        board((0.055, 0.012, 0.16), (side * 0.303, 0.642, 0.01), steel, 2, 0.004)
        pad((0.085, 0.05, 0.27), (side * 0.303, 0.665, 0.015), caramel, 5, n=14)

    # Mechanism, gas lift and its cover
    board((0.22, 0.035, 0.24), (0, 0.386, 0.0), steel, 2, 0.01)
    tube([(0.1, 0.376, 0.05), (0.2, 0.37, 0.07), (0.245, 0.364, 0.075)], 0.0055, chrome, 10)
    tube([(0.225, 0.366, 0.073), (0.27, 0.36, 0.079)], 0.009, rubber, 12)
    # Everything so far turns; the rest stays on the floor
    piece("seat")
    lathe([(0.0001, 0.2), (0.0165, 0.2), (0.0165, 0.375), (0.0001, 0.375)], (0, 0, 0), chrome, 24)
    lathe([(0.0001, 0.085), (0.03, 0.085), (0.03, 0.2), (0.027, 0.205), (0.027, 0.27), (0.024, 0.274), (0.0001, 0.274)], (0, 0, 0), steel, 28)

    # Five-pointed base on twin wheels
    lathe([(0.0001, 0.072), (0.046, 0.072), (0.052, 0.08), (0.05, 0.118), (0.04, 0.128), (0.0001, 0.13)], (0, 0, 0), steel, 30)
    lathe([(0.0502, 0.092), (0.0532, 0.094), (0.0532, 0.1), (0.0502, 0.102)], (0, 0, 0), brass, 30)
    for i in range(5):
        a = i / 5 * 2 * math.pi + 0.3
        out = np.array([math.sin(a), 0, math.cos(a)])
        side = np.array([math.cos(a), 0, -math.sin(a)])
        rows = []
        for k in np.linspace(0, 1, 12):
            w, h = 0.029 - 0.011 * k, 0.019 - 0.0075 * k
            c = out * (0.03 + 0.27 * k) + np.array([0, 0.101 - 0.019 * k ** 1.6, 0])
            rows.append([c + side * w * math.copysign(abs(math.cos(t)) ** 0.6, math.cos(t)) + np.array([0, h * math.copysign(abs(math.sin(t)) ** 0.6, math.sin(t)), 0])
                         for t in np.linspace(0, 2 * np.pi, 18, endpoint=False) + 0.01])
        arm = sheet(rows, steel, closed=True)
        weld(arm)
        end = out * 0.3
        lathe([(0.0001, 0.066), (0.019, 0.066), (0.021, 0.072), (0.021, 0.088), (0.017, 0.096), (0.0001, 0.098)], end, brass, 20)
        tube([end + [0, 0.045, 0], end + [0, 0.07, 0]], 0.006, chrome, 10)
        turn = a + rng.uniform(-0.9, 0.9)
        across = np.array([math.cos(turn), 0, -math.sin(turn)])
        axle = end + np.array([math.sin(turn), 0, math.cos(turn)]) * -0.012 + [0, 0.029, 0]
        for s in (-1, 1):
            wheel = lathe([(0.0001, -0.008), (0.019, -0.008), (0.0275, -0.0065), (0.029, -0.003), (0.029, 0.003), (0.0275, 0.0065), (0.019, 0.008), (0.0001, 0.008)], (0, 0, 0), rubber, 26, (0, 0, math.pi / 2))
            place(wheel, tuple(axle + across * 0.0135 * s), (0, turn, 0))
            cap = lathe([(0.0001, 0), (0.0095, 0), (0.0085, 0.0018), (0.0001, 0.0022)], (0, 0, 0), brass, 16, (0, 0, -s * math.pi / 2))
            place(cap, tuple(axle + across * 0.0215 * s), (0, turn, 0))
        arc = np.linspace(-0.2, math.pi + 0.2, 13)
        hood = [[axle + across * q + np.array([math.sin(turn) * math.cos(t), math.sin(t), math.cos(turn) * math.cos(t)]) * 0.0325 for t in arc] for q in np.linspace(-0.021, 0.021, 4)]
        cover = sheet(hood, steel)
        thick = cover.modifiers.new("s", "SOLIDIFY")
        thick.thickness = 0.003
        bpy.context.view_layer.objects.active = cover
        bpy.ops.object.select_all(action="DESELECT")
        cover.select_set(True)
        bpy.ops.object.modifier_apply(modifier="s")
    piece("legs")
    finish_set("chair", 2048)


# ---------- plants ----------

LEAF_W, LEAF_H = 512, 1024


def leaf_picture(kind):
    """Colour and height of one leaf, seen from above. x runs -1 to 1, y from stem to tip."""
    y, x = np.mgrid[0:LEAF_H, 0:LEAF_W].astype(np.float32)
    x = (x + 0.5) / LEAF_W * 2 - 1
    y = (y + 0.5) / LEAF_H
    c = lambda s: np.array(srgb(s)[:3], np.float32) ** (1 / 2.2)
    mix = lambda a, b, t: a + (b - a) * np.clip(t, 0, 1)[..., None]
    speckle = np.zeros_like(x)
    for size, power in ((8, 0.4), (24, 0.3), (72, 0.2), (200, 0.1)):
        g = rng.random((size * 2 + 2, size + 2)).astype(np.float32)
        gy, gx = y * size * 2, (x + 1) / 2 * size
        iy, ix = gy.astype(int), gx.astype(int)
        fy, fx = gy - iy, gx - ix
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        speckle += power * ((g[iy, ix] * (1 - fx) + g[iy, ix + 1] * fx) * (1 - fy) + (g[iy + 1, ix] * (1 - fx) + g[iy + 1, ix + 1] * fx) * fy)
    away = np.abs(x)
    if kind == "snake":
        bands = np.sin(y * 58 + speckle * 9 + np.sin(x * 5) * 1.6)
        color = mix(np.broadcast_to(c("#2c5236"), (*x.shape, 3)), c("#8aa878"), np.clip(bands * 1.4 - 0.3, 0, 1) * 0.75)
        color = mix(color, c("#e3d98a"), np.clip((away - 0.74 + speckle * 0.06) * 14, 0, 1))
        height = 0.25 * np.cos(x * 1.5) + 0.02 * np.sin(x * 90)
        return color * (0.86 + 0.28 * speckle)[..., None], height, 0.42
    slope, count, tones, vein, width = {
        "monstera": (0.3, 9, ("#1f5a2c", "#3f8a3c"), "#8fbd68", 0.02),
        "fig": (0.5, 8, ("#2a5f2a", "#5a9440"), "#b5cf83", 0.026),
        "pothos": (0.6, 6, ("#3d8436", "#7dbb48"), "#cfe08c", 0.022),
    }[kind]
    phase = (y - slope * away * 0.5) * count
    distance = np.abs(phase - np.round(phase)) / count
    side = np.exp(-(distance / (0.0085 * (1.15 - away * 0.6))) ** 2) * (away < 0.97)
    rib = np.exp(-(away / (width * (1.5 - y))) ** 2)
    color = mix(np.broadcast_to(c(tones[0]), (*x.shape, 3)), c(tones[1]), speckle * 0.9 + away * 0.2 + 0.1 * np.cos((phase - np.round(phase)) * 2 * np.pi))
    if kind == "pothos":
        color = mix(color, c("#eef0b2"), np.clip((speckle - 0.58) * 9, 0, 1) * 0.75)
    color = mix(color, c(vein), side * 0.45)
    color = mix(color, c(vein), rib * 0.85)
    height = 0.35 * np.cos((phase - np.round(phase)) * 2 * np.pi) * -0.5 - side * 0.35 + rib * 0.5 + speckle * 0.12
    return color * (0.9 + 0.2 * speckle)[..., None], height, 0.36


TILES = {kind: i for i, kind in enumerate(["monstera", "fig", "snake", "pothos"])}


def leaf_material():
    color, normal, rough = [], [], []
    for kind in TILES:
        c, h, r = leaf_picture(kind)
        color.append(c)
        gy, gx = np.gradient(h * 14)
        nrm = np.stack([-gx, -gy, np.ones_like(h)], -1)
        normal.append(nrm / np.linalg.norm(nrm, axis=-1, keepdims=True) * 0.5 + 0.5)
        rough.append(np.full_like(h, r))
    m = bpy.data.materials.new("leaves")
    m.use_nodes = True
    m.use_backface_culling = False
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.4

    def picture(name, tiles, space):
        p = np.concatenate(tiles, 1)
        p = np.concatenate([np.clip(p, 0, 1), np.ones((*p.shape[:2], 1))], -1).astype(np.float32)
        image = bpy.data.images.new(name, p.shape[1], p.shape[0], alpha=False)
        image.colorspace_settings.name = space
        image.pixels.foreach_set(p.ravel())
        image.pack()
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = image
        return n.outputs[0]

    nt.links.new(picture("leafcolor", color, "sRGB"), b.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(picture("leafnormal", normal, "Non-Color"), n.inputs["Color"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])
    return m


class Foliage:
    """Collects leaves and stems of one plant into a single mesh."""

    def __init__(self, kind):
        self.tile = TILES[kind]
        self.kind = kind
        self.verts, self.faces, self.uvs, self.tones = [], [], [], []

    def grid(self, points, uv, tone, closed=False):
        rows, cols = points.shape[:2]
        first = len(self.verts)
        self.verts.extend(points.reshape(-1, 3))
        u = (self.tile + 0.012 + np.clip(uv[..., 0], 0, 1) * 0.976) / len(TILES)
        self.uvs.extend(np.stack([u, 0.004 + np.clip(uv[..., 1], 0, 1) * 0.992], -1).reshape(-1, 2))
        self.tones.extend(np.broadcast_to(tone, (rows, cols)).ravel())
        self.faces.extend((first + i * cols + j, first + i * cols + j + 1, first + (i + 1) * cols + j + 1, first + (i + 1) * cols + j)
                          for i in range(rows - 1) for j in range(cols - 1))

    def stem(self, points, r0, r1, tone=0.8, sides=6):
        p = np.asarray(points, float)
        d = np.gradient(p, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        u = np.cross(d[0], [0.31, 0.2, 0.93])
        rows, uv = [], []
        for i in range(len(p)):
            u = u - d[i] * np.dot(u, d[i])
            u /= np.linalg.norm(u)
            w = np.cross(d[i], u)
            r = r0 + (r1 - r0) * i / (len(p) - 1)
            t = np.linspace(0, 2 * np.pi, sides + 1)
            rows.append(p[i] + r * (np.cos(t)[:, None] * u + np.sin(t)[:, None] * w))
            uv.append(np.stack([0.5 + 0.02 * np.cos(t), np.full(sides + 1, 0.2 + 0.5 * i / len(p))], 1))
        self.grid(np.array(rows), np.array(uv), tone)

    def leaf(self, at, heading, rise, length, width, droop, tone=1.0, roll=0.0, cup=0.25, wave=0.0, sweep=0.0, shape=None, rows=11, cols=5):
        """heading turns around the plant, rise is the starting angle above level, droop bends it down along its length."""
        t = shape[0] if shape else np.linspace(0, 1, rows)
        half = shape[1] if shape else np.sin(np.pi * t ** 0.8) ** 0.8
        s = np.linspace(-1, 1, cols)
        out = np.array([math.sin(heading), 0, math.cos(heading)])
        side = np.array([math.cos(heading), 0, -math.sin(heading)])
        angle = rise - droop * t
        step = np.diff(t, prepend=0) * length
        line = np.asarray(at) + np.cumsum(step[:, None] * (np.cos(angle)[:, None] * out + np.sin(angle)[:, None] * [0, 1, 0]), 0)
        up = np.cos(angle)[:, None] * [0, 1, 0] - np.sin(angle)[:, None] * out
        along = np.cos(angle)[:, None] * out + np.sin(angle)[:, None] * [0, 1, 0]
        across = side * math.cos(roll) + up * math.sin(roll)
        lift = up * math.cos(roll) - side * math.sin(roll)
        phase = rng.random() * 6
        points = np.empty((len(t), cols, 3))
        uv = np.empty((len(t), cols, 2))
        for j, q in enumerate(s):
            w = half * width / 2 * q
            z = cup * np.abs(w) + wave * width * np.sin(t * 9 + phase + (2 if q > 0 else 0)) * abs(q) ** 2
            points[:, j] = line + across * w[:, None] + lift * z[:, None] + along * (sweep * np.abs(w))[:, None]
            uv[:, j] = np.stack([0.5 + q * half / 2, t], 1)
        self.grid(points, uv, tone * rng.uniform(0.86, 1.1) * (0.82 + 0.18 * np.clip(t * 3, 0, 1))[:, None])

    def build(self, mat):
        me = bpy.data.meshes.new(self.kind)
        me.from_pydata([tuple(map(float, v)) for v in self.verts], [], self.faces)
        uv = me.uv_layers.new(name="UVMap")
        index = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", index)
        uv.data.foreach_set("uv", np.array(self.uvs, np.float32)[index].ravel())
        tone = np.array(self.tones, np.float32)
        tint = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT")
        tint.data.foreach_set("color", np.stack([tone, tone, tone, np.ones_like(tone)], 1).astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(mat)
        o = bpy.data.objects.new(self.kind, me)
        bpy.context.scene.collection.objects.link(o)
        to_blender(o)
        return o


SOIL = 0.29


def curve(p, q, bow, n=9):
    t = np.linspace(0, 1, n)[:, None]
    p, q = np.asarray(p, float), np.asarray(q, float)
    return p + (q - p) * t + np.asarray(bow) * np.sin(np.pi * t)


def plants():
    mat = leaf_material()

    # Monstera: broad leaves with deep cuts, on long stalks
    monstera = Foliage("monstera")
    cuts = np.array([0.36, 0.52, 0.67, 0.8])
    t = np.unique(np.concatenate([[0, 0.02, 0.06, 0.12, 0.2, 0.96, 1], cuts - 0.045, cuts - 0.012, cuts, cuts + 0.012, (cuts[:-1] + cuts[1:]) / 2]))
    body = np.clip(np.sin(np.pi * np.clip(t * 0.97 + 0.045, 0, 1) ** 0.72), 0, 1) ** 0.7
    notch = np.min(np.abs(t[:, None] - cuts), 1)
    half = np.where(notch < 1e-6, body * 0.42, np.where(notch < 0.013, body * 0.76, body))
    half[-1] = 0.02
    for i in range(15):
        heading = i * 2.4 + rng.normal() * 0.15
        k = i / 15
        reach = 0.13 + 0.24 * (1 - k)
        high = SOIL + 0.24 + 0.42 * k + rng.random() * 0.06
        end = np.array([math.sin(heading) * reach, high, math.cos(heading) * reach])
        monstera.stem(curve((math.sin(heading) * 0.03, SOIL, math.cos(heading) * 0.03), end, (0, 0.05, 0)), 0.0085, 0.0055, 0.85)
        size = 0.36 - 0.1 * k + rng.random() * 0.04
        monstera.leaf(end, heading, 0.35 + 0.5 * k, size, size * 0.98, 1.1, 0.8 + 0.3 * k, rng.normal() * 0.15, 0.16, 0.02, 0.26, (t, half), cols=7)

    # Fiddle-leaf fig: a small tree with big, wavy leaves
    fig = Foliage("fig")
    t = np.linspace(0, 1, 12)
    half = np.interp(t, [0, 0.06, 0.3, 0.45, 0.72, 0.9, 1], [0.05, 0.36, 0.66, 0.68, 1, 0.72, 0.04])
    trunk = curve((0, SOIL - 0.02, 0), (0.03, 1.3, 0.01), (0.03, 0, -0.02), 14)
    fig.stem(trunk, 0.02, 0.009, 0.62, 9)
    branch = curve(trunk[6], (-0.2, 1.12, 0.1), (-0.03, -0.03, 0), 9)
    fig.stem(branch, 0.012, 0.007, 0.62, 7)
    other = curve(trunk[5], (0.17, 0.98, -0.14), (0.03, -0.03, 0), 9)
    fig.stem(other, 0.012, 0.007, 0.62, 7)
    for line, count, big in ((trunk[4:], 17, 0.44), (branch[2:], 9, 0.36), (other[2:], 9, 0.36)):
        for i in range(count):
            k = i / (count - 1)
            at = line[min(len(line) - 1, int(k * (len(line) - 1) + 0.5))] + [0, 0.012 * (i % 3), 0]
            heading = i * 2.4 + big * 9
            size = big * (1 - 0.3 * k) * rng.uniform(0.88, 1.08)
            away = np.array([math.sin(heading), 0.45, math.cos(heading)]) * 0.045
            fig.stem([at, at + away * 0.5, at + away], 0.0045, 0.0035, 0.8, 5)
            fig.leaf(at + away, heading, 0.15 + 1.1 * k, size, size * 0.62, 0.85 - 0.3 * k, 0.8 + 0.28 * k, rng.normal() * 0.2, 0.3, 0.05, 0.1, (t, half), cols=6)

    # Snake plant: stiff upright blades
    snake = Foliage("snake")
    t = np.linspace(0, 1, 12)
    half = np.interp(t, [0, 0.15, 0.5, 0.8, 0.94, 1], [0.6, 0.8, 1, 0.8, 0.36, 0.01])
    for i in range(17):
        heading = i * 2.4
        r = 0.02 + 0.075 * (i / 17) ** 0.6
        snake.leaf((math.sin(heading) * r, SOIL - 0.02, math.cos(heading) * r), heading, 1.5 - 0.32 * (i / 17) - rng.random() * 0.08, 0.72 - 0.024 * i + rng.random() * 0.07, 0.085, 0.05 + rng.normal() * 0.08, 1.0, 0, 0.75, 0.02, 0, (t, half), cols=5)

    # Pothos: heart-shaped leaves on vines that hang over the rim
    pothos = Foliage("pothos")
    t = np.linspace(0, 1, 9)
    half = np.interp(t, [0, 0.05, 0.2, 0.36, 0.6, 0.85, 1], [0.3, 0.74, 1, 0.98, 0.72, 0.28, 0.01])
    for v in range(8):
        heading = v * 0.785 + rng.normal() * 0.14
        hang = [0.62, 0.3, 0.48, 0.2, 0.7, 0.36, 0.52, 0.26][v]
        out = np.array([math.sin(heading), 0, math.cos(heading)])
        vine = bezier([(0, SOIL, 0), out * 0.1 + [0, SOIL + 0.13, 0], out * 0.24 + [0, SOIL + 0.13, 0], out * 0.255 + [0, SOIL - 0.05, 0],
                       out * 0.27 + [0, SOIL - 0.16, 0], out * 0.235 + [0.02, SOIL - hang * 0.7, 0], out * 0.25 + [0.02, SOIL - hang, 0]], 9)
        pothos.stem(vine, 0.0045, 0.0028, 0.9, 5)
        for i in range(3, len(vine), 2):
            turn = heading + (0.9 if i % 4 == 1 else -0.9) + rng.normal() * 0.25
            size = 0.155 * rng.uniform(0.8, 1.1) * (1 - 0.3 * i / len(vine))
            at = vine[i] + np.array([math.sin(turn), 0.4, math.cos(turn)]) * 0.03
            pothos.stem([vine[i], (vine[i] + at) / 2 + [0, 0.006, 0], at], 0.0025, 0.002, 0.95, 4)
            pothos.leaf(at, turn, 0.15 - 0.5 * (i > 9), size, size * 0.86, 1.2, 1.0, rng.normal() * 0.3, 0.3, 0.03, -0.25, (t, half), cols=5)
    for i in range(11):
        turn = i * 2.4
        at = np.array([math.sin(turn) * 0.09, SOIL + 0.09 + 0.05 * (i % 3), math.cos(turn) * 0.09])
        pothos.stem([(0, SOIL, 0), at * [0.6, 1, 0.6], at], 0.003, 0.0022, 0.95, 4)
        pothos.leaf(at, turn, 0.5, 0.16, 0.14, 1.1, 1.05, rng.normal() * 0.2, 0.3, 0.03, -0.25, (t, half), cols=5)

    # Pot with a rolled rim and a saucer, and lumpy soil. Their materials are in src/scene/materials.ts.
    glaze = plain("pot", "#ffffff")
    pot = lathe([(0.0001, 0.012), (0.135, 0.012), (0.142, 0.016), (0.147, 0.03), (0.166, 0.12), (0.184, 0.21), (0.192, 0.252), (0.2, 0.258), (0.21, 0.264), (0.214, 0.274), (0.2145, 0.306), (0.211, 0.316), (0.203, 0.32), (0.195, 0.317), (0.19, 0.308), (0.186, 0.27)],
                (0, 0, 0), glaze, 44)
    saucer = lathe([(0.0001, 0.0), (0.15, 0.0), (0.168, 0.004), (0.182, 0.024), (0.18, 0.029), (0.174, 0.026), (0.162, 0.011), (0.0001, 0.009)], (0, 0, 0), glaze, 44)
    pot = join([pot, saucer], "pot")
    r = np.r_[0.0001, np.linspace(0.02, 0.19, 12)]
    a = np.linspace(0, 2 * np.pi, 37)
    bumps = np.random.default_rng(5).normal(0, 0.0028, (13, 36))
    lumps = [[(q * math.cos(k), SOIL + 0.004 * math.sin(k * 5 + q * 40) + 0.005 * math.sin(k * 3 - q * 70) + 0.012 * (1 - q / 0.19) + bumps[i, j] * (0 < i < 12), q * math.sin(k)) for j, k in enumerate(a[:-1])] for i, q in enumerate(r)]
    # From the edge to the middle, so that it faces up. The site hides the back of its soil.
    soil = sheet(np.array(lumps)[::-1], plain("soil", "#ffffff"), closed=True)
    soil.data.update()
    if sum(f.normal.y * f.area for f in soil.data.polygons) < 0:
        soil.data.flip_normals()
    soil.name = soil.data.name = "soil"
    for o in (pot, soil):
        unwrap(o)
        to_blender(o)
        o.data.attributes.remove(o.data.attributes["grain"])
    objects = [f.build(mat) for f in (monstera, fig, snake, pothos)] + [pot, soil]
    for o in objects:
        print(o.name, "triangles", sum(len(p.vertices) - 2 for p in o.data.polygons))
    if PREVIEW:
        for i, o in enumerate(objects[:4]):
            for q in (o, *[p.copy() for p in (pot, soil)]):
                if q is not o:
                    bpy.context.scene.collection.objects.link(q)
                    q.name = "copy"
                    objects.append(q)
                q.location.x = (i - 1.5) * 0.85
        save("plants-spread", objects)
        for o in objects[6:]:
            bpy.data.objects.remove(o)
        for o in objects[:6]:
            o.location.x = 0
    global_preview = globals()["PREVIEW"]
    globals()["PREVIEW"] = False
    save("plants", objects[:6])
    globals()["PREVIEW"] = global_preview


# ---------- storage and lounge ----------

pieces = {}


def piece(name):
    """Everything made since the last call becomes one named piece of a set."""
    pieces[name] = join(list(parts), name)
    parts.clear()


def knitted(name, dark, light, columns, rows):
    """Chunky knitting: columns of nested V stitches. The grain holds the direction around y, and the way up."""
    m, nt, b = base(name, 0.95)
    split = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(grain_coords(nt, (1, 1, 1)), split.inputs[0])
    turn = math_node(nt, "DIVIDE", math_node(nt, "ARCTAN2", split.outputs[0], split.outputs[1]), 2 * math.pi)
    across = math_node(nt, "FRACT", math_node(nt, "MULTIPLY", math_node(nt, "ADD", turn, 1), columns), 0)
    off = math_node(nt, "ABSOLUTE", math_node(nt, "SUBTRACT", math_node(nt, "MULTIPLY", across, 2), 1), 0)
    up = math_node(nt, "FRACT", math_node(nt, "ADD", math_node(nt, "MULTIPLY", split.outputs[2], rows), math_node(nt, "MULTIPLY", off, 0.62)), 0)
    strand = math_node(nt, "SINE", math_node(nt, "MULTIPLY", up, math.pi), 0)
    half = math_node(nt, "SINE", math_node(nt, "MULTIPLY", off, math.pi), 0)
    height = math_node(nt, "MULTIPLY", math_node(nt, "POWER", strand, 0.6), math_node(nt, "ADD", math_node(nt, "MULTIPLY", half, 0.65), 0.35))
    nt.links.new(ramp(nt, height, [(0.08, dark), (0.6, light)]), b.inputs["Base Color"])
    bump(nt, b, height, 1.0, 0.014)
    return m


def share(o, scales):
    """Resizes each piece on the shared picture and packs everything again."""
    tag = np.empty(len(o.data.polygons), np.int32)
    o.data.attributes["piece"].data.foreach_get("value", tag)
    count = np.empty(len(tag), np.int32)
    o.data.polygons.foreach_get("loop_total", count)
    data = o.data.uv_layers.active.data
    uv = np.empty(len(data) * 2, np.float32)
    data.foreach_get("uv", uv)
    data.foreach_set("uv", uv * np.repeat(np.repeat(np.asarray(scales, np.float32)[tag], count), 2))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=0.002)
    bpy.ops.object.mode_set(mode="OBJECT")


def finish_set(name, size, plain_pieces=(), detail=None, shading=()):
    """Bakes several pieces onto one shared picture. plain_pieces get their material from the site instead.
    detail gives some pieces a larger or smaller share of the picture. The plain pieces in shading darken the
    first baked piece where they touch it."""
    baked = [p for p in pieces if p not in plain_pieces]
    for i, p in enumerate(baked):
        o = pieces[p]
        # Apart from each other, so they do not shade one another
        o.data.transform(Matrix.Translation((i * 4, 0, 0)))
        tag = o.data.attributes.new("piece", "INT", "FACE")
        tag.data.foreach_set("value", [i] * len(o.data.polygons))
    for p in plain_pieces:
        to_blender(pieces[p])
        pieces[p].hide_render = p not in shading
    # A piece may have the same name as its set, and names must be unique
    whole = join([pieces[p] for p in baked], name + "-set")
    to_blender(whole)
    unwrap(whole, 0.002)
    if detail:
        share(whole, [detail.get(p, 1) for p in baked])
    bake(whole, size)
    out = []
    for i, p in enumerate(baked):
        o = whole.copy()
        o.data = whole.data.copy()
        o.name = o.data.name = p
        bpy.context.scene.collection.objects.link(o)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        tag = bm.faces.layers.int["piece"]
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[tag] != i], context="FACES")
        bm.to_mesh(o.data)
        bm.free()
        o.data.attributes.remove(o.data.attributes["piece"])
        o.data.transform(Matrix.Translation((-i * 4, 0, 0)))
        print(p, "triangles", sum(len(q.vertices) - 2 for q in o.data.polygons))
        out.append(o)
    bpy.data.objects.remove(whole)
    for p in plain_pieces:
        o = pieces[p]
        o.data.attributes.remove(o.data.attributes["grain"])
        out.append(o)
    if PREVIEW:
        for i, o in enumerate(out[:len(baked)]):
            o.location.x = i * 0.85
        for o in out[len(baked):]:
            o.location.x = (len(baked) - 1) * 0.85
        preview(name, out)
        for o in out:
            o.location.x = 0
    globals()["PREVIEW"], shown = False, PREVIEW
    save(name, out)
    globals()["PREVIEW"] = shown
    pieces.clear()


def bookshelf():
    """1.5 m wide and 1.9 m high, with its books and linen boxes."""
    oak = wood("oak", "#8a5831", "#ae7746", "#c48f5b", 0.5, 11, 0.5)
    inner = wood("inner", "#7a4c2b", "#94623a", "#a87448", 0.6, 9, 0.5)
    linen = cloth("linen", "#b98f5c", "#dcb888", scale=620, strength=0.7)
    leather = plain("leather", "#6d4129", 0.6, vary="#84543a", scale=160, bumpy=0.25)
    paper = plain("paper", "#e9dcc0", 0.9, vary="#f7eeda", scale=240)
    gold = plain("gold", "#dcb163", 0.35, 0.8)
    brass = plain("brass", "#d8a955", 0.28, 0.95)
    covers = [cloth(f"cover{i}", c, d, scale=800, strength=0.25) for i, (c, d) in enumerate(
        [("#b25a3c", "#ca7152"), ("#3d5c82", "#4f7198"), ("#6f8c76", "#8aa791"), ("#d49f52", "#ebbd74"), ("#7a4c5c", "#94647a"), ("#e2d2b4", "#f5ead2"), ("#4f717e", "#66899a"), ("#a87848", "#c4945f")])]
    w, h, d = 1.5, 1.9, 0.36
    levels = [0.08, 0.53, 0.98, 1.43]
    for s in (-1, 1):
        board((0.04, h - 0.034, d), (s * (w / 2 - 0.02), (h - 0.034) / 2, 0), oak, 1, 0.006, segments=2)
    # Top with a stepped moulding under it
    board((w + 0.012, 0.034, d + 0.008), (0, h - 0.017, 0.004), oak, 0, 0.009, segments=3)
    board((w - 0.08, 0.026, 0.02), (0, h - 0.047, d / 2 - 0.012), oak, 0, 0.007, segments=2)
    board((w - 0.08, 0.062, 0.018), (0, 0.031, d / 2 - 0.03), inner, 0, 0.003, segments=1)
    for i in range(10):
        bw = (w - 0.08) / 10
        board((bw - 0.0015, h - 0.05, 0.014), (-(w - 0.08) / 2 + bw * (i + 0.5), h / 2 - 0.01, -d / 2 + 0.02), inner, 1, 0.0035, segments=1)
    for y in levels:
        board((w - 0.08, 0.028, d - 0.045), (0, y + 0.0035, 0.004), oak, 0, 0.002, segments=1)
        board((w - 0.08, 0.04, 0.018), (0, y - 0.0025, d / 2 - 0.014), oak, 0, 0.005, segments=2)

    def box(size, at, mat, axis=1, turn=(0, 0, 0)):
        return board(size, at, mat, axis, 0, turn)

    def book(x, y, wide, high, deep, mat, lean=0.0):
        """x is the left edge at the shelf. Covers, a rounded spine and the page block between them."""
        turn = (0, 0, lean)
        root = Vector((x, y, 0.02))
        put = lambda q: tuple(root + Matrix.Rotation(lean, 3, "Z") @ Vector(q))
        front = deep / 2
        for s in (0.0016, wide - 0.0016):
            box((0.0032, high, deep - 0.004), put((s, high / 2, -0.002)), mat, turn=turn)
        k = np.linspace(-1, 1, 6)
        rows = [[put((wide / 2 + u * wide / 2, v, front - 0.004 + 0.007 * (1 - u * u))) for u in k] for v in (0, high)]
        sheet(rows, mat, axis=1)
        box((wide - 0.006, high - 0.012, deep - 0.012), put((wide / 2, high / 2, -0.003)), paper, turn=turn)
        style = rng.integers(0, 4)
        bands = {0: (0.12, 0.88), 1: (0.2, 0.26, 0.8), 2: (0.74,), 3: ()}[int(style)]
        for b in bands:
            rows = [[put((wide / 2 + u * wide / 2, high * b + v, front - 0.0032 + 0.0072 * (1 - u * u))) for u in k] for v in (0, 0.005)]
            sheet(rows, gold)
        if style in (1, 2) and wide > 0.034:
            rows = [[put((wide / 2 + u * wide * 0.36, high * 0.42 + v, front - 0.0032 + 0.0072 * (1 - (u * 0.72) ** 2))) for u in k] for v in (0, high * 0.2)]
            sheet(rows, paper if style == 1 else gold)

    # Every colour comes up once before any repeats
    stack = []

    def cover():
        if not stack:
            stack.extend(rng.permutation(8))
        return covers[stack.pop()]

    def row(y, x, stop):
        while x < stop:
            wide = rng.uniform(0.026, 0.055)
            last = x + wide * 2 > stop
            book(x + (0.05 if last else 0), y + 0.0175, wide, rng.uniform(0.22, 0.33), rng.uniform(0.19, 0.235), cover(), 0.15 if last else 0)
            x += wide + 0.0015

    row(levels[1], -0.7, -0.13)
    row(levels[1], 0.31, 0.62)
    row(levels[3], -0.7, -0.35)
    row(levels[3], 0.05, 0.62)
    for x in (-0.46, 0, 0.46):
        y = levels[0] + 0.0175
        board((0.42, 0.25, 0.29), (x, y + 0.125, 0.015), linen, 0, 0.022, segments=3)
        board((0.43, 0.075, 0.3), (x, y + 0.232, 0.015), linen, 0, 0.018, segments=3)
        strap = bezier([(x - 0.055, y + 0.165, 0.165), (x - 0.05, y + 0.125, 0.198), (x + 0.05, y + 0.125, 0.198), (x + 0.055, y + 0.165, 0.165)], 10)
        tube(strap, 0.0065, leather, 7)
        for s in (-1, 1):
            lathe([(0.0001, 0), (0.0085, 0), (0.0075, 0.004), (0.0001, 0.0055)], (x + s * 0.055, y + 0.166, 0.1615), brass, 14, (math.pi / 2, 0, 0))
    finish("bookshelf", 2048)


def lounge():
    """The smaller furniture, sharing one picture."""
    walnut = wood("walnut", "#5f3823", "#855638", "#a06f4b", 0.42, 10, 0.5)
    oak = wood("oak", "#a06b3d", "#c18a55", "#d6a570", 0.42, 11, 0.5)
    ash = wood("ash", "#bb8a56", "#d6ab75", "#e6c494", 0.5, 9, 0.55)
    brass = plain("brass", "#d8a955", 0.28, 0.95)
    stone = plain("stone", "#d9c7a8", 0.55, vary="#f0e4cd", scale=14)

    # Sideboard: rolling doors made of slim rounded slats, on splayed legs. Its top is 0.62 m high.
    board((1.0, 0.026, 0.42), (0, 0.607, 0), walnut, 0, 0.0085)
    board((0.98, 0.026, 0.4), (0, 0.183, 0), walnut, 0, 0.0085)
    for s in (-1, 1):
        board((0.026, 0.42, 0.4), (s * 0.477, 0.394, 0), walnut, 1, 0.0075)
    board((0.94, 0.4, 0.01), (0, 0.394, -0.185), walnut, 0, 0)
    board((0.94, 0.4, 0.012), (0, 0.394, 0.158), walnut, 0, 0)
    slats = 38
    for i in range(slats):
        x = -0.462 + 0.924 * (i + 0.5) / slats
        z = 0.176 if i < slats / 2 else 0.171
        board((0.0225, 0.396, 0.016), (x, 0.395, z), oak, 1, 0.007, segments=1)
    for s in (-1, 1):
        board((0.013, 0.13, 0.014), (s * 0.031, 0.4, 0.189), brass, 1, 0.005, segments=2)
    board((0.84, 0.03, 0.03), (0, 0.158, 0.12), walnut, 0, 0.006, segments=1)
    board((0.84, 0.03, 0.03), (0, 0.158, -0.12), walnut, 0, 0.006, segments=1)
    for x in (-1, 1):
        for z in (-1, 1):
            p, q = np.array([x * 0.39, 0.165, z * 0.125]), np.array([x * 0.435, 0, z * 0.16])
            tube([p, p + (q - p) * 0.72], [0.0185, 0.0135], walnut, 12)
            tube([p + (q - p) * 0.72, q], [0.0142, 0.0115], brass, 12)
    piece("cabinet")

    # Round side table with a small shelf. Its top is 0.4375 m high.
    lathe([(0.0001, 0.4075), (0.26, 0.4075), (0.282, 0.413), (0.297, 0.424), (0.3, 0.4305), (0.297, 0.4362), (0.292, 0.4375), (0.252, 0.4375)], (0, 0, 0), oak, 52, axis=0)
    lathe([(0.252, 0.4375), (0.2512, 0.4366), (0.2448, 0.4366), (0.244, 0.4375)], (0, 0, 0), brass, 52)
    lathe([(0.244, 0.4375), (0.0001, 0.4375)], (0, 0, 0), oak, 52, axis=0)
    for i in range(3):
        a = i / 3 * 2 * math.pi
        out = np.array([math.sin(a), 0, math.cos(a)])
        line = bezier([out * 0.15 + [0, 0.41, 0], out * 0.17 + [0, 0.27, 0], out * 0.185 + [0, 0.16, 0], out * 0.235], 10)
        tube(line, np.linspace(0.0185, 0.0115, len(line)), walnut, 12)
        tube([line[-2] + [0, 0.004, 0], line[-1]], 0.0132, brass, 12)
    lathe([(0.0001, 0.142), (0.168, 0.142), (0.176, 0.147), (0.176, 0.154), (0.168, 0.159), (0.0001, 0.159)], (0, 0, 0), walnut, 40, axis=0)
    piece("sideTable")

    # Painter's stool with a dished seat, 0.4475 m high at the rim
    lathe([(0.0001, 0.412), (0.17, 0.412), (0.19, 0.418), (0.2, 0.43), (0.2, 0.439), (0.194, 0.4465), (0.184, 0.4475), (0.0001, 0.4475)], (0, 0, 0), ash, 44, axis=0)
    marks = [("#c93f38", 0.12, -0.06, 0.012), ("#3f6187", -0.11, -0.1, 0.009), ("#e3a857", 0.05, -0.15, 0.014), ("#6f957f", -0.15, 0.02, 0.008), ("#fff6e4", 0.15, 0.06, 0.01), ("#c93f38", -0.06, -0.155, 0.006)]
    for i, (color, x, z, r) in enumerate(marks):
        lathe([(0.0001, 0.0012), (r * 0.8, 0.001), (r, 0)], (x, 0.4476, z), plain(f"drop{i}", color, 0.35), 12)
    for i in range(4):
        a = i / 4 * 2 * math.pi + 0.4
        out = np.array([math.sin(a), 0, math.cos(a)])
        k = np.linspace(0, 1, 12)
        thick = 0.0135 + 0.0035 * np.sin(k * np.pi) ** 2 - 0.0025 * k + 0.003 * np.exp(-((k - 0.4) / 0.04) ** 2)
        tube(out * 0.115 + [0, 0.415, 0] + (out * 0.052 - [0, 0.415, 0]) * k[:, None], thick, walnut, 12)
    ring = np.linspace(0, 2 * np.pi, 44, endpoint=False)
    tube(np.stack([np.sin(ring) * 0.1365, np.full(44, 0.235), np.cos(ring) * 0.1365], 1), 0.0058, brass, 8, True)
    piece("stool")

    # Woven basket with two rolled mats
    wicker = plain("wicker", "#a87642", 0.85, vary="#d9ad72", scale=26, bumpy=0.3)
    pale = plain("palewicker", "#cda468", 0.85, vary="#eccb95", scale=26, bumpy=0.3)
    leather = plain("leather", "#6d4129", 0.6, vary="#84543a", scale=160, bumpy=0.25)
    wide = lambda y: float(np.interp(y, [0, 0.05, 0.2, 0.34], [0.172, 0.2, 0.222, 0.226]))
    stakes = 26
    for i in range(stakes):
        a = i / stakes * 2 * math.pi
        tube([(math.sin(a) * wide(y), y, math.cos(a) * wide(y)) for y in (0.004, 0.05, 0.2, 0.325)], 0.0045, wicker, 5)
    n = stakes * 2
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rows = 15
    for r in range(rows):
        y = 0.014 + r * 0.0212
        # Over one upright and under the next, swapped on every row
        weave = np.cos(a * stakes / 2 + (math.pi if r % 2 else 0)) * 0.0068
        tube(np.stack([np.sin(a) * (wide(y) + weave), np.full(n, y), np.cos(a) * (wide(y) + weave)], 1), 0.0108, pale if r in (9, 10, 11) else wicker, 4, True)
    for t in (0, math.pi):
        twist = np.linspace(0, 2 * np.pi, 72, endpoint=False)
        c = np.cos(twist * 18 + t)[:, None] * 0.0075 * np.stack([np.sin(twist), np.zeros(72), np.cos(twist)], 1) + np.sin(twist * 18 + t)[:, None] * [0, 0.0075, 0]
        tube(np.stack([np.sin(twist) * 0.227, np.full(72, 0.336), np.cos(twist) * 0.227], 1) + c, 0.0088, wicker, 6, True)
    # A cloth lining with a floor closes the gaps between the canes
    lining = cloth("lining", "#b3946a", "#d3b78c", scale=520, strength=0.6)
    inside = [(wide(y) - 0.0185, y) for y in (0.332, 0.26, 0.2, 0.13, 0.07, 0.04)]
    lathe([*inside, (0.162, 0.026), (0.15, 0.021), (0.0001, 0.021)], (0, 0, 0), lining, 44)
    lathe([(0.0001, 0.004), (0.172, 0.004), (0.18, 0.012), (0.174, 0.018)], (0, 0, 0), wicker, 40)
    for s in (-1, 1):
        k = np.linspace(-0.27, 0.27, 11)
        lift = np.cos(k / 0.27 * math.pi / 2)
        tube(np.stack([np.sin(k) * 0.236, 0.335 + lift * 0.075, s * np.cos(k) * 0.236], 1), 0.0088, leather, 8)
    wool = cloth("wool", "#bb5c40", "#dd8263", scale=330, strength=0.9)
    ivory = cloth("ivory", "#dfcfb0", "#f8eed8", scale=330, strength=0.9)
    for x, z, y, lean, mat in ((-0.083, 0.03, 0.3, 0.07, wool), (0.083, -0.03, 0.33, -0.09, ivory)):
        spiral = [(0.0001, 0.15)] + [p for q in np.linspace(0.012, 0.06, 5) for p in ((q - 0.0045, 0.154), (q, 0.145), (q + 0.0015, 0.154))] + [(0.068, 0.15), (0.0735, 0.142), (0.074, 0.13), (0.072, -0.1), (0.074, 0.028 - y)]
        o = lathe(spiral[::-1], (0, 0, 0), mat, 26)
        place(o, (x, y, z), (0, 0, lean))
        for h in (0.02, -0.06):
            strip = lathe([(0.0752, h - 0.011), (0.0762, h), (0.0752, h + 0.011)], (0, 0, 0), ivory if mat is wool else wool, 26)
            place(strip, (x, y, z), (0, 0, lean))
    piece("basket")

    # Knitted pouf
    knit = knitted("knit", "#b97a2f", "#f0bb66", 22, 15)
    k = np.linspace(-math.pi / 2, math.pi / 2, 30)
    around = np.linspace(0, 2 * np.pi, 66, endpoint=False)
    power = lambda v, e: np.sign(v) * np.abs(v) ** e
    grid, grain = [], []
    for i, t in enumerate(k):
        r = 0.292 * max(0.012, power(math.cos(t), 0.72))
        y = 0.158 + 0.155 * power(math.sin(t), 0.86) - 0.012 * math.exp(-(r / 0.05) ** 2) * (1 if t > 0 else -1)
        ribs = 1 + 0.012 * np.cos(around * 22) * math.cos(t)
        grid.append(np.stack([np.sin(around) * r * ribs, np.full(66, y), np.cos(around) * r * ribs], 1))
        grain.append(np.stack([np.sin(around), np.cos(around), np.full(66, i / 29)], 1))
    o = sheet(grid, knit, np.array(grain), None, True)
    lathe([(0.03, 0), (0.034, 0.006), (0.028, 0.014), (0.012, 0.018), (0.0001, 0.018)], (0, 0.302, 0), plain("button", "#a5613a", 0.6), 22)
    piece("pouf")

    # Floor lamp on a stone foot, with a walnut grip
    lathe([(0.0001, 0.0), (0.145, 0.0), (0.156, 0.006), (0.158, 0.018), (0.15, 0.03), (0.13, 0.036), (0.03, 0.04), (0.0001, 0.04)], (0, 0, 0), stone, 44)
    lathe([(0.024, 0.039), (0.026, 0.043), (0.018, 0.052), (0.0105, 0.058), (0.0105, 0.72), (0.0165, 0.725), (0.0165, 0.735)], (0, 0, 0), brass, 20)
    lathe([(0.0165, 0.735), (0.0185, 0.76), (0.0185, 0.89), (0.0165, 0.915)], (0, 0, 0), walnut, 20)
    lathe([(0.0165, 0.915), (0.0165, 0.925), (0.0105, 0.93), (0.0105, 1.46), (0.02, 1.47), (0.02, 1.51), (0.0001, 1.515)], (0, 0, 0), brass, 20)
    for t in range(3):
        a = t / 3 * 2 * math.pi
        tube([(0, 1.7, 0), (math.sin(a) * 0.146, 1.725, math.cos(a) * 0.146)], 0.0028, brass, 5)
    tube([(0, 1.5, 0), (0, 1.75, 0)], 0.004, brass, 8)
    lathe([(0.0001, 0.0), (0.009, 0.004), (0.011, 0.014), (0.006, 0.026), (0.0001, 0.03)], (0, 1.745, 0), brass, 16)
    tube([(0.045, 1.48, 0.03), (0.045, 1.33, 0.03)], 0.0014, brass, 5)
    lathe([(0.0001, 0), (0.0055, 0.004), (0.006, 0.012), (0.0001, 0.022)], (0.045, 1.312, 0.03), walnut, 10)
    piece("lamp")
    # Its pleated shade and bulb light up at night, so the site gives them their materials
    pleats = np.linspace(0, 2 * np.pi, 121)[:-1]
    fold = np.where(np.arange(120) % 2 == 0, 0.0045, -0.0045)
    rows = []
    for y, r in ((1.43, 0.232), (1.434, 0.234), (1.58, 0.193), (1.726, 0.152), (1.73, 0.15)):
        rows.append(np.stack([np.sin(pleats) * (r + fold), np.full(120, y), np.cos(pleats) * (r + fold)], 1))
    sheet(rows, stone, closed=True, axis=0)
    piece("shade")
    lathe([(0.0001, 1.512), (0.02, 1.52), (0.036, 1.545), (0.043, 1.575), (0.036, 1.605), (0.018, 1.621), (0.0001, 1.625)], (0, 0, 0), stone, 20)
    piece("bulb")
    finish_set("lounge", 2048, ("shade", "bulb"))


def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    parts.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.light_settings.distance = 0.35
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    s.cycles.device = "GPU"


if __name__ == "__main__":
    for model in MODELS:
        setup()
        globals()[model]()
