"""Builds and renders the ring: two giant telephones, ropes and a chrome mic.

python ring.py <pass> <view> <width> <height> <samples> <out.png> [left,top,right,bottom]   (the last one renders only that part, in 0-1)
pass: full | set | body | handL | handR | mic
view: wide | tall
"""
import math, sys
import bpy, bmesh
from mathutils import Vector, Matrix, Euler

PASS, VIEW, W, H, SPP, OUT = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection


def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1,)


BLUE, RED, BONE = "#1244bd", "#cf2209", "#efe6d6"


def mat(name, color, rough=0.4, metal=0.0, coat=0.0, bump=None, split=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.06
    if split:
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        gt = nt.nodes.new("ShaderNodeMath")
        gt.operation = "GREATER_THAN"
        gt.inputs[1].default_value = 0
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = lin(split[0])
        mix.inputs[7].default_value = lin(split[1])
        nt.links.new(geo.outputs["Position"], sep.inputs[0])
        nt.links.new(sep.outputs[0], gt.inputs[0])
        nt.links.new(gt.outputs[0], mix.inputs[0])
        nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = lin(color)
    if bump:
        scale, strength, detail = bump
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = strength
        bp.inputs["Distance"].default_value = 0.01
        nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs[0], b.inputs["Normal"])
    return m


def add(obj, m=None, parent=None, smooth=True):
    col.objects.link(obj)
    if m:
        obj.data.materials.append(m)
    if parent:
        obj.parent = parent
    if smooth and obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def mesh(name, verts, faces):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return bpy.data.objects.new(name, me)


def loft(name, rings, cap=True):
    n = len(rings[0])
    v = [p for r in rings for p in r]
    f = []
    for i in range(len(rings) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n
            f.append((a, b, b + n, a + n))
    if cap:
        f.append(tuple(reversed(range(n))))
        f.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return mesh(name, v, f)


def squircle(hw, y0, y1, z, e=4.0, n=96):
    out = []
    cy, hy = (y0 + y1) / 2, (y1 - y0) / 2
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        out.append((hw * math.copysign(abs(c) ** (2 / e), c), cy + hy * math.copysign(abs(s) ** (2 / e), s), z))
    return out


def lathe(name, prof, n=96):
    rings = [[(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n), z) for i in range(n)] for r, z in prof]
    return loft(name, rings)


def rounded(r, z0, z1, b, k=8):
    """Profile of a disc with rounded edges."""
    p = [(0.0001, z0), (r - b, z0)]
    p += [(r - b + b * math.sin(a), z0 + b - b * math.cos(a)) for a in [math.pi / 2 * i / k for i in range(1, k + 1)]]
    p += [(r - b + b * math.cos(a), z1 - b + b * math.sin(a)) for a in [math.pi / 2 * i / k for i in range(0, k + 1)]]
    return p + [(0.0001, z1)]


def tube(name, pts, r, radii=None, cyclic=False, res=10):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    s = cu.splines.new("POLY")
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co = (*p, 1)
        s.points[i].radius = radii[i] if radii else 1
    s.use_smooth = True
    s.use_cyclic_u = cyclic
    return bpy.data.objects.new(name, cu)


