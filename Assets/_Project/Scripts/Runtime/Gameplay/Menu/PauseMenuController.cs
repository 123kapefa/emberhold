using System.Collections.Generic;
using Emberhold.Gameplay.Building;
using Emberhold.Gameplay.Run;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Пауза в игре (разметка — UI/PauseMenu.uxml). Esc (карта ввода «Menu», действие Pause):
    /// если выбран инструмент стройки — сначала снимает его (как раньше делал Esc), иначе открывает паузу,
    /// в паузе — закрывает её, а с открытыми настройками — возвращает из них в паузу. На паузе время стоит, карты ввода игры (камера, стройка, удары…) выключены.
    /// Под экраном проигрыша пауза не открывается: там свой экран и своя пауза времени.
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class PauseMenuController : MonoBehaviour
    {
        private const string ActionMapName = "Menu";
        /// <summary>Карта интерфейса не выключается: ей пользуется сам интерфейс.</summary>
        private const string UiMapName = "UI";

        [Tooltip("Если пусто — проектные действия (InputSystem.actions).")]
        [SerializeField] private InputActionAsset actions;
        [Tooltip("Если пусто — первый в сцене.")]
        [SerializeField] private BlockEditController blockEdit;
        [Tooltip("Если пусто — первый в сцене.")]
        [SerializeField] private RunController run;

        private readonly List<InputActionMap> suspended = new();
        private InputActionAsset asset;
        private InputActionMap map;
        private InputAction pause;
        private VisualElement screen;
        private Button resume;
        private Button settings;
        private Button mainMenu;
        private Button devMode;
        private Dev.DevMode dev;
        private VisualElement pausePanel;
        private float timeScaleBeforePause = 1f;

        public bool IsPaused { get; private set; }

        public SettingsScreen SettingsScreen { get; private set; }

        private void OnEnable()
        {
            if (blockEdit == null)
                blockEdit = FindAnyObjectByType<BlockEditController>();
            if (run == null)
                run = FindAnyObjectByType<RunController>();

            asset = actions != null ? actions : InputSystem.actions;
            map = asset != null ? asset.FindActionMap(ActionMapName) : null;
            pause = map?.FindAction("Pause");
            map?.Enable();

            var root = GetComponent<UIDocument>().rootVisualElement;
            screen = root.Q("screen");
            resume = root.Q<Button>("resume");
            settings = root.Q<Button>("settings");
            mainMenu = root.Q<Button>("main-menu");
            pausePanel = root.Q("pause-panel");
            SettingsScreen = new SettingsScreen(root.Q("settings-screen"));
            SettingsScreen.Closed += OnSettingsClosed;
            resume.clicked += Resume;
            settings.clicked += OpenSettings;
            mainMenu.clicked += ExitToMainMenu;
            devMode = root.Q<Button>("dev-mode");
            dev = Dev.DevMode.IsAvailable ? FindAnyObjectByType<Dev.DevMode>() : null;
            devMode.style.display = dev != null ? DisplayStyle.Flex : DisplayStyle.None;
            devMode.clicked += OpenDevMode;
            Show(false);
        }

        private void OnDisable()
        {
            if (IsPaused)
                Resume();
            if (resume != null)
                resume.clicked -= Resume;
            if (mainMenu != null)
                mainMenu.clicked -= ExitToMainMenu;
            if (devMode != null)
                devMode.clicked -= OpenDevMode;
            if (settings != null)
                settings.clicked -= OpenSettings;
            if (SettingsScreen != null)
                SettingsScreen.Closed -= OnSettingsClosed;
            map?.Disable();
            map = null;
            pause = null;
        }

        private void Update()
        {
            if (pause != null && pause.WasPressedThisFrame())
                HandleEscape();
        }

        /// <summary>Нажатие Esc. Тесты зовут напрямую.</summary>
        public void HandleEscape()
        {
            if (ControlsPage.BlocksEscape)
                return; // Этот Esc отменил ожидание новой клавиши.
            if (IsPaused && SettingsScreen.IsOpen)
            {
                SettingsScreen.Back();
                return;
            }
            if (IsPaused)
            {
                Resume();
                return;
            }
            if (blockEdit != null && blockEdit.isActiveAndEnabled && blockEdit.Tool != BlockTool.None)
            {
                blockEdit.Tool = BlockTool.None;
                return;
            }
            Pause();
        }

        public void Pause()
        {
            if (IsPaused || (run != null && run.IsGameOver))
                return;
            IsPaused = true;
            timeScaleBeforePause = Time.timeScale;
            Time.timeScale = 0f;
            if (asset != null)
            {
                foreach (var other in asset.actionMaps)
                {
                    if (other == map || other.name == UiMapName || !other.enabled)
                        continue;
                    other.Disable();
                    suspended.Add(other);
                }
            }
            Show(true);
            resume?.Focus();
        }

        public void Resume()
        {
            if (!IsPaused)
                return;
            IsPaused = false;
            if (SettingsScreen is { IsOpen: true })
                SettingsScreen.Close();
            Time.timeScale = timeScaleBeforePause;
            foreach (var other in suspended)
                other.Enable();
            suspended.Clear();
            Show(false);
        }

        /// <summary>Снять паузу и открыть режим разработчика (#186).</summary>
        public void OpenDevMode()
        {
            if (dev == null)
                return;
            Resume();
            dev.Open();
        }

        /// <summary>Снять паузу и выйти в главное меню.</summary>
        public void ExitToMainMenu()
        {
            Resume();
            GameScenes.LoadMainMenu();
        }

        /// <summary>Показать настройки вместо панели паузы (только на паузе).</summary>
        public void OpenSettings()
        {
            if (!IsPaused)
                return;
            pausePanel.style.display = DisplayStyle.None;
            SettingsScreen.Open();
        }

        private void OnSettingsClosed()
        {
            pausePanel.style.display = DisplayStyle.Flex;
            settings.Focus();
        }

        private void Show(bool visible)
        {
            if (screen != null)
                screen.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;
        }
    }
}
