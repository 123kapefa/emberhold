"""
Бесшовные пластилиновые текстуры земли для шейдера Emberhold/World/Ground: трава, земля, камень, скала, коренная
порода и трава трёх локаций (Топи, Мёртвый город, Горы). Рисунок повторяет одобренные блоки из blocks.py
(Docs/global/mockups/clay/20–27), правила стиля — Docs/global/clay-style.md.

Текстура ложится на 8 × 8 блоков (EMBERHOLD_GROUND_TILE в GroundForwardPass.hlsl), 1024 px — 128 px на блок.
RGB — цвет с уже запечённым мягким рельефом: макушки бугров светлее, ложбинки темнее. Рельеф без направления
света: шейдер поворачивает плитку на четверть оборота, свет «сбоку» выдал бы поворот. A = 0,5 — мелкой детали
нет (стиль её запрещает), шейдер ничего не добавляет.

Запуск (Blender 5.x, без окна; numpy из Blender):
    blender -b -P Tools/clay/ground_textures.py -- <папка для png> [имена через запятую] [--preview <папка>]
Имена: grass, dirt, rock, cliff, bedrock, swamp, dead, mountain. Зерно фиксировано: повторный запуск даёт те же
файлы. С --preview рядом рисуются картинки для проверки: плитка 2 × 2 (видно швы) и участок блоков в Cycles.
"""
import os
import sys

import bpy
import numpy as np

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
PREVIEW = None
if '--preview' in ARGS:
    i = ARGS.index('--preview'); PREVIEW = ARGS[i + 1]; ARGS = ARGS[:i] + ARGS[i + 2:]
OUT = ARGS[0] if ARGS else 'Assets/_Project/Art/Textures/Ground'
ONLY = set(ARGS[1].split(',')) if len(ARGS) > 1 and ARGS[1] else None

SIZE = 1024
BLOCKS = 8                 # блоков на плитку
PX = SIZE / BLOCKS         # пикселей на блок


def hexc(h):
    return np.array([(h >> 16) & 255, (h >> 8) & 255, h & 255], np.float32) / 255.0


# ── бесшовный шум; координаты везде в блоках, период — BLOCKS ────────
YY, XX = (np.mgrid[0:SIZE, 0:SIZE].astype(np.float32) + 0.5) / PX


