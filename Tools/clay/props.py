"""
Пластилиновые модели: валун, ресурсы (бревно, камни, сноп травы), поддоны 2×2 (пустой, с брёвнами, с камнями) и костёр.
Материал, свет и студия — из forest.py; правила стиля — Docs/global/clay-style.md.

Запуск (Blender 5.x, без окна):
    blender -b -P Tools/clay/props.py -- <папка для png> [имена через запятую]
Переменные те же, что у forest.py: CLAY_SIZE, CLAY_SAMPLES, CLAY_ANGLES, CLAY_ZOOM, CLAY_TZ.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forest import *          # noqa: F401,F403 — общие помощники, материал и студия
from mathutils import Quaternion
import forest


# ── камень: мягкие крупные грани, у каждой грани свой оттенок ─────────
def soft_stone(name, size, col, M, k=14, bevel=0.42, flat=0.0, seed=0, light=None):
    """
    Камень-голыш: выпуклая оболочка точек на эллипсоиде size, у каждой грани свой оттенок (как элементы у дерева),
    рёбра мягко скруглены (bevel + сглаживание). flat — плоское дно, чтобы камень лежал.
    """
    sx, sy, sz = size; pts = []
    for _ in range(k):
        zz = rr(-1, 1); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz)); j = rr(0.84, 1.04)
        pts.append(Vector((r * math.cos(th) * sx * j, r * math.sin(th) * sy * j, max(zz, -flat if flat else -1) * sz * j)))
    for k_ in range(6):
        th = k_ / 6 * TAU + rr(-0.3, 0.3); pts.append(Vector((math.cos(th) * sx * 0.85, math.sin(th) * sy * 0.85, -flat * sz if flat else -0.3 * sz)))
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    junk = list({g for g in res['geom_interior'] + res['geom_unused'] if isinstance(g, bmesh.types.BMVert)})
    if junk: bmesh.ops.delete(bm, geom=junk, context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(4), verts=bm.verts[:], edges=bm.edges[:])
    # острые рёбра получают складку: после сглаживания на голыше остаются мягкие, но читаемые плоскости
    cl = bm.edges.layers.float.get('crease_edge') or bm.edges.layers.float.new('crease_edge')
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(28): e[cl] = rr(0.2, 0.34)
    bm.to_mesh(me); bm.free()
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'CORNER')
    zs = [v.co.z for v in me.vertices]; z0, z1 = min(zs), max(zs)
    lt = light or (col[0] * 1.22, col[1] * 1.2, col[2] * 1.15)
    seed = seed or rr(0, 50)
    flat_c = []
    for poly in me.polygons:
        tone = lerp(col, shade_var(col, rnd()), 0.35)             # грани чуть разные по тону, но камень цельный
        up = max(0.0, poly.normal.z)
        for li in poly.loop_indices:
            z = me.vertices[me.loops[li].vertex_index].co.z; t = (z - z0) / (z1 - z0 + 1e-6)
            co = me.vertices[me.loops[li].vertex_index].co
            blot = n3(co.x * 2.2 / sx + seed, co.y * 2.2 / sy, co.z * 2.2 / sz)       # крупные мягкие перепады тона
            tn = lerp(tone, (tone[0] * 1.1, tone[1] * 1.04, tone[2] * 0.92), 0.5 * sstep(0.0, 0.5, blot))
            tn = lerp(tn, (tn[0] * 0.9, tn[1] * 0.92, tn[2] * 0.95), 0.5 * sstep(0.0, -0.5, blot))
            c = lerp(mul(tn, 0.8), lerp(tn, lt, 0.35 * up), t ** 0.8)
            flat_c += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set('color', flat_c)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.materials.append(M)
    # без фаски: сглаживание оболочки даёт округлый голыш, на котором едва читаются крупные плоскости
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = 3; sb.render_levels = 3
    return ob


# тёплые серые с лёгкой охрой — без голубизны
def settle(active, passive, frames=140, friction=1.0):
    """
    Раскладка физикой: active падают и ложатся на passive (и друг на друга), после чего их положение фиксируется,
    а физика убирается. Так камни в куче опираются друг на друга и ничего не висит в воздухе.
    """
    sc = bpy.context.scene
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_add()
    rw = sc.rigidbody_world; rw.substeps_per_frame = 20; rw.solver_iterations = 30
    rw.point_cache.frame_start = 1; rw.point_cache.frame_end = frames
    def add(ob, kind, shape):
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], scene=sc):
            bpy.ops.rigidbody.object_add(type=kind)
        rb = ob.rigid_body; rb.collision_shape = shape; rb.friction = friction; rb.restitution = 0.0
        rb.use_margin = True; rb.collision_margin = 0.002
        if kind == 'ACTIVE': rb.linear_damping = 0.6; rb.angular_damping = 0.92; rb.mass = 1.0
    for ob in passive: add(ob, 'PASSIVE', 'MESH' if ob.type == 'MESH' and len(ob.data.polygons) < 4000 else 'BOX')
    for ob in active: add(ob, 'ACTIVE', 'CONVEX_HULL')
    for f in range(1, frames + 1): sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    mats = {ob.name: ob.evaluated_get(dg).matrix_world.copy() for ob in active}
    with bpy.context.temp_override(scene=sc):
        bpy.ops.rigidbody.world_remove()
    for ob in active + passive:
        if ob.rigid_body:
            with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], scene=sc):
                bpy.ops.rigidbody.object_remove()
    sc.frame_set(1)
    for ob in active: ob.matrix_world = mats[ob.name]


def ground_plane():
    me = bpy.data.meshes.new('ground'); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6.0)
    bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new('ground', me); bpy.context.collection.objects.link(ob)
    return ob


STONE = hexc(0x8d8880); STONE_WARM = hexc(0x958a7c)
STONES = [hexc(0x8d8880), hexc(0x958a7c), hexc(0x7f7a72), hexc(0x9c978d), hexc(0x887d72), hexc(0x7d7b75)]


def m_rock(M):
    """Валун: крупный камень, рядом два-три поменьше, вросшие в землю; у каждой грани свой оттенок."""
    sm = rough_mat('stone', scale=6.0, strength=0.25, stretch=1.0, detail=3.0, var=0.05, distance=0.03)
    obs = [soft_stone('boulder', (0.78, 0.62, 0.62), STONE, sm, k=16, flat=0.35)]
    obs[0].location.z = 0.62 * 0.3; obs[0].rotation_euler.z = 0.4
    for i, (x, y, s, c) in enumerate([(0.82, -0.42, 0.26, STONE_WARM), (-0.72, -0.48, 0.2, STONE), (0.5, 0.55, 0.15, STONE_WARM)]):
        o = soft_stone(f'stone{i}', (s * 1.25, s, s * 0.8), c, sm, k=11, flat=0.4); o.location = (x, y, s * 0.8 * 0.35)
        o.rotation_euler = (rr(-0.2, 0.2), rr(-0.2, 0.2), rr(0, TAU)); obs.append(o)
    return obs


# ── бревно ──────────────────────────────────────────────────────────
PINE_BARK, PINE_DARK = hexc(0x7a4a30), hexc(0x4f2e1d)
WOOD_SAP, WOOD_HEART, WOOD_RING = hexc(0xefcf92), hexc(0xd29a58), hexc(0xa86a32)


def log_mesh(acc, L, R, M=None, char=0.0, seed=0.0):
    """
    Бревно вдоль +Z длиной L: кора с бороздами и пластинами (как у сосны), торцы со срезом — кольца разной ширины,
    ядро, светлая заболонь, полоса коры, трещина от сердцевины. Кромка торца чуть скруглена, без бортика.
    char — обугленность к концу +Z (для костра).
    """
    b = R * 0.1; P = Prof()
    for k in range(25): P.add((R - b) * k / 24, 0, 'endA', k / 24)
    P.arc(R - b, b, b, -PI / 2, 0, 6, 'rimA')
    for k in range(1, 121): P.add(R, b + (L - 2 * b) * k / 120, 'side', k / 120)
    P.arc(R - b, L - b, b, 0, PI / 2, 6, 'rimB')
    for k in range(1, 25): P.add((R - b) * (1 - k / 24), L, 'endB', 1 - k / 24)
    pith = (rr(-0.15, 0.15) * R, rr(-0.15, 0.15) * R); crack_a = rr(0, TAU); nring = int(rr(6, 9))
    bend = rr(-0.03, 0.03)
    def end_col(r, th):
        x, y = r * math.cos(th) - pith[0], r * math.sin(th) - pith[1]
        d = math.hypot(x, y) / R; ang = math.atan2(y, x)
        warp = d + 0.04 * nth(ang, 0, 2.0, seed) + 0.02 * math.sin(ang * 3)
        ring = (0.5 + 0.5 * math.cos(TAU * nring * max(0.0, warp) ** 0.85)) ** 8 * sstep(0.04, 0.1, d)
        c = lerp(WOOD_SAP, WOOD_HEART, sstep(0.65, 0.45, d) * 0.9)
        c = lerp(c, WOOD_RING, 0.55 * ring)
        c = lerp(c, mul(PINE_BARK, 0.85), sstep(0.88, 0.95, r / R))
        cr = math.exp(-(abs(angdiff(ang, crack_a)) * max(d, 0.04) * R / 0.006) ** 2) * sstep(0.04, 0.1, d) * sstep(0.6, 0.4, d)
        return lerp(c, mul(WOOD_RING, 0.45), 0.85 * cr), -0.004 * ring - 0.012 * cr
    def fn(v):
        th = v.th; zf = v.z0 / L
        if v.tag in ('endA', 'endB'):
            c, dz = end_col(v.r0, th); v.c = c; v.z += -dz if v.tag == 'endA' else dz
        else:
            # кора как у ствола сосны: продольные борозды между вытянутыми пластинами, пластины перебиты поперечными
            # трещинами в шахматном порядке; у каждой пластины свой тон
            thw = th + 0.35 * nth(th, v.z0 * 0.6, 1.3, seed + 3)
            u = 11 * thw / TAU + 0.3 * nth(th, v.z0 * 2.0, 2.0, seed + 13); k_ = math.floor(u)
            hk = lambda q: frac(math.sin(k_ * 12.9898 + seed * 7.3 + q * 37.719) * 43758.5)
            g = (0.5 + 0.5 * math.cos(TAU * u)) ** (3 + 3 * hk(1))                # борозды разной ширины
            # поперечные трещины редкие и неровные: у каждой полосы свой шаг и сдвиг, местами их нет совсем
            ph = v.z0 * (2.2 + 2.0 * hk(2)) + hk(3) * 5 + 0.5 * nth(th, v.z0, 2.0, seed + 5)
            plate = (0.5 + 0.5 * math.cos(TAU * ph)) ** 30 * sstep(0.45, 0.7, 0.5 + 0.5 * n3(k_ * 2.3, v.z0 * 1.5, seed + 17))
            g = min(1.0, g + 0.8 * plate * (1 - g))
            strip = 0.88 + 0.24 * frac(math.sin(k_ * 7.13 + math.floor(ph) * 3.7 + seed) * 9137.1)
            k = 1.0 if v.tag == 'side' else 1 - v.l if v.tag == 'rimA' else v.l
            push(v, -R * 0.13 * g * (k if v.tag != 'side' else 1.0))
            v.c = lerp(mul(PINE_BARK, strip), mul(PINE_BARK, 0.58), g)
            if v.tag != 'side': v.c = lerp(v.c, WOOD_SAP, 0.5 * (v.l if v.tag == 'rimA' else 1 - v.l))
            v.r *= (1 + 0.05 * nth(th, v.z0 * 0.8, 1.2, seed + 9)) * (1 + 0.06 * (0.5 - zf))   # неровный, к одному концу тоньше
        if char:
            ch = sstep(0.55, 1.0, zf) * char
            v.c = lerp(v.c, lerp(hexc(0x2a201c), hexc(0x4a3a33), 0.5 + 0.5 * nth(th, v.z0 * 3, 4.0, seed)), ch)
        v.ox = bend * math.sin(PI * zf) * L
    revolve(acc, P, 120, fn, M)


def log_obj(name, L, R, mat, loc=(0, 0, 0), rot=(0, 0, 0), char=0.0, knot=True, seed=0.0):
    a = Acc(); log_mesh(a, L, R, Matrix.Translation((0, 0, -L / 2)), char=char, seed=seed)
    if knot:                                                    # срезанный сучок
        th = rr(0, TAU); z = rr(-0.2, 0.15) * L; d = Vector((math.cos(th), math.sin(th), 0.25)).normalized()
        P = Prof(); rk = R * 0.32; hk = R * 0.35
        for k in range(6): P.add(rk * 1.4 * k / 5 * (1 - 0.3 * k / 5), 0, 'b')
        for k in range(1, 9): P.add(rk * (1 + 0.4 * (1 - k / 8) ** 2), hk * k / 8, 's', k / 8)
        for k in range(1, 7): P.add(rk * (1 - k / 6), hk + 0.004 * (1 - k / 6), 't', k / 6)
        def fk(v):
            if v.tag == 't': v.c = lerp(WOOD_HEART, WOOD_RING, 0.5 + 0.5 * math.cos(v.l * 14))
            else: v.c = lerp(PINE_BARK, PINE_DARK, 0.5 + 0.5 * math.cos(v.th * 6))
        revolve(a, P, 24, fk, frame(Vector((math.cos(th) * R * 0.85, math.sin(th) * R * 0.85, z)), d))
    ob = a.obj(name, mat); ob.location = loc; ob.rotation_euler = rot
    return ob


def bark_mat():
    return rough_mat('logbark', scale=11.0, strength=0.85, stretch=0.08, detail=10.0, var=0.12, distance=0.04)


def m_log(M):
    """Бревно-ресурс: лежит на боку, кора сосны, светлые торцы с кольцами, срезанный сучок."""
    return [log_obj('log', 1.2, 0.17, bark_mat(), loc=(0, 0, 0.17), rot=(0, PI / 2, 0.35))]


def m_stones(M):
    """Камни-ресурс: кучка из трёх-четырёх голышей разного размера и оттенка."""
    sm = rough_mat('stone', scale=6.0, strength=0.25, stretch=1.0, detail=3.0, var=0.05, distance=0.03)
    obs = []
    for i, (x, y, z, s, c) in enumerate([(0.0, 0.0, 0.11, 0.25, STONES[0]), (0.3, 0.12, 0.08, 0.18, STONES[1]), (-0.27, 0.15, 0.07, 0.16, STONES[3]),
                                         (0.07, 0.04, 0.33, 0.15, STONES[4]), (-0.05, -0.27, 0.06, 0.12, STONES[2])]):
        o = soft_stone(f'st{i}', (s * 1.2, s, s * 0.7), c, sm, k=12, flat=0.35)
        o.location = (x, y, z); o.rotation_euler = (rr(-0.2, 0.2), rr(-0.2, 0.2), rr(0, TAU)); obs.append(o)
    g = ground_plane(); settle(obs, [g], frames=70); bpy.data.objects.remove(g)
    for o in obs:                                                # укатившийся камень возвращаем к куче
        t = o.matrix_world.translation
        if math.hypot(t.x, t.y) > 0.45: o.location.x *= 0.4 / math.hypot(t.x, t.y); o.location.y *= 0.4 / math.hypot(t.x, t.y)
    return obs


# ── сноп травы ──────────────────────────────────────────────────────
def strand(acc, pts, w, t, c0, c1):
    """Травинка-стебель по точкам: плоская лента с толщиной, к кончикам сужается, кончик светлее."""
    rows_, cols_ = 26, 10; cc = []
    for i in range(rows_):
        t_ = i / (rows_ - 1) * (len(pts) - 1); k = min(int(t_), len(pts) - 2); u = t_ - k
        p0 = pts[max(0, k - 1)]; p1 = pts[k]; p2 = pts[k + 1]; p3 = pts[min(len(pts) - 1, k + 2)]
        cc.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
    tg = [(cc[min(i + 1, rows_ - 1)] - cc[max(i - 1, 0)]).normalized() for i in range(rows_)]
    def ev(i, j):
        u = i / (rows_ - 1); ang = j / cols_ * TAU
        taper = math.sin(PI * min(1.0, 0.04 + u * 0.96)) ** 0.35
        n1 = tg[i].cross(Vector((0, 0, 1)))
        if n1.length < 1e-4: n1 = Vector((1, 0, 0))
        n1.normalize(); n2 = n1.cross(tg[i]).normalized()
        p = cc[i] + n1 * math.cos(ang) * w * taper + n2 * math.sin(ang) * t * taper
        ends = max(sstep(0.25, 0.0, u), sstep(0.75, 1.0, u))
        return p, lerp(c0, c1, ends)
    acc.grid(rows_, cols_, ev)


def sheaf(acc, L=1.1, R=0.17, seed=0.0, M=None):
    """
    Сноп вдоль X: пучок широких пухлых листьев травы — тех же, что у куста, с жилкой. Листья выходят из перевязи
    в обе стороны, к концам веером расходятся, у каждого своя длина, изгиб и оттенок, часть кончиков подсохла.
    """
    greens = [hexc(0x8fb048), hexc(0x7ea243), hexc(0xa9b955), hexc(0x99a84a), hexc(0xb7b35c)]
    dry = hexc(0xd8c878)
    for side in (1, -1):
        n = 18
        for i in range(n):
            a_ = (i + rr(-0.4, 0.4)) / n * TAU
            spread = rr(0.2, 0.55)
            d = Vector((side, math.cos(a_) * spread, math.sin(a_) * spread * 0.8 + 0.08)).normalized()
            p = Vector((side * 0.02, math.cos(a_) * R * rr(0.3, 0.6), math.sin(a_) * R * rr(0.3, 0.55) + R))
            Lk = rr(0.45, 0.66); W = rr(0.065, 0.09)
            c = shade_var(greens[int(rnd() * len(greens))], rnd())
            tip = lerp(lerp(c, hexc(0xc8cf70), 0.4), dry, rr(0.0, 0.6) if rnd() < 0.5 else 0.0)
            radial = Vector((0, math.cos(a_), math.sin(a_)))
            leaf(acc, frame(p, d, radial) @ Matrix.Rotation(rr(-0.5, 0.5), 4, 'Z'), Lk, W, W * 0.3,
                 bend=rr(-0.35, 0.15) - 0.25 * (math.sin(a_) < 0), cup=rr(0.0, 0.2), base=mul(c, 0.85), tip=tip, closed=True, veins=1.0)
    # перевязь: жгут из двух витков
    rope = hexc(0xc8a46a); rope_d = hexc(0x9a7a46)
    for k in range(2):
        x0 = -0.04 + k * 0.07 + rr(-0.01, 0.01); rr_ = R * 0.62
        def ev(i, j, x0=x0, rr_=rr_):
            u = i / 47 * TAU; ang = j / 10 * TAU
            cen = Vector((x0 + 0.012 * math.sin(u * 2), math.cos(u) * rr_, math.sin(u) * rr_ * 0.9 + R))
            out = Vector((0, math.cos(u), math.sin(u) * 0.9)).normalized()
            rope_r = 0.026 * (1 + 0.15 * math.cos(ang * 2 + u * 9))
            p = cen + out * math.cos(ang) * rope_r + Vector((1, 0, 0)) * math.sin(ang) * rope_r
            return p, lerp(rope, rope_d, (0.5 + 0.5 * math.cos(u * 9 + ang)) ** 3)
        acc.grid(48, 10, ev)


def m_sheaf(M):
    a = Acc(); sheaf(a)
    ob = a.obj('sheaf', rough_mat('straw', scale=30.0, strength=0.12, stretch=1.0, detail=2.0, var=0.04, distance=0.01))
    ob.rotation_euler.z = 0.4
    return [ob]


# ── поддон 2×2 ──────────────────────────────────────────────────────
PLANK = hexc(0xc99660); PLANK_D = hexc(0xa77544); PLANK_L = hexc(0xdcad74)


def plank(name, size, loc, rot, col, mat, seed=0.0):
    """Доска: мягкий брусок, вдоль неё несколько волнистых волокон разной длины, торцы темнее; у концов шляпки гвоздей."""
    sx, sy, sz = size
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((sx, sy, sz)), verts=bm.verts)
    bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if abs((e.verts[0].co - e.verts[1].co).x) > sx * 0.5], cuts=24, use_grid_fill=True)
    bm.to_mesh(me); bm.free()
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); flat_c = []
    grains = [(rr(-0.4, 0.4) * sy, rr(-0.5, 0.5), rr(0.25, 0.8)) for _ in range(4)]
    for v in me.vertices:
        x, y, z = v.co; u = x / sx
        c = col
        for gy, gu, gl in grains:
            yy = gy + 0.01 * math.sin(u * 9 + gy * 40)
            if abs(u - gu) < gl / 2:
                c = lerp(c, PLANK_D, 0.55 * math.exp(-((y - yy) / (sy * 0.045)) ** 2) * sstep(gl / 2, gl / 2 - 0.08, abs(u - gu)))
        c = lerp(c, mul(PLANK_D, 0.85), sstep(0.44, 0.5, abs(u)))
        c = mul(c, 0.95 + 0.08 * n3(x * 3 + seed, y * 3, z * 3))
        flat_c += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set('color', flat_c); me.shade_smooth()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.materials.append(mat)
    ob.location = loc; ob.rotation_euler = rot
    bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = min(sy, sz) * 0.28; bv.segments = 3
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = 1; sb.render_levels = 1
    return ob


def pallet_base(mat):
    obs = []; nails = Acc()
    for i, y in enumerate((-0.82, 0.0, 0.82)):                    # три доски основания (снизу, вдоль X)
        obs.append(plank(f'bot{i}', (2.0 + rr(-0.03, 0.03), 0.26, 0.06), (rr(-0.02, 0.02), y + rr(-0.02, 0.02), 0.03), (0, 0, rr(-0.02, 0.02)),
                         shade_var(PLANK_D, rnd()), mat, seed=i + 20))
    for i, x in enumerate((-0.82, 0.0, 0.82)):                    # три лаги поперёк — на них держатся доски
        obs.append(plank(f'run{i}', (1.96, 0.18, 0.15), (x + rr(-0.02, 0.02), rr(-0.02, 0.02), 0.06 + 0.075), (0, 0, PI / 2 + rr(-0.015, 0.015)),
                         shade_var(PLANK_D, rnd()), mat, seed=i))
        for y in (-0.82, 0.0, 0.82):                               # гвозди снизу, в основание
            if rnd() < 0.7: sphere(nails, Vector((x + rr(-0.03, 0.03), y + rr(-0.05, 0.05), 0.062)), 0.015, hexc(0x55514c), sz=0.35, rows=8, cols=12)
    ys = [-0.8, -0.4, 0.0, 0.4, 0.8]
    zt = 0.06 + 0.15 + 0.035
    for i, y in enumerate(ys):                                     # пять досок настила, каждая своя
        w = rr(0.28, 0.33); y += rr(-0.025, 0.025)
        obs.append(plank(f'top{i}', (2.0 + rr(-0.04, 0.04), w, 0.07), (rr(-0.03, 0.03), y, zt + rr(-0.005, 0.005)),
                         (rr(-0.01, 0.01), 0, rr(-0.025, 0.025)), shade_var(PLANK, rnd()), mat, seed=i + 5))
        for xr in (-0.82, 0.0, 0.82):                              # шляпки гвоздей над лагами
            for s_ in (-1, 1):
                if rnd() < 0.85:
                    sphere(nails, Vector((xr + rr(-0.03, 0.03), y + s_ * w * 0.22, zt + 0.038)), 0.017, hexc(0x55514c), sz=0.35, rows=8, cols=12)
    obs.append(nails.obj('nails', clay_mat()))
    return obs


def m_pallet(M):
    """Поддон 2×2 клетки: три лаги, пять досок настила разного оттенка и чуть вразнобой, гвозди."""
    return pallet_base(rough_mat('plank', scale=25.0, strength=0.15, stretch=1.0, detail=3.0, var=0.05, distance=0.01))


def m_pallet_logs(M):
    """Поддон с брёвнами: штабель пирамидой, брёвна разной длины и толщины, торцы смотрят в разные стороны."""
    obs = m_pallet(M); bm_ = bark_mat()
    rows = [[-0.72, -0.36, 0.0, 0.36, 0.72], [-0.54, -0.18, 0.18, 0.54], [-0.36, 0.0, 0.36], [-0.18, 0.18]]
    z = 0.06 + 0.15 + 0.07
    for ri, row in enumerate(rows):
        R = 0.175
        for k, y in enumerate(row):
            L = rr(1.7, 1.95); Rk = R * rr(0.92, 1.06)
            obs.append(log_obj(f'log{ri}_{k}', L, Rk, bm_, loc=(rr(-0.06, 0.06), y + rr(-0.015, 0.015), z + Rk),
                               rot=(rr(-0.03, 0.03), PI / 2 + (PI if rnd() < 0.5 else 0), rr(-0.04, 0.04)), knot=rnd() < 0.4, seed=ri * 7 + k))
        z += R * 1.72
    return obs


def m_pallet_stones(M):
    """
    Поддон с камнями: голыши падают на поддон и ложатся кучей сами (физика), поэтому каждый опирается на соседей
    или на доски; невидимые бортики по краю удерживают кучу на поддоне, потом убираются.
    """
    obs = m_pallet(M)
    sm = rough_mat('stone', scale=6.0, strength=0.25, stretch=1.0, detail=3.0, var=0.05, distance=0.03)
    stones = []
    for i in range(52):                                          # кладём слоями по 9, каждый слой выше и уже
        lay = i // 9; k = i % 9; s = rr(0.16, 0.24)
        w = 0.62 - lay * 0.09
        x = (k % 3 - 1) * w + rr(-0.08, 0.08); y = (k // 3 - 1) * w + rr(-0.08, 0.08)
        o = soft_stone(f'ps{i}', (s * 1.2, s, s * 0.75), STONES[int(rnd() * len(STONES))], sm, k=11, flat=0.35)
        o.location = (x, y, 0.42 + lay * 0.32); o.rotation_euler = (rr(-0.4, 0.4), rr(-0.4, 0.4), rr(0, TAU)); stones.append(o)
    walls = []
    for (x, y, sx, sy) in [(1.02, 0, 0.04, 2.1), (-1.02, 0, 0.04, 2.1), (0, 1.02, 2.1, 0.04), (0, -1.02, 2.1, 0.04)]:
        me = bpy.data.meshes.new('wall'); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector((sx, sy, 3.0)), verts=bm.verts); bm.to_mesh(me); bm.free()
        w = bpy.data.objects.new('wall', me); bpy.context.collection.objects.link(w); w.location = (x * 0.97, y * 0.97, 1.75); walls.append(w)
    g = ground_plane()
    settle(stones, [o for o in obs if o.type == 'MESH' and o.name.startswith(('top', 'run', 'bot'))] + walls + [g], frames=220)
    for w in walls + [g]: bpy.data.objects.remove(w)
    stones = [o for o in stones if o.matrix_world.translation.z > 0.25 and abs(o.matrix_world.translation.x) < 1.0 and abs(o.matrix_world.translation.y) < 1.0]
    return obs + stones


# ── костёр ──────────────────────────────────────────────────────────
def flame_mat():
    m = bpy.data.materials.new('flame'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'col'
    nt.links.new(attr.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(attr.outputs['Color'], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 0.9; b.inputs['Roughness'].default_value = 0.7
    return m


def flame(acc, center, H, R, tongues, c_in, c_out, seed=0.0, lean=(0.0, 0.0)):
    """Язык пламени: пухлая капля, вверх расходятся закрученные языки разной высоты; lean — наклон (как от ветра)."""
    P = Prof()
    for k in range(70):
        t = k / 69; P.add(R * math.sin(PI * min(1.0, t ** 0.55)) ** 0.8 * (1 - t) ** 0.25, H * t, 's', t)
    hts = [rr(0.5, 1.0) for _ in range(tongues)]; offs = [rr(-0.25, 0.25) for _ in range(tongues)]
    def fn(v):
        t = v.l; th = v.th + 1.6 * t * t + 0.4 * math.sin(t * 5 + seed)                # языки закручены и неровны
        u = tongues * th / TAU + seed; k = int(math.floor(u)) % tongues; s = frac(u + offs[k] * t)
        tri = math.sin(PI * s) ** 1.2
        lift = sstep(0.3, 0.8, t)
        v.r *= (1 - lift) + lift * (0.25 + 0.95 * tri)
        v.z *= (1 - lift) + lift * (0.6 + 0.4 * hts[k] * (0.4 + 0.6 * tri))
        v.ox = lean[0] * t * t * H; v.oy = lean[1] * t * t * H
        v.c = lerp(c_in, c_out, sstep(0.1, 0.85, t))
    revolve(acc, P, 64, fn, Matrix.Translation(center))


def m_campfire(M):
    """
    Костёр без симметрии: кольцо камней разного размера и неровное (одни ближе, другие дальше, есть щель),
    внутри зола с угольками; поленья лежат вразнобой — разной длины, под разными углами, одно поперёк сверху,
    обугленные внутренние концы не доходят до середины; огонь — несколько языков разной высоты из углей между
    поленьями, чуть наклонены, большой язык смещён от центра.
    """
    sm = rough_mat('stone', scale=6.0, strength=0.25, stretch=1.0, detail=3.0, var=0.05, distance=0.03)
    obs = []
    a_ = rr(0, TAU); gap = rr(0, TAU)
    while a_ < gap + TAU - 0.35:
        s = rr(0.11, 0.23); r = 0.84 + rr(-0.07, 0.09)
        if abs(angdiff(a_, gap)) > 0.25:
            o = soft_stone(f'ring{len(obs)}', (s * rr(1.05, 1.4), s, s * rr(0.7, 0.95)), STONES[int(rnd() * len(STONES))], sm, k=11, flat=0.3)
            o.location = (math.cos(a_) * r * 1.06, math.sin(a_) * r * 0.94, s * 0.28)
            o.rotation_euler = (rr(-0.25, 0.25), rr(-0.25, 0.25), a_ + rr(-0.7, 0.7)); obs.append(o)
        a_ += (s + rr(0.13, 0.26)) / r
    ash = Acc(); P = Prof()
    for k in range(21): t = k / 20; P.add(0.7 * t, 0.05 * (1 - t * t) + 0.004, 'a', t)
    def fa(v):
        v.r *= 1 + 0.12 * nth(v.th, 0, 1.5, 4) * v.l
        v.c = lerp(hexc(0x3a332f), hexc(0x6a625a), sstep(0.3, 1.0, v.l) * (0.5 + 0.5 * nth(v.th, 0, 3.0, 2)))
    revolve(ash, P, 48, fa)
    for i in range(12):
        a2 = rr(0, TAU); r = rr(0.08, 0.5)
        sphere(ash, Vector((math.cos(a2) * r, math.sin(a2) * r, 0.04)), rr(0.025, 0.05), hexc(0x2e2422), sz=0.6, rows=10, cols=14)
    obs.append(ash.obj('ash', clay_mat()))
    em = Acc()
    for i in range(10):
        a2 = rr(0, TAU); r = rr(0.0, 0.26)
        sphere(em, Vector((math.cos(a2) * r, math.sin(a2) * r, 0.055)), rr(0.025, 0.045), lerp(hexc(0xff5a14), hexc(0xffa33a), rnd()), sz=0.6, rows=10, cols=14)
    obs.append(em.obj('embers', flame_mat()))
    bm_ = bark_mat()
    angs = [rr(0, TAU)]
    while len(angs) < 5:
        c_ = rr(0, TAU)
        if all(abs(angdiff(c_, q)) > 0.7 for q in angs): angs.append(c_)
    for i, a2 in enumerate(angs):
        R = rr(0.09, 0.12); r_in = rr(0.18, 0.27); r_out = rr(0.66, 0.86)
        base = Vector((math.cos(a2) * r_out, math.sin(a2) * r_out, R)); tip = Vector((math.cos(a2 + rr(-0.25, 0.25)) * r_in, math.sin(a2 + rr(-0.25, 0.25)) * r_in, R + rr(0.04, 0.14)))
        d = (tip - base).normalized(); L = (tip - base).length
        ob = log_obj(f'wood{i}', L, R, bm_, char=0.9, knot=rnd() < 0.3, seed=i)
        ob.location = (base + tip) / 2; ob.rotation_mode = 'QUATERNION'
        ob.rotation_quaternion = d.to_track_quat('Z', 'Y') @ Quaternion((0, 0, 1), rr(0, TAU)); obs.append(ob)
    a2 = rr(0, TAU); R = 0.09; L = 0.8                           # одно полено поперёк, лежит на двух других
    ob = log_obj('wood_cross', L, R, bm_, char=0.6, knot=False, seed=9)
    ob.location = (math.cos(a2) * 0.3, math.sin(a2) * 0.3, 0.24); ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((math.cos(a2 + 1.6), math.sin(a2 + 1.6), rr(-0.15, 0.15))).normalized().to_track_quat('Z', 'Y'); obs.append(ob)
    fl = Acc(); cx, cy = rr(-0.06, 0.06), rr(-0.06, 0.06)
    flame(fl, Vector((cx, cy, 0.06)), 1.2, 0.26, 4, hexc(0xffa020), hexc(0xf04a0a), seed=0.1, lean=(0.08, -0.05))
    for k in range(3):
        a3 = angs[k] + rr(0.35, 0.6); r3 = rr(0.12, 0.2)
        flame(fl, Vector((math.cos(a3) * r3, math.sin(a3) * r3, 0.06)), rr(0.42, 0.7), rr(0.1, 0.14), 3,
              hexc(0xffc840), hexc(0xff6a18), seed=rr(0, 1), lean=(rr(-0.15, 0.15), rr(-0.15, 0.15)))
    flame(fl, Vector((cx + 0.03, cy - 0.02, 0.08)), 0.6, 0.12, 3, hexc(0xfff0a0), hexc(0xffc23a), seed=0.8, lean=(0.06, -0.04))
    fo = fl.obj('flame', flame_mat()); obs.append(fo)
    ld = bpy.data.lights.new('fire', 'POINT'); ld.energy = 45; ld.color = (1.0, 0.55, 0.22); ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new('fire', ld); bpy.context.collection.objects.link(lo); lo.location = (0, 0, 0.4); lo.parent = fo
    return obs


MODELS = [
    ('06_rock', 'Валун', m_rock), ('10_log', 'Бревно', m_log), ('11_stones', 'Камни', m_stones), ('12_sheaf', 'Сноп травы', m_sheaf),
    ('13_pallet', 'Поддон 2×2', m_pallet), ('14_pallet_logs', 'Поддон с брёвнами', m_pallet_logs),
    ('15_pallet_stones', 'Поддон с камнями', m_pallet_stones), ('16_campfire', 'Костёр', m_campfire),
]

if __name__ == '__main__':
    forest.main(MODELS)
