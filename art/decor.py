"""
Models the smaller things in the room, with the tools from furniture.py. Run with Blender 5.3:

    blender -b -P art/decor.py -- <output folder> [model,model] [preview]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import furniture
from furniture import *  # noqa: F403

MODELS = args[1].split(",") if len(args) > 1 else ["easel", "computer", "pc", "extras", "curtains", "rug", "wall", "joinery"]
PUBLIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "public")


# ---------- helpers ----------

def move(start, at=(0, 0, 0), turn=(0, 0, 0)):
    """Moves everything made since parts had this length."""
    for o in parts[start:]:
        place(o, at, turn)


def solid(o):
    """Joins the seams of a closed shape and turns its faces outwards."""
    weld(o)
    return o


def face_up(o):
    """Turns an open surface so that it faces up."""
    o.data.update()
    if sum(f.normal.y * f.area for f in o.data.polygons) < 0:
        o.data.flip_normals()
    return o


def rounded(w, d, r, n=6):
    out = []
    for x, z, a in ((1, 1, 0), (-1, 1, 1), (-1, -1, 2), (1, -1, 3)):
        for t in np.linspace(0, math.pi / 2, n):
            out.append((x * (w / 2 - r) + r * math.cos(t + a * math.pi / 2), z * (d / 2 - r) + r * math.sin(t + a * math.pi / 2)))
    return out


def circle(r, n=40, at=(0, 0)):
    return [(at[0] + r * math.cos(t), at[1] + r * math.sin(t)) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)]


FLAT = (-math.pi / 2, 0, 0)


def slab(w, h, d, r, at, mat, bevel=0.002, holes=(), axis=0):
    """A lying board with round corners. at is the middle of its underside."""
    return place(plate(rounded(w, d, r), holes, 0, h, mat, axis, bevel), at, FLAT)


def smooth_line(points, steps=8):
    """A soft curve through all points."""
    p = np.asarray(points, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for t in np.linspace(0, 1, steps, endpoint=False):
            out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out + [p[-2]])


def blob(at, r, high, mat, turn=(0, 0, 0), stretch=(1, 1), swirl=0.0, n=14):
    """A dab of paint sitting on a surface, y up."""
    phase = rng.random() * 6
    rows = []
    for k in np.linspace(0, 1, 7):
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        edge = r * (1 + 0.14 * np.sin(t * 2 + phase) + 0.1 * np.sin(t * 3 + phase * 2)) * (1 - k) ** 0.55
        y = high * math.sin(k * math.pi / 2) ** 0.8 * (1 + swirl * np.sin(t + k * 7 + phase) * (1 - k))
        rows.append(np.stack([edge * np.cos(t) * stretch[0] + k * k * swirl * r * 0.4, np.broadcast_to(y, n), edge * np.sin(t) * stretch[1]], 1))
    return place(solid(sheet(rows, mat, closed=True)), at, turn)


def label(text, size, at, mat, turn=(0, 0, 0)):
    """Flat printed letters, facing +z before turning."""
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size = text, size
    c.align_x, c.align_y = "CENTER", "CENTER"
    c.resolution_u = 2
    o = bpy.data.objects.new("t", c)
    bpy.context.scene.collection.objects.link(o)
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(o)
    made = part([v.co[:] for v in me.vertices], [tuple(p.vertices) for p in me.polygons], mat, smooth=False)
    bpy.data.meshes.remove(me)
    return place(made, at, turn)


def paper(name="pages", dark="#d3bf98", light="#f8efdc"):
    """The edge of a stack of pages: fine lines, level with the floor."""
    m, nt, b = base(name, 0.95)
    lines = noise(nt, grain_coords(nt, (5, 700, 5)), 1, 3, 0.7)
    nt.links.new(ramp(nt, lines, [(0.32, dark), (0.6, light)]), b.inputs["Base Color"])
    bump(nt, b, lines, 0.4, 0.001)
    return m


def book(w, h, d, cover, pages, trim, bands=(0.14, 0.86)):
    """A closed hardcover lying down, its round spine at -x. The middle of its underside is at 0."""
    start = len(parts)
    skin = 0.0028
    for y in (skin / 2, h - skin / 2):
        board((w - 0.004, skin, d), (0.002, y, 0), cover, 2, 0.0011, segments=2)
    k = np.linspace(-1, 1, 11)
    curve = [(-w / 2 + 0.0035 - 0.0085 * (1 - q * q) ** 0.6, h / 2 + q * (h / 2 - 0.0003)) for q in k]
    inside = [(x + 0.0026, h / 2 + (y - h / 2) * 0.86) for x, y in curve]
    loop = curve + inside[::-1]
    solid(sheet([[(x, y, z) for x, y in loop] for z in (-d / 2, d / 2)], cover, closed=True, axis=2))
    # The joint where the cover folds
    for y in (h + 0.0001, -0.0001):
        tube([(-w / 2 + 0.013, y, -d / 2 + 0.001), (-w / 2 + 0.013, y, d / 2 - 0.001)], 0.0011, trim, 5)
    # Pages, with a hollow front edge
    front = [(w / 2 - 0.0065 - 0.0028 * (1 - q * q), h / 2 + q * (h / 2 - skin)) for q in k]
    outline = front + [(-w / 2 + 0.0015, h - skin), (-w / 2 + 0.0015, skin)]
    rows = [[(x, y, z) for x, y in outline] for z in (-d / 2 + 0.005, d / 2 - 0.005)]
    n = len(outline)
    verts = np.array(rows).reshape(-1, 3)
    faces = [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
    solid(part(verts, faces, pages, verts, None, smooth=False))
    for b in bands:
        z = -d / 2 + d * b
        sheet([[(x - 0.0004, y, z + s) for x, y in curve] for s in (0.0022, -0.0022)], trim)
    return start


BRUSH_COLORS = {"red": "#c93f38", "blue": "#3f6187", "gold": "#e3a857", "green": "#5f9a54", "white": "#fff6e4", "sage": "#7fa58c", "plum": "#7d4a72"}


def paints():
    return {k: plain("paint-" + k, c, 0.28) for k, c in BRUSH_COLORS.items()}


def paintbrush(handle, metal, hair, paint, length=0.3, thick=1.0, flat=0.6):
    """Stands on the tip of its bristles at 0 and points up."""
    start = len(parts)
    k = thick
    for profile, mat in (
        ([(0.0002, 0.0), (0.004 * k, 0.006), (0.0085 * k, 0.018), (0.0108 * k, 0.027)], paint),
        ([(0.0108 * k, 0.027), (0.0118 * k, 0.037), (0.011 * k, 0.05), (0.0095 * k, 0.057)], hair),
        ([(0.0095 * k, 0.054), (0.0104 * k, 0.055), (0.0104 * k, 0.06), (0.0096 * k, 0.062), (0.0096 * k, 0.066), (0.0104 * k, 0.068), (0.0092 * k, 0.085), (0.0072 * k, 0.098)], metal),
    ):
        o = lathe(profile, (0, 0, 0), mat, 14)
        o.data.transform(Matrix.Diagonal((1, 1, flat, 1)))
        solid(o)
    n = np.linspace(0, 1, 12)
    r = np.interp(n, [0, 0.12, 0.3, 0.8, 0.97, 1], [0.0066, 0.0082, 0.0076, 0.0042, 0.0042, 0.0015]) * k
    tube(np.stack([0 * n, 0.097 + n * length, 0 * n], 1), r, handle, 10)
    tube([(0, 0.097 + length * 0.86, 0), (0, 0.097 + length * 0.9, 0)], 0.0049 * k, paint, 10)
    return start


def paint_tube(body, cap, tint, length=0.085):
    """A squeezed metal tube lying along x, its cap at +x."""
    start = len(parts)
    rows = []
    for k in np.linspace(0, 1, 12):
        round_ = min(1.0, k * 1.7) ** 0.7
        a, b = 0.0125 + 0.003 * (1 - round_), 0.0012 + 0.0095 * round_
        t = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        dent = 1 - 0.18 * math.exp(-((k - 0.45) / 0.12) ** 2) * (np.sin(t) > 0.4)
        rows.append(np.stack([np.full(16, k * length), 0.0107 + b * np.sin(t) * dent, a * np.cos(t)], 1))
    o = solid(sheet(rows, body, closed=True))
    o.data.materials.append(tint)
    for f in o.data.polygons:
        if 0.34 < f.center.x / length < 0.8:
            f.material_index = 1
    lathe([(0.0125, 0), (0.0118, 0.003), (0.006, 0.007), (0.0058, 0.009)], (length, 0.0107, 0), body, 16, (0, 0, -math.pi / 2))
    lathe([(0.0075, 0.008), (0.0078, 0.009), (0.0068, 0.02), (0.0001, 0.0205)], (length, 0.0107, 0), cap, 14, (0, 0, -math.pi / 2))
    board((0.006, 0.0032, 0.031), (0.002, 0.0107, 0), body, 2, 0.001, segments=1)
    return start


# ---------- easel ----------

def easel():
    """A studio easel with a stretched canvas, and the painter's things. The picture is painted by the site."""
    beech = wood("beech", "#b88a58", "#d3a873", "#e4c394", 0.48, 10, 0.5)
    walnut = wood("walnut", "#6d4128", "#94603b", "#b07a4f", 0.42, 11, 0.5)
    birch = wood("birch", "#b98046", "#d29b5e", "#e2b47c", 0.32, 9, 0.45)
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    tin = plain("tin", "#c9c4bb", 0.3, 0.85, vary="#b1aba2", scale=90)
    linen = cloth("linen", "#e6d8bd", "#fbf3e3", scale=520, strength=0.55)
    raw = cloth("raw", "#c3a983", "#dcc5a0", scale=520, strength=0.6)
    rag = cloth("rag", "#d8c7a8", "#f3e8d2", scale=460, strength=0.6)
    # Paint wiped on the rag
    nt = rag.node_tree
    b = nt.nodes["Principled BSDF"]
    where = grain_coords(nt, (1, 1, 1))
    ragged = noise(nt, where, 90, 4, 0.7)
    color = b.inputs["Base Color"].links[0].from_socket
    for x, y, size, tone in ((0.115, 0.25, 0.02, "blue"), (0.165, 0.29, 0.017, "red"), (0.152, 0.225, 0.015, "gold"), (0.125, 0.33, 0.013, "sage"), (0.172, 0.24, 0.01, "blue")):
        far = nt.nodes.new("ShaderNodeVectorMath")
        far.operation = "DISTANCE"
        nt.links.new(where, far.inputs[0])
        far.inputs[1].default_value = (x, y, -0.012)
        edge = math_node(nt, "ADD", far.outputs["Value"], math_node(nt, "MULTIPLY", math_node(nt, "SUBTRACT", ragged, 0.5), size * 1.6))
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(ramp(nt, math_node(nt, "DIVIDE", edge, size), [(0.62, 0.85), (0.85, 0.0)]), mix.inputs["Factor"])
        nt.links.new(color, mix.inputs[6])
        mix.inputs[7].default_value = srgb(BRUSH_COLORS[tone])
        color = mix.outputs[2]
    nt.links.new(color, b.inputs["Base Color"])
    hog = plain("hog", "#d9b67f", 0.8, vary="#efd6a8", scale=220, bumpy=0.4)
    steel = plain("steel", "#8a7461", 0.4, 0.5)
    glaze = plain("glaze", "#efe2cc", 0.26, vary="#f9f0e0", scale=20)
    clay = plain("clay", "#b9744c", 0.8, vary="#c98660", scale=120, bumpy=0.2)
    p = paints()

    def knob(at, turn, r=0.019):
        """A turned brass knob with a ridged edge."""
        ridges = 18
        t = np.linspace(0, 2 * np.pi, ridges * 2, endpoint=False)
        bumpy = np.where(np.arange(ridges * 2) % 2 == 0, 1.0, 0.93)
        rows = [np.stack([q * r * np.cos(t) * (bumpy if edge else 1), np.full(len(t), y), q * r * np.sin(t) * (bumpy if edge else 1)], 1)
                for q, y, edge in ((0.35, 0, 0), (0.35, 0.008, 0), (0.93, 0.0095, 1), (1, 0.012, 1), (1, 0.019, 1), (0.92, 0.0215, 0), (0.4, 0.0235, 0), (0.01, 0.024, 0))]
        place(solid(sheet(rows, brass, closed=True)), at, turn)

    OUTWARD = (math.pi / 2, 0, 0)
    for s in (-1, 1):
        board((0.042, 1.6, 0.028), (s * 0.23, 0.77, -0.02), beech, 1, 0.006, (0, 0, s * 0.13))
        lathe([(0.0001, -0.006), (0.016, -0.006), (0.019, -0.001), (0.018, 0.012)], (s * 0.334, -0.012, -0.02), clay, 14, (0, 0, s * 0.13))
    # Mast with a long slot, so it can slide
    for x in (-0.0135, 0.0135):
        board((0.012, 1.1, 0.024), (x, 1.2, -0.03), beech, 1, 0.003, segments=2)
    for y in (0.665, 1.71):
        board((0.039, 0.07, 0.0245), (0, y, -0.03), beech, 1, 0.004)
    board((0.63, 0.046, 0.026), (0, 0.36, -0.03), beech, 0, 0.007)
    # Shelf with a front lip and end stops
    board((0.8, 0.018, 0.105), (0, 0.6585, 0.0245), walnut, 0, 0.005)
    board((0.8, 0.034, 0.013), (0, 0.667, 0.0735), walnut, 0, 0.005)
    for s in (-1, 1):
        board((0.012, 0.026, 0.06), (s * 0.391, 0.677, 0.042), walnut, 2, 0.004)
    board((0.11, 0.075, 0.03), (0, 0.61, -0.004), walnut, 0, 0.006)
    # Clamp that holds the top of the canvas
    board((0.13, 0.05, 0.072), (0, 1.602, 0.011), walnut, 0, 0.009)
    board((0.1, 0.006, 0.05), (0, 1.5745, 0.013), raw, 0, 0.002, segments=1)
    knob((0, 1.655, -0.017), OUTWARD)
    knob((0, 0.36, -0.017), OUTWARD)
    knob((0, 0.612, 0.011), OUTWARD, 0.017)
    for s in (-1, 1):
        lathe([(0.0001, 0.0032), (0.005, 0.003), (0.0075, 0.0012), (0.008, 0)], (s * 0.285, 0.36, -0.0172), brass, 14, OUTWARD)

    # Canvas pulled over a wooden frame, folded and pinned at its edges
    board((0.72, 0.9, 0.028), (0, 1.12, 0.012), linen, 0, 0.0045)
    for s in (-1, 1):
        board((0.05, 0.88, 0.016), (s * 0.328, 1.12, -0.008), birch, 1, 0.002, segments=1)
        board((0.62, 0.05, 0.016), (0, 1.12 + s * 0.418, -0.008), birch, 0, 0.002, segments=1)
        for i in range(9):
            for at, turn in (((s * 0.3605, 0.74 + i * 0.095, 0.008), (0, 0, -s * math.pi / 2)), ((-0.32 + i * 0.08, 1.12 + s * 0.4505, 0.008), (0, 0, 0 if s > 0 else math.pi))):
                lathe([(0.0001, 0.0016), (0.003, 0.0012), (0.004, 0)], at, steel, 8, turn)

    # Traces of work: drops that ran down the shelf, and dabs on the wood
    for x, y, z, r, run, color in ((-0.29, 0.668, 0.0803, 0.006, 2.4, "red"), (-0.255, 0.672, 0.0803, 0.004, 1.5, "gold"), (0.11, 0.667, 0.0803, 0.005, 2.6, "blue"), (0.135, 0.674, 0.0803, 0.0035, 1.2, "white"),
                                   (0.3, 0.668, 0.0803, 0.0055, 2.0, "sage"), (-0.12, 0.366, -0.0168, 0.007, 1.3, "gold"), (0.19, 0.357, -0.0168, 0.005, 1.8, "red")):
        blob((x, y, z), r, 0.0016, p[color], OUTWARD, (1, run))
        if run > 1.6:
            blob((x, y - r * run, z), r * 0.75, 0.0024, p[color], OUTWARD, (1, 1.1))
    for x, z, r, color in ((-0.34, 0.052, 0.008, "blue"), (0.05, 0.055, 0.006, "gold"), (0.27, 0.05, 0.009, "red"), (0.33, 0.054, 0.005, "white")):
        blob((x, 0.6672, z), r, 0.0018, p[color])

    # A brush and two tubes on the shelf
    start = paintbrush(walnut, tin, hog, p["blue"], 0.2, 0.85)
    move(start, (0.06, 0.6765, 0.051), (0.05, 0, math.pi / 2 + 0.03))
    for x, color in ((-0.2, "red"), (0.17, "gold")):
        start = paint_tube(tin, plain("cap", "#f3e7d2", 0.4), p[color])
        move(start, (x, 0.667, 0.051), (0, 0.08, 0))

    # A paint rag thrown over the crossbar
    rows = []
    for v in np.linspace(-1, 1, 34):
        down = max(0, abs(v) - 0.09) / 0.91
        z = -0.03 + (0.0165 + 0.004 * down) * (1 if v > 0 else -1) * min(1, abs(v) / 0.09)
        y = 0.3845 - down * (0.19 if v > 0 else 0.14) + 0.0025 * math.cos(min(1, abs(v) / 0.09) * math.pi / 2)
        rows.append([(0.145 + u * 0.055 * (1 + 0.16 * down) + 0.01 * down * math.sin(v * 3), y - 0.014 * u * down * (1 if v > 0 else -1),
                      z + math.sin(u * 7.5 + v) * 0.0085 * down * (1 if v > 0 else 0.4) + (0.007 * down if v > 0 else -0.004 * down)) for u in np.linspace(-1, 1, 22)])
    cover = sheet(rows, rag, np.array(rows), None)
    thick = cover.modifiers.new("s", "SOLIDIFY")
    thick.thickness = 0.0022
    bpy.ops.object.select_all(action="DESELECT")
    cover.select_set(True)
    bpy.context.view_layer.objects.active = cover
    bpy.ops.object.modifier_apply(modifier="s")
    move(0, (0, 0, 0), (-0.13, 0, 0))

    # Rear leg and its hinge
    start = len(parts)
    board((0.038, 1.54, 0.028), (0, 0, 0), beech, 1, 0.006)
    move(start, (0, 0.74, -0.42), (0.24, 0, 0))
    board((0.06, 0.05, 0.02), (0, 1.47, -0.232), brass, 0, 0.004)
    lathe([(0.0001, -0.036), (0.0065, -0.036), (0.0065, 0.036), (0.0001, 0.036)], (0, 1.495, -0.236), brass, 14, (0, 0, math.pi / 2))
    piece("easel")

    # The brush that paints the picture
    paintbrush(walnut, brass, hog, p["red"], 0.29, 1.1, 0.75)
    piece("brush")

    # On the stool: palette with a thumb hole, and a jar of brushes. Same space as the stool, whose seat is at 0.4475 m.
    outline = []
    for t in np.linspace(0, 2 * np.pi, 64, endpoint=False):
        dip = 0.045 * math.exp(-((t - 4.0) / 0.3) ** 2)
        r = 0.148 + 0.008 * math.sin(2 * t + 0.6) - dip
        outline.append((r * math.cos(t), r * 0.78 * math.sin(t)))
    thumb = [(-0.03 + 0.017 * math.cos(t), -0.052 + 0.0125 * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 22, endpoint=False)]
    start = len(parts)
    place(plate(outline, [thumb], 0, 0.0075, birch, 0, 0.0018), (0, 0, 0), FLAT)
    top = 0.0076
    # Dabs around the edge, and smears where they were mixed
    for angle, color, r in ((2.75, "white", 0.019), (2.25, "gold", 0.017), (1.75, "red", 0.0175), (1.22, "plum", 0.0145), (0.72, "blue", 0.0175), (0.2, "sage", 0.0165), (-0.32, "green", 0.0155)):
        blob((0.113 * math.cos(angle), top, -0.086 * math.sin(angle)), r, 0.0095, p[color], (0, rng.random() * 6, 0), (1, 0.85), 0.35, 18)
    for x, z, a, long, color in ((0.02, -0.012, 0.4, 3.2, "gold"), (0.028, 0.004, 0.2, 2.6, "red"), (0.055, 0.03, -0.5, 2.8, "sage"), (0.045, 0.042, -0.4, 2.2, "blue"), (-0.045, -0.012, 0.9, 2.2, "white")):
        blob((x, top, z), 0.0085, 0.0016, p[color], (0, a, 0), (long, 1), 0.3)
    move(start, (-0.03, 0.4482, 0.05), (0, 0.5, 0))
    jar = (0.1, 0.4475, -0.1)
    lathe([(0.0001, 0.0), (0.033, 0.0), (0.0355, 0.003), (0.0365, 0.022)], jar, clay, 30)
    lathe([(0.0365, 0.022), (0.0385, 0.03), (0.0405, 0.055), (0.0395, 0.082), (0.0375, 0.093), (0.0395, 0.1), (0.0395, 0.104), (0.0372, 0.1055), (0.0352, 0.102), (0.0345, 0.09), (0.036, 0.05), (0.0001, 0.048)], jar, glaze, 30)
    for a, y, color in ((1.2, 0.094, "red"), (0.7, 0.088, "blue"), (1.75, 0.09, "gold")):
        out = 0.0388
        blob((jar[0] + math.cos(a) * out, jar[1] + y, jar[2] + math.sin(a) * out), 0.0045, 0.0018, p[color], (math.pi / 2, math.pi / 2 - a, 0), (1, 2.3))
    for lean, tip, color, handle, size, flat in ((-0.27, 0.1, "red", walnut, 1.0, 0.55), (0.06, -0.2, "blue", birch, 0.85, 1), (0.27, 0.16, "gold", walnut, 1.15, 0.45), (-0.08, 0.27, "green", birch, 0.9, 0.7), (0.13, 0.05, "plum", walnut, 0.7, 1)):
        start = paintbrush(handle, tin if size < 1 else brass, hog, p[color], 0.13, size, flat)
        # Bristles up, handle in the jar
        move(start, (0, 0.227, 0), (0, 0, math.pi))
        move(start, (jar[0] + math.sin(lean) * -0.012, jar[1] + 0.052, jar[2] + math.sin(tip) * 0.012), (tip, 0, 0))
        for o in parts[start:]:
            o.data.transform(Matrix.Translation(jar) @ Matrix.Rotation(lean, 4, "Z") @ Matrix.Translation((-jar[0], -jar[1], -jar[2])))
    piece("kit")
    finish_set("easel", 2048, detail={"kit": 1.5, "brush": 1.6})


