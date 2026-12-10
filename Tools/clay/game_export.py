"""
Игровая версия пластилиновой модели: из модели для рендера (сотни тысяч треугольников) делает облегчённые LOD0–LOD2,
запекает мелкие детали в текстуры (цвет и карта нормалей), выгружает FBX для Unity и рендерит сравнение.

Запуск (Blender 5.x, без окна):
    blender -b -P Tools/clay/game_export.py -- <папка вывода> <модель> [LOD0,LOD1,LOD2 в треугольниках] [размер текстуры]
                                                [выдвижение клетки,дальность луча]
Например: blender -b -P Tools/clay/game_export.py -- Assets/_Project/Art/Models/Clay 01_tree_pine 4000,1200,350 1024
Кусты из тонких листьев — с короткими лучами запекания: ... 04_bush 6000,2000 1024 0.015,0.04

Что выходит в папке: <имя>.fbx (объекты <имя>_LOD0.._LOD2 — Unity сам собирает из них LODGroup),
<имя>_albedo.png, <имя>_normal.png и <имя>_report.txt с числами.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ARGV = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.argv = ['x', '--', '/tmp/none', 'x']                    # forest.py читает свои аргументы при импорте
import bpy, bmesh, math
from mathutils import Vector
import forest, props, blocks

OUT = os.path.abspath(ARGV[0]) if ARGV else '/tmp/clay_game'
SLUG = ARGV[1] if len(ARGV) > 1 else '01_tree_pine'
TARGETS = [int(x) for x in (ARGV[2] if len(ARGV) > 2 else '4000,1200,350').split(',')]
TEX = int(ARGV[3]) if len(ARGV) > 3 else 1024
# запекание: насколько выдвигать «клетку» и как далеко искать исходник; у тонких листьев — мало, иначе лучи цепляют соседний лист
EXTRUSION, MAX_RAY = [float(x) for x in (ARGV[4] if len(ARGV) > 4 else '0.06,0.3').split(',')]
NAME = {'01_tree_pine': 'ClayPine', '02_tree_cedar': 'ClayCedar', '03_tree_birch': 'ClayBirch',
        '07_stump_pine': 'ClayPineStump', '08_stump_cedar': 'ClayCedarStump', '09_stump_birch': 'ClayBirchStump',
        '04_bush': 'ClayBush', '05_bush_picked': 'ClayBushPicked'}.get(SLUG, 'Clay_' + SLUG)


def find_build(slug):
    for mod in (forest, props, blocks):
        for s, n, b in mod.MODELS:
            if s == slug: return b
    raise SystemExit('нет модели ' + slug)


def tri_count(ob):
    dg = bpy.context.evaluated_depsgraph_get(); me = ob.evaluated_get(dg).to_mesh(); me.calc_loop_triangles()
    n = len(me.loop_triangles); ob.evaluated_get(dg).to_mesh_clear(); return n


def apply_all(ob):
    """Все модификаторы — в сетку."""
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear(); old = ob.data; ob.data = me
    if old.users == 0: bpy.data.meshes.remove(old)


def join(objs, name):
    for o in objs: apply_all(o)
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    objs[0].name = name; return objs[0]


def decimate_to(src, name, target):
    ob = src.copy(); ob.data = src.data.copy(); ob.name = name; bpy.context.collection.objects.link(ob)
    have = tri_count(ob)
    if have > target:
        d = ob.modifiers.new('dec', 'DECIMATE'); d.decimate_type = 'COLLAPSE'; d.ratio = target / have
        d.use_collapse_triangulate = True
        apply_all(ob)
    return ob


def smart_uv(ob):
    for o in bpy.context.view_layer.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.006, area_weight=0.6)
    bpy.ops.object.mode_set(mode='OBJECT')


def bake(high, low, kind, img):
    """Запекание с высокой сетки на низкую (selected → active)."""
    mat = low.data.materials[0]; nt = mat.node_tree
    node = nt.nodes.new('ShaderNodeTexImage'); node.image = img
    for n in nt.nodes: n.select = False
    node.select = True; nt.nodes.active = node
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 16
    sc.render.bake.use_selected_to_active = True; sc.render.bake.cage_extrusion = EXTRUSION; sc.render.bake.max_ray_distance = MAX_RAY
    sc.render.bake.margin = 8
    if kind == 'DIFFUSE':
        sc.render.bake.use_pass_direct = False; sc.render.bake.use_pass_indirect = False; sc.render.bake.use_pass_color = True
    for o in bpy.context.view_layer.objects: o.select_set(False)
    high.select_set(True); low.select_set(True); bpy.context.view_layer.objects.active = low
    bpy.ops.object.bake(type=kind)
    nt.nodes.remove(node)


def fill(img, rgba):
    img.pixels.foreach_set(list(rgba) * (img.size[0] * img.size[1]))


def tame_normals(img, min_z=0.55):
    """Нормали, отклонённые больше чем на ~57°, — промахи запекания (луч попал в соседний лист или изнанку):
    в игре они дают чёрные пятна. Такие пиксели заменяются плоской нормалью."""
    import array
    px = array.array('f', [0.0]) * (img.size[0] * img.size[1] * 4); img.pixels.foreach_get(px)
    bad = 0
    for i in range(0, len(px), 4):
        if px[i + 2] * 2 - 1 < min_z:
            px[i] = px[i + 1] = 0.5; px[i + 2] = 1.0; bad += 1
    img.pixels.foreach_set(px); print(f'REPORT нормали: выправлено {bad} пикселей')


def game_material(name, albedo, normal):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    ta = nt.nodes.new('ShaderNodeTexImage'); ta.image = albedo
    tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = normal; tn.image.colorspace_settings.name = 'Non-Color'
    nm = nt.nodes.new('ShaderNodeNormalMap')
    nt.links.new(ta.outputs['Color'], b.inputs['Base Color'])
    nt.links.new(tn.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.65
    if 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = 0.25
    return m


def main():
    os.makedirs(OUT, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True); forest.setup_render()
    forest.srand(sum(map(ord, SLUG)))
    objs = find_build(SLUG)(forest.clay_mat())
    objs = [o for o in objs if o.type == 'MESH']
    high_tris = sum(tri_count(o) for o in objs)
    high = join(objs, NAME + '_high')
    lod0 = decimate_to(high, NAME + '_LOD0', TARGETS[0])
    lod0.data.materials.clear(); bake_mat = bpy.data.materials.new('bake'); bake_mat.use_nodes = True; lod0.data.materials.append(bake_mat)
    smart_uv(lod0)
    # фон текстур — средний цвет модели и плоская нормаль: где запекание не нашло поверхность, не будет чёрных дыр
    ca = high.data.color_attributes.get('col'); avg = [0.0, 0.0, 0.0]
    if ca:
        n = len(ca.data); step = max(1, n // 5000); k = 0
        for i in range(0, n, step): c = ca.data[i].color; avg = [avg[j] + c[j] for j in range(3)]; k += 1
        avg = [x / max(1, k) for x in avg]
    albedo = bpy.data.images.new(NAME + '_albedo', TEX, TEX); fill(albedo, (*avg, 1))
    normal = bpy.data.images.new(NAME + '_normal', TEX, TEX); normal.colorspace_settings.name = 'Non-Color'; fill(normal, (0.5, 0.5, 1.0, 1))
    bake(high, lod0, 'DIFFUSE', albedo); bake(high, lod0, 'NORMAL', normal)
    tame_normals(normal)
    for img in (albedo, normal):
        img.filepath_raw = os.path.join(OUT, img.name + '.png'); img.file_format = 'PNG'; img.save()
    gm = game_material(NAME, albedo, normal)
    lod0.data.materials.clear(); lod0.data.materials.append(gm)
    lods = [lod0] + [decimate_to(lod0, f'{NAME}_LOD{i}', t) for i, t in enumerate(TARGETS[1:], 1)]
    # FBX: только LOD; Unity соберёт LODGroup по суффиксам _LOD0.._LOD2. Материал в FBX — без текстур: ссылки на них
    # встроенный импортёр Unity разрешает раньше нашего (ClayModelPostprocessor) и подставляет заглушку-куб.
    gm.name = NAME + '_preview'; plain = bpy.data.materials.new(NAME)
    for o in lods: o.data.materials.clear(); o.data.materials.append(plain)
    for o in bpy.context.view_layer.objects: o.select_set(o in lods)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, NAME + '.fbx'), use_selection=True, apply_unit_scale=True,
                             axis_forward='-Z', axis_up='Y', mesh_smooth_type='FACE', use_mesh_modifiers=True,
                             path_mode='STRIP', bake_space_transform=True)
    for o in lods: o.data.materials.clear(); o.data.materials.append(gm)
    rep = [f'{NAME} из {SLUG}', f'исходник (рендер): {high_tris} треугольников']
    for o in lods: rep.append(f'{o.name}: {tri_count(o)} треугольников')
    rep.append(f'текстуры: {TEX}×{TEX} albedo + normal')
    open(os.path.join(OUT, NAME + '_report.txt'), 'w').write('\n'.join(rep) + '\n')
    print('\n'.join('REPORT ' + r for r in rep))
    # сравнение для глаз: исходник и каждый LOD в одной студии
    if os.environ.get('CLAY_COMPARE'):
        cmp_dir = os.environ['CLAY_COMPARE']; os.makedirs(cmp_dir, exist_ok=True)
        allobs = [high] + lods
        for show in allobs:
            for o in allobs: o.hide_render = (o is not show)
            for o in bpy.data.objects:
                if o.name in ('root',): pass
            forest.studio([show]) if 'root' not in bpy.data.objects else None
            root = bpy.data.objects['root']
            for o in allobs:
                if o.parent is None: o.parent = root; o.matrix_parent_inverse = root.matrix_world.inverted()
            sc = bpy.context.scene; sc.cycles.samples = forest.SAMPLES; sc.render.resolution_x = sc.render.resolution_y = forest.SIZE
            for ang in (0, 90):
                root.rotation_euler.z = math.radians(ang)
                sc.render.filepath = os.path.join(cmp_dir, f'{show.name}_a{ang:03d}.png'); bpy.ops.render.render(write_still=True)
            root.rotation_euler.z = 0


main()
