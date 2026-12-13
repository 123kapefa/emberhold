using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Главное меню (сцена MainMenu, первая в сборке): «Новая игра», «Настройки», «Выход».
    /// Разметка — UI/MainMenu.uxml. «Настройки» выключены, пока нет экрана настроек (#183).
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class MainMenuController : MonoBehaviour
    {
        private Button newGame;
        private Button settings;
        private Button quit;

        private void OnEnable()
        {
            // UIDocument включается раньше (DefaultExecutionOrder -100), дерево уже построено.
            var root = GetComponent<UIDocument>().rootVisualElement;
            newGame = root.Q<Button>("new-game");
            settings = root.Q<Button>("settings");
            quit = root.Q<Button>("quit");
            newGame.clicked += NewGame;
            quit.clicked += Quit;
            settings.SetEnabled(false);
            settings.tooltip = "Скоро";
            newGame.Focus();
        }

        private void OnDisable()
        {
            if (newGame != null)
                newGame.clicked -= NewGame;
            if (quit != null)
                quit.clicked -= Quit;
        }

        /// <summary>Начать новую игру. Тесты зовут напрямую.</summary>
        public void NewGame() => GameScenes.StartNewGame();

        public void Quit() => GameScenes.Quit();
    }
}
