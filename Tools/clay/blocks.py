"""
Пластилиновые блоки мира 1×1×1: трава, земля, камень, скала, коренная порода, доски, скос и участок 3×3 из них.
Материал, свет и студия — из forest.py, камешки — из props.py; правила стиля — Docs/global/clay-style.md.

Запуск (Blender 5.x, без окна):
    blender -b -P Tools/clay/blocks.py -- <папка для png> [имена через запятую]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from forest import *          # noqa: F401,F403
from props import soft_stone, settle, ground_plane, STONES, PLANK, PLANK_D   # noqa: F401
import forest

H = 0.5   # полублока


# ── помощники ───────────────────────────────────────────────────────
def h31(x, y, z, s=0.0):
    return frac(math.sin(x * 127.1 + y * 311.7 + z * 74.7 + s * 19.19) * 43758.5453)


def worley(p, cell, s=0.0):
    """Ячейки Вороного в 3D: расстояние до ближайшей и второй точки и номер ближайшей ячейки."""
    q = p / cell; xi, yi, zi = math.floor(q.x), math.floor(q.y), math.floor(q.z)
    f1 = f2 = 9.0; cid = 0.0
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = xi + dx, yi + dy, zi + dz
                fp = Vector((cx + 0.15 + 0.7 * h31(cx, cy, cz, s), cy + 0.15 + 0.7 * h31(cx, cy, cz, s + 1), cz + 0.15 + 0.7 * h31(cx, cy, cz, s + 2)))
                d = (q - fp).length
                if d < f1: f2 = f1; f1 = d; cid = h31(cx, cy, cz, s + 3)
                elif d < f2: f2 = d
    return f1, f2, cid


def cube_mesh(name, cuts=44, size=(1, 1, 1)):
    """Плотно разбитый куб с центром в (0, 0, 0.5) — заготовка блока."""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0, 0, size[2] / 2)), verts=bm.verts)
    bm.to_mesh(me); bm.free()
    return me


def rounded(p, half, r):
    """Точку поверхности коробки — на скруглённую коробку радиуса r (без бортика: кромка просто мягкая)."""
    c = Vector((0, 0, half.z)); q = p - c
    cl = Vector((max(-half.x + r, min(half.x - r, q.x)), max(-half.y + r, min(half.y - r, q.y)), max(-half.z + r, min(half.z - r, q.z))))
    n = q - cl
    if n.length < 1e-6: return p, Vector((0, 0, 1))
    n.normalize(); return c + cl + n * r, n


def finish(me, name, mat, disp, cols, smooth_iters=2):
    """Сдвиг по нормали (сглаженный по соседям, чтобы не было «крошки»), цвет вершин, объект."""
    nbr = [[] for _ in me.vertices]
    for e in me.edges: a, b = e.vertices; nbr[a].append(b); nbr[b].append(a)
    for _ in range(smooth_iters):
        disp = [0.5 * disp[i] + 0.5 * (sum(disp[j] for j in nbr[i]) / len(nbr[i]) if nbr[i] else disp[i]) for i in range(len(disp))]
    me.update(); nrm = [v.normal.copy() for v in me.vertices]
    for v in me.vertices: v.co += nrm[v.index] * disp[v.index]
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); flat = []
    for c in cols: flat += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set('color', flat)
    me.update(); me.shade_smooth()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); me.materials.append(mat)
    return ob


def block(name, mat, fn, r=0.075, cuts=44, top=None):
    """
    Блок: скруглённый куб, fn(p, n, face) → (сдвиг, цвет) для каждой вершины. top(x, y) — высота верха
    (для скоса), по умолчанию 1.
    """
    me = cube_mesh(name, cuts); half = Vector((H, H, H))
    disp, cols = [], []
    for v in me.vertices:
        p0 = v.co.copy()
        if top:                                                   # скос: верх по профилю, низ на месте
            t = top(p0.x, p0.y); p0.z = p0.z * t
        p, n = rounded(p0, Vector((H, H, (top(p0.x, p0.y) if top else 1.0) / 2)) if top else half, r)
        face = 'top' if n.z > 0.7 else 'bottom' if n.z < -0.7 else 'side'
        d, c = fn(p, n, face)
        v.co = p; disp.append(d); cols.append(c)
    return finish(me, name, mat, disp, cols)


# ── материалы блоков ────────────────────────────────────────────────
DIRT, DIRT_D, DIRT_L = hexc(0x8a5b3c), hexc(0x6b4329), hexc(0xa06c47)
GRASS, GRASS_D, GRASS_L = hexc(0x7fae45), hexc(0x5f8f34), hexc(0xa3c95a)


def dirt_fn(seed):
    """
    Земля: мягкая рыхлая глина — крупные пологие бугры и вмятины разного размера, большие пятна тона светлее/темнее,
    редкие тёмные крошки; низ темнее. Без ячеек и швов.
    """
    def fn(p, n, face):
        b = n3(p.x * 4.5 + seed, p.y * 4.5, p.z * 4.5) * 0.6 + n3(p.x * 9 + seed, p.y * 9, p.z * 9) * 0.25
        tone = n3(p.x * 3 + seed + 7, p.y * 3, p.z * 3)
        c = lerp(DIRT, DIRT_L, 0.6 * sstep(0.05, 0.45, tone)); c = lerp(c, DIRT_D, 0.6 * sstep(-0.05, -0.45, tone))
        crumb = sstep(0.62, 0.7, n3(p.x * 22 + seed, p.y * 22, p.z * 22))
        c = lerp(c, mul(DIRT_D, 0.8), 0.6 * crumb)
        c = mul(c, 0.84 + 0.16 * sstep(0.0, 0.8, p.z))
        return 0.02 * b - 0.006 * crumb, c
    return fn


def grass_hump(p, seed):
    """Кочки травы на верху: крупные выпуклые бугры разного размера (их высота над верхом блока)."""
    f1, f2, cid = worley(p * Vector((1, 1, 0.2)), 0.19, seed + 5)
    return 0.012 + 0.05 * (1 - min(1.0, f1)) ** 1.7, f1, f2, cid


def grass_cap(fn_below, seed, depth=0.2, top_h=None, is_grass=None):
    """
    Трава: толстый выпуклый слой кочками, край свисает на бока толстыми округлыми пучками разной длины,
    под пучками тень. top_h(p, n) — высота верха столбца, где лежит точка; is_grass(p, n) — трава ли наверху.
    """
    def fn(p, n, face):
        top = top_h(p, n) if top_h else 1.0
        grass_here = is_grass(p, n) if is_grass else True
        if not grass_here: return fn_below(p, n, face)
        hump, f1, f2, cid = grass_hump(p, seed)
        if face == 'top' and p.z > top - 0.05:
            c = lerp(lerp(GRASS_D, GRASS_L, cid), GRASS, 0.35)
            c = lerp(c, mul(GRASS_D, 0.8), 0.55 * sstep(0.12, 0.0, f2 - f1))          # ложбинки между кочками темнее
            c = lerp(c, (c[0] * 1.12, c[1] * 1.1, c[2] * 1.0), 0.5 * sstep(0.5, 0.0, f1))  # макушки кочек светлее
            return hump, c
        if face != 'side': return fn_below(p, n, face)
        sidec = abs(n.x) > abs(n.y)
        t = (p.y if sidec else p.x) * (1 if (n.x if sidec else n.y) > 0 else -1)
        u = (t + 8) * 5.5 + (0 if sidec else 3.3) + (1.7 if (n.x if sidec else n.y) > 0 else 0) + 0.35 * n3(t * 4 + seed, 0, 0)
        k = math.floor(u); f = u - k
        lenk = depth * (0.3 + 0.95 * h31(k, seed, 1)) * math.sin(PI * f) ** 0.45 + 0.05
        edge = (top - lenk) - p.z
        if edge < 0:
            w = sstep(0.0, -0.04, edge)
            c = lerp(lerp(GRASS_D, GRASS, cid), GRASS_L, 0.3 * sstep(-0.15, 0.0, edge))
            c = mul(c, 0.85 + 0.15 * sstep(-0.02, -0.12, edge))
            return 0.04 * w * (0.7 + 0.3 * math.sin(PI * f)), c                     # толстый, свисает наружу
        d, c = fn_below(p, n, face)
        return d - 0.006 * sstep(0.04, 0.0, edge), mul(c, 0.72 + 0.28 * sstep(0.0, 0.1, edge))   # тень под травой
    return fn


def grass_tufts(acc, spots, seed):
    """Пучки травинок на кочках: 5–8 узких пухлых травинок, торчат вверх-наружу, разной длины и оттенка."""
    for (p, s) in spots:
        nb = int(rr(5, 9))
        for k in range(nb):
            a = k / nb * TAU + rr(-0.3, 0.3)
            d = Vector((math.cos(a) * rr(0.25, 0.6), math.sin(a) * rr(0.25, 0.6), 1)).normalized()
            L = rr(0.09, 0.17) * s; c = lerp(GRASS, GRASS_L, rnd())
            leaf(acc, frame(p + Vector((math.cos(a), math.sin(a), 0)) * 0.012, d, Vector((math.cos(a), math.sin(a), 0))),
                 L, L * 0.16, L * 0.06, bend=rr(0.2, 0.7), cup=0.2, base=mul(c, 0.8), tip=lerp(c, hexc(0xc8dc78), 0.35), closed=True)


def pebbles(obs, n, sm, seed, zmax=0.8, sides=(0, 1, 2, 3)):
    """Камешки, наполовину утопленные в бок блока: разного размера и оттенка, стоят вразнобой."""
    for i in range(n):
        sd = sides[i % len(sides)]; a = sd * PI / 2
        out = Vector((math.cos(a), math.sin(a), 0)); tan = Vector((-out.y, out.x, 0))
        s = rr(0.035, 0.085)
        p = out * (H + 0.005) + tan * rr(-0.36, 0.36) + Vector((0, 0, rr(0.12, zmax)))
        o = soft_stone(f'peb{i}', (s * 1.25, s, s * 0.8), STONES[int(rnd() * len(STONES))], sm, k=10, flat=0.0)
        o.location = p; o.rotation_euler = (rr(0, TAU), rr(0, TAU), rr(0, TAU)); obs.append(o)


def stone_mat():
    return rough_mat('stone', scale=6.0, strength=0.25, stretch=1.0, detail=3.0, var=0.05, distance=0.03)


def plates_fn(base_cols, cell, gap_w, gap_d, seed, strata=None, crack_dark=0.55, bulge=0.02, texture=True):
    """
    Камень: блок разбит трещинами на крупные плиты (ячейки), у каждой плиты свой тон и чуть выпуклая середина;
    strata — слоистость (скала): ячейки вытянуты по горизонтали.
    """
    def fn(p, n, face):
        q = p * Vector((1, 1, strata)) if strata else p
        f1, f2, cid = worley(q, cell, seed)
        e = f2 - f1
        gap = sstep(gap_w, 0.0, e) ** 0.7
        c = base_cols[int(cid * len(base_cols)) % len(base_cols)]
        c = lerp(c, shade_var(c, h31(cid * 91, 1, 2)), 0.5)
        c = lerp(c, (c[0] * 1.12, c[1] * 1.1, c[2] * 1.06), 0.4 * sstep(0.1, 0.4, e))      # середины плит светлее
        tex = 0.0
        if texture:
            g1, g2, gid = worley(p, 0.045, seed + 7)               # поры: редкие мягкие ямки
            pit = sstep(0.32, 0.12, g1) * (1 if gid < 0.3 else 0)
            chip = sstep(0.12, 0.05, e) * sstep(0.15, 0.45, n3(p.x * 18 + seed, p.y * 18, p.z * 18))   # сколы у трещин
            gap = max(gap, chip * 0.8)
            c = lerp(c, mul(c, 0.72), 0.7 * pit)
            d1, _, did = worley(p, 0.03, seed + 13)                 # крапины — круглые, редкие, мягкие
            dot = sstep(0.28, 0.12, d1)
            if did < 0.06: c = lerp(c, mul(c, 0.78), 0.8 * dot)
            elif did > 0.96: c = lerp(c, (c[0] * 1.2, c[1] * 1.18, c[2] * 1.14), 0.7 * dot)
            strk = math.exp(-((frac((p.x + p.y) * 7 + p.z * 13 + 2 * n3(p.x * 3, p.y * 3, p.z * 3 + seed)) - 0.5) / 0.03) ** 2)
            c = lerp(c, mul(c, 0.9), 0.4 * strk * sstep(0.1, 0.3, e))   # тонкие слои-полосы в камне
            tex = -0.006 * pit + 0.004 * n3(p.x * 9 + seed, p.y * 9, p.z * 9)
        c = lerp(c, mul(c, crack_dark), 0.85 * gap)
        c = mul(c, 0.88 + 0.12 * sstep(0.0, 0.9, p.z))
        tilt = 0.012 * (h31(cid * 37, 2, 3) - 0.5)                  # плиты стоят чуть на разной высоте
        return bulge * sstep(0.0, 0.3, e) + tilt - gap_d * gap + tex, c
    return fn


# ── модели ──────────────────────────────────────────────────────────
def m_grass(M):
    obs = [block('grass', rough_mat('soil', scale=8.0, strength=0.2, stretch=1.0, detail=3.0, var=0.05, distance=0.02),
                 grass_cap(dirt_fn(3.0), 3.0), cuts=70)]
    pebbles(obs, 4, stone_mat(), 3.0, zmax=0.55)
    t = Acc(); spots = []
    for _ in range(9):
        x, y = rr(-0.38, 0.38), rr(-0.38, 0.38); p = Vector((x, y, 1.0)); hmp = grass_hump(p, 3.0)[0]
        spots.append((Vector((x, y, 1.0 + hmp - 0.01)), rr(0.8, 1.3)))
    grass_tufts(t, spots, 3.0); obs.append(t.obj('tufts', clay_mat()))
    return obs


def m_dirt(M):
    obs = [block('dirt', rough_mat('soil', scale=8.0, strength=0.2, stretch=1.0, detail=3.0, var=0.05, distance=0.02), dirt_fn(7.0))]
    pebbles(obs, 10, stone_mat(), 7.0, zmax=0.9)
    return obs


def m_stone(M):
    cols = [hexc(0x8d8880), hexc(0x958a7c), hexc(0x7f7a72), hexc(0x9c978d), hexc(0x887d72)]
    return [block('stone', stone_mat(), plates_fn(cols, 0.4, 0.05, 0.022, 11.0, bulge=0.008), cuts=110)]


def m_cliff(M):
    return [block('cliff', stone_mat(), m_cliff_fn(), cuts=110)]


def m_cliff_fn():
    """
    Скала: горизонтальные пласты разной толщины, каждый чуть выдвинут или утоплен и своего тона; между пластами
    тёмные щели, внутри пласта редкие вертикальные трещины со сдвигом.
    """
    cols = [hexc(0x58534f), hexc(0x625b54), hexc(0x4f4b48), hexc(0x6a6158), hexc(0x55504c)]
    bounds = [0.0]
    while bounds[-1] < 5.0: bounds.append(bounds[-1] + rr(0.13, 0.27))
    def fn(p, n, face):
        z = p.z + 0.07 * n3(p.x * 2.2, p.y * 2.2, 21.0) + 0.025 * n3(p.x * 6, p.y * 6, 4.0)
        k = max(0, min(len(bounds) - 2, sum(1 for b in bounds if b <= z) - 1))
        f = (z - bounds[k]) / (bounds[k + 1] - bounds[k])
        seam = sstep(0.12, 0.0, min(f, 1 - f) * (bounds[k + 1] - bounds[k]) / 0.1) if face != 'top' else 0.0
        out = 0.025 * (h31(k, 21, 1) - 0.5) * (1 if face != 'top' else 0)
        t = (p.y if abs(n.x) > abs(n.y) else p.x) + 0.5 * h31(k, 21, 2)
        v = frac(t * (0.9 + 1.2 * h31(k, 21, 3)) + 0.08 * n3(p.z * 6, t * 3, 5.0))
        vcr = sstep(0.035, 0.0, min(v, 1 - v)) * (1 if h31(k, math.floor(t * (0.9 + 1.2 * h31(k, 21, 3))), 4) < 0.35 else 0) * (1 if face != 'top' else 0) * sstep(0.1, 0.3, min(f, 1 - f))
        c = cols[int(h31(k, 21, 5) * len(cols))]
        if face == 'top':
            f1, f2, cid = worley(p, 0.35, 21.0); c = lerp(cols[int(cid * len(cols))], c, 0.4)
            vcr = sstep(0.04, 0.0, f2 - f1)
        # скалистая фактура: пласт сколот плоскими гранями (вогнутые сколы), рёбра между сколами светлее
        g1, g2, gid = worley(p * Vector((1, 1, 1.6)), 0.085, 21.0 + k)
        chip = -0.016 * g1 ** 1.4
        ridge = sstep(0.08, 0.0, g2 - g1)
        c = lerp(c, shade_var(c, gid), 0.35)
        c = lerp(c, (c[0] * 1.18, c[1] * 1.15, c[2] * 1.1), 0.45 * ridge)
        c = lerp(c, (c[0] * 1.1, c[1] * 1.08, c[2] * 1.04), 0.3 * sstep(0.2, 0.5, min(f, 1 - f)))
        c = lerp(c, mul(c, 0.4), 0.85 * max(seam, vcr))
        return out + chip - 0.03 * max(seam, vcr), c
    return fn


def bedrock_fn(seed):
    """
    Коренная порода: тёмный цельный монолит, не плиты. Крупные мягкие наплывы, две-три длинные глубокие трещины,
    тонкие светлые жилы (как кварц) волнами через грани и редкие светлые вкрапления-кристаллики.
    """
    base = [hexc(0x3f3b3d), hexc(0x47403f), hexc(0x36353a), hexc(0x4b4645)]
    def fn(p, n, face):
        bulge = 0.03 * n3(p.x * 2.4 + seed, p.y * 2.4, p.z * 2.4) + 0.012 * n3(p.x * 6, p.y * 6, p.z * 6 + seed)
        tone = 0.5 + 0.5 * n3(p.x * 2.0 + seed + 3, p.y * 2.0, p.z * 2.0)
        c = lerp(lerp(base[2], base[1], tone), base[3], 0.35 * sstep(0.6, 0.9, tone))
        cr = abs(n3(p.x * 1.6 + seed, p.y * 1.6, p.z * 1.6 + 5))
        crack = sstep(0.035, 0.0, cr)                              # длинные извилистые трещины
        vein = sstep(0.014, 0.0, abs(n3(p.x * 2.0 + seed + 9, p.y * 2.0, p.z * 2.0) + 0.08 * n3(p.x * 6, p.y * 6, p.z * 6)))
        c = lerp(c, hexc(0xa99f92), 0.6 * vein * (1 - crack))
        d1, _, did = worley(p, 0.06, seed + 13)                    # редкие кристаллики — круглые мягкие пятнышки
        if did < 0.05: c = lerp(c, hexc(0xc9c3b8), 0.85 * sstep(0.3, 0.12, d1))
        c = lerp(c, mul(c, 0.3), 0.9 * crack)
        c = mul(c, 0.85 + 0.15 * sstep(-0.02, 0.03, bulge))
        return bulge - 0.045 * crack + 0.003 * vein, c
    return fn


def m_bedrock(M):
    return [block('bedrock', stone_mat(), bedrock_fn(31.0), cuts=110)]


def m_planks(M):
    """Доски: блок собран из вертикальных досок разной ширины и тона, на торцах сверху видны кольца, гвозди."""
    mat = rough_mat('plank', scale=25.0, strength=0.15, stretch=1.0, detail=3.0, var=0.05, distance=0.01)
    xs = [-H];
    while xs[-1] < H - 0.12: xs.append(xs[-1] + rr(0.16, 0.26))
    xs[-1] = H
    def fn(p, n, face):
        a = math.atan2(p.y, p.x)
        u = p.x if abs(n.y) > 0.5 else p.y                       # поперёк досок на этой грани
        k = max(0, min(len(xs) - 2, sum(1 for x in xs if x <= u) - 1))
        x0, x1 = xs[k], xs[k + 1]; f = (u - x0) / (x1 - x0)
        seam = sstep(0.08, 0.0, min(f, 1 - f) * (x1 - x0) / 0.12)
        hk = h31(k, 3, 5, 1 if abs(n.y) > 0.5 else 2)
        c = shade_var(PLANK, hk)
        gu = (u - x0) / (x1 - x0) * (2 + 2 * hk) + 0.25 * math.sin(p.z * (4 + 4 * hk) + k)
        grain = math.exp(-((frac(gu) - 0.5) / 0.05) ** 2) * sstep(0.3, 0.6, 0.5 + 0.5 * n3(k * 3.0, p.z * 2.5, 1.0))
        c = lerp(c, PLANK_D, 0.6 * grain)
        if face == 'top':
            rings = (0.5 + 0.5 * math.cos(TAU * (abs(p.x) + abs(p.y)) * 6)) ** 6
            c = lerp(mul(c, 1.05), PLANK_D, 0.3 * rings)
        c = lerp(c, mul(PLANK_D, 0.6), 0.85 * seam)
        return 0.006 * (1 - seam) - 0.022 * seam - 0.003 * grain, c
    obs = [block('planks', mat, fn, r=0.05, cuts=70)]
    nails = Acc()
    for side in range(4):
        a = side * PI / 2; out = Vector((math.cos(a), math.sin(a), 0)); tan = Vector((-out.y, out.x, 0))
        for k in range(len(xs) - 1):
            c = (xs[k] + xs[k + 1]) / 2 * (1 if side in (0, 1) else -1)
            for z in (0.18, 0.82):
                if rnd() < 0.8:
                    sphere(nails, out * (H + 0.008) + tan * c + Vector((0, 0, z + rr(-0.02, 0.02))), 0.016, hexc(0x55514c), sz=0.4, rows=8, cols=12)
    nb = nails.obj('nails', clay_mat()); obs.append(nb)
    return obs


def m_slope(M):
    """Скос: травяной скат; трава лежит на наклонном верхе и спускается пучками на бока."""
    top = lambda x, y: max(0.06, 1.0 - (x + H) * 0.94)
    obs = [block('slope', rough_mat('soil', scale=8.0, strength=0.2, stretch=1.0, detail=3.0, var=0.05, distance=0.02),
                 slope_fn(top, 13.0), top=top, r=0.06)]
    pebbles(obs, 2, stone_mat(), 13.0, zmax=0.3, sides=(1, 3))
    return obs


def slope_fn(top, seed):
    dirt = dirt_fn(seed)
    def fn(p, n, face):
        h = top(p.x, p.y)
        f1, f2, cid = worley(p * Vector((1, 1, 0.3)), 0.16, seed + 5)
        if n.z > 0.3:                                             # наклонный верх — трава
            c = lerp(lerp(GRASS_D, GRASS_L, cid), GRASS, 0.4)
            return 0.016 * (1 - f1) ** 1.5, lerp(c, mul(GRASS_D, 0.85), 0.5 * sstep(0.1, 0.0, f2 - f1))
        u = (p.x + p.y) * 9 + 0.6 * n3(p.x * 4 + seed, p.y * 4, p.z * 4); k = math.floor(u); f = u - k
        lenk = 0.15 * (0.45 + 0.8 * h31(k, seed, 1)) * math.sin(PI * f) ** 0.7
        edge = (h - lenk) - p.z
        if edge < 0:
            return 0.016 * sstep(0.0, -0.06, edge), lerp(lerp(GRASS_D, GRASS, cid), GRASS_L, 0.3 * sstep(-0.12, 0.0, edge))
        d, c = dirt(p, n, face)
        return d - 0.008 * sstep(0.03, 0.0, edge), mul(c, 0.82 + 0.18 * sstep(0.0, 0.08, edge))
    return fn


def merged(name, cells, mat, fn, voxel=0.018, smooth=12):
    """
    Тело из нескольких блоков одного материала: коробки склеиваются в одну поверхность (вокселизация), наружные
    рёбра мягко скругляются сглаживанием, а между соседями шва нет. fn(p, n, face) красит и даёт рельеф.
    """
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    for (i, j, k) in cells:
        r = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.translate(bm, vec=Vector((i, j, k + 0.5)), verts=r['verts'])
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    rm = ob.modifiers.new('rm', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = voxel
    sm = ob.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.8; sm.iterations = smooth
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob)
    bm = bmesh.new(); bm.from_mesh(me2)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.004], context='VERTS')
    bm.to_mesh(me2); bm.free(); me2.update()
    disp, cols = [], []
    for v in me2.vertices:
        p = v.co.copy(); n = v.normal.copy()
        face = 'top' if n.z > 0.7 else 'bottom' if n.z < -0.7 else 'side'
        d, c = fn(p, n, face); disp.append(d); cols.append(c)
    return finish(me2, name, mat, disp, cols)


def m_patch(M):
    """
    Участок 3×3: блоки одного материала слиты, как в игре (между соседями шва нет, скруглены только наружные рёбра).
    Трава на земле, ступенька вверх, яма, каменный выход, скала уступом, коренная порода на дне ямы.
    """
    cols3 = {(0, 0): ['dirt', 'dirt', 'grass'], (1, 0): ['dirt', 'dirt', 'grass'], (2, 0): ['dirt', 'stone', 'stone', 'grass'],
             (0, 1): ['dirt', 'dirt', 'grass'], (1, 1): ['bedrock'], (2, 1): ['dirt', 'stone', 'stone', 'grass'],
             (0, 2): ['cliff', 'cliff', 'cliff'], (1, 2): ['dirt', 'stone', 'grass'], (2, 2): ['cliff', 'cliff', 'cliff', 'cliff']}
    groups = {'soil': [], 'stone': [], 'cliff': [], 'bedrock': []}
    tops = {}
    for (i, j), st in cols3.items():
        tops[(i, j)] = (len(st), st[-1])
        for k, m in enumerate(st):
            groups['soil' if m in ('dirt', 'grass') else m].append((i - 1, j - 1, k))
    def cell_of(p, n):
        q = p - n * 0.06
        return (max(0, min(2, math.floor(q.x + 1.5))), max(0, min(2, math.floor(q.y + 1.5))))
    top_h = lambda p, n: float(tops[cell_of(p, n)][0])
    is_grass = lambda p, n: tops[cell_of(p, n)][1] == 'grass' and p.z > tops[cell_of(p, n)][0] - 0.5
    soil = rough_mat('soil', scale=8.0, strength=0.2, stretch=1.0, detail=3.0, var=0.05, distance=0.02)
    sm = stone_mat(); obs = []
    stone_cols = [hexc(0x8d8880), hexc(0x958a7c), hexc(0x7f7a72), hexc(0x9c978d), hexc(0x887d72)]
    obs.append(merged('soil', groups['soil'], soil, grass_cap(dirt_fn(5.0), 5.0, top_h=top_h, is_grass=is_grass)))
    obs.append(merged('stone', groups['stone'], sm, plates_fn(stone_cols, 0.4, 0.05, 0.022, 11.0, bulge=0.008)))
    obs.append(merged('cliff', groups['cliff'], sm, m_cliff_fn()))
    obs.append(merged('bedrock', groups['bedrock'], sm, bedrock_fn(31.0)))
    t = Acc(); spots = []
    for (i, j), (h, m) in tops.items():
        if m != 'grass': continue
        for _ in range(3):
            x, y = i - 1 + rr(-0.38, 0.38), j - 1 + rr(-0.38, 0.38); p = Vector((x, y, h))
            spots.append((Vector((x, y, h + grass_hump(p, 5.0)[0] - 0.02)), rr(0.8, 1.3)))
    grass_tufts(t, spots, 5.0); obs.append(t.obj('tufts', clay_mat()))
    return obs


MODELS = [
    ('20_block_grass', 'Трава', m_grass), ('21_block_dirt', 'Земля', m_dirt), ('22_block_stone', 'Камень', m_stone),
    ('23_block_cliff', 'Скала', m_cliff), ('24_block_bedrock', 'Коренная порода', m_bedrock),
    ('27_blocks_patch', 'Участок 3×3', m_patch),
]

if __name__ == '__main__':
    forest.main(MODELS)
