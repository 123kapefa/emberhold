using System.Collections.Generic;
using Emberhold.Gameplay.Enemies;
using Emberhold.Gameplay.Lighting;
using Emberhold.Gameplay.Trees;
using Emberhold.Gameplay.Workers;
using Emberhold.World;
using Emberhold.World.Bushes;
using Emberhold.World.Editing;
using Emberhold.World.Items;
using Emberhold.World.Trees;
using Emberhold.World.Voxels;
using UnityEngine;
using Keys = Emberhold.Gameplay.Settings.KeyBindings;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;

namespace Emberhold.Gameplay.Building
{
    public enum BlockTool
    {
        Dig,
        Remove,
        Build,
        /// <summary>Чертёж: блок ставят рабочие, принеся ресурс.</summary>
        Blueprint,
        /// <summary>Приказ копать: блок выкапывают рабочие. По дереву — приказ рубить, по кусту — собрать траву (#88).</summary>
        DigOrder,
        /// <summary>Поддон 2×2 для ресурсов: ставится сразу и бесплатно, повторный клик убирает.</summary>
        Pallet,
        /// <summary>Чертёж костра: рабочие приносят поленья и ставят новый костёр на блок под курсором.</summary>
        Campfire,
        /// <summary>Без инструмента (Esc или 0; Esc снимает инструмент через паузу, #182): ЛКМ только бьёт ползунов и ничего не меняет в мире.</summary>
        None,
        /// <summary>Зона рубки (8, #167): круг, в котором рабочие рубят все деревья и корчуют пни; клик по зоне открывает её панель.</summary>
        ChopZone,
        /// <summary>
        /// Зона копки (9, #136, #169): протяжкой ЛКМ — прямоугольник, который рабочие выравнивают до уровня (по умолчанию на
        /// блок ниже того, с которого начали): выкапывают выше, наращивают ниже; режим — в панели. Клик по зоне открывает панель.
        /// </summary>
        DigZone,
        /// <summary>Зона сбора (H, #88): круг, в котором рабочие собирают траву с кустов; деревья не трогает. Клик по зоне открывает панель.</summary>
        GatherZone,
    }

    /// <summary>
    /// Правка мира мышью: подсвечивает блок под курсором, ЛКМ применяет текущий инструмент.
    /// 1 — «Копать»: каждый клик снимает с блока ХП (прочность — в BlockDurability), появляются трещины,
    /// а когда ХП кончились, блок исчезает целиком;
    /// 2 — «Убрать» сразу; 3 — «Строить» сразу: блок встаёт за гранью под курсором, рядом виден его предпросмотр.
    /// 4 — «Чертёж» и 5 — «Поручить копать»: то же самое делают рабочие (<see cref="WorkerCrew"/>);
    /// клик инструментом 5 по дереву поручает его срубить, по зелёному кусту — собрать траву (#88); повторный клик по тому же
    /// месту снимает чертёж или приказ.
    /// 6 — «Поддон»: ставит поддон 2×2 на землю под курсором (блок под курсором — его ближний угол) или убирает стоящий там.
    /// 7 — «Костёр»: чертёж костра на блоке под курсором (клетка над ним должна быть в свету); строят его рабочие.
    /// 8 — «Зона рубки»: клик по земле в свету ставит круг, в котором рабочие рубят деревья и корчуют пни, клик по зоне
    /// выбирает её (панель зоны: радиус, уровень, число людей); [ и ] — радиус выбранной зоны или будущей.
    /// 9 — «Зона копки»: зажать ЛКМ на блоке в свету и протянуть — прямоугольник, который рабочие выравнивают до
    /// уровня (на блок ниже начального); клик по зоне выбирает её (панель: режим, длина, ширина, верх, уровень, низ, приоритет, люди);
    /// [ и ] — уровень выбранной зоны.
    /// H — «Зона сбора» (#88): как зона рубки, но рабочие собирают траву с кустов в круге, деревья не трогают.
    /// Esc или 0 — без инструмента: блоки не подсвечиваются, ЛКМ только бьёт ползунов (<see cref="CrawlerStrike"/>).
    /// Щелчок по ползуну или рядом с ним бьёт его в любом инструменте, блок за ним не меняется.
    /// При стройке и чертеже G — следующая форма, T — материал, щелчок ПКМ — поворот, [ и ] — высота полублока.
    /// ПКМ с перетаскиванием по-прежнему вращает камеру: поворот блока срабатывает, только если мышь
    /// между нажатием и отпусканием почти не сдвинулась. Камера занимает ПКМ (удержание), СКМ, колесо
    /// и WASD/QE/RF. Ввод берётся из карты «Building» в EmberholdControls.
    /// Править можно только внутри света (BuildZone); снаружи рамка другого цвета и клик даёт подсказку.
    /// После каждой правки блоки, потерявшие опору, падают (<see cref="BlockStability"/>);
    /// видимое падение рисует <see cref="BlockFallView"/> по событию <see cref="BlocksFell"/>.
    /// </summary>
    public sealed class BlockEditController : MonoBehaviour
    {
        private const string ActionMapName = "Building";
        private static readonly int BaseColorId = Shader.PropertyToID("_BaseColor");

        [SerializeField] private BlockEditSettings settings;
        [SerializeField] private VoxelWorldView worldView;
        [SerializeField] private BlockDurabilityTable durability;
        [Tooltip("Камера, из которой пускаем луч. Если пусто — Camera.main.")]
        [SerializeField] private UnityEngine.Camera targetCamera;
        [Tooltip("Если пусто — проектные действия (InputSystem.actions).")]
        [SerializeField] private InputActionAsset actions;
        [Tooltip("Материал рамки подсветки (Unlit, цвет задаётся из настроек).")]
        [SerializeField] private Material outlineMaterial;
        [Tooltip("Зона застройки из источников света. Если пусто — править можно везде (песочницы).")]
        [SerializeField] private BuildZone buildZone;
        [Tooltip("Рабочие для чертежей и приказов копать. Если пусто — инструменты 4 и 5 недоступны (песочницы).")]
        [SerializeField] private WorkerCrew workers;
        [Tooltip("Лес: инструмент 5 по дереву поручает его срубить. Если пусто — деревья не выбираются.")]
        [SerializeField] private ForestView forest;

        private InputActionMap map;
        private InputAction point;
        private InputAction use;
        private InputAction toolDig;
        private InputAction toolRemove;
        private InputAction toolBuild;
        private InputAction toolBlueprint;
        private InputAction toolDigOrder;
        private InputAction toolPallet;
        private InputAction toolCampfire;
        private InputAction toolChopZone;
        private InputAction toolDigZone;
        private InputAction toolGatherZone;
        private InputAction startZone;
        private Vector3Int digZoneDragTo;
        private InputAction toolNone;
        private InputAction raisePriority;
        private InputAction nextForm;
        private InputAction nextMaterial;
        private InputAction rotate;
        private InputAction slabHigher;
        private InputAction slabLower;
        // Камера: пока игрок крутит или тащит её, ЛКМ не должна копать то, что проносится под курсором.
        private InputAction cameraOrbitHold;
        private InputAction cameraPanHold;

        private readonly List<Vector3> outlineVertices = new();
        private readonly List<int> outlineIndices = new();
        private MaterialPropertyBlock outlineProperties;
        private GameObject outline;
        private MeshRenderer outlineRenderer;
        private Mesh outlineMesh;
        private (FormBox extent, Vector3Int face)? outlineShape;