# ---------- desk ----------

def computer():
    """Everything on the desk. Heights start at the desk top."""
    walnut = wood("walnut", "#5f3823", "#855638", "#a06f4b", 0.42, 10, 0.5)
    alloy = plain("alloy", "#c9bba8", 0.36, 0.55, vary="#d3c6b4", scale=420)
    bezel = plain("bezel", "#3b3230", 0.4)
    felt = cloth("felt", "#4f7260", "#6b907a", scale=380, strength=0.5)
    thread = plain("thread", "#d9c08c", 0.8)
    cream = plain("cream", "#f3e6cf", 0.55, vary="#f8eedb", scale=60)
    tan = plain("tan", "#cfa878", 0.55)
    sage = plain("sage", "#7fa089", 0.55)
    clay = plain("clay", "#cf6a4a", 0.5)
    gold = plain("gold", "#e3a857", 0.5)
    ink = plain("ink", "#5b4433", 0.7)
    cord = cloth("cord", "#b9854f", "#d9ab74", scale=900, strength=0.6)
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    rubber = plain("rubber", "#5a4b40", 0.8)

    # Monitor. The site draws the picture 16 mm in front of its middle, 0.67 x 0.387 m.
    middle = 0.32
    place(plate(rounded(0.692, 0.409, 0.013), [], -0.004, 0.0155, bezel, 0, 0.0022), (0, middle, 0))
    place(plate(rounded(0.692, 0.409, 0.013), [], -0.0125, -0.004, alloy, 0, 0.003), (0, middle, 0))
    place(plate(rounded(0.44, 0.25, 0.05, 9), [], -0.032, -0.011, alloy, 0, 0.0085), (0, middle - 0.01, 0))
    lathe([(0.0001, 0.0006), (0.0022, 0.0004), (0.0026, 0)], (0, middle + 0.1985, 0.0155), rubber, 12, (math.pi / 2, 0, 0))
    lathe([(0.0001, 0.0012), (0.0016, 0.001), (0.002, 0)], (0.32, middle - 0.1985, 0.0155), gold, 10, (math.pi / 2, 0, 0))
    lathe([(0.0001, -0.03), (0.017, -0.03), (0.019, -0.027), (0.019, 0.027), (0.017, 0.03), (0.0001, 0.03)], (0, 0.27, -0.043), alloy, 22, (0, 0, math.pi / 2))
    neck = []
    for k in np.linspace(0, 1, 12):
        w, y = 0.031 - 0.007 * k, 0.006 + 0.265 * k
        z = -0.055 + 0.012 * k ** 2 - 0.004 * math.sin(k * math.pi)
        neck.append([(w * math.copysign(abs(math.cos(t)) ** 0.4, math.cos(t)), y, z + 0.0062 * math.copysign(abs(math.sin(t)) ** 0.7, math.sin(t))) for t in np.linspace(0, 2 * np.pi, 20, endpoint=False) + 0.01])
    solid(sheet(neck, alloy, closed=True, axis=1))
    slab(0.25, 0.0085, 0.18, 0.045, (0, 0.0005, -0.012), alloy, 0.003)
    lathe([(0.02, 0.0), (0.0225, 0.001), (0.0225, 0.003), (0.02, 0.004)], (0, 0.13, -0.0625), brass, 20, (math.pi / 2, 0, 0))
    # Its cable goes down through the hole in the desk
    tube(smooth_line([(0.03, 0.27, -0.03), (0.035, 0.2, -0.075), (0.0, 0.07, -0.1), (-0.05, 0.006, -0.125), (-0.2, 0.0042, -0.15), (-0.4, 0.0042, -0.145), (-0.56, 0.0045, -0.163), (-0.598, -0.015, -0.17)], 9), 0.0036, cord, 7)

    # Felt mat with a stitched edge
    mat_at = (0.04, 0.0, 0.26)
    slab(0.86, 0.0045, 0.34, 0.022, mat_at, felt, 0.0014)
    line = np.array(rounded(0.844, 0.324, 0.016, 7))
    line = np.concatenate([line, line[:1]])
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    verts, faces = [], []
    for s in np.arange(0, along[-1] - 0.006, 0.0105):
        a, b = (np.array([np.interp(q, along, line[:, 0]), np.interp(q, along, line[:, 1])]) for q in (s, s + 0.0065))
        side = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * 0.0011
        for q, h in ((a - side, 0.0046), (b - side, 0.0046), (b + side, 0.0046), (a + side, 0.0046)):
            verts.append((mat_at[0] + q[0], h, mat_at[2] + q[1]))
        faces.append(tuple(range(len(verts) - 4, len(verts)))[::-1])
    part(verts, faces, thread, smooth=False)
    board((0.05, 0.0016, 0.026), (0.425, 0.005, 0.395), plain("tag", "#a35f36", 0.6, vary="#bb7446", scale=190, bumpy=0.2), 0, 0.0007, segments=1)

    # Keyboard with sculpted caps
    start = len(parts)
    unit = 0.0262
    wide, deep = unit * 15 + 0.014, unit * 5 + 0.014
    slab(wide, 0.013, deep, 0.011, (0, 0, 0), walnut, 0.004)
    slab(wide - 0.008, 0.002, deep - 0.008, 0.008, (0, 0.0125, 0), brass, 0.0006)
    slab(unit * 15 + 0.003, 0.0012, unit * 5 + 0.003, 0.004, (0, 0.0142, 0), ink, 0.0003)

    def cap(x, z, w, mat, text="", row=2):
        rows = []
        half, back = w * unit / 2 - 0.0009, unit / 2 - 0.0009
        tilt = (row - 2) * 0.045
        for inset, r, y in ((0, 0.002, 0.0), (0.0005, 0.0022, 0.003), (0.0027, 0.0032, 0.0088), (0.0034, 0.0032, 0.0096), (0.006, 0.0028, 0.0092), (0.0095, 0.0018, 0.0088)):
            loop = rounded(2 * (half - min(inset, half - 0.0004)), 2 * (back - min(inset, back - 0.0004)), min(r, back - min(inset, back - 0.0004)), 3)
            rows.append([(x + u, 0.0155 + y - (v * tilt if y > 0.005 else 0), z + v - (0.0006 if y > 0.005 else 0)) for u, v in loop])
        # Closed along the middle, so wide keys have no gap
        rows.append([(min(max(u, x - half + back), x + half - back), 0.0155 + 0.0087, z) for u, _, _ in rows[-1]])
        solid(sheet(rows, mat, closed=True))
        if text:
            light = mat in (clay, sage)
            label(text, 0.0092 if len(text) == 1 else 0.0062, (x, 0.0155 + 0.00925, z - 0.0004), cream if light else ink, (-math.pi / 2 - math.atan(tilt), 0, 0))

    layout = [
        [("esc", 1, clay), *[(c, 1, cream) for c in "1234567890-="], ("del", 2, tan)],
        [("tab", 1.5, tan), *[(c, 1, cream) for c in "QWERTYUIOP[]"], ("\\", 1.5, tan)],
        [("caps", 1.75, tan), *[(c, 1, cream) for c in "ASDFGHJKL;'"], ("enter", 2.25, sage)],
        [("shift", 2.25, tan), *[(c, 1, cream) for c in "ZXCVBNM,./"], ("shift", 2.75, tan)],
        [("ctrl", 1.25, tan), ("", 1.25, tan), ("alt", 1.25, tan), ("", 6.25, gold), ("alt", 1.25, tan), ("fn", 1.25, tan), ("", 1.25, tan), ("ctrl", 1.25, tan)],
    ]
    for r, keys in enumerate(layout):
        x = -7.5 * unit
        for text, w, mat in keys:
            cap(x + w * unit / 2, (r - 2) * unit, w, mat, text, r)
            x += w * unit
    for s in (-1, 1):
        lathe([(0.0001, -0.004), (0.006, -0.004), (0.0065, 0.002)], (s * 0.17, -0.004, -deep / 2 + 0.016), rubber, 12)
    move(start, (0, 0.0085, 0.27), (0.05, 0, 0))
    # A coiled cable
    k = np.linspace(0, 1, 13 * 11)
    spine = smooth_line([(-0.13, 0.017, 0.2), (-0.13, 0.013, 0.165), (-0.165, 0.0115, 0.135), (-0.235, 0.0115, 0.125), (-0.32, 0.0115, 0.135)], 12)
    where = np.linspace(0, 1, len(spine))
    c = np.stack([np.interp(k, where, spine[:, i]) for i in range(3)], 1)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.cross(d, [0, 1, 0])
    grow = np.clip(np.minimum(k, 1 - k) * 9, 0, 1)[:, None] * 0.0062
    coil = c + (np.cos(k * 13 * 2 * np.pi)[:, None] * side + np.sin(k * 13 * 2 * np.pi)[:, None] * [0, 1, 0]) * grow
    tube(coil, 0.0021, cord, 6)
    tube(smooth_line([spine[-1], (-0.37, 0.006, 0.12), (-0.42, 0.0045, 0.02), (-0.5, 0.0042, -0.1), (-0.585, 0.0045, -0.16), (-0.604, -0.015, -0.172)], 8), 0.0024, cord, 6)

    # Mouse
    start = len(parts)
    rows = []
    for v in np.linspace(0, math.pi, 26):
        front = -math.cos(v)
        half = 0.0315 * (1 - abs(front) ** 3.2) ** 0.42 * (1 - 0.07 * math.cos(front * 2.6)) + 1e-4
        high = 0.0375 * (1 - abs(front) ** 2.6) ** 0.55 * (1 - 0.2 * front) + 1e-4
        rows.append([(half * math.copysign(abs(math.cos(t)) ** 0.8, math.cos(t)), high * math.sin(t) ** 0.72 if 0 < t < math.pi else 0, front * -0.056) for t in np.linspace(0, math.pi, 21)])
    body = solid(sheet(rows, cream))
    skin = BVHTree.FromPolygons([v.co for v in body.data.vertices], [tuple(f.vertices) for f in body.data.polygons])
    on = lambda x, z: Vector(skin.ray_cast(Vector((x, 0.1, z)), Vector((0, -1, 0)))[0] or (x, 0.001, z))
    tube([on(0, z) + Vector((0, 0.0001, 0)) for z in np.linspace(-0.0535, -0.004, 12)], 0.0007, ink, 5)
    tube([on(x, -0.004 + 0.006 * (x / 0.028) ** 2) + Vector((0, 0.0001, 0)) for x in np.linspace(-0.0285, 0.0285, 15)], 0.0007, ink, 5)
    at = on(0, -0.031)
    lathe([(0.0001, -0.0036), (0.0076, -0.0036), (0.0084, -0.0024), (0.0084, 0.0024), (0.0076, 0.0036), (0.0001, 0.0036)], (0, at.y - 0.0035, -0.031), clay, 22, (0, 0, math.pi / 2))
    slab(0.0098, 0.0012, 0.021, 0.0045, (0, at.y - 0.0004, -0.031), ink, 0.0003)
    move(start, (0.32, 0.005, 0.27), (0, 0.12, 0))
    piece("computer")

    # Lamp on two sprung arms. Its shade and bulb light up at night.
    foot, elbow, head = np.array([0, 0.03, 0]), np.array([-0.075, 0.245, -0.045]), np.array([0.055, 0.405, 0.06])
    lathe([(0.0001, 0), (0.072, 0), (0.078, 0.003), (0.078, 0.012), (0.072, 0.017), (0.02, 0.0205), (0.0165, 0.024), (0.0165, 0.034), (0.0001, 0.036)], (0, 0, 0), alloy, 40)
    lathe([(0.0781, 0.005), (0.0792, 0.0065), (0.0792, 0.0085), (0.0781, 0.01)], (0, 0, 0), brass, 40)
    across = np.cross(elbow - foot, head - elbow)
    across /= np.linalg.norm(across)
    for a, b in ((foot, elbow), (elbow, head)):
        for s in (-1, 1):
            tube([a + across * 0.0085 * s, b + across * 0.0085 * s], 0.0034, walnut if a is foot else alloy, 9)
        # Spring
        p, q = a + (b - a) * 0.08, a + (b - a) * 0.4
        axis = (b - a) / np.linalg.norm(b - a)
        side = np.cross(axis, across)
        t = np.linspace(0, 1, 12 * 9)
        tube(p + (q - p) * t[:, None] + 0.0044 * (np.cos(t * 24 * np.pi)[:, None] * across + np.sin(t * 24 * np.pi)[:, None] * side), 0.0009, brass, 4)
    for at in (foot, elbow, head):
        tube([at - across * 0.015, at + across * 0.015], 0.0085, brass, 16)
        for s in (-1, 1):
            tube([at + across * 0.015 * s, at + across * 0.0185 * s], 0.0055, walnut, 12)
    down = np.array([0.34, -0.86, 0.38])
    down /= np.linalg.norm(down)
    spin = Vector((0, -1, 0)).rotation_difference(Vector(down)).to_matrix().to_4x4()

    def hang(o):
        o.data.transform(Matrix.Translation(head) @ spin)
        return o

    hang(lathe([(0.0001, 0.016), (0.014, 0.016), (0.0165, 0.012), (0.0175, -0.022), (0.021, -0.03), (0.021, -0.034)], (0, 0, 0), brass, 24))
    tube([head + across * 0.012 - down * 0.012, elbow + across * 0.0125 + [0, 0.01, 0], foot + across * 0.0125 + [0, 0.004, 0]], 0.0016, cord, 5)
    piece("lamp")
    hang(lathe([(0.02, -0.031), (0.027, -0.036), (0.046, -0.05), (0.063, -0.071), (0.0745, -0.098), (0.079, -0.122), (0.0805, -0.124), (0.0795, -0.1255), (0.0765, -0.122), (0.072, -0.099), (0.0605, -0.073), (0.044, -0.053), (0.02, -0.038)], (0, 0, 0), cream, 40))
    piece("lampShade")
    hang(lathe([(0.0001, -0.036), (0.012, -0.04), (0.014, -0.052), (0.0225, -0.07), (0.0235, -0.082), (0.018, -0.094), (0.0001, -0.099)], (0, 0, 0), cream, 20))
    piece("lampBulb")

    # Mug on a cork coaster, 0.1 m high
    glaze = plain("glaze", "#d4644a", 0.22, vary="#df7a5c", scale=26)
    dip = plain("dip", "#f0ddbd", 0.25, vary="#f8ecd6", scale=30)
    raw = plain("raw", "#b98459", 0.85, vary="#cc9a6e", scale=260, bumpy=0.25)
    coffee, nt, b = base("coffee", 0.4)
    r = nt.nodes.new("ShaderNodeVectorMath")
    r.operation = "LENGTH"
    nt.links.new(grain_coords(nt, (1, 0, 1)), r.inputs[0])
    nt.links.new(ramp(nt, math_node(nt, "MULTIPLY", r.outputs["Value"], 26), [(0.0, "#6b3d22"), (0.72, "#7a4828"), (0.86, "#c48a52"), (0.95, "#8a5530")]), b.inputs["Base Color"])
    cork = plain("cork", "#b98a56", 0.95, vary="#dcb27c", scale=170, bumpy=0.35)
    lathe([(0.0001, 0), (0.05, 0), (0.0515, 0.0012), (0.0515, 0.0045), (0.05, 0.0056), (0.0001, 0.0056)], (0, 0, 0), cork, 36)
    base_y = 0.0056
    lathe([(0.0001, 0.0), (0.031, 0.0), (0.0335, 0.002), (0.0355, 0.008)], (0, base_y, 0), raw, 40)
    turns = [(0.0355 + 0.0058 * math.sin(min(1, k * 1.5) * math.pi / 2) + 0.00035 * math.sin(k * 40), 0.008 + 0.062 * k) for k in np.linspace(0, 1, 22)]
    lathe(turns, (0, base_y, 0), glaze, 40)
    # Pale glaze that ran down from the rim
    a = np.linspace(0, 2 * np.pi, 60, endpoint=False)
    low = 0.066 - 0.007 * np.sin(a * 3 + 1) - 0.006 * np.maximum(0, np.sin(a * 7 + 0.5)) ** 3 - 0.004 * np.sin(a * 5)
    rows = [np.stack([np.cos(a) * r, y if isinstance(y, np.ndarray) else np.full(60, y), np.sin(a) * r], 1) + [0, base_y, 0]
            for r, y in ((0.0413, low), (0.0424, low + 0.0015), (0.0423, 0.08), (0.0418, 0.0915), (0.0412, 0.0935), (0.0398, 0.0944), (0.0384, 0.0935), (0.0378, 0.091), (0.0375, 0.075))]
    solid(sheet(rows, dip, closed=True))
    surface = np.array([[(q * math.cos(t), base_y + 0.0835, q * math.sin(t)) for t in np.linspace(0, 2 * np.pi, 32, endpoint=False)] for q in (0.0002, 0.015, 0.03, 0.0377)])
    part(surface.reshape(-1, 3), [(i * 32 + j, i * 32 + (j + 1) % 32, (i + 1) * 32 + (j + 1) % 32, (i + 1) * 32 + j) for i in range(3) for j in range(32)], coffee, surface.reshape(-1, 3), None)
    face_up(parts[-1])
    ear = bezier([(0.038, 0.078, 0), (0.062, 0.09, 0), (0.076, 0.07, 0), (0.07, 0.05, 0), (0.065, 0.033, 0), (0.052, 0.026, 0), (0.0375, 0.024, 0)], 11)
    d = np.gradient(ear, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    n = np.stack([-d[:, 1], d[:, 0], 0 * d[:, 0]], 1)
    t = np.linspace(0, 2 * np.pi, 14, endpoint=False)
    thick = 0.0042 + 0.0016 * np.abs(np.linspace(-1, 1, len(ear))) ** 2
    solid(sheet([ear[i] + [0, base_y, 0] + thick[i] * np.cos(t)[:, None] * n[i] + thick[i] * 1.65 * np.sin(t)[:, None] * [0, 0, 1] for i in range(len(ear))], glaze, closed=True))
    piece("mug")

    # Pen pot, notebook. These use the desk's own x and z.
    pot = (-0.44, 0, -0.2)
    ribs = np.linspace(0, 2 * np.pi, 88, endpoint=False)
    flute = 0.0011 * np.cos(ribs * 22)
    rows = [np.stack([np.cos(ribs) * (r + f * flute), np.full(88, y), np.sin(ribs) * (r + f * flute)], 1) + pot
            for r, y, f in ((0.0002, 0, 0), (0.033, 0, 0), (0.0355, 0.003, 0), (0.0365, 0.01, 1), (0.0385, 0.086, 1), (0.039, 0.093, 0), (0.0385, 0.0965, 0), (0.0365, 0.097, 0), (0.035, 0.094, 0), (0.0335, 0.03, 0), (0.0002, 0.028, 0))]
    solid(sheet(rows, dip, closed=True))
    timber = plain("timber", "#e2bd8a", 0.7)
    lead = plain("lead", "#4b4340", 0.5)
    pink = plain("pink", "#dc8f86", 0.8)
    for lean, tip, turn, color, high, up in ((0.2, 0.1, 0.4, gold, 0.158, True), (-0.22, 0.05, 1.5, clay, 0.15, True), (0.05, -0.2, 0.2, sage, 0.143, True), (-0.06, 0.22, 0.9, plain("navy", "#3f6187", 0.45), 0.152, False)):
        start = len(parts)
        if up:
            # A pencil: six flat sides, sharpened, with a rubber at the other end
            lathe([(0.0044, 0), (0.0044, high)], (0, 0, 0), color, 6)
            parts[-1].data.polygons.foreach_set("use_smooth", [False] * 6)
            lathe([(0.0044, high), (0.0016, high + 0.0135)], (0, 0, 0), timber, 12)
            lathe([(0.0016, high + 0.0135), (0.0002, high + 0.0185)], (0, 0, 0), lead, 10)
        else:
            lathe([(0.0001, 0), (0.0052, 0.001), (0.0056, high * 0.55), (0.0052, high), (0.0035, high + 0.004), (0.0001, high + 0.0045)], (0, 0, 0), color, 16)
            lathe([(0.0057, high * 0.55), (0.0061, high * 0.555), (0.0061, high * 0.585), (0.0057, high * 0.59)], (0, 0, 0), brass, 16)
            board((0.0026, 0.036, 0.0016), (0, high - 0.02, 0.0072), brass, 1, 0.0007, segments=1)
        move(start, (0, 0, 0), (0, turn, 0))
        move(start, (0, 0.031, 0), (tip, 0, 0))
        for o in parts[start:]:
            o.data.transform(Matrix.Translation(pot) @ Matrix.Rotation(lean, 4, "Z"))
    ruler = board((0.02, 0.19, 0.0022), (0, 0.095, 0), timber, 1, 0.0006, segments=1)
    ruler.data.transform(Matrix.Translation((pot[0] + 0.004, 0.03, pot[2] - 0.016)) @ Matrix.Rotation(-0.1, 4, "X") @ Matrix.Rotation(-0.06, 4, "Z"))

    leather = plain("leather", "#a4482f", 0.55, vary="#bb5b3d", scale=170, bumpy=0.25)
    pages = paper()
    start = book(0.165, 0.019, 0.225, leather, pages, plain("fold", "#823722", 0.6), ())
    board((0.0065, 0.0009, 0.226), (0.056, 0.0194, 0), ink, 2, 0.0003, segments=1)
    for z in (-0.1135, 0.1135):
        board((0.0065, 0.0195, 0.0009), (0.056, 0.0097, z), ink, 1, 0.0003, segments=1)
    ribbon = smooth_line([(-0.02, 0.0095, 0.105), (-0.021, 0.0085, 0.118), (-0.02, 0.0025, 0.127), (-0.013, 0.0012, 0.142), (-0.016, 0.0012, 0.156)], 5)
    sheet([ribbon + [-0.003, 0, 0], ribbon + [0.003, 0, 0]], gold)
    # A fountain pen on top
    pen = len(parts)
    lathe([(0.0001, -0.066), (0.0035, -0.065), (0.0052, -0.055), (0.0058, 0.0)], (0, 0, 0), ink, 18)
    lathe([(0.0062, 0.0), (0.0065, 0.001), (0.0062, 0.055), (0.0045, 0.064), (0.0001, 0.066)], (0, 0, 0), walnut, 18)
    lathe([(0.0062, 0.0), (0.0068, 0.0005), (0.0068, 0.004), (0.0063, 0.0045)], (0, 0, 0), brass, 18)
    board((0.0024, 0.04, 0.0015), (0, 0.036, 0.0078), brass, 1, 0.0006, segments=1)
    move(pen, (-0.022, 0.0258, 0.01), (math.pi / 2, 0.5, 0))
    move(start, (-0.62, 0.0002, 0.17), (0, 0.25, 0))
    piece("things")
    finish_set("computer", 2048, ("lampShade", "lampBulb"), {"mug": 1.15, "things": 1.0, "lamp": 0.9})


# ---------- PC ----------

def pc():
    """A glass-cornered PC on a small table. The site adds the glass, the lights and the turning blades."""
    W, H, D, wall = 0.34, 0.4, 0.44, 0.012
    shell = plain("shell", "#4b382e", 0.42, 0.15, vary="#544035", scale=500)
    dark = plain("dark", "#2c211c", 0.7)
    fabric = plain("fabric", "#3a2c25", 0.8)
    circuit, nt, b = base("circuit", 0.55)
    n = noise(nt, grain_coords(nt, (1, 60, 60)), 1.2, 2, 0.5)
    nt.links.new(ramp(nt, n, [(0.42, "#33291f"), (0.47, "#54463a"), (0.52, "#33291f"), (0.6, "#43372c")]), b.inputs["Base Color"])
    silver = plain("silver", "#c4bdb3", 0.32, 0.75, vary="#b3aca2", scale=300)
    gold = plain("gold", "#d8a955", 0.3, 0.85)
    sleeve = cloth("sleeve", "#d9c19c", "#f3e4c8", scale=900, strength=0.5)
    copper = plain("copper", "#b86f45", 0.35, 0.8)

    for y in (0.011, H - 0.011):
        board((W, 0.022, D), (0, y, 0), shell, 2, 0.006)
    board((W - 0.002, H - 0.02, wall), (0, H / 2, -D / 2 + wall / 2 + 0.0005), shell, 1, 0.003)
    board((wall, H - 0.02, D - 0.002), (W / 2 - wall / 2 - 0.0005, H / 2, 0), shell, 1, 0.003)
    # Roof grille with a brass edge, and a round button
    slab(W * 0.74, 0.0014, D * 0.78, 0.02, (0, H - 0.0002, -0.018), dark, 0.0004)
    for i in range(24):
        board((W * 0.7, 0.0032, 0.0062), (0, H + 0.0015, -0.176 + i * 0.01375), shell, 0, 0.0014, segments=1)
    lathe([(0.0115, 0), (0.0115, 0.0025), (0.0095, 0.003), (0.009, 0.0018), (0.0088, 0.0018), (0.0084, 0.0036), (0.0001, 0.0038)], (W * 0.36, H - 0.0002, D * 0.43), gold, 24)
    for i in range(2):
        board((0.013, 0.0012, 0.0055), (W * 0.24 - i * 0.022, H + 0.0004, D * 0.43), silver, 0, 0.0005, segments=1)
    for x in (-1, 1):
        for z in (-1, 1):
            lathe([(0.0001, -0.0165), (0.0135, -0.0165), (0.0165, -0.011), (0.0165, -0.006), (0.0145, 0.001)], (x * W * 0.38, 0, z * D * 0.38), gold, 22)

    # Motherboard, facing the left glass
    face = W / 2 - 0.0232
    board((0.006, 0.3, 0.24), (W / 2 - 0.02, 0.215, -0.07), circuit, 1, 0.001, segments=1)
    for y, high, z, deep in ((0.3, 0.1, -0.166, 0.034), (0.347, 0.024, -0.09, 0.1)):
        board((0.026, high, deep), (face - 0.012, y, z), silver, 1, 0.004, segments=2)
        for i in range(6):
            if high > deep:
                board((0.0275, 0.0024, deep * 0.8), (face - 0.0135, y - high * 0.38 + i * high * 0.15, z), shell, 2, 0.0005, segments=1)
            else:
                board((0.0275, high * 0.75, 0.0024), (face - 0.0135, y, z - deep * 0.38 + i * deep * 0.15), shell, 1, 0.0005, segments=1)
    board((0.012, 0.06, 0.07), (face - 0.006, 0.105, -0.02), silver, 1, 0.005)
    board((0.0008, 0.034, 0.044), (face - 0.0124, 0.105, -0.02), shell, 1, 0.0003, segments=1)
    for y, z in ((0.222, -0.075), (0.128, -0.12), (0.082, -0.12)):
        board((0.0085, 0.0085, 0.11), (face - 0.004, y, z), dark, 2, 0.0012, segments=1)
    for i in range(16):
        y, z = 0.078 + rng.random() * 0.27, -0.18 + rng.random() * 0.215
        if abs(y - 0.27) < 0.055 and abs(z + 0.08) < 0.05:
            continue
        if i % 3:
            board((0.003, 0.007 + rng.random() * 0.008, 0.007 + rng.random() * 0.008), (face - 0.001, y, z), dark, 1, 0.0005, segments=1)
        else:
            lathe([(0.0001, 0.0095), (0.0034, 0.0095), (0.0036, 0.0085), (0.0036, 0)], (face, y, z), copper, 10, (0, 0, math.pi / 2))
    # Memory. The site adds a light along each stick.
    for i in range(4):
        z = -0.018 + i * 0.013
        board((0.031, 0.1, 0.0068), (W / 2 - 0.0395, 0.275, z), silver if i % 2 else shell, 1, 0.0014, segments=1)
        board((0.008, 0.108, 0.0085), (face - 0.003, 0.275, z), dark, 1, 0.001, segments=1)

    # Water cooler, its hoses and the radiator
    lathe([(0.0001, 0.0265), (0.029, 0.0265), (0.033, 0.024), (0.0345, 0.018), (0.0345, -0.02), (0.037, -0.022), (0.037, -0.025)], (W / 2 - 0.05, 0.27, -0.08), shell, 36, (0, 0, math.pi / 2))
    lathe([(0.0352, 0.0), (0.036, 0.001), (0.036, 0.004), (0.0352, 0.005)], (W / 2 - 0.05, 0.27, -0.08), gold, 36, (0, 0, math.pi / 2))
    for s in (0, 0.03):
        hose = smooth_line([(W / 2 - 0.068, 0.262 + s * 0.6, -0.066 + s * 0.3), (W / 2 - 0.14, 0.27 + s, -0.05), (W / 2 - 0.13, 0.35, s), (W / 2 - 0.1, H - 0.05, 0.03 + s)], 9)
        tube(hose, 0.0066, fabric, 10)
        for end in (0, -4):
            tube(hose[end:end + 4] if end == 0 else hose[-4:], 0.0082, silver, 12)
    board((0.13, 0.026, 0.34), (0.05, H - 0.038, 0), shell, 2, 0.004, segments=1)
    for i in range(30):
        board((0.108, 0.003, 0.0055), (0.05, H - 0.052, -0.152 + i * 0.0105), dark, 0, 0.0008, segments=1)

    # Graphics card
    at = (W / 2 - 0.085, 0.165, -0.055)
    board((0.13, 0.036, 0.27), (at[0], at[1] - 0.002, at[2]), shell, 2, 0.008)
    board((0.128, 0.0045, 0.268), (at[0], 0.1875, at[2]), silver, 2, 0.0016, segments=2)
    for i in range(7):
        board((0.06, 0.0012, 0.0045), (at[0] - 0.012, 0.1902, at[2] + 0.055 + i * 0.0095), shell, 0, 0.0005, segments=1)
    board((0.05, 0.001, 0.05), (at[0] + 0.005, 0.1902, at[2] - 0.045), shell, 0, 0.0004, segments=1)
    for i in range(22):
        board((0.0022, 0.02, 0.0045), (at[0] - 0.0652, at[1] - 0.0045, at[2] - 0.115 + i * 0.011), dark, 1, 0.0006, segments=1)

    # Power supply and pale cables
    board((0.072, 0.07, 0.27), (W / 2 - 0.052, 0.058, -0.06), shell, 2, 0.004, segments=2)
    board((0.001, 0.04, 0.12), (W / 2 - 0.0885, 0.058, -0.06), silver, 2, 0.0004, segments=1)
    for i in range(6):
        y = 0.2 + i * 0.0062
        tube(smooth_line([(face - 0.002, y, 0.043), (face - 0.022, y, 0.056), (face - 0.024, y - 0.004, 0.072), (face + 0.004, y - 0.006, 0.088)], 6), 0.0027, sleeve, 6)
    for i in range(6):
        x = at[0] - 0.03 + i * 0.006
        tube(smooth_line([(x, 0.187, 0.052), (x + 0.004, 0.208, 0.058), (x + 0.03, 0.212, 0.075), (face + 0.004, 0.19 - i * 0.004, 0.084)], 6), 0.0026, sleeve, 6)
    board((0.04, 0.012, 0.012), (at[0] - 0.015, 0.1935, 0.052), dark, 0, 0.002, segments=1)

    # Fan frames. Positions match FANS in src/scene/objects/Pc.tsx.
    fans = [((W / 2 - 0.03, y, 0.145), (0, -math.pi / 2, 0)) for y in (0.085, 0.2, 0.315)]
    fans += [((-0.04, 0.032, z), (-math.pi / 2, 0, 0)) for z in (-0.115, 0, 0.115)] + [((-0.03, 0.3, -D / 2 + 0.03), (0, 0, 0))]
    for where, turn in fans:
        start = len(parts)
        plate(rounded(0.112, 0.112, 0.011), [circle(0.0525, 44)], -0.0105, 0.0085, shell, 0, 0.0014)
        lathe([(0.0001, 0.0066), (0.0125, 0.006), (0.0145, 0.003), (0.0145, -0.008)], (0, 0, 0), fabric, 22, (math.pi / 2, 0, 0))
        lathe([(0.0001, 0.0072), (0.006, 0.0071), (0.0066, 0.0064)], (0, 0, 0), gold, 18, (math.pi / 2, 0, 0))
        for i in range(4):
            spoke = board((0.004, 0.042, 0.003), (0, 0.032, 0), shell, 1, 0.001, segments=1)
            place(spoke, (0, 0, -0.0085), (0, 0, i * math.pi / 2 + 0.5))
        for x in (-1, 1):
            for y in (-1, 1):
                lathe([(0.0001, 0.001), (0.0028, 0.0008), (0.0032, 0)], (x * 0.0465, y * 0.0465, 0.0085), silver, 10, (math.pi / 2, 0, 0))
        move(start, where, turn)
    # The back: ports and card slots
    board((0.036, 0.13, 0.002), (W / 2 - 0.04, 0.31, -D / 2), silver, 1, 0.0006, segments=1)
    for i in range(6):
        board((0.012, 0.009, 0.002), (W / 2 - 0.046 + (i % 2) * 0.014, 0.265 + i * 0.017, -D / 2 - 0.0012), dark, 0, 0.0005, segments=1)
    for i in range(5):
        board((0.1, 0.009, 0.0016), (W / 2 - 0.09, 0.11 + i * 0.018, -D / 2), silver, 0, 0.0005, segments=1)
    piece("case")

    blades = []
    for i in range(7):
        a0 = i / 7 * 2 * math.pi
        grid = []
        for k in np.linspace(0, 1, 5):
            r = 0.013 + 0.034 * k
            grid.append([(r * math.cos(a0 + 0.42 * k + q * (0.42 - 0.08 * k)), r * math.sin(a0 + 0.42 * k + q * (0.42 - 0.08 * k)), q * (0.0062 - 0.0022 * k)) for q in np.linspace(-1, 1, 4)])
        blades.append(sheet(grid, shell))
    piece("blades")

    # Side table, 0.56 m high, with a slatted shelf
    walnut = wood("walnut", "#7a4a2c", "#a2683f", "#bd8252", 0.4, 12, 0.45)
    oak = wood("oak", "#a06b3d", "#c18a55", "#d6a570", 0.45, 11, 0.5)
    slab(0.6, 0.024, 0.56, 0.055, (0, 0.536, 0), walnut, 0.0065)
    for x in (-1, 1):
        for z in (-1, 1):
            top, foot = np.array([x * 0.232, 0.538, z * 0.212]), np.array([x * 0.268, 0, z * 0.248])
            tube([top, top + (foot - top) * 0.5, top + (foot - top) * 0.86], [0.0205, 0.0185, 0.0142], walnut, 14)
            tube([top + (foot - top) * 0.86, foot], [0.0148, 0.0118], gold, 14)
        board((0.022, 0.034, 0.42), (x * 0.234, 0.517, 0), walnut, 2, 0.005)
        board((0.02, 0.024, 0.45), (x * 0.25, 0.19, 0), walnut, 2, 0.005)
    for z in (-0.212, 0.212):
        board((0.46, 0.034, 0.022), (0, 0.517, z), walnut, 0, 0.005)
    for i in range(9):
        board((0.51, 0.013, 0.036), (0, 0.2075, -0.184 + i * 0.046), oak, 0, 0.004, segments=2)
    # A linen box and two books on it
    linen = cloth("linen", "#b98f5c", "#dcb888", scale=620, strength=0.7)
    board((0.23, 0.12, 0.2), (-0.11, 0.275, 0.03), linen, 0, 0.012)
    board((0.238, 0.042, 0.208), (-0.11, 0.322, 0.03), linen, 0, 0.01)
    tube(bezier([(-0.15, 0.285, 0.131), (-0.145, 0.255, 0.156), (-0.075, 0.255, 0.156), (-0.07, 0.285, 0.131)], 10), 0.0052, plain("leather", "#6d4129", 0.6), 7)
    for x in (-0.15, -0.07):
        lathe([(0.0001, 0.004), (0.007, 0.0035), (0.008, 0)], (x, 0.286, 0.1302), gold, 12, (math.pi / 2, 0, 0))
    pages = paper()
    for color, light, y, size, turn in (("#3d5c82", "#4f7198", 0.2142, (0.15, 0.042, 0.2), 1.5), ("#d49f52", "#ebbd74", 0.2566, (0.135, 0.034, 0.18), 1.75)):
        start = book(*size, cloth("cover", color, light, scale=800, strength=0.3), pages, gold)
        move(start, (0.135, y, 0.03), (0, turn, 0))
    piece("pcTable")
    finish_set("pc", 2048, ("blades",), {"case": 1.25, "pcTable": 0.75})


# ---------- speaker, bat and books ----------

def extras():
    walnut = wood("walnut", "#5a3420", "#7f5033", "#9b6943", 0.36, 11, 0.5)
    weave = cloth("weave", "#b79a72", "#e2cba4", scale=520, strength=1.0)
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    paperboard = plain("paperboard", "#54392b", 0.85, vary="#634636", scale=240, bumpy=0.4)
    roll = plain("roll", "#3e2f28", 0.55)
    cap = plain("cap", "#c79a55", 0.3, 0.6)
    rubber = plain("rubber", "#5a4b40", 0.85)

    # Speaker, 0.34 m high: a walnut case around a cloth front
    outer, inner = rounded(0.22, 0.324, 0.022, 7), rounded(0.194, 0.298, 0.012, 7)
    lift = (0, 0.176, 0)
    place(plate(outer, [inner], -0.108, 0.112, walnut, 1, 0.003), lift)
    wells = [circle(r, 48, (0, y - 0.176)) for y, r in ((0.128, 0.071), (0.262, 0.039))]
    place(plate(rounded(0.2, 0.304, 0.012, 7), wells, 0.09, 0.1015, weave, 0, 0.001), lift)
    place(plate(rounded(0.2, 0.304, 0.012, 7), [], -0.106, -0.098, walnut, 1, 0.001), lift)
    for y, r in ((0.128, 0.071), (0.262, 0.039)):
        lathe([(r + 0.0065, 0.1005), (r + 0.0068, 0.1045), (r + 0.005, 0.1072), (r + 0.001, 0.1078), (r - 0.0015, 0.106), (r - 0.002, 0.099)], (0, y, 0), brass, 48, (math.pi / 2, 0, 0))
        # The well behind the cone. Its rubber surround rolls over to the ring.
        lathe([(r - 0.001, 0.0995), (r * 0.8, 0.0925), (0.0001, 0.084)], (0, y, 0), roll, 44, (math.pi / 2, 0, 0))
        for i in range(6 if r > 0.05 else 4):
            a = i / (6 if r > 0.05 else 4) * 2 * math.pi + 0.52
            lathe([(0.0001, 0.0013), (0.0018, 0.0012), (0.0022, 0)], (math.cos(a) * (r + 0.0034), y + math.sin(a) * (r + 0.0034), 0.1072), roll, 8, (math.pi / 2, 0, 0))
    for x, r in ((-0.066, 0.0085), (0.066, 0.0085)):
        rows = []
        t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
        for q, z, edge in ((1.12, 0.1015, 0), (1.12, 0.103, 0), (1, 0.1032, 1), (0.95, 0.1135, 1), (0.8, 0.115, 0), (0.01, 0.1152, 0)):
            ridge = 1 - 0.06 * edge * (np.arange(40) % 2)
            rows.append(np.stack([x + np.cos(t) * r * q * ridge, 0.27 + np.sin(t) * r * q * ridge, np.full(40, z)], 1))
        solid(sheet(rows, brass, closed=True))
    board((0.034, 0.0075, 0.002), (0, 0.0425, 0.102), brass, 0, 0.0008, segments=1)
    for x in (-1, 1):
        for z in (-1, 1):
            lathe([(0.0001, 0), (0.0105, 0), (0.0125, 0.003), (0.0115, 0.0155)], (x * 0.08, 0, z * 0.08), brass, 18)
    piece("speaker")

    # The parts that move with the music
    for y, r, dome in ((0.128, 0.071, 0.023), (0.262, 0.039, 0.017)):
        k = np.linspace(0, math.pi, 8)
        ring = [(r * 0.865 + r * 0.1 * math.cos(q), 0.1005 + r * 0.075 * math.sin(q)) for q in k]
        lathe(ring, (0, y, 0), roll, 44, (math.pi / 2, 0, 0))
        depth = 0.0125 if r > 0.05 else 0.004
        cone = [(r * 0.77 + (dome - r * 0.77) * q, 0.1005 - depth * q ** 0.8 + 0.0004 * math.sin(q * 30)) for q in np.linspace(0, 1, 12)]
        lathe(cone, (0, y, 0), paperboard, 44, (math.pi / 2, 0, 0))
        hat = [(dome * math.cos(q), 0.1005 - depth + dome * 0.5 * math.sin(q)) for q in np.linspace(0, math.pi / 2 - 0.01, 9)]
        lathe(hat, (0, y, 0), cap, 36, (math.pi / 2, 0, 0))
    piece("cones")

    # Table tennis bat, drawn over life size. It lies on the table with its handle towards the viewer.
    s = 1.7
    red, nt, b = base("red", 0.42)
    grip = noise(nt, grain_coords(nt, (1, 1, 1)), 900, 2, 0.5)
    wear = noise(nt, grain_coords(nt, (1, 1, 1)), 9, 4, 0.6)
    nt.links.new(ramp(nt, wear, [(0.3, "#b52f2b"), (0.7, "#cf4439")]), b.inputs["Base Color"])
    nt.links.new(ramp(nt, wear, [(0.35, 0.34), (0.65, 0.58)]), b.inputs["Roughness"])
    bump(nt, b, grip, 0.25, 0.001)
    black = plain("black", "#2f2a2b", 0.55)
    ply = wood("ply", "#cda06a", "#e2bd8a", "#f0d5a8", 0.45, 9, 0.5)
    core = wood("core", "#8f5b37", "#ab7148", "#c08a5c", 0.5, 9, 0.5)
    tape = plain("tape", "#b0703f", 0.75, vary="#c98a55", scale=120, bumpy=0.3)

    def outline(grow, cut=None):
        """The bat from above: a head that narrows into a neck. x across, y towards the tip."""
        side = bezier([(0.0, 0.1265), (0.045, 0.1265), (0.077, 0.094), (0.077, 0.047), (0.077, 0.006), (0.05, -0.022), (0.026, -0.036), (0.0165, -0.042), (0.0145, -0.05), (0.0145, -0.06)], 13)
        pts = np.concatenate([side, (side[1:] * [-1, 1])[::-1]])
        d = np.roll(pts, -1, 0) - np.roll(pts, 1, 0)
        n = np.stack([-d[:, 1], d[:, 0]], 1)
        n /= np.linalg.norm(n, axis=1)[:, None] + 1e-9
        pts = pts + n * grow
        if cut is not None:
            pts = pts[pts[:, 1] > cut]
        return pts * s

    height = 0.02
    for z0, z1, mat, grow, cut, bevel in ((-0.0046, -0.0018, ply, 0, None, 0), (-0.0018, 0.0018, core, 0.0002, None, 0), (0.0018, 0.0046, ply, 0, None, 0),
                                          (0.0047, 0.0062, plain("sponge", "#e9b657", 0.9), -0.0008, -0.021, 0), (0.0062, 0.009, red, -0.0006, -0.0215, 0.0008), (-0.0085, -0.0047, black, -0.0006, -0.0215, 0.0008)):
        place(plate(outline(grow, cut), [], z0, z1, mat, 1, bevel), (0, height, 0), FLAT)
    # Edge tape around the head
    rim = outline(0.0005, -0.012) / s
    solid(sheet([[(x * s, height + y, -z * s) for x, z in rim] for y in (-0.0056, 0.0066)], plain("edge", "#6d4129", 0.5)))
    # Flared handle wrapped in soft tape
    rows = []
    n = 90
    for i, k in enumerate(np.linspace(0, 1, n)):
        flare = 0.0142 + 0.0022 * k ** 3 - 0.0008 * math.sin(k * math.pi)
        t = np.linspace(0, 2 * np.pi, 22, endpoint=False)
        step = ((k * 9 + t / (2 * np.pi)) % 1)
        ridge = 0.0009 * np.minimum(1, step * 7) * (1 - 0.7 * step)
        end = 1 - 0.25 * max(0, (k - 0.965) / 0.035) ** 2 - 0.12 * max(0, (0.03 - k) / 0.03)
        c, q = np.cos(t), np.sin(t)
        x = np.sign(c) * np.abs(c) ** 0.75 * (flare + ridge) * end
        y = np.sign(q) * np.abs(q) ** 0.75 * (0.0104 + ridge) * end
        rows.append(np.stack([x * s, height + y * s, (0.036 + k * 0.1) * s + 0 * x], 1))
    solid(sheet(rows, tape, closed=True, axis=2))
    lathe([(0.0001, 0.003), (0.012, 0.0025), (0.0148, 0.0)], (0, 0, 0), walnut, 24)
    parts[-1].data.transform(Matrix.Translation((0, height, 0.1355 * s)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Diagonal((1.55, 1, 1.0, 1)))
    lathe([(0.0001, 0.0014), (0.006, 0.0012), (0.0068, 0)], (0, height + 0.0193, 0.052 * s), brass, 20)
    piece("bat")

    # Ball, with its middle at 0
    shell = plain("shell", "#f8efdf", 0.42, vary="#fdf7ea", scale=40)
    r = 0.036
    k = np.linspace(-math.pi / 2, math.pi / 2, 19)
    ball = lathe([(max(0.0002, r * math.cos(q)), r * math.sin(q)) for q in k], (0, 0, 0), shell, 30, (0.5, 0, 0.35))
    solid(ball)
    ring = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    seam = tube(np.stack([np.cos(ring) * (r - 0.0002), 0 * ring, np.sin(ring) * (r - 0.0002)], 1), 0.0005, plain("seam", "#e3d3b6", 0.5), 5, True)
    place(seam, (0, 0, 0), (0.5, 0, 0.35))
    print_ = plain("print", "#c4573f", 0.5)
    turn = Matrix.Rotation(0.35, 3, "X")
    for i in (-1, 0, 1):
        points = [(i * 0.0095 + math.sin(a) * q, math.cos(a) * q) for a, q in ((j * math.pi / 5, 0.0042 if j % 2 == 0 else 0.0018) for j in range(10))]
        verts = [turn @ (Vector((x, r, -z)).normalized() * (r + 0.00025)) for x, z in points + [(i * 0.0095, 0)]]
        part(verts, [(j, (j + 1) % 10, 10)[::-1] for j in range(10)], print_, smooth=False)
        parts[-1].data.update()
        if parts[-1].data.polygons[0].normal.y < 0:
            parts[-1].data.flip_normals()
    piece("ball")

    # Three books in a pile, spines towards the viewer
    pages = paper()
    gold = plain("gold", "#dcb163", 0.35, 0.8)
    for w, h, d, turn, y, colors, bands in ((0.232, 0.045, 0.3, 0.0, 0, ("#3d5c82", "#4f7198"), (0.12, 0.17, 0.83, 0.88)), (0.212, 0.035, 0.27, 0.2, 0.0452, ("#cf9845", "#e6b565"), (0.2, 0.8)), (0.182, 0.04, 0.25, -0.15, 0.0804, ("#a4482f", "#bd5f42"), (0.1, 0.15, 0.5, 0.85, 0.9))):
        start = book(w, h, d, cloth("cover", *colors, scale=700, strength=0.35), pages, gold, bands)
        board((0.0006, h * 0.5, d * 0.3), (-w / 2 - 0.0053, h / 2, 0), gold if h > 0.04 else plain("title", "#f5ead2", 0.7), 2, 0.0002, segments=1)
        if y > 0.07:
            ribbon = smooth_line([(0.0, h * 0.45, d / 2 - 0.01), (0.0, h * 0.42, d / 2 + 0.006), (0.004, -0.012, d / 2 + 0.013), (-0.002, -0.036, d / 2 + 0.012)], 6)
            sheet([ribbon + [-0.0035, 0, 0], ribbon + [0.0035, 0, 0]], plain("ribbon", "#7fa58c", 0.6))
        move(start, (0, y, 0), (0, math.pi / 2 + turn, 0))
    piece("bookPile")

    # Wall clock, facing +z with its middle at 0. The site turns the hands.
    dark = wood("dark", "#4a2b1a", "#6d4329", "#865638", 0.4, 9, 0.5)
    dial = plain("dial", "#f6ead3", 0.6, vary="#fbf3e2", scale=9)
    ink = plain("ink", "#4a3325", 0.6)
    clay = plain("clay", "#c9583c", 0.45)
    OUT = (math.pi / 2, 0, 0)
    lathe([(0.186, 0), (0.199, 0.004), (0.2045, 0.016), (0.202, 0.03), (0.194, 0.0395), (0.186, 0.041), (0.1795, 0.0375), (0.1765, 0.026)], (0, 0, 0), walnut, 72, OUT)
    lathe([(0.1775, 0.027), (0.177, 0.0335), (0.1745, 0.0348), (0.1715, 0.033), (0.1705, 0.027)], (0, 0, 0), brass, 72, OUT)
    lathe([(0.1735, 0.0285), (0.15, 0.028), (0.0001, 0.028)], (0, 0, 0), dial, 64, OUT)
    lathe([(0.1115, 0.0281), (0.1112, 0.0286), (0.1098, 0.0286), (0.1095, 0.0281)], (0, 0, 0), brass, 64, OUT)
    for i in range(60):
        a = i / 60 * 2 * math.pi
        start = len(parts)
        if i % 15 == 0:
            label(["12", "3", "6", "9"][i // 15], 0.042, (math.sin(a) * 0.133, math.cos(a) * 0.133 - 0.001, 0.0286), ink)
        elif i % 5 == 0:
            board((0.0062, 0.026, 0.003), (0, 0.146, 0.0286), brass, 1, 0.001, segments=2)
        if i % 5:
            board((0.0014, 0.006, 0.0006), (0, 0.163, 0.0283), ink, 1, 0)
        else:
            lathe([(0.0001, 0.0014), (0.0022, 0.0012), (0.0028, 0)], (0, 0.164, 0.0282), brass, 10, OUT)
        if i % 15 == 0:
            parts[-1].data.transform(Matrix.Rotation(-a, 4, "Z"))
        else:
            move(start, (0, 0, 0), (0, 0, -a))
    piece("clock")
    for name, long, tail, w0, w1, mat in (("hourHand", 0.088, 0.02, 0.0052, 0.0078, dark), ("minuteHand", 0.137, 0.026, 0.0038, 0.0056, dark)):
        plate([(-w0, -tail), (w0, -tail), (w1, long * 0.72), (0, long), (-w1, long * 0.72)], [], 0, 0.0022, mat, 1, 0.0007)
        lathe([(0.0001, 0.0026), (0.0095, 0.0024), (0.0105, 0.0)], (0, 0, 0), mat, 20, OUT)
        piece(name)
    plate([(-0.0013, -0.038), (0.0013, -0.038), (0.0007, 0.15), (-0.0007, 0.15)], [], 0, 0.0014, clay, 1, 0.0003)
    lathe([(0.0001, 0.0018), (0.0055, 0.0017), (0.0062, 0.0)], (0, -0.036, 0), clay, 18, OUT)
    lathe([(0.0001, 0.006), (0.004, 0.0055), (0.0068, 0.0035), (0.0075, 0)], (0, 0, 0), brass, 22, OUT)
    piece("secondHand")

    # Waste paper bin, 0.31 m high: oak slats around a cloth lining, with brass bands
    oak = wood("oak", "#a87243", "#c8925c", "#dcae7a", 0.48, 9, 0.5)
    lining = cloth("lining", "#c4a981", "#e2cba6", scale=520, strength=0.6)
    count = 26
    radius = lambda y: 0.098 + 0.105 * y
    for i in range(count):
        a = i / count * 2 * math.pi
        slat = board((2 * math.pi * radius(0.29) / count * 0.9, 0.28, 0.0085), (0, 0.158, 0), oak, 1, 0.003, (0.1046, 0, 0), 2, radius(0.02) / radius(0.29))
        place(slat, (0, 0, radius(0.158)))
        place(slat, (0, 0, 0), (0, a, 0))
    for y in (0.06, 0.245):
        out = radius(y) + 0.0044
        lathe([(out, y - 0.0085), (out + 0.0024, y - 0.007), (out + 0.0024 + 0.0015, y + 0.007), (out + 0.0016, y + 0.0085)], (0, 0, 0), brass, 52)
    r = radius(0.3)
    lathe([(r + 0.0065, 0.29), (r + 0.0095, 0.297), (r + 0.008, 0.307), (r, 0.311), (r - 0.007, 0.307), (r - 0.0085, 0.297), (r - 0.007, 0.288)], (0, 0, 0), walnut, 52)
    lathe([(r - 0.006, 0.295), (radius(0.15) - 0.005, 0.15), (radius(0.03) - 0.005, 0.03), (0.0001, 0.024)], (0, 0, 0), lining, 48)
    lathe([(0.0001, 0.0), (0.099, 0.0), (0.103, 0.004), (0.104, 0.02), (0.098, 0.024)], (0, 0, 0), walnut, 48)
    sheets = [plain("sheet", "#f1e7d3", 0.95, vary="#fdf8ec", scale=26), plain("note", "#e9b85f", 0.95, vary="#f2c878", scale=26)]
    crumple = np.random.default_rng(11)
    for x, y, z, size, kind in ((-0.048, 0.225, 0.03, 0.055, 0), (0.05, 0.23, 0.026, 0.05, 0), (0.004, 0.222, -0.056, 0.054, 1), (0.006, 0.282, 0.002, 0.05, 0), (0.0, 0.14, 0.0, 0.085, 0)):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
        # Creases: each random plane pushes in whatever lies beyond it
        planes = crumple.normal(size=(34, 3))
        planes /= np.linalg.norm(planes, axis=1)[:, None]
        cuts = crumple.uniform(0.76, 0.95, 34)
        for v in bm.verts:
            p = np.array(v.co)
            for n, cut in zip(planes, cuts):
                over = p @ n - cut
                if over > 0:
                    p = p - n * over * 2.1
            v.co = p * size * (1 + crumple.normal() * 0.045)
        verts, faces = [tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces]
        bm.free()
        place(part(verts, faces, sheets[kind], smooth=False), (x, y, z), (crumple.random() * 6, crumple.random() * 6, 0))
    piece("bin")
    finish_set("extras", 2048, detail={"ball": 1.4, "bat": 1.3, "cones": 1.2, "clock": 1.2})


# ---------- curtains ----------

def curtains():
    """Two linen curtains, hung from rings, tied back and left to settle. x = 0 is the middle of the window and z = 0 the rod."""
    linen, nt, b = base("linen", 0.95)
    b.inputs["Roughness"].default_value = 0.95
    across = noise(nt, grain_coords(nt, (14, 330, 1)), 1, 3, 0.6)
    along = noise(nt, grain_coords(nt, (330, 14, 1)), 1, 3, 0.6)
    broad = noise(nt, grain_coords(nt, (1, 1, 1)), 4, 4, 0.6)
    height = math_node(nt, "ADD", math_node(nt, "MULTIPLY", across, 0.5), math_node(nt, "MULTIPLY", along, 0.5))
    tone = math_node(nt, "ADD", math_node(nt, "MULTIPLY", height, 0.75), math_node(nt, "MULTIPLY", broad, 0.25))
    split = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(grain_coords(nt, (1, 1, 1)), split.inputs[0])
    body = ramp(nt, tone, [(0.34, "#ecc48e"), (0.66, "#ffe6c0")])
    for low, high, dark, light in ((0.115, 0.165, "#a9553a", "#cd7a55"), (0.18, 0.19, "#5f8069", "#86a58d"), (0.09, 0.1, "#5f8069", "#86a58d")):
        inside = math_node(nt, "MULTIPLY", math_node(nt, "GREATER_THAN", split.outputs[1], low), math_node(nt, "LESS_THAN", split.outputs[1], high))
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(inside, mix.inputs["Factor"])
        nt.links.new(body, mix.inputs[6])
        nt.links.new(ramp(nt, tone, [(0.34, dark), (0.66, light)]), mix.inputs[7])
        body = mix.outputs[2]
    nt.links.new(body, b.inputs["Base Color"])
    bump(nt, b, height, 0.45, 0.002)
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    rope = plain("rope", "#a9553a", 0.85, vary="#cf8458", scale=300, bumpy=0.4)

    TOP, TIE, SPAN, FLAT_WIDTH, PLEATS = 2.432, 0.98, 0.54, 1.12, 7
    cols, rows = 127, 100
    made = []
    # Middle of each curtain's top, and where it is tied
    for side, center, tied in ((-1, -1.19, -1.6), (1, 1.385, 1.6)):
        u = np.linspace(0, 1, cols)
        # Pleats: as deep as it takes to gather the flat width into the span
        depth = 0.0315
        x = (u - 0.5) * SPAN
        z = np.sin(u * PLEATS * 2 * np.pi) * depth * (1 + 0.12 * np.sin(u * 17 + side))
        ys = TOP - np.linspace(0, 1, rows) * (TOP - 0.02)
        co = np.array([[(center + x[j], -z[j], y) for j in range(cols)] for y in ys])
        faces = [(i * cols + j, i * cols + j + 1, (i + 1) * cols + j + 1, (i + 1) * cols + j) for i in range(rows - 1) for j in range(cols - 1)]
        grain = np.array([[(u[j] * FLAT_WIDTH + side, y, 0) for j in range(cols)] for y in ys]).reshape(-1, 3)
        o = part(co.reshape(-1, 3), faces, linen, grain, None, keep=True)
        o.shape_key_add(name="Basis")
        key = o.shape_key_add(name="tied")
        row = int(np.argmin(np.abs(ys - TIE)))
        pin = o.vertex_groups.new(name="pin")
        pin.add(list(range(cols * 2)), 1, "REPLACE")
        for q in (row - 1, row, row + 1):
            pin.add([q * cols + j for j in range(cols)], 1, "REPLACE")
            for j in range(cols):
                bunch = 0.056 * (u[j] - 0.5) * 2
                key.data[q * cols + j].co = (tied + bunch, -z[j] * 0.95 * math.sqrt(max(0.08, 1 - ((u[j] - 0.5) * 2) ** 2)) + 0.012, ys[q] + 0.055 - (q - row) * 0.004)
        key.value = 0
        key.keyframe_insert("value", frame=1)
        key.value = 1
        key.keyframe_insert("value", frame=46)
        bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0.062, 1), rotation=(math.pi / 2, 0, 0))
        wall = bpy.context.object
        collider(wall, 0.004)
        bpy.context.scene.gravity = (0, 0, -9.81)
        simulate(o, 105, quality=8, mass=0.22, tension_stiffness=22, compression_stiffness=14, shear_stiffness=4, bending_stiffness=0.09,
                 vertex_group_mass="pin", pin_stiffness=1, air_damping=2.2, distance_min=0.004, collision_quality=2)
        bpy.data.objects.remove(wall)
        co = np.array([v.co[:] for v in o.data.vertices]).reshape(rows, cols, 3)
        print("curtain", side, "from", co.min((0, 1)).round(3), "to", co.max((0, 1)).round(3), flush=True)
        # Fewer rows than were simulated, but every fold
        keep = np.unique(np.r_[np.arange(0, rows, 2), rows - 1])
        verts = np.stack([co[keep][..., 0], co[keep][..., 2], -co[keep][..., 1]], -1)
        low = sheet(verts, linen, grain.reshape(rows, cols, 3)[keep], None)
        parts.pop()
        uv = low.data.uv_layers.new(name="UVMap").data
        left = 0.004 if side < 0 else 0.468
        for f in low.data.polygons:
            for loop, v in zip(f.loop_indices, f.vertices):
                i, j = divmod(v, cols)
                uv[loop].uv = (left + 0.456 * u[j], 0.004 + 0.992 * (1 - keep[i] / (rows - 1)))
        low.data.update()
        if sum(f.normal.z * f.area for f in low.data.polygons) < 0:
            low.data.flip_normals()
        bpy.data.objects.remove(o)
        low.name = low.data.name = "curtainLeft" if side < 0 else "curtainRight"
        made.append(low)

        # Rings on the rod, one for each pleat
        for i in range(PLEATS):
            at = center + ((i + 0.25) / PLEATS - 0.5) * SPAN
            t = np.linspace(0, 2 * np.pi, 22, endpoint=False)
            tube(np.stack([at + 0 * t + 0.002 * np.sin(t + i), 2.465 + np.sin(t) * 0.0205, np.cos(t) * 0.0205], 1), 0.0024, brass, 6, True)
            tube([(at, 2.4455, 0.0), (at, 2.428, depth * 0.5), (at, 2.42, depth * 0.95)], 0.0017, brass, 5)
        # Tie: a twisted cord around the bunch, held by a hook on the wall, with a tassel
        t = np.linspace(0, 2 * np.pi, 90, endpoint=False)
        for turn in (0, math.pi):
            twist = t * 16 + turn
            r = 0.0042
            loop = np.stack([tied + np.cos(t) * (0.066 + r * np.cos(twist)), TIE + 0.055 + 0.018 * np.cos(t) * side + r * np.sin(twist), -0.012 + np.sin(t) * (0.044 + r * np.cos(twist))], 1)
            tube(loop, 0.0048, rope, 6, True)
        hook = (tied + side * 0.075, TIE + 0.08, -0.05)
        tube(smooth_line([(hook[0], hook[1], -0.096), hook, (hook[0], hook[1] + 0.004, -0.018), (hook[0] + side * 0.003, hook[1] + 0.022, -0.008)], 6), 0.0042, brass, 8)
        lathe([(0.0001, 0.005), (0.016, 0.004), (0.019, 0.0)], (hook[0], hook[1], -0.098), brass, 20, (math.pi / 2, 0, 0))
        x, y = tied - side * 0.018, TIE + 0.045
        lathe([(0.0001, 0), (0.0075, -0.003), (0.0095, -0.011), (0.0065, -0.019)], (x, y, 0.038), rope, 14)
        lathe([(0.0066, -0.018), (0.0082, -0.02), (0.0082, -0.026), (0.0066, -0.028)], (x, y, 0.038), brass, 14)
        fringe = np.linspace(0, 2 * np.pi, 28, endpoint=False)
        ripple = 1 + 0.14 * (np.arange(28) % 2)
        solid(sheet([np.stack([x + np.cos(fringe) * r * ripple, np.full(28, y + h), 0.038 + np.sin(fringe) * r * ripple], 1) for r, h in ((0.006, -0.027), (0.0105, -0.04), (0.012, -0.085), (0.0002, -0.083))], rope, closed=True, axis=1))

    # Rod with turned ends and brackets
    tube([(-1.68, 2.465, 0), (1.68, 2.465, 0)], 0.0105, brass, 16)
    for s in (-1, 1):
        lathe([(0.0105, -0.004), (0.0165, 0), (0.0165, 0.006), (0.0095, 0.011), (0.017, 0.021), (0.0215, 0.034), (0.017, 0.047), (0.007, 0.056), (0.0001, 0.058)], (s * 1.68, 2.465, 0), brass, 24, (0, 0, -s * math.pi / 2))
        tube([(s * 1.58, 2.465, -0.099), (s * 1.58, 2.465, 0)], 0.007, brass, 10)
        lathe([(0.0001, 0.006), (0.02, 0.0045), (0.024, 0)], (s * 1.58, 2.465, -0.0995), brass, 22, (math.pi / 2, 0, 0))
    hardware = join(list(parts), "hardware")
    unwrap(hardware)
    data = hardware.data.uv_layers.active.data
    uv = np.empty(len(data) * 2, np.float32)
    data.foreach_get("uv", uv)
    data.foreach_set("uv", (uv.reshape(-1, 2) * [0.066, 0.996] + [0.932, 0.002]).astype(np.float32).ravel())
    hardware.data.uv_layers.active.name = "UVMap"
    whole = join([made[0], made[1], hardware], "curtains")
    to_blender(whole)
    bake(whole, 2048, shade=0.42)
    save("curtains", [whole])


# ---------- rug ----------

def rug():
    """A round braided wool rug with a fringe. Each stitch gets one colour, as in real weaving."""
    size, reach = 2048, 1.225
    R = 1.17
    y, x = np.mgrid[0:size, 0:size].astype(np.float32)
    x, y = ((x + 0.5) / size * 2 - 1) * reach, ((y + 0.5) / size * 2 - 1) * reach
    r, a = np.hypot(x, y), np.arctan2(y, x)
    band = 0.0146
    ring = np.floor(r / band)
    middle = (ring + 0.5) * band
    v = (r / band - ring) * 2 - 1
    count = np.maximum(6, np.round(2 * np.pi * middle / 0.021))
    phase = ((a / (2 * np.pi)) % 1) * count + 0.5 * np.abs(v) + ring * 0.37
    stitch = np.floor(phase)
    u = phase - stitch
    at = ((stitch + 0.4 - ring * 0.37) / count) * 2 * np.pi

    c = lambda s: np.array([int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)], np.float32)
    k = middle / R * 512
    color = np.empty((size, size, 3), np.float32)
    color[:] = c("#c4694a")
    for edge, tone in ((486, "#f0dab4"), (460, "#d98f4e"), (424, "#f0dab4"), (300, "#7f9c86"), (272, "#f0dab4"), (196, "#e4c48f"), (180, "#f0dab4"), (120, "#d98f4e"), (92, "#f3e2c2"), (30, "#c4694a")):
        color[k < edge] = c(tone)
    # Diamonds, with a smaller one inside each, and dots between them
    slot = 2 * np.pi / 24
    away = (at + slot / 2) % slot - slot / 2
    dx, dy = np.abs(away * k), np.abs(k - 362)
    color[(dx / 29 + dy / 43 < 1) & (k > 300) & (k < 424)] = c("#c4694a")
    color[(dx / 12 + dy / 19 < 1)] = c("#f0dab4")
    half = np.abs((at % slot) - slot / 2) * k
    color[(half < 7) & (np.abs(k - 362) < 9)] = c("#7f9c86")

    def soft(cells, seed):
        g = np.random.default_rng(seed).random((cells + 2, cells + 2)).astype(np.float32)
        gy, gx = (y / reach + 1) / 2 * cells, (x / reach + 1) / 2 * cells
        iy, ix = gy.astype(int), gx.astype(int)
        fy, fx = gy - iy, gx - ix
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        return (g[iy, ix] * (1 - fx) + g[iy, ix + 1] * fx) * (1 - fy) + (g[iy + 1, ix] * (1 - fx) + g[iy + 1, ix + 1] * fx) * fy

    each = np.modf(np.abs(np.sin(stitch * 12.9898 + ring * 78.233) * 43758.5453))[0]
    height = np.clip(np.sin(np.pi * u), 0, 1) ** 0.55 * np.clip(np.cos(np.pi * v / 2), 0, 1) ** 0.5
    fibre = np.sin((u * 3 + v * 1.4) * 2 * np.pi)
    color *= (0.9 + 0.16 * each)[..., None]
    color *= (0.58 + 0.44 * height + 0.025 * fibre)[..., None]
    color *= (0.94 + 0.12 * soft(9, 1))[..., None]
    height = height + 0.06 * fibre
    # One corner of the picture is yarn for the fringe
    corner = (x < -0.88 * reach) & (y < -0.88 * reach)
    strand = np.sin((x * 2.2 + y * 1.0) * 300)
    color[corner] = (c("#ecd6b0") * (0.92 + 0.06 * strand)[..., None])[corner]
    height[corner] = (0.4 * strand)[corner]
    gy, gx = np.gradient(height * 3.2)
    normal = np.stack([-gx, -gy, np.ones_like(gx)], -1)
    normal = normal / np.linalg.norm(normal, axis=-1, keepdims=True) * 0.5 + 0.5

    m = bpy.data.materials.new("rug")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 1

    def picture(name, p, space):
        p = np.concatenate([np.clip(p, 0, 1), np.ones((size, size, 1))], -1).astype(np.float32)
        image = bpy.data.images.new(name, size, size, alpha=False)
        image.colorspace_settings.name = space
        image.pixels.foreach_set(p.ravel())
        image.pack()
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = image
        return n.outputs[0]

    nt.links.new(picture("rugcolor", color, "sRGB"), b.inputs["Base Color"])
    n = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(picture("rugnormal", normal, "Non-Color"), n.inputs["Color"])
    nt.links.new(n.outputs[0], b.inputs["Normal"])

    # The surface sinks and lifts a little, and its edge is not a perfect circle
    around = 144
    t = np.linspace(0, 2 * np.pi, around, endpoint=False)
    wave = 0.0035 * np.sin(t * 5 + 1) + 0.0025 * np.sin(t * 11) + 0.0015 * np.sin(t * 23 + 2)
    rows = []
    for q, h in ((0.0005, 0.0165), (0.25, 0.017), (0.5, 0.0162), (0.75, 0.017), (0.9, 0.0168), (0.965, 0.0172), (0.988, 0.0155), (0.997, 0.0105), (1.0, 0.004), (0.998, 0.0005)):
        far = R * q + wave * q ** 6 * (h > 0.004 or 1)
        lift = 0.0016 * np.sin(t * 7 + q * 5) * q ** 4 * (h > 0.01) + 0.0009 * np.sin(t * 4 + q * 9) * (h > 0.01)
        rows.append(np.stack([np.cos(t) * far, h + lift, np.sin(t) * far], 1))
    plush = plain("x", "#ffffff")
    top = solid(sheet(rows, plush, closed=True))
    # Fringe: small bundles of yarn lying on the floor
    count, verts, faces = 168, [], []
    for i in range(count):
        a0 = i / count * 2 * math.pi
        edge = R + np.interp(a0, t, wave, period=2 * np.pi)
        for s in (-0.5, 0.5):
            swing, length = rng.normal() * 0.09 + s * 0.12, 0.052 + rng.random() * 0.01
            first = len(verts)
            for j, (k, w, h) in enumerate(((-0.1, 0.0052, 0.0085), (0.2, 0.0062, 0.0062), (0.7, 0.0066, 0.0046), (1, 0.0058, 0.0026))):
                angle = a0 + s * 0.012 + swing * max(0, k) ** 1.4 * length / R
                far = edge - 0.002 + k * length
                for d, up in ((-w, 0.0004), (0, h), (w, 0.0004)):
                    verts.append((math.cos(angle) * far - math.sin(angle) * d, up, math.sin(angle) * far + math.cos(angle) * d))
                if j:
                    faces += [(first + j * 3 - 3 + e, first + j * 3 - 2 + e, first + j * 3 + 1 + e, first + j * 3 + e) for e in (0, 1)]
    fringe = part(verts, faces, plush)
    face_up(fringe)
    for o in (top, fringe):
        layer = o.data.uv_layers.new(name="UVMap").data
        for f in o.data.polygons:
            for loop, i in zip(f.loop_indices, f.vertices):
                p = o.data.vertices[i].co
                if o is top:
                    layer[loop].uv = (0.5 + p.x / reach / 2, 0.5 - p.z / reach / 2)
                else:
                    layer[loop].uv = (0.008 + (i % 3) * 0.004 + (i // 24 % 6) * 0.006, 0.006 + (i % 12 // 3) * 0.012)
        o.data.materials.clear()
        o.data.materials.append(m)
        o.data.attributes.remove(o.data.attributes["grain"])
    whole = join([top, fringe], "rug")
    parts.clear()
    to_blender(whole)
    save("rug", [whole])


# ---------- wall ----------

def outlines(d):
    """The closed lines of an SVG path, y down, with curves split into short straight pieces."""
    loops, line, at, start, control, previous = [], [], np.zeros(2), np.zeros(2), None, ""
    tokens = re.findall(r"[a-zA-Z]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", d)
    size = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "A": 7, "Z": 0}
    i, command = 0, ""
    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
        kind, relative = command.upper(), command.islower()
        n = [float(t) for t in tokens[i:i + size[kind]]]
        i += size[kind]
        if kind == "Z":
            loops.append(np.array(line))
            line, at = [], start
        elif kind in "HV":
            axis = "HV".index(kind)
            at = at.copy()
            at[axis] = n[0] + (at[axis] if relative else 0)
            line.append(at)
        else:
            # The logos only have very shallow arcs, so a straight line will do
            p = np.array(n[-2:] if kind == "A" else n).reshape(-1, 2) + (at if relative else 0)
            if kind == "M":
                if line:
                    loops.append(np.array(line))
                start, line, command = p[0], [], "l" if relative else "L"
            if kind in "CS":
                if kind == "S":
                    p = np.vstack([2 * at - control if previous in "CS" else at, p])
                control = p[1]
                # More pieces where the line bends more
                bend = np.linalg.norm(at - 2 * p[0] + p[1]) + np.linalg.norm(p[0] - 2 * p[1] + p[2])
                steps = int(np.clip(math.sqrt(bend / outlines.fine), 1, 14))
                line += [q for q in bezier([at, *p], steps)[1:-1]]
            at = p[-1]
            line.append(at)
        previous = kind
    return loops + ([np.array(line)] if line else [])


def cutout(loops, z0, z1, mat, scale, middle, bevel):
    """Raised flat shapes on the wall, from SVG lines. Their backs are left out."""
    outlines_up = []
    for q in loops:
        q = (np.asarray(q) - middle) * [scale, -scale]
        keep = np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-5
        outlines_up.append(q[keep])
    o = plate(outlines_up[0], outlines_up[1:], z0, z1, mat, 0, bevel)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.calc_center_median().z < z0 + bevel * 0.9], context="FACES")
    bm.to_mesh(o.data)
    bm.free()
    return o


