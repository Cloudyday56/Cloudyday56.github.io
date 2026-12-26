"""
Renders the backyards seen through the studio window. Run with Blender 5.3:

    blender -b -P art/backyards.py -- <output folder> [scene,scene] [samples] [width] [day,night]

Everything is modelled here, so nothing is downloaded. Each scene gives four
pictures: day and night, each split into the yard and the tree in front of it.
They are saved as PNG; the site uses them as public/garden-*.webp.
Coordinates match the room in metres, with Blender's z up: (x, -z, y).
The camera below must match src/scene/yard.ts.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]
SCENES = args[1].split(",") if len(args) > 1 else ["japanese", "western", "mediterranean"]
SAMPLES = int(args[2]) if len(args) > 2 else 256
WIDTH = int(args[3]) if len(args) > 3 else 2560
TIMES = args[4].split(",") if len(args) > 4 else ["day", "night"]

CAMERA = Vector((10.2, -10.2, 4.9))
TARGET = Vector((-5.0, 1.6, 0.95))
FOV = 34  # horizontal, in degrees
GROUND = -0.1
BACK = -7.2
SIDE = 6.5
FRONT = -2.95
NEAR = -3.5

rng = np.random.default_rng(5)
front_layer = []
night_only = []


# ---------- materials ----------

def material(name, c1, c2=None, scale=6.0, rough=0.8, bump=0.0, bump_scale=None, translucent=0.0, stretch=(1, 1, 1),
             emission=0.0, metallic=0.0, per_island=False, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n = nt.nodes
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Transmission Weight"].default_value = transmission
    rgba = lambda c: (*[pow(int(c[i:i + 2], 16) / 255, 2.2) for i in (1, 3, 5)], 1)
    color = None
    coords = n.new("ShaderNodeTexCoord")
    mapping = n.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = stretch
    nt.links.new(coords.outputs["Object"], mapping.inputs["Vector"])
    if c2:
        ramp = n.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = rgba(c1)
        ramp.color_ramp.elements[1].color = rgba(c2)
        if per_island:
            geo = n.new("ShaderNodeNewGeometry")
            nt.links.new(geo.outputs["Random Per Island"], ramp.inputs["Fac"])
        else:
            noise = n.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = scale
            noise.inputs["Detail"].default_value = 9
            noise.inputs["Roughness"].default_value = 0.65
            ramp.color_ramp.elements[0].position = 0.34
            ramp.color_ramp.elements[1].position = 0.66
            nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        color = ramp.outputs["Color"]
        nt.links.new(color, b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = rgba(c1)
    if bump:
        noise = n.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = bump_scale or scale * 4
        noise.inputs["Detail"].default_value = 8
        nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
        node = n.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = bump
        node.inputs["Distance"].default_value = 0.02
        nt.links.new(noise.outputs["Fac"], node.inputs["Height"])
        nt.links.new(node.outputs["Normal"], b.inputs["Normal"])
    if emission:
        b.inputs["Emission Color"].default_value = rgba(c1)
        b.inputs["Emission Strength"].default_value = 0
        m["glow"] = emission
    if translucent:
        t = n.new("ShaderNodeBsdfTranslucent")
        mix = n.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = translucent
        if color:
            nt.links.new(color, t.inputs["Color"])
        else:
            t.inputs["Color"].default_value = rgba(c1)
        nt.links.new(b.outputs[0], mix.inputs[1])
        nt.links.new(t.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], n["Material Output"].inputs["Surface"])
    return m


# ---------- shapes ----------

def add(mesh, mat, front=False, smooth=False):
    o = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(o)
    mesh.materials.append(mat)
    if smooth:
        mesh.shade_smooth()
    if front:
        front_layer.append(o)
    return o


def mesh_of(verts, faces, mat, front=False, smooth=False):
    """faces: an (n, k) array; every face has k corners."""
    verts = np.asarray(verts, dtype=np.float32)
    faces = np.asarray(faces, dtype=np.int32)
    me = bpy.data.meshes.new("m")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    k = faces.shape[1]
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel())
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    me.update(calc_edges=True)
    me.validate()
    return add(me, mat, front, smooth)


def box(size, at, mat, turn=0.0, front=False, bevel=0.006):
    x, y, z = [s / 2 for s in size]
    v = [(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    o = mesh_of(v, f, mat, front)
    o.location = at
    o.rotation_euler.z = turn
    if bevel:
        mod = o.modifiers.new("b", "BEVEL")
        mod.width = min(bevel, min(size) * 0.3)
        mod.segments = 2
    return o


def lathe(profile, at, mat, sides=40, front=False, smooth=True):
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    v = [(r * np.cos(t), r * np.sin(t), z) for r, z in profile for t in a]
    f = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
         for i in range(len(profile) - 1) for j in range(sides)]
    o = mesh_of(v, f, mat, front, smooth)
    o.location = at
    return o


def tubes(segments, mat, sides=8, front=False):
    """segments: (from, to, radius at start, radius at end)."""
    verts, faces = [], []
    ring = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for p, q, r0, r1 in segments:
        p, q = np.asarray(p, float), np.asarray(q, float)
        d = q - p
        d /= np.linalg.norm(d) + 1e-9
        u = np.cross(d, [0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        base = len(verts)
        for c, r in ((p, r0), (q, r1)):
            verts.extend(c + r * (np.cos(t) * u + np.sin(t) * w) for t in ring)
        faces.extend((base + i, base + (i + 1) % sides, base + sides + (i + 1) % sides, base + sides + i) for i in range(sides))
    return mesh_of(verts, faces, mat, front, True)


def rocks(items, mat, front=False):
    """items: (x, y, z, radius, flatness)."""
    for x, y, z, r, flat in items:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=r, location=(x, y, z))
        o = bpy.context.object
        me = o.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        k = rng.normal(size=(9, 3)) * 1.6 / r
        phase = rng.random(9) * 7
        wave = sum(np.sin(co @ k[i] * (1 + i * 0.35) + phase[i]) / (1.6 + i) for i in range(9))
        co *= (1 + 0.12 * wave)[:, None]
        co[:, 2] *= flat
        me.vertices.foreach_set("co", co.ravel())
        me.update()
        o.rotation_euler.z = rng.random() * 6
        me.materials.append(mat)
        me.shade_smooth()
        if front:
            front_layer.append(o)


def leaves(centers, size, mat, front=False, up=0.35, slim=0.45, droop=0.25):
    """One bent, pointed leaf at each centre."""
    c = np.asarray(centers, float)
    n = len(c)
    d = rng.normal(size=(n, 3))
    d[:, 2] = d[:, 2] * 0.5 - droop
    d /= np.linalg.norm(d, axis=1)[:, None]
    nrm = rng.normal(size=(n, 3)) * (1 - up) + np.array([0, 0, 1]) * up * 2
    side = np.cross(d, nrm)
    side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    nrm = np.cross(side, d)
    s = (size * rng.uniform(0.65, 1.3, n))[:, None]
    w = s * slim * 0.5
    v = np.stack([c, c + d * s * 0.45 + side * w + nrm * s * 0.08, c + d * s, c + d * s * 0.45 - side * w + nrm * s * 0.08], 1)
    base = np.arange(n)[:, None] * 4
    return mesh_of(v.reshape(-1, 3), np.concatenate([base + [0, 1, 2], base + [0, 2, 3]]), mat, front)


def blades(points, height, mat, width=0.006, lean=0.35, front=False):
    """Grass: one bent, tapering blade at each point."""
    p = np.asarray(points, float)
    n = len(p)
    a = rng.random(n) * 2 * np.pi
    d = np.stack([np.cos(a), np.sin(a), np.zeros(n)], 1)
    side = np.stack([-np.sin(a), np.cos(a), np.zeros(n)], 1) * width / 2
    h = (height * rng.uniform(0.5, 1.25, n))[:, None]
    bend = lean * rng.uniform(0.2, 1.4, n)[:, None]
    up = np.array([0, 0, 1])
    mid = p + up * h * 0.55 + d * h * bend * 0.35
    tip = p + up * h * (1 - bend * 0.25) + d * h * bend
    v = np.stack([p - side, p + side, mid + side * 0.8, mid - side * 0.8, tip], 1)
    base = np.arange(n)[:, None] * 5
    f = np.concatenate([base + [0, 1, 2], base + [0, 2, 3], base + [3, 2, 4]])
    return mesh_of(v.reshape(-1, 3), f, mat, front)


def scatter(n, x=(BACK, FRONT), y=(NEAR, SIDE), z=GROUND, keep=None):
    p = np.stack([rng.uniform(*x, n), rng.uniform(*y, n), np.full(n, z)], 1)
    return p[keep(p[:, 0], p[:, 1])] if keep else p


def blob(center, radii, n, shell=0.55):
    """Points inside an ellipsoid, denser towards its surface."""
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1)[:, None]
    return np.asarray(center) + d * (rng.uniform(shell, 1, n) ** 0.5)[:, None] * np.asarray(radii)


def tree(base, height, spread, bark, foliage, count, leaf, trunk=0.07, lean=(0, 0), start=0.35, front=False, slim=0.45, seed=1, droop=0.25, levels=5):
    """Branches split a few times; leaves gather around the thin ends."""
    r = np.random.default_rng(seed)
    segments, tips = [], []

    def grow(p, d, length, radius, level):
        q = p
        for _ in range(3):
            d = d + r.normal(size=3) * 0.12 + np.array([0, 0, 0.05])
            d /= np.linalg.norm(d)
            nxt = q + d * length / 3
            segments.append((q, nxt, radius, radius * 0.86))
            q = nxt
            radius *= 0.86
            if level <= 2:
                tips.append(q)
        if level == 0:
            return
        turn = r.random() * 6.28
        for i in range(3 if level > 2 else 2):
            a = turn + i * (2.1 if level > 2 else 3.14) + r.normal() * 0.35
            side = np.array([np.cos(a), np.sin(a), 0]) * spread
            grow(q, (d * 0.75 + side + np.array([0, 0, 0.12])), length * r.uniform(0.66, 0.82), radius * 0.72, level - 1)

    p = np.asarray(base, float)
    d = np.array([lean[0], lean[1], 1.0])
    grow(p, d / np.linalg.norm(d), height * start, trunk, levels)
    tubes(segments, bark, 8, front)
    tips = np.array(tips)
    pick = tips[r.integers(0, len(tips), count)]
    leaves(pick + r.normal(size=(count, 3)) * height * 0.045, leaf, foliage, front, slim=slim, droop=droop)


def shrub(center, radii, n, mat, twig, leaf=0.035, front=False):
    lumps = [blob(np.asarray(center) + rng.normal(size=3) * np.asarray(radii) * 0.35, np.asarray(radii) * rng.uniform(0.5, 0.8), n // 7) for _ in range(7)]
    p = np.concatenate(lumps)
    leaves(p[p[:, 2] > GROUND], leaf, mat, front, up=0.5, slim=0.55)
    lathe([(0.001, -radii[2] * 0.6), (radii[0] * 0.75, -radii[2] * 0.3), (radii[0] * 0.7, radii[2] * 0.3), (0.001, radii[2] * 0.6)], center, twig, 16, front)


def bamboo(points, height, stalk, foliage, front=False, leaf=0.12):
    segments, rings, tips = [], [], []
    for x, y in points:
        h = height * rng.uniform(0.8, 1.15)
        r = rng.uniform(0.018, 0.028)
        lean = rng.normal(size=2) * 0.05
        last = np.array([x, y, GROUND])
        steps = int(h / 0.24)
        for i in range(1, steps + 1):
            t = i / steps
            q = np.array([x + lean[0] * h * t * t * 2, y + lean[1] * h * t * t * 2, GROUND + h * t])
            segments.append((last, q, r * (1 - 0.5 * t), r * (1 - 0.5 * t)))
            rings.append((q - [0, 0, 0.006], q + [0, 0, 0.006], r * 1.16 * (1 - 0.5 * t), r * 1.16 * (1 - 0.5 * t)))
            if t > 0.3:
                tips.extend(q + rng.normal(size=(int(26 * t), 3)) * [0.17, 0.17, 0.1])
            last = q
    tubes(segments, stalk, 10, front)
    tubes(rings, stalk, 10, front)
    leaves(np.array(tips), leaf, foliage, front, slim=0.16, droop=0.7, up=0.2)


def light(kind, at, energy, color, size=0.1, night=True):
    data = bpy.data.lights.new("l", kind)
    data.energy = energy * 2.4
    data.color = color
    if kind == "POINT":
        data.shadow_soft_size = size
    o = bpy.data.objects.new("l", data)
    o.location = at
    bpy.context.scene.collection.objects.link(o)
    if night:
        night_only.append(o)
    return o


def water(outline_center, radius, z, name, wobble=0.12, color="#16342e", stones=None):
    """An organic pond. Returns a test for points outside it."""
    a = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    shape = lambda t: 1 + wobble * np.sin(2 * t + 0.6) + wobble * 0.6 * np.sin(3 * t + 2)
    cx, cy = outline_center
    rx, ry = radius
    ring = np.stack([cx + np.cos(a) * rx * shape(a), cy + np.sin(a) * ry * shape(a), np.full(96, z)], 1)
    m = material(name, color, rough=0.03, bump=0.12, bump_scale=9)
    mesh_of(np.concatenate([[[cx, cy, z]], ring]), [(0, i + 1, (i + 1) % 96 + 1) for i in range(96)], m)
    if stones:
        items = []
        t = 0.0
        while t < 2 * np.pi:
            r = rng.uniform(0.07, 0.15)
            k = shape(t) * 1.03
            items.append((cx + math.cos(t) * rx * k, cy + math.sin(t) * ry * k, z + 0.03, r, 0.65))
            t += r * 1.75 / math.hypot(rx * math.sin(t), ry * math.cos(t))
        rocks(items, stones)
    return lambda x, y: np.hypot((x - cx) / rx, (y - cy) / ry) > shape(np.arctan2((y - cy) / ry, (x - cx) / rx)) * 1.02


def plane(z, mat, x=(BACK - 14, FRONT + 0.2), y=(NEAR - 4, SIDE + 14)):
    return mesh_of([(x[0], y[0], z), (x[1], y[0], z), (x[1], y[1], z), (x[0], y[1], z)], [(0, 1, 2, 3)], mat)


def fence(mat, height, board, gap=0.012, rail=None):
    """Upright boards along the back and the far side."""
    for i in range(int((SIDE - NEAR) / (board + gap))):
        box((0.03, board, height + rng.normal() * 0.004), (BACK, NEAR + (i + 0.5) * (board + gap), GROUND + height / 2), mat, bevel=0.004)
    for i in range(int((FRONT + 1 - BACK) / (board + gap))):
        box((board, 0.03, height), (BACK + (i + 0.5) * (board + gap), SIDE, GROUND + height / 2), mat, bevel=0.004)
    if rail:
        for h in (0.25, 0.8):
            box((0.05, SIDE - NEAR, 0.07), (BACK + 0.035, (SIDE + NEAR) / 2, GROUND + height * h), rail)
            box((FRONT + 1 - BACK, 0.05, 0.07), ((FRONT + 1 + BACK) / 2, SIDE - 0.035, GROUND + height * h), rail)


# ---------- gardens ----------

def japanese():
    gravel = material("gravel", "#8f8570", "#bfb49c", 90, 0.95, 0.5, 160)
    moss = material("moss", "#34501f", "#6c8438", 5, 1.0, 0.9, 60)
    stone = material("stone", "#5f605c", "#96958d", 5, 0.9, 0.7, 24)
    slab = material("slab", "#6f6e69", "#9a978f", 4, 0.85, 0.5, 30)
    cedar = material("cedar", "#4a3020", "#7a5233", 5, 0.7, 0.35, 20, stretch=(6, 6, 0.6))
    reed = material("reed", "#a98a52", "#cfb377", 8, 0.6, 0.3, 30, stretch=(1, 1, 0.3))
    bark = material("bark", "#33261e", "#5a463a", 14, 0.95, 0.8, 40)
    maple = material("maple", "#a3180f", "#e2551d", rough=0.5, translucent=0.5, per_island=True)
    green = material("leaf", "#2f5a1e", "#76983a", rough=0.5, translucent=0.4, per_island=True)
    stalk = material("stalk", "#5d7d32", "#8aa04c", 3, 0.4)
    twig = material("twig", "#24301a")
    paper = material("paper", "#ffb055", emission=2.2)

    plane(GROUND, moss)
    # Raked lines run past the stones.
    lines, faces = [], []
    ys = np.linspace(NEAR, SIDE, 420)
    rows = np.linspace(-5.4, FRONT, 420)
    for x in rows:
        for y in ys:
            r = min(math.hypot(x + 3.75, y - 3.35), math.hypot(x + 4.6, y - 0.4))
            phase = r if r < 0.85 else x
            lines.append((x, y, GROUND + 0.012 + 0.017 * math.sin(phase * 2 * math.pi / 0.085)))
    n = len(ys)
    faces = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(len(rows) - 1) for j in range(n - 1)]
    mesh_of(lines, faces, gravel, smooth=True)
    rocks([(-3.75, 3.35, GROUND + 0.1, 0.33, 0.95), (-3.42, 3.62, GROUND + 0.05, 0.19, 0.7), (-4.6, 0.4, GROUND + 0.08, 0.26, 0.8)], stone)

    outside = water((-5.5, 3.0), (0.95, 1.25), GROUND + 0.035, "pond", stones=stone)
    # Moss beds with a soft edge
    bed = lambda x, y: (x < -5.35 + 0.35 * np.sin(y * 1.3)) & outside(x, y) | (np.hypot(x + 4.35, (y - 1.95)) < 0.55 + 0.08 * np.sin(5 * np.arctan2(y - 1.95, x + 4.35)))
    p = scatter(420000, x=(BACK, -3.6), keep=bed)
    blades(p, 0.035, moss, 0.007, 0.5)
    g = np.stack(np.meshgrid(np.linspace(BACK, -3.6, 220), np.linspace(NEAR, SIDE, 560), indexing="ij"), -1).reshape(-1, 2)
    keep = bed(g[:, 0], g[:, 1])
    s = 0.0115
    quad = np.array([(-s, -s), (s, -s), (s, s), (-s, s)])
    v = np.concatenate([(g[keep][:, None] + quad).reshape(-1, 2), np.full((keep.sum() * 4, 1), GROUND + 0.026)], 1)
    mesh_of(v, np.arange(len(v)).reshape(-1, 4), moss)
    # Stepping stones
    for i, (x, y) in enumerate([(-3.3, 0.2), (-3.42, 0.95), (-3.3, 1.7), (-3.3, 2.32), (-4.35, 2.95), (-4.45, 3.8), (-4.6, 4.7), (-5.0, 5.5)]):
        o = lathe([(0.001, 0), (0.235, 0), (0.25, 0.02), (0.24, 0.05), (0.001, 0.056)], (x, y, GROUND + 0.008), slab, 28)
        o.scale = (rng.uniform(0.9, 1.15), rng.uniform(0.75, 1), 1)
        o.rotation_euler.z = i

    # Stone lantern. Tall things stand on the line y = x + 6.3, where the window shows them without distortion.
    at = (-3.75, 2.55)
    lathe([(0.001, 0), (0.2, 0), (0.2, 0.07), (0.13, 0.1), (0.075, 0.14), (0.07, 0.5), (0.12, 0.55), (0.19, 0.6), (0.19, 0.66), (0.001, 0.66)], (*at, GROUND), stone, 6, True, False)
    for i in range(6):
        a = i * math.pi / 3
        box((0.035, 0.035, 0.2), (at[0] + math.cos(a) * 0.13, at[1] + math.sin(a) * 0.13, GROUND + 0.76), stone, a, True)
    lathe([(0.001, 0), (0.1, 0), (0.1, 0.19), (0.001, 0.19)], (*at, GROUND + 0.665), paper, 6, True, False)
    lathe([(0.001, 0), (0.29, -0.015), (0.3, 0.03), (0.15, 0.13), (0.05, 0.19), (0.06, 0.24), (0.035, 0.3), (0.001, 0.31)], (*at, GROUND + 0.86), stone, 6, True, False)
    light("POINT", (at[0], at[1], GROUND + 0.76), 14, (1, 0.6, 0.25), 0.1)
    # A lamp in the moss lights the maple from below.
    light("POINT", (-3.95, 1.7, GROUND + 0.12), 13, (1, 0.7, 0.42), 0.08)
    light("POINT", (-4.75, 1.6, GROUND + 0.12), 9, (1, 0.7, 0.42), 0.08)
    # Low path lights
    for x, y in [(-5.15, 1.15), (-3.95, 4.3), (-3.2, 3.1)]:
        front = abs(y - x - 6.3) < 0.1
        box((0.1, 0.1, 0.24), (x, y, GROUND + 0.12), cedar, front=front)
        box((0.085, 0.085, 0.12), (x, y, GROUND + 0.3), paper, front=front)
        box((0.13, 0.13, 0.02), (x, y, GROUND + 0.37), cedar, front=front)
        light("POINT", (x + 0.12, y - 0.12, GROUND + 0.3), 3.5, (1, 0.62, 0.3), 0.06)

    # Bamboo spout over the pond
    tubes([((-4.78, 1.52, GROUND), (-4.78, 1.52, 0.42), 0.035, 0.035), ((-4.7, 1.42, 0.42), (-5.02, 2.02, 0.27), 0.024, 0.024)], reed, 14, True)

    # Woven bamboo fence with a timber frame
    for i in range(150):
        box((0.03, 0.055, 1.75), (BACK, NEAR + i * 0.0668, GROUND + 0.875), reed, bevel=0.012)
    for i in range(80):
        box((0.055, 0.03, 1.75), (BACK + i * 0.0668, SIDE, GROUND + 0.875), reed, bevel=0.012)
    for h in (0.35, 0.95, 1.55):
        box((0.05, SIDE - NEAR, 0.06), (BACK + 0.03, (SIDE + NEAR) / 2, GROUND + h), cedar)
        box((5.4, 0.05, 0.06), (BACK + 2.7, SIDE - 0.03, GROUND + h), cedar)
    box((0.2, SIDE - NEAR + 0.2, 0.05), (BACK, (SIDE + NEAR) / 2, GROUND + 1.79), cedar)
    box((5.6, 0.2, 0.05), (BACK + 2.75, SIDE, GROUND + 1.79), cedar)

    for c, r in [((-6.6, 4.9, 0.12), (0.5, 0.55, 0.36)), ((-6.75, 1.3, 0.08), (0.42, 0.6, 0.32)), ((-6.0, 5.95, 0.05), (0.6, 0.4, 0.3)), ((-6.6, -0.4, 0.1), (0.45, 0.6, 0.34))]:
        shrub(c, r, 16000, green, twig)
    for x, y in [(-6.35, 3.75), (-4.55, 5.55), (-5.75, 0.6), (-3.95, 5.9)]:
        blades(np.array([x, y, GROUND]) + rng.normal(size=(420, 3)) * [0.045, 0.045, 0], 0.42, green, 0.011, 0.9)
    bamboo([(rng.uniform(BACK - 1.3, BACK - 0.2), rng.uniform(NEAR, SIDE + 1)) for _ in range(85)] + [(rng.uniform(BACK, -4), rng.uniform(SIDE + 0.2, SIDE + 1.2)) for _ in range(35)], 4.2, stalk, green)
    # Fallen leaves
    fallen = scatter(420, x=(-5.6, -3.2), y=(0.3, 4.2), z=GROUND + 0.035)
    leaves(fallen, 0.05, maple, up=0.95, slim=0.8, droop=0)

    tree((-4.35, 1.95, GROUND), 2.5, 0.75, bark, maple, 26000, 0.062, 0.062, (0.12, 0.25), 0.27, True, 0.7, seed=4)


def western():
    lawn = material("lawn", "#3f6a1c", "#86a63c", rough=0.6, translucent=0.35, per_island=True)
    soil = material("soil", "#33261a", "#574030", 14, 1.0, 0.8, 50)
    under = material("under", "#2f4a18", "#48661f", 8, 1.0)
    deck = material("deck", "#8a5f3b", "#b98a5b", 3, 0.6, 0.25, 26, stretch=(8, 0.7, 8))
    cedar = material("fence", "#98694a", "#c39468", 3, 0.7, 0.3, 24, stretch=(7, 7, 0.6))
    white = material("white", "#efeae0", rough=0.5)
    flag = material("flag", "#857a6c", "#b3a793", 4, 0.9, 0.5, 26)
    stone = material("stone", "#6e675e", "#a79d8f", 6, 0.9, 0.7, 26)
    bark = material("bark", "#3b2e25", "#6b5748", 12, 0.95, 0.9, 34)
    green = material("leaf", "#35611d", "#85a63c", rough=0.45, translucent=0.45, per_island=True)
    dark = material("darkleaf", "#24471c", "#4f7a30", rough=0.45, translucent=0.35, per_island=True)
    twig = material("twig", "#22301a")
    lavender = material("lavender", "#6a4fa8", "#a98ad6", rough=0.7, translucent=0.3, per_island=True)
    pink = material("pink", "#d8668f", "#f6bcd0", rough=0.6, translucent=0.4, per_island=True)
    cream = material("creamflower", "#f3dfae", "#fffaf0", rough=0.6, translucent=0.4, per_island=True)
    cushion = material("cushion", "#c7552f", "#d96d43", 30, 0.95)
    iron = material("iron", "#201d1b", rough=0.4, metallic=0.7)
    ember = material("ember", "#ff5a12", emission=2.6)
    bulb = material("bulb", "#ffd08a", emission=26)

    plane(GROUND - 0.01, under)
    path = [(-4.05, 3.1), (-4.5, 3.6), (-4.75, 4.2), (-4.9, 4.85), (-5.2, 5.5)]
    pit = (-5.35, 2.75)

    def grassy(x, y):
        ok = (x < -3.72) | (y > 3.42)
        ok &= np.hypot(x - pit[0], y - pit[1]) > 0.98
        ok &= x > -6.55 + 0.14 * np.sin(y * 2.2)
        ok &= y < 5.95
        for px, py in path:
            ok &= np.hypot((x - px) / 0.27, (y - py) / 0.23) > 1
        return ok

    blades(scatter(620000, keep=grassy), 0.062, lawn, 0.0065, 0.55)
    soil_y = np.linspace(NEAR, SIDE, 80)
    edge = -6.55 + 0.14 * np.sin(soil_y * 2.2)
    mesh_of([p for x, y in zip(edge, soil_y) for p in ((BACK, y, GROUND + 0.012), (x, y, GROUND + 0.012))], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(79)], soil)
    box((4.4, 0.6, 0.03), (-5.0, 6.22, GROUND), soil)
    for i, (x, y) in enumerate(path):
        o = lathe([(0.001, 0), (0.25, 0), (0.262, 0.015), (0.25, 0.035), (0.001, 0.04)], (x, y, GROUND - 0.005), flag, 9, smooth=False)
        o.rotation_euler.z = i * 1.3
        o.scale.y = 0.85

    # Deck by the window
    for i in range(5):
        box((0.142, 6.9, 0.03), (FRONT - 0.03 - i * 0.15, -0.03, GROUND + 0.07), deck)
    box((0.03, 6.9, 0.09), (-3.71, -0.03, GROUND + 0.03), deck)
    for x, y, m in [(-3.42, 2.88, pink), (-3.12, 3.18, cream)]:
        pot = lathe([(0.001, 0), (0.1, 0), (0.15, 0.24), (0.165, 0.24), (0.165, 0.27), (0.13, 0.27), (0.13, 0.22), (0.001, 0.22)], (x, y, GROUND + 0.085), material("pot", "#a8562f", "#c97a4e", 8, 0.85, 0.2), front=True)
        shrub((x, y, 0.4), (0.21, 0.21, 0.19), 5000, green, twig, 0.045, True)
        leaves(blob((x, y, 0.42), (0.23, 0.23, 0.2), 1500, 0.9), 0.045, m, True, up=0.6, slim=0.8, droop=0)

    # Fire pit with two chairs
    for ring, h in ((0, 0.06), (1, 0.17), (2, 0.28)):
        for i in range(16):
            a = (i + ring * 0.5) / 16 * 2 * math.pi
            box((0.15, 0.165, 0.1), (pit[0] + math.cos(a) * 0.45, pit[1] + math.sin(a) * 0.45, GROUND + h), stone, a, bevel=0.018)
    lathe([(0.001, 0), (0.95, 0), (0.95, 0.02), (0.001, 0.02)], (*pit, GROUND - 0.004), flag, 40)
    lathe([(0.001, 0), (0.39, 0)], (*pit, GROUND + 0.2), iron, 30)
    for a in (0.3, 1.4, 2.5):
        d = np.array([math.cos(a), math.sin(a), 0]) * 0.27
        c = np.array([pit[0], pit[1], GROUND + 0.27])
        tubes([(c - d, c + d + [0, 0, 0.05], 0.045, 0.04)], bark, 12)
    flames = [(pit[0] + rng.normal() * 0.09, pit[1] + rng.normal() * 0.09, GROUND + 0.27) for _ in range(26)]
    fire = blades(np.array(flames), 0.34, ember, 0.075, 0.35)
    night_only.append(fire)
    light("POINT", (pit[0], pit[1], 0.42), 46, (1, 0.42, 0.13), 0.14)

    def chair(x, y, turn):
        start = len(bpy.data.objects)
        made = []
        for i in range(5):
            made.append(box((0.5, 0.088, 0.02), (0.02, -0.2 + i * 0.1, 0.32), white))
            back = box((0.02, 0.088, 0.78 - abs(i - 2) * 0.07), (-0.33, -0.2 + i * 0.1, 0.63), white)
            back.rotation_euler.y = -0.32
            made.append(back)
        for s in (-1, 1):
            made.append(box((0.62, 0.11, 0.022), (-0.02, s * 0.32, 0.54), white))
            made.append(box((0.05, 0.05, 0.54), (0.24, s * 0.29, 0.27), white))
            made.append(box((0.05, 0.05, 0.54), (-0.26, s * 0.29, 0.27), white))
        c = box((0.12, 0.38, 0.34), (-0.2, 0, 0.51), cushion, bevel=0.05)
        c.rotation_euler.y = -0.32
        made.append(c)
        place = Matrix.Translation((x, y, GROUND)) @ Matrix.Rotation(turn, 4, "Z")
        bpy.context.view_layer.update()
        for o in made:
            o.matrix_world = place @ o.matrix_world

    chair(-6.15, 3.55, -0.75)
    chair(-5.0, 4.0, -1.9)

    fence(cedar, 1.7, 0.135, 0.008)
    box((0.12, SIDE - NEAR, 0.035), (BACK, (SIDE + NEAR) / 2, GROUND + 1.72), cedar)
    box((5.4, 0.12, 0.035), (BACK + 2.7, SIDE, GROUND + 1.72), cedar)

    # Flower beds
    for y in np.arange(-2.6, 6, 0.42):
        x = -6.86 + rng.normal() * 0.06
        kind = rng.integers(0, 3)
        if kind == 0:
            stems = np.array([x, y, GROUND]) + rng.normal(size=(260, 3)) * [0.07, 0.09, 0]
            blades(stems, 0.42, dark, 0.006, 0.5)
            tops = stems + np.stack([rng.normal(size=260) * 0.07, rng.normal(size=260) * 0.07, rng.uniform(0.3, 0.52, 260)], 1)
            leaves(np.repeat(tops, 9, 0) + rng.normal(size=(2340, 3)) * [0.008, 0.008, 0.035], 0.022, lavender, slim=0.8)
        else:
            shrub((x, y, 0.12), (0.24, 0.25, 0.26), 6500, green if kind == 1 else dark, twig, 0.05)
            for _ in range(13):
                a, b = rng.uniform(-1.4, 1.4), rng.uniform(0.15, 1.3)
                c = np.array([x, y, 0.14]) + np.array([math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)]) * 0.27
                leaves(blob(c, (0.055,) * 3, 130, 0.9), 0.03, pink if kind == 1 else cream, up=0.5, slim=0.9, droop=0)
    for x in np.arange(-6.4, -3.2, 0.55):
        shrub((x, 6.2, 0.1), (0.27, 0.2, 0.28), 6000, dark, twig, 0.045)
        leaves(blob((x, 6.15, 0.13), (0.27, 0.22, 0.28), 420, 0.95), 0.04, [pink, cream, lavender][int(x * 7) % 3], slim=0.9, droop=0)

    # String lights
    wires, spots = [], []
    for p, q in [((BACK, -0.6, 2.35), (-4.3, 2.0, 2.3)), ((BACK, 6.3, 2.35), (-4.3, 2.0, 2.3)), ((BACK, 2.9, 2.4), (-3.4, 6.4, 2.3))]:
        p, q = np.array(p), np.array(q)
        t = np.linspace(0, 1, 25)
        pts = p + (q - p) * t[:, None] - np.array([0, 0, 1]) * (np.sin(np.pi * t) * 0.32)[:, None]
        wires += [(pts[i], pts[i + 1], 0.005, 0.005) for i in range(24)]
        spots += list(pts[1:-1:2])
    tubes(wires, iron, 5)
    for s in spots:
        lathe([(0.001, 0), (0.022, 0.012), (0.03, 0.035), (0.016, 0.065), (0.001, 0.07)], s - np.array([0, 0, 0.075]), bulb, 14)
    for s in spots[::3]:
        light("POINT", s - np.array([0, 0, 0.14]), 5, (1, 0.72, 0.4), 0.05)
    for y in (-0.6, 2.9, 6.3):
        box((0.07, 0.07, 2.5), (BACK + 0.03, y, GROUND + 1.25), cedar)

    for i, (x, y, h) in enumerate([(-8.6, 1.0, 4.4), (-8.9, 4.2, 5.0), (-8.4, 7.4, 4.4), (-5.6, 8.2, 4.6), (-8.8, -2.2, 4.6)]):
        tree((x, y, GROUND), h, 0.8, bark, [green, dark][i % 2], 26000, 0.13, 0.12, (0, 0), 0.25, seed=20 + i, slim=0.6)

    tree((-4.3, 2.0, GROUND), 3.1, 0.7, bark, green, 26000, 0.085, 0.1, (-0.05, 0.12), 0.3, True, 0.6, seed=8)


def mediterranean():
    tile = material("terracotta", "#a4552f", "#d08a58", rough=0.75, bump=0.25, bump_scale=30, per_island=True)
    grout = material("grout", "#8f7a5f", "#b5a083", 40, 1.0, 0.4, 90)
    stone = material("honey", "#a5804f", "#d9ba88", rough=0.95, bump=0.8, bump_scale=22, per_island=True)
    pale = material("pale", "#b7a588", "#dccfb4", 7, 0.85, 0.5, 26)
    clay = material("clay", "#a34f2b", "#c77748", 8, 0.8, 0.25)
    iron = material("iron", "#1d2326", rough=0.4, metallic=0.6)
    teal = material("teal", "#2f7476", "#4b9896", 5, 0.45)
    bark = material("bark", "#4c3b2e", "#7d6651", 14, 0.95, 0.8, 40)
    citrus = material("citrus", "#2c6324", "#79a838", rough=0.35, translucent=0.4, per_island=True)
    lemon = material("lemon", "#f0b818", "#ffdc4a", 14, 0.4, 0.2, 60)
    cypress = material("cypress", "#1c3b1f", "#40652f", rough=0.6, translucent=0.2, per_island=True)
    olive = material("olive", "#5a6f45", "#a3b184", rough=0.5, translucent=0.35, per_island=True)
    lavender = material("lavender", "#5f479f", "#a78bd8", rough=0.7, translucent=0.3, per_island=True)
    stems = material("stems", "#5d7a4a", "#96a878", rough=0.7, translucent=0.3, per_island=True)
    magenta = material("bougainvillea", "#b8156b", "#f0509d", rough=0.5, translucent=0.5, per_island=True)
    red = material("geranium", "#c22a24", "#f2674a", rough=0.6, translucent=0.4, per_island=True)
    green = material("leaf", "#2f5f28", "#6f9a3a", rough=0.5, translucent=0.4, per_island=True)
    twig = material("twig", "#24301a")
    glow = material("lamp", "#ffb257", emission=2.4)
    cushion = material("cushion", "#e8d9b8", "#f6ecd4", 30, 0.95)

    plane(GROUND - 0.03, grout)
    # Terracotta floor, laid on the diagonal
    size = 0.27
    turn = math.pi / 4
    verts, faces = [], []
    for i in range(-46, 46):
        for j in range(-46, 46):
            x = -5 + (i * math.cos(turn) - j * math.sin(turn)) * size
            y = 1.6 + (i * math.sin(turn) + j * math.cos(turn)) * size
            if not (-6.35 < x < FRONT + 0.12 and NEAR < y < 6.2):
                continue
            z = GROUND + rng.normal() * 0.0015
            k = len(verts)
            for h, r in ((z - 0.03, 0.5), (z - 0.004, 0.482), (z, 0.468)):
                for q in range(4):
                    a = turn + math.pi / 4 + q * math.pi / 2
                    verts.append((x + math.cos(a) * size * r * 1.414, y + math.sin(a) * size * r * 1.414, h))
            for ring in (0, 4):
                faces += [(k + ring + q, k + ring + (q + 1) % 4, k + ring + 4 + (q + 1) % 4, k + ring + 4 + q) for q in range(4)]
            faces.append((k + 8, k + 9, k + 10, k + 11))
    mesh_of(verts, faces, tile)

    # A wall of rough stones along the back and the far side
    for axis in (0, 1):
        z = GROUND
        while z < GROUND + 1.32:
            h = rng.uniform(0.09, 0.17)
            at = (NEAR if axis == 0 else BACK) - rng.random() * 0.2
            stop = SIDE if axis == 0 else FRONT + 1
            while at < stop:
                w = rng.uniform(0.14, 0.4)
                deep = 0.3 + rng.uniform(-0.025, 0.03)
                c = at + w / 2
                if axis == 0:
                    box((deep, w - 0.012, h - 0.012), (BACK - 0.12, c, z + h / 2), stone, bevel=0.022)
                else:
                    box((w - 0.012, deep, h - 0.012), (c, SIDE + 0.12, z + h / 2), stone, bevel=0.022)
                at += w
            z += h
    box((0.27, SIDE - NEAR, 1.3), (BACK - 0.13, (SIDE + NEAR) / 2, GROUND + 0.64), grout, bevel=0)
    box((5.4, 0.27, 1.3), (BACK + 2.7, SIDE + 0.13, GROUND + 0.64), grout, bevel=0)
    for i in range(26):
        box((0.42, 0.39, 0.055), (BACK - 0.12, NEAR + 0.2 + i * 0.4, GROUND + 1.42), pale, rng.normal() * 0.012, bevel=0.014)
    for i in range(14):
        box((0.39, 0.42, 0.055), (BACK + 0.2 + i * 0.4, SIDE + 0.12, GROUND + 1.42), pale, rng.normal() * 0.012, bevel=0.014)

    # Bougainvillea spilling over the wall
    for y, wide, deep in ((4.6, 0.95, 0.85), (1.5, 0.75, 0.6), (-1.2, 0.8, 0.7)):
        spray = []
        for _ in range(26):
            c = np.array([BACK + 0.1 + rng.random() * 0.12, y + rng.normal() * wide * 0.45, GROUND + 1.52 - abs(rng.normal()) * deep * 0.55])
            spray.append(blob(c, (0.14, 0.2, 0.17), 420, 0.5))
        spray = np.concatenate(spray)
        leaves(spray, 0.05, magenta, up=0.3, slim=0.85, droop=0.1)
        leaves(spray[::3] + rng.normal(size=spray[::3].shape) * 0.03, 0.055, green, slim=0.6)

    # Lavender along the wall
    for y in np.arange(-3, 6.2, 0.36):
        x = -6.72 + rng.normal() * 0.05
        base = np.array([x, y, GROUND - 0.02]) + rng.normal(size=(240, 3)) * [0.08, 0.09, 0]
        blades(base, 0.36, stems, 0.006, 0.6)
        tops = base + np.stack([rng.normal(size=240) * 0.09, rng.normal(size=240) * 0.09, rng.uniform(0.27, 0.47, 240)], 1)
        leaves(np.repeat(tops, 9, 0) + rng.normal(size=(2160, 3)) * [0.008, 0.008, 0.034], 0.022, lavender, slim=0.8)
    box((0.62, SIDE - NEAR, 0.05), (-6.72, (SIDE + NEAR) / 2, GROUND - 0.02), material("soil", "#3a2a1e", "#5d4632", 16, 1.0, 0.8, 50), bevel=0)
    for i in range(24):
        box((0.1, 0.4, 0.1), (-6.38, NEAR + 0.2 + i * 0.415, GROUND + 0.03), pale, rng.normal() * 0.02, bevel=0.015)

    # A two-tier fountain. Tall things stand on the line y = x + 6.3, where the window shows them without distortion.
    at = (-4.95, 1.35)
    lathe([(0.001, 0), (0.62, 0), (0.64, 0.02), (0.62, 0.05), (0.57, 0.08), (0.57, 0.24), (0.62, 0.28), (0.64, 0.32), (0.62, 0.35), (0.55, 0.35), (0.53, 0.31), (0.53, 0.12), (0.001, 0.12)], (*at, GROUND), pale, 8, True, False)
    lathe([(0.14, 0.12), (0.1, 0.2), (0.07, 0.34), (0.085, 0.5), (0.07, 0.58), (0.12, 0.62), (0.3, 0.7), (0.32, 0.73), (0.3, 0.75), (0.1, 0.68), (0.055, 0.7), (0.05, 0.86), (0.08, 0.9), (0.05, 0.96), (0.001, 1.0)], (*at, GROUND), pale, 40, True)
    wet = material("wet", "#3f8d92", rough=0.03, bump=0.25, bump_scale=14)
    for r, z in ((0.535, 0.29), (0.27, 0.725)):
        mesh_of([(at[0], at[1], GROUND + z)] + [(at[0] + math.cos(a) * r, at[1] + math.sin(a) * r, GROUND + z) for a in np.linspace(0, 2 * np.pi, 48, endpoint=False)],
                [(0, i + 1, (i + 1) % 48 + 1) for i in range(48)], wet, True)
    foam = material("foam", "#dcf2f2", rough=0.1, translucent=0.5)
    falls = []
    for a in np.linspace(0, 2 * np.pi, 9, endpoint=False):
        p = [np.array([at[0] + math.cos(a) * (0.31 + 0.1 * k), at[1] + math.sin(a) * (0.31 + 0.1 * k), GROUND + 0.735 - 0.44 * k * k]) for k in np.linspace(0, 1, 7)]
        falls += [(p[i], p[i + 1], 0.0045, 0.006) for i in range(6)]
    tubes(falls, foam, 6, True)

    # Lemon tree in a big clay pot
    pot = (-3.95, 2.35)
    lathe([(0.001, 0), (0.17, 0), (0.185, 0.03), (0.25, 0.3), (0.265, 0.38), (0.295, 0.4), (0.3, 0.46), (0.28, 0.475), (0.25, 0.46), (0.24, 0.4), (0.001, 0.4)], (*pot, GROUND), clay, 40, True)
    tree((*pot, GROUND + 0.38), 2.0, 0.8, bark, citrus, 17000, 0.075, 0.042, (0.03, 0.02), 0.27, True, 0.5, seed=31, droop=0.35)
    fruit = blob((pot[0], pot[1], GROUND + 1.72), (0.62, 0.62, 0.42), 46, 0.75)
    for p in fruit:
        o = lathe([(0.001, -0.052), (0.014, -0.046), (0.033, -0.022), (0.038, 0.0), (0.033, 0.022), (0.014, 0.041), (0.001, 0.045)], p, lemon, 16, True)
        o.rotation_euler = (rng.normal() * 0.4, rng.normal() * 0.4, 0)

    # Geraniums
    for x, y, r, front in ((-3.3, 3.0, 0.15, True), (-6.05, 5.6, 0.2, False), (-6.0, 0.2, 0.2, False), (-3.35, 0.35, 0.17, False)):
        lathe([(0.001, 0), (r * 0.66, 0), (r * 0.95, r * 1.5), (r * 1.06, r * 1.52), (r * 1.08, r * 1.8), (r * 0.9, r * 1.8), (r * 0.86, r * 1.5), (0.001, r * 1.5)], (x, y, GROUND), clay, 32, front)
        shrub((x, y, GROUND + r * 2.2), (r * 1.25, r * 1.25, r), 5200, green, twig, 0.05, front)
        for _ in range(11):
            a, b = rng.uniform(0, 6.28), rng.uniform(0.3, 1.4)
            c = np.array([x, y, GROUND + r * 2.25]) + np.array([math.cos(a) * math.cos(b) * 1.3, math.sin(a) * math.cos(b) * 1.3, math.sin(b) * 1.15]) * r
            leaves(blob(c, (0.042,) * 3, 110, 0.9), 0.026, red, front, up=0.5, slim=0.9, droop=0)

    # Bistro table and two chairs
    def bistro_chair(x, y, turn):
        made = [lathe([(0.001, 0), (0.19, 0), (0.2, 0.01), (0.19, 0.022), (0.001, 0.022)], (0, 0, 0.44), teal, 32),
                lathe([(0.001, 0), (0.17, 0.0), (0.19, 0.02), (0.17, 0.045), (0.001, 0.05)], (0, 0, 0.462), cushion, 32)]
        bars = [((s * 0.14, 0.13, 0.44), (s * 0.18, 0.19, 0), 0.011, 0.01) for s in (-1, 1)] + [((s * 0.15, -0.13, 0.44), (s * 0.18, -0.2, 0), 0.011, 0.01) for s in (-1, 1)]
        arch = [np.array([math.cos(a) * 0.18, -0.17 - 0.05 * math.sin(a), 0.44 + math.sin(a) * 0.44]) for a in np.linspace(0, math.pi, 17)]
        bars += [(arch[i], arch[i + 1], 0.011, 0.011) for i in range(16)]
        inner = [np.array([math.cos(a) * 0.1, -0.17 - 0.04 * math.sin(a), 0.5 + math.sin(a) * 0.28]) for a in np.linspace(0, math.pi, 13)]
        bars += [(inner[i], inner[i + 1], 0.007, 0.007) for i in range(12)]
        made.append(tubes(bars, teal, 8))
        spot = Matrix.Translation((x, y, GROUND)) @ Matrix.Rotation(turn, 4, "Z")
        bpy.context.view_layer.update()
        for o in made:
            o.matrix_world = spot @ o.matrix_world

    table = (-5.55, 3.75)
    lathe([(0.001, 0), (0.36, 0), (0.37, 0.012), (0.36, 0.026), (0.001, 0.026)], (*table, GROUND + 0.7), teal, 48)
    tubes([((table[0], table[1], GROUND + 0.02), (table[0], table[1], GROUND + 0.7), 0.02, 0.02)] + [((table[0], table[1], GROUND + 0.12), (table[0] + math.cos(a) * 0.26, table[1] + math.sin(a) * 0.26, GROUND), 0.014, 0.012) for a in (0.5, 2.6, 4.7)], teal, 10)
    lathe([(0.001, 0), (0.05, 0), (0.075, 0.03), (0.07, 0.1), (0.035, 0.14), (0.04, 0.17), (0.001, 0.16)], (table[0] - 0.08, table[1] + 0.05, GROUND + 0.727), pale, 24)
    leaves(blob((table[0] - 0.08, table[1] + 0.05, GROUND + 1.0), (0.11, 0.11, 0.09), 700, 0.4), 0.035, lavender, slim=0.7)
    for i in range(3):
        lathe([(0.001, -0.045), (0.03, -0.02), (0.036, 0.0), (0.03, 0.02), (0.001, 0.042)], (table[0] + 0.12 + 0.06 * (i % 2), table[1] - 0.1 + i * 0.05, GROUND + 0.755), lemon, 16)
    bistro_chair(-5.0, 4.2, math.radians(128))
    bistro_chair(-5.85, 3.15, math.radians(-28))

    # Lamps: on the wall, and candles in glass on the floor
    for y in (0.2, 3.1, 5.9):
        box((0.12, 0.12, 0.2), (BACK + 0.2, y, GROUND + 1.08), glow)
        for z in (0.96, 1.2):
            box((0.16, 0.16, 0.022), (BACK + 0.2, y, GROUND + z), iron)
        light("POINT", (BACK + 0.4, y - 0.1, GROUND + 1.05), 13, (1, 0.66, 0.34), 0.1)
    for x, y in ((-4.35, 2.95), (-4.25, 0.95), (-3.45, 1.75), (-5.0, 3.05)):
        lathe([(0.001, 0), (0.045, 0), (0.05, 0.1), (0.045, 0.1), (0.04, 0.01)], (x, y, GROUND), pale, 20)
        lathe([(0.001, 0), (0.03, 0), (0.03, 0.09), (0.001, 0.1)], (x, y, GROUND + 0.012), glow, 16)
        light("POINT", (x, y, GROUND + 0.2), 2.6, (1, 0.6, 0.28), 0.05)
    light("POINT", (pot[0] + 0.42, pot[1] - 0.42, GROUND + 0.15), 11, (1, 0.72, 0.42), 0.08)
    light("POINT", (at[0] + 0.62, at[1] - 0.62, GROUND + 0.12), 6, (0.75, 0.9, 1), 0.08)

    # Cypresses and olives behind the wall
    for i, y in enumerate((-2.4, -0.4, 2.6, 5.4, 7.6)):
        h = rng.uniform(3.6, 4.6)
        c = (-8.3 - 0.25 * (i % 2), y, GROUND + h / 2)
        p = blob(c, (0.42, 0.42, h / 2), 21000, 0.72)
        squeeze = 1 - 0.62 * np.clip((p[:, 2] - GROUND) / h - 0.25, 0, 1)
        p[:, 0] = c[0] + (p[:, 0] - c[0]) * squeeze
        p[:, 1] = c[1] + (p[:, 1] - c[1]) * squeeze
        leaves(p, 0.075, cypress, slim=0.3, droop=-0.9, up=0.1)
        lathe([(0.001, -h * 0.48), (0.3, -h * 0.3), (0.26, 0.0), (0.001, h * 0.45)], c, twig, 14)
    for i, (x, y, h) in enumerate([(-9.4, 1.2, 3.4), (-9.6, 4.2, 3.6), (-5.2, 8.0, 3.4), (-9.4, 7.0, 3.6)]):
        tree((x, y, GROUND), h, 0.85, bark, olive, 24000, 0.09, 0.12, (0.1, 0), 0.24, seed=60 + i, slim=0.3)
    fallen = scatter(70, x=(-4.9, -3.1), y=(1.2, 3.6), z=GROUND + 0.006)
    leaves(fallen, 0.045, citrus, up=0.97, slim=0.5, droop=0)


# ---------- rendering ----------

def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    front_layer.clear()
    night_only.clear()
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type == kind
            s.cycles.device = "GPU"
            break
        except TypeError:
            continue
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 10
    s.cycles.transparent_max_bounces = 8
    s.cycles.sample_clamp_indirect = 6
    s.render.resolution_x = WIDTH
    s.render.resolution_y = WIDTH // 2
    s.render.use_persistent_data = True
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    s.collection.objects.link(cam)
    cam.location = CAMERA
    cam.rotation_euler = (TARGET - CAMERA).to_track_quat("-Z", "Y").to_euler()
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.angle = math.radians(FOV)
    s.camera = cam
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    s.world = w
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(-60)
    # The sky lights the garden, but the camera sees a clean blue.
    path = w.node_tree.nodes.new("ShaderNodeLightPath")
    blue = w.node_tree.nodes.new("ShaderNodeBackground")
    blue.name = "Visible"
    mix = w.node_tree.nodes.new("ShaderNodeMixShader")
    links = w.node_tree.links
    links.new(sky.outputs[0], w.node_tree.nodes["Background"].inputs[0])
    links.new(path.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(w.node_tree.nodes["Background"].outputs[0], mix.inputs[1])
    links.new(blue.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], w.node_tree.nodes["World Output"].inputs[0])
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.angle = math.radians(1.2)
    sun.rotation_euler = Vector((5, -3, 6.5)).to_track_quat("Z", "Y").to_euler()
    s.collection.objects.link(sun)
    return s, w, sky, sun


def render(name):
    s, w, sky, sun = setup()
    globals()[name]()
    background = w.node_tree.nodes["Background"]
    everything = [o for o in s.objects if o.type == "MESH"]
    for time in TIMES:
        night = time == "night"
        sun.data.energy = 0.5 if night else 4.4
        sun.data.color = (0.55, 0.68, 1) if night else (1, 0.84, 0.64)
        background.inputs[1].default_value = 1.0 if night else 0.2
        for link in list(background.inputs[0].links):
            w.node_tree.links.remove(link)
        if night:
            background.inputs[0].default_value = (0.016, 0.022, 0.055, 1)
        else:
            w.node_tree.links.new(sky.outputs[0], background.inputs[0])
        w.node_tree.nodes["Visible"].inputs[0].default_value = (0.012, 0.018, 0.05, 1) if night else (0.42, 0.66, 0.92, 1)
        s.view_settings.exposure = 0.55 if night else 0
        for m in bpy.data.materials:
            if "glow" in m:
                m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = m["glow"] if night else 0.15
        for o in night_only:
            o.hide_render = not night
        # The tree is drawn alone, but still shades the yard and is lit by it.
        for part in ("yard", "tree"):
            s.render.film_transparent = part == "tree"
            for o in everything:
                o.visible_camera = (o in front_layer) == (part == "tree")
            s.render.filepath = os.path.join(OUT, f"{name}-{part}-{time}.png")
            bpy.ops.render.render(write_still=True)


for scene_name in SCENES:
    render(scene_name)