        private readonly List<Vector3> crackVertices = new();
        private readonly List<int> crackIndices = new();
        private MaterialPropertyBlock crackProperties;
        private GameObject cracks;
        private MeshRenderer cracksRenderer;
        private Mesh cracksMesh;
        private int cracksVersion = -1;
        private int cracksHiddenVersion = -1;
        private float blockedMessageUntil = float.NegativeInfinity;
        private string blockedMessage = DarkDigMessage;
        private const string DarkDigMessage = "Темно, сюда не копать";
        private const string DarkBuildMessage = "Темно, здесь не построить";
        private const string UnbreakableMessage = "Не копается";
        private const string StumpMessage = "Мешает пень: сначала выкорчуй его (инструмент 5)";
        private const string BushMessage = "Мешает куст: выкопай землю под ним";
        private const string BareBushMessage = "Куст голый: трава ещё не отросла";
        private const string PalletBlockedMessage = "Поддону нужна ровная свободная площадка 2 на 2 в свете костра";

        private BlockGhost ghost;
        private Vector2 rotatePressPosition;
        private BlockPlacement.Plan? plan;
        private readonly List<BlockFall> falls = new();

        public BlockTool Tool { get; set; } = BlockTool.Dig;

        /// <summary>Блок под курсором в этом кадре, если он есть.</summary>
        public BlockHit? Hovered { get; private set; }

        /// <summary>Дерево под курсором при инструменте 5, если оно ближе блока.</summary>
        public TreeStand HoveredTree { get; private set; }

        /// <summary>Пень под курсором при инструменте 5, если он ближе блока и дерева.</summary>
        public TreeStump HoveredStump { get; private set; }

        /// <summary>Куст под курсором при инструменте 5 или H (#88), если он ближе блока, дерева и пня.</summary>
        public Bush HoveredBush { get; private set; }

        /// <summary>Что ставит инструмент «Строить».</summary>
        public BuildSelection Selection { get; } = new();

        /// <summary>Куда и что встанет при клике инструментом «Строить», если ставить есть куда.</summary>
        public BlockPlacement.Plan? Plan => plan;

        /// <summary>Урон начатых блоков. Рабочие потом будут копать через него же.</summary>
        public BlockDamage Damage { get; private set; }

        /// <summary>Проверка опоры после правок; разрушения от врагов потом пойдут через неё же.</summary>
        public BlockStability Stability { get; } = new();

        /// <summary>Блоки, упавшие после последней правки.</summary>
        public IReadOnlyList<BlockFall> LastFalls => falls;

        /// <summary>После правки упали блоки без опоры (тот же список, что <see cref="LastFalls"/>). Мир уже изменён.</summary>
        public event System.Action<IReadOnlyList<BlockFall>> BlocksFell;

        /// <summary>Правка изменила блок в этой клетке (до проверки опоры и <see cref="BlocksFell"/>).</summary>
        public event System.Action<Vector3Int> BlockChanged;

        private void Awake()
        {
            if (settings == null || worldView == null || durability == null)
            {
                Debug.LogError("[BlockEdit] Не назначены BlockEditSettings, VoxelWorldView или BlockDurability.", this);
                enabled = false;
                return;
            }

            Damage = new BlockDamage(durability);

            if (targetCamera == null)
                targetCamera = UnityEngine.Camera.main;
            (outline, outlineMesh, outlineRenderer) = CreateLineObject("Block Outline");
            outlineProperties = new MaterialPropertyBlock();
            (cracks, cracksMesh, cracksRenderer) = CreateLineObject("Block Cracks");
            crackProperties = new MaterialPropertyBlock();
            ghost = new BlockGhost();
        }

        private void OnEnable()
        {
            if (Damage == null)
            {
                enabled = false;
                return;
            }

            var asset = actions != null ? actions : InputSystem.actions;
            map = asset != null ? asset.FindActionMap(ActionMapName) : null;
            if (map == null)
            {
                Debug.LogError($"[BlockEdit] Нет карты ввода «{ActionMapName}».", this);
                enabled = false;
                return;
            }

            point = map.FindAction("Point", true);
            use = map.FindAction("Use", true);
            toolDig = map.FindAction("ToolDig", true);
            toolRemove = map.FindAction("ToolRemove", true);
            toolBuild = map.FindAction("ToolBuild", true);
            toolBlueprint = map.FindAction("ToolBlueprint", true);
            toolDigOrder = map.FindAction("ToolDigOrder", true);
            toolPallet = map.FindAction("ToolPallet", true);
            toolCampfire = map.FindAction("ToolCampfire");
            toolChopZone = map.FindAction("ToolChopZone");
            toolDigZone = map.FindAction("ToolDigZone");
            toolGatherZone = map.FindAction("ToolGatherZone");
            startZone = map.FindAction("StartZone");
            toolNone = map.FindAction("ToolNone");
            raisePriority = map.FindAction("RaisePriority");
            nextForm = map.FindAction("NextForm", true);
            nextMaterial = map.FindAction("NextMaterial", true);
            rotate = map.FindAction("Rotate", true);
            slabHigher = map.FindAction("SlabHigher", true);
            slabLower = map.FindAction("SlabLower", true);
            cameraOrbitHold = asset.FindAction("Camera/OrbitHold");
            cameraPanHold = asset.FindAction("Camera/PanHold");
            map.Enable();
        }

        private void OnDisable()
        {
            map?.Disable();
            map = null;
            Hovered = null;
            plan = null;
            if (outline != null)
                outline.SetActive(false);
            ghost?.Hide();
        }

        private void OnDestroy()
        {
            Destroy(outlineMesh);
            Destroy(outline);
            Destroy(cracksMesh);
            Destroy(cracks);
            ghost?.Destroy();
        }

