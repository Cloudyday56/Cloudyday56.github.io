"""
Builds the gardens outside the studio window as real 3D models. Run with Blender 5.3:

    blender -b -P art/gardens.py -- <output folder> <garden> [quality 0-1] [look]

Then pack the result for the site with art/pack-gardens.mjs. Everything is modelled here, so
nothing is downloaded. The room's coordinates are used in metres, with Blender's z up: (x, -z, y).

A garden has three kinds of parts:
- hard: one mesh for everything solid, with a colour picture and the light of day and night
- cards: small pictures of twigs and flowers on flat pieces, each with its own light
- grass: only the spots where tufts grow; the site draws the blades itself
All light is worked out here, so the site only has to look it up. "look" also renders a
reference picture from the room's usual viewpoint.
"""
import json
import math
import os
import sys
import time as clock

import bpy
import numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.join(args[0], args[1])
GARDEN = args[1]
QUALITY = float(args[2]) if len(args) > 2 else 1.0
LOOK = "look" in args
os.makedirs(OUT, exist_ok=True)

GROUND = -0.1
FRONT = -2.94  # outer face of the room's wall
NEAR = -1.7
WINDOW = {"x": -2.93, "y": (-0.7, 2.2), "z": (0.1, 2.34)}

rng = np.random.default_rng(5)
UP = np.array([0.0, 0, 1])
# From the garden towards the usual viewpoint
VIEWER = np.array([0.72, -0.6, 0.36])


