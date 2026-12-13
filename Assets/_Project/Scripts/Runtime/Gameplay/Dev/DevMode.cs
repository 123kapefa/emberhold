using System;
using System.Collections.Generic;
using System.Linq;
using Emberhold.Gameplay.Hud;
using Emberhold.Gameplay.Menu;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Dev
{
    /// <summary>
    /// Режим разработчика (#186): панель справа с вкладками, F1 (карта ввода «Dev», действие Toggle) или кнопка в паузе.
    /// Чтобы проверять игру без игры по пять ночей: вкладки «Мир», «Модели», «Анимации» и т. д. — наследники <see cref="DevTab"/>,
    /// их находит сам. Есть в редакторе и сборке для разработки; в сборке для игроков объект удаляет себя при старте.
    /// Игра не останавливается; на паузе панель спрятана. Щелчок по панели не идёт в мир.
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class DevMode : MonoBehaviour
    {
        private const string ActionMapName = "Dev";

        [Tooltip("Если пусто — проектные действия (InputSystem.actions).")]
        [SerializeField] private InputActionAsset actions;

        private readonly List<DevTab> tabs = new();
        private readonly Dictionary<DevTab, VisualElement> pages = new();
        private readonly Dictionary<DevTab, Button> tabButtons = new();
        private VisualElement root;
        private VisualElement panel;
        private VisualElement tabBar;
        private VisualElement content;
        private InputActionMap map;
        private InputAction toggle;
        private PauseMenuController pause;

        /// <summary>Режим разработчика есть: редактор или сборка для разработки.</summary>
        public static bool IsAvailable => Application.isEditor || Debug.isDebugBuild;

        public bool IsOpen { get; private set; }

        public IReadOnlyList<DevTab> Tabs => tabs;

        public DevTab Current { get; private set; }

        /// <summary>Все вкладки: неабстрактные наследники <see cref="DevTab"/> с конструктором без параметров, по <see cref="DevTab.Order"/>.</summary>
        public static List<Type> TabTypes() =>
            typeof(DevTab).Assembly.GetTypes()
                .Where(t => typeof(DevTab).IsAssignableFrom(t) && !t.IsAbstract && t.GetConstructor(Type.EmptyTypes) != null)
                .ToList();

        private void Awake()
        {
            if (!IsAvailable)
                Destroy(gameObject);
        }

        private void OnEnable()
        {
            root = GetComponent<UIDocument>().rootVisualElement;
            root.pickingMode = PickingMode.Ignore;
            panel = root.Q("dev-panel");
            tabBar = root.Q("dev-tabs");
            content = root.Q("dev-content");
            root.Q<Button>("dev-close").clicked += Close;
            CreateTabs();

            var asset = actions != null ? actions : InputSystem.actions;
            map = asset != null ? asset.FindActionMap(ActionMapName) : null;
            toggle = map?.FindAction("Toggle");
            map?.Enable();
            HudPointer.Register(IsOverPanel);
            Show(false);
        }

        private void OnDisable()
        {
            HudPointer.Unregister(IsOverPanel);
            map?.Disable();
            map = null;
            toggle = null;
        }

        private void Start() => pause = FindAnyObjectByType<PauseMenuController>();

        private void Update()
        {
            if (toggle != null && toggle.WasPressedThisFrame() && (pause == null || !pause.IsPaused))
                Toggle();
            var hidden = pause != null && pause.IsPaused;
            panel.style.display = IsOpen && !hidden ? DisplayStyle.Flex : DisplayStyle.None;
            if (IsOpen && !hidden)
                Current?.Tick();
        }

        public void Toggle()
        {
            if (IsOpen)
                Close();
            else
                Open();
        }

        public void Open()
        {
            IsOpen = true;
            if (Current == null && tabs.Count > 0)
                Select(tabs[0]);
            Show(true);
        }

        public void Close()
        {
            IsOpen = false;
            Show(false);
        }

        /// <summary>Открыть вкладку; содержимое собирается при первом показе.</summary>
        public void Select(DevTab tab)
        {
            if (!pages.TryGetValue(tab, out var page))
            {
                page = tab.Build() ?? new VisualElement();
                page.AddToClassList("dev-page");
                pages[tab] = page;
                content.Add(page);
            }
            foreach (var (other, otherPage) in pages)
                otherPage.style.display = other == tab ? DisplayStyle.Flex : DisplayStyle.None;
            foreach (var (other, button) in tabButtons)
                button.EnableInClassList("dev-tab--active", other == tab);
            Current = tab;
            tab.Tick();
        }

        public T Tab<T>() where T : DevTab => tabs.OfType<T>().FirstOrDefault();

        private void CreateTabs()
        {
            tabs.Clear();
            pages.Clear();
            tabButtons.Clear();
            tabBar.Clear();
            content.Clear();
            Current = null;
            foreach (var type in TabTypes())
            {
                var tab = (DevTab)Activator.CreateInstance(type);
                tab.Attach(this);
                tabs.Add(tab);
            }
            tabs.Sort((a, b) => a.Order != b.Order ? a.Order.CompareTo(b.Order) : string.CompareOrdinal(a.Title, b.Title));
            foreach (var tab in tabs)
            {
                var t = tab;
                var button = new Button(() => Select(t)) { text = tab.Title };
                button.AddToClassList("hud-button");
                button.AddToClassList("dev-tab");
                tabBar.Add(button);
                tabButtons[tab] = button;
            }
        }

        private void Show(bool visible) => panel.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;

        /// <summary>Курсор (экранные координаты ввода) над панелью.</summary>
        public bool IsOverPanel(Vector2 pointer)
        {
            if (!IsOpen || root?.panel == null || panel.style.display == DisplayStyle.None)
                return false;
            var position = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(pointer.x, Screen.height - pointer.y));
            for (var e = root.panel.Pick(position); e != null; e = e.parent)
            {
                if (e == panel)
                    return true;
            }
            return false;
        }
    }
}