        private void Update()
        {
            if (map == null || targetCamera == null || worldView.World == null)
                return;

            if (toolDig.WasPressedThisFrame())
                Tool = BlockTool.Dig;
            if (toolRemove.WasPressedThisFrame())
                Tool = BlockTool.Remove;
            if (toolBuild.WasPressedThisFrame())
                Tool = BlockTool.Build;
            if (workers != null && toolBlueprint.WasPressedThisFrame())
                Tool = BlockTool.Blueprint;
            if (workers != null && toolDigOrder.WasPressedThisFrame())
                Tool = BlockTool.DigOrder;
            if (workers != null && toolPallet.WasPressedThisFrame())
                Tool = BlockTool.Pallet;
            if (workers != null && workers.BuildsCampfires && toolCampfire != null && toolCampfire.WasPressedThisFrame())
                Tool = BlockTool.Campfire;
            if (workers != null && workers.HasForest && toolChopZone != null && toolChopZone.WasPressedThisFrame())
                Tool = BlockTool.ChopZone;
            if (workers != null && toolDigZone != null && toolDigZone.WasPressedThisFrame())
                Tool = BlockTool.DigZone;
            if (workers != null && workers.HasForest && toolGatherZone != null && toolGatherZone.WasPressedThisFrame())
                Tool = BlockTool.GatherZone;
            if (toolNone != null && toolNone.WasPressedThisFrame())
                Tool = BlockTool.None;
            if (Tool != BlockTool.DigZone)
                DigZoneDragFrom = null;
            if (PlacesBlocks)
                ReadBuildInput();
            if (IsZoneTool)
                ReadZoneInput();
            // Enter, пока открыта панель черновика зоны, — «Начать».
            if (IsZoneTool && startZone != null && startZone.WasPressedThisFrame()
                && workers != null && workers.SelectedZone is { IsDraft: true } draft)
                workers.StartZone(draft);

            HoveredTree = PickTree(point.ReadValue<Vector2>());
            HoveredStump = HoveredTree == null ? PickStump(point.ReadValue<Vector2>()) : null;
            HoveredBush = HoveredTree == null && HoveredStump == null ? PickBush(point.ReadValue<Vector2>()) : null;
            Hovered = Tool != BlockTool.None && HoveredTree == null && HoveredStump == null && HoveredBush == null
                ? Pick(point.ReadValue<Vector2>()) : null;
            UpdatePlan();
            // Ручки выбранной зоны забирают клик и протяжку раньше мира.
            if (IsZoneTool && workers != null && DigZoneDragFrom == null
                && workers.UpdateZoneHandles(targetCamera, point.ReadValue<Vector2>(), use.WasPressedThisFrame() && !IsCameraDragging(), use.IsPressed()))
            {
                // Ручку тянут: ни постановки блоков, ни новой зоны.
            }
            else if (use.WasPressedThisFrame() && raisePriority != null && raisePriority.IsPressed() && !IsCameraDragging() && !IsStrikingCrawler()
                && HoveredOrderCell() is { } orderCell && RaisePriority(orderCell))
            {
                // Shift+ЛКМ по своему приказу поднял его уровень; по пустому месту Shift+ЛКМ ставит как обычный клик.
            }
            else if (Tool == BlockTool.DigZone)
            {
                UpdateDigZoneDrag();
            }
            else if (HoveredTree is { } tree && use.WasPressedThisFrame() && !IsCameraDragging() && !IsStrikingCrawler())
            {
                if (!UseOnTree(tree))
                    ShowBlockedMessage(DarkDigMessage);
            }
            else if (HoveredStump is { } stump && use.WasPressedThisFrame() && !IsCameraDragging() && !IsStrikingCrawler())
            {
                if (!UseOnStump(stump))
                    ShowBlockedMessage(DarkDigMessage);
            }
            else if (HoveredBush is { } bush && use.WasPressedThisFrame() && !IsCameraDragging() && !IsStrikingCrawler())
            {
                if (!UseOnBush(bush))
                    ShowBlockedMessage(Tool == BlockTool.DigOrder && !bush.IsGrown && CanEdit(bush.Cell) ? BareBushMessage : DarkDigMessage);
            }
            else if (Hovered is { } gatherHit && Tool == BlockTool.GatherZone && use.WasPressedThisFrame() && !IsCameraDragging()
                     && !IsStrikingCrawler())
            {
                if (ApplyGatherZone(gatherHit) == null)
                    ShowBlockedMessage(DarkDigMessage);
            }
            else if (Hovered is { } zoneHit && Tool == BlockTool.ChopZone && use.WasPressedThisFrame() && !IsCameraDragging()
                     && !IsStrikingCrawler())
            {
                if (ApplyChopZone(zoneHit) == null)
                    ShowBlockedMessage(DarkDigMessage);
            }
            else if (Hovered is { } palletHit && Tool == BlockTool.Pallet && use.WasPressedThisFrame() && !IsCameraDragging()
                     && !IsStrikingCrawler())
            {
                if (!ApplyPallet(palletHit))
                    ShowBlockedMessage(PalletBlockedMessage);
            }
            else if (Hovered is { } hit && use.WasPressedThisFrame() && !IsCameraDragging() && !IsStrikingCrawler())
            {
                if (IsUnbreakable(hit))
                    ShowBlockedMessage(UnbreakableMessage);
                else if (IsHeldByStump(hit))
                    ShowBlockedMessage(HeldMessage(hit));
                else if (!CanApply(hit))
                    ShowBlockedMessage(DarkMessage);
                Apply(hit);
                // Блок мог исчезнуть или появиться: рамка и предпросмотр должны сразу показать новое состояние.
                Hovered = worldView.World.GetBlock(hit.Block).IsAir ? null : hit;
                UpdatePlan();
            }

            // Блок могли убрать не копанием (инструмент «Убрать», потом рабочие): его урон больше не нужен.
            Damage.ForgetMissing(worldView.World);
            UpdateOutline();
            UpdateGhost();
            UpdateCracks();
        }

        private void ReadBuildInput()
        {
            if (nextForm.WasPressedThisFrame())
                Selection.NextForm();
            if (nextMaterial.WasPressedThisFrame())
                Selection.NextMaterial();
            // Щелчок ПКМ — поворот; если мышь заметно сдвинулась, это было вращение камеры.
            var pointer = point.ReadValue<Vector2>();
            if (rotate.WasPressedThisFrame())
                rotatePressPosition = pointer;
            if (rotate.WasReleasedThisFrame()
                && (pointer - rotatePressPosition).sqrMagnitude <= settings.RotateClickMaxDrag * settings.RotateClickMaxDrag)
                Selection.Rotate();
            if (slabHigher.WasPressedThisFrame())
                Selection.SlabHeight++;
            if (slabLower.WasPressedThisFrame())
                Selection.SlabHeight--;
        }

        private void UpdatePlan()
        {
            plan = null;
            if (PlacesBlocks && Hovered is { } hit
                && BlockPlacement.TryPlan(worldView.World, hit, Selection.Block, out var p))
                plan = p;
        }

        /// <summary>Инструмент ставит зону: рубки, копки или сбора.</summary>
        private bool IsZoneTool => Tool is BlockTool.ChopZone or BlockTool.DigZone or BlockTool.GatherZone;

        /// <summary>Инструмент ставит блок по плану постановки: сразу или чертежом.</summary>
        private bool PlacesBlocks => Tool is BlockTool.Build or BlockTool.Blueprint;

        private bool IsCameraDragging() =>
            (cameraOrbitHold != null && cameraOrbitHold.IsPressed()) || (cameraPanHold != null && cameraPanHold.IsPressed());

        /// <summary>
        /// Щелчок пришёлся по ползуну или рядом с ним (его бьёт CrawlerStrike), по кнопкам спаунера или по панели зоны рубки:
        /// блок за ними не трогаем.
        /// </summary>
        private bool IsStrikingCrawler()
        {
            var pointer = point.ReadValue<Vector2>();
            return CrawlerSpawner.IsOverButtons(pointer) || workers != null && workers.IsOverZonePanel(pointer)
                || Crawler.TryPickNear(targetCamera, pointer, settings.MaxRayDistance, Crawler.PickRadiusScreenFraction * Screen.height, out _);
        }