def unit(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def srgb(c):
    c = np.array([int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


# ---------- materials ----------

def material(name, c1, c2, scale=6.0, bump=0.0, bump_scale=None, stretch=(1, 1, 1), vary=0.12, emit=None, round_edge=0.006):
    """Two mixed colours. Every piece gets its own brightness, and grain follows its longest side."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt, n = m.node_tree, m.node_tree.nodes
    link = nt.links.new
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.85
    b.inputs["Specular IOR Level"].default_value = 0.15
    grain = n.new("ShaderNodeAttribute")
    grain.attribute_name = "grain"
    mapping = n.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = stretch
    link(grain.outputs["Vector"], mapping.inputs["Vector"])
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 9
    noise.inputs["Roughness"].default_value = 0.65
    link(mapping.outputs["Vector"], noise.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.34
    ramp.color_ramp.elements[1].position = 0.66
    ramp.color_ramp.elements[0].color = (*srgb(c1), 1)
    ramp.color_ramp.elements[1].color = (*srgb(c2), 1)
    link(noise.outputs["Fac"], ramp.inputs["Fac"])
    geo = n.new("ShaderNodeAttribute")
    geo.attribute_name = "own"
    bright = n.new("ShaderNodeMapRange")
    bright.inputs["To Min"].default_value = 1 - vary
    bright.inputs["To Max"].default_value = 1 + vary
    link(geo.outputs["Fac"], bright.inputs["Value"])
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    link(ramp.outputs["Color"], mul.inputs[0])
    link(bright.outputs["Result"], mul.inputs["Scale"])
    link(mul.outputs[0], b.inputs["Base Color"])
    normal = None
    if round_edge:
        bevel = n.new("ShaderNodeBevel")
        bevel.samples = 6
        bevel.inputs["Radius"].default_value = round_edge
        normal = bevel.outputs["Normal"]
    if bump:
        rough = n.new("ShaderNodeTexNoise")
        rough.inputs["Scale"].default_value = bump_scale or scale * 4
        rough.inputs["Detail"].default_value = 8
        link(mapping.outputs["Vector"], rough.inputs["Vector"])
        node = n.new("ShaderNodeBump")
        node.inputs["Strength"].default_value = bump
        node.inputs["Distance"].default_value = 0.02
        link(rough.outputs["Fac"], node.inputs["Height"])
        if normal:
            link(normal, node.inputs["Normal"])
        normal = node.outputs["Normal"]
    if normal:
        link(normal, b.inputs["Normal"])
    if emit:
        color, strength = emit
        b.inputs["Emission Color"].default_value = (*srgb(color), 1)
        b.inputs["Emission Strength"].default_value = 0
        m["glow"] = strength
    return m


# ---------- solid shapes ----------

hard = []  # pieces: vertices, faces, grain, material, smooth, share of the picture
glows = []  # x, y, z, radius: soft points of light at night
night_lights = []
spots = {}


def piece(v, f, mat, at=None, smooth=False, share=1.0, grain=None, own=None):
    v = np.asarray(v, float)
    if grain is None:
        size = np.ptp(v, 0)
        order = np.argsort(-size, kind="stable")
        grain = v[:, order]
    grain = grain + rng.random(3) * 40
    if at is not None:
        v = v @ np.asarray(at.to_3x3()).T + np.asarray(at.translation)
    hard.append(dict(v=v, f=[tuple(q) for q in f], g=grain, m=mat, s=smooth, k=share, o=rng.random() if own is None else own))


def place(at, turn=0.0, tilt=(0, 0)):
    return Matrix.Translation(Vector(at)) @ Matrix.Rotation(turn, 4, "Z") @ Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y")


def box(size, at, mat, turn=0.0, tilt=(0, 0), chamfer=0.0, share=1.0, taper=1.0, inside=None):
    """A box around its centre. A chamfer cuts all edges, for stones and cushions."""
    h = np.array(size, float) / 2
    m = place(at, turn, tilt)
    if inside:
        m = inside @ m
    if not chamfer:
        v = np.array([(a, b, c) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]) * h
        v[v[:, 2] > 0, :2] *= taper
        piece(v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], mat, m, share=share)
        return
    # A ball squeezed into the box
    v, f = sphere(8, 12)
    p = 2 / chamfer
    v = np.sign(v) * np.abs(v) ** (1 / p * 2)
    v = v / np.max(np.abs(v), 0) * h * (1 + rng.normal(size=(len(v), 1)) * 0.015)
    piece(v, f, mat, m, True, share)


def sphere(rings, sides):
    v = [(math.sin(math.pi * i / rings) * math.cos(2 * math.pi * j / sides), math.sin(math.pi * i / rings) * math.sin(2 * math.pi * j / sides), math.cos(math.pi * i / rings))
         for i in range(rings + 1) for j in range(sides)]
    f = [(i * sides + j, (i + 1) * sides + j, (i + 1) * sides + (j + 1) % sides, i * sides + (j + 1) % sides) for i in range(rings) for j in range(sides)]
    return np.array(v), f


def blob(center, radii, mat, share=0.15, bumpy=0.1, rings=7, sides=11):
    v, f = sphere(rings, sides)
    v = v * (1 + rng.normal(size=(len(v), 1)) * bumpy) * np.asarray(radii)
    piece(v, f, mat, place(center), True, share)


def lathe(profile, at, mat, sides=16, smooth=True, share=1.0, turn=0.0, tilt=(0, 0), squash=(1, 1), inside=None):
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    v = [(r * np.cos(t) * squash[0], r * np.sin(t) * squash[1], z) for r, z in profile for t in a]
    f = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j)
         for i in range(len(profile) - 1) for j in range(sides)]
    m = place(at, turn, tilt)
    piece(v, f, mat, inside @ m if inside else m, smooth, share)


def tube(points, radii, mat, sides=7, share=0.6):
    """A pipe along a line of points."""
    p = np.asarray(points, float)
    r = np.broadcast_to(radii, len(p))
    d = unit(np.gradient(p, axis=0))
    u = unit(np.cross(d[0], UP if abs(d[0][2]) < 0.9 else [1.0, 0, 0]))
    ring = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    v, g = [], []
    run = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    for i in range(len(p)):
        u = unit(u - d[i] * (u @ d[i]))
        w = np.cross(d[i], u)
        v += [p[i] + r[i] * (np.cos(t) * u + np.sin(t) * w) for t in ring]
        g += [(run[i], r[i] * np.cos(t), r[i] * np.sin(t)) for t in ring]
    f = [(i * sides + j, i * sides + (j + 1) % sides, (i + 1) * sides + (j + 1) % sides, (i + 1) * sides + j) for i in range(len(p) - 1) for j in range(sides)]
    piece(v, f, mat, None, True, share, np.array(g))


def surface(xs, ys, height, mat, share=0.4, keep=None):
    """Ground over a grid, following a height for every x and y."""
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    v = np.stack([X, Y, height(X, Y)], -1).reshape(-1, 3)
    n = len(ys)
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(len(xs) - 1) for j in range(n - 1)
         if keep is None or keep((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)]
    piece(v, f, mat, None, True, share, v.copy())


def light(at, watts, color, size=0.05):
    data = bpy.data.lights.new("l", "POINT")
    data.energy = watts
    data.color = color
    data.shadow_soft_size = size
    o = bpy.data.objects.new("l", data)
    o.location = at
    night_lights.append(o)


# ---------- twigs and flowers ----------

cards = []  # arrays: place, light normal, frame, size, picture, tint, sway


def card(at, outward, size, cell, tint="#ffffff", vary=0.1, sway=0.5, upright=False, face=1.0, loose=0.7):
    """Flat pieces around the given points. Leaning them to the viewer keeps few of them edge-on."""
    p = np.asarray(at, float).reshape(-1, 3)
    n = len(p)
    out = unit(np.broadcast_to(outward, (n, 3)) + rng.normal(size=(n, 3)) * 0.15)
    if upright:
        normal = unit(np.stack([VIEWER[0] + rng.normal(size=n) * loose, VIEWER[1] + rng.normal(size=n) * loose, np.zeros(n)], 1))
        up = unit(UP + rng.normal(size=(n, 3)) * 0.13 + out * [0.35, 0.35, 0])
    else:
        normal = unit(rng.normal(size=(n, 3)) * loose + out * 0.6 + VIEWER * face)
        up = unit(out + UP * 0.45 + rng.normal(size=(n, 3)) * 0.6)
    right = unit(np.cross(up, normal))
    up = unit(np.cross(normal, right))
    s = np.broadcast_to(size, n) * rng.uniform(0.75, 1.25, n)
    kind = np.asarray(cell)[rng.integers(0, len(cell), n)] if isinstance(cell, (list, tuple)) else np.full(n, cell)
    color = srgb(tint) * (1 + rng.normal(size=(n, 1)) * vary) * (1 + rng.normal(size=(n, 3)) * vary * 0.35)
    cards.append(dict(p=p, o=out, r=right, u=up, n=normal, s=s, c=kind, t=np.clip(color, 0, 1.6), w=np.full(n, sway)))


def shell(center, radii, n, inner=0.6, top=-0.5):
    """Points near the surface of an ellipsoid, with the way out from its centre."""
    d = unit(rng.normal(size=(n * 3, 3)))
    d = d[d[:, 2] > top][:n]
    r = np.asarray(radii)
    return np.asarray(center) + d * r * rng.uniform(inner, 1, (len(d), 1)), unit(d / r)


def leafy(center, radii, n, size, cell, tint="#ffffff", core=None, lumps=1, inner=0.6, top=-0.5, sway=0.5, **more):
    """A bush or part of a crown: loose lumps of twigs, with a dark core so it is never see-through."""
    c, r = np.asarray(center, float), np.asarray(radii, float)
    if lumps == 1:
        parts = [(c, r)]
    else:
        d = unit(rng.normal(size=(lumps, 3)) * [1, 1, 0.7])
        parts = [(c + q * r * 0.5, r * rng.uniform(0.5, 0.68)) for q in d] + [(c, r * 0.72)]
    for at, size_of in parts:
        p, out = shell(at, size_of, max(1, n // len(parts)), inner, top)
        card(p, unit(out + unit(p - c) * 0.7), size, cell, tint, sway=sway, **more)
    if core:
        blob(c, r * 0.6, core)


class Cluster:
    """One small picture: leaves and petals with their own colours, drawn in a square from -0.5 to 0.5."""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def leaf(self, at, along, length, width, color, tilt=None, vein=1.25, point=1.0, bend=0.12, z=None, edge=None):
        along = unit([*along, rng.normal() * 0.25])
        nrm = unit(np.array([0, 0, 1.0]) + rng.normal(size=3) * (0.35 if tilt is None else tilt))
        side = unit(np.cross(along, nrm))
        nrm = np.cross(side, along)
        # Leaves stay inside their own picture
        for k in (0, 1):
            if abs(at[k] + along[k] * length) > 0.49:
                length = max(0.02, (0.49 - abs(at[k])) / abs(along[k]))
        steps = 7
        base = len(self.v)
        start = np.array([at[0], at[1], rng.uniform(-0.05, 0.05) if z is None else z])
        color = np.asarray(color) * (1 + rng.normal() * 0.13)
        for i in range(steps + 1):
            t = i / steps
            w = width / 2 * math.sin(math.pi * min(1, t ** 0.75)) ** 0.8 * (1 - (point - 0.6) * 0.35 * t)
            c = start + along * length * t - nrm * bend * length * t * t
            for s in (-1, 0, 1):
                self.v.append(c + side * w * s + nrm * abs(s) * w * 0.35)
                self.c.append((color * vein if s == 0 else color if edge is None else edge) * (0.82 + 0.3 * t))
        for i in range(steps):
            for s in range(2):
                a = base + i * 3 + s
                self.f.append((a, a + 1, a + 4, a + 3))

    def stem(self, points, r0, r1, color, z=-0.06):
        p = np.asarray(points, float)
        d = unit(np.gradient(p, axis=0))
        base = len(self.v)
        for i, (q, e) in enumerate(zip(p, d)):
            r = r0 + (r1 - r0) * i / (len(p) - 1)
            for s in (-1, 1):
                self.v.append((q[0] - e[1] * r * s, q[1] + e[0] * r * s, z))
                self.c.append(np.asarray(color))
        for i in range(len(p) - 1):
            a = base + i * 2
            self.f.append((a, a + 1, a + 3, a + 2))

    def petals(self, at, radius, count, color, middle, z=0.05, width=0.9, turn=None, heart=0.24):
        a0 = rng.random() * 6 if turn is None else turn
        for i in range(count):
            a = a0 + i / count * 2 * math.pi
            self.leaf(at, (math.cos(a), math.sin(a)), radius, radius * width, color, 0.25, 1.05, 0.6, 0.05, z)
        if middle is not None:
            base = len(self.v)
            r = radius * heart
            for i in range(8):
                self.v.append((at[0] + math.cos(i * math.pi / 4) * r, at[1] + math.sin(i * math.pi / 4) * r, z + 0.04))
                self.c.append(np.asarray(middle))
            self.f.append(tuple(range(base, base + 8)))


def curve(p0, p1, bow=0.0, n=8):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    return p0 + d * t + np.array([-d[1], d[0]]) * np.sin(np.pi * t) * bow


def twig(length, width, greens, wood="#6b5236", branches=6, per=5, spread=0.95, point=1.0):
    """A leafy branch end, growing up from the bottom of the picture."""
    c = Cluster()
    greens = [srgb(g) for g in greens]
    pick = lambda: greens[rng.integers(len(greens))] * rng.uniform(0.85, 1.15)
    main = curve((rng.normal() * 0.03, -0.49), (rng.normal() * 0.06, 0.26), rng.normal() * 0.12)
    c.stem(main, 0.011, 0.004, srgb(wood))
    lines = [main]
    for i in range(branches):
        t = 0.12 + 0.75 * i / branches
        start = main[int(t * 7)]
        a = math.pi / 2 + (1 if i % 2 else -1) * rng.uniform(0.5, 1) * spread
        end = start + np.array([math.cos(a), math.sin(a)]) * rng.uniform(0.2, 0.33) * (1.1 - t * 0.4)
        line = curve(start, end, rng.normal() * 0.1)
        c.stem(line, 0.006, 0.003, srgb(wood))
        lines.append(line)
    for line in lines:
        for j in range(per):
            t = 0.25 + 0.75 * j / max(1, per - 1)
            q = line[int(t * 7)]
            d = unit(line[-1] - line[0])
            a = math.atan2(d[1], d[0]) + (0 if j == per - 1 else (1 if j % 2 else -1) * rng.uniform(0.5, 1.05))
            size = length * rng.uniform(0.75, 1.15)
            c.leaf(q, (math.cos(a), math.sin(a)), size, width * size / length, pick(), None, 1.3, point)
    return c


def flower_ball(petal, color="#ffffff", center="#f3e6b8", radius=0.44, count=75):
    """A round head of many small four-petal flowers. Pale, so each head can be tinted."""
    c = Cluster()
    color = srgb(color)
    r = np.sqrt(np.linspace(0.01, 1, count)) * radius
    a = np.arange(count) * 2.39996
    for i in range(count):
        dome = math.sqrt(max(0, 1 - (r[i] / radius) ** 2 * 0.95))
        k = 0.62 + 0.42 * dome
        size = petal * (0.75 + 0.25 * dome)
        c.petals((r[i] * math.cos(a[i]), r[i] * math.sin(a[i])), min(size, 0.49 - r[i]) if r[i] > 0.36 else size, 4, color * k, srgb(center) * k, 0.02 + dome * 0.3, 0.95)
    return c


def lavender(stems=11, bloom=("#6e55b4", "#9a80d8", "#b9a4ea"), green=("#5f7a4a", "#7d9660")):
    c = Cluster()
    for i in range(stems):
        x = (i / (stems - 1) - 0.5)
        top = (x * 0.82 + rng.normal() * 0.03, rng.uniform(0.2, 0.46))
        line = curve((x * 0.22, -0.49), top, x * 0.25)
        c.stem(line, 0.005, 0.004, srgb(green[i % 2]))
        for _ in range(3):
            q = line[rng.integers(0, 4)]
            c.leaf(q, (rng.normal() * 0.5, 1), 0.16, 0.022, srgb(green[rng.integers(2)]))
        d = unit(line[-1] - line[-3])
        for j in range(22):
            t = j / 21
            q = line[-1] - d * 0.2 * (1 - t)
            a = math.atan2(d[1], d[0]) + (1 if j % 2 else -1) * rng.uniform(0.3, 1.1)
            c.leaf(q, (math.cos(a), math.sin(a)), 0.04 * (1.15 - t * 0.6), 0.024, srgb(bloom[rng.integers(3)]), 0.6, 1.1, 0.6, 0.1, 0.05)
    return c


def rose_spray(flowers=("#f2a0b4", "#f7c3cc", "#ea7f9b"), greens=("#3d6428", "#578238")):
    c = twig(0.15, 0.085, greens, branches=7, per=5)
    for i in range(6):
        a = i * 2.4
        x, y = 0.09 * math.sqrt(i + 0.4) * math.cos(a) * 1.35, 0.06 + 0.12 * math.sqrt(i + 0.4) * math.sin(a)
        color = srgb(flowers[i % 3])
        for ring, (r, n) in enumerate(((0.088, 6), (0.064, 5), (0.04, 4), (0.022, 3))):
            c.petals((x, y), r, n, color * (1.02 - ring * 0.1), None, 0.1 + ring * 0.02, 1.15)
    return c


def daisies(flowers=15, petal="#ffffff", heart="#eeb02e", greens=("#4d7a2c", "#6d963c"), tall=0.36, size=0.062, count=11):
    c = Cluster()
    for i in range(46):
        x = rng.uniform(-0.4, 0.4)
        c.leaf((x * 0.75, -0.49 + rng.random() * 0.1), (x * 0.9 + rng.normal() * 0.3, 1), rng.uniform(0.25, 0.5), 0.05, srgb(greens[i % 2]) * rng.uniform(0.7, 1.1))
    for i in range(flowers):
        x = (i / (flowers - 1) - 0.5) * 0.8
        at = (x, rng.uniform(-0.1, tall))
        c.stem(curve((x * 0.6, -0.45), at, rng.normal() * 0.08), 0.004, 0.004, srgb(greens[1]), 0.0)
        c.petals(at, size * rng.uniform(0.85, 1.15), count, srgb(petal), srgb(heart), 0.12, 0.34 if count > 8 else 0.7)
    return c


def broad_leaves(greens=("#4a7a35", "#6e9d48"), count=17, edge="#b9cf86"):
    """Hostas: wide ribbed leaves arching out from the middle."""
    c = Cluster()
    for i in range(count):
        a = math.pi / 2 + (i / (count - 1) - 0.5) * 2.7 * (1 if i % 2 else 0.75)
        length = rng.uniform(0.34, 0.46)
        start = (math.cos(a) * 0.04, -0.4 + math.sin(a) * 0.04 + rng.random() * 0.14)
        length = min(length, 0.47 / max(0.2, abs(math.cos(a))))
        c.leaf(start, (math.cos(a), math.sin(a)), length, 0.17, srgb(greens[i % 2]), 0.2, 0.9, 0.7, 0.1, 0.01 * i, srgb(edge) * 0.85)
    return c


def tall_grass(greens=("#6f8f45", "#93a95a", "#b0b870"), plume="#e6d3a4", count=60, plumes=8):
    c = Cluster()
    for i in range(count):
        a = math.pi / 2 + rng.normal() * 0.42
        c.leaf((rng.normal() * 0.045, -0.49), (math.cos(a), math.sin(a)), rng.uniform(0.5, 0.86), 0.022, srgb(greens[i % 3]), 0.3, 1.1, 1.2, 0.05)
    for i in range(plumes):
        a = math.pi / 2 + (i / max(1, plumes - 1) - 0.5) * 0.8
        end = np.array([math.cos(a) * 0.86, -0.49 + math.sin(a) * rng.uniform(0.84, 0.96)])
        line = curve((0, -0.49), end, rng.normal() * 0.06)
        c.stem(line, 0.004, 0.003, srgb(greens[2]), 0.0)
        d = unit(line[-1] - line[-2])
        for j in range(26):
            t = j / 25
            b = math.atan2(d[1], d[0]) + (1 if j % 2 else -1) * rng.uniform(0.15, 0.5)
            c.leaf(line[-1] - d * 0.21 * (1 - t), (math.cos(b), math.sin(b)), 0.05, 0.012, srgb(plume), 0.4, 1, 1, 0.1, 0.05)
    return c


def ivy(greens=("#2f5a2a", "#4d7c3a", "#6b9447"), count=70):
    c = Cluster()
    for i in range(count):
        r, a = 0.42 * math.sqrt(i / count), i * 2.39996
        q = (r * math.cos(a), r * math.sin(a))
        d = a + rng.normal() * 0.8
        s = min(0.13, 0.49 - r)
        c.leaf(q, (math.cos(d), math.sin(d)), s, s * 0.9, srgb(greens[i % 3]), 0.4, 1.4, 1, 0.1, (count - i) * 0.002)
    return c


def maple_leaf(c, at, angle, size, color, z=None):
    """A hand-shaped leaf of seven pointed fingers."""
    z = rng.uniform(-0.05, 0.05) if z is None else z
    for turn, long in ((-2.0, 0.42), (-1.35, 0.68), (-0.68, 0.9), (0, 1), (0.68, 0.9), (1.35, 0.68), (2.0, 0.42)):
        a = angle + turn * 0.92
        c.leaf(at, (math.cos(a), math.sin(a)), size * long, size * 0.3, color, 0.12, 1.12, 1.2, 0.12, z)


def maple(colors, count=24, size=0.17):
    c = Cluster()
    main = curve((0, -0.49), (rng.normal() * 0.08, 0.2), rng.normal() * 0.15)
    c.stem(main, 0.009, 0.004, srgb("#4a332a"))
    for i in range(count):
        r, a = 0.35 * math.sqrt((i + 0.5) / count), i * 2.39996
        q = np.array([r * math.cos(a), 0.05 + r * math.sin(a) * 1.05])
        c.stem(curve(main[min(7, int((q[1] + 0.49) * 8))], q, 0.1), 0.003, 0.002, srgb("#6b3a2c"))
        maple_leaf(c, q, a + rng.normal() * 0.7, size * rng.uniform(0.75, 1.1), srgb(colors[i % len(colors)]), rng.uniform(-0.04, 0.08))
    return c


def one_leaf(color):
    c = Cluster()
    maple_leaf(c, (0, -0.12), math.pi / 2, 0.55, srgb(color), 0)
    c.stem(curve((0, -0.12), (0.04, -0.45), 0.1), 0.012, 0.008, srgb("#7a3a28"), 0.01)
    return c


def petals(color, count=3):
    c = Cluster()
    c.petals((0, 0), 0.4, count, srgb(color), srgb("#fff2c8"), 0, 1.0)
    return c


def bamboo_spray(greens=("#5b8a34", "#7da548", "#97b95a")):
    """Narrow leaves hanging in small fans from thin stems."""
    c = Cluster()
    for i in range(6):
        a = math.pi * (0.12 + 0.76 * i / 5)
        end = np.array([math.cos(a) * 0.34, 0.02 + math.sin(a) * 0.34])
        line = curve((0, -0.2), end, rng.normal() * 0.15)
        c.stem(line, 0.005, 0.003, srgb("#8a9a4e"))
        for k in (3, 5, 7):
            for j in range(4):
                b = -math.pi / 2 + (j - 1.5) * 0.5 + math.cos(a) * 0.7 + rng.normal() * 0.2
                c.leaf(line[k], (math.cos(b), math.sin(b)), rng.uniform(0.16, 0.26), 0.036, srgb(greens[rng.integers(3)]), 0.5, 1.2, 1.2, 0.15)
    return c


def fern(greens=("#3f6e2c", "#5b8c3a"), fronds=11):
    c = Cluster()
    for i in range(fronds):
        a = math.pi / 2 + (i / (fronds - 1) - 0.5) * 2.7
        end = np.array([math.cos(a) * 0.45, -0.42 + math.sin(a) * rng.uniform(0.55, 0.85)])
        line = curve((0, -0.45), end, (0.18 if a > math.pi / 2 else -0.18), 18)
        c.stem(line, 0.005, 0.002, srgb(greens[0]))
        d = unit(line[-1] - line[0])
        base = math.atan2(d[1], d[0])
        for j in range(3, 18):
            for s in (-1, 1):
                b = base + s * 1.05
                c.leaf(line[j], (math.cos(b), math.sin(b)), 0.1 * (1.1 - j / 18) + 0.012, 0.022, srgb(greens[i % 2]), 0.2, 1.1, 1, 0.1, 0.01 * i)
    return c


def pine(greens=("#3c6436", "#527c42", "#6b9450")):
    c = Cluster()
    for i in range(9):
        r, a = 0.27 * math.sqrt(i / 9), i * 2.39996
        q = (r * math.cos(a), r * math.sin(a))
        c.stem(curve((0, -0.45), q, 0.1), 0.007, 0.004, srgb("#5a4432"))
        for j in range(26):
            b = j / 26 * 2 * math.pi + rng.normal() * 0.1
            c.leaf(q, (math.cos(b), math.sin(b)), rng.uniform(0.14, 0.21), 0.013, srgb(greens[rng.integers(3)]), 0.7, 1.1, 1, 0.05, rng.uniform(0, 0.08))
    return c


def cypress(greens=("#2f5230", "#416a38", "#547e42")):
    """Dense scaly sprays, all pointing up."""
    c = Cluster()
    for i in range(150):
        x = rng.uniform(-0.36, 0.36)
        y = rng.uniform(-0.48, 0.3 - abs(x) * 0.5)
        a = math.pi / 2 - x * 1.1 + rng.normal() * 0.3
        c.leaf((x, y), (math.cos(a), math.sin(a)), rng.uniform(0.12, 0.2), 0.045, srgb(greens[rng.integers(3)]), 0.4, 1.15, 1, 0.05, rng.uniform(-0.05, 0.05))
    return c


def blossom(petal, greens, flowers=26, middle="#fff2c8", size=0.1, count=3, heart=0.24):
    """A spray almost covered by papery flowers."""
    c = twig(0.17, 0.1, greens, branches=6, per=4)
    for i in range(flowers):
        r, a = 0.37 * math.sqrt((i + 0.3) / flowers), i * 2.39996
        color = srgb(petal[i % len(petal)]) * rng.uniform(0.88, 1.12)
        c.petals((r * math.cos(a), 0.04 + r * math.sin(a)), size * rng.uniform(0.85, 1.1), count, color, srgb(middle), 0.1, 1.1, heart=heart)
    return c


COLUMNS = 4
CELL = 256


def draw_pictures(clusters):
    """Draws all twigs and flowers onto one sheet and returns it as a material for shadows."""
    rows = math.ceil(len(clusters) / COLUMNS)
    s = bpy.data.scenes.new("sheet")
    v, f, c = [], [], []
    for i, one in enumerate(clusters):
        base = len(v)
        shift = np.array([i % COLUMNS + 0.5, rows - i // COLUMNS - 0.5, 0])
        # A thin margin keeps neighbours from showing at the edges
        v += [np.asarray(q) * [0.94, 0.94, 0.94] + shift for q in one.v]
        f += [tuple(base + k for k in q) for q in one.f]
        c += one.c
    me = bpy.data.meshes.new("sheet")
    me.from_pydata([tuple(q) for q in v], [], f)
    color = me.color_attributes.new("paint", "FLOAT_COLOR", "POINT")
    color.data.foreach_set("color", np.c_[np.clip(np.array(c), 0, 1), np.ones(len(c))].astype(np.float32).ravel())
    m = bpy.data.materials.new("paint")
    m.use_nodes = True
    n = m.node_tree.nodes
    a = n.new("ShaderNodeAttribute")
    a.attribute_name = "paint"
    m.node_tree.links.new(a.outputs["Color"], n["Principled BSDF"].inputs["Base Color"])
    n["Principled BSDF"].inputs["Roughness"].default_value = 0.7
    n["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.25
    me.materials.append(m)
    me.shade_smooth()
    o = bpy.data.objects.new("sheet", me)
    s.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = COLUMNS
    cam.location = (COLUMNS / 2, rows / 2, 5)
    s.collection.objects.link(cam)
    s.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 1.5
    sun.data.angle = 0.5
    sun.rotation_euler = Vector((0.4, 0.7, 1.2)).to_track_quat("Z", "Y").to_euler()
    s.collection.objects.link(sun)
    s.world = bpy.data.worlds.new("white")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.62
    use_gpu(s)
    s.cycles.samples = 64
    s.render.film_transparent = True
    s.render.resolution_x = COLUMNS * CELL * 2
    s.render.resolution_y = rows * CELL * 2
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.filepath = os.path.join(OUT, "leaves.png")
    with bpy.context.temp_override(scene=s):
        bpy.ops.render.render(write_still=True, scene="sheet")
    m = bpy.data.materials.new("cards")
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links.new
    tex = n.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(s.render.filepath)
    through = n.new("ShaderNodeBsdfTranslucent")
    clear = n.new("ShaderNodeBsdfTransparent")
    leaf = n.new("ShaderNodeMixShader")
    leaf.inputs[0].default_value = 0.4
    cut = n.new("ShaderNodeMixShader")
    b = n["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.8
    tint = n.new("ShaderNodeAttribute")
    tint.attribute_name = "tint"
    mul = n.new("ShaderNodeVectorMath")
    mul.operation = "MULTIPLY"
    link(tex.outputs["Color"], mul.inputs[0])
    link(tint.outputs["Color"], mul.inputs[1])
    link(mul.outputs[0], b.inputs["Base Color"])
    link(mul.outputs[0], through.inputs["Color"])
    link(b.outputs[0], leaf.inputs[1])
    link(through.outputs[0], leaf.inputs[2])
    link(tex.outputs["Alpha"], cut.inputs[0])
    link(clear.outputs[0], cut.inputs[1])
    link(leaf.outputs[0], cut.inputs[2])
    link(cut.outputs[0], n["Material Output"].inputs["Surface"])
    return m, rows


# ---------- what the window can show ----------

def viewpoints():
    """Everywhere the camera can go; see src/camera/OrbitRig.tsx."""
    eyes = []
    for turn in np.radians(np.linspace(10, 80, 12)):
        for up in np.radians([10, 16, 24, 34, 50]):
            for d in (4.8, 7, 11, 21):
                eyes.append((d * math.cos(up) * math.sin(turn), -d * math.cos(up) * math.cos(turn), 0.75 + d * math.sin(up)))
    # Zoomed in on an object
    r = np.random.default_rng(1)
    eyes += [(r.uniform(-1.6, 3), r.uniform(-4, -1), r.uniform(0.9, 2.6)) for _ in range(60)]
    return np.array(eyes)


EYES = viewpoints()


def visible(p, normals=None, margin=0.1):
    """Which points can be seen through the glass, from the side they face."""
    seen = np.zeros(len(p), bool)
    for eye in EYES:
        d = p - eye
        t = (WINDOW["x"] - eye[0]) / np.minimum(d[:, 0], -1e-6)
        y, z = eye[1] + d[:, 1] * t, eye[2] + d[:, 2] * t
        ok = (t < 1) & (y > WINDOW["y"][0] - margin) & (y < WINDOW["y"][1] + margin) & (z > WINDOW["z"][0] - margin) & (z < WINDOW["z"][1] + margin)
        if normals is not None:
            ok &= np.einsum("ij,ij->i", normals, d) < 0
        seen |= ok
    return seen


# ---------- shared by the gardens ----------

def lavenders(x, y, z, n=26, r=0.13, size=0.42, cell=3):
    p = np.stack([x + rng.normal(size=n) * r * 0.6, y + rng.normal(size=n) * r, np.full(n, z + size * 0.46)], 1)
    out = unit(np.stack([p[:, 0] - x, p[:, 1] - y, np.full(n, 0.2)], 1))
    card(p, out, size, cell, "#ffffff", 0.08, 0.9, True)


def tuft(x, y, z, n, size, cell, r=0.06, tint="#ffffff", sway=0.8):
    p = np.stack([x + rng.normal(size=n) * r, y + rng.normal(size=n) * r, np.full(n, z + size * 0.46)], 1)
    card(p, unit(np.stack([p[:, 0] - x, p[:, 1] - y, np.full(n, 0.12)], 1)), size, cell, tint, 0.08, sway, True)


def rock(at, radius, mat, flat=0.8, share=1.0, squash=(1, 1)):
    """A natural stone: a ball bent by a few slow waves."""
    v, f = sphere(10, 14)
    waves = rng.normal(size=(7, 3)) * 1.7
    phase = rng.random(7) * 7
    v = v * (1 + 0.13 * sum(np.sin(v @ waves[i] + phase[i]) / (1.4 + i * 0.6) for i in range(7)))[:, None]
    piece(v * radius * np.array([*squash, flat]), f, mat, place(at, rng.random() * 6), True, share)


def fallen(points, size, cell, tint="#ffffff"):
    """Leaves or petals lying flat on the ground."""
    n = len(points)
    a = rng.random(n) * 6.28
    up = unit(np.stack([np.cos(a), np.sin(a), rng.normal(size=n) * 0.08], 1))
    normal = unit(np.tile(UP, (n, 1)) + rng.normal(size=(n, 3)) * 0.12)
    right = unit(np.cross(up, normal))
    color = srgb(tint) * (1 + rng.normal(size=(n, 1)) * 0.12)
    cards.append(dict(p=np.asarray(points, float), o=np.tile(UP, (n, 1)), r=right, u=unit(np.cross(normal, right)), n=normal, s=size * rng.uniform(0.75, 1.25, n),
                      c=np.full(n, cell), t=np.clip(color, 0, 1.6), w=np.zeros(n)))


waters = []  # drawn by the site, so they can move
falls = []  # start, sideways reach, drop and width of each falling stream
extra = {}  # drifting leaves, and how the grass looks


def pool(outline, z, deep, mirror, koi=0, ripple=None):
    """A water surface. It mirrors one colour, that of whatever stands behind it."""
    o = np.asarray(outline, float)
    waters.append(dict(y=round(z, 3), ring=[[round(x, 3), round(-y, 3)] for x, y in o], deep=deep, mirror=mirror, koi=koi, ripple=ripple and [round(ripple[0], 3), round(-ripple[1], 3)]))


# ---------- gardens ----------

def western():
    BACK, SIDE = -6.45, 5.5
    turf = material("turf", "#43691f", "#6d9234", 5, 0.5, 60, vary=0, round_edge=0)
    soil = material("soil", "#3a2a1d", "#5b432f", 14, 0.9, 50, vary=0, round_edge=0)
    deck = material("deck", "#94673f", "#c0925f", 3, 0.25, 26, (0.6, 8, 8), 0.1)
    cedar = material("cedar", "#a87650", "#cf9f72", 3, 0.3, 24, (0.6, 7, 7), 0.1)
    trim = material("trim", "#9a6842", "#bd8a5d", 3, 0.3, 24, (0.6, 7, 7), 0.07)
    white = material("white", "#d6cdbd", "#e8e0d0", 4, 0.12, 30, (0.6, 6, 6), 0.04)
    flag = material("flag", "#978b7b", "#c0b39f", 4, 0.5, 26, vary=0.12, round_edge=0.012)
    stone = material("stone", "#7f766b", "#b4a999", 6, 0.6, 26, vary=0.18, round_edge=0.012)
    mortar = material("mortar", "#4d443a", "#665b4e", 9, vary=0, round_edge=0)
    bark = material("bark", "#54402f", "#8a6f57", 9, 0.9, 26, (0.4, 2, 2), 0.05, round_edge=0)
    log = material("log", "#6a4d35", "#8f6d4d", 8, 0.8, 30, (0.5, 3, 3), 0.2, round_edge=0)
    cut = material("cut", "#d2a873", "#e6c897", 14, 0.2, 40, vary=0.12, round_edge=0)
    ash = material("ash", "#4a4039", "#857a6e", 12, 0.8, 40, vary=0, round_edge=0)
    clay = material("clay", "#a8562f", "#c97a4e", 8, 0.2, vary=0.06)
    cushion = material("cushion", "#c4532f", "#da7148", 30, 0.3, 90, vary=0.06, round_edge=0)
    blanket = material("blanket", "#e6d6b6", "#f3e8d0", 20, 0.3, 90, vary=0, round_edge=0)
    bronze = material("bronze", "#6b4a30", "#8a6442", 6, vary=0.05)
    tin = material("tin", "#6f9a93", "#8bb3a8", 6, 0.1, vary=0.03)
    roof = material("roof", "#8a4b34", "#a9654a", 6, 0.2, 20, vary=0.14)
    water = material("water", "#5c8f9c", "#7fb0b4", 5, vary=0, round_edge=0)
    shade = material("shade", "#1d3214", "#2c481c", 9, vary=0.1, round_edge=0)
    lamp = material("lamp", "#ffe2ab", "#fff0cf", 4, vary=0, emit=("#ffc470", 3.2), round_edge=0)
    ember = material("ember", "#4a2a1c", "#7a4326", 16, vary=0, emit=("#ff6a1c", 2.4), round_edge=0)

    CELLS = dict(twig=[0, 1], glossy=[2], lavender=3, ball=4, rose=5, daisy=6, hosta=7, tall=8, ivy=9, gold=10, bright=[11])
    pictures = [
        twig(0.19, 0.1, ["#4f7d2a", "#6d9a38", "#86ad4a"]),
        twig(0.17, 0.095, ["#477527", "#628f34", "#7ba343"], branches=7),
        twig(0.15, 0.085, ["#2f5a24", "#42702e", "#568238"], branches=8, per=6),
        lavender(),
        flower_ball(0.075),
        rose_spray(),
        daisies(),
        broad_leaves(),
        tall_grass(),
        ivy(),
        daisies(9, "#f0a63a", "#7a4a24", ("#4d7a2c", "#6d963c"), 0.36, 0.085, 12),
        twig(0.18, 0.11, ["#7da23c", "#98b84e", "#b2c862"], branches=7),
    ]

    # The lawn climbs a little towards the back, so more of the garden shows from above.
    def height(x, y):
        t = np.clip((np.asarray(x) + 3.9) / -2.2, 0, 1)
        return GROUND + 0.16 * t * t * (3 - 2 * t) + 0.012 * np.sin(np.asarray(x) * 2.3 + 1) * np.sin(np.asarray(y) * 1.9)

    h = lambda x, y: float(height(x, y))
    wall_x = lambda y: -5.98 + 0.05 * np.sin(np.asarray(y) * 1.7)
    BED = 1.42  # the flower bed starts here; firewood stands before it
    pit = (-4.72, 2.35)
    path = [(-3.98, 3.42), (-4.16, 3.82), (-4.12, 4.26), (-4.32, 4.66), (-4.3, 5.08), (-4.36, 5.5), (-4.4, 5.95)]
    gate = (-4.78, -3.94)

    surface(np.linspace(BACK, FRONT, 34), np.linspace(NEAR, SIDE + 0.1, 56), height, turf, 0.42)
    # Beyond the fence
    surface(np.linspace(-15, BACK, 14), np.linspace(NEAR, 18, 24), lambda x, y: np.full(np.shape(x), GROUND + 0.05), turf, 0.05)
    surface(np.linspace(BACK, FRONT + 0.3, 9), np.linspace(SIDE + 0.1, 18, 18), lambda x, y: np.full(np.shape(x), GROUND + 0.05), turf, 0.05)

    # Deck along the window
    for i in range(5):
        x = FRONT - 0.075 - i * 0.15
        joint = [-0.6, 1.5, 0.4, 2.2, 0.9][i]
        for a, b in ((NEAR, joint), (joint, 3.55)):
            box((0.142, b - a - 0.006, 0.03), (x, (a + b) / 2, -0.03), deck)
    box((0.03, 5.25, 0.1), (-3.71, 0.925, -0.075), trim)
    box((0.77, 0.03, 0.1), (-3.33, 3.565, -0.075), trim)
    box((0.26, 0.9, 0.035), (-3.86, 2.4, -0.075), deck)

    # Stepping stones from the deck to the gate, and on behind it
    for i, (x, y) in enumerate(path):
        n = 8
        r = 0.2 + rng.random() * 0.035
        lathe([(r, -0.03), (r * 1.02, 0.014), (r * 0.94, 0.026), (0.001, 0.028)], (x, y, h(x, y)), flag, n, False, 1, i * 1.3, squash=(1, 0.84))

    # Fire pit on a ring of paving
    z = h(*pit)
    lathe([(0.86, -0.05), (0.86, 0.008), (0.3, 0.008)], (*pit, z), mortar, 40, True, 0.6)
    for r0, r1, n in ((0.5, 0.67, 15), (0.68, 0.87, 20)):
        for i in range(n):
            a0, a1 = (np.array([i, i + 1]) + (0.5 if r0 > 0.6 else 0)) / n * 2 * math.pi + np.array([0.012, -0.012]) / r0
            ring = np.linspace(a0, a1, 3)
            top = 0.022 + rng.random() * 0.006
            v = [(r * math.cos(a), r * math.sin(a), q) for q in (0, top) for r in (r0, r1) for a in ring]
            piece(v, [(6, 9, 10, 7), (7, 10, 11, 8), (3, 4, 10, 9), (4, 5, 11, 10), (1, 0, 6, 7), (2, 1, 7, 8), (0, 3, 9, 6), (5, 2, 8, 11)], flag, place((*pit, z)))
    for ring in range(3):
        for i in range(13):
            a = (i + ring * 0.5) / 13 * 2 * math.pi
            box((0.13, 0.205 + rng.normal() * 0.008, 0.097), (pit[0] + math.cos(a) * 0.42, pit[1] + math.sin(a) * 0.42, z + 0.06 + ring * 0.098), stone, a, chamfer=0.55, share=1.1)
    lathe([(0.37, 0), (0.37, 0.27)][::-1], (*pit, z + 0.02), mortar, 26, True, 0.7)
    lathe([(0.37, 0), (0.001, 0.02)], (*pit, z + 0.13), ash, 26, True, 0.8)
    lathe([(0.17, 0), (0.001, 0.02)], (*pit, z + 0.135), ember, 16, True, 0.8)
    for a, lift in ((0.3, 0.17), (1.35, 0.2), (2.4, 0.235)):
        d = np.array([math.cos(a), math.sin(a), 0]) * 0.27
        c = np.array([*pit, z + lift])
        logs(c - d, c + d + [0, 0, 0.05], 0.045, log, cut)
    light((*pit, z + 0.42), 34, (1, 0.42, 0.13), 0.12)
    light((*pit, z + 0.8), 26, (1, 0.5, 0.2), 0.2)
    spots["fire"] = [*pit, z + 0.2, 0.5]
    glows.append((*pit, z + 0.35, 0.95))

    # Two garden chairs, a small table and a blanket
    def chair(x, y, turn, throw=False):
        at = place((x, y, h(x, y)), turn) @ Matrix.Scale(0.9, 4)
        for i in range(5):
            s = -0.2 + i * 0.1
            box((0.5, 0.088, 0.02), (0.02, s, 0.32), white, tilt=(0, 0.09), inside=at)
            box((0.02, 0.088, 0.8 - abs(i - 2) * 0.07), (-0.33, s, 0.64), white, tilt=(0, -0.32), inside=at)
        box((0.025, 0.5, 0.06), (-0.37, 0, 0.72), white, tilt=(0, -0.32), inside=at)
        box((0.02, 0.52, 0.09), (0.26, 0, 0.27), white, inside=at)
        for s in (-1, 1):
            box((0.64, 0.115, 0.022), (-0.02, s * 0.315, 0.54), white, inside=at)
            box((0.05, 0.045, 0.54), (0.24, s * 0.285, 0.27), white, inside=at)
            box((0.05, 0.045, 0.54), (-0.27, s * 0.285, 0.27), white, inside=at)
            box((0.52, 0.02, 0.07), (0, s * 0.262, 0.28), white, tilt=(0, 0.09), inside=at)
        box((0.12, 0.4, 0.34), (-0.21, 0, 0.53), cushion, tilt=(0, -0.32), chamfer=0.5, inside=at, share=1.2)
        if throw:
            # Hangs over one arm
            t = np.linspace(-1, 1, 15)
            line = np.stack([0.315 + 0.075 * np.sin(np.clip(t * 2.2, -1.57, 1.57)), 0.556 - np.maximum(0, np.abs(t) - 0.42) * 0.5], 1)
            xs = np.linspace(-0.12, 0.2, 9)
            v = [(q, a + 0.006 * math.sin(q * 60), b + 0.003 * math.sin(q * 45 + a * 30)) for a, b in line for q in xs]
            f = [(i * 9 + j, i * 9 + j + 1, i * 9 + j + 10, i * 9 + j + 9) for i in range(14) for j in range(8)]
            piece(v, [q[::-1] for q in f], blanket, at, True, 1.2)

    chair(-5.42, 3.12, -0.72)
    chair(-5.5, 1.78, 0.42, True)
    x, y = -5.62, 2.45
    z = h(x, y)
    lathe([(0.001, 0.36), (0.17, 0.36), (0.175, 0.38), (0.17, 0.395), (0.001, 0.395)], (x, y, z), trim, 20)
    for i in range(3):
        a = i * 2.1 + 0.4
        tube([(x + math.cos(a) * 0.15, y + math.sin(a) * 0.15, z), (x + math.cos(a) * 0.09, y + math.sin(a) * 0.09, z + 0.36)], 0.014, trim, 6)
    lantern((x, y, z + 0.395), bronze, lamp, 0.85)

    # Fence, all the way round the corner
    top = 1.17
    board = 0.132
    def panel(p0, p1, skip=None):
        p0, p1 = np.array(p0), np.array(p1)
        length = np.linalg.norm(p1 - p0)
        d = (p1 - p0) / length
        turn = math.atan2(d[1], d[0])
        n = int(length / (board + 0.007))
        for i in range(n):
            c = p0 + d * (i + 0.5) * length / n
            if skip and skip[0] < c[0] < skip[1]:
                continue
            low = h(max(c[0], BACK), c[1]) - 0.03
            tip = top - 0.05 + rng.normal() * 0.003
            box((length / n - 0.007, 0.024, tip - low), (*c, (low + tip) / 2), cedar, turn)
        return d, turn, length

    panel((BACK, NEAR), (BACK, SIDE))
    panel((BACK, SIDE), (FRONT + 0.2, SIDE), gate)
    # Something dark behind the gaps between the boards
    for a, b in (((BACK - 0.03, NEAR), (BACK - 0.03, SIDE + 0.03)), ((BACK - 0.03, SIDE + 0.03), (gate[0], SIDE + 0.03)), ((gate[1], SIDE + 0.03), (FRONT + 0.2, SIDE + 0.03))):
        (x0, y0), (x1, y1) = a, b
        piece([(x0, y0, GROUND), (x1, y1, GROUND), (x1, y1, top - 0.07), (x0, y0, top - 0.07)], [(0, 1, 2, 3)], shade, share=0.05)
    for a, b in ((NEAR, 1.32), (1.32, 3.2), (3.2, SIDE)):
        box((0.09, b - a, 0.03), (BACK, (a + b) / 2, top - 0.035), trim)
        box((0.03, b - a, 0.075), (BACK + 0.026, (a + b) / 2, top - 0.15), trim)
    for a, b in ((BACK, gate[0] - 0.02), (gate[1] + 0.02, FRONT + 0.2)):
        box((b - a, 0.09, 0.03), ((a + b) / 2, SIDE, top - 0.035), trim)
        box((b - a, 0.03, 0.075), ((a + b) / 2, SIDE - 0.026, top - 0.15), trim)

    def post(x, y, tall, cap=True, size=0.095):
        low = GROUND - 0.05
        box((size, size, tall - low), (x, y, (tall + low) / 2), trim)
        if cap:
            box((size + 0.035, size + 0.035, 0.022), (x, y, tall + 0.01), trim)
            lathe([(0.075, 0.02), (0.001, 0.055)], (x, y, tall), trim, 4, False, 0.7, math.pi / 4)

    high = 1.74
    posts = [(BACK + 0.02, -0.95, high), (BACK + 0.02, 1.32, top + 0.05), (BACK + 0.02, 3.2, high), (BACK + 0.02, SIDE - 0.02, high), (FRONT + 0.05, SIDE - 0.02, high)]
    for x, y, t in posts:
        post(x, y, t)

    # Garden gate under an arch of roses
    for x in gate:
        post(x, SIDE - 0.02, 1.62, False, 0.08)
        post(x, SIDE + 0.42, 1.62, False, 0.08)
    a = np.linspace(0, math.pi, 13)
    mid, half = sum(gate) / 2, (gate[1] - gate[0]) / 2
    for y in (SIDE - 0.02, SIDE + 0.42):
        tube(np.stack([mid - np.cos(a) * half, np.full(13, y), 1.6 + np.sin(a) * 0.33], 1), 0.026, trim, 6)
    for t in np.linspace(0.12, math.pi - 0.12, 9):
        box((0.035, 0.6, 0.022), (mid - math.cos(t) * half, SIDE + 0.2, 1.625 + math.sin(t) * 0.34), trim, tilt=(0, t - math.pi / 2))
    wide = gate[1] - gate[0] - 0.1
    for i in range(6):
        x = gate[0] + 0.05 + (i + 0.5) * wide / 6
        t = 0.74 + 0.13 * math.sin(math.pi * (i + 0.5) / 6)
        box((wide / 6 - 0.012, 0.022, t), (x, SIDE - 0.02, h(x, SIDE) + 0.04 + t / 2), white)
    for q in (0.2, 0.66):
        box((wide, 0.024, 0.07), (mid, SIDE - 0.043, h(mid, SIDE) + q), white)
    box((0.78, 0.022, 0.055), (mid, SIDE - 0.045, h(mid, SIDE) + 0.43), white, tilt=(0, -0.62))
    box((0.02, 0.05, 0.1), (gate[1] - 0.1, SIDE - 0.065, h(mid, SIDE) + 0.72), bronze)

    # Low stone wall, holding the flower bed
    y = BED
    while y < SIDE - 0.62:
        for row in range(2):
            w = rng.uniform(0.17, 0.28)
            x = float(wall_x(y))
            box((0.14, w, 0.088), (x + rng.normal() * 0.006, y + w / 2 + row * 0.09, h(x, y) + 0.04 + row * 0.084), stone, rng.normal() * 0.05, chamfer=0.5)
        y += w + 0.004
    x = -5.9
    while x < gate[0] - 0.2:
        for row in range(2):
            w = rng.uniform(0.17, 0.26)
            box((w, 0.13, 0.088), (x + w / 2, 4.95, h(x, 4.95) + 0.04 + row * 0.084), stone, rng.normal() * 0.05, chamfer=0.5)
        x += w + 0.004
    for i in range(5):
        for row in range(2):
            box((0.13, 0.14, 0.088), (gate[0] - 0.16, 5.02 + i * 0.12 + row * 0.03, h(-4.9, 5.2) + 0.04 + row * 0.084), stone, rng.normal() * 0.05, chamfer=0.5)
    for i in range(4):
        box((0.17, 0.14, 0.088), (-6.02 - i * 0.13, BED - 0.02, h(-6, BED) + 0.04 + (i % 2) * 0.084), stone, 1.5, chamfer=0.5)
    bed = h(-6.1, 3) + 0.12
    surface(np.linspace(BACK, -5.98, 5), np.linspace(BED, SIDE, 26), lambda x, y: bed + 0.03 * np.sin(x * 9) * np.sin(y * 7), soil, 0.5)
    surface(np.linspace(-5.98, gate[0] - 0.1, 9), np.linspace(4.95, SIDE, 5), lambda x, y: bed + 0.02 * np.sin(x * 9) * np.sin(y * 7), soil, 0.5)

    # The bed: tall things behind, low ones spilling over the wall
    def hydrangea(x, y, z, r, tint):
        leafy((x, y, z + r * 0.75), (r, r * 1.05, r * 0.85), int(230 * r / 0.25), 0.17, CELLS["glossy"], core=shade, lumps=4, sway=0.25)
        p, out = shell((x, y, z + r * 0.8), (r * 0.98, r, r * 0.9), 17, 0.95, -0.1)
        keep = out @ VIEWER > -0.35
        for q, o in zip(p[keep], out[keep]):
            size = rng.uniform(0.11, 0.15)
            for _ in range(3):
                card(q + o * 0.02 + rng.normal(size=3) * 0.012, unit(o + rng.normal(size=3) * 0.25), size, CELLS["ball"], tint, 0.05, 0.25, face=0.55, loose=0.35)

    pinks, creams, blues = "#f08fb0", "#fff3dc", "#9db4f0"
    hydrangea(-6.24, 1.72, bed, 0.25, pinks)
    lavenders(-6.16, 2.12, bed)
    lavenders(-6.26, 2.36, bed)
    hydrangea(-6.24, 2.75, bed, 0.27, creams)
    tuft(-6.28, 3.16, bed, 12, 0.8, CELLS["tall"], 0.05)
    lavenders(-6.14, 3.42, bed)
    lavenders(-6.24, 3.68, bed)
    hydrangea(-6.22, 4.06, bed, 0.27, blues)
    tuft(-6.22, 4.46, bed, 16, 0.44, CELLS["gold"], 0.09)
    hydrangea(-6.2, 4.88, bed, 0.26, pinks)
    tuft(-6.2, 5.28, bed, 12, 0.85, CELLS["tall"], 0.05)
    lavenders(-5.82, 5.26, bed)
    hydrangea(-5.44, 5.26, bed, 0.22, creams)
    lavenders(-5.06, 5.24, bed, 18)
    for y in np.arange(BED + 0.12, 4.9, 0.3):
        x = float(wall_x(y)) - 0.09 + rng.normal() * 0.02
        if rng.random() < 0.45:
            tuft(x, y, bed - 0.02, 9, 0.24, CELLS["hosta"], 0.05, sway=0.3)
        else:
            tuft(x, y, bed - 0.03, 9, 0.21, CELLS["daisy"], 0.075, sway=0.4)
    for x in np.arange(-5.75, -4.95, 0.27):
        tuft(x, 5.05, bed - 0.03, 8, 0.21, [CELLS["daisy"], CELLS["hosta"]], 0.07, sway=0.4)

    # Roses over the arch and up its posts
    for t in np.linspace(0, math.pi, 15):
        c = (mid - math.cos(t) * (half + 0.02), SIDE + 0.16, 1.64 + math.sin(t) * 0.36)
        out = np.array([-math.cos(t), -0.35, math.sin(t) + 0.3])
        p = np.array(c) + rng.normal(size=(15, 3)) * [0.07, 0.17, 0.06]
        card(p, out, 0.2, [CELLS["rose"], CELLS["rose"], CELLS["ivy"]], "#ffffff", 0.08, 0.3)
    for x in gate:
        n = 46
        p = np.stack([x + rng.normal(size=n) * 0.055, SIDE - 0.04 + rng.normal(size=n) * 0.06, rng.uniform(0.05, 1.62, n)], 1)
        card(p, (0.1, -1, 0.2), 0.18, [CELLS["rose"], CELLS["ivy"], CELLS["ivy"]], "#ffffff", 0.08, 0.25)
    # Ivy on the fence corner
    n = 70
    y = SIDE - np.abs(rng.normal(size=n)) * 0.3
    card(np.stack([np.full(n, BACK + 0.05), y, 1.14 - np.abs(rng.normal(size=n)) * 0.3 * np.clip(1 - (SIDE - y), 0.2, 1)], 1), (1, -0.2, 0.3), 0.19, CELLS["ivy"], sway=0.15)

    # Small shrubs right of the gate
    hydrangea(-3.6, 5.22, h(-3.6, 5.2), 0.22, blues)
    tuft(-3.25, 5.2, h(-3.3, 5.2), 12, 0.6, CELLS["tall"], 0.05)

    # Firewood under its own little roof
    x, y, w = -6.2, 0.62, 1.12
    z = h(x, y)
    for s in (-1, 1):
        for d in (-0.15, 0.15):
            box((0.045, 0.045, 0.92 + d * 0.6 * -1), (x + d, y + s * w / 2, z + 0.46 + d * 0.3 * -1), trim)
        box((0.36, 0.04, 0.04), (x, y + s * w / 2, z + 0.1), trim)
    for i in range(5):
        box((0.115, w + 0.16, 0.018), (x - 0.21 + i * 0.105, y, z + 0.985 - i * 0.027), roof, tilt=(0, 0.27))
    for d in (-0.1, 0.1):
        box((0.04, w, 0.03), (x + d, y, z + 0.115), trim)
    row, zz = 0, z + 0.18
    while zz < z + 0.74:
        yy = y - w / 2 + 0.09 + (row % 2) * 0.05
        while yy < y + w / 2 - 0.07:
            r = rng.uniform(0.042, 0.056)
            q = rng.normal() * 0.015
            logs((x - 0.14, yy, zz + rng.normal() * 0.004), (x + 0.15 + q, yy, zz + rng.normal() * 0.004), r, log, cut, 12)
            yy += 0.108
        zz += 0.092
        row += 1

    # Watering can
    x, y = -5.62, 1.12
    z = h(x, y)
    lathe([(0.075, 0), (0.08, 0.01), (0.075, 0.15), (0.05, 0.17), (0.045, 0.165), (0.001, 0.14)], (x, y, z), tin, 16)
    tube([(x + 0.05, y - 0.05, z + 0.05), (x + 0.12, y - 0.11, z + 0.13), (x + 0.16, y - 0.15, z + 0.2)], [0.017, 0.013, 0.011], tin, 8)
    lathe([(0.012, 0), (0.03, 0.03), (0.001, 0.036)], (x + 0.155, y - 0.145, z + 0.19), tin, 10, turn=-0.75, tilt=(0, 0.8))
    a = np.linspace(-0.3, math.pi + 0.1, 9)
    tube(np.stack([x - 0.03 - np.sin(a) * 0.075, y + 0.03 + np.sin(a) * 0.075, z + 0.115 - np.cos(a) * 0.075], 1), 0.008, tin, 6)

    # Bird bath
    x, y = -4.62, 0.62
    z = h(x, y)
    lathe([(0.14, 0), (0.14, 0.03), (0.1, 0.05), (0.055, 0.09), (0.045, 0.3), (0.07, 0.38), (0.19, 0.43), (0.225, 0.475), (0.21, 0.485), (0.17, 0.455)], (x, y, z), flag, 22)
    lathe([(0.185, 0), (0.001, 0.0)], (x, y, z + 0.464), water, 22)
    bird((x - 0.02, y + 0.2, z + 0.485), 2.3, material("robin", "#6f5540", "#8a6d54", 10, vary=0, round_edge=0), material("breast", "#d9793f", "#e79255", 10, vary=0, round_edge=0), bronze)
    tuft(x - 0.13, y + 0.1, z - 0.02, 5, 0.2, CELLS["daisy"], 0.05, sway=0.4)
    tuft(x + 0.05, y - 0.15, z - 0.02, 5, 0.19, CELLS["daisy"], 0.05, sway=0.4)

    # Birdhouse on the fence
    x, y, z = BACK + 0.09, 4.42, 1.16
    box((0.13, 0.15, 0.17), (x, y, z + 0.09), white)
    for s in (-1, 1):
        box((0.19, 0.125, 0.014), (x + 0.012, y + s * 0.045, z + 0.215), roof, tilt=(-s * 0.72, 0))
    piece([(x + 0.0655, y, z + 0.16), (x + 0.0655, y - 0.074, z + 0.174), (x + 0.0655, y, z + 0.24), (x + 0.0655, y + 0.074, z + 0.174)], [(0, 1, 2, 3)][:1], white)
    lathe([(0.022, 0), (0.001, 0.0)], (x + 0.067, y, z + 0.12), shade, 12, False, 1, 0, (0, math.pi / 2))
    tube([(x + 0.06, y, z + 0.07), (x + 0.11, y, z + 0.07)], 0.006, trim, 6)

    # Pots and lanterns on the deck
    def pot(x, y, r, cell, n, size, tint="#ffffff"):
        lathe([(0.62 * r, 0), (0.9 * r, 1.45 * r), (r, 1.45 * r), (r, 1.7 * r), (0.85 * r, 1.7 * r), (0.8 * r, 1.5 * r)], (x, y, -0.015), clay, 18)
        lathe([(0.85 * r, 0), (0.001, 0.02)], (x, y, -0.015 + 1.52 * r), soil, 14, True, 0.7)
        return -0.015 + 1.5 * r

    z = pot(-3.42, 2.98, 0.14, 0, 0, 0)
    leafy((-3.42, 2.98, z + 0.14), (0.17, 0.17, 0.16), 90, 0.14, CELLS["bright"], core=shade, lumps=3, sway=0.3)
    p, out = shell((-3.42, 2.98, z + 0.15), (0.17, 0.17, 0.17), 26, 0.95, 0)
    card(p, out, 0.12, CELLS["rose"], sway=0.3, face=0.6)
    z = pot(-3.2, 3.32, 0.11, 0, 0, 0)
    tuft(-3.2, 3.32, z, 14, 0.36, CELLS["lavender"], 0.035)
    z = pot(-3.3, -0.62, 0.15, 0, 0, 0)
    tuft(-3.3, -0.62, z, 14, 0.42, CELLS["hosta"], 0.04, sway=0.3)
    lantern((-3.5, 2.62, -0.015), bronze, lamp, 1.15)
    lantern((-3.58, 0.05, -0.015), bronze, lamp, 1.0)

    # Little lights along the path
    for x, y in ((-3.72, 3.72), (-4.52, 4.12), (-3.94, 4.78)):
        z = h(x, y)
        tube([(x, y, z - 0.03), (x, y, z + 0.17)], 0.008, bronze, 6)
        lathe([(0.02, 0), (0.026, 0.045)], (x, y, z + 0.165), lamp, 10)
        lathe([(0.046, 0), (0.001, 0.03)], (x, y, z + 0.207), bronze, 12)
        light((x, y, z + 0.13), 1.3, (1, 0.72, 0.4), 0.03)
        glows.append((x, y, z + 0.18, 0.16))

    # The garden's tree shades the corner
    tree((-5.42, 4.3, h(-5.4, 4.3)), 2.3, bark, CELLS["twig"], 760, 0.34, 11, 0.075)

    # Lights hang from post to post, and across to the house
    wires = [((BACK + 0.02, -0.95, high), (BACK + 0.02, 3.2, high), 0.36, 15), ((BACK + 0.02, 3.2, high), (BACK + 0.02, SIDE, high), 0.26, 9),
             ((BACK + 0.02, SIDE, high), (FRONT + 0.05, SIDE, high), 0.3, 11), ((BACK + 0.02, 0.95 + 2.25, high), (FRONT, 0.4, 2.62), 0.62, 14)]
    for p, q, sag, n in wires:
        t = np.linspace(0, 1, 21)[:, None]
        line = np.array(p) + (np.array(q) - np.array(p)) * t - UP * sag * 4 * t * (1 - t)
        tube(line, 0.005, bronze, 4, 0.3)
        for k in np.linspace(0, 1, n + 2)[1:-1]:
            c = np.array(p) + (np.array(q) - np.array(p)) * k - UP * sag * 4 * k * (1 - k)
            lathe([(0.012, 0), (0.012, -0.022)], c, bronze, 7, share=0.8)
            lathe([(0.012, -0.02), (0.027, -0.045), (0.022, -0.068), (0.001, -0.078)], c, lamp, 9, share=0.8)
            glows.append((c[0], c[1], c[2] - 0.05, 0.17))
        for k in np.linspace(0, 1, n + 2)[1:-1:3]:
            c = np.array(p) + (np.array(q) - np.array(p)) * k - UP * (sag * 4 * k * (1 - k) + 0.12)
            light(c, 4.2, (1, 0.72, 0.4), 0.05)

    # Hedges and trees beyond the fence fill the view when the room is tipped low
    for y in np.arange(-1.2, 7, 0.75):
        leafy((-7.2 + rng.normal() * 0.08, y, 0.62 + rng.normal() * 0.08), (0.42, 0.55, 0.85), 120, 0.36, CELLS["glossy"], core=shade, lumps=3, top=-0.2, sway=0.2)
    for x in (-6.9, -6.2, -5.5, -3.1):
        leafy((x, 6.35, 0.6 + rng.normal() * 0.08), (0.5, 0.42, 0.8), 110, 0.34, CELLS["glossy"], core=shade, lumps=3, top=-0.2, sway=0.2)
    # Bushes along the path behind the gate
    for x, y in ((-5.15, 7.1), (-3.5, 7.0), (-5.0, 7.9), (-3.7, 8.0), (-4.4, 8.9), (-6.2, 7.6), (-2.6, 7.4)):
        leafy((x, y, 0.45), (0.5, 0.45, 0.62), 110, 0.34, CELLS["twig"] if x < -4.4 else CELLS["glossy"], core=shade, lumps=3, top=-0.2, sway=0.2)
    for i, (x, y, t) in enumerate([(-9.0, 1.2, 3.7), (-8.8, 4.4, 4.0), (-8.5, 7.6, 3.6), (-5.4, 8.6, 3.8), (-3.2, 9.4, 3.6), (-9.3, -1.9, 3.8), (-10.8, 9.5, 4.2)]):
        tree((x, y, GROUND), t, bark, CELLS["twig"] if i % 2 else [*CELLS["twig"], *CELLS["bright"]], 330, 0.62, 30 + i, 0.12, 0.2)

    # Where grass grows: not on paths, paving or beds
    def grassy(x, y):
        ok = (x < -3.76) | (y > 3.62)
        ok &= ~((x > -4.02) & (np.abs(y - 2.4) < 0.48))
        ok &= np.hypot(x - pit[0], y - pit[1]) > 0.89
        ok &= (x > wall_x(y) + 0.09) | (y < BED - 0.1)
        ok &= x > BACK + 0.04
        ok &= ~((y > 4.86) & (x < gate[0] - 0.12))
        ok &= y < SIDE - 0.05
        ok &= ~((np.abs(x + 6.2) < 0.2) & (np.abs(y - 0.62) < 0.6))
        for px, py in path:
            ok &= np.hypot((x - px) / 0.225, (y - py) / 0.2) > 1
        return ok

    n = int(30000)
    p = np.stack([rng.uniform(BACK, FRONT, n), rng.uniform(NEAR, SIDE, n)], 1)
    p = p[grassy(p[:, 0], p[:, 1])]
    grass = np.c_[p, height(p[:, 0], p[:, 1])]
    return pictures, grass


def raked(m, stones, width=0.078):
    """Presses the lines of a rake into a gravel material: straight ones, and rings around the stones."""
    nt = m.node_tree
    n, link = nt.nodes, nt.links.new

    def maths(kind, a, b=None, c=None):
        node = n.new("ShaderNodeMath")
        node.operation = kind
        for i, v in enumerate((a, b, c)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                node.inputs[i].default_value = v
            else:
                link(v, node.inputs[i])
        return node.outputs[0]

    at = n.new("ShaderNodeSeparateXYZ")
    link(n.new("ShaderNodeNewGeometry").outputs["Position"], at.inputs[0])
    x, y = at.outputs[0], at.outputs[1]
    value = x
    for sx, sy, reach in stones:
        dx, dy = maths("SUBTRACT", x, sx), maths("SUBTRACT", y, sy)
        far = maths("SQRT", maths("ADD", maths("MULTIPLY", dx, dx), maths("MULTIPLY", dy, dy)))
        near = maths("LESS_THAN", far, reach)
        value = maths("ADD", maths("MULTIPLY", far, near), maths("MULTIPLY", value, maths("SUBTRACT", 1.0, near)))
    wave = maths("SINE", maths("MULTIPLY", value, 2 * math.pi / width))
    b = n["Principled BSDF"]
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 1
    bump.inputs["Distance"].default_value = 0.013
    link(wave, bump.inputs["Height"])
    old = b.inputs["Normal"].links[0].from_socket
    link(old, bump.inputs["Normal"])
    link(bump.outputs[0], b.inputs["Normal"])
    shade = n.new("ShaderNodeVectorMath")
    shade.operation = "SCALE"
    link(b.inputs["Base Color"].links[0].from_socket, shade.inputs[0])
    link(maths("ADD", 0.92, maths("MULTIPLY", wave, 0.09)), shade.inputs["Scale"])
    link(shade.outputs[0], b.inputs["Base Color"])


def japanese():
    BACK, SIDE = -6.45, 5.5
    moss = material("moss", "#3f5f22", "#6f8c38", 5, 0.8, 60, vary=0, round_edge=0)
    gravel = material("gravel", "#b9ae97", "#d9cfba", 90, 0.4, 160, vary=0, round_edge=0)
    stone = material("stone", "#6a6a63", "#a09f94", 5, 0.7, 24, vary=0.14, round_edge=0.012)
    wet = material("wet", "#4e5250", "#7b7f78", 5, 0.6, 24, vary=0.16, round_edge=0.01)
    slab = material("slab", "#7f7d74", "#aaa79b", 4, 0.5, 30, vary=0.1, round_edge=0.012)
    cedar = material("cedar", "#6d472e", "#946544", 4, 0.3, 22, (0.6, 7, 7), 0.08)
    floor = material("floor", "#a0713f", "#c49358", 3, 0.2, 26, (0.5, 8, 8), 0.08)
    reed = material("reed", "#b59757", "#dcc384", 6, 0.25, 30, (0.5, 5, 5), 0.13, round_edge=0.02)
    cane = material("cane", "#a58a48", "#c8ae68", 4, 0.15, 20, (0.6, 4, 4), 0.1, round_edge=0)
    stalk = material("stalk", "#5f8236", "#8ea650", 3, 0.1, 20, vary=0.14, round_edge=0)
    bark = material("bark", "#4a382c", "#7a6250", 9, 0.8, 26, (0.4, 2, 2), 0.05, round_edge=0)
    red = material("red", "#9c4431", "#b65b42", 5, 0.15, 24, (0.6, 5, 5), 0.05)
    cloth = material("cloth", "#b2432f", "#c9563d", 40, 0.25, 90, vary=0.03, round_edge=0)
    paper = material("paper", "#d8c69f", "#e6d7b4", 8, vary=0.02, round_edge=0)
    clay = material("clay", "#4f6b66", "#6d8a80", 9, 0.1, vary=0.05, round_edge=0)
    mud = material("mud", "#39443a", "#5d6650", 7, 0.6, 30, vary=0, round_edge=0)
    shingle = material("shingle", "#5a4638", "#7c6250", 6, 0.3, 24, (0.6, 5, 5), 0.14)
    shade = material("shade", "#1d3214", "#2c481c", 9, vary=0.1, round_edge=0)
    lamp = material("lamp", "#ffe2ab", "#fff0cf", 4, vary=0, emit=("#ffb45c", 2.2), round_edge=0)

    reds = ["#c4301c", "#dd4a22", "#b2261c", "#e96a2c"]
    pictures = [
        maple(reds), maple(["#d2401f", "#ea7430", "#c4301c"], 27, 0.16),
        maple(["#e39a34", "#efb548", "#dd8128", "#e8a83c"], 26, 0.165),
        twig(0.13, 0.075, ["#2f5a24", "#42702e", "#568238"], branches=8, per=6),
        blossom(["#f0b2c0", "#f8d5da", "#e895aa"], ["#2f5a24", "#466f30"], 11, "#f2c14a", 0.09, 6),
        bamboo_spray(),
        fern(), pine(),
        tall_grass(("#5d8038", "#7c9c4a", "#94ac58"), plumes=0, count=70),
        one_leaf("#d8451f"),
        broad_leaves(("#4d7d3a", "#6b9a4a"), 15, "#8fb25c"),
        tall_grass(("#6f8f45", "#93a95a", "#b0b870"), "#eadfc6", 60, 9),
    ]
    MAPLE, GOLDEN, GLOSSY, CAMELLIA, BAMBOO, FERN, PINE, SEDGE, LEAF, HOSTA, PLUME = [0, 1], 2, 3, 4, 5, 6, 7, 8, 9, 10, 11

    def height(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        t = np.clip((x + 4.9) / -1.3, 0, 1)
        return GROUND + 0.17 * t * t * (3 - 2 * t) * (1 + 0.25 * np.sin(y * 1.9 + 0.5))

    h = lambda x, y: float(height(x, y))

    # The pond: long and winding, with a bridge at its far end
    centre, half = np.array([-5.12, 2.85]), np.array([0.66, 1.28])
    shape = lambda t: 1 + 0.11 * np.sin(2 * t + 0.6) + 0.08 * np.sin(3 * t + 2)
    def pond_at(t, k=1.0):
        return centre + np.stack([np.cos(t), np.sin(t)], -1) * half * (shape(t) * k)[..., None]
    def outside(x, y, k=1.0):
        dx, dy = (np.asarray(x) - centre[0]) / half[0], (np.asarray(y) - centre[1]) / half[1]
        return np.hypot(dx, dy) > shape(np.arctan2(dy, dx)) * k
    level = GROUND + 0.02
    ring = np.linspace(0, 2 * np.pi, 48, endpoint=False)

    stones = [(-4.0, 3.72, 0.62), (-4.12, 0.55, 0.66)]
    raked(gravel, stones)
    edge = lambda y: -4.33 + 0.2 * np.sin(np.asarray(y) * 1.5 + 0.6) + 0.07 * np.sin(np.asarray(y) * 4.1)
    ys = np.linspace(NEAR, SIDE + 0.1, 120)
    # Gravel reaches under the moss, whose edge then hides the seam
    surface(np.linspace(-4.75, FRONT, 12), np.linspace(NEAR, SIDE + 0.1, 24), lambda x, y: np.full(np.shape(x), GROUND), gravel, 0.95,
            lambda x, y: bool(outside(x, y, 0.9)))
    v, f = [], []
    steps = np.linspace(0, 1, 22)
    for y in ys:
        for t in steps:
            x = float(edge(y)) + (BACK - float(edge(y))) * t
            v.append((x, y, h(x, y) + (0.02 if t > 0 else -0.01)))
    for i in range(len(ys) - 1):
        for j in range(len(steps) - 1):
            q = [i * 22 + j, (i + 1) * 22 + j, (i + 1) * 22 + j + 1, i * 22 + j + 1]
            c = np.mean([v[k] for k in q], 0)
            if outside(c[0], c[1], 1.0):
                f.append(tuple(q))
    piece(v, f, moss, None, True, 0.5, np.array(v))
    surface(np.linspace(-15, BACK, 14), np.linspace(NEAR, 18, 24), lambda x, y: np.full(np.shape(x), GROUND + 0.05), moss, 0.05)
    surface(np.linspace(BACK, FRONT + 0.3, 9), np.linspace(SIDE + 0.1, 18, 18), lambda x, y: np.full(np.shape(x), GROUND + 0.05), moss, 0.05)

    # The bank slopes from the moss down to the water, all the way round
    banks = []
    for k, low in ((1.34, 0.012), (1.16, 0.014), (1.06, None), (0.99, None)):
        p = pond_at(ring, k)
        z = height(p[:, 0], p[:, 1]) + low if low else np.full(48, GROUND + (0.035 if k > 1 else -0.03))
        banks.append(np.c_[p, z])
    v = np.concatenate(banks)
    piece(v, [(i * 48 + j, i * 48 + (j + 1) % 48, (i + 1) * 48 + (j + 1) % 48, (i + 1) * 48 + j) for i in range(3) for j in range(48)], moss, None, True, 0.6, v.copy())

    # Its bed, seen through the water, and the stones around it
    bowl = [np.c_[pond_at(ring, k), np.full(48, z)] for k, z in ((1.08, GROUND + 0.05), (0.98, GROUND - 0.08), (0.8, GROUND - 0.19), (0.4, GROUND - 0.23))]
    v = np.concatenate(bowl + [np.array([[*centre, GROUND - 0.24]])])
    f = [(i * 48 + j, i * 48 + (j + 1) % 48, (i + 1) * 48 + (j + 1) % 48, (i + 1) * 48 + j) for i in range(3) for j in range(48)] + [(144 + j, 144 + (j + 1) % 48, 192) for j in range(48)]
    piece(v, f, mud, None, True, 0.6, v.copy())
    for _ in range(26):
        t = rng.random() * 6.28
        p = pond_at(np.array([t]), rng.uniform(0.35, 0.9))[0]
        rock((*p, GROUND - 0.2), rng.uniform(0.04, 0.085), wet, 0.6, 0.5)
    pool(pond_at(ring, 1.03), level, "#17413c", "#8fa25c", koi=7)
    t = 0.0
    bridge = 3.72
    while t < 2 * np.pi - 0.05:
        r = rng.uniform(0.075, 0.135)
        p = pond_at(np.array([t]), 1.07)[0]
        if abs(p[1] - bridge) > 0.3 or rng.random() < 0.4:
            rock((*p, GROUND + 0.035), r, stone if rng.random() < 0.6 else wet, 0.72, squash=(1, rng.uniform(0.85, 1.25)))
        t += r * 1.85 / math.hypot(half[0] * math.sin(t), half[1] * math.cos(t))
    for t, r, flat in ((2.6, 0.24, 1.0), (2.25, 0.17, 0.8), (-0.9, 0.2, 0.75)):
        rock((*pond_at(np.array([t]), 1.2)[0], GROUND + 0.08), r, stone, flat)
    # Lily pads
    for t, k, r in ((-1.9, 0.62, 0.085), (-1.65, 0.72, 0.06), (-2.1, 0.8, 0.065), (0.35, 0.72, 0.07), (0.6, 0.62, 0.055)):
        p = pond_at(np.array([t]), k)[0]
        a = np.linspace(0.25, 2 * np.pi - 0.25, 14) + rng.random() * 6
        piece([(0, 0, 0), *[(r * math.cos(q), r * math.sin(q), 0.004) for q in a]], [(0, i + 1, i + 2) for i in range(13)], stalk, place((*p, level + 0.006)), share=1.2)

    # An arched bridge
    span = np.linspace(-1, 1, 23)
    arch = lambda s: GROUND + 0.06 + 0.24 * (1 - s * s)
    bx = lambda s: centre[0] + 0.02 + s * 0.98
    for i in range(22):
        s = (span[i] + span[i + 1]) / 2
        slope = math.atan2(arch(span[i + 1]) - arch(span[i]), bx(span[i + 1]) - bx(span[i]))
        box((0.086, 0.5, 0.022), (bx(s), bridge, arch(s)), red, tilt=(0, -slope))
    for side in (-1, 1):
        y = bridge + side * 0.255
        beam = np.array([(bx(s), y, arch(s) - 0.045) for s in span[::2]])
        tube(beam, 0.03, red, 5, 0.8)
        rail = np.array([(bx(s) * 1.0, y, arch(s) + 0.3) for s in np.linspace(-0.92, 0.92, 11)])
        tube(rail, 0.02, red, 6, 0.9)
        tube(rail - [0, 0, 0.13], 0.012, red, 5, 0.8)
        for s in (-0.92, -0.46, 0, 0.46, 0.92):
            tall = 0.4 if abs(s) > 0.9 else 0.31
            box((0.04, 0.04, tall), (bx(s), y, arch(s) + tall / 2 - 0.03), red)
            if tall > 0.35:
                lathe([(0.026, 0), (0.032, 0.02), (0.02, 0.045), (0.001, 0.055)], (bx(s), y, arch(s) + tall - 0.03), cedar, 10)

    # Verandah along the window, with a stepping stone
    for i in range(5):
        x = FRONT - 0.075 - i * 0.15
        joint = [0.9, -0.4, 1.9, 0.2, 1.3][i]
        for a, b in ((NEAR, joint), (joint, 3.35)):
            box((0.146, b - a - 0.004, 0.03), (x, (a + b) / 2, 0.0), floor)
    box((0.04, 5.05, 0.05), (-3.71, 0.825, -0.035), cedar)
    for y in np.arange(-1.4, 3.4, 0.95):
        box((0.06, 0.06, 0.08), (-3.68, y, -0.07), cedar)
    rock((-3.92, 1.95, GROUND + 0.02), 0.27, slab, 0.2, squash=(0.62, 1.25))

    # Stepping stones to the bridge and to the gate
    for x, y in ((-3.98, 2.5), (-4.02, 3.02), (-4.05, 4.42), (-4.24, 4.9), (-4.36, 5.36), (-4.4, 5.85)):
        r = rng.uniform(0.17, 0.21)
        lathe([(r, -0.02), (r * 1.03, 0.02), (r * 0.94, 0.036), (0.001, 0.038)], (x, y, h(x, y) + 0.004), slab, 11, False, 1, rng.random() * 6, squash=(1, rng.uniform(0.78, 0.95)))

    # Stones standing in the gravel, each with a collar of moss
    for (x, y, _), group in zip(stones, ([(0, 0, 0.25, 1.05), (0.2, 0.2, 0.15, 0.7)], [(0, 0, 0.23, 0.9), (-0.2, 0.17, 0.17, 1.3), (0.12, -0.2, 0.11, 0.6)])):
        for dx, dy, r, flat in group:
            rock((x + dx, y + dy, GROUND + r * flat * 0.45), r, stone, flat, 1.2)
        a = np.linspace(0, 2 * np.pi, 20, endpoint=False)
        k = 0.36 + 0.05 * np.sin(a * 3 + x)
        piece([(x, y, GROUND + 0.03), *[(x + math.cos(q) * w, y + math.sin(q) * w, GROUND + 0.004) for q, w in zip(a, k)]], [(0, i + 1, (i + 1) % 20 + 1) for i in range(20)], moss, None, True, 0.8)

    # Stone lantern behind the water
    x, y = -5.98, 2.62
    z = h(x, y)
    lathe([(0.21, 0), (0.21, 0.07), (0.13, 0.11), (0.08, 0.15), (0.075, 0.44), (0.12, 0.49), (0.2, 0.53), (0.2, 0.59), (0.001, 0.59)][:9], (x, y, z), stone, 6, False)
    lathe([(0.085, 0), (0.085, 0.17)], (x, y, z + 0.59), lamp, 6, False)
    for i in range(6):
        a = i * math.pi / 3
        box((0.045, 0.045, 0.18), (x + math.cos(a) * 0.115, y + math.sin(a) * 0.115, z + 0.68), stone, a)
    lathe([(0.12, -0.02), (0.31, -0.02), (0.32, 0.025), (0.17, 0.11), (0.06, 0.16), (0.05, 0.18), (0.07, 0.22), (0.05, 0.27), (0.001, 0.31)], (x, y, z + 0.79), stone, 6, False)
    light((x, y, z + 0.68), 16, (1, 0.6, 0.27), 0.06)
    light((x + 0.35, y - 0.25, z + 0.5), 11, (1, 0.6, 0.27), 0.1)
    glows.append((x, y, z + 0.68, 0.5))

    # Water basin with a bamboo spout
    x, y = -5.72, 1.12
    z = h(x, y)
    lathe([(0.2, -0.02), (0.235, 0.1), (0.23, 0.25), (0.2, 0.285), (0.155, 0.285), (0.14, 0.22)], (x, y, z), stone, 14)
    pool([(x + math.cos(a) * 0.15, y + math.sin(a) * 0.15) for a in np.linspace(0, 2 * np.pi, 20, endpoint=False)], z + 0.265, "#24504a", "#c9b27c", ripple=(x + 0.02, y))
    tube([(x - 0.33, y + 0.12, z), (x - 0.33, y + 0.12, z + 0.62)], 0.032, cane, 8, 0.8)
    tube([(x - 0.4, y + 0.15, z + 0.56), (x - 0.06, y + 0.02, z + 0.47)], 0.021, cane, 8, 1)
    falls.append([x - 0.06, z + 0.465, -(y + 0.02), 0.07, -0.01, 0.2, 0.016])
    tube([(x - 0.12, y - 0.2, z + 0.3), (x + 0.2, y + 0.08, z + 0.3)], 0.007, cane, 5)
    lathe([(0.032, 0), (0.034, 0.05), (0.028, 0.05), (0.026, 0.01)], (x + 0.2, y + 0.08, z + 0.285), cane, 9)
    for dx, dy, r in ((0.27, -0.12, 0.11), (0.25, 0.2, 0.09), (-0.02, 0.32, 0.12), (0.05, -0.33, 0.13)):
        rock((x + dx, y + dy, z + 0.03), r, stone, 0.7)

    # Woven reed fence in a timber frame
    top = 1.17
    def reeds(p0, p1, skip=None):
        p0, p1 = np.array(p0), np.array(p1)
        length = np.linalg.norm(p1 - p0)
        d = (p1 - p0) / length
        turn = math.atan2(d[1], d[0])
        n = int(length / 0.062)
        for i in range(n):
            c = p0 + d * (i + 0.5) * length / n
            if skip and skip[0] < c[0] < skip[1]:
                continue
            box((length / n - 0.003, 0.03, top - 0.03 - GROUND), (*c, (top - 0.03 + GROUND) / 2), reed, turn, share=0.75)

    gate = (-4.82, -3.94)
    reeds((BACK, NEAR), (BACK, SIDE))
    reeds((BACK, SIDE), (FRONT + 0.2, SIDE), gate)
    for z in (0.3, 0.88):
        for a, b in ((NEAR, 1.9), (1.9, SIDE)):
            box((0.035, b - a, 0.055), (BACK + 0.03, (a + b) / 2, z), cane)
        for a, b in ((BACK, gate[0]), (gate[1], FRONT + 0.2)):
            box((b - a, 0.035, 0.055), ((a + b) / 2, SIDE - 0.03, z), cane)
    for a, b in ((NEAR, 1.9), (1.9, SIDE)):
        box((0.16, b - a, 0.035), (BACK, (a + b) / 2, top), cedar)
    for a, b in ((BACK, gate[0]), (gate[1], FRONT + 0.2)):
        box((b - a, 0.16, 0.035), ((a + b) / 2, SIDE, top), cedar)
    for x, y in ((BACK, -0.6), (BACK, 1.9), (BACK, 3.95), (BACK, SIDE), (FRONT, SIDE)):
        box((0.11, 0.11, top + 0.1 - GROUND), (x, y, (top + 0.1 + GROUND) / 2), cedar)

    # A roofed gate with a lattice door
    mid = sum(gate) / 2
    for x in gate:
        box((0.1, 0.1, 1.85), (x, SIDE, GROUND + 0.92), cedar)
    box((1.3, 0.09, 0.1), (mid, SIDE, GROUND + 1.72), cedar)
    box((1.1, 0.07, 0.07), (mid, SIDE, GROUND + 1.5), cedar)
    for s in (-1, 1):
        for i in range(5):
            box((1.55, 0.13, 0.024), (mid, SIDE + s * (0.045 + i * 0.098), GROUND + 2.06 - i * 0.052), shingle, tilt=(-s * 0.44, 0))
    box((1.62, 0.09, 0.06), (mid, SIDE, GROUND + 2.1), cedar)
    w = gate[1] - gate[0] - 0.1
    box((gate[1] - gate[0], 0.2, 0.17), (mid, SIDE + 0.02, GROUND + 0.055), slab)
    box((w, 0.02, 1.2), (mid, SIDE + 0.01, GROUND + 0.74), paper)
    for i in range(7):
        box((0.02 if 0 < i < 6 else 0.05, 0.03, 1.24), (gate[0] + 0.05 + i * w / 6, SIDE - 0.012, GROUND + 0.74), cedar)
    for z in (0.14, 0.44, 0.74, 1.04, 1.34):
        box((w, 0.03, 0.05 if z in (0.14, 1.34) else 0.02), (mid, SIDE - 0.014, GROUND + z), cedar)
    light((mid, SIDE - 0.35, 1.35), 5, (1, 0.66, 0.34), 0.08)

    # A tea bench under a paper umbrella
    x, y = -5.45, 0.02
    z = h(x, y)
    box((0.46, 1.15, 0.045), (x, y, z + 0.3), cedar)
    for s in (-1, 1):
        for d in (-1, 1):
            box((0.05, 0.05, 0.29), (x + d * 0.17, y + s * 0.46, z + 0.14), cedar)
    box((0.49, 0.94, 0.016), (x, y, z + 0.331), cloth)
    box((0.014, 0.94, 0.13), (x + 0.244, y, z + 0.27), cloth)
    box((0.2, 0.28, 0.014), (x + 0.02, y + 0.16, z + 0.347), cedar)
    lathe([(0.045, 0), (0.066, 0.03), (0.062, 0.06), (0.03, 0.08), (0.012, 0.085), (0.014, 0.1), (0.001, 0.104)], (x + 0.0, y + 0.12, z + 0.354), clay, 14)
    tube([(x + 0.05, y + 0.1, z + 0.385), (x + 0.1, y + 0.075, z + 0.425)], [0.013, 0.008], clay, 6)
    for dx, dy in ((0.08, 0.2), (-0.02, 0.25)):
        lathe([(0.018, 0), (0.027, 0.035), (0.023, 0.035), (0.015, 0.008)], (x + dx, y + dy, z + 0.354), clay, 10)
    tube([(x - 0.3, y - 0.2, z), (x - 0.3, y - 0.2, z + 1.52)], 0.017, cane, 7)
    a0 = 24
    for r0, r1, z0, z1, m in ((0.001, 0.2, 1.62, 1.575, red), (0.2, 0.62, 1.575, 1.43, paper), (0.62, 0.72, 1.43, 1.38, red)):
        lathe([(r1, z1), (r0, z0)], (x - 0.3, y - 0.2, z), m, a0, False)
        lathe([(r0, z0 - 0.012), (r1, z1 - 0.012)], (x - 0.3, y - 0.2, z), m, a0, False)
    lathe([(0.02, 0), (0.024, 0.03), (0.001, 0.06)], (x - 0.3, y - 0.2, z + 1.61), cedar, 8)

    # Low paper lamps
    for x, y in ((-4.5, 1.5), (-3.86, 4.75), (-4.62, 4.55), (-5.0, 0.62), (-4.36, 3.18)):
        z = h(x, y)
        box((0.1, 0.1, 0.13), (x, y, z + 0.065), cedar)
        box((0.085, 0.085, 0.13), (x, y, z + 0.19), lamp)
        box((0.14, 0.14, 0.02), (x, y, z + 0.265), cedar)
        light((x + 0.1, y - 0.1, z + 0.2), 4.6, (1, 0.62, 0.3), 0.05)
        glows.append((x, y, z + 0.19, 0.3))
    light((-3.95, 1.2, GROUND + 0.1), 8, (1, 0.68, 0.4), 0.08)
    lantern((-3.42, 2.72, 0.015), cedar, lamp, 1.1)
    lantern((-3.45, 0.1, 0.015), cedar, lamp, 1.0)
    light((-5.75, 3.85, GROUND + 0.35), 15, (1, 0.68, 0.4), 0.08)

    # Maples: a young one near the glass, and an old spreading one behind the bridge
    tree((-4.45, 0.78, GROUND), 1.72, bark, MAPLE, 330, 0.23, 6, 0.045, 0.7, 0.82, 0.08, 0.42)
    tree((-5.92, 4.35, h(-5.9, 4.3)), 1.3, bark, GOLDEN, 560, 0.25, 14, 0.075, 0.6, 1.25, -0.06, 0.4)
    n = 260
    p = np.stack([rng.uniform(-6.2, -3.75, n), rng.uniform(0.2, 5.2, n)], 1)
    near = np.minimum(np.hypot(p[:, 0] + 4.42, p[:, 1] - 0.78), np.hypot(p[:, 0] + 5.8, p[:, 1] - 4.3))
    p = p[(rng.random(n) > near / 1.5) & outside(p[:, 0], p[:, 1], 1.25)]
    fallen(np.c_[p, height(p[:, 0], p[:, 1]) + 0.032], 0.062, LEAF)
    p = pond_at(rng.random(12) * 6.28, 1.0) * 0 + centre + rng.normal(size=(12, 2)) * half * 0.42
    fallen(np.c_[p, np.full(12, level + 0.008)], 0.055, LEAF)
    extra["drift"] = dict(cell=LEAF, count=12, size=0.055, at=[-4.75, 1.75, -2.4], reach=[1.1, 1.9], ground=round(GROUND + 0.04, 3))

    # Clipped bushes, ferns and grasses
    def bush(x, y, r, cell, n=150):
        leafy((x, y, h(x, y) + r * 0.62), (r, r * 1.08, r * 0.8), n, 0.15, cell, core=shade, lumps=4, sway=0.15)

    bush(-6.12, 1.86, 0.27, CAMELLIA, 200)
    bush(-6.18, 3.32, 0.24, GLOSSY)
    bush(-6.08, 5.12, 0.28, GLOSSY, 180)
    bush(-5.45, 5.18, 0.24, CAMELLIA, 170)
    bush(-6.15, 0.62, 0.24, GLOSSY)
    bush(-3.55, 5.15, 0.24, CAMELLIA, 170)
    for x, y, n, size, cell in ((-5.85, 1.62, 12, 0.36, FERN), (-6.0, 3.0, 12, 0.36, FERN), (-6.1, 3.72, 12, 0.34, FERN), (-5.72, 4.95, 10, 0.32, FERN), (-4.98, 5.2, 12, 0.38, SEDGE),
                                (-4.42, 2.1, 9, 0.3, SEDGE), (-4.4, 3.45, 9, 0.28, SEDGE), (-5.8, 2.22, 12, 0.34, SEDGE), (-4.3, 1.55, 8, 0.24, HOSTA), (-5.55, 1.45, 9, 0.28, HOSTA),
                                (-6.22, 2.3, 10, 0.62, PLUME), (-6.25, 4.75, 12, 0.72, PLUME), (-3.3, 5.25, 12, 0.7, PLUME), (-4.75, 4.35, 8, 0.24, SEDGE), (-6.2, -0.75, 12, 0.7, PLUME), (-5.35, 0.88, 9, 0.26, HOSTA)):
        tuft(x, y, h(x, y), n, size, cell, 0.045, sway=0.5)
    # A small cloud-pruned pine in the corner by the gate
    base = np.array([-5.05, 4.72, h(-5.05, 4.72)])
    line = base + np.array([(0, 0, 0), (0.05, 0.04, 0.2), (-0.05, 0.08, 0.42), (0.06, 0.02, 0.66), (0.0, 0.06, 0.86)])
    tube(line, [0.05, 0.042, 0.034, 0.026, 0.016], bark, 8)
    for i, (dx, dy, dz, r) in enumerate(((0.2, -0.06, 0.4, 0.17), (-0.22, 0.05, 0.56, 0.18), (0.21, 0.08, 0.72, 0.16), (0.0, 0.04, 0.95, 0.19))):
        c = base + [dx, dy, dz]
        tube([line[min(4, i + 1)], c - [0, 0, 0.03]], [0.018, 0.01], bark, 5)
        leafy(c, (r, r, r * 0.42), 46, 0.13, PINE, core=shade, top=-0.15, sway=0.12)

    # Bamboo beyond the fence
    def grove(xs, ys, n, size):
        for _ in range(n):
            x, y = rng.uniform(*xs), rng.uniform(*ys)
            tall = rng.uniform(2.6, 3.8)
            lean = rng.normal(size=2) * 0.13
            t = np.linspace(0, 1, 6)[:, None]
            line = np.array([x, y, GROUND]) + np.c_[lean[0] * t ** 2 * tall * 0.5, lean[1] * t ** 2 * tall * 0.5, t * tall]
            tube(line, np.linspace(0.026, 0.014, 6), stalk, 6, 0.35)
            m = 26
            k = rng.uniform(0.25, 1, m)
            p = np.stack([np.interp(k, t[:, 0], line[:, i]) for i in range(3)], 1) + rng.normal(size=(m, 3)) * [0.17, 0.17, 0.08]
            card(p, (0.4, -0.3, 0.3), size, BAMBOO, sway=0.6, upright=True, vary=0.14)

    grove((-7.6, -6.75), (-1.4, 6.2), 46, 0.44)
    grove((-6.6, -2.6), (5.95, 6.9), 24, 0.42)
    for y in np.arange(-1.2, 7.6, 0.8):
        leafy((-8.3 + rng.normal() * 0.1, y, 0.85), (0.5, 0.6, 1.15), 130, 0.42, [GLOSSY, BAMBOO], core=shade, lumps=3, top=-0.2, sway=0.2)
    for x in np.arange(-7.4, -2.2, 0.8):
        leafy((x, 7.7 + rng.normal() * 0.1, 0.85), (0.6, 0.5, 1.15), 120, 0.42, [GLOSSY, BAMBOO], core=shade, lumps=3, top=-0.2, sway=0.2)

    # Short, dense moss
    n = 34000
    p = np.stack([rng.uniform(BACK, -3.9, n), rng.uniform(NEAR, SIDE, n)], 1)
    ok = (p[:, 0] < edge(p[:, 1]) - 0.02) & outside(p[:, 0], p[:, 1], 1.12) & (p[:, 0] > BACK + 0.03) & (p[:, 1] < SIDE - 0.04)
    for x, y in ((-4.24, 4.9), (-4.36, 5.36)):
        ok &= np.hypot(p[:, 0] - x, p[:, 1] - y) > 0.2
    p = p[ok]
    extra["grass"] = dict(root="#3a5a1e", tip="#7d9a3e", height=0.034, width=0.012)
    return pictures, np.c_[p, height(p[:, 0], p[:, 1]) + 0.018]


def mediterranean():
    BACK, SIDE = -6.45, 5.5
    tile = material("tile", "#b3623a", "#d08c5c", 5, 0.2, 30, vary=0.2, round_edge=0.008)
    grout = material("grout", "#a18a6b", "#c2ad89", 40, 0.3, 90, vary=0, round_edge=0)
    honey = material("honey", "#bb965f", "#e2c492", 5, 0.6, 22, vary=0.15, round_edge=0.022)
    mortar = material("mortar", "#8f7650", "#ab9168", 20, vary=0, round_edge=0)
    pale = material("pale", "#cdbd9f", "#ebe0c8", 6, 0.35, 26, vary=0.06, round_edge=0.012)
    clay = material("clay", "#ad5a33", "#cd8052", 8, 0.2, vary=0.08)
    teal = material("teal", "#2f7f80", "#4fa19d", 4, 0.15, 24, (0.6, 5, 5), 0.06)
    iron = material("iron", "#6b5140", "#856751", 6, vary=0.05)
    bark = material("bark", "#665241", "#96806a", 9, 0.9, 26, (0.4, 2, 2), 0.05, round_edge=0)
    lemon = material("lemon", "#f2bf27", "#ffdd55", 14, 0.1, 60, vary=0.08, round_edge=0)
    cushion = material("cushion", "#efe3c8", "#f8efda", 30, 0.2, 90, vary=0.03, round_edge=0)
    blue = material("blue", "#3f7f9e", "#5d9ab4", 30, 0.2, 90, vary=0.05, round_edge=0)
    coral = material("coral", "#d2603a", "#e57d53", 30, 0.2, 90, vary=0.05, round_edge=0)
    soil = material("soil", "#4a3626", "#6d523a", 16, 0.8, 50, vary=0, round_edge=0)
    basin = material("basin", "#4f9a9a", "#79bcb4", 12, vary=0, round_edge=0)
    ginger = material("ginger", "#d68a45", "#efb271", 7, 0.1, 60, vary=0, round_edge=0)
    dry = material("dry", "#a59a5c", "#c7b878", 4, 0.4, 40, vary=0, round_edge=0)
    shade = material("shade", "#23391f", "#33502a", 9, vary=0.1, round_edge=0)
    lamp = material("lamp", "#ffe2ab", "#fff0cf", 4, vary=0, emit=("#ffc06a", 2.8), round_edge=0)

    pinks = ["#d0247c", "#e8489a", "#c21a6c", "#f068ae"]
    pictures = [
        twig(0.15, 0.036, ["#7c9166", "#9aad82", "#b4c29c"], "#7d6a55", 8, 7, 1.0, 1.1),
        twig(0.14, 0.034, ["#6f865c", "#8fa379", "#a9b891"], "#7d6a55", 9, 7, 1.0, 1.1),
        twig(0.18, 0.092, ["#3b7a2c", "#56963a", "#76ae4a"], branches=7, per=5),
        lavender(),
        blossom(pinks, ["#4d7f33", "#6c9a42"], 30, "#f7b9d6", heart=0.1),
        blossom(pinks[1:], ["#4d7f33", "#6c9a42"], 17, "#f7b9d6", heart=0.1),
        flower_ball(0.085, "#ffffff", "#ffe9c4", count=60),
        cypress(), cypress(),
        broad_leaves(("#5c8a3c", "#7ba34c"), 19, "#93b562"),
        petals("#e8489a"),
        tall_grass(("#8f9c66", "#aab27c", "#c0c08c"), "#e8d7a8", 55, 8),
    ]
    OLIVE, CITRUS, LAVENDER, BOUGAIN, BALL, CYPRESS, LEAFY, PETAL, GRASSES = [0, 1], 2, 3, [4, 4, 5], 6, [7, 8], 9, 10, 11
    z0 = GROUND

    # Terracotta tiles, laid on the diagonal
    surface([BACK, -5, -4, FRONT], np.linspace(NEAR, SIDE, 9), lambda x, y: np.full(np.shape(x), z0 - 0.006), grout, 0.3)
    fountain = (-4.72, 2.32)
    size, turn = 0.27, math.pi / 4
    for i in range(-24, 25):
        for j in range(-24, 25):
            x = -4.7 + (i - j) * math.cos(turn) * size
            y = 1.9 + (i + j) * math.sin(turn) * size
            if not (-6.06 < x < FRONT + 0.1 and NEAR < y < SIDE - 0.02) or math.hypot(x - fountain[0], y - fountain[1]) < 0.42:
                continue
            q = size / 2 - 0.006
            z = rng.normal() * 0.0012
            piece([(-q, -q, z), (q, -q, z), (q, q, z), (-q, q, z)], [(0, 1, 2, 3)], tile, place((x, y, z0), turn), share=0.95)

    # A wall of honey-coloured stones, with an arched door in the side
    top = 1.1
    gate = (-4.86, -3.98)
    mid, half = sum(gate) / 2, (gate[1] - gate[0]) / 2
    def wall(axis, a, b):
        z = z0
        while z < top - 0.03:
            tall = min(rng.uniform(0.11, 0.17), top - z)
            if top - z - tall < 0.06:
                tall = top - z
            at = a
            while at < b - 0.01:
                w = min(rng.uniform(0.17, 0.42), b - at)
                if b - at - w < 0.1:
                    w = b - at
                out = rng.uniform(-0.012, 0.012)
                c, up = at + w / 2, z + tall / 2
                if axis:
                    box((w - 0.012, 0.24, tall - 0.012), (c, SIDE + 0.1 - out, up), honey, share=0.8)
                else:
                    box((0.24, w - 0.012, tall - 0.012), (BACK - 0.1 + out, c, up), honey, share=0.8)
                at += w
            z += tall
        if axis:
            piece([(a, SIDE + 0.002, z0), (b, SIDE + 0.002, z0), (b, SIDE + 0.002, top), (a, SIDE + 0.002, top)], [(0, 1, 2, 3)], mortar, share=0.3)
        else:
            piece([(BACK - 0.002, a, z0), (BACK - 0.002, b, z0), (BACK - 0.002, b, top), (BACK - 0.002, a, top)], [(0, 1, 2, 3)], mortar, share=0.3)
        at = a
        while at < b - 0.05:
            w = min(rng.uniform(0.34, 0.46), b - at)
            if axis:
                box((w - 0.008, 0.34, 0.055), (at + w / 2, SIDE + 0.1, top + 0.028), pale, rng.normal() * 0.01)
            else:
                box((0.34, w - 0.008, 0.055), (BACK - 0.1, at + w / 2, top + 0.028), pale, rng.normal() * 0.01)
            at += w

    wall(0, NEAR, SIDE + 0.2)
    wall(1, BACK, gate[0] - 0.24)
    wall(1, gate[1] + 0.24, FRONT + 0.2)
    spring = 1.08
    for x, s in ((gate[0], -1), (gate[1], 1)):
        z = z0
        while z < spring - 0.02:
            tall = min(0.196, spring - z)
            w = 0.24 if int((z - z0) / 0.19) % 2 else 0.2
            box((w, 0.3, tall - 0.008), (x + s * w / 2, SIDE + 0.09, z + tall / 2), pale)
            z += tall
    for i in range(11):
        a0, a1 = (np.array([i, i + 1]) / 11) * math.pi + np.array([0.012, -0.012])
        v = [(mid + math.cos(a) * r, y, spring + math.sin(a) * r) for y in (SIDE - 0.06, SIDE + 0.24) for r in (half, half + 0.2) for a in (a0, a1)]
        piece(v, [(0, 2, 3, 1), (4, 5, 7, 6), (2, 6, 7, 3), (0, 1, 5, 4), (0, 4, 6, 2), (1, 3, 7, 5)], pale)
    for i in range(7):
        w = 2 * half / 7
        x = gate[0] + (i + 0.5) * w
        t = spring + math.sqrt(max(0, half ** 2 - (abs(x - mid) + w / 2) ** 2)) + 0.02
        box((w - 0.008, 0.03, t - z0), (x, SIDE + 0.06, (t + z0) / 2), teal)
    a = np.linspace(0, math.pi, 13)
    piece([(mid, SIDE + 0.07, spring), *[(mid + math.cos(q) * (half + 0.05), SIDE + 0.07, spring + math.sin(q) * (half + 0.05)) for q in a]], [(0, i + 2, i + 1) for i in range(12)], teal, share=0.6, own=0.2)
    for z in (0.22, 0.98):
        box((2 * half - 0.04, 0.02, 0.05), (mid, SIDE + 0.036, z0 + z), iron)
    lathe([(0.035, 0), (0.035, 0.012), (0.02, 0.03), (0.001, 0.035)], (gate[1] - 0.14, SIDE + 0.04, z0 + 0.62), iron, 10, tilt=(math.pi / 2, 0))
    box((1.1, 0.34, 0.05), (mid, SIDE - 0.02, z0 + 0.02), pale)

    # Lavender behind a low kerb
    y = NEAR
    while y < SIDE - 0.1:
        w = min(rng.uniform(0.3, 0.42), SIDE - y)
        if not -0.62 < y + w / 2 < 1.12:
            box((0.11, w - 0.008, 0.13), (-6.03, y + w / 2, z0 + 0.055), pale, rng.normal() * 0.012)
        y += w
    surface([BACK, -6.25, -6.05], np.linspace(1.1, SIDE, 16), lambda x, y: z0 + 0.07 + 0.015 * np.sin(np.asarray(x) * 9 + np.asarray(y) * 7), soil, 0.5)
    box((0.4, 0.1, 0.13), (-6.24, 1.1, z0 + 0.055), pale)
    for y in np.arange(1.28, SIDE - 0.15, 0.245):
        if not 4.55 < y < 5.05:
            lavenders(-6.24 + rng.normal() * 0.03, y, z0 + 0.06, 19, 0.115, 0.4, LAVENDER)

    # The fountain
    x, y = fountain
    a8 = 8
    lathe([(0.64, 0), (0.655, 0.03), (0.6, 0.06), (0.6, 0.25), (0.66, 0.285), (0.67, 0.33), (0.65, 0.35), (0.565, 0.35), (0.55, 0.33), (0.55, 0.1)], (x, y, z0), pale, a8, False, 1.1, math.pi / 8)
    lathe([(0.55, 0.1), (0.001, 0.1)], (x, y, z0), basin, a8, False, 0.8, math.pi / 8)
    lathe([(0.15, 0.1), (0.11, 0.2), (0.075, 0.34), (0.09, 0.5), (0.075, 0.58), (0.13, 0.625), (0.3, 0.7), (0.325, 0.735), (0.31, 0.755), (0.285, 0.75), (0.24, 0.715)], (x, y, z0), pale, 24)
    lathe([(0.25, 0.71), (0.001, 0.7)], (x, y, z0), basin, 24, share=0.7)
    lathe([(0.07, 0.7), (0.05, 0.76), (0.04, 0.85), (0.075, 0.88), (0.13, 0.915), (0.14, 0.935), (0.12, 0.94), (0.03, 0.92), (0.03, 0.97), (0.045, 1.0), (0.03, 1.03), (0.001, 1.05)], (x, y, z0), pale, 18)
    ring = lambda r, n, t=0.0: [(x + math.cos(a) * r, y + math.sin(a) * r) for a in np.linspace(0, 2 * np.pi, n, endpoint=False) + t]
    pool(ring(0.556, 8, math.pi / 8), z0 + 0.275, "#2f8a8c", "#dcc79a", ripple=fountain)
    pool(ring(0.283, 24), z0 + 0.742, "#4aa3a0", "#dcc79a", ripple=fountain)
    for i in range(9):
        a = i / 9 * 2 * math.pi + 0.2
        falls.append([x + math.cos(a) * 0.31, z0 + 0.752, -(y + math.sin(a) * 0.31), math.cos(a) * 0.12, -math.sin(a) * 0.12, 0.475, 0.016])
    for i in range(6):
        a = i / 6 * 2 * math.pi
        falls.append([x + math.cos(a) * 0.125, z0 + 0.938, -(y + math.sin(a) * 0.125), math.cos(a) * 0.08, -math.sin(a) * 0.08, 0.19, 0.011])
    light((x + 0.42, y - 0.3, z0 + 0.22), 4.5, (1, 0.8, 0.55), 0.05)
    light((x - 0.35, y + 0.35, z0 + 0.22), 3.5, (1, 0.8, 0.55), 0.05)
    light((x + 0.75, y - 0.65, z0 + 0.12), 5, (1, 0.76, 0.48), 0.06)

    # Cafe table and chairs
    def cafe_chair(cx, cy, turn, pad):
        at = place((cx, cy, z0), turn)
        lathe([(0.19, 0), (0.2, 0.01), (0.19, 0.02), (0.001, 0.021)], (0, 0, 0.42), teal, 18, inside=at)
        lathe([(0.17, 0), (0.185, 0.02), (0.165, 0.042), (0.001, 0.05)], (0, 0, 0.441), pad, 18, inside=at)
        run = lambda pts, r, sides=6: tube([at @ Vector(p) for p in pts], r, teal, sides, 0.9)
        for sx, sy in ((-1, 0.13), (1, 0.13), (-1, -0.13), (1, -0.13)):
            run([(sx * 0.14, sy, 0.42), (sx * 0.18, sy * 1.5, 0)], 0.0125)
        run([(math.cos(a) * 0.18, -0.17 - 0.05 * math.sin(a), 0.42 + math.sin(a) * 0.45) for a in np.linspace(0, math.pi, 13)], 0.0135)
        run([(math.cos(a) * 0.1, -0.17 - 0.04 * math.sin(a), 0.47 + math.sin(a) * 0.29) for a in np.linspace(0, math.pi, 11)], 0.009, 5)

    tx, ty = -5.42, 3.72
    lathe([(0.35, 0), (0.365, 0.01), (0.36, 0.026), (0.001, 0.028)], (tx, ty, z0 + 0.68), teal, 28)
    tube([(tx, ty, z0 + 0.06), (tx, ty, z0 + 0.69)], 0.021, teal, 8)
    for a in (0.5, 2.6, 4.7):
        tube([(tx, ty, z0 + 0.16), (tx + math.cos(a) * 0.15, ty + math.sin(a) * 0.15, z0 + 0.09), (tx + math.cos(a) * 0.25, ty + math.sin(a) * 0.25, z0 + 0.005)], 0.013, teal, 6)
    t = z0 + 0.708
    lathe([(0.035, 0), (0.06, 0.03), (0.055, 0.09), (0.03, 0.13), (0.036, 0.16), (0.026, 0.155)], (tx - 0.1, ty + 0.08, t), cushion, 14)
    tuft(tx - 0.1, ty + 0.08, t + 0.08, 8, 0.25, LAVENDER, 0.012)
    lathe([(0.05, 0), (0.115, 0.045), (0.105, 0.045), (0.05, 0.012), (0.001, 0.012)], (tx + 0.12, ty - 0.06, t), blue, 18)
    def fruit(at, r=0.036):
        lathe([(0.001, -1.3 * r), (0.4 * r, -1.15 * r), (0.88 * r, -0.55 * r), (r, 0), (0.88 * r, 0.55 * r), (0.4 * r, 1.05 * r), (0.001, 1.2 * r)], at, lemon, 9, tilt=(rng.normal() * 0.6, rng.normal() * 0.6))
    for dx, dy, dz in ((0.09, -0.08, 0.045), (0.155, -0.075, 0.045), (0.12, -0.02, 0.045), (0.12, -0.06, 0.09)):
        fruit((tx + dx, ty + dy, t + dz))
    for dx, dy in ((0.02, 0.21), (-0.2, -0.12)):
        lathe([(0.024, 0), (0.026, 0.002), (0.005, 0.008), (0.005, 0.06), (0.028, 0.085), (0.026, 0.13), (0.022, 0.13)], (tx + dx, ty + dy, t), pale, 10)
    cafe_chair(-4.92, 4.2, math.radians(133), cushion)
    cafe_chair(-5.75, 3.12, math.radians(-28), cushion)

    # Stone bench with cushions, and a cat asleep on it
    bx, by = -6.12, 0.25
    box((0.46, 1.3, 0.3), (bx, by, z0 + 0.15), honey, share=0.8)
    box((0.52, 1.38, 0.06), (bx + 0.01, by, z0 + 0.33), pale)
    box((0.42, 1.24, 0.07), (bx + 0.02, by, z0 + 0.392), cushion, chamfer=0.35)
    for dy, m, a in ((-0.42, blue, 0.15), (-0.14, coral, -0.1), (0.46, blue, -0.2)):
        box((0.11, 0.3, 0.29), (bx - 0.15, by + dy, z0 + 0.56), m, a, tilt=(0, -0.25), chamfer=0.5)
    cx, cy, cz = bx + 0.06, by + 0.2, z0 + 0.425
    v, f = sphere(9, 14)
    piece(v * [0.115, 0.15, 0.068] + [0, 0, 0.055], f, ginger, place((cx, cy, cz), 0.3), True)
    piece(v * [0.05, 0.052, 0.045] + [0.075, -0.1, 0.05], f, ginger, place((cx, cy, cz), 0.3), True)
    for s in (-1, 1):
        lathe([(0.018, 0), (0.001, 0.032)], (0.075 + s * 0.028, -0.095, 0.085), ginger, 5, False, inside=place((cx, cy, cz), 0.3))
    a = np.linspace(2.2, -0.9, 10)
    tube([place((cx, cy, cz), 0.3) @ Vector((math.cos(q) * 0.125, math.sin(q) * 0.155, 0.024)) for q in a], np.linspace(0.022, 0.012, 10), ginger, 7)

    # Trees: lemon in a pot by the glass, olive in the corner
    def pot(px, py, r, m=clay):
        lathe([(0.62 * r, 0), (0.66 * r, 0.06 * r), (0.92 * r, 1.4 * r), (1.05 * r, 1.45 * r), (1.07 * r, 1.7 * r), (0.93 * r, 1.72 * r), (0.86 * r, 1.5 * r)], (px, py, z0), m, 20)
        lathe([(0.88 * r, 0), (0.001, 0.03)], (px, py, z0 + 1.52 * r), soil, 14, True, 0.7)
        return z0 + 1.52 * r

    px, py = -4.05, 0.92
    z = pot(px, py, 0.24)
    tree((px, py, z), 1.25, bark, CITRUS, 330, 0.24, 8, 0.036, 0.5, 0.85, 0.1, 0.45)
    p = np.concatenate([c["p"] for c in cards[-1:]])
    for q in p[rng.integers(0, len(p), 34)]:
        # On the outside of the crown, where they can be seen
        out = unit(q - p.mean(0) + VIEWER * 0.25)
        fruit(p.mean(0) + (q - p.mean(0)) * 0.95 + out * 0.09 - UP * 0.03, 0.034)
    ox, oy = -5.75, 4.82
    tree((ox, oy, z0 + 0.02), 1.95, bark, OLIVE, 560, 0.32, 23, 0.075, 0.6, 0.9)
    for i in range(12):
        a = i / 12 * 2 * math.pi
        box((0.12, 0.155, 0.1), (ox + math.cos(a) * 0.3, oy + math.sin(a) * 0.3, z0 + 0.045), pale, a)
    lathe([(0.27, 0.05), (0.001, 0.07)], (ox, oy, z0), soil, 14, True, 0.7)

    # Pots of geraniums, and a tall oil jar
    def geranium(px, py, r, tint):
        z = pot(px, py, r)
        leafy((px, py, z + r * 0.75), (r * 1.25, r * 1.25, r * 0.95), 60, r * 1.15, LEAFY, core=shade, lumps=2, sway=0.2)
        p, out = shell((px, py, z + r * 0.95), (r * 1.25, r * 1.25, r * 1.15), 13, 0.95, 0.05)
        for q, o in zip(p, out):
            for _ in range(2):
                card(q + rng.normal(size=3) * 0.008, unit(o + rng.normal(size=3) * 0.25), 0.095, BALL, tint, 0.06, 0.25, face=0.55, loose=0.35)

    geranium(-3.35, 2.92, 0.15, "#e23a2c")
    geranium(-3.62, 3.3, 0.12, "#f58a76")
    geranium(-3.5, -0.4, 0.17, "#e23a2c")
    geranium(-3.35, 5.05, 0.17, "#f58a76")
    geranium(-5.18, 5.12, 0.15, "#e23a2c")
    geranium(-3.62, 5.2, 0.12, "#e23a2c")
    jx, jy = -5.72, 1.34
    lathe([(0.09, 0), (0.12, 0.04), (0.2, 0.24), (0.21, 0.36), (0.16, 0.5), (0.1, 0.56), (0.12, 0.6), (0.115, 0.61), (0.08, 0.56)], (jx, jy, z0), clay, 20)
    for s in (-1, 1):
        a = np.linspace(-1.2, 1.35, 7)
        tube(np.stack([np.full(7, jx), jy + s * (0.135 + np.cos(a) * 0.06), z0 + 0.49 + np.sin(a) * 0.07], 1), 0.013, clay, 6)
    tuft(jx, jy, z0 + 0.52, 10, 0.62, GRASSES, 0.02)

    # Bougainvillea pouring over the wall and round the door
    def pour(c, wide, deep, n, axis=0):
        for _ in range(n):
            s, d = rng.normal() * wide * 0.42, abs(rng.normal()) * deep * 0.5
            base = np.array([BACK + 0.08, c + s, top + 0.12 - d]) if axis == 0 else np.array([c + s, SIDE - 0.08, top + 0.12 - d])
            p = base + rng.normal(size=(9, 3)) * [0.05, 0.09, 0.08]
            card(p, (1, -0.2, 0.45) if axis == 0 else (0.1, -1, 0.45), 0.2, BOUGAIN, "#ffffff", 0.12, 0.3)
    pour(2.62, 0.5, 0.55, 40)
    pour(4.5, 0.7, 0.75, 52)
    pour(-0.75, 0.6, 0.6, 36)
    pour(1.0, 0.4, 0.35, 20)
    pour(-3.3, 0.4, 0.7, 30, 1)
    for t in np.linspace(-0.1, math.pi * 0.72, 15):
        c = np.array([mid + math.cos(t) * (half + 0.26), SIDE - 0.09, spring + math.sin(t) * (half + 0.24)])
        card(c + rng.normal(size=(13, 3)) * [0.09, 0.05, 0.09], (math.cos(t) * 0.5, -1, math.sin(t) * 0.5 + 0.2), 0.2, BOUGAIN, "#ffffff", 0.12, 0.3)
    n = 70
    p = np.concatenate([np.stack([rng.uniform(-6.0, -5.3, n), rng.uniform(2.2, 5.0, n)], 1), np.stack([rng.uniform(-4.4, -3.2, 30), rng.uniform(4.7, 5.35, 30)], 1)])
    p = p[np.hypot(p[:, 0] - fountain[0], p[:, 1] - fountain[1]) > 0.75]
    fallen(np.c_[p, np.full(len(p), z0 + 0.008)], 0.045, PETAL)
    extra["drift"] = dict(cell=PETAL, count=8, size=0.036, at=[-5.2, 1.5, -2.7], reach=[1.0, 1.9], ground=round(z0 + 0.012, 3))

    # Lanterns on the wall and the floor
    for y in (-0.1, 1.72, 3.5):
        box((0.1, 0.03, 0.03), (BACK + 0.06, y, 0.99), iron)
        box((0.095, 0.095, 0.15), (BACK + 0.13, y, 0.85), lamp)
        for z in (0.765, 0.935):
            box((0.13, 0.13, 0.018), (BACK + 0.13, y, z), iron)
        light((BACK + 0.32, y - 0.06, 0.84), 6.5, (1, 0.68, 0.36), 0.06)
        glows.append((BACK + 0.15, y, 0.85, 0.4))
    lantern((-3.55, 2.3, z0), iron, lamp, 1.2)
    lantern((-3.7, 0.2, z0), iron, lamp, 1.0)
    lantern((-5.05, 4.85, z0), iron, lamp, 0.9)
    for x, y in ((-3.95, 1.5), (-4.05, 3.35), (-5.35, 2.75), (-5.35, 0.75)):
        lathe([(0.042, 0), (0.05, 0.09), (0.045, 0.09), (0.035, 0.008)], (x, y, z0), pale, 12)
        lathe([(0.026, 0), (0.026, 0.07), (0.001, 0.08)], (x, y, z0 + 0.006), lamp, 8)
        light((x, y, z0 + 0.15), 1.6, (1, 0.62, 0.3), 0.04)
        glows.append((x, y, z0 + 0.1, 0.2))
    lathe([(0.02, 0), (0.02, 0.05), (0.001, 0.058)], (tx - 0.02, ty - 0.2, z0 + 0.708), lamp, 8)
    light((tx - 0.02, ty - 0.2, z0 + 0.83), 1.6, (1, 0.62, 0.3), 0.03)
    glows.append((tx - 0.02, ty - 0.2, z0 + 0.77, 0.2))
    light((mid, SIDE - 0.4, 1.5), 5, (1, 0.7, 0.4), 0.08)

    # Dry hills, cypresses and olive trees beyond the wall
    hill = lambda x, y: z0 + 0.05 + 0.0 * np.asarray(x)
    surface(np.linspace(-15, BACK - 0.2, 14), np.linspace(NEAR, 18, 24), hill, dry, 0.05)
    surface(np.linspace(BACK - 0.2, FRONT + 0.3, 9), np.linspace(SIDE + 0.2, 18, 18), hill, dry, 0.05)
    def tall_cypress(x, y, tall, r):
        n = int(230 * tall / 3.5)
        k = rng.random(n) ** 0.8
        a = rng.random(n) * 6.28
        wide = r * np.clip(np.sin(np.pi * np.clip(k * 0.82 + 0.16, 0, 1)) ** 0.7, 0.1, 1) * (1 - 0.35 * k)
        out = np.stack([np.cos(a), np.sin(a), np.full(n, 0.25)], 1)
        p = np.stack([x + np.cos(a) * wide, y + np.sin(a) * wide, z0 + 0.1 + k * tall], 1)
        card(p, out, 0.42, CYPRESS, sway=0.25, upright=True, vary=0.1)
        lathe([(r * 0.7, 0.1), (r * 0.75, tall * 0.35), (r * 0.3, tall * 0.75), (0.001, tall * 0.8)], (x, y, z0), shade, 9, True, 0.15)

    for x, y, tall, r in ((-7.35, -0.9, 3.0, 0.33), (-7.5, 1.35, 3.4, 0.36), (-7.4, 3.45, 3.1, 0.34), (-7.6, 5.7, 3.5, 0.36), (-5.6, 6.7, 3.2, 0.34), (-3.1, 6.6, 3.0, 0.33)):
        tall_cypress(x, y, tall, r)
    for i, (x, y, tall) in enumerate(((-8.4, 0.2, 2.6), (-8.5, 2.4, 2.8), (-8.6, 4.7, 2.7), (-7.2, 7.3, 2.7), (-4.4, 7.7, 2.6), (-10, 6.6, 3.0), (-10, 1.3, 3.0), (-2.6, 8.4, 2.8))):
        tree((x, y, z0), tall, bark, OLIVE, 300, 0.5, 60 + i, 0.1, 0.3)
    for y in np.arange(-1.4, 7, 0.62):
        leafy((-7.05 + rng.normal() * 0.1, y, 0.45 + rng.normal() * 0.08), (0.36, 0.42, 0.6), 80, 0.34, [*OLIVE, GRASSES], core=shade, lumps=2, top=-0.2, sway=0.3)
    for x in np.arange(-6.6, -2.4, 0.62):
        leafy((x, 6.12, 0.42 + rng.normal() * 0.08), (0.42, 0.32, 0.58), 70, 0.34, [*OLIVE, GRASSES], core=shade, lumps=2, top=-0.2, sway=0.3)
    return pictures, None


def logs(p, q, r, side, end, sides=12):
    """A piece of wood with pale cut ends."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    tube([p, (p + q) / 2, q], [r, r * 1.02, r], side, sides, 0.8)
    d = unit(q - p)
    u = unit(np.cross(d, UP))
    w = np.cross(d, u)
    for c, s in ((p, -1), (q, 1)):
        ring = [c + r * (math.cos(t * s) * u + math.sin(t * s) * w) for t in np.linspace(0, 2 * math.pi, sides, endpoint=False)]
        piece([c + d * s * 0.002, *ring], [(0, i + 1, (i + 1) % sides + 1) for i in range(sides)], end, share=1.1, smooth=False)


def lantern(at, metal, glass, k=1.0):
    x, y, z = at
    box((0.11 * k, 0.11 * k, 0.014), (x, y, z + 0.007), metal)
    for a in (-1, 1):
        for b in (-1, 1):
            box((0.01, 0.01, 0.16 * k), (x + a * 0.046 * k, y + b * 0.046 * k, z + 0.014 + 0.08 * k), metal)
    lathe([(0.022 * k, 0), (0.022 * k, 0.09 * k), (0.001, 0.1 * k)], (x, y, z + 0.014), glass, 10)
    box((0.125 * k, 0.125 * k, 0.012), (x, y, z + 0.02 + 0.16 * k), metal)
    lathe([(0.07 * k, 0), (0.02 * k, 0.045 * k), (0.001, 0.05 * k)], (x, y, z + 0.024 + 0.16 * k), metal, 4, False, turn=math.pi / 4)
    a = np.linspace(0, math.pi, 7)
    tube(np.stack([x + np.cos(a) * 0.025 * k, np.full(7, y), z + 0.02 + 0.2 * k + np.sin(a) * 0.035 * k], 1), 0.004, metal, 5)
    light((x, y, z + 0.13 * k), 2.6 * k, (1, 0.66, 0.34), 0.03)
    glows.append((x, y, z + 0.1 * k, 0.3 * k))


def bird(at, turn, back, breast, beak):
    m = place(at, turn)
    v, f = sphere(8, 10)
    body = v * [0.05, 0.034, 0.034]
    body[:, 2] += 0.045 + body[:, 0] * 0.35
    piece(body, f, back, m, True)
    chest = v * [0.036, 0.0325, 0.03] + [0.018, 0, 0.044]
    piece(chest, f, breast, m, True)
    piece(v * 0.026 + [0.045, 0, 0.088], f, back, m, True)
    piece(v * 0.0215 + [0.0525, 0, 0.082], f, breast, m, True)
    lathe([(0.006, 0), (0.001, 0.02)], (0.069, 0, 0.088), beak, 6, tilt=(0, 1.5), inside=m)
    box((0.06, 0.02, 0.007), (-0.066, 0, 0.034), back, tilt=(0, 0.25), inside=m)
    for s in (-1, 1):
        tube([m @ Vector((0.004, s * 0.012, 0)), m @ Vector((0.0, s * 0.012, 0.02))], 0.002, beak, 4)


def tree(base, tall, bark, cell, count, size, seed, trunk, sway=0.6, spread=0.85, rise=0.12, start=0.36):
    """Branches split a few times; twigs gather around the thin ends."""
    r = np.random.default_rng(seed)
    base = np.asarray(base, float)
    tips = []

    def grow(p, d, length, radius, level):
        line, radii = [p], [radius]
        for _ in range(3):
            d = unit(d + r.normal(size=3) * 0.13 + [0, 0, 0.05])
            line.append(line[-1] + d * length / 3)
            radii.append(radii[-1] * 0.85)
            if level <= 1:
                tips.append(line[-1])
        tube(line, radii, bark, max(4, 4 + level), 0.8 if level > 1 else 0.4)
        if level == 0:
            return
        turn = r.random() * 6.28
        for i in range(3):
            a = turn + i * 2.1 + r.normal() * 0.35
            side = np.array([math.cos(a), math.sin(a), 0]) * spread
            grow(line[-1], unit(d * 0.75 + side + [0, 0, rise]), length * r.uniform(0.66, 0.82), radii[-1] * 0.78, level - 1)

    # The foot widens into the ground
    lathe([(trunk * 1.7, -0.03), (trunk * 1.25, 0.05), (trunk, 0.16)], base, bark, 10)
    grow(base + [0, 0, 0.12], unit([r.normal() * 0.1, r.normal() * 0.1, 1]), tall * start, trunk, 3)
    tips = np.array(tips)
    c = tips.mean(0)
    at = tips[r.integers(0, len(tips), count)] + r.normal(size=(count, 3)) * tall * 0.05
    card(at, unit((at - c) * [1, 1, 1.2] + r.normal(size=(count, 3)) * tall * 0.05), size, cell, sway=sway, vary=0.12)


# ---------- light ----------

def use_gpu(s):
    s.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type == kind
            s.cycles.device = "GPU"
            return
        except TypeError:
            continue


def build_mesh(name, v, f, mats=None, index=None, smooth=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(q) for q in v], [], f)
    for m in mats or []:
        me.materials.append(m)
    if index is not None:
        me.polygons.foreach_set("material_index", np.asarray(index, np.int32))
    if smooth is not None:
        me.polygons.foreach_set("use_smooth", np.asarray(smooth, bool))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def build_hard():
    """Joins the solid pieces, leaving out every face the window can never show."""
    v, f, g, own, mats, index, smooth, share = [], [], [], [], [], [], [], []
    total = 0
    for p in hard:
        if p["m"] not in mats:
            mats.append(p["m"])
        a = p["v"]
        centre = np.array([a[list(q)].mean(0) for q in p["f"]])
        normal = np.zeros((len(p["f"]), 3))
        for i, q in enumerate(p["f"]):
            for k in range(1, len(q) - 1):
                normal[i] += np.cross(a[q[k]] - a[q[0]], a[q[k + 1]] - a[q[0]])
        area = np.linalg.norm(normal, axis=1)
        seen = visible(centre, unit(normal), 0.15) & (area > 1e-9)
        # Big faces may show a corner while their centre is hidden
        for i in np.nonzero(~seen & (area > 0.05))[0]:
            seen[i] = visible(a[list(p["f"][i])], np.repeat(unit(normal[i:i + 1]), len(p["f"][i]), 0), 0.15).any()
        total += len(seen)
        if not seen.any():
            continue
        used = sorted({k for i in np.nonzero(seen)[0] for k in p["f"][i]})
        new = {k: j + len(v) for j, k in enumerate(used)}
        v += list(a[used])
        g += list(p["g"][used])
        own += [p["o"]] * len(used)
        for i in np.nonzero(seen)[0]:
            # A ring closing to a point gives faces with a repeated corner
            q = [new[k] for k in p["f"][i]]
            f.append(tuple(q))
            index.append(mats.index(p["m"]))
            smooth.append(p["s"])
            share.append(p["k"])
    o = build_mesh("hard", v, f, mats, index, smooth)
    me = o.data
    me.attributes.new("grain", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.array(g, np.float32).ravel())
    me.attributes.new("own", "FLOAT", "POINT").data.foreach_set("value", np.array(own, np.float32))
    me.attributes.new("share", "FLOAT", "FACE").data.foreach_set("value", np.array(share, np.float32))
    print("hard faces", len(f), "of", total, "triangles", sum(len(q) - 2 for q in f), flush=True)
    return o


def unwrap(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data
    uv = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv)
    share = np.empty(len(me.polygons), np.float32)
    me.attributes["share"].data.foreach_get("value", share)
    total = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", total)
    uv = uv.reshape(-1, 2) * np.repeat(share, total)[:, None]
    me.uv_layers.active.data.foreach_set("uv", uv.astype(np.float32).ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.0012, shape_method="AABB")
    bpy.ops.object.mode_set(mode="OBJECT")


def pixels(image):
    p = np.empty(image.size[0] * image.size[1] * 4, np.float32)
    image.pixels.foreach_get(p)
    return p.reshape(image.size[1], image.size[0], 4)


def bake_picture(o, size, kind, samples, **more):
    s = bpy.context.scene
    image = bpy.data.images.new("bake", size, size, alpha=False, float_buffer=True)
    image.colorspace_settings.name = "Non-Color"
    for m in o.data.materials:
        n = m.node_tree.nodes
        node = n.get("target") or n.new("ShaderNodeTexImage")
        node.name = "target"
        node.image = image
        n.active = node
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    s.cycles.samples = max(4, int(samples * QUALITY))
    # Fills the gaps between pieces, which would darken them from afar
    s.render.bake.margin = size // 32
    s.render.bake.target = "IMAGE_TEXTURES"
    bpy.ops.object.bake(type=kind, **more)
    out = pixels(image)[:, :, :3].copy()
    bpy.data.images.remove(image)
    return out


def bake_points(o, samples):
    """Light on each small probe triangle, averaged."""
    s = bpy.context.scene
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    o.data.color_attributes.active_color = o.data.color_attributes["lit"]
    s.cycles.samples = max(4, int(samples * QUALITY))
    s.render.bake.target = "VERTEX_COLORS"
    bpy.ops.object.bake(type="COMBINED", pass_filter={"DIRECT", "INDIRECT", "DIFFUSE", "TRANSMISSION"})
    c = np.empty(len(o.data.vertices) * 4, np.float32)
    o.data.color_attributes["lit"].data.foreach_get("color", c)
    return c.reshape(-1, 3, 4)[:, :, :3].mean(1)


def probes(name, p, normal, through):
    """Tiny white triangles that only measure light and are never seen themselves."""
    side = unit(np.cross(normal, [0.3, 0.2, 0.9]))
    other = np.cross(normal, side)
    k = 0.02
    v = np.stack([p + side * k, p - side * k * 0.5 + other * k * 0.87, p - side * k * 0.5 - other * k * 0.87], 1).reshape(-1, 3)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links.new
    d = n.new("ShaderNodeBsdfDiffuse")
    d.inputs[0].default_value = (1, 1, 1, 1)
    t = n.new("ShaderNodeBsdfTranslucent")
    t.inputs[0].default_value = (1, 1, 1, 1)
    mix = n.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = through
    link(d.outputs[0], mix.inputs[1])
    link(t.outputs[0], mix.inputs[2])
    link(mix.outputs[0], n["Material Output"].inputs["Surface"])
    o = build_mesh(name, v, [(i * 3, i * 3 + 1, i * 3 + 2) for i in range(len(p))], [m])
    o.data.color_attributes.new("lit", "FLOAT_COLOR", "POINT")
    for ray in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow", "visible_volume_scatter", "visible_camera"):
        setattr(o, ray, False)
    return o


def world(s):
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    s.world = w
    sky = w.node_tree.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.sun_disc = False
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(-60)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.angle = math.radians(1.2)
    # From the side, so shapes are lit on one side and shaded on the other
    sun.rotation_euler = Vector((3.6, -5.2, 6.2)).to_track_quat("Z", "Y").to_euler()
    s.collection.objects.link(sun)
    for o in night_lights:
        s.collection.objects.link(o)

    def set_time(night):
        b = w.node_tree.nodes["Background"]
        for link in list(b.inputs[0].links):
            w.node_tree.links.remove(link)
        sun.data.energy = 0.42 if night else 4.4
        sun.data.color = (0.55, 0.68, 1) if night else (1, 0.86, 0.68)
        b.inputs[1].default_value = 1.0 if night else 0.2
        if night:
            b.inputs[0].default_value = (0.016, 0.022, 0.055, 1)
        else:
            w.node_tree.links.new(sky.outputs[0], b.inputs[0])
        for o in night_lights:
            o.hide_render = not night
        for m in bpy.data.materials:
            if "glow" in m:
                m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value = m["glow"] if night else 0

    return set_time


def save(name, a, kind):
    np.ascontiguousarray(a, kind).tofile(os.path.join(OUT, name + ".bin"))


started = clock.time()


def step(name):
    print(f"[{clock.time() - started:.0f} s] {name}", flush=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    use_gpu(s)
    s.cycles.max_bounces = 8
    s.cycles.transparent_max_bounces = 24
    s.cycles.sample_clamp_indirect = 6
    s.render.use_persistent_data = True

    pictures, grass = globals()[GARDEN]()
    step("shapes")
    leaf, rows = draw_pictures(pictures)
    step("pictures")

    o = build_hard()
    step("solid parts")
    unwrap(o)
    step("unwrapped")

    every = {k: np.concatenate([c[k] for c in cards]) for k in cards[0]}
    seen = visible(every["p"], None, 0.25)
    # Hidden ones still give shade, so they stay for the bake
    print("cards", int(seen.sum()), "of", len(seen), flush=True)
    corner = np.array([(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)])
    n = len(every["p"])
    v = every["p"][:, None] + (every["r"][:, None] * corner[None, :, :1] + every["u"][:, None] * corner[None, :, 1:]) * every["s"][:, None, None]
    leaves = build_mesh("cards", v.reshape(-1, 3), [(i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 3) for i in range(n)], [leaf])
    uv = leaves.data.uv_layers.new(name="uv")
    at = np.stack([every["c"] % COLUMNS, rows - 1 - every["c"] // COLUMNS], 1)[:, None] + corner[None] + 0.5
    uv.data.foreach_set("uv", (at / [COLUMNS, rows]).astype(np.float32).ravel())
    tint = leaves.data.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    tint.data.foreach_set("color", np.repeat(np.c_[every["t"], np.ones(n)], 4, 0).astype(np.float32).ravel())

    if grass is None:
        # Nothing grows here, but one hidden tuft keeps the file the same for every garden
        grass = np.array([[-4.0, 2.0, -3.0]])
    else:
        grass = grass[visible(grass + [0, 0, 0.03], None, 0.1)]
    print("tufts", len(grass), flush=True)
    # Light is measured at the outer end of each twig, facing halfway between the way it grows and the viewer
    facing = unit(every["o"] * 0.55 + np.where((every["n"] @ VIEWER)[:, None] < 0, -1, 1) * every["n"] * 0.45 + UP * 0.35)
    leaf_probe = probes("leaf_probe", (every["p"] + every["u"] * every["s"][:, None] * 0.28 + every["o"] * 0.03)[seen], facing[seen], 0.3)
    grass_probe = probes("grass_probe", grass + [0, 0, 0.035], np.tile(UP, (len(grass), 1)), 0.0)

    set_time = world(s)
    size = 2048 if QUALITY > 0.3 else 1024
    result = {}
    set_time(False)
    step("ready to bake")
    color = bake_picture(o, size, "DIFFUSE", 24, pass_filter={"COLOR"})
    step("colour")
    for time in ("day", "night"):
        set_time(time == "night")
        lit = bake_picture(o, size // 2, "DIFFUSE", 700, pass_filter={"DIRECT", "INDIRECT"})
        step(time + " on solid parts")
        if time == "night":
            lit = lit + bake_picture(o, size // 2, "EMIT", 8)
        result[time] = lit
        result[time + "Leaf"] = bake_points(leaf_probe, 500)
        result[time + "Grass"] = bake_points(grass_probe, 500)
        step(time + " on leaves and grass")
        print(time, "light, percentiles", np.percentile(lit.max(2), [5, 50, 90, 99, 100]).round(3), np.percentile(result[time + "Leaf"], [5, 50, 95]).round(3), flush=True)
    if LOOK:
        look(s, set_time)

    me = o.data
    me.calc_loop_triangles()
    uvs = np.empty(len(me.loops) * 2, np.float32)
    me.uv_layers.active.data.foreach_get("uv", uvs)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", tri)
    corner_of = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", corner_of)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)

    to_site = lambda p: np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)
    save("hard-position", to_site(co[corner_of]), np.float32)
    uvs = uvs.reshape(-1, 2)
    uvs[:, 1] = 1 - uvs[:, 1]
    save("hard-uv", uvs, np.float32)
    save("hard-index", tri, np.uint32)

    # One leaf card: a frame as a quaternion
    keep = np.nonzero(seen)[0]
    frames = np.stack([to_site(every["r"][keep]), to_site(every["u"][keep]), to_site(every["n"][keep])], -1)
    turns = np.array([[q.x, q.y, q.z, q.w] for q in (Matrix(m).to_quaternion() for m in frames)])
    save("card-position", to_site(every["p"][keep]), np.float32)
    save("card-turn", turns, np.float32)
    save("card-shape", np.stack([every["s"][keep], every["c"][keep], every["w"][keep]], 1), np.float32)
    save("card-day", result["dayLeaf"] * every["t"][keep], np.float32)
    save("card-night", result["nightLeaf"] * every["t"][keep], np.float32)
    save("grass-position", to_site(grass), np.float32)
    save("grass-day", result["dayGrass"], np.float32)
    save("grass-night", result["nightGrass"], np.float32)
    save("color", color[::-1], np.float32)
    save("day", result["day"][::-1], np.float32)
    save("night", result["night"][::-1], np.float32)
    g = np.array(glows)
    json.dump({
        "size": size, "rows": rows, "columns": COLUMNS, "cell": CELL,
        "waters": waters, "falls": falls, **extra,
        "glows": np.c_[to_site(g[:, :3]), g[:, 3]].round(3).tolist(),
        "spots": {k: [round(v[0], 3), round(v[2], 3), round(-v[1], 3), v[3]] for k, v in spots.items()},
    }, open(os.path.join(OUT, "garden.json"), "w"))
    step("DONE")


def look(s, set_time):
    """What Blender itself would show from the room's usual viewpoint."""
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    s.collection.objects.link(cam)
    d, up = 16.8, math.radians(24)
    cam.location = (d * math.cos(up) * 0.7071, -d * math.cos(up) * 0.7071, 0.75 + d * math.sin(up))
    cam.rotation_euler = (Vector((-4.6, 1.9, 0.6)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.angle = math.radians(17)
    s.camera = cam
    s.cycles.samples = 96
    s.cycles.use_denoising = True
    s.render.resolution_x, s.render.resolution_y = 1400, 900
    s.view_settings.view_transform = "Standard"
    s.render.image_settings.file_format = "PNG"
    for time in ("day", "night"):
        set_time(time == "night")
        s.render.filepath = os.path.join(OUT, f"look-{time}.png")
        bpy.ops.render.render(write_still=True)


main()