def catmull(pts, n=24):
    out = []
    P = [Vector(p) for p in pts]
    P = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    for i in range(1, len(P) - 2):
        for k in range(n):
            t = k / n
            a, b, c, d = P[i - 1], P[i], P[i + 1], P[i + 2]
            out.append(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out + [P[-2]]


G = {}  # group name -> objects


def group(name, objs):
    G.setdefault(name, []).extend(objs)
    return objs


# ---------------------------------------------------------------- the phone
def phone(side, x, y, rot, color, dark):
    root = bpy.data.objects.new("phone" + side, None)
    col.objects.link(root)
    root.location = (x, y, 0)
    root.rotation_euler = (0, 0, rot)
    root.scale = (1.0,) * 3
    shell = mat("shell" + side, color, 0.24, coat=0.7, bump=(5, 0.035, 2))
    deep = mat("deep" + side, dark, 0.35, coat=0.4)
    chrome = mat("chrome" + side, "#e9e9ea", 0.12, 1.0)
    bone = mat("bone" + side, BONE, 0.45)
    ink = mat("ink" + side, dark, 0.5)
    body = []
    # body, lofted from the base up; the front leans back
    secs = []
    N = 40
    for i in range(N + 1):
        t = i / N
        z = 0.05 + 0.80 * t
        ease = t * t * (3 - 2 * t)
        hw = 0.66 - 0.20 * ease ** 0.9
        yf = -0.72 + 0.72 * t ** 1.05 + 0.02 * math.sin(t * math.pi)
        yb = 0.60 - 0.10 * ease
        secs.append(squircle(hw, yf, yb, z, 4.6 - 0.6 * t))
    bot = [squircle(0.66 * s, -0.72 * s, 0.60 * s, z, 4.6) for s, z in ((0.9, 0.0), (0.965, 0.008), (0.99, 0.025))]
    top = []
    hw, yf, yb = 0.46, 0.0, 0.50
    for a in [math.pi / 2 * i / 8 for i in range(1, 9)]:
        d = 0.055 * (1 - math.cos(a))
        top.append(squircle(hw - d, yf + d, yb - d, 0.85 + 0.055 * math.sin(a), 4.0))
    b = loft("body" + side, bot + secs + top)
    body.append(add(b, shell, root))
    # cradle: two pairs of horns
    for sx in (-1, 1):
        for sy in (-1, 1):
            pts = catmull([(sx * 0.33, 0.25 + sy * 0.12, 0.86), (sx * 0.34, 0.25 + sy * 0.19, 0.95), (sx * 0.35, 0.25 + sy * 0.215, 1.055)], 10)
            h = tube("horn", pts, 0.052, [1.25 - 0.45 * i / (len(pts) - 1) for i in range(len(pts))])
            body.append(add(h, shell, root))
            cap = lathe("horncap", [(0.0001, 0.0415)] + [(0.0415 * math.sin(a), 0.0415 * math.cos(a)) for a in [math.pi / 2 * i / 8 for i in range(1, 9)]][::1], 32)
            cap.location = pts[-1]
            body.append(add(cap, shell, root))
        sad = loft("saddle", [squircle(0.085, 0.04, 0.46, z, 5) for z in (0.86, 0.925)])
        for v in sad.data.vertices:
            v.co.x += sx * 0.34
        body.append(add(sad, shell, root))
        pin = lathe("pin", rounded(0.035, 0.92, 0.985, 0.012), 32)
        pin.location = (sx * 0.34, 0.25, 0)
        body.append(add(pin, chrome, root))
    # dial, on the leaning front
    slope = math.atan2(0.80, 0.72)
    d = bpy.data.objects.new("dial", None)
    col.objects.link(d)
    d.parent = root
    d.location = (0, -0.392, 0.415)
    d.rotation_euler = (slope, 0, 0)
    ring = lathe("bezel", [(0.30, -0.05), (0.355, -0.05), (0.362, 0.0), (0.352, 0.028), (0.335, 0.034), (0.318, 0.024), (0.312, 0.0), (0.30, -0.05)], 128)
    body.append(add(ring, chrome, d))
    plate = lathe("plate", rounded(0.314, -0.05, 0.004, 0.003), 128)
    body.append(add(plate, bone, d))
    # finger wheel: a flat disc with ten holes, softly bevelled
    cu = bpy.data.curves.new("wheel", "CURVE")
    cu.dimensions, cu.fill_mode, cu.extrude, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "2D", "BOTH", 0.006, 0.004, 4, 24
    R = 0.215

    def circle(x, y, r):
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(3)
        k = r * 0.5523
        for p, (dx, dy) in zip(sp.bezier_points, ((1, 0), (0, 1), (-1, 0), (0, -1))):
            p.co = (x + dx * r, y + dy * r, 0)
            p.handle_left, p.handle_right = (x + dx * r + dy * k, y + dy * r - dx * k, 0), (x + dx * r - dy * k, y + dy * r + dx * k, 0)
        sp.use_cyclic_u = True

    circle(0, 0, 0.288)
    for k in range(10):
        a = math.radians(60 + 30 * k)
        circle(R * math.cos(a), R * math.sin(a), 0.0445)
        t = bpy.data.curves.new("n", "FONT")
        t.body = str((k + 1) % 10)
        t.size = 0.072
        t.align_x, t.align_y = "CENTER", "CENTER"
        t.offset = 0.0014
        to = bpy.data.objects.new("n", t)
        to.location = (R * math.cos(a), R * math.sin(a), 0.0055)
        body.append(add(to, ink, d))
    wheel = bpy.data.objects.new("wheel", cu)
    wheel.location = (0, 0, 0.028)
    body.append(add(wheel, deep, d))
    hub = lathe("hub", [(0.0001, 0.066), (0.085, 0.063), (0.108, 0.056), (0.112, 0.045), (0.112, 0.03)][::-1], 96)
    body.append(add(hub, bone, d))
    hubring = lathe("hubring", [(0.108, 0.03), (0.122, 0.03), (0.124, 0.055), (0.118, 0.062), (0.110, 0.06), (0.108, 0.03)], 96)
    body.append(add(hubring, chrome, d))
    stop = tube("stop", catmull([(0.305, -0.13, 0.03), (0.27, -0.125, 0.072), (0.222, -0.105, 0.07), (0.195, -0.09, 0.06)], 10), 0.011)
    body.append(add(stop, chrome, d))
    # feet
    for fx in (-0.5, 0.5):
        for fy in (-0.55, 0.45):
            ft = lathe("foot", rounded(0.06, -0.012, 0.03, 0.008), 32)
            ft.location = (fx, fy, 0.012)
            body.append(add(ft, ink, root))
    group("body" + side, body)
    # handset
    hand = []
    hz, hy = 1.13, 0.25
    pts = catmull([(-0.62, hy, hz - 0.045), (-0.45, hy, hz + 0.03), (-0.2, hy, hz + 0.085), (0.0, hy, hz + 0.095), (0.2, hy, hz + 0.085), (0.45, hy, hz + 0.03), (0.62, hy, hz - 0.045)], 16)
    n = len(pts)
    rr = [1.18 - 0.34 * math.sin(math.pi * i / (n - 1)) ** 0.7 for i in range(n)]
    g = tube("grip", pts, 0.088, rr, res=16)
    g.data.materials.clear()
    hand.append(add(g, shell, root))
    for sx in (-1, 1):
        cup = lathe("cup", [(0.0001, -0.165), (0.125, -0.165), (0.150, -0.160), (0.168, -0.145), (0.176, -0.12), (0.178, -0.085), (0.176, -0.075), (0.170, -0.070),
                            (0.170, -0.064), (0.177, -0.058), (0.178, -0.045), (0.174, 0.0), (0.160, 0.045), (0.130, 0.085), (0.085, 0.11), (0.0001, 0.12)], 96)
        cup.location = (sx * 0.60, hy, hz - 0.02)
        cup.rotation_euler = (0, sx * 0.20, 0)
        hand.append(add(cup, shell, root))
    group("hand" + side, hand)
    # coiled cord from the left cup down to the back of the body
    base = catmull([(-0.66, hy, hz - 0.19), (-0.76, 0.22, 0.72), (-0.86, 0.02, 0.32), (-0.96, -0.16, 0.10), (-0.90, 0.10, 0.075), (-0.78, 0.38, 0.09), (-0.60, 0.52, 0.12)], 40)
    L = [0]
    for a, b2 in zip(base, base[1:]):
        L.append(L[-1] + (b2 - a).length)
    coil, turns, m = [], 46, 46 * 22
    up = Vector((0, 1, 0))
    for i in range(m + 1):
        s = L[-1] * i / m
        j = next((q for q in range(len(L) - 1) if L[q + 1] >= s), len(L) - 2)
        f = (s - L[j]) / max(1e-6, L[j + 1] - L[j])
        p = base[j].lerp(base[j + 1], f)
        t = (base[min(j + 3, len(base) - 1)] - base[max(0, j - 3)]).normalized()
        u = t.cross(up).normalized()
        w = t.cross(u).normalized()
        a = 2 * math.pi * turns * i / m
        k = min(1, i / 40, (m - i) / 40)
        coil.append(p + (u * math.cos(a) + w * math.sin(a)) * 0.046 * k)
    group("body" + side, [add(tube("cord", coil, 0.0155, res=5), shell, root)])
    return root


# ---------------------------------------------------------------- the ring
def ring():
    wall = mesh("wall", [(-14, 2.6, -1), (14, 2.6, -1), (14, 2.6, 9), (-14, 2.6, 9)], [(0, 1, 2, 3)])
    add(wall, mat("wall", BLUE, 0.85, split=(BLUE, RED), bump=(9, 0.12, 6)))
    floor = mesh("floor", [(-14, -12, 0), (14, -12, 0), (14, 2.6, 0), (-14, 2.6, 0)], [(0, 1, 2, 3)])
    add(floor, mat("canvas", BLUE, 0.8, split=("#1a4dcb", "#d82c10"), bump=(120, 0.25, 4)))
    group("set", [wall, floor])
    X, Y = (2.95, 1.35) if VIEW == "wide" else (2.45, 1.35)
    front = []
    rope = mat("rope", BONE, 0.5, bump=(60, 0.3, 3))
    steel = mat("steel", "#d6d6d8", 0.22, 1.0)
    for z in (0.55, 1.02, 1.49):
        pts = [(-X + 0.18 + (2 * X - 0.36) * i / 40, Y, z - 0.035 * math.sin(math.pi * i / 40)) for i in range(41)]
        front.append(add(tube("rope", pts, 0.032), rope))
        for sx in (-1, 1):
            pts = [(sx * X, Y - 0.18 - 9.5 * i / 40, z - 0.05 * math.sin(math.pi * i / 40)) for i in range(41)]
            front.append(add(tube("rope", pts, 0.032), rope))
    for sx, c in ((-1, "#0f3cae"), (1, "#cf2811")):
        pad = mat("pad", c, 0.32, coat=0.35, bump=(26, 0.12, 4))
        post = lathe("post", rounded(0.075, 0, 1.80, 0.03), 48)
        post.location = (sx * (X + 0.17), Y + 0.17, 0)
        front.append(add(post, mat("post", c, 0.3, coat=0.5)))
        cap = lathe("cap", rounded(0.09, 1.79, 1.87, 0.03), 48)
        cap.location = post.location
        front.append(add(cap, steel))
        for z in (0.55, 1.02, 1.49):
            p = loft("pad", [squircle(0.15 * s, -0.115 * s, 0.115 * s, zz, 4) for s, zz in
                             [(0.80, -0.175), (0.93, -0.165), (1.0, -0.14), (1.03, 0), (1.0, 0.14), (0.93, 0.165), (0.80, 0.175)]])
            p.location = (sx * (X - 0.03), Y - 0.03, z)
            p.rotation_euler = (0, 0, sx * math.radians(45))
            sub = p.modifiers.new("s", "SUBSURF")
            sub.levels = sub.render_levels = 1
            front.append(add(p, pad))
    for x in (-0.95, 0.95):
        tie = tube("tie", [(x, Y - 0.035, 0.51), (x, Y - 0.035, 1.46)], 0.012)
        front.append(add(tie, rope))
    group("ropes", front)


def mic():
    root = bpy.data.objects.new("mic", None)
    col.objects.link(root)
    root.location = (0, -0.55, 1.98 if VIEW == "wide" else 2.12)
    chrome = mat("chromeM", "#f2f2f2", 0.09, 1.0)
    brushed = mat("brushedM", "#b9babd", 0.28, 1.0)
    black = mat("blackM", "#101010", 0.6)
    o = []
    # grille core
    o.append(add(lathe("core", rounded(0.135, -0.34, 0.02, 0.12, 12), 64), black, root))
    # ribs around a bullet-shaped head
    for i in range(17):
        z = -0.335 + 0.0205 * i
        t = (z + 0.36) / 0.38
        r = 0.158 * math.sqrt(max(0.05, 1 - max(0, (0.42 - t) / 0.42) ** 2.2))
        o.append(add(tube("rib", [(r * math.cos(a), r * math.sin(a), z) for a in [2 * math.pi * k / 72 for k in range(72)]], 0.0062, cyclic=True, res=6), chrome, root))
    for k in range(12):
        a = 2 * math.pi * k / 12 + 0.13
        pts = []
        for i in range(24):
            z = -0.352 + 0.0162 * i
            t = (z + 0.36) / 0.38
            r = 0.156 * math.sqrt(max(0.0, 1 - max(0, (0.42 - t) / 0.42) ** 2.2))
            pts.append((r * math.cos(a), r * math.sin(a), z))
        o.append(add(tube("bar", pts, 0.0075, res=6), chrome, root))
    o.append(add(lathe("band", [(0.10, 0.0), (0.168, 0.0), (0.176, 0.012), (0.176, 0.06), (0.168, 0.072), (0.10, 0.072)], 128), chrome, root))
    o.append(add(lathe("neck", [(0.0001, 0.07), (0.158, 0.07), (0.160, 0.085), (0.150, 0.16), (0.118, 0.27), (0.075, 0.35), (0.052, 0.39), (0.048, 0.44), (0.058, 0.45), (0.058, 0.50), (0.048, 0.51), (0.0001, 0.515)], 128), chrome, root))
    o.append(add(lathe("groove", [(0.10, 0.168), (0.1515, 0.168), (0.1515, 0.178), (0.10, 0.178)], 128), black, root))
    o.append(add(lathe("collar", rounded(0.03, 0.50, 0.60, 0.008), 48), brushed, root))
    o.append(add(tube("cable", [(0, 0, 0.58), (0, 0, 9)], 0.0135), black, root))
    group("mic", o)


ring()
PX = 1.52 if VIEW == "wide" else 1.12
phone("L", -PX, -0.15, math.radians(27), "#1a50d6", "#071d58")
phone("R", PX, -0.15, math.radians(-27), "#dc2c10", "#4e0a03")
mic()

# ---------------------------------------------------------------- light
def area(loc, target, size, power, color=(1, 1, 1), sy=None):
    l = bpy.data.lights.new("a", "AREA")
    l.energy, l.size, l.color = power, size, color
    if sy:
        l.shape, l.size_y = "RECTANGLE", sy
    o = bpy.data.objects.new("a", l)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(o)


area((0, -1.6, 5.2), (0, -0.2, 0), 3.6, 330, (1, 0.985, 0.96), 1.5)
area((-4.6, -4.6, 2.9), (-0.9, 0, 0.9), 1.6, 130, (1, 0.98, 0.95), 2.4)
area((4.6, -4.6, 2.9), (0.9, 0, 0.9), 1.6, 130, (1, 0.98, 0.95), 2.4)
area((0, 0.4, 4.6), (0, 2.6, 2.2), 6.0, 120, (1, 1, 1), 0.8)
wd = bpy.data.worlds.new("w")
wd.use_nodes = True
wd.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.8, 0.9, 1)
wd.node_tree.nodes["Background"].inputs[1].default_value = 0.10
sc.world = wd