        /// <summary>
        /// Применить текущий инструмент к блоку; вне света ничего не делает, кроме снятия чертежа или приказа. Возвращает true, если мир изменился
        /// (блок убран или поставлен) или поставлен либо снят чертёж или приказ копать.
        /// Меш перестроит VoxelWorldView в LateUpdate этого кадра.
        /// </summary>
        public bool Apply(BlockHit hit)
        {
            falls.Clear();
            if (IsUnbreakable(hit) || IsHeldByStump(hit) || !CanApply(hit))
                return false;

            Vector3Int changed;
            switch (Tool)
            {
                case BlockTool.Dig:
                    if (!Damage.Hit(worldView.World, hit.Block, settings.HitDamage))
                        return false;
                    changed = hit.Block;
                    break;
                case BlockTool.Remove:
                    if (!BlockEdits.Remove(worldView.World, hit.Block))
                        return false;
                    changed = hit.Block;
                    break;
                case BlockTool.Build:
                    if (!BlockPlacement.TryPlan(worldView.World, hit, Selection.Block, out var p))
                        return false;
                    BlockPlacement.Apply(worldView.World, p);
                    // Досыпанный блок начинает с целой прочностью.
                    Damage.Forget(p.Cell);
                    changed = p.Cell;
                    break;
                case BlockTool.Blueprint:
                    return workers != null && BlockPlacement.TryPlan(worldView.World, hit, Selection.Block, out var blueprint)
                        && workers.ToggleBlueprint(blueprint);
                case BlockTool.DigOrder:
                    return workers != null && workers.ToggleDig(hit.Block);
                case BlockTool.Pallet:
                    return ApplyPallet(hit);
                case BlockTool.Campfire:
                    return workers != null && workers.ToggleCampfire(hit.Block + Vector3Int.up);
                default:
                    return false;
            }

            OnWorldChanged(changed);
            return true;
        }

        /// <summary>
        /// Shift+ЛКМ: поднять уровень приказа в клетке по кругу (обычный → высокий → срочный → обычный). Срабатывает
        /// только на приказ своего инструмента (чертёж — 4, копать, рубить и корчевать — 5, костёр — 7), в свету и в темноте.
        /// true — уровень сменился.
        /// </summary>
        public bool RaisePriority(Vector3Int cell)
        {
            var order = workers != null ? workers.Orders.At(cell) : null;
            return IsOwnOrder(order) && workers.Orders.RaisePriority(order);
        }

        /// <summary>Клетка, где под курсором может стоять приказ текущего инструмента: дерево, пень или клетка блока.</summary>
        private Vector3Int? HoveredOrderCell()
        {
            if (HoveredTree is { } tree)
                return tree.Cell;
            if (HoveredStump is { } stump)
                return stump.Cell;
            if (HoveredBush is { } bush)
                return bush.Cell;
            return Hovered is { } hit ? TargetCell(hit) : (Vector3Int?)null;
        }

        /// <summary>Приказ ставит и снимает текущий инструмент.</summary>
        private bool IsOwnOrder(WorkOrder order) =>
            order != null && (Tool == BlockTool.Blueprint && order.Kind == WorkKind.Build
                              || Tool == BlockTool.DigOrder && order.Kind is WorkKind.Dig or WorkKind.Chop or WorkKind.Gather
                              || Tool == BlockTool.Campfire && order.Kind == WorkKind.Campfire);

        /// <summary>
        /// Инструмент H по земле (#88): выбрать зону сбора, в которую попадает клетка над блоком, или поставить там новую —
        /// только в свету. Возвращает выбранную зону; null — ничего не вышло (темно или нет леса).
        /// </summary>
        public GatherZone ApplyGatherZone(BlockHit hit) => ApplyGatherZone(hit.Block + Vector3Int.up);

        /// <summary>Инструмент H по клетке над землёй (в том числе по клетке куста): выбрать зону сбора или поставить новую.</summary>
        private GatherZone ApplyGatherZone(Vector3Int cell)
        {
            if (workers == null)
                return null;
            if (workers.Zones.At(cell, WorkKind.Gather) == null && !CanEdit(cell))
                return null;
            return workers.PlaceOrSelectGatherZone(cell);
        }

        /// <summary>
        /// Инструмент 8 по земле: выбрать зону рубки, в которую попадает клетка над блоком, или поставить там новую — только
        /// в свету. Возвращает выбранную зону; null — ничего не вышло (темно или нет леса).
        /// </summary>
        public ChopZone ApplyChopZone(BlockHit hit) => ApplyChopZone(hit.Block + Vector3Int.up);

        /// <summary>Инструмент 8 по клетке над землёй (в том числе по клетке дерева или пня): выбрать зону или поставить новую.</summary>
        private ChopZone ApplyChopZone(Vector3Int cell)
        {
            if (workers == null)
                return null;
            if (workers.Zones.At(cell, WorkKind.Chop) == null && !CanEdit(cell))
                return null;
            return workers.PlaceOrSelectZone(cell);
        }

        /// <summary>Начало протяжки зоны копки: блок, на котором зажали ЛКМ инструментом 9; null — протяжки нет.</summary>
        public Vector3Int? DigZoneDragFrom { get; private set; }

        /// <summary>
        /// Инструмент 9: зона копки на прямоугольник между столбцами блоков from и to с уровнем на блок ниже from, или
        /// выбрать зону копки в столбце from, если протяжки не было. Начало должно быть в свету. Null — ничего не вышло.
        /// </summary>
        public LevelZone ApplyDigZone(Vector3Int from, Vector3Int to)
        {
            if (workers == null)
                return null;
            var selects = from.x == to.x && from.z == to.z && workers.Zones.At(from, WorkKind.Dig) != null;
            if (!selects && !CanEdit(from))
                return null;
            return workers.PlaceOrSelectLevelZone(from, to);
        }

        /// <summary>
        /// Протяжка ЛКМ инструментом 9: нажатие в зоне копки выбирает её, нажатие на блок в свету начинает прямоугольник,
        /// отпускание ставит зону от начального блока до последнего блока под курсором.
        /// </summary>
        private void UpdateDigZoneDrag()
        {
            // Под деревом или пнём луч блока не ищется: берём блок земли, на котором они стоят.
            var under = DigZoneBlockUnderPointer();
            if (use.WasPressedThisFrame() && under is { } block && !IsCameraDragging() && !IsStrikingCrawler())
            {
                if (workers != null && workers.Zones.At(block, WorkKind.Dig) is { } zone)
                    workers.SelectedZone = zone;
                else if (!CanEdit(block))
                    ShowBlockedMessage(DarkDigMessage);
                else
                {
                    DigZoneDragFrom = block;
                    digZoneDragTo = block;
                }
                return;
            }
            if (DigZoneDragFrom is not { } from)
                return;
            if (under is { } over)
                digZoneDragTo = over;
            if (use.IsPressed())
                return;
            DigZoneDragFrom = null;
            ApplyDigZone(from, digZoneDragTo);
        }

        /// <summary>Блок под курсором для зоны копки: найденный лучом, а над деревом или пнём — блок, на котором они стоят.</summary>
        private Vector3Int? DigZoneBlockUnderPointer()
        {
            if (Hovered is { } hit)
                return hit.Block;
            if (HoveredTree is { } tree)
                return tree.Cell + Vector3Int.down;
            if (HoveredStump is { } stump)
                return stump.Cell + Vector3Int.down;
            return null;
        }

        /// <summary>
        /// ЛКМ по дереву текущим инструментом: зона рубки (8) ставится или выбирается в его клетке, остальные — как
        /// <see cref="ApplyToTree"/>. true — что-то сделано.
        /// </summary>
        public bool UseOnTree(TreeStand tree) =>
            Tool == BlockTool.ChopZone ? tree != null && ApplyChopZone(tree.Cell) != null : ApplyToTree(tree);

