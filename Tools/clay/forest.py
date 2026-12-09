"""
Пластилиновые модели группы «Лес и камни» для Emberhold: сосна, кедр, берёза, куст, обобранный куст, валун, пень.

Запуск (Blender 5.x, без окна):
    blender -b -P Tools/clay/forest.py -- <папка для png> [имена через запятую]
Переменные: CLAY_SIZE (px), CLAY_SAMPLES, CLAY_ANGLES=0,90,180,270 — оборот вокруг модели (файлы *_aNNN.png),
CLAY_ZOOM и CLAY_TZ — крупный план (во сколько раз ближе и на какой доле высоты прицел).

Каждая модель собирается скриптом из крупных мягких форм, красится цветом вершин (атрибут "col")
и рендерится в Cycles на сером студийном фоне: большой мягкий ключевой свет слева-спереди,
рассеянный серый мир, изогнутый задник без горизонта.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, noise

PI, TAU = math.pi, 2 * math.pi
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
OUT = ARGS[0] if ARGS else '/tmp/clay'
ONLY = set(ARGS[1].split(',')) if len(ARGS) > 1 and ARGS[1] else None
SIZE = int(os.environ.get('CLAY_SIZE', '1000'))
SAMPLES = int(os.environ.get('CLAY_SAMPLES', '128'))
# ракурсы для оборота вокруг модели, градусы: CLAY_ANGLES=0,90,180,270
ANGLES = [int(x) for x in os.environ.get('CLAY_ANGLES', '0').split(',')]


# ── мелочи ──────────────────────────────────────────────────────────
def hexc(h):
    """sRGB hex → линейный цвет."""
    c = [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
def lerp(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade_var(c, k):
    """
    Свой оттенок целому элементу (ярусу, лапе, листу), как у листьев куста: k — случайное 0..1.
    Чуть светлее и теплее или чуть темнее и холоднее; внутри элемента цвет не дробится.
    """
    if k > 0.5:
        t = (k - 0.5) * 2; return lerp(c, (c[0] * 1.4 + 0.012, c[1] * 1.22 + 0.01, c[2] * 0.88), 0.8 * t)
    t = (0.5 - k) * 2; return lerp(c, (c[0] * 0.68, c[1] * 0.8, c[2] * 0.95), 0.8 * t)


def mottle(c, n1, n2, warm=0.3, cool=0.3):
    """Пятна оттенка по двум шумам (−1..1): тёплые жёлто-зелёные и холодные тёмные — чтобы цвет не был монотонным."""
    w = (c[0] * 1.6 + 0.03, c[1] * 1.25 + 0.015, c[2] * 0.6)
    k = (c[0] * 0.6, c[1] * 0.74, c[2] * 1.0)
    c = lerp(c, w, warm * sstep(-0.05, 0.35, n1))
    return lerp(c, k, cool * sstep(-0.05, 0.35, n2))
def mul(a, k): return tuple(x * k for x in a)
def sstep(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)
def frac(x): return x - math.floor(x)
def angdiff(a, b): return math.atan2(math.sin(a - b), math.cos(a - b))
def n3(x, y, z): return noise.noise(Vector((x, y, z)))
def nth(th, z, f, s=0.0): return n3(math.cos(th) * f + s, math.sin(th) * f - s, z * f)

_seed = [1]
def srand(s): _seed[0] = s * 7919 + 13
def rnd():
    _seed[0] = (_seed[0] * 16807) % 2147483647; return (_seed[0] - 1) / 2147483646
def rr(a, b): return a + (b - a) * rnd()


# ── накопитель геометрии: много частей → один объект ─────────────────
class Acc:
    def __init__(self): self.v, self.c, self.f = [], [], []

    def grid(self, rows, cols, ev, M=None):
        """Сетка rows × cols, столбцы замкнуты по кругу. ev(i, j) → (точка, цвет)."""
        base = len(self.v)
        for i in range(rows):
            for j in range(cols):
                p, c = ev(i, j)
                p = Vector(p)
                if M is not None: p = M @ p
                self.v.append(p); self.c.append(c)
        for i in range(rows - 1):
            for j in range(cols):
                a = base + i * cols + j; b = base + i * cols + (j + 1) % cols
                self.f.append((a, b, base + (i + 1) * cols + (j + 1) % cols, base + (i + 1) * cols + j))

    def obj(self, name, mat, subsurf=0):
        me = bpy.data.meshes.new(name); me.from_pydata([tuple(p) for p in self.v], [], self.f); me.update()
        ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
        flat = []
        for c in self.c: flat += [c[0], c[1], c[2], 1.0]
        ca.data.foreach_set('color', flat)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
        bmesh.ops.dissolve_degenerate(bm, dist=1e-7, edges=bm.edges[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.to_mesh(me); bm.free()
        me.shade_smooth()
        ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
        ob.data.materials.append(mat)
        if subsurf:
            m = ob.modifiers.new('sub', 'SUBSURF'); m.levels = subsurf; m.render_levels = subsurf
        return ob


class Prof:
    """Профиль тела вращения от центра дна по боку к центру верха: точки (r, z), часть tag и местная координата l."""
    def __init__(self): self.p = []
    def last(self): return self.p[-1]
    def add(self, r, z, tag, l=0.0):
        if self.p and abs(self.p[-1][0] - r) < 1e-7 and abs(self.p[-1][1] - z) < 1e-7: return self
        self.p.append((max(0.0, r), z, tag, l)); return self
    def arc(self, cx, cz, rad, a0, a1, n, tag):
        for i in range(n + 1):
            t = i / n; a = a0 + (a1 - a0) * t
            self.add(cx + rad * math.cos(a), cz + rad * math.sin(a), tag, t)
        return self


class V:  # состояние вершины тела вращения для функций формы
    __slots__ = ('r', 'z', 'r0', 'z0', 'nr', 'nz', 'tag', 'l', 'th', 'ox', 'oy', 'c')


def revolve(acc, P, cols, fn, M=None):
    pts = P.p; rows = len(pts); nrm = []
    for i in range(rows):
        a = pts[max(0, i - 1)]; b = pts[min(rows - 1, i + 1)]
        tr, tz = b[0] - a[0], b[1] - a[1]; L = math.hypot(tr, tz) or 1
        nrm.append((tz / L, -tr / L))
    v = V()
    def ev(i, j):
        r, z, tag, l = pts[i]; th = j / cols * TAU
        v.r = v.r0 = r; v.z = v.z0 = z; v.nr, v.nz = nrm[i]; v.tag = tag; v.l = l; v.th = th; v.ox = v.oy = 0.0; v.c = (1, 1, 1)
        fn(v)
        return (v.r * math.cos(th) + v.ox, v.r * math.sin(th) + v.oy, v.z), v.c
    acc.grid(rows, cols, ev, M)


def push(v, d): v.r += d * v.nr; v.z += d * v.nz


# ── материалы ───────────────────────────────────────────────────────
def clay_mat():
    m = bpy.data.materials.new('clay'); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']
    attr = nt.nodes.new('ShaderNodeAttribute'); attr.attribute_name = 'col'
    nt.links.new(attr.outputs['Color'], b.inputs['Base Color'])
    for k, val in [('Roughness', 0.62), ('Specular IOR Level', 0.22), ('Subsurface Weight', 0.12),
                   ('Subsurface Scale', 0.04), ('Sheen Weight', 0.12), ('Sheen Roughness', 0.6)]:
        if k in b.inputs: b.inputs[k].default_value = val
    if 'Subsurface Radius' in b.inputs: b.inputs['Subsurface Radius'].default_value = (1.0, 0.55, 0.35)
    return m


def rough_mat(name, scale=30.0, strength=0.25, stretch=1.0, detail=6.0, var=0.1, distance=0.02):
    """
    Глина с шероховатостью: процедурный шум в координатах объекта уходит в рельеф (Bump) и чуть-чуть в цвет.
    stretch < 1 вытягивает шум вдоль оси Z (волокна коры), scale — частота зерна.
    """
    m = clay_mat(); m.name = name; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    attr = next(n for n in nt.nodes if n.type == 'ATTRIBUTE')
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, stretch)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = detail; nz.inputs['Roughness'].default_value = 0.62
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector'])
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = strength; bump.inputs['Distance'].default_value = distance
    nt.links.new(nz.outputs['Fac'], bump.inputs['Height']); nt.links.new(bump.outputs['Normal'], b.inputs['Normal'])
    k = nt.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY_ADD'
    k.inputs[1].default_value = 2 * var; k.inputs[2].default_value = 1 - var
    nt.links.new(nz.outputs['Fac'], k.inputs[0])
    sc = nt.nodes.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'
    nt.links.new(attr.outputs['Color'], sc.inputs[0]); nt.links.new(k.outputs['Value'], sc.inputs['Scale'])
    nt.links.new(sc.outputs['Vector'], b.inputs['Base Color'])
    return m


def flat_mat(rgb, rough=1.0):
    m = bpy.data.materials.new('bg'); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = 0.0
    return m


# ── части ───────────────────────────────────────────────────────────
def trunk(acc, R0, R1, H, col, roots=(), grooves=0, gdepth=0.0, gdark=0.85, bend=None, paint=None, top='dome',
          style='grooves', crack=None, plate_h=0.22, twist=0.0, cols=96, rows=90, cvar=0.0):
    """
    Ствол: мягкая «нога» и корни у земли, кора, верх куполом (прячется в кроне). style — рисунок коры:
      'grooves' — продольные борозды (сосна);
      'plates'  — кора треснула на выпуклые пластины: продольные щели + поперечные трещины вразбежку (кедр);
      'twist'   — борозды закручены по спирали (twist — оборотов на единицу высоты);
      'deep'    — редкие глубокие рваные борозды, в щелях виден другой цвет (crack).
    crack — цвет в глубине щелей (по умолчанию просто темнее коры).
    """
    F = min(0.05, R0 * 0.35)
    def rAt(z): return R1 + (R0 - R1) * max(0.0, 1 - z / H) ** 1.3
    def foot(z): return math.sqrt(max(0.0, 1 - ((F - z) / F) ** 2)) if z < F else 1.0
    P = Prof()
    for k in range(7): P.add((rAt(0) - F) * k / 6, 0, 'bottom', k / 6)
    n = rows
    for k in range(1, n + 1):
        z = (k / n) ** 1.3 * H * 0.97; P.add(rAt(z) - F + F * foot(z), z, 'side', z / H)
    P.arc(0, H * 0.97, rAt(H * 0.97), 0, PI / 2, 8, 'cap')
    def rootsAt(th, z):
        s = 0.0
        for a, w, A, h in roots: s += A * math.exp(-(angdiff(th, a) / w) ** 2) * max(0.0, 1 - z / h) ** 2
        return s
    def fn(v):
        z = v.z0
        if v.tag == 'bottom':
            v.r *= (rAt(0) - F + rootsAt(v.th, 0)) / (rAt(0) - F); v.c = mul(col, 0.7); return
        v.r += rootsAt(v.th, z) * (0.7 + 0.3 * foot(z))
        g = 0.0
        if grooves:
            thw = v.th + 0.25 * nth(v.th, z * 0.5, 1.2, 3) + TAU * twist * z
            if style == 'plates':
                u = grooves * thw / TAU + 0.35 * nth(v.th, z * 1.5, 2.2, 11); cell = math.floor(u)
                hc = frac(math.sin(cell * 12.9898) * 43758.5)
                gv = (0.5 + 0.5 * math.cos(TAU * u)) ** 10                        # продольная щель между пластинами
                ph = frac(z / (plate_h * (0.7 + 0.6 * hc)) + hc * 3.1 + 0.3 * nth(v.th, z, 2.5, 7))
                gh = sstep(0.12, 0.0, ph) + sstep(0.88, 1.0, ph)                  # поперечная трещина
                bulge = math.sin(PI * ph) * (1 - (2 * frac(u) - 1) ** 2)          # пластина выпуклая
                g = min(1.0, gv + gh)
                push(v, -gdepth * g + gdepth * 0.35 * bulge)
                v.c = lerp(lerp(col, mul(col, 1.12), bulge * 0.5), crack or mul(col, gdark), g)
            elif style == 'deep':
                g = sstep(0.55, 0.95, (0.5 + 0.5 * math.cos(grooves * thw)) + 0.25 * nth(v.th, z * 2, 2.5, 5))
                push(v, -gdepth * g)
                v.c = lerp(col, crack or mul(col, gdark), g)
            else:
                g = (0.5 + 0.5 * math.cos(grooves * thw)) ** 4
                push(v, -gdepth * g)
                v.c = lerp(col, crack or mul(col, gdark), g)
        else:
            v.c = col
        if cvar:
            v.c = mul(v.c, 0.9 + 0.2 * (0.5 + 0.5 * nth(v.th, z * 0.8, 2.2, 13)))
            v.c = lerp(v.c, (v.c[0] * 0.85, v.c[1] * 0.85, v.c[2] * 0.95), cvar * sstep(0.1, 0.5, nth(v.th, z * 1.5, 3.0, 17)))
        if paint: paint(v)
        if bend: v.ox, v.oy = bend(z)
    revolve(acc, P, cols, fn)


def tier(acc, R, h, z0, N, col, droop=0.16, amp=0.16, phase=0.0, seed=0.0, under=0.3, curve=1.15, edge=0.06, tip_light=None,
         strokes=0, sdepth=0.012, tex='strokes', thick=0.0, M=None):
    """
    Ярус хвои: толстая лепёшка постоянной толщины (thick, по умолчанию 0.09 + 0.06·R) с полностью круглым краем —
    без острой кромки и без светлой окантовки. Зубцы свисают и чуть загнуты вниз,
    от середины яруса к каждому зубцу идёт складка. Цвет ровный.
    strokes — сколько элементов рельефа хвои по кругу (0 — гладко); tex — какой рельеф:
      'strokes' — тонкие волнистые прерывистые бороздки от верхушки яруса к краю, будто процарапаны стекой;
      'scales'  — чешуйки внахлёст рядами, нижний край каждой скруглён и чуть приподнят;
      'tufts'   — край яруса разбит на мелкие зубчики-пучки, по поверхности редкие бороздки;
      'smooth'  — без рельефа (только мягкие вмятины из материала).
    """
    # Ярус — толстая лепёшка: верх идёт от вершины к краю, низ повторяет его на толщине T0 (к стволу толще),
    # край — полукруг радиуса T0/2, касательный и к верху, и к низу: ни острой кромки, ни окантовки.
    NT = 110 if tex == 'scales' else 60
    T0 = thick if thick else (0.09 + 0.06 * R)
    top = [(R * (1 - t), h * t ** curve) for t in (k / NT for k in range(NT + 1))]   # от края к вершине
    def nrm_at(k):
        a = top[max(0, k - 1)]; b = top[min(NT, k + 1)]
        tr, tz = b[0] - a[0], b[1] - a[1]; Ln = math.hypot(tr, tz) or 1.0
        return (tz / Ln, -tr / Ln)            # наружу-вверх (верх идёт от края к оси)
    bottom = []
    for k in range(NT + 1):
        nr_, nz_ = nrm_at(k); T = T0 * (1 + 1.2 * (k / NT))
        br, bz = top[k][0] - nr_ * T, top[k][1] - nz_ * T
        if br < 0.12 * R: break
        bottom.append((br, bz))
    P = Prof()
    P.add(0.0, bottom[-1][1] - 0.02, 'under', 0.0)
    for (br, bz) in reversed(bottom[1:]): P.add(br, bz, 'under', br / R)
    ne = nrm_at(0); de = (ne[1], -ne[0])      # касательная наружу от вершины
    cx, cz = top[0][0] - ne[0] * T0 / 2, top[0][1] - ne[1] * T0 / 2
    a_b = math.atan2(-ne[1], -ne[0]); a_d = math.atan2(de[1], de[0])
    sweep = angdiff(a_d, a_b); sweep = PI if sweep > 0 else -PI
    for k in range(17):
        t = k / 16; a = a_b + sweep * t
        P.add(cx + T0 / 2 * math.cos(a), cz + T0 / 2 * math.sin(a), 'rim', t)
    for k, (r, z) in enumerate(top[1:], 1):
        P.add(r, z, 'upper', k / NT)
    def fn(v):
        s = frac(N * v.th / TAU + phase); tri = 1 - abs(2 * s - 1); f = tri ** 2.2
        wav = 0.05 * nth(v.th, 0, 1.4, seed)
        if v.tag == 'under': w = v.l ** 2
        elif v.tag == 'rim': w = 1.0
        else: w = sstep(0.0, 1.0, 1 - v.l) ** 1.3
        v.r += w * R * (amp * f - amp * 0.55 + wav)
        v.z -= w * h * droop * f
        v.c = mul(col, 0.85) if v.tag == 'under' else col
        if v.tag != 'under':
            tipf = 1.0 if v.tag == 'rim' else sstep(0.5, 0.0, v.l)
            v.c = lerp(mul(v.c, 0.9), (v.c[0] * 1.22, v.c[1] * 1.18, v.c[2] * 1.05), 0.2 + 0.5 * tipf)
            if TREE_MOTTLE: v.c = mottle(v.c, nth(v.th, v.z0, 1.6, seed + 1), nth(v.th, v.z0, 1.9, seed + 7), 0.85, 0.6)
        if tex == 'tufts':
            s2 = frac(N * 4 * v.th / TAU + phase * 4 + 0.3 * wav); t2 = (1 - abs(2 * s2 - 1)) ** 2
            w2 = 1.0 if v.tag == 'rim' else (v.l ** 3 if v.tag == 'under' else sstep(0.0, 1.0, 1 - v.l) ** 5)
            v.r += w2 * R * 0.06 * (t2 - 0.5); v.z -= w2 * h * 0.07 * t2
            if v.tag != 'under': v.c = lerp(v.c, (v.c[0] * 1.2, v.c[1] * 1.16, v.c[2] * 1.03), 0.45 * t2 * w2)
        if strokes and tex == 'scales' and v.tag != 'under':
            down = 1 - v.l if v.tag == 'upper' else 1.0
            rowsN = 7.0; vv = down * rowsN + 0.15 * nth(v.th, v.z0, 2.5, seed)
            row = math.floor(vv); u = strokes * v.th / TAU + 0.5 * (row % 2); du = frac(u) - 0.5; dv = frac(vv)
            edge = 0.9 - 1.3 * du * du
            hgt = min(1.0, dv / edge) ** 1.6 * sstep(edge + 0.1, edge, dv)
            hgt *= sstep(0.04, 0.25, down)
            push(v, sdepth * 1.4 * hgt); v.c = mul(v.c, 0.86 + 0.2 * hgt)
        elif strokes and tex in ('strokes', 'tufts') and v.tag != 'under':
            down = 1 - v.l if v.tag == 'upper' else 1.0          # 0 у верхушки яруса, 1 у края
            phs = strokes * v.th + 0.9 * nth(v.th, v.z0, 3.0, seed + 5) + down * 1.2
            g = (0.5 + 0.5 * math.cos(phs)) ** 8
            cut = sstep(-0.25, 0.15, n3(math.cos(v.th) * 9 + seed, math.sin(v.th) * 9, v.z0 * 7 + down * 4))
            g *= cut * sstep(0.08, 0.4, down) * (1.0 if v.tag == 'upper' else 1 - v.l * 0.7)
            if tex == 'tufts': g *= 0.6
            push(v, -sdepth * g)
            v.c = mul(v.c, 1 - 0.14 * g)
        v.z += z0
    revolve(acc, P, max(N * 30, strokes * 9), fn, M)


def leaf(acc, M, L, W, T, a0=0.0, bend=0.4, cup=0.25, base=None, tip=None, closed=False, veins=0.0):
    """
    Пухлый лист вдоль +Z: ширина по X, толщина по Y; кончик заострён, края подняты, по середине мягкая жилка.
    veins > 0 — фактура: вдавленная центральная жилка, боковые прожилки ёлочкой, мелкие зубчики по краю,
    жилки чуть светлее, между ними чуть темнее.
    """
    rows, cols = (64, 44) if veins else (22, 18); cen, nb = [], []
    p = Vector((0, 0, 0))
    for i in range(rows):
        u = i / (rows - 1); a = a0 + bend * u * u
        d = Vector((0, math.sin(a), math.cos(a))); nrm = Vector((0, math.cos(a), -math.sin(a)))
        cen.append(p.copy()); nb.append(nrm); p = p + d * (L / (rows - 1))
    X = Vector((1, 0, 0))
    def ev(i, j):
        u = i / (rows - 1); ph = j / cols * TAU
        w = W * math.sin(PI * min(1.0, u ** 0.66)) ** 0.62 + W * 0.18 * (1 - u) ** 4
        if veins: w *= 1 + 0.035 * veins * (abs(math.sin(u * 26)) - 0.5) * sstep(0.1, 0.3, u)   # зубчики по краю
        t = T * math.sin(PI * min(1.0, 0.06 + u ** 0.6)) ** 0.55 + 0.002
        if closed:                                           # основание сведено в точку — без дырки
            k_ = math.sqrt(sstep(0.0, 0.14, u)); w *= k_; t *= k_
        x = w * math.cos(ph); xf = x / w if w > 1e-6 else 0.0
        z = -t * math.sin(ph)
        top = math.sin(ph) < 0
        vn = 0.0
        if veins:                                                            # фактура с обеих сторон: какая сторона «верх», зависит от установки листа
            sg = 1.0 if top else -1.0
            mid = math.exp(-(xf / 0.05) ** 2)                                   # центральная жилка — желобок
            side = (0.5 + 0.5 * math.cos(TAU * (u * 5.0 - abs(xf) * 1.1))) ** 14   # боковые прожилки ёлочкой
            side *= sstep(0.06, 0.2, abs(xf)) * sstep(0.95, 0.6, abs(xf)) * sstep(0.08, 0.25, u) * sstep(1.0, 0.85, u)
            z += sg * t * 0.15 * (1 - mid) * math.exp(-(xf / 0.3) ** 2)         # бока чуть вздуты у жилки
            fade = min(1.0, w / (0.35 * W)) * sstep(0.02, 0.14, u) * sstep(1.0, 0.88, u)   # к кончику и основанию сходит на нет
            z -= sg * veins * fade * (t * 0.12 * mid + W * (0.018 * mid + 0.045 * side))
            vn = 0.45 * mid + side
        elif top: z += t * 0.55 * math.exp(-(xf / 0.16) ** 2)
        z -= cup * xf * xf * w
        pos = cen[i] + X * x + nb[i] * z
        c = lerp(base, tip, u ** 0.9)
        if veins:
            c = mul(c, 0.9 + 0.1 * (0.5 + 0.5 * math.sin(xf * 9 + u * 7)))      # лёгкая неровность между жилками
            c = lerp(c, (c[0] * 1.45 + 0.04, c[1] * 1.32 + 0.04, c[2] * 1.1), 0.8 * min(1.0, vn))
        if not top and not veins: c = mul(c, 0.82)
        return pos, c
    acc.grid(rows, cols, ev, M)


def frame(origin, d, side_hint=Vector((0, 0, 1))):
    """Матрица: локальная +Z вдоль d, +Y — «наружу/вниз» (куда гнётся кончик), начало в origin."""
    d = d.normalized(); x = side_hint.cross(d)
    if x.length < 1e-4: x = Vector((1, 0, 0)).cross(d)
    x.normalize(); y = d.cross(x)
    M = Matrix((x, -y, d)).transposed().to_4x4(); M.translation = origin; return M


def sphere(acc, center, r, col, sz=1.0, rows=24, cols=40, dark=0.85):
    def ev(i, j):
        t = i / (rows - 1); ph = t * PI; th = j / cols * TAU
        n = Vector((math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), -math.cos(ph)))
        return center + Vector((n.x * r, n.y * r, n.z * r * sz)), lerp(mul(col, dark), col, 0.5 + 0.5 * n.z)
    acc.grid(rows, cols, ev)


# ── модели ──────────────────────────────────────────────────────────
PINE = hexc(0x1f5a33); PINE_TIP = hexc(0x2c7042)
CEDAR = hexc(0x17452f); CEDAR_TIP = hexc(0x22573c)
BARK = hexc(0x7a4a30); BARK_ORANGE = hexc(0xae5a30)


PINE_TEX = os.environ.get('CLAY_PINE_TEX', 'tufts')


def m_pine(M):
    bark_m = rough_mat('bark', scale=11.0, strength=0.85, stretch=0.08, detail=10.0, var=0.16, distance=0.04)
    needle_m = rough_mat('needles', scale=5.0, strength=0.4 if PINE_TEX == 'smooth' else 0.22, stretch=1.0, detail=2.0, var=0.06, distance=0.03)
    t = Acc()
    trunk(t, 0.17, 0.06, 2.6, BARK, roots=[(k * 1.6 + 0.3, 0.32, 0.06, 0.2) for k in range(4)], grooves=11, gdepth=0.02, gdark=0.72, cvar=0.5 if TREE_MOTTLE else 0.0)
    a = Acc()
    tiers = [(0.95, 0.72, 0.98, 7), (0.82, 0.66, 1.33, 7), (0.69, 0.6, 1.64, 6), (0.55, 0.56, 1.92, 6), (0.41, 0.52, 2.17, 5), (0.27, 0.54, 2.4, 4)]
    for i, (R, h, z, N) in enumerate(tiers):
        R, z = R * 0.9, z + 0.12 - i * 0.01                      # толстый круглый край добавляет ширины и свисает ниже
        tier(a, R, h, z, N, shade_var(lerp(PINE, PINE_TIP, i * 0.08), 0.15 + 0.7 * i / 5 + rr(-0.15, 0.15)), phase=i * 0.37, seed=i * 3.1, droop=0.2, amp=0.18,
             strokes=int(round(56 * R + 12)) if PINE_TEX != 'scales' else int(round(26 * R + 6)), sdepth=0.009, tex=PINE_TEX)
    return [t.obj('pine_trunk', bark_m), a.obj('pine_crown', needle_m)]


def pad(acc, cx, cy, z, R, T, N, col, lobe=0.12, dome=0.35, droop=0.25, tufts=False, seed=0.0, dents=0, top=None, M=None,
        round_top=False, tuft_h=None):
    """
    Подушка хвои векового кедра: толстый плоский диск, верх чуть куполом, край круглый (полукруг толщины T),
    по краю мягкие округлые выступы; tufts — край дополнительно разбит на мелкие пучки, как у сосны.
    """
    Re = R - T / 2; P = Prof()
    for k in range(25):
        x = k / 24; P.add(Re * x, -T / 2 - 0.3 * T * (1 - x * x) ** 2, 'under', x)
    for k in range(17):
        a = -PI / 2 + PI * k / 16; P.add(Re + T / 2 * math.cos(a), T / 2 * math.sin(a), 'rim', k / 16)
    for k in range(1, 41):
        x = 1 - k / 40; P.add(Re * x, T / 2 + dome * T * ((1 - x * x) ** 0.55 if round_top else (1 - x * x) ** 2), 'upper', k / 40)
    def fn(v):
        f = (0.5 + 0.5 * math.cos(N * v.th + seed)) ** 1.5
        nz = nth(v.th, 0, 1.3, seed)
        w = (v.l ** 2) if v.tag == 'under' else (1.0 if v.tag == 'rim' else (1 - v.l) ** 2)
        v.r += w * R * (lobe * f - lobe * 0.5 + 0.08 * nz)
        v.z -= w * T * droop * f
        if tufts:
            s2 = frac(N * 5 * v.th / TAU + seed * 0.37 + 0.2 * nz); t2 = (1 - abs(2 * s2 - 1)) ** 2
            w2 = 1.0 if v.tag == 'rim' else (v.l ** 6 if v.tag == 'under' else (1 - v.l) ** 6)
            v.r += w2 * R * 0.045 * (t2 - 0.5); v.z -= w2 * (tuft_h if tuft_h is not None else T * 0.3) * t2
        if dents and v.tag == 'upper':                          # крупные мягкие вмятины, как от пальцев
            x, y = v.r0 * math.cos(v.th), v.r0 * math.sin(v.th); dd = 0.0
            for k in range(dents):
                a = seed * 3.7 + k * 2.39996; rr_ = R * (0.25 + 0.45 * frac(math.sin(k * 7.3 + seed) * 91.7))
                dd += math.exp(-((x - rr_ * math.cos(a)) ** 2 + (y - rr_ * math.sin(a)) ** 2) / (0.2 * R) ** 2)
            push(v, -0.06 * R * min(1.0, dd))
        if v.tag == 'under': v.c = mul(col, 0.8)
        else: v.c = lerp(col, top, sstep(0.2, 1.0, v.l)) if top else col
        v.ox, v.oy = cx, cy; v.z += z
    revolve(acc, P, max(160, N * 5 * 8), fn, M)


def branch(acc, s, e, r0, r1, col, grooves=6, paint=None):
    """Толстая ветка от ствола: сужается к концу, конец скруглён, по коре редкие борозды; paint(v, длина) докрашивает."""
    d = e - s; L = d.length; P = Prof()
    for k in range(5): P.add(r0 * k / 4, 0, 'bottom')
    for k in range(1, 17): t = k / 16; P.add(r0 + (r1 - r0) * t, L * t, 'side', t)
    P.arc(0, L, r1, 0, PI / 2, 5, 'cap')
    def fn(v):
        g = (0.5 + 0.5 * math.cos(grooves * v.th)) ** 4 if v.tag == 'side' else 0.0
        push(v, -0.01 * g); v.c = lerp(col, mul(col, 0.75), g)
        if paint and v.tag == 'side': paint(v, L)
    revolve(acc, P, 32, fn, frame(s, d))


# пятна цвета на хвое и коре деревьев: пробовали, не понравилось — выключено (CLAY_TREE_MOTTLE=1 включает)
TREE_MOTTLE = MOTTLE = os.environ.get('CLAY_TREE_MOTTLE', '0') == '1'


def paw(acc, base, yaw, L, W, T, col, droop=0.2, up=0.0, tilt=0.0, lobes=5, seed=0.0, tufts=True, lobe_amp=0.16, tuft_n=5, tuft_amp=0.05, top=None, dents=0, lumpy=0.0, round_top=False, tuft_shape='tri', tuft_jit=0.0, tuft_drop=0.3, tuft_reach=6):
    """
    Лапа кедра: толстая вытянутая «капля» хвои, лежит горизонтально. base — где лапа начинается (конец ветки),
    yaw — куда смотрит, L — длина, W — полуширина, T — толщина. Край круглый (полукруг толщины T), по краю
    мягкие выступы-подлапки (lobes) и мелкие пучки (tufts), как у сосны. droop опускает дальний конец,
    up поднимает его (лапы, загнутые вверх), tilt наклоняет всю лапу вниз от ствола.
    """
    Re = W - T / 2; P = Prof()
    for k in range(21):
        x = k / 20; P.add(Re * x, -T / 2 - 0.25 * T * (1 - x * x) ** 2, 'under', x)
    for k in range(17):
        a = -PI / 2 + PI * k / 16; P.add(Re + T / 2 * math.cos(a), T / 2 * math.sin(a), 'rim', k / 16)
    for k in range(1, 31):
        x = 1 - k / 30; P.add(Re * x, T / 2 + min(0.45 * T, 0.45 * Re) * (1 - x * x) ** (0.7 if round_top else 2), 'upper', k / 30)
    sx = L / (2 * W)
    def fn(v):
        nz = nth(v.th, 0, 1.4, seed)
        w = (v.l ** 2) if v.tag == 'under' else (1.0 if v.tag == 'rim' else (1 - v.l) ** 2)
        f = (0.5 + 0.5 * math.cos(lobes * v.th + seed)) ** 1.5
        v.r += w * W * (lobe_amp * f - lobe_amp / 2 + 0.07 * nz)
        v.z -= w * T * 0.12 * f
        if tufts:
            uu = lobes * tuft_n * v.th / TAU + seed * 0.37 + 0.2 * nz
            if tuft_shape == 'finger':                                          # пальчики, каждый со своим характером
                uu += 0.12 * math.sin(lobes * tuft_n * v.th / TAU * 1.7 + seed * 3.1)
            s2 = frac(uu)
            if tuft_shape == 'round': t2 = math.sin(PI * s2) ** 0.7               # округлые пальчики
            elif tuft_shape == 'finger':
                fi = math.floor(uu)
                hh = lambda k_: frac(math.sin(fi * 12.9898 + k_ * 78.233 + seed * 3.7) * 43758.5)
                skew = 0.65 + 0.7 * hh(1)                                       # кончик клонится влево/вправо
                sk = s2 ** skew if skew < 1 else 1 - (1 - s2) ** (1 / skew)
                t2 = math.sin(PI * sk) ** (0.45 + 0.6 * hh(2))                  # круглее или острее
                if hh(3) < 0.2: t2 *= 1 - 0.55 * math.exp(-((sk - 0.5) / 0.09) ** 2)   # изредка раздвоен
                t2 *= 0.4 + 1.05 * hh(4)                                        # длина
                fdrop = -0.5 + 1.9 * hh(5)                                      # одни свисают, другие приподняты
            else: t2 = (1 - abs(2 * s2 - 1)) ** 2                               # острые зубчики
            if tuft_jit and tuft_shape != 'finger':                             # разная длина пучков
                hj = frac(math.sin(math.floor(uu) * 12.9898 + seed) * 43758.5)
                t2 *= 1 - tuft_jit + tuft_jit * 2 * hj
            w2 = 1.0 if v.tag == 'rim' else (v.l ** tuft_reach if v.tag == 'under' else (1 - v.l) ** tuft_reach)
            v.r += w2 * W * tuft_amp * (t2 - 0.5)
            v.z -= w2 * T * tuft_drop * t2 * (fdrop if tuft_shape == 'finger' else 1.0)
        cx = v.r * math.cos(v.th)
        taper = 0.62 + 0.38 * sstep(-1.0, 0.4, cx / W)          # у ствола уже, к концу шире
        x = cx * sx + L / 2; v.ox = x - cx
        v.oy = v.r * math.sin(v.th) * (taper - 1)
        u = max(0.0, x / L)
        v.z += -droop * L * u * u + up * L * u ** 2.2
        if v.tag == 'upper' and (dents or lumpy):
            lx, ly = v.r0 * math.cos(v.th) / Re, v.r0 * math.sin(v.th) / Re      # −1..1 по лапе до растяжения
            d = 0.0
            for k in range(dents):                                 # мягкие вмятины от пальцев
                cx_ = 0.6 * math.cos(seed * 2.3 + k * 2.39996) * (0.3 + 0.6 * frac(k * 0.618 + seed))
                cy_ = 0.6 * math.sin(seed * 2.3 + k * 2.39996) * (0.3 + 0.6 * frac(k * 0.618 + seed))
                d += math.exp(-((lx - cx_) ** 2 + (ly - cy_) ** 2) / 0.09)
            g = lumpy * n3(lx * 1.6 + seed, ly * 1.6 * sx, seed * 0.7)
            push(v, T * (-0.35 * min(1.0, d) + g) * (1 - v.l) ** 0.3)
        if v.tag == 'under': v.c = mul(col, 0.8)
        else:
            v.c = lerp(col, top, 0.55 + 0.15 * nz) if top else col
            edge = 1.0 if v.tag == 'rim' else sstep(0.5, 0.0, v.l)
            v.c = lerp(mul(v.c, 0.9), (v.c[0] * 1.22, v.c[1] * 1.18, v.c[2] * 1.04), 0.2 + 0.5 * edge)
            if tufts: v.c = lerp(v.c, (v.c[0] * 1.25, v.c[1] * 1.18, v.c[2]), 0.55 * t2 * w2)
            if MOTTLE: v.c = mottle(v.c, nth(v.th, 0, 1.5, seed + 2), nth(v.th, 0.5, 1.8, seed + 9), 0.85, 0.6)
    M = Matrix.Translation(base) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(tilt, 4, 'Y')
    revolve(acc, P, (420 if tuft_shape == 'finger' else 200) if tufts else 120, fn, M)


CEDAR_VAR = os.environ.get('CLAY_CEDAR_VAR', 'AB1')
# варианты кедра «лапы вразнобой»:
#   A — высокий ствол, длинные горизонтальные лапы по одной, верхушка маленьким конусом;
#   B — лапы-облака: короче и толще, по две друг на друге, крона гуще;
#   C — лапы с поднятыми концами, ствол разделяется на три вершины (как старый сибирский кедр);
#   D — приземистый вековой: очень толстый ствол, длинные тяжёлые лапы, плоская верхушка.
CEDAR_VARS = {
    'A': dict(H=3.5, R0=0.2, R1=0.07, n=10, z0=1.3, z1=3.05, L0=1.5, L1=0.6, W=0.3, T=0.15, droop=0.07, up=0.0, tilt=0.03, layers=1, top='cone', leaders=0),
    'B': dict(H=3.3, R0=0.21, R1=0.08, n=12, z0=1.1, z1=2.95, L0=1.2, L1=0.5, W=0.32, T=0.2, droop=0.06, up=0.0, tilt=0.02, layers=2, top='cone', leaders=0),
    'C': dict(H=2.5, R0=0.24, R1=0.11, n=9, z0=1.2, z1=2.35, L0=1.3, L1=0.75, W=0.28, T=0.16, droop=0.0, up=0.16, tilt=-0.02, layers=1, top='leaders', leaders=3),
    'D': dict(H=2.6, R0=0.3, R1=0.13, n=9, z0=1.0, z1=2.15, L0=1.65, L1=1.1, W=0.34, T=0.19, droop=0.1, up=0.0, tilt=0.02, layers=1, top='flat', leaders=0),
    # середина между А и Б: длинные лапы чаще, второй слой не на всех, у ствола короткие лапки (fill)
    'AB1': dict(H=3.45, R0=0.2, R1=0.075, n=13, z0=1.2, z1=3.0, L0=1.42, L1=0.55, W=0.31, T=0.17, droop=0.07, up=0.0, tilt=0.03, layers=1, layer_every=3, fill=6, top='cone', leaders=0),
    'AB2': dict(H=3.4, R0=0.2, R1=0.075, n=15, z0=1.15, z1=3.0, L0=1.35, L1=0.5, W=0.32, T=0.18, droop=0.06, up=0.0, tilt=0.03, layers=1, layer_every=2, fill=9, top='cone', leaders=0),
}


def m_cedar(M):
    """Сибирский кедр: высокий ствол, лапы хвои торчат в стороны на разной высоте, силуэт рваный (варианты CEDAR_VARS)."""
    cfg = CEDAR_VARS[CEDAR_VAR]
    bark_m = rough_mat('bark', scale=10.0, strength=0.9, stretch=0.08, detail=10.0, var=0.16, distance=0.045)
    needle_m = rough_mat('needles', scale=5.0, strength=0.22, stretch=1.0, detail=2.0, var=0.06, distance=0.03)
    bark_c = hexc(0x6a4634)
    BARKS = {   # варианты коры кедра, CLAY_CEDAR_BARK
        'pine':   dict(col=hexc(0x6a4634), style='grooves', grooves=9, gdepth=0.03, gdark=0.68),
        'plates': dict(col=hexc(0x6d5e54), style='plates', grooves=9, gdepth=0.03, gdark=0.55, crack=hexc(0x34261f), plate_h=0.24),
        'twist':  dict(col=hexc(0x6f655d), style='twist', grooves=8, gdepth=0.035, gdark=0.6, crack=hexc(0x3d3029), twist=0.18),
        'deep':   dict(col=hexc(0x544a43), style='deep', grooves=7, gdepth=0.04, gdark=0.5, crack=hexc(0x80604d)),
    }
    bk = BARKS[os.environ.get('CLAY_CEDAR_BARK', 'deep')]
    bark_c = bk['col']
    col, top = hexc(0x23553a), hexc(0x30684a)
    EDGE = {   # край лап (CLAY_CEDAR_EDGE): tri — частая гребёнка (как было), soft — крупные мягкие лопасти без пучков,
               # fingers — редкие округлые пальчики разной длины, pine — пучки как у сосны, реже и мягче
        'tri': dict(), 'soft': dict(tufts=False, lobe_amp=0.3),
        'fingers': dict(tuft_n=3, tuft_amp=0.1, tuft_shape='round', tuft_jit=0.45, tuft_drop=0.35, tuft_reach=16),
        'pine': dict(tuft_n=4, tuft_amp=0.06, tuft_shape='round', tuft_jit=0.3, tuft_drop=0.25, tuft_reach=16),
        'fingers2': dict(tuft_n=3, tuft_amp=0.14, tuft_shape='finger', tuft_drop=0.4, tuft_reach=16),
    }[os.environ.get('CLAY_CEDAR_EDGE', 'fingers2')]
    bend = lambda z: (0.08 * math.sin(z * 0.9), 0.04 * math.sin(z * 1.7 + 0.5))
    t, a = Acc(), Acc()
    H = cfg['H']
    trunk(t, cfg['R0'], cfg['R1'], H, bark_c, roots=[(k * TAU / 5 + 0.4 + rr(-0.2, 0.2), 0.3, rr(0.1, 0.15), 0.3) for k in range(5)],
          grooves=bk['grooves'], gdepth=bk['gdepth'], gdark=bk['gdark'], bend=bend, style=bk['style'],
          crack=bk.get('crack'), plate_h=bk.get('plate_h', 0.22), twist=bk.get('twist', 0.0), cols=160, cvar=0.5 if TREE_MOTTLE else 0.0)
    def rad(z): return cfg['R1'] + (cfg['R0'] - cfg['R1']) * max(0.0, 1 - z / H) ** 1.3
    n = cfg['n']; ga = 2.39996
    for i in range(n):
        q = i / max(1, n - 1)
        z = cfg['z0'] + (cfg['z1'] - cfg['z0']) * q + rr(-0.06, 0.06)
        yaw = i * ga + rr(-0.35, 0.35)
        L = (cfg['L0'] + (cfg['L1'] - cfg['L0']) * q) * rr(0.8, 1.15)
        bx, by = bend(z); d = Vector((math.cos(yaw), math.sin(yaw), 0))
        base = Vector((bx, by, z)) + d * (rad(z) * 0.6)
        c = shade_var(lerp(col, top, q * 0.8), 0.2 + 0.6 * q + rr(-0.2, 0.2))
        paw(a, base, yaw, L, cfg['W'] * rr(0.9, 1.1), cfg['T'], c, droop=cfg['droop'], up=cfg['up'], tilt=cfg['tilt'], lobes=int(4 + L * 3), seed=i * 1.7, **EDGE)
        every = cfg.get('layer_every', 0)
        if cfg['layers'] > 1 or (every and i % every == 1):
            paw(a, base + d * (L * 0.12) + Vector((0, 0, cfg['T'] * 0.85)), yaw + rr(-0.25, 0.25), L * 0.68, cfg['W'] * 0.8, cfg['T'] * 0.9,
                lerp(c, top, 0.4), droop=cfg['droop'], up=cfg['up'], tilt=cfg['tilt'], lobes=4, seed=i * 2.3 + 1)
        sx, sy = bend(z - 0.25)
        branch(t, Vector((sx, sy, z - 0.25)), base + d * (L * 0.3) - Vector((0, 0, cfg['T'] * 0.3)), 0.075, 0.045, bark_c)
    for j in range(cfg.get('fill', 0)):                          # короткие лапки у ствола, закрывают просветы
        q = (j + 0.5) / cfg['fill']
        z = cfg['z0'] + 0.15 + (cfg['z1'] - cfg['z0'] - 0.2) * q + rr(-0.05, 0.05)
        yaw = (j + 0.5) * ga + PI * 0.5 + rr(-0.3, 0.3)
        bx, by = bend(z); d = Vector((math.cos(yaw), math.sin(yaw), 0))
        paw(a, Vector((bx, by, z)) + d * (rad(z) * 0.4), yaw, rr(0.45, 0.62), cfg['W'] * 0.75, cfg['T'] * 0.9,
            lerp(col, top, q * 0.7), droop=0.05, tilt=0.04, lobes=4, seed=50 + j * 1.3, **EDGE)
    bx, by = bend(H)
    if cfg['top'] == 'cone':
        tier(a, 0.36, 0.62, H - 0.42, 5, top, droop=0.2, amp=0.18, tex='tufts', M=Matrix.Translation((bx, by, 0)))
    elif cfg['top'] == 'flat':
        for k in range(4):
            yaw = k * TAU / 4 + 0.4; d = Vector((math.cos(yaw), math.sin(yaw), 0))
            paw(a, Vector((bx, by, H - 0.05)) - d * 0.15, yaw, 1.0, 0.32, cfg['T'] * 1.1, top, droop=0.12, lobes=5, seed=20 + k)
    elif cfg['top'] == 'leaders':
        sz = H - 0.25
        for k in range(cfg['leaders']):
            yaw = k * TAU / cfg['leaders'] + 0.3; d = Vector((math.cos(yaw), math.sin(yaw), 0))
            s0 = Vector((bx, by, sz)); e = s0 + d * 0.38 + Vector((0, 0, 0.95 + 0.15 * (k % 2)))
            branch(t, s0, e, 0.11, 0.06, bark_c)
            for j in range(3):
                zz = 0.35 + j * 0.28; p0 = s0.lerp(e, zz / 1.1)
                yaw2 = yaw + (j - 1) * 1.4 + rr(-0.3, 0.3); d2 = Vector((math.cos(yaw2), math.sin(yaw2), 0))
                paw(a, p0 + d2 * 0.05, yaw2, 0.85 - j * 0.15, 0.24, cfg['T'] * 0.95, lerp(col, top, 0.6 + 0.2 * j), droop=0.03, up=0.2, lobes=4, seed=30 + k * 3 + j)
            tier(a, 0.22, 0.42, 0, 4, top, droop=0.2, amp=0.18, tex='tufts', M=Matrix.Translation(e + Vector((0, 0, -0.18))))
    return [t.obj('cedar_wood', bark_m), a.obj('cedar_crown', needle_m)]


def metablob(name, elems, mat, colfn, res=0.035):
    """
    Цельный мягкий ком из метаболов: элементы (центр, радиус, (sx, sy, sz)) плавно сливаются в одну поверхность
    без краёв и швов. Результат — обычный меш, цвет вершин из colfn(точка, нормаль).
    """
    mb = bpy.data.metaballs.new(name + '_mb'); mb.resolution = res; mb.render_resolution = res; mb.threshold = 0.6
    for co, r, size in elems:
        e = mb.elements.new(type='ELLIPSOID' if size else 'BALL'); e.co = co; e.radius = r; e.stiffness = 2.0
        if size: e.size_x, e.size_y, e.size_z = size
    ob = bpy.data.objects.new(name + '_mb', mb); bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob); me.name = name
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
    flat = []
    for v in me.vertices:
        c = colfn(v.co, v.normal); flat += [c[0], c[1], c[2], 1.0]
    ca.data.foreach_set('color', flat)
    me.shade_smooth()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o); o.data.materials.append(mat)
    return o


BIRCH_VAR = os.environ.get('CLAY_BIRCH_VAR', 'B1')
# Берёза: тонкие белые ветки, на их концах сплющенные «камешки» листвы с мягкими крупными гранями (как наш валун).
#   R1 — как первый референс: Y-развилка, 9 крупных камешков;   R2 — как второй: ветвистое дерево, много небольших камешков;
#   RM — середина: 5 веток, камешки среднего размера.


def leaf_clump(M, center, L, W, Hh, yaw, tilt, col, top, name='clump'):
    """Сплющенный камешек листвы: выпуклая оболочка случайных точек на эллипсоиде, мягкие грани (bevel + 1 сглаживание)."""
    pts = []
    for k in range(15):
        zz = rr(-1, 1); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz)); j = rr(0.86, 1.04)
        pts.append(Vector((r * math.cos(th) * L / 2 * j, r * math.sin(th) * W / 2 * j, zz * Hh / 2 * j)))
    ob = hull_rock(name, M, pts, col, top, bevel=min(L, W, Hh) * 0.14, sub=1)
    ob.location = center; ob.rotation_euler = (rr(-0.15, 0.15), tilt, yaw)
    return ob


def m_birch_ref(M, toy):
    """
    Берёза по референсу «Birch Tree — Low Poly» (Sketchfab, Alan Zimmerman), переведённая в пластилин:
    тонкий прямой ствол с одной боковой веткой-вилкой, столбик из 9 крупных сплющенных «камней» листвы,
    сдвинутых вразнобой и перекрывающих друг друга, тёмный корневой башмак. toy — игрушечнее: ствол толще,
    камни круглее и мягче, корни крупнее. CLAY_BIRCH_AUTUMN=1 — осенняя (красная) листва, как у оригинала.
    """
    bark_m = rough_mat('birchbark', scale=9.0, strength=0.3, stretch=0.35, detail=6.0, var=0.05, distance=0.02)
    leaf_m = clay_mat(); leaf_m.name = 'birchleaf'
    white, black, root = hexc(0xeeece6), hexc(0x2f2a2a), hexc(0x4e3a30)
    if os.environ.get('CLAY_BIRCH_AUTUMN') == '1': col, top = hexc(0xa8443a), hexc(0xec7f62)
    else: col, top = hexc(0x5a9438), hexc(0xa9d05c)
    t = Acc(); objs = []
    H = 3.0; R0 = 0.12 if toy else 0.095
    marks = [('line', rr(0, TAU), rr(0.45, 2.7), rr(0.05, 0.11), rr(0.008, 0.014), 1) for _ in range(30)]
    marks += [('wedge', rr(0, TAU), rr(0.5, 2.5), rr(0.06, 0.1), rr(0.02, 0.03), 1 if rnd() < 0.5 else -1) for _ in range(6)]
    def paint(v):
        z = v.z0; m = 0.0
        for kind, th, mz, w, hh, sgn in marks:
            dx = angdiff(v.th, th) * R0 * sgn; dz = z - mz
            if kind == 'wedge':
                if 0 <= dx <= w and abs(dz) <= hh * (1 - dx / w): m = 1.0
            elif abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): m = 1.0
        if m: v.c = black; push(v, -0.003)
        base = sstep(0.3, 0.16, z + 0.05 * nth(v.th, z, 2.5, 5))
        if base > 0: v.c = lerp(v.c, root, base)
    nroots = 5 if toy else 4
    trunk(t, R0, R0 * 0.75, H, white, roots=[(k * TAU / nroots + 0.4, 0.42, 0.1 if toy else 0.075, 0.3) for k in range(nroots)],
          paint=paint, cols=96)
    # боковая ветка-вилка: от середины ствола наискось вверх-вправо, потом почти вертикально
    f0 = Vector((0, 0, 1.45)); f1 = Vector((0.26, -0.02, 1.85)); f2 = Vector((0.3, -0.02, 2.3))
    rb = R0 * 0.7
    branch(t, f0, f1, rb, rb * 0.9, white, grooves=3); branch(t, f1, f2, rb * 0.9, rb * 0.75, white, grooves=3)
    # срезанный сучок на стволе
    branch(t, Vector((0, 0, 1.2)), Vector((-0.13, 0.04, 1.26)), R0 * 0.35, R0 * 0.3, white, grooves=3)
    # камни листвы: (x, y, z, длина, ширина, высота, поворот)
    S = 1.12 if toy else 1.0
    PAWS = os.environ.get('CLAY_BIRCH_PAWS', ''); pacc = Acc()
    stones = [(-0.33, 0.05, 1.72, 0.78, 0.55, 0.3, 0.2), (0.4, -0.05, 1.98, 0.88, 0.6, 0.34, -0.15),
              (-0.38, 0.12, 2.12, 0.86, 0.62, 0.34, 0.5), (0.34, 0.16, 2.36, 0.82, 0.6, 0.36, 1.2),
              (-0.28, -0.16, 2.5, 0.8, 0.6, 0.38, -0.6), (0.2, -0.12, 2.74, 0.78, 0.58, 0.4, 0.3),
              (-0.16, 0.18, 2.92, 0.72, 0.56, 0.42, 1.0), (0.1, -0.06, 3.16, 0.7, 0.56, 0.46, -0.3),
              (0.06, 0.34, 2.2, 0.62, 0.5, 0.32, 1.6)]
    for k, (x, y, z, L, W, Hh, yaw) in enumerate(stones):
        L, W, Hh = L * S * 1.3, W * S * 1.25, Hh * S * 1.6 * (1.1 if toy else 1.0)
        x, y, z = x * 1.45, y * 1.3, 1.5 + (z - 1.72) * 1.18
        pts = []
        for _ in range(16 if not toy else 13):
            zz = rr(-1, 1); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz)); j = rr(0.85, 1.04)
            pts.append(Vector((r * math.cos(th) * L / 2 * j, r * math.sin(th) * W / 2 * j, max(zz, -0.55) * Hh / 2 * j)))
        if PAWS:
            d = Vector((x, y, 0)); d = d.normalized() if d.length > 0.05 else Vector((math.cos(yaw), math.sin(yaw), 0))
            ya = math.atan2(d.y, d.x); Lp = L * 1.1; base = Vector((x, y, z - Hh * 0.15)) - d * Lp * 0.42
            cfg_amp = 0.3 / [0.7, 1.15, 0.85, 1.35, 0.95, 1.25, 1.55, 1.45, 0.8][k] ** 1.3
            cfg = {'P1': dict(lobes=int(4 + Lp * 2), lobe_amp=0.16, tufts=True, tuft_n=5, tuft_amp=0.05),
                   'P2': dict(lobes=int(5 + Lp * 3), lobe_amp=0.3, tufts=False),
                   'P3': dict(lobes=int(5 + Lp * 2.5), lobe_amp=0.26, tufts=True, tuft_n=3, tuft_amp=0.08),
                   'F1': dict(round_top=True, lobes=int(5 + Lp * 3), lobe_amp=cfg_amp, tufts=False),
                   'F2': dict(round_top=True, lobes=int(5 + Lp * 3), lobe_amp=cfg_amp, tufts=False, dents=4),
                   'F3': dict(round_top=True, lobes=int(5 + Lp * 3), lobe_amp=cfg_amp, tufts=False, lumpy=0.45)}[PAWS]
            q = (z - 1.5) / 2.0
            # разброс: нижние длиннее и площе, верхние короче, круглее и толще; каждая со своим наклоном
            TF = [0.7, 1.15, 0.85, 1.35, 0.95, 1.25, 1.55, 1.45, 0.8][k]
            LF = [1.15, 1.05, 1.1, 0.9, 1.0, 0.92, 0.8, 0.78, 0.95][k]
            WF = [0.95, 1.05, 1.1, 0.95, 1.0, 1.1, 1.05, 1.1, 0.9][k]
            Lp *= LF; base = Vector((x, y, z - Hh * 0.15)) - d * Lp * 0.42
            Wp = max(W * 0.42 * WF, 0.27 * TF * 1.5)
            paw(pacc, base, ya + rr(-0.2, 0.2), Lp, Wp, 0.27 * TF, lerp(col, top, 0.25 * q), droop=0.03 + 0.05 * rnd(), up=0.06, tilt=rr(-0.22, 0.08),
                seed=k * 1.9, top=lerp(col, top, 0.6 + 0.4 * q), **cfg)
        else:
            ob = hull_rock(f'stone{k}', leaf_m, pts, mul(col, rr(0.92, 1.05)), top, bevel=Hh * (0.3 if toy else 0.2), sub=2)
            ob.location = (x, y, z); ob.rotation_euler = (rr(-0.08, 0.08), rr(-0.12, 0.12), yaw)
            objs.append(ob)
        src = Vector((0.3, -0.02, min(z, 2.3))) if x > 0.25 and z < 2.4 else Vector((0, 0, min(z - 0.05, H - 0.1)))
        tip = Vector((x, y, z)) * 0.55 + src * 0.45
        if (tip - src).length > 0.12: branch(t, src, tip, R0 * 0.38, R0 * 0.28, white, grooves=3)
    if PAWS: objs.append(pacc.obj('birch_crown', rough_mat('needles_b', scale=5.0, strength=0.22, stretch=1.0, detail=2.0, var=0.06, distance=0.03)))
    return [t.obj('birch_wood', bark_m)] + objs


def m_birch_branchy(M, var):
    """
    Берёза по второму референсу (low poly birch trees, 3dexport): тонкие белые стволы с чёрными чёрточками,
    ветвистая крона — ветки дугой вверх-наружу и ветвятся ещё раз, на концах гроздья вытянутых «камешков»
    листвы, смотрящих вдоль ветки. Камешки — матовая глина с мягкими гранями.
      B1 — один высокий ствол с наклоном;  B2 — два ствола из одного корня;
      B3 — молодая невысокая с развилкой, крона гуще и ниже;  B4 — зимняя: те же ветки без листвы.
    """
    bark_m = rough_mat('birchbark', scale=5.0, strength=0.35, stretch=3.0, detail=6.0, var=0.06, distance=0.025)
    leaf_m = clay_mat(); leaf_m.name = 'birchleaf'
    white, black, root = hexc(0xefede6), hexc(0x2b2727), hexc(0x463d36)
    cream, ash, lent = hexc(0xe2dacb), hexc(0xc9c5be), hexc(0x8f8983)
    col, top = hexc(0x627f2c), hexc(0xa9bd52)
    t = Acc(); objs = []
    leaves = var != 'B4'
    def marks_for(R0, H):
        return [(rr(0, TAU), rr(0.3, H * 0.9), rr(0.04, 0.1), rr(0.006, 0.012)) for _ in range(int(20 * H))]
    def bark_paint(v, z, R0, mk, lents, patches, seed_):
        """Кора берёзы: неровный белый, чечевички, чёрные чёрточки и пятна, слоистые кольца."""
        nz = 0.5 + 0.5 * nth(v.th, z * 0.6, 2.2, seed_)
        v.c = lerp(lerp(white, cream, sstep(0.55, 0.85, nz)), ash, sstep(0.75, 0.95, 0.5 + 0.5 * nth(v.th, z, 4.0, seed_ + 3)) * 0.6)
        ring = (0.5 + 0.5 * math.cos(z * 55 + 3 * nth(v.th, z, 1.5, seed_ + 7))) ** 24
        push(v, 0.0025 * ring)
        for th, mz, w, hh in lents:                          # чечевички: тонкие серые горизонтальные чёрточки
            dx = angdiff(v.th, th) * R0; dz = z - mz
            if abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): v.c = lerp(v.c, lent, 0.8); push(v, -0.0015); break
        for th, mz, w, hh in mk:                             # чёрные чёрточки
            dx = angdiff(v.th, th) * R0; dz = z - mz
            if abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): v.c = black; push(v, -0.002); return
        for th, mz, w, hh in patches:                        # тёмные пятна-клинья
            dx = angdiff(v.th, th) * R0; dz = (z - mz) / hh
            e = (dx / w) ** 2 + dz * dz + 0.35 * nth(v.th, z * 3, 6.0, seed_ + 11)
            if e < 1: v.c = lerp(v.c, black, sstep(1.0, 0.7, e)); push(v, -0.003 * sstep(1.0, 0.6, e)); return
    def make_trunk(origin, R0, H, lean, seed_):
        mk = marks_for(R0, H)
        lents = [(rr(0, TAU), rr(0.25, H * 0.95), rr(0.03, 0.07), rr(0.003, 0.006)) for _ in range(int(55 * H))]
        patches = [(rr(0, TAU), rr(0.6, H * 0.85), rr(0.06, 0.1), rr(0.014, 0.026)) for _ in range(int(3 * H))]
        bend = lambda z: (origin.x + lean[0] * z + 0.05 * math.sin(z * 1.3 + seed_), origin.y + lean[1] * z + 0.03 * math.sin(z * 2.0 + seed_))
        def paint(v):
            z = v.z0
            bark_paint(v, z, R0, mk, lents, patches, seed_)
            # комель: тёмная кора с продольными трещинами, граница неровная
            base = sstep(0.5, 0.18, z + 0.12 * nth(v.th, z, 2.5, seed_ + 5) + 0.05 * math.cos(3 * v.th))
            if base > 0:
                crack = (0.5 + 0.5 * math.cos(9 * v.th + 0.6 * nth(v.th, z, 2.0, seed_))) ** 6
                v.c = lerp(v.c, lerp(root, hexc(0x2a2522), crack), base); push(v, (0.006 - 0.01 * crack) * base)
        trunk(t, R0, R0 * 0.45, H, white, roots=[(k * TAU / 4 + seed_, 0.45, R0 * 0.6, 0.14) for k in range(4)], paint=paint, bend=bend, cols=160, rows=420)
        return lambda z: Vector((*bend(z), z))
    def rot(d, ang, axis):
        return (Matrix.Rotation(ang, 3, axis) @ d).normalized()
    placed = []; la = Acc()
    DENS = os.environ.get('CLAY_BIRCH_DENS', 'dense')
    LEAF = os.environ.get('CLAY_BIRCH_LEAF', 'leaf')   # egg — гладкий камешек, leaf — пухлый лист, facet — гранёный (как было)
    def put_leaf(c, dd, L):
        """Один лист-камешек; пропускается, если налезает на уже поставленный."""
        for q in placed:
            if (q - c).length < L * (0.5 if DENS == 'dense' else 0.7): return False
        placed.append(c.copy())
        Wd = L * rr(0.55, 0.62); Hh = L * rr(0.42, 0.48); cl = mul(col, rr(0.9, 1.06))
        if LEAF == 'facet':
            pts = []
            for _ in range(14):
                zz = rr(-1, 1); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz)); j = rr(0.86, 1.03)
                pts.append(Vector((zz * L / 2 * j, r * math.cos(th) * Wd / 2 * j, r * math.sin(th) * Hh / 2 * j)))
            ob = hull_rock('leaf', leaf_m, pts, cl, top, bevel=Hh * 0.22, sub=1)
            ob.location = c; ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = dd.to_track_quat('X', 'Z')
            objs.append(ob); return True
        Mq = dd.to_track_quat('X', 'Z').to_matrix().to_4x4(); Mq.translation = c
        if LEAF == 'egg':                                   # гладкий камешек: тупой у основания, чуть заострён к кончику
            rows, cols_ = 14, 20; sd = rr(0, 9)
            def ev(i, j):
                u = PI * i / (rows - 1); v = TAU * j / cols_
                rr_ = max(0.0, math.sin(u)) ** (0.75 if u < PI / 2 else 1.3) * (1 + 0.05 * math.sin(3 * v + sd))
                p = Vector((-math.cos(u) * L / 2, rr_ * math.cos(v) * Wd / 2, rr_ * math.sin(v) * Hh / 2))
                return p, lerp(cl, top, 0.3 + 0.5 * (0.5 + 0.5 * math.sin(v)) * rr_)
            la.grid(rows, cols_, ev, Mq)
        else:                                               # пухлый лист с острым кончиком, как у куста
            Ml = Mq @ Matrix.Rotation(-PI / 2, 4, 'Y') @ Matrix.Translation((0, 0, -L / 2))
            leaf(la, Ml, L, Wd * 0.62, Hh * 0.45, a0=0.0, bend=0.15, cup=0.18, base=cl, tip=lerp(cl, top, 0.7), closed=True)
        return True
    def twig_leaves(s0, e, size):
        """Листья вдоль веточки поочерёдно влево-вправо, смотрят наружу под углом; на конце — лист вдоль веточки."""
        if not leaves: return
        d = (e - s0); Lt = d.length; d.normalize()
        side = d.cross(Vector((0, 0, 1)))
        if side.length < 1e-3: side = Vector((1, 0, 0))
        side.normalize()
        step = size * (0.55 if DENS == 'dense' else 0.8)
        n = max(1, int(Lt * 0.75 / step))
        for k in range(n):
            u = 0.3 + 0.7 * (k + 0.5) / n; sg = 1 if k % 2 else -1
            dd = (d * 0.75 + side * sg * 0.65 + Vector((0, 0, 0.25))).normalized()
            L = size * rr(0.85, 1.05)
            put_leaf(s0.lerp(e, u) + dd * L * 0.5, dd, L)
        dd = (d + Vector((0, 0, 0.2))).normalized()
        put_leaf(e + dd * size * 0.5, dd, size)
    def clump(tip, d, n, size):
        if not leaves: return
        for k in range(n):
            side = Vector((0, 0, 1)).cross(d)
            if side.length < 1e-3: side = Vector((1, 0, 0))
            dd = rot(d, rr(-0.6, 0.6), side.normalized()); dd = rot(dd, rr(-0.7, 0.7), Vector((0, 0, 1)))
            dd = (dd + Vector((0, 0, 0.35))).normalized()
            L = size * rr(0.9, 1.15); Wd = L * rr(0.55, 0.65); Hh = L * rr(0.45, 0.52)
            pts = []
            for _ in range(14):
                zz = rr(-1, 1); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz)); j = rr(0.86, 1.03)
                pts.append(Vector((zz * L / 2 * j, r * math.cos(th) * Wd / 2 * j, r * math.sin(th) * Hh / 2 * j)))
            ob = hull_rock('leaf', leaf_m, pts, mul(col, rr(0.9, 1.06)), top, bevel=Hh * 0.22, sub=1)
            ob.location = tip + dd * L * 0.45 + Vector((rr(-0.03, 0.03), rr(-0.03, 0.03), rr(-0.03, 0.03)))
            ob.rotation_mode = 'QUATERNION'; ob.rotation_quaternion = dd.to_track_quat('X', 'Z')
            objs.append(ob)
    def grow(s0, d, L, r, depth):
        """Ветка дугой: середина чуть выше прямой, к концу клонится наружу. Ветвится ещё depth раз."""
        e = s0 + d * L; m = (s0 + e) / 2 + Vector((0, 0, L * 0.12))
        bmk = [(rr(0, TAU), rr(0.1, 0.9), rr(0.025, 0.05), rr(0.006, 0.012)) for _ in range(int(6 * L) + 1)]
        def bpaint(v, Lseg, r_=r):
            u = v.z0 / max(1e-4, Lseg)
            bark_paint(v, u * Lseg * 3.0, r_, [], [], [], 2.0)
            for th, mu, w, hh in bmk:
                if abs(angdiff(v.th, th) * r_) <= w and abs(u - mu) * Lseg <= hh: v.c = black; break
            if u < 0.08: v.c = lerp(v.c, black, 0.6 * sstep(0.08, 0.0, u))   # тёмная «бровь» у основания ветки
        branch(t, s0, m, r, r * 0.8, white, grooves=3, paint=bpaint)
        branch(t, m, e, r * 0.8, max(0.008, r * 0.55), white, grooves=3, paint=lambda v, Lseg: bpaint(v, Lseg, r * 0.7))
        if depth == 0:
            twig_leaves(s0, m, 0.5); twig_leaves(m, e, 0.56)
            return
        if DENS == 'dense': twig_leaves(m, e, 0.5)
        nk = (3 if DENS == 'dense' else 2) if depth > 1 else (int(rr(3, 4.99)) if DENS == 'dense' else int(rr(2, 3.99)))
        for k in range(nk):
            u = rr(0.45, 0.95); p0 = s0.lerp(m, u * 2) if u < 0.5 else m.lerp(e, (u - 0.5) * 2)
            nd = rot(d, rr(0.45, 0.8) * (1 if k % 2 else -1), Vector((0, 0, 1)))
            nd = (nd + Vector((0, 0, rr(0.1, 0.35)))).normalized()
            grow(p0, nd, L * rr(0.5, 0.65), r * 0.6, depth - 1)
    def crown(path, H, R0, n, z0, Lmax):
        for i in range(n):
            q = i / max(1, n - 1); z = z0 + (H * 0.97 - z0) * q
            yaw = i * 2.39996 + rr(-0.3, 0.3)
            d = Vector((math.cos(yaw), math.sin(yaw), 0)); d = (d + Vector((0, 0, 0.45 + 0.6 * q))).normalized()
            grow(path(z) + d * R0 * 0.3, d, Lmax * (1 - 0.4 * q) * rr(0.85, 1.1), R0 * (0.42 - 0.12 * q), 2 if q < 0.6 else 1)
        tip = path(H * 0.97); twig_leaves(path(H * 0.8), tip + Vector((0, 0, 0.25)), 0.55)
    if var in ('B1', 'B4'):
        H, R0 = 3.3, 0.085
        path = make_trunk(Vector((0, 0, 0)), R0, H, (0.06, 0.0), 0.3)
        crown(path, H, R0, 12 if DENS == 'dense' else 8, 1.25, 1.35)
    elif var == 'B2':
        for (o, H, lean, sd) in [((-0.06, 0, 0), 3.4, (-0.08, 0.02), 0.2), ((0.07, 0.02, 0), 2.8, (0.13, -0.03), 1.7)]:
            R0 = 0.075 if H > 3 else 0.065
            path = make_trunk(Vector(o), R0, H, lean, sd)
            crown(path, H, R0, 7 if H > 3 else 6, 1.3, 1.15)
    else:   # B3
        H, R0 = 1.9, 0.07
        path = make_trunk(Vector((0, 0, 0)), R0, H, (0.03, 0.0), 0.9)
        fz = 0.55; f = path(fz)
        for k, yaw in enumerate([0.4, 3.3]):
            d = (Vector((math.cos(yaw), math.sin(yaw), 0)) * 0.35 + Vector((0, 0, 1))).normalized()
            grow(f, d, 1.0, 0.045, 2)
        crown(path, H, R0, 5, 0.9, 0.95)
    if la.v: objs.append(la.obj('birch_leaves', leaf_m))
    return [t.obj('birch_wood', bark_m)] + objs


def m_birch(M):
    var = BIRCH_VAR
    if var in ('B1', 'B2', 'B3', 'B4'): return m_birch_branchy(M, var)
    if var in ('L1', 'L2'): return m_birch_ref(M, var == 'L2')
    bark_m = rough_mat('birchbark', scale=9.0, strength=0.3, stretch=0.35, detail=6.0, var=0.05, distance=0.02)
    leaf_m = clay_mat(); leaf_m.name = 'birchleaf'
    white, black, root = hexc(0xf1ede4), hexc(0x2e2928), hexc(0x6b4a36)
    col, top = hexc(0x5f9a3a), hexc(0xa6cc58)
    t = Acc(); objs = []
    marks = []
    for _ in range(30):   # чёрные отметины: короткие клинья и чёрточки
        kind = 'wedge' if rnd() < 0.5 else 'line'
        marks.append((kind, rr(0, TAU), rr(0.3, 2.3), rr(0.07, 0.14) if kind == 'wedge' else rr(0.05, 0.1),
                      rr(0.02, 0.035) if kind == 'wedge' else rr(0.006, 0.011), 1 if rnd() < 0.5 else -1))
    bend = lambda z: (0.06 * math.sin(z * 1.1), 0.02 * math.sin(z * 2.0 + 1))
    def paint(v):
        z = v.z0; R = 0.09; m = 0.0
        for kind, th, mz, w, hh, sgn in marks:
            dx = angdiff(v.th, th) * R * sgn; dz = z - mz
            if kind == 'wedge':
                if 0 <= dx <= w and abs(dz) <= hh * (1 - dx / w): m = 1.0
            elif abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): m = 1.0
        if m: v.c = black; push(v, -0.003)
        base = sstep(0.24, 0.08, z + 0.07 * nth(v.th, z, 2.5, 5) + 0.04 * math.cos(3 * v.th))
        if base > 0: v.c = lerp(v.c, root, base); push(v, 0.008 * base)
    def twig(s0, e0, r0):
        branch(t, s0, e0, r0, max(0.012, r0 * 0.55), white, grooves=4)
    def clump(c, L, yaw, k):
        W = L * rr(0.66, 0.8); Hh = L * rr(0.5, 0.6)
        objs.append(leaf_clump(leaf_m, c, L, W, Hh, yaw, rr(-0.25, 0.25), mul(col, rr(0.92, 1.05)), top, f'clump{k}'))
    if var == 'R1':
        H = 2.35
        trunk(t, 0.095, 0.05, H, white, roots=[(k * TAU / 4 + 0.3, 0.5, 0.035, 0.15) for k in range(4)], paint=paint, bend=bend, cols=96)
        fz = 1.3; bx, by = bend(fz); f = Vector((bx, by, fz))
        side_end = Vector((0.38, 0.06, 1.95)); twig(f, side_end, 0.05)
        spots = [((0.05, 0.0, 2.55), 0.85), ((-0.35, 0.15, 2.3), 0.8), ((0.25, -0.28, 2.35), 0.75), ((-0.48, -0.12, 1.92), 0.85),
                 ((0.55, 0.18, 2.1), 0.8), ((0.62, -0.18, 1.7), 0.78), ((-0.12, 0.38, 2.0), 0.7), ((0.22, 0.32, 2.62), 0.65),
                 ((0.3, -0.02, 1.85), 0.6), ((-0.2, -0.35, 2.6), 0.6)]
        for k, (c, L) in enumerate(spots):
            c = Vector(c); src = side_end if c.x > 0.3 else Vector((*bend(min(c.z, H - 0.1)), min(c.z, H - 0.1)))
            if (c - src).length > 0.15: twig(src, c, 0.03)
            clump(c, L, math.atan2(c.y - src.y, c.x - src.x) + rr(-0.4, 0.4), k)
    else:
        many = var == 'R2'
        H = 2.6 if many else 2.45
        trunk(t, 0.09 if many else 0.1, 0.035, H, white, roots=[(k * TAU / 4 + 0.3, 0.5, 0.04, 0.18) for k in range(4)], paint=paint, bend=bend, cols=96)
        nb = 8 if many else 5; k = 0
        for i in range(nb):
            q = i / (nb - 1); z = 1.3 + (H - 1.4) * q; yaw = i * 2.39996 + rr(-0.3, 0.3)
            bx, by = bend(z); s0 = Vector((bx, by, z)); d = Vector((math.cos(yaw), math.sin(yaw), 0))
            Lb = (0.85 - 0.35 * q) * (1.0 if many else 1.05)
            e0 = s0 + d * Lb * 0.85 + Vector((0, 0, Lb * rr(0.45, 0.65)))
            twig(s0, e0, 0.04 - 0.015 * q)
            size = 0.42 if many else 0.6
            clump(e0 + d * size * 0.25, size * rr(0.9, 1.1), yaw, k); k += 1
            nside = 5 if many else 2
            for j in range(nside):
                u = rr(0.35, 0.8); p0 = s0.lerp(e0, u); side = Vector((-d.y, d.x, 0)) * (1 if j % 2 else -1)
                p1 = p0 + side * rr(0.12, 0.22) + Vector((0, 0, rr(0.08, 0.2)))
                twig(p0, p1, 0.018)
                clump(p1 + side * size * 0.2, size * rr(0.75, 0.95), yaw + (0.8 if j % 2 else -0.8), k); k += 1
        bx, by = bend(H); top_p = Vector((bx, by, H + 0.1))
        clump(top_p, 0.5 if many else 0.7, 0.3, k)
    return [t.obj('birch_wood', bark_m)] + objs


def bush_leaves(a, rings, base, tip):
    for n, a0, bend, L, W, rad, z, ph in rings:
        for k in range(n):
            th = k / n * TAU + ph + rr(-0.12, 0.12)
            out = Vector((math.cos(th), math.sin(th), 0))
            o = Vector((math.cos(th) * rad, math.sin(th) * rad, z))
            d = (Vector((0, 0, 1)) * math.cos(a0) + out * math.sin(a0))
            Ml = frame(o, d, Vector((0, 0, 1)).cross(out) if a0 > 0.01 else Vector((1, 0, 0)))
            leaf(a, Ml, L * rr(0.9, 1.1), W * rr(0.9, 1.08), W * 0.38, a0=0.0, bend=bend * rr(0.85, 1.15), cup=0.22, base=base, tip=tip)


BUSH_N = int(os.environ.get('CLAY_BUSH_N', '55'))
LEAF_VEINS = float(os.environ.get('CLAY_LEAF_VEINS', '1.3'))   # фактура листьев куста: 0 — гладкие


def leaf_dome(a, center, R, H, n, base, tip, seed=0.0, zmin=-0.25, lie=0.25, keep=None):
    """
    Купол из пухлых листьев (как у берёзы): листья лежат на куполе внахлёст, как черепица, — основание выше,
    кончик смотрит вниз по склону, плоская сторона наружу; lie — насколько кончик отходит от купола.
    Листья по спирали Фибоначчи; размер подобран под их число, чтобы купол был закрыт.
    """
    area = TAU * R * R
    L = math.sqrt(1.5 * area / (n * 0.33))
    ga = PI * (3 - math.sqrt(5))
    for k in range(n):
        zz = 1 - (1 - zmin) * (k + 0.5) / n
        th = ga * k + seed
        if keep and not keep(k, zz): rnd(); rnd(); rnd(); rnd(); continue
        if zz >= 0:
            rad = math.sqrt(max(0.0, 1 - zz * zz))
            u = Vector((rad * math.cos(th), rad * math.sin(th), zz))
            p = center + Vector((u.x * R, u.y * R, u.z * H))
            nrm = Vector((u.x / R, u.y / R, u.z / H)).normalized()
        else:                                                # ниже «экватора» бока почти отвесные до самой земли
            f = -zz / max(1e-3, -zmin)
            p = center + Vector((math.cos(th) * R * (1 - 0.06 * f), math.sin(th) * R * (1 - 0.06 * f), -f * center.z * 0.85))
            nrm = Vector((math.cos(th), math.sin(th), -0.1)).normalized()
        down = -(Vector((0, 0, 1)) - nrm * nrm.z)
        if down.length < 1e-3: down = Vector((math.cos(th), math.sin(th), 0))
        down.normalize()
        d = (down * (1 - lie) + nrm * lie).normalized()
        Lk = L * rr(0.88, 1.1)
        Ml = frame(p - d * Lk * 0.45, d, nrm) @ Matrix.Rotation(rr(-0.3, 0.3), 4, 'Z')
        q = 0.5 + 0.5 * zz
        sh = rr(0.9, 1.08)
        b0 = mul(lerp(base, tip, 0.15 * q), sh * 0.85); t0 = mul(lerp(base, tip, 0.55 + 0.45 * q), sh)
        pick = rnd()
        if pick < 0.25: t0 = (t0[0] * 1.7 + 0.03, t0[1] * 1.2, t0[2] * 0.55)          # желтоватые листья
        elif pick < 0.45: b0, t0 = mul(b0, 0.7), (t0[0] * 0.6, t0[1] * 0.78, t0[2] * 1.0)   # тёмные, холоднее
        b0 = mottle(b0, n3(p.x * 3, p.y * 3, p.z * 3), n3(p.x * 3 + 7, p.y * 3, p.z * 3), 0.6, 0.5)
        leaf(a, Ml, Lk, Lk * 0.36, Lk * 0.1, a0=0.0, bend=-0.25, cup=-0.15, base=b0, tip=t0, closed=True, veins=LEAF_VEINS)


def m_bush(M):
    """Куст: купол из пухлых листьев того же вида, что у берёзы (CLAY_BUSH_N — число листьев)."""
    a = Acc()
    base, tip, core = hexc(0x2d6a26), hexc(0x95cc4c), hexc(0x24521d)
    sphere(a, Vector((0, 0, 0.34)), 0.34, core, sz=0.95)
    leaf_dome(a, Vector((0, 0, 0.36)), 0.6, 0.52, BUSH_N, base, tip, zmin=-0.62)
    m = clay_mat(); m.name = 'bushleaf'
    return [a.obj('bush', m)]


PICKED_VAR = os.environ.get('CLAY_PICKED_VAR', 'C')
# обобранный куст (в игре 0.6 высоты целого), тот же купол листьев:
#   A — срезанная макушка: нижние ряды листьев, в середине срезанные стебли со светлым срезом;
#   B — ощипанный: листья местами по всему кусту, между ними голые веточки;
#   C — голые веточки: «бублик» из нижних листьев, вверх торчит пучок голых веточек.


def picked_twigs(base, tip, twig_c, cut_c, cut_ring):
    """
    Обобранный куст «голые веточки»: в середине бугорок земли с прошлогодней листвой и молодыми ростками
    (куст отрастёт), из него пучком растут изогнутые голые прутики с развилками, часть обломана со светлым срезом;
    вокруг два ряда оставшихся нижних листьев, раскинутых по земле, кончики подсохшие.
    """
    a = Acc(); t = Acc()
    soil, soil2, litter = hexc(0x5b4532), hexc(0x463424), hexc(0x9a7a3c)
    sprout, sprout2 = hexc(0xa6d65a), hexc(0x7fbf45)
    dry = hexc(0xc8b25a)
    # бугорок земли с неровным краем
    P = Prof()
    for k in range(25):
        x = k / 24; P.add(0.34 * x, 0.11 * (1 - x * x) ** 1.4, 'top', x)
    def fs(v):
        bump = 0.012 * nth(v.th, v.l, 3.0, 4) + 0.006 * nth(v.th, v.l * 3, 7.0, 9)
        v.z += bump * (1 - v.l * 0.5); v.r *= 1 + 0.08 * nth(v.th, 0, 2.0, 2) * v.l
        v.c = lerp(soil, soil2, 0.5 + 0.5 * nth(v.th, v.l, 4.0, 6))
    revolve(a, P, 96, fs)
    # прошлогодние листики на бугорке
    for k in range(7):
        th = k * 2.39996 + 0.4; r = rr(0.12, 0.27)
        o = Vector((math.cos(th) * r, math.sin(th) * r, 0.11 * (1 - (r / 0.34) ** 2) ** 1.4 + 0.006))
        Ml = frame(o, Vector((math.cos(th + rr(-1, 1)), math.sin(th + rr(-1, 1)), 0.05)), Vector((0, 0, 1)))
        leaf(a, Ml, rr(0.1, 0.14), 0.035, 0.008, bend=0.0, cup=0.25, base=lerp(litter, soil, 0.3), tip=litter, closed=True)
    # прутики: из общего основания, изогнутые, с развилками; часть обломана
    for k in range(11):
        th = k * 2.39996 + rr(-0.2, 0.2); r0 = rr(0.0, 0.06)
        p0 = Vector((math.cos(th) * r0, math.sin(th) * r0, 0.08))
        out = Vector((math.cos(th), math.sin(th), 0)); lean = rr(0.25, 0.65)
        L = rr(0.4, 0.62); segs = 3; pts = [p0]; d = (out * lean + Vector((0, 0, 1))).normalized()
        for j in range(segs):
            d = (d + out * rr(0.08, 0.2) + Vector((rr(-0.12, 0.12), rr(-0.12, 0.12), 0))).normalized()
            pts.append(pts[-1] + d * L / segs)
        r = 0.032
        for j in range(segs):
            r1 = r * 0.72
            branch(t, pts[j], pts[j + 1], r, r1, lerp(twig_c, hexc(0x8a6a44), j / segs), grooves=3); r = r1
            if j == 1 and rnd() < 0.7:                            # развилка
                sd = (d + Vector((-out.y, out.x, 0)) * (1 if rnd() < 0.5 else -1) * 0.9 + Vector((0, 0, 0.3))).normalized()
                q = pts[j + 1] + sd * L * rr(0.22, 0.32)
                branch(t, pts[j + 1], q, r * 0.8, r * 0.45, hexc(0x7d6040), grooves=3)
        if rnd() < 0.35:                                          # обломан: светлый срез на конце
            P2 = Prof(); rc = r
            for q_ in range(5): x = q_ / 4; P2.add(rc * x, 0.004 * (1 - x * x), 'cut', x)
            def fc(v): v.c = lerp(cut_c, cut_ring, 0.7 * (0.5 + 0.5 * math.cos(v.l * 10)))
            revolve(t, P2, 16, fc, frame(pts[-1], (pts[-1] - pts[-2]).normalized()))
        elif rnd() < 0.6:                                         # почка на кончике
            sphere(t, pts[-1], r * 1.5, hexc(0x8f5d3a), sz=1.4, rows=8, cols=12)
    # молодые ростки между прутиками — куст отрастёт
    for k in range(6):
        th = k / 6 * TAU + 0.5; r = rr(0.06, 0.18)
        o = Vector((math.cos(th) * r, math.sin(th) * r, 0.1 * (1 - (r / 0.34) ** 2) ** 1.4))
        for sgn in (-1, 1):
            d = Vector((math.cos(th + sgn * 0.7) * 0.6, math.sin(th + sgn * 0.7) * 0.6, 1)).normalized()
            leaf(a, frame(o, d), rr(0.09, 0.13), 0.035, 0.012, bend=0.5, cup=0.2, base=sprout2, tip=sprout, closed=True)
    # оставшиеся нижние листья: без рядов и симметрии — углы и радиусы вразнобой, местами пропуски и кучки,
    # каждый лист повёрнут по-своему; часть лежит плашмя, часть приподнята, часть закручена кончиком вверх или вниз
    placed = []
    tries = 0
    while len(placed) < 40 and tries < 600:
        tries += 1
        th = rr(0, TAU)
        gap = 0.5 + 0.5 * math.sin(th * 2 + 1.3) * math.sin(th * 3 + 0.4)       # редкие и густые сектора
        if rnd() > 0.35 + 0.65 * gap: continue
        rad = rr(0.12, 0.36); z = 0.11 * max(0.0, 1 - (rad / 0.34) ** 2) ** 1.4 + 0.02
        o = Vector((math.cos(th) * rad, math.sin(th) * rad, z))
        if any((o - q).length < 0.06 for q in placed): continue
        placed.append(o)
        yaw = th + rr(-0.6, 0.6)                                                # не строго от центра
        kind = rnd()
        if kind < 0.45: lift, bend = rr(-0.15, 0.05), rr(0.15, 0.4)               # плашмя, кончик к земле
        elif kind < 0.7: lift, bend = rr(0.25, 0.6), rr(0.0, 0.25)                # приподнят
        elif kind < 0.88: lift, bend = rr(0.0, 0.25), rr(-1.1, -0.6)              # закручен кончиком вверх
        else: lift, bend = rr(0.35, 0.7), rr(0.6, 1.0)                           # поднят и свисает дугой
        d = Vector((math.cos(yaw), math.sin(yaw), lift)).normalized()
        Lk = rr(0.36, 0.6) * (1.0 if rad > 0.22 else 0.85); sh = rr(0.86, 1.1)
        dryk = rr(0.0, 0.7) if rad > 0.25 else rr(0.0, 0.3)
        b0 = mul(lerp(base, tip, rr(0.1, 0.35)), sh * 0.85); t0 = lerp(mul(lerp(base, tip, 0.7), sh), dry, dryk)
        Ml = frame(o, d, Vector((0, 0, 1))) @ Matrix.Rotation(rr(-0.5, 0.5), 4, 'Z')
        leaf(a, Ml, Lk, Lk * rr(0.32, 0.4), Lk * 0.1, a0=0.0, bend=bend, cup=rr(-0.25, 0.1), base=b0, tip=t0, closed=True, veins=LEAF_VEINS)
    # опавшие листья подальше
    for k in range(4):
        th = k * 1.7 + rr(-0.4, 0.4); o = Vector((math.cos(th) * rr(0.8, 0.95), math.sin(th) * rr(0.8, 0.95), 0.012))
        Ml = frame(o, Vector((math.cos(th + 1.2), math.sin(th + 1.2), 0.0)), Vector((0, 0, 1)))
        leaf(a, Ml, rr(0.2, 0.27), 0.08, 0.025, bend=0.05, cup=0.15, base=lerp(base, dry, 0.3), tip=dry, closed=True)
    m = clay_mat(); m.name = 'bushleaf'; bark = clay_mat(); bark.name = 'twig'
    return [a.obj('bush_picked', m), t.obj('bush_twigs', bark)]


def m_bush_picked(M):
    a = Acc(); t = Acc()
    base, tip, core = hexc(0x2d6a26), hexc(0x95cc4c), hexc(0x24521d)
    twig_c, cut_c, cut_ring = hexc(0x6f5a3a), hexc(0xe3d7a6), hexc(0xb59f6a)
    var = PICKED_VAR
    # низкий плоский купол: оставшиеся листья лежат почти горизонтально; середину закрывает розетка тёмных листьев
    center = Vector((0, 0, 0.12)); R, H = 0.6, 0.36
    if var == 'C':
        return picked_twigs(base, tip, twig_c, cut_c, cut_ring)
    if var == 'A': keep = lambda k, zz: zz < 0.45
    elif var == 'B': keep = lambda k, zz: zz < 0.25 or frac(math.sin(k * 7.13) * 91.3) < 0.4
    else: keep = lambda k, zz: zz < 0.3
    leaf_dome(a, center, R, H, BUSH_N, base, tip, zmin=0.0, lie=0.15, keep=keep)
    leaf_dome(a, Vector((0, 0, 0.1)), 0.3, 0.2, 10, mul(base, 0.75), mul(tip, 0.75), seed=1.3, zmin=0.0, lie=0.1)
    bark = clay_mat(); bark.name = 'twig'
    def cut_stem(o, d, r, h):
        Ms = frame(o, d); P = Prof()
        for q in range(4): P.add(r * q / 3, 0, 'bottom')
        for q in range(1, 9): P.add(r * (1 - 0.15 * q / 8), h * q / 8, 'side', q / 8)
        P.arc(r * 0.85 - 0.008, h, 0.008, 0, PI / 2, 4, 'rim')
        for q in range(1, 5): P.add((r * 0.85 - 0.008) * (1 - q / 4), h + 0.008, 'top', q / 4)
        def fn(v):
            if v.tag == 'top': v.c = lerp(cut_c, cut_ring, 0.6 * (0.5 + 0.5 * math.cos(v.l * 9)))
            elif v.tag == 'rim': v.c = cut_ring
            else: v.c = lerp(twig_c, hexc(0x5d7a34), 0.4 + 0.3 * v.l)
        revolve(t, P, 20, fn, Ms)
    if var == 'A':
        for k in range(9):
            th = k / 9 * TAU + rr(-0.25, 0.25); r0 = rr(0.04, 0.24)
            o = Vector((math.cos(th) * r0, math.sin(th) * r0, 0.12))
            d = Vector((math.cos(th) * r0 * 1.2, math.sin(th) * r0 * 1.2, 1)).normalized()
            cut_stem(o + Vector((0, 0, 0.08)), d, rr(0.034, 0.046), rr(0.24, 0.36))
    else:
        n = 9 if var == 'B' else 13
        for k in range(n):
            th = k * 2.39996 + rr(-0.2, 0.2); r0 = rr(0.02, 0.15)
            s0 = Vector((math.cos(th) * r0, math.sin(th) * r0, 0.08))
            d = Vector((math.cos(th) * 0.55, math.sin(th) * 0.55, 1)).normalized()
            L = rr(0.35, 0.55) if var == 'C' else rr(0.3, 0.45)
            m = s0 + d * L * 0.55; e = s0 + d * L + Vector((rr(-0.05, 0.05), rr(-0.05, 0.05), 0.02))
            branch(t, s0, m, 0.03, 0.022, twig_c, grooves=3); branch(t, m, e, 0.022, 0.012, twig_c, grooves=3)
            if rnd() < 0.6:                                      # боковой прутик
                side = (d + Vector((math.cos(th + 1.4), math.sin(th + 1.4), 0.3))).normalized()
                branch(t, m, m + side * L * 0.35, 0.015, 0.008, twig_c, grooves=3)
    for k in range(3):                                            # опавшие листья на земле
        th = k * 2.1 + rr(-0.4, 0.4); o = Vector((math.cos(th) * 0.78, math.sin(th) * 0.78, 0.015))
        Ml = frame(o, Vector((math.cos(th + 1.2), math.sin(th + 1.2), 0.0)), Vector((0, 0, 1)))
        leaf(a, Ml, 0.26, 0.09, 0.03, bend=0.05, cup=0.1, base=mul(base, 1.1), tip=lerp(tip, hexc(0xc9b85a), 0.4), closed=True)
    m = clay_mat(); m.name = 'bushleaf'
    return [a.obj('bush_picked', m), t.obj('bush_twigs', bark)]


def hull_rock(name, M, pts, col, top, bevel=0.1, sub=2):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    junk = list({g for g in res['geom_interior'] + res['geom_unused'] if isinstance(g, bmesh.types.BMVert)})
    if junk: bmesh.ops.delete(bm, geom=junk, context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(4), verts=bm.verts[:], edges=bm.edges[:])
    bm.to_mesh(me); bm.free()
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT')
    zs = [v.co.z for v in me.vertices]; z0, z1 = min(zs), max(zs)
    flat = []
    for v in me.vertices:
        t = (v.co.z - z0) / (z1 - z0 + 1e-6); c = lerp(col, top, t ** 1.5)
        flat += [c[0], c[1], c[2], 1]
    ca.data.foreach_set('color', flat)
    me.shade_smooth()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob); ob.data.materials.append(M)
    bv = ob.modifiers.new('bevel', 'BEVEL'); bv.width = bevel; bv.segments = 4; bv.limit_method = 'ANGLE'; bv.angle_limit = math.radians(25)
    sb = ob.modifiers.new('sub', 'SUBSURF'); sb.levels = sub; sb.render_levels = sub
    return ob


def rock_points(sx, sy, sz, n, flat=0.0):
    pts = []
    for k in range(n):
        zz = rr(-0.2, 1.0); th = rr(0, TAU); r = math.sqrt(max(0.0, 1 - zz * zz))
        pts.append(Vector((r * math.cos(th) * sx * rr(0.85, 1.05), r * math.sin(th) * sy * rr(0.85, 1.05), max(flat, zz) * sz * rr(0.9, 1.05))))
    for k in range(7):
        th = k / 7 * TAU + rr(-0.2, 0.2); pts.append(Vector((math.cos(th) * sx * 0.88, math.sin(th) * sy * 0.88, 0.0)))
    return pts


def m_rock(M):
    col, top = hexc(0x66738a), hexc(0x8e9bb0)
    obs = [hull_rock('rock', M, rock_points(0.75, 0.62, 0.9, 16), col, top, 0.12)]
    for (x, y, s) in [(0.85, -0.45, 0.24), (-0.7, -0.5, 0.17)]:
        o = hull_rock('pebble', M, rock_points(s * 1.2, s, s, 10), col, top, 0.05); o.location = (x, y, 0); obs.append(o)
    return obs


def m_stump(M):
    a = Acc()
    R, H, b = 0.5, 0.46, 0.06
    bark, bark_dark = hexc(0x8a5636), hexc(0x6e4129)
    wood, ring, rimc = hexc(0xf1dfb2), hexc(0xd8bd85), hexc(0xc98d55)
    roots = [(0.3 + k * TAU / 5 + rr(-0.2, 0.2), rr(0.3, 0.38), rr(0.12, 0.16), rr(0.26, 0.34)) for k in range(5)]
    F = 0.06
    def rAt(z): return R * (0.94 + 0.06 * max(0.0, 1 - z / H) ** 2)
    def foot(z): return math.sqrt(max(0.0, 1 - ((F - z) / F) ** 2)) if z < F else 1.0
    def rootsAt(th, z):
        s = 0.0
        for a0, w, A, h in roots: s += A * math.exp(-(angdiff(th, a0) / w) ** 2) * max(0.0, 1 - z / h) ** 2
        return s
    Rt = rAt(H)
    P = Prof()
    for k in range(9): P.add((rAt(0) - F) * k / 8, 0, 'bottom', k / 8)
    for k in range(1, 61):
        z = (k / 60) ** 1.3 * (H - b); P.add(rAt(z) - F + F * foot(z), z, 'side', z / H)
    P.arc(Rt - b, H - b, b, 0, PI / 2, 10, 'rim')
    for k in range(1, 61):
        t = k / 60; P.add((Rt - b) * (1 - t), H, 'top', 1 - t)
    rings = [0.16, 0.34, 0.52, 0.7]
    def fn(v):
        z = v.z0
        if v.tag == 'bottom':
            v.r *= (rAt(0) - F + rootsAt(v.th, 0)) / (rAt(0) - F); v.c = bark_dark; return
        if v.tag in ('side', 'rim'):
            zz = z if v.tag == 'side' else H
            if v.tag == 'side': v.r += rootsAt(v.th, zz) * (0.7 + 0.3 * foot(zz))
            thw = v.th + 0.2 * nth(v.th, zz * 0.5, 1.3, 7)
            g = (0.5 + 0.5 * math.cos(13 * thw)) ** 5
            k = 1.0 if v.tag == 'side' else 1 - v.l
            push(v, -0.022 * g * k)
            v.c = lerp(bark, bark_dark, g * k)
            if v.tag == 'rim': v.c = lerp(v.c, rimc, sstep(0.55, 1.0, v.l))
            return
        rf = v.l * (Rt - b) / Rt
        rw = rf + 0.012 * nth(v.th, 0, 1.5, 2)
        gsum = 0.0
        for rk in rings: gsum += math.exp(-((rw - rk) / 0.03) ** 2)
        gsum += math.exp(-(rf / 0.04) ** 2) * 0.6
        v.z -= 0.012 * gsum
        v.z += 0.008 * (1 - rf * rf)
        v.c = lerp(wood, ring, min(1.0, gsum))
        v.c = lerp(v.c, rimc, sstep(0.86, 0.97, rf))
    revolve(a, P, 160, fn)
    return [a.obj('stump', M)]


STUMPS = {
    # R — радиус у среза, H — высота среза, кора, срез, особенности
    'pine':  dict(R=0.34, H=0.40, bark=hexc(0x7a4a30), dark=hexc(0x4a2a1a), heart=hexc(0xd29a58), sap=hexc(0xefcf92),
                  ring=hexc(0xa86a32), style='grooves', N=13, gdepth=0.035, rings=9, cracks=2, splinters=True, resin=True, roots=5),
    'cedar': dict(R=0.46, H=0.38, bark=hexc(0x544a43), dark=hexc(0x80604d), heart=hexc(0xb9773f), sap=hexc(0xe6c08a),
                  ring=hexc(0x8e5528), style='deep', N=9, gdepth=0.04, rings=15, cracks=3, splinters=True, resin=False, roots=6),
    'birch': dict(R=0.25, H=0.46, bark=hexc(0xefede6), dark=hexc(0x2b2727), heart=hexc(0xeadcb8), sap=hexc(0xf4ead2),
                  ring=hexc(0xc4ad7c), style='birch', N=0, gdepth=0.0, rings=8, cracks=1, splinters=False, resin=False, roots=4),
}


def m_stump_of(kind):
    """
    Пень своей породы: кора как у дерева, неровный срез с годовыми кольцами разной ширины, сдвинутой сердцевиной,
    тёмным ядром и светлой заболонью, трещинами от сердцевины; кора у среза местами сорвана ниже уровня реза;
    у сосны и кедра с одной стороны — отщеп (зубцы недопиленной древесины), у сосны капли смолы; корни разной
    толщины и длины расходятся неравномерно и уходят в землю. Без бортиков: кромка среза лишь чуть скруглена.
    """
    c = STUMPS[kind]; R, H = c['R'], c['H']
    bark_m = rough_mat('bark', scale=11.0 if kind != 'birch' else 6.0, strength=0.8 if kind != 'birch' else 0.35,
                       stretch=0.08 if kind != 'birch' else 3.0, detail=9.0, var=0.12, distance=0.035)
    wood_m = rough_mat('wood', scale=60.0, strength=0.12, stretch=1.0, detail=4.0, var=0.04, distance=0.01)
    side, top, extra = Acc(), Acc(), Acc()
    # ── форма среза: наклон, отщеп ──
    a_tilt = rr(0, TAU); tilt = 0.035
    a_spl = rr(0, TAU); sdir = Vector((math.cos(a_spl), math.sin(a_spl)))
    spl_h = [rr(0.04, 0.12) for _ in range(9)]; spl_w = [rr(0.7, 1.3) for _ in range(9)]
    pith = Vector((rr(-0.12, 0.12) * R, rr(-0.12, 0.12) * R))
    def topz(x, y):
        z = H + tilt * (x * math.cos(a_tilt) + y * math.sin(a_tilt)) / R
        if c['splinters']:
            proj = (x * sdir.x + y * sdir.y) / R
            if proj > 0.48:
                perp = (-x * sdir.y + y * sdir.x) / R + 1.0          # 0..2 поперёк
                cum, k = 0.0, 0
                tot = sum(spl_w); u = perp / 2 * tot
                while k < 8 and cum + spl_w[k] < u: cum += spl_w[k]; k += 1
                f = (u - cum) / spl_w[k]                               # 0..1 внутри зубца
                tooth = math.sin(PI * min(1.0, max(0.0, f))) ** 0.6
                z += spl_h[k] * R * 2.1 * sstep(0.48, 0.78, proj) * (0.35 + 0.65 * tooth)
        return z
    # ── кора: рисунок ──
    birch_marks = [(rr(0, TAU), rr(0.08, H * 0.95), rr(0.03, 0.08), rr(0.005, 0.011)) for _ in range(40)] if kind == 'birch' else []
    birch_lent = [(rr(0, TAU), rr(0.05, H), rr(0.02, 0.05), rr(0.002, 0.004)) for _ in range(90)] if kind == 'birch' else []
    def bark_at(th, z, v):
        if c['style'] == 'grooves':
            thw = th + 0.25 * nth(th, z * 0.5, 1.2, 3)
            g = (0.5 + 0.5 * math.cos(c['N'] * thw)) ** 4
            plate = (0.5 + 0.5 * math.cos(z * 22 + 3 * nth(th, z, 2.0, 5))) ** 14 * (0.5 + 0.5 * math.cos(c['N'] * 0.5 * thw))
            g = min(1.0, g + 0.6 * plate)
            push(v, -c['gdepth'] * g); return lerp(c['bark'], mul(c['bark'], 0.62), g)
        if c['style'] == 'deep':
            thw = th + 0.25 * nth(th, z * 0.5, 1.2, 3)
            g = sstep(0.55, 0.95, (0.5 + 0.5 * math.cos(c['N'] * thw)) + 0.25 * nth(th, z * 2, 2.5, 5))
            push(v, -c['gdepth'] * g); return lerp(c['bark'], c['dark'], g)
        col = lerp(c['bark'], hexc(0xe2dacb), sstep(0.5, 0.9, 0.5 + 0.5 * nth(th, z, 3.0, 4)))
        for t_, mz, w, hh in birch_lent:
            dx = angdiff(th, t_) * R; dz = z - mz
            if abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): col = lerp(col, hexc(0x8f8983), 0.8); break
        for t_, mz, w, hh in birch_marks:
            dx = angdiff(th, t_) * R; dz = z - mz
            if abs(dx) <= w and abs(dz) <= hh * (1 - (dx / w) ** 2): col = c['dark']; push(v, -0.002); break
        base = sstep(0.2, 0.05, z + 0.05 * nth(th, z, 2.5, 5))
        if base > 0:
            crk = (0.5 + 0.5 * math.cos(9 * th + 0.6 * nth(th, z, 2.0, 1))) ** 6
            col = lerp(col, lerp(hexc(0x463d36), hexc(0x2a2522), crk), base); push(v, (0.004 - 0.008 * crk) * base)
        return col
    # ── корни (как у стилизованных пней-референсов): толстые продолжения ствола. Корень начинается высоко на стволе
    #    широким рёбром, сечение приплюснутое (шире, чем выше), полого спускается, стелется по земле, плавно сужается
    #    к закруглённому кончику и уходит в землю; кончик чуть загибается в сторону. Ствол и корни сливаются в одну
    #    поверхность (вокселизация + сглаживание), поэтому стык — мягкая галтель без угла и шва. ──
    nroot = c['roots']; angs = []
    while len(angs) < nroot:
        a_ = rr(0, TAU)
        if all(abs(angdiff(a_, b_)) > TAU / nroot * 0.6 for b_ in angs): angs.append(a_)
    roots = []
    for a_ in angs:
        L = R * rr(0.7, 1.05)                      # насколько выходит за ствол
        roots.append(dict(a=a_, L=L, w0=R * rr(0.7, 0.9), h0=H * rr(0.42, 0.6), curl=rr(-0.3, 0.3)))
    def rad(th, z):
        return R * (1 + 0.04 * nth(th, z, 1.5, 9)) * (1 + 0.22 * max(0.0, 1 - z / (0.7 * H)) ** 2.2)   # ствол расширяется к земле
    b = 0.012
    torn = [(rr(0, TAU), rr(0.2, 0.45), rr(0.02, 0.05) if kind != 'birch' else rr(0.025, 0.06)) for _ in range(3)]
    def tear(th):
        t_ = 0.0
        for a_, w, d in torn: t_ = max(t_, d * sstep(0.35, 0.8, math.exp(-(angdiff(th, a_) / w) ** 2)))
        return t_
    body = Acc()
    # ствол: дно, бок, срез (форма среза с отщепом) — одна замкнутая оболочка
    P = Prof()
    for k in range(7): P.add(R * 0.9 * k / 6, -0.04, 'bottom', k / 6)
    for k in range(0, 41): P.add(R, k / 40, 'side', k / 40)
    for k in range(1, 41): P.add(R * (1 - k / 40), 1.0, 'top', 1 - k / 40)
    def fbody(v):
        th = v.th
        if v.tag == 'bottom': v.r = v.r0 / (R * 0.9) * rad(th, 0) * 0.98; v.z = -0.04; return
        if v.tag == 'side':
            zt = topz(math.cos(th) * R, math.sin(th) * R); z = -0.04 + v.l * (zt + 0.04)
            v.r = rad(th, max(z, 0.0)); v.z = z; return
        rr_ = rad(th, H) * v.l; x, y = math.cos(th) * rr_, math.sin(th) * rr_
        v.r = rr_; v.z = topz(x, y)
    revolve(body, P, 96, fbody)
    # корни: приплюснутые трубы по сплайну, оба конца сведены (замкнутое тело)
    for rt in roots:
        a_ = rt['a']; out = Vector((math.cos(a_), math.sin(a_), 0)); sd = Vector((-out.y, out.x, 0))
        L, w0, h0 = rt['L'], rt['w0'], rt['h0']
        ctrl = [out * R * 0.15 + Vector((0, 0, h0 * 0.95)), out * R * 0.85 + Vector((0, 0, h0 * 0.62)),
                out * (R + L * 0.35) + sd * rt['curl'] * L * 0.1 + Vector((0, 0, h0 * 0.28)),
                out * (R + L * 0.72) + sd * rt['curl'] * L * 0.35 + Vector((0, 0, h0 * 0.1)),
                out * (R + L) + sd * rt['curl'] * L * 0.7 + Vector((0, 0, 0.0))]
        rows_, cols_ = 40, 24
        cc = []
        for i in range(rows_):
            t_ = i / (rows_ - 1) * (len(ctrl) - 1); k = min(int(t_), len(ctrl) - 2); u = t_ - k
            p0 = ctrl[max(0, k - 1)]; p1 = ctrl[k]; p2 = ctrl[k + 1]; p3 = ctrl[min(len(ctrl) - 1, k + 2)]
            cc.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (-p0 + 3 * p1 - 3 * p2 + p3) * u ** 3))
        tang = [(cc[min(i + 1, rows_ - 1)] - cc[max(i - 1, 0)]).normalized() for i in range(rows_)]
        def ev(i, j, cc=cc, tang=tang, w0=w0, h0=h0, a_=a_, L=L):
            t_ = i / (rows_ - 1); ang = j / cols_ * TAU
            dist_ = math.hypot(cc[i].x, cc[i].y); Rb = R * 1.1
            t_ = min(1.0, max(0.0, (dist_ - Rb) / max(1e-3, R + L - Rb)))   # доля длины считается от поверхности ствола
            taper = 0.42 + 0.58 * (1 - t_) ** 0.9                     # сужается, кончик остаётся толстым
            cap = math.sqrt(max(0.0, 1 - ((t_ - 0.82) / 0.18) ** 2)) if t_ > 0.82 else 1.0   # круглый кончик
            wr = w0 * 0.5 * taper * cap
            ztop = (h0 * (1 - t_) ** 1.4 + h0 * 0.14) * cap            # верх корня — пологий спуск от ствола к кончику
            hr = ztop * 0.5 + 0.01
            th_ = Vector((tang[i].x, tang[i].y, 0)).normalized()
            n1 = th_.cross(Vector((0, 0, 1))).normalized()
            base = Vector((cc[i].x, cc[i].y, hr - 0.02))                # низ корня чуть ниже земли
            p = base + n1 * math.cos(ang) * wr + Vector((0, 0, 1)) * math.sin(ang) * hr
            return p, (1, 1, 1)
        body.grid(rows_, cols_, ev)
    ob = body.obj('stump_raw', bark_m)
    rm = ob.modifiers.new('rm', 'REMESH'); rm.mode = 'VOXEL'; rm.voxel_size = R * 0.018; rm.use_smooth_shade = True
    sm = ob.modifiers.new('sm', 'SMOOTH'); sm.factor = 0.8; sm.iterations = int(os.environ.get('CLAY_STUMP_SMOOTH', '14'))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg)); bpy.data.objects.remove(ob)
    # обрезаем всё, что ниже земли
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.002], context='VERTS')
    bm.to_mesh(me); bm.free(); me.update()
    # цвет и мелкий рельеф по вершинам: кора на стволе и корнях (на корнях волокна идут вдоль корня), срез — дерево
    class _V: pass
    nring = c['rings']; cracks = [(rr(0, TAU), rr(0.35, 0.9), rr(0.6, 1.4)) for _ in range(c['cracks'])]
    def cut_color(x, y, l):
        q = Vector((x, y)) - pith; d = q.length / (R - pith.length * 0.5); ang = math.atan2(q.y, q.x)
        warp = d + 0.03 * nth(ang, 0, 2.0, 2) + 0.015 * math.sin(ang * 3 + 1)
        ph = nring * (max(0.0, warp) ** 0.85) + 0.4 * math.sin(warp * 5)
        ringl = (0.5 + 0.5 * math.cos(TAU * ph)) ** 8 * sstep(0.03, 0.08, d)
        col = lerp(c['sap'], c['heart'], sstep(0.65, 0.5, d) * (0.9 if kind != 'birch' else 0.3))
        col = lerp(col, c['ring'], 0.55 * ringl); col = lerp(col, mul(c['heart'], 0.75), sstep(0.04, 0.0, d))
        col = lerp(col, hexc(0x9a8466) if kind == 'birch' else mul(c['bark'], 0.8), sstep(0.9, 0.96, l))
        dz = -0.002 * ringl; cr = 0.0
        for a_, ln, wd in cracks:
            wob = a_ + 0.12 * math.sin(d * 9 + a_) + 0.05 * nth(ang, d, 4.0, a_)
            dist = abs(angdiff(ang, wob)) * max(d, 0.03) * R
            cr = max(cr, math.exp(-(dist / (0.004 + 0.012 * wd * (1 - d / max(ln, 0.1)))) ** 2) * sstep(0.02, 0.08, d) * sstep(ln + 0.05, ln - 0.1, d))
        dz -= 0.02 * cr; col = lerp(col, mul(c['ring'], 0.45), 0.85 * cr)
        return dz, mul(col, 0.96 + 0.06 * (0.5 + 0.5 * nth(ang, d, 5.0, 8)))
    me.calc_loop_triangles()
    disp = [0.0] * len(me.vertices); rootw = [0.0] * len(me.vertices)
    ca = me.color_attributes.new('col', 'FLOAT_COLOR', 'POINT'); flat = []
    for vtx in me.vertices:
        p = vtx.co; n = vtx.normal; th = math.atan2(p.y, p.x); rxy = math.hypot(p.x, p.y)
        zt = topz(p.x, p.y)
        if p.z > zt - 0.02 and n.z > 0.55 and rxy < R * 1.02:            # срез
            l = rxy / R; dz, col = cut_color(p.x, p.y, l); p.z += dz
        else:
            # ближайший корень и вес «насколько мы на корне»
            best, bw = None, 0.0
            for rt in roots:
                dang = abs(angdiff(th, rt['a']))
                rt0 = rad(th, max(p.z, 0.0))
                w_ = sstep(rt0 * 1.04, rt0 * 1.3, rxy) * math.exp(-(dang / 0.5) ** 2)
                if w_ > bw: bw, best = w_, rt
            v = _V(); v.r = 0.0; v.z = 0.0; v.nr = 1.0; v.nz = 0.0
            col = bark_at(th, max(0.0, p.z), v)
            if best is not None and bw > 0.01:
                # на корне волокна и борозды идут вдоль корня
                across = angdiff(th, best['a']) * rxy; along = rxy - R
                gw = R * (0.15 if kind != 'cedar' else 0.19)
                # борозды разные: шаг плавает, каждая своей глубины и ширины, волнится вдоль корня,
                # местами обрывается или сливается с соседней; полосы коры между бороздами — разного оттенка
                u = across / gw + 0.55 * n3(along * 4.0, across * 2.0, best['a']) + 0.25 * math.sin(along * 11 + best['a'] * 3)
                k = math.floor(u); f = u - k
                hk = lambda q: frac(math.sin(k * 12.9898 + best['a'] * 78.233 + q * 37.719) * 43758.5)
                wid = 0.1 + 0.11 * hk(1)                                     # ширина борозды (уже гребня)
                dep = 0.7 + 0.8 * hk(2)                                      # глубина борозды
                g = math.exp(-((f - 0.5) / wid) ** 2) * dep
                g *= sstep(0.1, 0.35, 0.5 + 0.5 * n3(k * 1.7, along * 5.0, best['a'] + 9))    # местами обрывается
                strip = 0.9 + 0.2 * hk(3)                                    # оттенок полосы
                if kind == 'birch':
                    rc = lerp(mul(hexc(0x4a403a), strip), hexc(0x2a2522), min(1.0, g))
                else:
                    rc = lerp(mul(c['bark'], strip * 1.08), mul(c['dark'], 0.8) if kind == 'cedar' else mul(c['bark'], 0.48), min(1.0, g))
                rc = mul(rc, 0.95 + 0.08 * n3(along * 9, across * 9, 3.0))
                col = lerp(col, rc, bw); v.r = v.r * (1 - bw) - c['gdepth'] * 0.9 * g * bw - (0.006 * g * bw if kind == 'birch' else 0.0)
            disp[vtx.index] = v.r; rootw[vtx.index] = bw if best is not None else 0.0
            tr = tear(th)
            if tr > 0.004 and p.z > zt - tr and rxy < R * 1.1:
                col = mul(lerp(c['sap'], c['heart'], 0.5), 0.85); p -= n * 0.006
            col = mul(col, 0.92 + 0.08 * sstep(0.0, 0.12, p.z))         # чуть темнее у земли
        flat += [col[0], col[1], col[2], 1.0]
    ca.data.foreach_set('color', flat)
    # рельеф коры: значения сглаживаются по соседям (иначе на плотной сетке получается «крошка»), потом сдвиг по нормали
    nbr = [[] for _ in me.vertices]
    for e in me.edges: i0, i1 = e.vertices; nbr[i0].append(i1); nbr[i1].append(i0)
    disp0 = disp[:]
    for _ in range(4):
        disp = [0.5 * disp[i] + 0.5 * (sum(disp[j] for j in nbr[i]) / len(nbr[i]) if nbr[i] else disp[i]) for i in range(len(disp))]
    # на корнях борозды крупные и вдоль сетки не дробятся — там сглаживаем слабее, чтобы они не пропали
    disp = [disp[i] + (0.55 * disp0[i] + 0.45 * disp[i] - disp[i]) * min(1.0, rootw[i] * 1.5) for i in range(len(disp))]
    nrm = [vtx.normal.copy() for vtx in me.vertices]
    for vtx in me.vertices: vtx.co += nrm[vtx.index] * disp[vtx.index] * 0.65
    cols = [flat[4 * i:4 * i + 3] for i in range(len(me.vertices))]; cols0 = [c_[:] for c_ in cols]
    for _ in range(2):                                              # мягкие границы цвета на нерегулярной сетке
        cols = [[0.5 * cols[i][k] + 0.5 * (sum(cols[j][k] for j in nbr[i]) / len(nbr[i]) if nbr[i] else cols[i][k]) for k in range(3)] for i in range(len(cols))]
    cols = [[cols[i][k] + (0.5 * cols0[i][k] + 0.5 * cols[i][k] - cols[i][k]) * min(1.0, rootw[i] * 1.5) for k in range(3)] for i in range(len(cols))]
    flat = []
    for cl in cols: flat += [cl[0], cl[1], cl[2], 1.0]
    ca.data.foreach_set('color', flat)
    me.update(); me.shade_smooth()
    stump_ob = bpy.data.objects.new('stump', me); bpy.context.collection.objects.link(stump_ob); me.materials.append(bark_m)
    objs = [stump_ob]
    def rad(th, z, _r=rad): return _r(th, z)
    # ── смола у сосны ──
    if c['resin']:
        resin_m = bpy.data.materials.new('resin'); resin_m.use_nodes = True
        bn = resin_m.node_tree.nodes['Principled BSDF']
        bn.inputs['Base Color'].default_value = (*hexc(0xd99a2b), 1); bn.inputs['Roughness'].default_value = 0.25
        if 'Subsurface Weight' in bn.inputs: bn.inputs['Subsurface Weight'].default_value = 0.4
        rs = Acc()
        for k in range(6):
            th = rr(0, TAU); l = rr(0.78, 0.9); rr_ = (rad(th, H) - b) * l
            x, y = math.cos(th) * rr_, math.sin(th) * rr_
            sphere(rs, Vector((x, y, topz(x, y) + 0.002)), rr(0.01, 0.017), hexc(0xd99a2b), sz=0.45, rows=10, cols=14)
        for k in range(2):                                               # потёк по коре: гладкая струйка с каплей внизу
            th = rr(0, TAU); zt = topz(math.cos(th) * R, math.sin(th) * R); Lr_ = rr(0.06, 0.11)
            for j in range(12):
                f = j / 11; z = zt - 0.01 - f * Lr_; r_ = rad(th, z) - 0.004
                sphere(rs, Vector((math.cos(th) * r_, math.sin(th) * r_, z)), 0.006 + 0.005 * f ** 3, hexc(0xc98a24), sz=1.8, rows=8, cols=12)
        objs.append(rs.obj('resin', resin_m))
    return objs


def m_stump_pine(M): return m_stump_of('pine')
def m_stump_cedar(M): return m_stump_of('cedar')
def m_stump_birch(M): return m_stump_of('birch')


MODELS = [
    ('01_tree_pine', 'Сосна', m_pine), ('02_tree_cedar', 'Кедр', m_cedar), ('03_tree_birch', 'Берёза', m_birch),
    ('04_bush', 'Куст', m_bush), ('05_bush_picked', 'Куст обобран', m_bush_picked), ('06_rock', 'Валун', m_rock),
    ('07_stump_pine', 'Пень сосны', m_stump_pine), ('08_stump_cedar', 'Пень кедра', m_stump_cedar), ('09_stump_birch', 'Пень берёзы', m_stump_birch),
]


# ── студия ──────────────────────────────────────────────────────────
def setup_render():
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    try:
        prefs.compute_device_type = 'METAL'; prefs.get_devices()
        for d in prefs.devices: d.use = True
        sc.cycles.device = 'GPU'
    except Exception as e:
        print('GPU off:', e)
    sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = SIZE; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = 'PNG'
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Punchy'
    except Exception: pass
    sc.view_settings.exposure = 0.0


def studio(objs):
    sc = bpy.context.scene
    # габариты модели → масштаб 2 по большей стороне, низ на z = 0
    root = bpy.data.objects.new('root', None); sc.collection.objects.link(root)
    for o in objs: o.parent = root
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for o in objs:
        oe = o.evaluated_get(dg)
        for v in oe.to_mesh().vertices:
            p = o.matrix_world @ v.co
            lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
        oe.to_mesh_clear()
    size = hi - lo; k = 2.0 / max(size)
    root.scale = (k, k, k)
    root.location = (-(lo.x + hi.x) / 2 * k, -(lo.y + hi.y) / 2 * k, -lo.z * k)
    size = size * k; ctr = Vector((0, 0, size.z / 2))

    world = bpy.data.worlds.new('w'); sc.world = world; world.use_nodes = True
    bg = world.node_tree.nodes['Background']; bg.inputs['Color'].default_value = (0.3, 0.3, 0.31, 1); bg.inputs['Strength'].default_value = 0.9

    # изогнутый задник: пол от камеры, дуга, стена позади
    P = []
    for k in range(11): P.append((-30 + 36 * k / 10, 0.0))
    for k in range(1, 17):
        a = -PI / 2 + PI / 2 * k / 16; P.append((6 + 8 * math.cos(a), 8 + 8 * math.sin(a)))
    for k in range(1, 6): P.append((14, 8 + 22 * k / 5))
    verts, faces = [], []
    for x in (-30, 30):
        for (y, z) in P: verts.append((x, y, z))
    n = len(P)
    for i in range(n - 1): faces.append((i, i + 1, n + i + 1, n + i))
    me = bpy.data.meshes.new('cyc'); me.from_pydata(verts, [], faces); me.update(); me.shade_smooth()
    cyc = bpy.data.objects.new('cyc', me); sc.collection.objects.link(cyc); me.materials.append(flat_mat((0.26, 0.26, 0.27)))

    def light(name, loc, size_, energy, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA'); ld.size = size_; ld.energy = energy; ld.color = color
        ob = bpy.data.objects.new(name, ld); sc.collection.objects.link(ob); ob.location = loc
        d = (ctr - Vector(loc)); ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    light('key', (-3.2, -3.6, 5.2), 4.5, 900, (1.0, 0.96, 0.9))
    light('fill', (4.5, -3.0, 2.2), 5.0, 220, (0.9, 0.95, 1.0))
    light('top', (0.5, 2.5, 6.0), 4.0, 200)

    cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 85
    cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
    el, az = math.radians(24), math.radians(22)
    rad = 0.5 * max(size.z, 0.85 * math.hypot(size.x, size.y)) * 1.2; fov = 2 * math.atan(18 / 85)
    dist = rad / math.sin(fov / 2)
    tgt = ctr + Vector((0, 0, -0.04 * size.z))
    # крупный план: CLAY_ZOOM — во сколько раз ближе, CLAY_TZ — высота точки прицела (доля высоты модели)
    zoom = float(os.environ.get('CLAY_ZOOM', '1')); dist /= zoom
    if os.environ.get('CLAY_TZ'): tgt = Vector((0, 0, float(os.environ['CLAY_TZ']) * size.z))
    cam.location = tgt + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * dist
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()


def main(models=None):
    os.makedirs(OUT, exist_ok=True)
    for slug, name, build in (models or MODELS):
        if ONLY and slug not in ONLY and slug.split('_', 1)[1] not in ONLY: continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        setup_render(); srand(sum(map(ord, slug)))
        M = clay_mat(); objs = build(M); studio(objs)
        root = bpy.data.objects['root']
        for ang in ANGLES:
            root.rotation_euler.z = math.radians(ang)
            suffix = '' if ang == 0 and len(ANGLES) == 1 else f'_a{ang:03d}'
            bpy.context.scene.render.filepath = os.path.join(OUT, slug + suffix + '.png')
            bpy.ops.render.render(write_still=True)
            print('rendered', slug + suffix)


if __name__ == '__main__':
    main()
