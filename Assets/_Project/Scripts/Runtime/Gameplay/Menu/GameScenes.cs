using UnityEngine;
using UnityEngine.SceneManagement;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Переходы между сценами игры: главное меню и сама игра. Каждый переход снимает паузу времени,
    /// чтобы новая сцена не стартовала замороженной.
    /// </summary>
    public static class GameScenes
    {
        public const string MainMenu = "MainMenu";
        public const string Game = "Prototype";

        /// <summary>Новая игра: переключатели режима разработчика снимаются.</summary>
        public static void StartNewGame()
        {
            Dev.DevCheats.Reset();
            Load(Game);
        }

        public static void LoadMainMenu() => Load(MainMenu);

        /// <summary>Выход из игры; в редакторе — выход из Play.</summary>
        public static void Quit()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.ExitPlaymode();
#else
            Application.Quit();
#endif
        }

        private static void Load(string scene)
        {
            Time.timeScale = 1f;
            SceneManager.LoadScene(scene, LoadSceneMode.Single);
        }
    }
}