        /// <summary>ЛКМ по пню текущим инструментом: как <see cref="UseOnTree"/>, но по пню.</summary>
        public bool UseOnStump(TreeStump stump) =>
            Tool == BlockTool.ChopZone ? stump != null && ApplyChopZone(stump.Cell) != null : ApplyToStump(stump);

        /// <summary>ЛКМ по кусту: зона сбора (H) ставится или выбирается в его клетке, инструмент 5 — как <see cref="ApplyToBush"/>.</summary>
        public bool UseOnBush(Bush bush) =>
            Tool == BlockTool.GatherZone ? bush != null && ApplyGatherZone(bush.Cell) != null : ApplyToBush(bush);

        /// <summary>
        /// [ и ] при инструменте 8, 9 или H: радиус выбранной зоны-круга или уровень выбранной зоны копки; если зона не выбрана —
        /// радиус будущей зоны рубки или сбора.
        /// </summary>
        private void ReadZoneInput()
        {
            var step = (slabHigher.WasPressedThisFrame() ? 1 : 0) - (slabLower.WasPressedThisFrame() ? 1 : 0);
            if (step == 0 || workers == null)
                return;
            if (workers.SelectedZone is CircleZone zone)
                workers.Zones.SetRadius(zone, zone.Radius + step, workers.Orders);
            else if (workers.SelectedZone is LevelZone level)
                workers.Zones.SetLevel(level, Mathf.Max(0, level.Level + step), workers.Orders);
            else if (Tool is BlockTool.ChopZone or BlockTool.GatherZone)
                workers.NewZoneRadius = Mathf.Clamp(workers.NewZoneRadius + step, CircleZone.MinRadius, CircleZone.MaxRadius);
        }

        /// <summary>
        /// Инструмент 6 по земле: убрать поддон, стоящий над блоком под курсором, или поставить новый, у которого
        /// этот блок — пол ближнего угла. Ставить можно, только если вся площадка в свете; убрать — везде.
        /// true — поддон поставлен или убран.
        /// </summary>
        public bool ApplyPallet(BlockHit hit)
        {
            if (workers == null || workers.Pallets == null)
                return false;
            var origin = hit.Block + Vector3Int.up;
            if (workers.Pallets.At(origin) is { } existing)
                return workers.RemovePallet(existing);
            return PalletAllowed(origin) && workers.TogglePallet(origin);
        }

        /// <summary>Все клетки площадки поддона с углом origin освещены и на них нет пней и кустов.</summary>
        private bool PalletAllowed(Vector3Int origin)
        {
            for (var dz = 0; dz < Pallet.Size; dz++)
            for (var dx = 0; dx < Pallet.Size; dx++)
            {
                var cell = origin + new Vector3Int(dx, 0, dz);
                if (!CanEdit(cell) || forest != null && forest.Forest is { } trees && (trees.StumpAt(cell) != null || trees.Thicket.BlocksPlace(cell)))
                    return false;
            }
            return true;
        }

        /// <summary>
        /// Инструмент 5 по дереву: поручить срубить или снять приказ. Поручить можно только в свете, снять — везде.
        /// true — приказ поставлен или снят.
        /// </summary>
        public bool ApplyToTree(TreeStand tree)
        {
            if (workers == null || tree == null || Tool != BlockTool.DigOrder)
                return false;
            var order = workers.Orders.At(tree.Cell);
            if (!CanEdit(tree.Cell) && order is not { Kind: WorkKind.Chop })
                return false;
            return workers.ToggleChop(tree);
        }

        /// <summary>Инструмент 5 по пню: поручить выкорчевать или снять приказ. Поручить можно только в свете, снять — везде.</summary>
        public bool ApplyToStump(TreeStump stump)
        {
            if (workers == null || stump == null || Tool != BlockTool.DigOrder)
                return false;
            var order = workers.Orders.At(stump.Cell);
            if (!CanEdit(stump.Cell) && order is not { Kind: WorkKind.Chop })
                return false;
            return workers.ToggleUproot(stump);
        }

        /// <summary>
        /// Инструмент 5 по кусту (#88): поручить собрать траву или снять приказ. Поручить можно только в свете и только по зелёному
        /// кусту (голый ждёт отрастания), снять — везде. true — приказ поставлен или снят.
        /// </summary>
        public bool ApplyToBush(Bush bush)
        {
            if (workers == null || bush == null || Tool != BlockTool.DigOrder)
                return false;
            var order = workers.Orders.At(bush.Cell);
            if (!CanEdit(bush.Cell) && order is not { Kind: WorkKind.Gather })
                return false;
            return workers.ToggleGather(bush);
        }

        /// <summary>
        /// Блок в клетке поставили или убрали (игрок или рабочий): сообщить виду, уронить блоки без опоры
        /// вместе с их уроном и показать падение. Результат — в <see cref="LastFalls"/>.
        /// </summary>
        public void OnWorldChanged(Vector3Int changed)
        {
            falls.Clear();
            BlockChanged?.Invoke(changed);
            // Блоки без опоры падают, их урон падает вместе с ними.
            if (Stability.Settle(worldView.World, changed, falls) > 0)
            {
                Damage.Move(falls);
                BlocksFell?.Invoke(falls);
            }
        }

        private void ShowBlockedMessage(string message)
        {
            blockedMessage = message;
            blockedMessageUntil = Time.unscaledTime + settings.BlockedMessageSeconds;
        }

        /// <summary>Инструмент убирает блоки (копать, убрать, поручить копать), а блок под курсором — скала или коренная порода.</summary>
        private bool IsUnbreakable(BlockHit hit) =>
            Tool is BlockTool.Dig or BlockTool.Remove or BlockTool.DigOrder
            && !BlockMaterials.IsBreakable(worldView.World.GetBlock(hit.Block).Material);

        /// <summary>
        /// Клетку, которую меняет инструмент, держит пень или куст: в ней пень или куст (не поставить) или пень на ней (не выкопать).
        /// </summary>
        private bool IsHeldByStump(BlockHit hit) =>
            Tool is not (BlockTool.Pallet or BlockTool.ChopZone or BlockTool.DigZone or BlockTool.GatherZone) && forest != null
            && forest.Forest is { } trees && trees.BlocksEdit(TargetCell(hit));

        /// <summary>Чем держится клетка (<see cref="IsHeldByStump"/>): подсказка про куст или про пень.</summary>
        private string HeldMessage(BlockHit hit) =>
            forest != null && forest.Forest is { } trees && trees.Thicket.BlocksPlace(TargetCell(hit)) ? BushMessage : StumpMessage;

        /// <summary>
        /// Ячейка, которую меняет текущий инструмент: при стройке — куда встанет блок, у костра — клетка над блоком
        /// под курсором, иначе — блок под курсором.
        /// </summary>
        private Vector3Int TargetCell(BlockHit hit)
        {
            if (Tool is BlockTool.Campfire or BlockTool.ChopZone or BlockTool.GatherZone)
                return hit.Block + Vector3Int.up;
            return PlacesBlocks && BlockPlacement.TryPlan(worldView.World, hit, Selection.Block, out var p) ? p.Cell : hit.Block;
        }

        /// <summary>
        /// Инструмент можно применить: клетка в свете. Чертёж или приказ, оставшийся в темноте (костёр погас
        /// или сжался), снять можно и там.
        /// </summary>
        private bool CanApply(BlockHit hit)
        {
            var cell = TargetCell(hit);
            if (CanEdit(cell))
                return true;
            var order = workers != null ? workers.Orders.At(cell) : null;
            return order != null && (Tool == BlockTool.Blueprint && order.Kind == WorkKind.Build
                                     || Tool == BlockTool.DigOrder && order.Kind == WorkKind.Dig
                                     || Tool == BlockTool.Campfire && order.Kind == WorkKind.Campfire);
        }

