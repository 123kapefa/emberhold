using System.Collections;
using Emberhold.Gameplay.Building;
using Emberhold.Gameplay.Menu;
using Emberhold.Gameplay.Run;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Emberhold.Tests.PlayMode.Menu
{
    /// <summary>Меню → игра → пауза → меню (#182): переходы, время и карты ввода.</summary>
    public sealed class MenuFlowTests
    {
        [UnityTearDown]
        public IEnumerator RestoreTime()
        {
            Time.timeScale = 1f;
            yield return null;
        }

        [UnityTest]
        public IEnumerator MainMenu_NewGame_Pause_ExitToMenu_WorksTwiceInARow()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.MainMenu, LoadSceneMode.Single);
            yield return null;
            Assert.That(SceneManager.GetSceneByBuildIndex(0).name, Is.EqualTo(GameScenes.MainMenu), "Меню — первая сцена сборки");

            for (var round = 0; round < 2; round++)
            {
                var menu = Object.FindAnyObjectByType<MainMenuController>();
                Assert.That(menu, Is.Not.Null, $"Круг {round}: в меню есть контроллер");
                menu.NewGame();
                yield return null;
                yield return null;
                Assert.That(SceneManager.GetActiveScene().name, Is.EqualTo(GameScenes.Game), $"Круг {round}: началась игра");

                var pause = Object.FindAnyObjectByType<PauseMenuController>();
                Assert.That(pause, Is.Not.Null, "В игре есть пауза");
                Assert.That(pause.IsPaused, Is.False);

                pause.Pause();
                Assert.That(pause.IsPaused, Is.True);
                Assert.That(Time.timeScale, Is.Zero, "На паузе время стоит");
                Assert.That(InputSystem.actions.FindActionMap("Camera").enabled, Is.False, "Камера не слушает ввод");
                Assert.That(InputSystem.actions.FindActionMap("Building").enabled, Is.False, "Стройка не слушает ввод");
                Assert.That(InputSystem.actions.FindActionMap("Menu").enabled, Is.True, "Esc работает");

                pause.Resume();
                Assert.That(Time.timeScale, Is.EqualTo(1f), "После паузы время идёт");
                Assert.That(InputSystem.actions.FindActionMap("Camera").enabled, Is.True, "Камера снова слушает ввод");
                Assert.That(InputSystem.actions.FindActionMap("Building").enabled, Is.True, "Стройка снова слушает ввод");

                pause.Pause();
                pause.ExitToMainMenu();
                yield return null;
                yield return null;
                Assert.That(SceneManager.GetActiveScene().name, Is.EqualTo(GameScenes.MainMenu), $"Круг {round}: вернулись в меню");
                Assert.That(Time.timeScale, Is.EqualTo(1f), "В меню время не заморожено");
            }
        }

        [UnityTest]
        public IEnumerator Escape_FirstDropsTool_ThenPauses_ThenResumes()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var pause = Object.FindAnyObjectByType<PauseMenuController>();
            var edit = Object.FindAnyObjectByType<BlockEditController>();
            Assert.That(edit, Is.Not.Null);

            edit.Tool = BlockTool.Dig;
            pause.HandleEscape();
            Assert.That(edit.Tool, Is.EqualTo(BlockTool.None), "Сначала Esc снимает инструмент");
            Assert.That(pause.IsPaused, Is.False, "…и не открывает паузу");

            pause.HandleEscape();
            Assert.That(pause.IsPaused, Is.True, "Без инструмента Esc открывает паузу");

            pause.HandleEscape();
            Assert.That(pause.IsPaused, Is.False, "В паузе Esc её закрывает");
            Assert.That(Time.timeScale, Is.EqualTo(1f));
        }

        [UnityTest]
        public IEnumerator Pause_DoesNotOpen_OnDefeatScreen()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var pause = Object.FindAnyObjectByType<PauseMenuController>();
            var run = Object.FindAnyObjectByType<RunController>();
            run.Campfire.DrainFuel(run.Campfire.Fuel.Capacity);
            run.Step(run.Countdown.Seconds + 0.1f);
            Assert.That(run.IsGameOver, Is.True);

            pause.Pause();
            Assert.That(pause.IsPaused, Is.False, "Под экраном проигрыша пауза не открывается");
        }
    }
}