def moulding(w, h, profile, mat):
    """A frame with mitred corners. The profile goes around once, as (distance inwards from the edge, height)."""
    corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for i, a in enumerate(corners):
        b = corners[(i + 1) % 4]
        rows = [[(sx * (w / 2 - d), sy * (h / 2 - d), z) for d, z in profile] for sx, sy in (a, b)]
        along = 0 if i % 2 == 0 else 1
        grain = np.array([[(p[along], d * 1.7, z * 1.7) for p, (d, z) in zip(row, profile)] for row in rows]) + rng.random(3) * 9
        o = sheet(rows, mat, grain, None, closed=True)
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
        o.data.update()
        core = sum((v.co for v in o.data.vertices), Vector()) / len(o.data.vertices)
        if sum(f.normal.dot(f.center - core) * f.area for f in o.data.polygons) < 0:
            o.data.flip_normals()


def wall():
    """The corkboard with the links, and the framed crest. Both hang on a wall: z = 0 is the wall, 0 their middle."""
    walnut = wood("walnut", "#5a3420", "#7f5033", "#9b6943", 0.36, 11, 0.5)
    oak = wood("oak", "#a06a3c", "#c08953", "#d6a672", 0.45, 10, 0.5)
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    linen = cloth("linen", "#ddc9a6", "#f3e6cd", scale=560, strength=0.5)
    page = plain("page", "#f6ecda", 0.95, vary="#fffaf0", scale=60)
    white = plain("white", "#fffaf0", 0.5)
    ink = plain("ink", "#4a3326", 0.8)
    out = (math.pi / 2, 0, 0)

    # Crest, 0.64 by 0.76 m
    k = np.linspace(0, 1, 9)
    dome = [(0.004 + 0.018 * (1 - math.cos(q * math.pi / 2)), 0.02 + 0.014 * math.sin(q * math.pi / 2)) for q in k]
    slope = [(0.026 + 0.02 * q, 0.034 - 0.013 * q ** 1.6 - 0.0015 * math.sin(q * math.pi)) for q in np.linspace(0, 1, 9)]
    moulding(0.64, 0.76, [(0, 0), (0, 0.017), (0.0025, 0.02), *dome, *slope, (0.046, 0.004)], walnut)
    moulding(0.552, 0.672, [(0, 0.004), (0, 0.0225), (0.0015, 0.0245), (0.004, 0.025), (0.0065, 0.0245), (0.008, 0.0225), (0.008, 0.004)], brass)
    # A cloth mat with a sloped edge around the paper
    moulding(0.545, 0.665, [(0, 0.012), (0, 0.0165), (0.052, 0.0165), (0.052, 0.012)], linen)
    moulding(0.443, 0.563, [(0, 0.012), (0, 0.0167), (0.006, 0.0118)], white)
    flat = lambda o: o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))
    flat(board((0.46, 0.58, 0.006), (0, 0, 0.0085), page, 0, 0))
    svg = open(os.path.join(PUBLIC, "mcgill-crest.svg"), encoding="utf8").read()
    pale, red = re.findall(r' d="([^"]+)"', svg)
    outlines.fine = 3
    middle, scale = np.array([1598, 1200]), 0.5 / 2100
    cutout(outlines(pale), 0.0115, 0.0142, white, scale, middle, 0.0006)
    # Name plate
    place(plate(rounded(0.17, 0.027, 0.004), [circle(0.0016, 10, (s * 0.077, 0)) for s in (-1, 1)], 0.0163, 0.0183, brass, 0, 0.0006), (0, -0.3067, 0))
    label("McGill University", 0.0165, (0, -0.3062, 0.01845), ink)
    piece("frame")
    cutout(outlines(red), 0.0138, 0.0162, plain("red", "#c8382f", 0.5), scale, middle, 0.0004)
    piece("crest")

    # Corkboard, 1.04 by 0.68 m
    edge = [(0.045 - 0.008 * (1 - math.cos(q)), 0.026 + 0.008 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 6)]
    moulding(1.04, 0.68, [(0, 0), (0, 0.028), (0.0025, 0.0325), (0.008, 0.034), (0.022, 0.0335), (0.026, 0.0315), (0.029, 0.0335), *edge[::-1], (0.045, 0.01)], oak)
    for x in (-1, 1):
        for y in (-1, 1):
            lathe([(0.0001, 0.0022), (0.003, 0.002), (0.0045, 0.0)], (x * 0.505, y * 0.325, 0.0333), brass, 14, out)

    cork, nt, b = base("cork", 0.95)
    cells = nt.nodes.new("ShaderNodeTexVoronoi")
    cells.inputs["Scale"].default_value = 185
    coords = grain_coords(nt, (1, 1, 1))
    nt.links.new(coords, cells.inputs["Vector"])
    split = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(cells.outputs["Color"], split.inputs[0])
    fine = noise(nt, coords, 210, 4, 0.7)
    tone = math_node(nt, "ADD", math_node(nt, "MULTIPLY", split.outputs[0], 0.62), math_node(nt, "MULTIPLY", fine, 0.4))
    nt.links.new(ramp(nt, tone, [(0.13, "#8f5f38"), (0.22, "#bd8853"), (0.55, "#cf9d69"), (0.88, "#e0b683")]), b.inputs["Base Color"])
    bump(nt, b, math_node(nt, "ADD", math_node(nt, "MULTIPLY", cells.outputs["Distance"], -0.8), fine), 0.6, 0.0025)
    flat(board((0.96, 0.6, 0.014), (0, 0, 0.012), cork, 0, 0))
    top = 0.0192

    def card(w, h, mat, curl=0.012, n=17, up=0.0):
        """Paper held at the top, with its lower corners coming off the board."""
        rows = []
        for v in np.linspace(0, 1, n):
            rows.append([(u * w / 2, h / 2 - v * h, up + 0.0012 + curl * max(0, v - 0.45) ** 2 / 0.3 * (0.35 + 0.65 * u * u)) for u in np.linspace(-1, 1, n)])
        o = sheet(rows, mat)
        o.data.update()
        if o.data.polygons[0].normal.z < 0:
            o.data.flip_normals()
        return o

    def pin(x, y, z, color, lean=(0.16, 0.1)):
        s = 1.25
        o = lathe([(0.0001, 0.0225), (0.0068, 0.0222), (0.0082, 0.0205), (0.0078, 0.0185), (0.005, 0.0165), (0.0042, 0.011), (0.0052, 0.0065), (0.0098, 0.0045), (0.0104, 0.003), (0.009, 0.0015), (0.0001, 0.0012)], (0, 0, 0), color, 26)
        o.data.transform(Matrix.Scale(s, 4))
        place(o, (0, 0, 0), out)
        place(o, (x, y, z), (lean[0], lean[1], 0))

    def written(text, size, at, mat):
        c = bpy.data.curves.new("t", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.resolution_u = text, size, "CENTER", "CENTER", 3
        c.font = bpy.data.fonts.load("C:/Windows/Fonts/segoeprb.ttf")
        o = bpy.data.objects.new("t", c)
        bpy.context.scene.collection.objects.link(o)
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(o)
        made = part([v.co[:] for v in me.vertices], [tuple(p.vertices) for p in me.polygons], mat, smooth=False)
        return place(made, at)

    clay, gold, blue, sage = (plain(n, c, 0.3) for n, c in (("clay", "#c9503c"), ("gold", "#e8ab45"), ("blue", "#3f6f96"), ("sage", "#6f9a78")))
    mark = lambda name: re.findall(r'\sd="([^"]+)"', open(os.path.join(PUBLIC, name), encoding="utf8").read())
    outlines.fine = 0.25
    cat = outlines(mark("github-mark-white.svg")[0])
    outlines.fine = 1.2
    links = [q for d in mark("Linkedin.svg")[1:] for q in outlines(d)] + [np.array([(61.05, 178.67), (146.8, 178.67), (146.8, 436.6), (61.05, 436.6)])]
    badges = (
        ("GitHub", -0.292, 0.012, 0.055, plain("night", "#4a3d3f", 0.42), cat, 0.168 / 98, (48.9, 48), clay),
        ("LinkedIn", 0.045, -0.012, -0.045, plain("sky", "#2d6ca6", 0.42), links, 0.215 / 512, (250, 250), gold),
    )
    for name, x, y, turn, back, shape, size, centre, color in badges:
        start = len(parts)
        card(0.305, 0.385, page)
        # An enamel badge with the raised mark
        place(plate(rounded(0.244, 0.244, 0.03, 10), [], 0.001, 0.0065, back, 0, 0.0016), (0, 0.038, 0))
        place(cutout(shape, 0.0062, 0.0092, white, size, centre, 0.0007), (0, 0.038, 0))
        written(name, 0.047, (0, -0.137, 0.0082), ink)
        pin(0, 0.176, 0.001, color)
        move(start, (x, y, top), (0, 0, turn))

    # A yellow note with a tune on it
    start = len(parts)
    card(0.17, 0.165, plain("note", "#f0c465", 0.95, vary="#f7d482", scale=20), 0.016)
    for x, y in ((-0.032, -0.026), (0.026, -0.016)):
        head = place(plate([(0.0135 * math.cos(t), 0.0095 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 22, endpoint=False)], [], 0.0, 0.0008, ink, 0), (0, 0, 0), (0, 0, 0.35))
        place(head, (x, y, 0.0026))
        board((0.0042, 0.068, 0.0008), (x + 0.0112, y + 0.036, 0.003), ink, 0, 0)
    plate([(-0.0229, 0.034), (-0.0229, 0.046), (0.0393, 0.0567), (0.0393, 0.0447)], [], 0.0026, 0.0034, ink, 0)
    pin(0, 0.071, 0.001, blue, (0.12, -0.14))
    move(start, (0.338, 0.158, top), (0, 0, -0.07))

    # A pressed sprig under a strip of paper tape
    start = len(parts)
    leaf = plain("leaf", "#5f8355", 0.8, vary="#86a574", scale=45)
    stalk = smooth_line([(0.012, -0.125, 0.003), (-0.004, -0.06, 0.004), (0.002, 0.01, 0.0045), (0.014, 0.075, 0.004)], 8)
    tube(stalk, np.linspace(0.0024, 0.0011, len(stalk)), leaf, 6)
    for i in range(11):
        at = stalk[int(np.interp(i, [0, 10], [7, len(stalk) - 1]))]
        side = 0 if i == 10 else (1 if i % 2 else -1)
        long, wide, angle = 0.062 - 0.0022 * i, 0.0145 - 0.0006 * i, -side * (0.95 - 0.03 * i) - 0.14
        rows = []
        for v in np.linspace(0, 1, 9):
            w = wide * math.sin(math.pi * min(1, v ** 0.75 + 0.02)) ** 0.8 + 0.0006
            rows.append([(u * w, v * long, 0.0035 + 0.0028 * abs(u) + 0.005 * v * v + 0.0004 * i) for u in (-1, -0.5, 0, 0.5, 1)])
        blade = sheet(rows, leaf)
        blade.data.update()
        if blade.data.polygons[0].normal.z < 0:
            blade.data.flip_normals()
        place(blade, (at[0], at[1], 0), (0, 0, angle))
    tape = plain("tape", "#d98f6a", 0.8, vary="#e5a582", scale=70)
    rough = np.linspace(-0.0125, 0.0125, 8)
    strip = [(-0.036 + 0.002 * (i % 2), y) for i, y in enumerate(rough)] + [(0.036 - 0.002 * (i % 2), y) for i, y in enumerate(rough[::-1])]
    place(plate(strip[::-1], [], 0.0062, 0.0068, tape, 0), (0.004, -0.083, 0), (0, 0, 0.14))
    move(start, (0.338, -0.1, top), (0, 0, -0.12))
    # Spare pins
    for x, y, color, lean in ((0.215, -0.245, sage, (0.2, -0.1)), (0.243, -0.228, clay, (-0.1, 0.16)), (0.25, -0.258, gold, (0.15, 0.2))):
        pin(x, y, top - 0.001, color, lean)
    piece("corkboard")
    finish_set("wall", 2048, ["crest"], shading=["crest"], detail={"frame": 0.9})


# ---------- window, wall shelf and project books ----------

def joinery():
    """The window frame, the shelf over the PC, and the parts of the books that open."""
    brass = plain("brass", "#d8a955", 0.26, 0.95)
    paint = plain("paint", "#f6ead6", 0.5, vary="#fdf5e7", scale=14)
    walnut = wood("walnut", "#7a4a2c", "#a2683f", "#bd8252", 0.4, 12, 0.45)
    pages = paper()
    out = (math.pi / 2, 0, 0)

    # Window: x = 0 is its middle, y = 0 the floor and z = 0 the wall. Matches WINDOW in src/scene/layout.ts.
    wide, low, top = 2.9, 0.1, 2.34
    high, middle = top - low, (top + low) / 2
    start = len(parts)
    ease = [(0.012 + 0.012 * q, 0.03 - 0.009 * math.sin(q * math.pi / 2)) for q in np.linspace(0, 1, 5)]
    moulding(wide + 0.15, high + 0.15, [(0, 0), (0, 0.027), (0.003, 0.03), *ease, (0.05, 0.021), (0.053, 0.026), (0.06, 0.028), (0.067, 0.026), (0.071, 0.019), (0.075, 0.017), (0.075, 0)], paint)
    # The sash sits back in the wall
    bead = [(0.03 + 0.012 * (1 - math.cos(q)), -0.058 - 0.014 * math.sin(q)) for q in np.linspace(0, math.pi / 2, 5)]
    moulding(wide, high, [(0, -0.12), (0, -0.05), (0.004, -0.046), (0.026, -0.046), (0.03, -0.05), *bead, (0.042, -0.12)], paint)
    move(start, (0, middle, 0))
    board((wide + 0.19, 0.028, 0.045), (0, top + 0.087, 0.0225), paint, 0, 0.009)
    board((wide + 0.17, 0.018, 0.036), (0, top + 0.066, 0.018), paint, 0, 0.005)

    def bar(a, b, w, along):
        """A glazing bar: flat face with a raised round in the middle."""
        length = b[along] - a[along]
        half = [(-w / 2, -0.12), (-w / 2, -0.072), (-w / 2 + 0.006, -0.062), (-w * 0.2, -0.058)]
        crown = [(w * 0.2 * math.sin(q), -0.058 + 0.009 * math.cos(q)) for q in np.linspace(-math.pi / 2, math.pi / 2, 7)]
        profile = half + crown + [(-x, z) for x, z in half[::-1]]
        rows = []
        for end in (0, length):
            rows.append([(a[0] + s, a[1] + end, z) if along else (a[0] + end, a[1] + s, z) for s, z in profile])
        o = solid(sheet(rows, paint, closed=True, axis=along))
        o.data.polygons.foreach_set("use_smooth", [False] * len(o.data.polygons))

    for s in (-1, 1):
        bar((s * wide / 6, low + 0.03), (s * wide / 6, top - 0.03), 0.046, 1)
    rail = low + high * 0.3
    for i in range(3):
        left = -wide / 2 + wide * i / 3
        bar((left + (0.03 if i == 0 else 0.022), rail), (left + wide / 3 - (0.03 if i == 2 else 0.022), rail), 0.036, 0)
    # Sill with a rounded nose, and the board below it
    board((wide + 0.23, 0.034, 0.185), (0, low + 0.002, -0.0225), paint, 0, 0.013, segments=4)
    board((wide + 0.13, 0.06, 0.024), (0, low - 0.045, 0.012), paint, 0, 0.008)
    # Handles in the middle and hinges at the sides
    for s in (-1, 1):
        x = s * wide / 6
        place(plate(rounded(0.024, 0.12, 0.01), [], -0.0495, -0.0445, brass, 1, 0.0012), (x, 1.13, 0))
        tube([(x, 1.15, -0.046), (x, 1.15, -0.018)], 0.0065, brass, 14)
        tube(smooth_line([(x, 1.15, -0.02), (x - s * 0.02, 1.15, -0.0145), (x - s * 0.06, 1.149, -0.013), (x - s * 0.098, 1.145, -0.0145)], 6), [0.0072] * 6 + [0.0066] * 6 + [0.0078] * 7, brass, 14)
        for y in (0.4, 1.22, 2.05):
            x1 = s * (wide / 2 - 0.004)
            tube([(x1, y - 0.045, -0.041), (x1, y + 0.045, -0.041)], 0.0065, brass, 12)
            for e in (-1, 1):
                lathe([(0.0001, 0.006), (0.004, 0.005), (0.0065, 0.001), (0.0068, 0)], (x1, y + e * 0.045, -0.041), brass, 12, (0 if e > 0 else math.pi, 0, 0))
    piece("window")

    # Shelf, 0.8 m wide. The origin is the middle of its board, 0.12 m off the wall.
    board((0.8, 0.03, 0.225), (0, 0.0025, 0), walnut, 0, 0.009, segments=4)
    board((0.7, 0.045, 0.016), (0, -0.034, -0.11), walnut, 0, 0.004)
    for x in (-0.28, 0.28):
        curve = bezier([(-0.118, -0.0125), (0.02, -0.0125), (0.06, -0.0125), (0.084, -0.0125), (0.088, -0.03), (0.07, -0.042), (0.048, -0.04), (0.0, -0.036), (-0.055, -0.07), (-0.066, -0.118), (-0.07, -0.142), (-0.09, -0.152), (-0.118, -0.15)], 9)
        o = plate([(z, y) for z, y in curve], [], -0.0135, 0.0135, walnut, 0, 0.003)
        # Drawn from the side: its x runs away from the wall
        place(o, (x, 0, 0), (0, -math.pi / 2, 0))
        for y in (-0.04, -0.125):
            lathe([(0.0001, 0.0025), (0.0045, 0.002), (0.006, 0)], (x + 0.0, y, -0.0665 if y > -0.1 else -0.0875), brass, 14, out)
    # Three books, standing with their spines to the room
    upright = Matrix(((0, -1, 0, 0), (0, 0, 1, 0), (-1, 0, 0, 0), (0, 0, 0, 1)))
    x = -0.012
    for color, light, w, thick, tall, bands in (("#d49f52", "#ebbd74", 0.15, 0.04, 0.2, (0.14, 0.86)), ("#3d5c82", "#4f7198", 0.158, 0.034, 0.232, (0.1, 0.2, 0.9)), ("#b25a3c", "#ca7152", 0.142, 0.045, 0.186, (0.3, 0.7))):
        start = book(w, thick, tall, cloth("cover", color, light, scale=800, strength=0.3), pages, brass, bands)
        for o in parts[start:]:
            o.data.transform(upright)
        x += thick + 0.0015
        move(start, (x, 0.0177 + tall / 2, 0.02))
    piece("shelf")

    # A project's book, 0.24 by 0.31 m, shut. The site colours the white cloth and opens it; see objects/Book.tsx.
    W, H, block = 0.24, 0.31, 0.022
    bound = cloth("bound", "#c9c9c9", "#ffffff", scale=620, strength=0.55)
    ribbon = cloth("ribbon", "#a8432f", "#c9573f", scale=900, strength=0.4)
    for name in ("bookBack", "bookCover"):
        # A groove near the spine lets the board fold
        board((W - 0.0165, H, 0.005), (W / 2 + 0.0083, 0, 0), bound, 1, 0.0017, segments=3)
        board((0.017, H - 0.0008, 0.0026), (0.008, 0, 0), bound, 1, 0.0007, segments=1)
        piece(name)
    k = np.linspace(-1, 1, 13)
    deep = block + 0.0135
    centre = block / 2 + 0.00425
    curve = [(0.0008 - 0.0098 * (1 - q * q) ** 0.65, centre + q * deep / 2) for q in k]
    inside = [(px + 0.0024, centre + (z - centre) * 0.87) for px, z in curve]
    solid(sheet([[(px, y, z) for px, z in curve + inside[::-1]] for y in (-H / 2, H / 2)], bound, closed=True, axis=1))
    piece("bookSpine")
    bands = []
    for y, tall in ((-0.115, 0.004), (-0.106, 0.0015), (0.106, 0.0015), (0.115, 0.004)):
        o = sheet([[(px - 0.0004, y + e * tall / 2, centre + (z - centre) * 1.004) for px, z in curve] for e in (-1, 1)], brass)
        o.data.update()
        if sum(f.normal.x * f.area for f in o.data.polygons) > 0:
            o.data.flip_normals()
    piece("bookBands")
    # Pages with a hollow front edge, sewn bands at both ends and a ribbon
    wide, tall, base_z = 0.228, 0.296, 0.0025
    q = np.linspace(-1, 1, 9)
    edge = [(wide - 0.0026 * (1 - e * e), base_z + block / 2 + e * block / 2) for e in q]
    round_back = [(0.0006 - 0.0045 * (1 - e * e) ** 0.7, base_z + block / 2 + e * block / 2) for e in q[::-1]]
    outline = edge + round_back
    n = len(outline)
    verts = [(px, y, z) for y in (-tall / 2, tall / 2) for px, z in outline]
    # Fine lines run level with the page faces
    grain = np.array([(px, z, y) for px, y, z in verts])
    solid(part(verts, [(j, (j + 1) % n, n + (j + 1) % n, n + j) for j in range(n)] + [tuple(range(n))[::-1], tuple(range(n, 2 * n))], pages, grain, None, smooth=False))
    for s in (-1, 1):
        tube([(px + 0.0012, s * (tall / 2 + 0.0006), z) for px, z in round_back], 0.0014, ribbon, 6)
    tail = smooth_line([(0.03, -tall / 2 + 0.002, base_z + block * 0.6), (0.031, -tall / 2 - 0.006, base_z + block * 0.62), (0.034, -tall / 2 - 0.016, base_z + block * 0.8), (0.033, -tall / 2 - 0.028, base_z + block * 0.7)], 5)
    strip = sheet([[(p[0] + e * 0.0032, p[1], p[2]) for e in (-1, 1)] for p in tail], ribbon)
    thick = sheet([[(p[0] + e * 0.0032, p[1], p[2] - 0.0006) for e in (1, -1)] for p in tail], ribbon)
    for o, way in ((strip, 1), (thick, -1)):
        o.data.update()
        if sum(f.normal.z * f.area for f in o.data.polygons) * way < 0:
            o.data.flip_normals()
    piece("bookPages")
    finish_set("joinery", 2048, detail={"window": 0.32, "shelf": 1.1, "bookBack": 1.3, "bookCover": 1.7, "bookSpine": 1.7, "bookBands": 1, "bookPages": 1.4})


for model in MODELS:
    setup()
    globals()[model]()