        /// <summary>
        /// Блок освещён (свет доходит до центра блока; глубоко под огнём темно) или зона застройки не задана.
        /// </summary>
        public bool CanEdit(Vector3Int block) =>
            buildZone == null || buildZone.Reaches(worldView.transform.TransformPoint(block + new Vector3(0.5f, 0.5f, 0.5f)));

        private string DarkMessage => Tool is BlockTool.Dig or BlockTool.Remove or BlockTool.DigOrder ? DarkDigMessage : DarkBuildMessage;

        /// <summary>Подсказка у курсора, пока он наведён туда, где текущий инструмент не сработает; иначе null.</summary>
        private string HoverMessage()
        {
            if (HoveredTree is { } tree)
                return CanEdit(tree.Cell) || workers != null && workers.Orders.At(tree.Cell) is { Kind: WorkKind.Chop } ? null : DarkDigMessage;
            if (HoveredStump is { } stump)
                return CanEdit(stump.Cell) || workers != null && workers.Orders.At(stump.Cell) is { Kind: WorkKind.Chop } ? null : DarkDigMessage;
            if (HoveredBush is { } bush)
            {
                if (Tool == BlockTool.GatherZone)
                    return CanEdit(bush.Cell) || workers != null && workers.Zones.At(bush.Cell, WorkKind.Gather) != null ? null : DarkDigMessage;
                if (workers != null && workers.Orders.At(bush.Cell) is { Kind: WorkKind.Gather })
                    return null;
                return !CanEdit(bush.Cell) ? DarkDigMessage : bush.IsGrown ? null : BareBushMessage;
            }
            if (Hovered is not { } hit)
                return null;
            if (Tool is BlockTool.ChopZone or BlockTool.GatherZone)
            {
                var kind = Tool == BlockTool.ChopZone ? WorkKind.Chop : WorkKind.Gather;
                return CanEdit(hit.Block + Vector3Int.up) || workers != null && workers.Zones.At(hit.Block + Vector3Int.up, kind) != null
                    ? null : DarkDigMessage;
            }
            if (Tool == BlockTool.DigZone)
                return DigZoneDragFrom != null || CanEdit(hit.Block) || workers != null && workers.Zones.At(hit.Block, WorkKind.Dig) != null
                    ? null : DarkDigMessage;
            if (IsUnbreakable(hit))
                return UnbreakableMessage;
            if (IsHeldByStump(hit))
                return HeldMessage(hit);
            return CanApply(hit) ? null : DarkMessage;
        }

        /// <summary>Дерево под курсором при инструменте 5, если луч попадает в него раньше, чем в землю.</summary>
        private TreeStand PickTree(Vector2 screenPosition)
        {
            if (forest == null || workers == null || Tool != BlockTool.DigOrder)
                return null;
            var ray = targetCamera.ScreenPointToRay(screenPosition);
            if (!forest.Raycast(ray, settings.MaxRayDistance, out var tree, out var distance))
                return null;
            if (Physics.Raycast(ray, out var ground, settings.MaxRayDistance, settings.GroundMask, QueryTriggerInteraction.Ignore)
                && ground.distance < distance)
                return null;
            return tree;
        }

        /// <summary>Пень под курсором при инструменте 5, если луч попадает в него раньше, чем в землю.</summary>
        private TreeStump PickStump(Vector2 screenPosition)
        {
            if (forest == null || workers == null || Tool != BlockTool.DigOrder)
                return null;
            var ray = targetCamera.ScreenPointToRay(screenPosition);
            if (!forest.RaycastStump(ray, settings.MaxRayDistance, out var stump, out var distance))
                return null;
            // Коробка пня выше самого пня, поэтому землю впереди пропускаем с запасом.
            if (Physics.Raycast(ray, out var ground, settings.MaxRayDistance, settings.GroundMask, QueryTriggerInteraction.Ignore)
                && ground.distance + 0.6f < distance)
                return null;
            return stump;
        }

        /// <summary>Куст под курсором при инструменте 5 или H (#88), если луч попадает в него раньше, чем в землю.</summary>
        private Bush PickBush(Vector2 screenPosition)
        {
            if (forest == null || workers == null || Tool is not (BlockTool.DigOrder or BlockTool.GatherZone))
                return null;
            var ray = targetCamera.ScreenPointToRay(screenPosition);
            if (!forest.RaycastBush(ray, settings.MaxRayDistance, out var bush, out var distance))
                return null;
            // Коробка куста шире и выше самого куста, поэтому землю впереди пропускаем с запасом.
            if (Physics.Raycast(ray, out var ground, settings.MaxRayDistance, settings.GroundMask, QueryTriggerInteraction.Ignore)
                && ground.distance + 0.6f < distance)
                return null;
            return bush;
        }

        /// <summary>Блок под точкой экрана: по треугольнику меша, с поправкой на скос над ним (<see cref="BlockPicking.PreferSlopeAbove"/>).</summary>
        public BlockHit? Pick(Vector2 screenPosition)
        {
            var ray = targetCamera.ScreenPointToRay(screenPosition);
            if (!Physics.Raycast(ray, out var raycast, settings.MaxRayDistance, settings.GroundMask, QueryTriggerInteraction.Ignore))
                return null;

            // Мир блоков — локальные координаты VoxelWorldView: блок (x, y, z) занимает куб от (x, y, z).
            var space = worldView.transform;
            var localPoint = space.InverseTransformPoint(raycast.point);
            var localNormal = space.InverseTransformDirection(raycast.normal);
            // Точно — по треугольнику меша; по точке — запасной путь, если попали не в чанк.
            // Коллайдер перестраивается в LateUpdate, поэтому проверяем, что блок ещё на месте.
            if (worldView.TryGetBlock(raycast.collider, raycast.triangleIndex, out var block))
                return worldView.World.GetBlock(block).IsAir ? null
                    : BlockPicking.PreferSlopeAbove(worldView.World, new BlockHit(block, BlockPicking.DominantAxis(localNormal)));
            return BlockPicking.TryPick(worldView.World, localPoint, localNormal, out var hit) ? hit : null;
        }

        /// <summary>
        /// Объект с мешем из линий в корне сцены: у мира в детях только чанки,
        /// а масштаб и поворот мира копируем при каждом показе.
        /// </summary>
        private (GameObject, Mesh, MeshRenderer) CreateLineObject(string name)
        {
            var go = new GameObject(name);
            go.SetActive(false);
            var mesh = new Mesh { name = name };
            mesh.MarkDynamic();
            go.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = go.AddComponent<MeshRenderer>();
            renderer.sharedMaterial = outlineMaterial;
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            return (go, mesh, renderer);
        }

        private void PlaceInWorld(Transform target, Vector3 localPosition)
        {
            var space = worldView.transform;
            target.SetPositionAndRotation(space.TransformPoint(localPosition), space.rotation);
            target.localScale = space.lossyScale;
        }