def value_noise(rng, per_block, x=XX, y=YY):
    """Шум значений −0,5..0,5 с решёткой per_block на блок, период — плитка."""
    cells = max(1, int(round(per_block * BLOCKS)))
    lat = rng.random((cells, cells)).astype(np.float32) - 0.5
    tx = (x * cells / BLOCKS) % cells
    ty = (y * cells / BLOCKS) % cells
    x0 = np.floor(tx).astype(np.int32); y0 = np.floor(ty).astype(np.int32)
    fx = tx - x0; fy = ty - y0
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
    x1 = (x0 + 1) % cells; y1 = (y0 + 1) % cells
    a, b, c, d = lat[y0, x0], lat[y0, x1], lat[y1, x0], lat[y1, x1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm(rng, per_block, octaves=3, x=XX, y=YY):
    total = np.zeros((SIZE, SIZE), np.float32); amp = 1.0; norm = 0.0
    for o in range(octaves):
        total += value_noise(rng, per_block * 2 ** o, x, y) * amp; norm += amp; amp *= 0.5
    return total / norm


def warped(rng, strength, per_block=1.0):
    """Координаты, сдвинутые шумом: пятна и ячейки без следов решётки. Сдвиг периодичен, плитка стыкуется."""
    return XX + fbm(rng, per_block, 2) * strength, YY + fbm(rng, per_block, 2) * strength


def worley(rng, cell, x=XX, y=YY):
    """
    Ячейки Вороного по сетке с одной точкой на клетку (размер клетки ≈ cell блока): расстояния до ближайшей (f1) и
    второй (f2) точки в долях cell и случайное число ближайшей ячейки 0..1. Период — плитка.
    """
    n = max(2, int(round(BLOCKS / cell)))
    nx = ny = n
    cx = cy = BLOCKS / n
    jit = rng.random((ny, nx, 2)).astype(np.float32) * 0.8 + 0.1
    ids = rng.random((ny, nx)).astype(np.float32)
    gx = np.floor(x / cx).astype(np.int32); gy = np.floor(y / cy).astype(np.int32)
    f1 = np.full(x.shape, 1e9, np.float32); f2 = f1.copy(); cid = np.zeros(x.shape, np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            kx = gx + ox; ky = gy + oy
            px = (kx + jit[ky % ny, kx % nx, 0]) * cx
            py = (ky + jit[ky % ny, kx % nx, 1]) * cy
            d = np.sqrt((x - px) ** 2 + (y - py) ** 2)
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            cid = np.where(closer, ids[ky % ny, kx % nx], cid)
            f1 = np.where(closer, d, f1)
    return f1 / cell, f2 / cell, cid


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    t = np.asarray(t, np.float32)
    if t.ndim == 2: t = t[..., None]
    return a + (b - a) * t


def blur(h, radius_blocks):
    """Периодическое размытие ящиком в три прохода (≈ гаусс)."""
    r = max(1, int(radius_blocks * PX))
    for _ in range(3):
        for axis in (0, 1):
            c = np.cumsum(np.concatenate([h.take(range(-r - 1, 0), axis), h, h.take(range(0, r), axis)], axis), axis)
            n = h.shape[axis]
            h = (c.take(range(2 * r + 1, 2 * r + 1 + n), axis) - c.take(range(0, n), axis)) / (2 * r + 1)
    return h


def relief(rgb, height, amount, radius=0.12):
    """Мягкий запечённый рельеф без направления света: выше соседей — светлее, ниже — темнее."""
    cav = height - blur(height, radius)
    cav = cav / max(np.abs(cav).max(), 1e-6)
    return rgb * (1.0 + amount * cav)[..., None]


def pick(cols, t):
    """Цвет из списка по числу ячейки 0..1."""
    cols = np.asarray(cols, np.float32)
    return cols[np.minimum((t * len(cols)).astype(np.int32), len(cols) - 1)]


# ── трава: толстый слой кочками, у каждой кочки свой тон ────────────
GRASS, GRASS_D, GRASS_L = hexc(0x7fae45), hexc(0x5f8f34), hexc(0xa3c95a)


def humps(rng, cell, rmin, rmax, per_cell=2, x=XX, y=YY):
    """
    Пухлые бугры: случайные круглые купола разного радиуса и высоты, перекрывают друг друга. Видна верхняя часть
    каждого купола, границы — дуги, а не сетка ячеек. Возвращает высоту, число верхнего купола 0..1 и его долю
    радиуса до края (0 — середина, 1 — край).
    """
    n = max(2, int(round(BLOCKS / cell))); cs = BLOCKS / n
    pts = rng.random((n, n, per_cell, 2)).astype(np.float32)
    rad = (rmin + (rmax - rmin) * rng.random((n, n, per_cell))).astype(np.float32)
    top = (0.6 + 0.4 * rng.random((n, n, per_cell))).astype(np.float32)
    ids = rng.random((n, n, per_cell)).astype(np.float32)
    gx = np.floor(x / cs).astype(np.int32); gy = np.floor(y / cs).astype(np.int32)
    h = np.full(x.shape, -1.0, np.float32); cid = np.zeros(x.shape, np.float32); rel = np.ones(x.shape, np.float32)
    reach = int(np.ceil(rmax / cs))
    for oy in range(-reach, reach + 1):
        for ox in range(-reach, reach + 1):
            kx = (gx + ox); ky = (gy + oy)
            for k in range(per_cell):
                i, j = ky % n, kx % n
                px = (kx + pts[i, j, k, 0]) * cs; py = (ky + pts[i, j, k, 1]) * cs
                r = rad[i, j, k]
                d = np.sqrt((x - px) ** 2 + (y - py) ** 2) / r
                dome = np.where(d < 1, (1 - d * d) ** 0.7, -(d - 1)) * top[i, j, k] * r
                up = dome > h
                h = np.where(up, dome, h); cid = np.where(up, ids[i, j, k], cid); rel = np.where(up, np.minimum(d, 1), rel)
    return h, cid, rel


def grass_base(rng, dark, mid, light, rmin=0.16, rmax=0.3):
    """
    Трава — толстый слой пухлых кочек разного размера, у каждой свой тон (цвет меняется целыми кочками).
    Край кочки чуть темнее, макушка светлее; между кочками мягкая ложбинка из запечённого рельефа.
    """
    x, y = warped(rng, 0.06, 1.0)
    h, cid, rel = humps(rng, rmax * 0.9, rmin, rmax, x=x, y=y)
    t = (cid * 7.13) % 1.0
    c = lerp(lerp(dark, light, t), mid, 0.45)
    c = lerp(c, c * 0.9, sstep(0.55, 1.0, rel))                   # край кочки темнее
    c = lerp(c, c * np.array([1.07, 1.06, 1.0], np.float32), sstep(0.5, 0.0, rel))   # макушка светлее
    return c, h, rel, None, cid


def finish_grass(c, h):
    return relief(c, h, 0.22, 0.1)


def t_grass(rng):
    c, h, *_ = grass_base(rng, GRASS_D, GRASS, GRASS_L)
    return finish_grass(c, h)


def t_swamp(rng):
    """Топи: тёмные мокрые кочки, холоднее луговых; часть кочек — светлые подушки мха; редкие лужицы."""
    dark, mid, light = hexc(0x3f5a3c), hexc(0x4f6c45), hexc(0x62804f)
    c, h, f1, f2, cid = grass_base(rng, dark, mid, light, 0.18, 0.32)
    moss = (cid > 0.82)                                          # мох — целые кочки
    c = np.where(moss[..., None], lerp(hexc(0x8a9a4e), hexc(0x9aac5a), (cid - 0.82) / 0.18) * (0.88 + 0.12 * sstep(1.0, 0.4, f1))[..., None], c)
    # лужицы: гладкие тёмные пятна с мягкой кромкой грязи, вода чуть утоплена
    x, y = warped(rng, 0.25, 0.6)
    pool = fbm(rng, 0.6, 2, x, y)
    water = sstep(0.24, 0.26, pool); rim = sstep(0.215, 0.24, pool) * (1 - water)
    c = lerp(c, hexc(0x544a38), 0.8 * rim)
    c = lerp(c, lerp(hexc(0x3e535a), hexc(0x4c6469), sstep(0.29, 0.36, pool)), water)
    h = h * (1 - np.maximum(water, rim)) - 0.4 * water
    return finish_grass(c, h)


def t_dead(rng):
    """Мёртвый город: сухие выгоревшие кочки от пыльной оливы к соломе; часть кочек — голая земля и пепел."""
    dark, mid, light = hexc(0x6f6a45), hexc(0x8a8256), hexc(0xa89c66)
    c, h, f1, f2, cid = grass_base(rng, dark, mid, light, 0.18, 0.34)
    # проплешины и пепел — группами кочек: крупное пятно по миру решает, какие кочки голые
    spot = fbm(rng, 0.35, 2) * 2.2 + (cid - 0.5) * 0.25
    bare = (spot > 0.12) & (cid <= 0.75)
    ash = (spot > 0.12) & (cid > 0.75)
    c = np.where(bare[..., None], lerp(hexc(0x6e5a44), hexc(0x7c6650), (cid / 0.75)), c)
    c = np.where(ash[..., None], lerp(hexc(0x7d7a74), hexc(0x8e8b84), (cid - 0.75) / 0.25), c)
    h = np.where(bare | ash, h * 0.4, h)                         # проплешины ниже кочек
    return finish_grass(c, h)


def t_mountain(rng):
    """Горы: короткие холодные кочки, сине-зелёные; между ними — серые камешки."""
    dark, mid, light = hexc(0x4f6e4a), hexc(0x62825a), hexc(0x7c9a6c)
    c, h, f1, f2, cid = grass_base(rng, dark, mid, light, 0.13, 0.24)
    c, h = add_pebbles(rng, c, h, 0.8, (0.1, 0.17), 0.22)
    return finish_grass(c, h)


def add_pebbles(rng, c, h, cell, size, share):
    """Камешки: тёплые серые, у каждого свой оттенок, круглые и пухлые, редкие (доля ячеек share)."""
    x, y = warped(rng, 0.05, 2.0)
    f1, _, cid = worley(rng, cell, x=x, y=y)
    r = (size[0] + (size[1] - size[0]) * ((cid * 7.31) % 1.0)) / cell
    keep = cid < share
    t = np.clip(1 - f1 / r, 0, 1)
    stone = keep & (t > 0)
    tone = pick([hexc(0x8d8880), hexc(0x958a7c), hexc(0x7f7a72), hexc(0x9c978d), hexc(0x887d72)], (cid / max(share, 1e-6) * 5.3) % 1.0)
    sc = tone * (0.85 + 0.25 * np.sqrt(t))[..., None]
    shadow = keep & (f1 < r * 1.35) & ~stone
    c = np.where(shadow[..., None], c * 0.78, c)
    c = np.where(stone[..., None], sc, c)
    h = np.where(stone, h + 1.2 * np.sqrt(t), h)
    return c, h


# ── земля: мягкая глина, пологие бугры, крупные пятна тона ──────────
DIRT, DIRT_D, DIRT_L = hexc(0x8a5b3c), hexc(0x6b4329), hexc(0xa06c47)


def t_dirt(rng):
    x, y = warped(rng, 0.3, 0.5)
    tone = fbm(rng, 0.33, 2, x, y) * 2.5
    c = lerp(np.broadcast_to(DIRT, (SIZE, SIZE, 3)), DIRT_L, 0.7 * sstep(0.0, 0.3, tone))
    c = lerp(c, DIRT_D, 0.7 * sstep(0.0, -0.3, tone))
    h = fbm(rng, 0.5, 2) * 0.6 + fbm(rng, 1.0, 2) * 0.25
    c = relief(c, h, 0.12, 0.25)
    c, h = add_pebbles(rng, c, h, 0.9, (0.09, 0.16), 0.3)
    return c


# ── камень: плиты по трещинам, у каждой свой тон и выпуклая середина ─
STONE = [hexc(0x9a948b), hexc(0xa39886), hexc(0x8c867d), hexc(0xaba599), hexc(0x968a7e)]


def t_rock(rng):
    x, y = warped(rng, 0.06, 1.2)
    f1, f2, cid = worley(rng, 0.55, x=x, y=y)
    e = (f2 - f1) * 0.55                                          # расстояние до трещины в блоках
    gap = sstep(0.028, 0.0, e) ** 0.7
    c = pick(STONE, cid)
    shift = (((cid * 91.7) % 1.0) - 0.5) * 0.12                   # свой оттенок у каждой плиты
    c = c * (1 + shift)[..., None] * np.array([1.0, 0.99, 0.97], np.float32)
    c = lerp(c, c * np.array([1.12, 1.1, 1.06], np.float32), 0.4 * sstep(0.04, 0.16, e))
    c = lerp(c, c * 0.86, 1 - sstep(0.0, 0.09, e))               # мягкий скат к трещине
    c = lerp(c, c * 0.72, 0.8 * gap)
    tilt = ((cid * 37.3) % 1.0 - 0.5) * 0.3
    h = sstep(0.0, 0.12, e) + tilt - 1.2 * gap
    return relief(c, h, 0.14, 0.08)


# ── скала: пласты разной толщины по вертикали (v текстуры), щели между ними ─
CLIFF = [hexc(0x58534f), hexc(0x625b54), hexc(0x4f4b48), hexc(0x6a6158), hexc(0x55504c)]


def t_cliff(rng):
    yw = YY + fbm(rng, 0.3, 2) * 0.5 + fbm(rng, 1.0, 1) * 0.08                            # пласты слегка волнистые
    bounds = [0.0]
    while bounds[-1] < BLOCKS: bounds.append(bounds[-1] + rng.uniform(0.35, 0.75))
    bounds[-1] = BLOCKS                                          # последний пласт замыкает период
    b = np.array(bounds, np.float32)
    k = np.clip(np.searchsorted(b, yw % BLOCKS, side='right') - 1, 0, len(b) - 2)
    lo, hi = b[k], b[k + 1]
    f = ((yw % BLOCKS) - lo) / (hi - lo)
    edge = np.minimum(f, 1 - f) * (hi - lo)                       # до щели в блоках
    seam = sstep(0.04, 0.0, edge) * (0.55 + 0.45 * sstep(-0.1, 0.2, fbm(rng, 0.8, 2)))
    rnd = rng.random((len(b), 3)).astype(np.float32)
    c = pick(CLIFF, rnd[k, 0])
    out = (rnd[k, 1] - 0.5) * 0.5                                 # пласт чуть выдвинут или утоплен
    # редкие вертикальные трещины внутри пласта со сдвигом по пласту
    t = XX * (0.5 + 0.6 * rnd[k, 2]) + rnd[k, 1] * 5
    tt = t % 1.0
    cut_on = ((np.floor(t) * 13.7 + k * 3.1) % 1.0) < 0.08
    vcr = sstep(0.04, 0.0, np.minimum(tt, 1 - tt) / (0.5 + 0.6 * rnd[k, 2])) * cut_on * sstep(0.04, 0.1, edge)
    # сколы плоскими гранями, рёбра между сколами светлее
    g1, g2, gid = worley(rng, 0.3, x=XX, y=YY * 1.6)
    ridge = sstep(0.12, 0.0, g2 - g1)
    c = c * (1 + ((gid - 0.5) * 0.12))[..., None]
    c = lerp(c, c * np.array([1.18, 1.15, 1.1], np.float32), 0.4 * ridge)
    c = lerp(c, c * np.array([1.1, 1.08, 1.04], np.float32), 0.3 * sstep(0.04, 0.1, edge))
    crack = np.maximum(seam, vcr)
    c = lerp(c, c * 0.6, 0.8 * crack)
    h = out - 0.5 * g1 ** 1.4 - 1.5 * crack
    return relief(c, h, 0.12, 0.06)


# ── коренная порода: тёмный монолит, наплывы, длинные трещины, светлые жилы ─
BEDROCK = [hexc(0x3f3b3d), hexc(0x47403f), hexc(0x36353a), hexc(0x4b4645)]


def t_bedrock(rng):
    bulge = fbm(rng, 0.6, 2) * 0.8 + fbm(rng, 1.5, 2) * 0.3
    tone = 0.5 + fbm(rng, 0.5, 2) * 1.6
    c = lerp(lerp(np.broadcast_to(BEDROCK[2], (SIZE, SIZE, 3)), BEDROCK[1], np.clip(tone, 0, 1)), BEDROCK[3], 0.35 * sstep(0.6, 0.9, tone))
    x, y = warped(rng, 0.4, 0.5)
    crack = sstep(0.022, 0.0, np.abs(fbm(rng, 0.4, 2, x, y)))
    x2, y2 = warped(rng, 0.3, 0.7)
    vein = sstep(0.014, 0.004, np.abs(fbm(rng, 0.35, 2, x2, y2)))
    c = lerp(c, hexc(0xa99f92), 0.6 * vein * (1 - crack))
    d1, _, did = worley(rng, 0.7)
    c = lerp(c, hexc(0xc9c3b8), 0.85 * sstep(0.3, 0.16, d1) * (did < 0.05))
    c = lerp(c, c * 0.3, 0.9 * crack)
    h = bulge - 1.2 * crack + 0.1 * vein
    return relief(c, h, 0.16, 0.2)


TEXTURES = {
    'grass': ('GroundGrass', t_grass, 101),
    'dirt': ('GroundDirt', t_dirt, 102),
    'rock': ('GroundRock', t_rock, 103),
    'cliff': ('GroundCliff', t_cliff, 104),
    'bedrock': ('GroundBedrock', t_bedrock, 105),
    'swamp': ('GroundGrassSwamp', t_swamp, 106),
    'dead': ('GroundGrassDead', t_dead, 107),
    'mountain': ('GroundGrassMountain', t_mountain, 108),
}


def save_png(path, rgb, alpha=0.5):
    img = bpy.data.images.new(os.path.basename(path), SIZE, SIZE, alpha=True)
    px = np.empty((SIZE, SIZE, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1); px[..., 3] = alpha
    img.pixels.foreach_set(px[::-1].ravel())                    # у Blender строки снизу вверх
    img.filepath_raw = path; img.file_format = 'PNG'
    img.save()
    return img


# ── картинки для проверки ───────────────────────────────────────────
def preview(files):
    """Плитка 2 × 2 каждой текстуры (видно швы) и участок блоков в Cycles с текстурами по трём проекциям."""
    os.makedirs(PREVIEW, exist_ok=True)
    for key, path in files.items():
        img = bpy.data.images.load(path)
        a = np.array(img.pixels[:], np.float32).reshape(SIZE, SIZE, 4)
        t = np.tile(a, (2, 2, 1))[::2, ::2]
        out = bpy.data.images.new('tile_' + key, SIZE, SIZE, alpha=True)
        out.pixels.foreach_set(t.ravel()); out.filepath_raw = os.path.join(PREVIEW, f'tile_{key}.png')
        out.file_format = 'PNG'; out.save()
    scene_blocks(files)


def box_mat(name, path):
    m = bpy.data.materials.new(name); 
    nt = m.node_tree; bsdf = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1 / BLOCKS,) * 3
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = bpy.data.images.load(path, check_existing=True)
    tex.projection = 'BOX'; tex.projection_blend = 0.25
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector']); nt.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.75
    return m


def scene_blocks(files):
    """Ступенчатый участок 24 × 24 блока: луг, земля на склонах, камень, скала, коренная порода, полосы локаций."""
    import bmesh, math
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    mats = {k: box_mat(k, p) for k, p in files.items()}
    N = 24
    hgt = (np.sin(np.arange(N)[:, None] * 0.45) * 1.6 + np.cos(np.arange(N)[None, :] * 0.33) * 1.4 + 3).round().astype(int)
    groups = {k: bmesh.new() for k in mats}

    def top_kind(i, j):
        if j < 5 and 'swamp' in mats: return 'swamp'
        if i > 18 and 'dead' in mats: return 'dead'
        if j > 18 and i < 10 and 'mountain' in mats: return 'mountain'
        if 9 <= i <= 12 and 9 <= j <= 12 and 'rock' in mats: return 'rock'
        return 'grass' if 'grass' in mats else next(iter(mats))

    def side_kind(z):
        order = [('bedrock', 0), ('cliff', 1), ('rock', 2), ('dirt', 99)]
        for k, top in order:
            if z <= top and k in mats: return k
        return 'dirt' if 'dirt' in mats else next(iter(mats))

    def quad(bm, vs):
        bm.faces.new([bm.verts.new(v) for v in vs])

    for i in range(N):
        for j in range(N):
            h = hgt[i, j]
            quad(groups[top_kind(i, j)], [(i, j, h), (i + 1, j, h), (i + 1, j + 1, h), (i, j + 1, h)])
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ni, nj = i + di, j + dj
                nh = hgt[ni, nj] if 0 <= ni < N and 0 <= nj < N else -1
                for z in range(max(nh, -1), h):
                    k = side_kind(z)
                    if di == 1: vs = [(i + 1, j, z), (i + 1, j + 1, z), (i + 1, j + 1, z + 1), (i + 1, j, z + 1)]
                    elif di == -1: vs = [(i, j + 1, z), (i, j, z), (i, j, z + 1), (i, j + 1, z + 1)]
                    elif dj == 1: vs = [(i + 1, j + 1, z), (i, j + 1, z), (i, j + 1, z + 1), (i + 1, j + 1, z + 1)]
                    else: vs = [(i, j, z), (i + 1, j, z), (i + 1, j, z + 1), (i, j, z + 1)]
                    quad(groups[k], vs)
    for k, bm in groups.items():
        if not bm.faces: continue
        me = bpy.data.meshes.new(k); bm.to_mesh(me); me.materials.append(mats[k])
        bpy.context.collection.objects.link(bpy.data.objects.new(k, me))
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; sc.cycles.samples = 64; sc.cycles.device = 'CPU'
    sc.render.resolution_x = 1400; sc.render.resolution_y = 1000
    sc.view_settings.view_transform = 'Standard'
    w = bpy.data.worlds.new('w'); 
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.55, 0.6, 0.68, 1)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    sc.world = w
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 4.5; sun.data.angle = math.radians(8)
    sun.rotation_euler = (math.radians(40), math.radians(10), math.radians(-35)); sc.collection.objects.link(sun)
    for name, loc, rot, lens in (('far', (N / 2 - 18, N / 2 - 18, 26), (math.radians(52), 0, math.radians(-45)), 40),
                                 ('near', (7, 3, 10), (math.radians(58), 0, math.radians(-30)), 35)):
        cam = bpy.data.objects.new(name, bpy.data.cameras.new(name)); cam.data.lens = lens
        cam.location = loc; cam.rotation_euler = rot; sc.collection.objects.link(cam); sc.camera = cam
        sc.render.filepath = os.path.join(PREVIEW, f'scene_{name}.png'); bpy.ops.render.render(write_still=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {}
    for key, (name, fn, seed) in TEXTURES.items():
        path = os.path.abspath(os.path.join(OUT, name + '.png'))
        if ONLY is None or key in ONLY:
            rgb = fn(np.random.default_rng(seed))
            save_png(path, rgb); print('saved', path)
        if os.path.exists(path): files[key] = path
    if PREVIEW: preview(files)


main()