# ---------------------------------------------------------------- camera
cam = bpy.data.cameras.new("c")
co = bpy.data.objects.new("c", cam)
col.objects.link(co)
if VIEW == "wide":
    co.location, tgt, cam.lens = (0, -7.2, 1.30), (0, 0, 1.55), 40
else:
    co.location, tgt, cam.lens = (0, -7.2, 1.30), (0, 0, 1.52), 40
co.rotation_euler = (Vector(tgt) - co.location).to_track_quat("-Z", "Y").to_euler()
cam.sensor_width = 36
cam.sensor_fit = "HORIZONTAL" if VIEW == "wide" else "VERTICAL"
if VIEW == "tall":
    cam.lens = 40
    cam.sensor_height = 36
cam.dof.use_dof = True
cam.dof.focus_distance = 6.8
cam.dof.aperture_fstop = 1.6
sc.camera = co

# ---------------------------------------------------------------- passes
show = {"full": None, "set": ["set"], "front": ["ropes", "bodyL", "bodyR", "handL", "handR"], "body": ["ropes", "bodyL", "bodyR"], "handL": ["handL"], "handR": ["handR"], "mic": ["mic"]}[PASS]
if show is not None:
    for name, objs in G.items():
        for o in objs:
            if name not in show:
                o.visible_camera = False
    if PASS != "set":
        sc.render.film_transparent = True
    # the mic casts its own soft shadow only in the set pass
r = sc.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
c = sc.cycles
c.device = "CPU"
c.samples = SPP
c.use_adaptive_sampling, c.adaptive_threshold = True, 0.02
c.use_denoising = True
try:
    c.denoiser = "OPENIMAGEDENOISE"
except Exception as e:
    print("denoiser", e)
c.max_bounces = 6
c.sample_clamp_indirect = 6
sc.view_settings.view_transform = "Khronos PBR Neutral"
sc.view_settings.look = "None"
sc.view_settings.exposure = 0.0
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGBA" if r.film_transparent else "RGB"
r.filepath = OUT
if len(sys.argv) > 7:
    a, b, c_, d_ = map(float, sys.argv[7].split(","))
    r.use_border, r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = True, a, c_, 1 - d_, 1 - b
bpy.ops.render.render(write_still=True)