        private void UpdateOutline()
        {
            if (HoveredTree is { } tree)
            {
                var (treeMin, treeMax) = forest.LocalBounds(tree);
                ShowOrderOutline(tree.Cell, treeMin, treeMax);
                return;
            }
            if (HoveredStump is { } stump)
            {
                var (stumpMin, stumpMax) = forest.LocalBounds(stump);
                ShowOrderOutline(stump.Cell, stumpMin, stumpMax);
                return;
            }
            if (HoveredBush is { } bush)
            {
                var (bushMin, bushMax) = forest.LocalBounds(bush);
                // Голый куст инструментом 5 не поручить: рамка цветом запрета.
                ShowOrderOutline(bush.Cell, bushMin, bushMax, Tool == BlockTool.DigOrder && !bush.IsGrown
                    && (workers == null || workers.Orders.At(bush.Cell) is not { Kind: WorkKind.Gather }));
                return;
            }
            if (Tool == BlockTool.Pallet && Hovered is { } palletHit)
            {
                ShowPalletOutline(palletHit);
                return;
            }
            if (Hovered is not { } hit || PlacesBlocks && plan == null)
            {
                outline.SetActive(false);
                return;
            }

            // При стройке рамка — вокруг ячейки, куда встанет блок, без метки грани.
            var cell = PlacesBlocks ? plan.Value.Cell : hit.Block;
            var block = PlacesBlocks ? plan.Value.Block : worldView.World.GetBlock(hit.Block);
            var face = PlacesBlocks ? Vector3Int.zero : hit.Face;
            var extent = block.Shape.Extent;
            if (outlineShape is not { } shown || !shown.extent.Equals(extent) || shown.face != face)
            {
                outlineShape = (extent, face);
                var (min, max) = ExtentBounds(extent);
                BlockOutlineMesh.Build(min, max, face, settings.OutlinePadding, outlineVertices, outlineIndices);
                outlineMesh.Clear();
                outlineMesh.SetVertices(outlineVertices);
                outlineMesh.SetIndices(outlineIndices, MeshTopology.Lines, 0);
                outlineMesh.RecalculateBounds();
            }

            PlaceInWorld(outline.transform, cell);
            var color = !CanEdit(TargetCell(hit)) || IsUnbreakable(hit) || IsHeldByStump(hit) ? settings.BlockedColor : Tool switch
            {
                BlockTool.Dig => settings.DigColor,
                BlockTool.Build => settings.BuildColor,
                BlockTool.Blueprint => settings.BlueprintColor,
                BlockTool.DigOrder => settings.DigOrderColor,
                BlockTool.Campfire => settings.BlueprintColor,
                BlockTool.ChopZone => settings.DigOrderColor,
                BlockTool.DigZone => settings.DigOrderColor,
                BlockTool.GatherZone => settings.DigOrderColor,
                _ => settings.RemoveColor,
            };
            outlineProperties.SetColor(BaseColorId, color);
            outlineRenderer.SetPropertyBlock(outlineProperties);
            outline.SetActive(true);
        }

        /// <summary>
        /// Рамка вокруг дерева, пня или куста под курсором (min..max в долях клетки cell): цвет приказа, вне света или при
        /// blocked — запрета.
        /// </summary>
        private void ShowOrderOutline(Vector3Int cell, Vector3 min, Vector3 max, bool blocked = false)
        {
            // Рамку дерева строим каждый кадр: деревьев под курсором немного, а форма блока потом перестроится заново.
            outlineShape = null;
            BlockOutlineMesh.Build(min, max, Vector3Int.zero, settings.OutlinePadding, outlineVertices, outlineIndices);
            outlineMesh.Clear();
            outlineMesh.SetVertices(outlineVertices);
            outlineMesh.SetIndices(outlineIndices, MeshTopology.Lines, 0);
            outlineMesh.RecalculateBounds();
            PlaceInWorld(outline.transform, cell);
            outlineProperties.SetColor(BaseColorId, CanEdit(cell) && !blocked ? settings.DigOrderColor : settings.BlockedColor);
            outlineRenderer.SetPropertyBlock(outlineProperties);
            outline.SetActive(true);
        }

        /// <summary>
        /// Рамка поддона под курсором: стоящего — цветом «убрать», нового — цветом чертежа, если его можно поставить,
        /// иначе цветом запрета.
        /// </summary>
        private void ShowPalletOutline(BlockHit hit)
        {
            var origin = hit.Block + Vector3Int.up;
            var existing = workers != null && workers.Pallets != null ? workers.Pallets.At(origin) : null;
            if (existing != null)
                origin = existing.Origin;
            outlineShape = null;
            BlockOutlineMesh.Build(Vector3.zero, new Vector3(Pallet.Size, Pallet.Height, Pallet.Size), Vector3Int.zero, settings.OutlinePadding,
                outlineVertices, outlineIndices);
            outlineMesh.Clear();
            outlineMesh.SetVertices(outlineVertices);
            outlineMesh.SetIndices(outlineIndices, MeshTopology.Lines, 0);
            outlineMesh.RecalculateBounds();
            PlaceInWorld(outline.transform, origin);
            var canPlace = workers != null && workers.Pallets != null && PalletAllowed(origin)
                           && workers.Pallets.CanPlace(worldView.World, origin);
            var color = existing != null ? settings.RemoveColor : canPlace ? settings.BlueprintColor : settings.BlockedColor;
            outlineProperties.SetColor(BaseColorId, color);
            outlineRenderer.SetPropertyBlock(outlineProperties);
            outline.SetActive(true);
        }

        /// <summary>Коробка формы в долях ячейки: по ней строятся рамка и трещины.</summary>
        private static (Vector3 min, Vector3 max) ExtentBounds(FormBox e)
        {
            const float n = BlockShape.MaxHeight;
            return (new Vector3(e.X0, e.Y0, e.Z0) / n, new Vector3(e.X1, e.Y1, e.Z1) / n);
        }

        private void UpdateGhost()
        {
            // Досыпание видно по рамке, отдельный предпросмотр поверх блока не нужен; вне света тоже не показываем.
            if (plan is not { FillsExisting: false } p || !CanEdit(p.Cell))
            {
                ghost.Hide();
                return;
            }
            ghost.Show(p.Block, worldView.BlockMaterial(p.Block.Material));
            PlaceInWorld(ghost.Transform, p.Cell);
        }

        /// <summary>
        /// Трещины всех повреждённых блоков одним мешем; перестраиваем, только когда изменился урон
        /// или набор блоков, которые чанк прячет на время падения.
        /// </summary>
        private void UpdateCracks()
        {
            if (cracksVersion == Damage.Version && cracksHiddenVersion == worldView.HiddenVersion)
                return;
            cracksVersion = Damage.Version;
            cracksHiddenVersion = worldView.HiddenVersion;

            crackVertices.Clear();
            crackIndices.Clear();
            foreach (var (block, _) in Damage.Entries)
            {
                // Блок ещё летит в эту клетку: трещины появятся, когда он долетит.
                if (worldView.IsHidden(block))
                    continue;
                var (min, max) = ExtentBounds(worldView.World.GetBlock(block).Shape.Extent);
                var stage = BlockDamage.Stage(Damage.Fraction(worldView.World, block), settings.CrackStages);
                BlockCrackMesh.Append(block, min, max, stage, block.GetHashCode(), settings.OutlinePadding * 0.5f,
                    crackVertices, crackIndices);
            }

            cracksMesh.Clear();
            cracksMesh.SetVertices(crackVertices);
            cracksMesh.SetTriangles(crackIndices, 0, false);
            cracksMesh.RecalculateBounds();
            PlaceInWorld(cracks.transform, Vector3.zero);
            crackProperties.SetColor(BaseColorId, settings.CrackColor);
            cracksRenderer.SetPropertyBlock(crackProperties);
            cracks.SetActive(crackIndices.Count > 0);
        }

