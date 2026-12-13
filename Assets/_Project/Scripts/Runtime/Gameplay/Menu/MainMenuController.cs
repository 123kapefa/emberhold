using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Главное меню (сцена MainMenu, первая в сборке): «Новая игра», «Настройки», «Выход».
    /// Разметка — UI/MainMenu.uxml, «Настройки» открывают общий экран настроек (#183) на месте меню.
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class MainMenuController : MonoBehaviour
    {
        private Button newGame;
        private Button settings;
        private Button quit;
        private VisualElement mainPanel;

        public SettingsScreen SettingsScreen { get; private set; }

        private void OnEnable()
        {
            // UIDocument включается раньше (DefaultExecutionOrder -100), дерево уже построено.
            var root = GetComponent<UIDocument>().rootVisualElement;
            newGame = root.Q<Button>("new-game");
            settings = root.Q<Button>("settings");
            quit = root.Q<Button>("quit");
            mainPanel = root.Q("main-panel");
            SettingsScreen = new SettingsScreen(root.Q("settings-screen"));
            SettingsScreen.Closed += OnSettingsClosed;
            newGame.clicked += NewGame;
            settings.clicked += OpenSettings;
            quit.clicked += Quit;
            newGame.Focus();
        }

        private void OnDisable()
        {
            if (newGame != null)
                newGame.clicked -= NewGame;
            if (quit != null)
                quit.clicked -= Quit;
            if (settings != null)
                settings.clicked -= OpenSettings;
            if (SettingsScreen != null)
                SettingsScreen.Closed -= OnSettingsClosed;
        }

        /// <summary>Показать настройки вместо меню. Тесты зовут напрямую.</summary>
        public void OpenSettings()
        {
            mainPanel.style.display = DisplayStyle.None;
            SettingsScreen.Open();
        }

        private void OnSettingsClosed()
        {
            mainPanel.style.display = DisplayStyle.Flex;
            settings.Focus();
        }

        /// <summary>Начать новую игру. Тесты зовут напрямую.</summary>
        public void NewGame() => GameScenes.StartNewGame();

        public void Quit() => GameScenes.Quit();
    }
}