        private GUIStyle hintStyle;

        /// <summary>
        /// Подсказка инструментов списком в левом верхнем углу: каждый инструмент своей строкой, выбранный выделен,
        /// строки переносятся по ширине окна, чтобы ничего не уходило за край (#149). У костра — его цена (#150).
        /// </summary>
        private void OnGUI()
        {
            if (map == null)
                return;
            hintStyle ??= new GUIStyle(GUI.skin.label) { richText = true, wordWrap = true };
            var width = Mathf.Min(HintWidth, Screen.width - 20f);
            GUILayout.BeginArea(new Rect(10f, 10f, width, Screen.height - 20f));
            GUILayout.BeginVertical(GUI.skin.box);
            GUILayout.Label(Tool == BlockTool.None ? "Без инструмента: ЛКМ — бить ползунов" : $"Инструмент: {ToolName(Tool)}", hintStyle);
            foreach (var (key, tool) in ToolKeys())
            {
                var line = $"{key} — {ToolHint(tool)}";
                GUILayout.Label(tool == Tool ? $"<b><color=#FFD34D>▶ {line}</color></b>" : $"   {line}", hintStyle);
            }
            GUILayout.Label(Tool == BlockTool.None ? "клавиша инструмента — взять, Esc — пауза" : $"Esc или {Keys.Key("Building/ToolNone")} — без инструмента, {Keys.Key("Building/Use")} — применить", hintStyle);
            if (Tool is BlockTool.Blueprint or BlockTool.DigOrder or BlockTool.Campfire)
                GUILayout.Label($"{Keys.Key("Building/RaisePriority")}+{Keys.Key("Building/Use")} по приказу — уровень: обычный → высокий → срочный", hintStyle);
            if (Tool is BlockTool.ChopZone or BlockTool.GatherZone && workers != null)
                GUILayout.Label(workers.SelectedZone != null
                    ? $"{Keys.Key("Building/Use")} по зоне — выбрать, по земле — новая зона; {SlabKeys()} — радиус выбранной, {Keys.Key("Building/StartZone")} — начать черновик"
                    : $"{Keys.Key("Building/Use")} — поставить зону или выбрать; {SlabKeys()} — радиус {workers.NewZoneRadius}", hintStyle);
            if (Tool == BlockTool.DigZone && workers != null)
                GUILayout.Label(workers.SelectedZone is LevelZone
                    ? $"{Keys.Key("Building/Use")} по зоне — выбрать, протяжка по земле — новая зона; {SlabKeys()} — уровень выбранной, {Keys.Key("Building/StartZone")} — начать черновик"
                    : $"Зажать {Keys.Key("Building/Use")} и протянуть — черновик зоны: копать всё выше уровня (на блок ниже начала); настроить и «Начать»", hintStyle);
            if (PlacesBlocks)
            {
                var form = BuildSelection.FormName(Selection.Form);
                if (Selection.Form == BuildForm.Slab)
                    form += $" {Selection.SlabHeight}/16";
                GUILayout.Label($"{form}, {BuildSelection.MaterialName(Selection.Material)}, поворот {Selection.Rotation * 90}°", hintStyle);
                GUILayout.Label($"{Keys.Key("Building/NextForm")} — форма, {Keys.Key("Building/NextMaterial")} — материал, щелчок {Keys.Key("Building/Rotate")} — повернуть, {SlabKeys()} — высота полублока", hintStyle);
            }
            GUILayout.EndVertical();
            GUILayout.EndArea();

            var message = HoverMessage() ?? (Time.unscaledTime < blockedMessageUntil ? blockedMessage : null);
            if (message != null)
            {
                // Подсказка у курсора: GUI считает y сверху, экран — снизу.
                var mouse = point.ReadValue<Vector2>();
                var rect = new Rect(mouse.x + 16f, Screen.height - mouse.y - 8f, 360f, 24f);
                GUI.Label(rect, message);
            }
        }

        private const float HintWidth = 380f;

        /// <summary>Клавиши «ниже» и «выше» (полублок, радиус и уровень зоны), по умолчанию «[ ]».</summary>
        private static string SlabKeys() => $"{Keys.Key("Building/SlabLower")} {Keys.Key("Building/SlabHigher")}";

        /// <summary>Клавиши инструментов, доступных в этой сцене.</summary>
        private IEnumerable<(string key, BlockTool tool)> ToolKeys()
        {
            yield return (Keys.Key("Building/ToolDig"), BlockTool.Dig);
            yield return (Keys.Key("Building/ToolRemove"), BlockTool.Remove);
            yield return (Keys.Key("Building/ToolBuild"), BlockTool.Build);
            if (workers == null)
                yield break;
            yield return (Keys.Key("Building/ToolBlueprint"), BlockTool.Blueprint);
            yield return (Keys.Key("Building/ToolDigOrder"), BlockTool.DigOrder);
            yield return (Keys.Key("Building/ToolPallet"), BlockTool.Pallet);
            if (workers.BuildsCampfires)
                yield return (Keys.Key("Building/ToolCampfire"), BlockTool.Campfire);
            if (workers.HasForest)
                yield return (Keys.Key("Building/ToolChopZone"), BlockTool.ChopZone);
            yield return (Keys.Key("Building/ToolDigZone"), BlockTool.DigZone);
            if (workers.HasForest)
                yield return (Keys.Key("Building/ToolGatherZone"), BlockTool.GatherZone);
        }

        private static string ToolName(BlockTool tool) => tool switch
        {
            BlockTool.Dig => "Копать",
            BlockTool.Remove => "Убрать",
            BlockTool.Build => "Строить",
            BlockTool.Blueprint => "Чертёж",
            BlockTool.DigOrder => "Поручить копать, рубить и собирать",
            BlockTool.Pallet => "Поддон",
            BlockTool.Campfire => "Костёр",
            BlockTool.ChopZone => "Зона рубки",
            BlockTool.DigZone => "Зона копки",
            BlockTool.GatherZone => "Зона сбора",
            _ => "нет",
        };

        /// <summary>Строка инструмента в списке; у костра — что он стоит, например «костёр: 6 брёвен».</summary>
        private string ToolHint(BlockTool tool) => tool switch
        {
            BlockTool.Dig => "копать",
            BlockTool.Remove => "убрать сразу",
            BlockTool.Build => "строить сразу",
            BlockTool.Blueprint => "чертёж (строят рабочие)",
            BlockTool.DigOrder => "поручить копать, рубить дерево или собрать траву с куста",
            BlockTool.Pallet => "поддон",
            BlockTool.Campfire => workers != null && workers.CampfireCost is { } cost ? $"костёр: {CostLabel.Amount(cost)}" : "костёр",
            BlockTool.ChopZone => "зона рубки: деревья и пни в круге",
            BlockTool.DigZone => "зона копки: выровнять прямоугольник до уровня (режим — в панели)",
            BlockTool.GatherZone => "зона сбора: трава с кустов в круге",
            _ => ToolName(tool),
        };
    }
}
