using System.Collections;
using Emberhold.Gameplay.Building;
using Emberhold.Gameplay.Hud;
using Emberhold.Gameplay.Menu;
using Emberhold.Gameplay.Run;
using Emberhold.Gameplay.Workers;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace Emberhold.Tests.PlayMode.Hud
{
    /// <summary>Игровой HUD на UI Toolkit (#185): строки, надписи над миром, панель зоны, проигрыш, пауза прячет HUD.</summary>
    public sealed class GameHudTests
    {
        private GameHud hud;
        private VisualElement root;

        [UnitySetUp]
        public IEnumerator LoadScene()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            yield return null;
            hud = Object.FindAnyObjectByType<GameHud>();
            Assert.That(hud, Is.Not.Null, "В сцене игры есть HUD");
            root = hud.GetComponent<UIDocument>().rootVisualElement;
        }

        [UnityTearDown]
        public IEnumerator RestoreTime()
        {
            Time.timeScale = 1f;
            yield return null;
        }

        [UnityTest]
        public IEnumerator Shows_StatusLines_Tools_WorkerLabels_FuelBars()
        {
            yield return null;
            Assert.That(root.Q<Label>("day-line").text, Does.StartWith("Сутки 1"), "Строка суток");
            Assert.That(root.Q<Label>("fuel-line").text, Does.StartWith("Костры:"), "Строка костров");
            Assert.That(root.Q<Label>("score-line").text, Does.StartWith("Пережито ночей: 0"));
            Assert.That(root.Q("tools").Query<Label>(className: "tool-line").ToList().Count, Is.GreaterThan(5), "Панель инструментов");
            var crew = Object.FindAnyObjectByType<WorkerCrew>();
            Assert.That(hud.WorkerLabelCount, Is.EqualTo(crew.Workers.Count), "Надпись над каждым рабочим");
            Assert.That(hud.FuelBarCount, Is.GreaterThanOrEqualTo(1), "Полоска над костром");
            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width * 0.5f, Screen.height * 0.5f)), Is.False,
                "Надписи и строки не перехватывают щелчки по миру");
        }

        [UnityTest]
        public IEnumerator ZonePanel_ShowsForSelectedZone_AndCatchesClicks()
        {
            var crew = Object.FindAnyObjectByType<WorkerCrew>();
            var editor = Object.FindAnyObjectByType<BlockEditController>();
            editor.Tool = BlockTool.ChopZone;
            crew.SelectedZone = crew.Zones.AddChop(Vector3Int.zero, 3, 1, draft: true);
            yield return null;
            yield return null;
            Assert.That(hud.IsZonePanelShown, Is.True, "Панель выбранной зоны открыта");
            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width * 0.5f, 24f)), Is.True, "Щелчок по панели не идёт в мир");

            var panel = root.Q("zone-panel");
            var plus = panel.Query<Button>(className: "zone-step").Last();
            Assert.That(plus, Is.Not.Null);

            crew.SelectedZone = null;
            yield return null;
            Assert.That(hud.IsZonePanelShown, Is.False, "Зону закрыли — панели нет");
        }

        [UnityTest]
        public IEnumerator Pause_HidesHud()
        {
            var pause = Object.FindAnyObjectByType<PauseMenuController>();
            pause.Pause();
            yield return null;
            Assert.That(hud.IsHidden, Is.True, "На паузе HUD не виден");
            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width * 0.5f, 24f)), Is.False);
            pause.Resume();
            yield return null;
            Assert.That(hud.IsHidden, Is.False);
        }

        [UnityTest]
        public IEnumerator Defeat_ShowsScreenWithRestart()
        {
            var run = Object.FindAnyObjectByType<RunController>();
            run.Campfire.DrainFuel(run.Campfire.Fuel.Capacity);
            run.Step(1f);
            yield return null;
            Assert.That(root.Q<Label>("countdown").style.display == DisplayStyle.Flex, Is.True, "Идёт отсчёт");
            run.Step(run.Countdown.Seconds);
            yield return null;
            Assert.That(hud.IsDefeatShown, Is.True, "Экран проигрыша");
            Assert.That(root.Q<Button>("restart").text, Does.StartWith("Заново"));
            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width * 0.5f, Screen.height * 0.5f)), Is.True, "Кнопки проигрыша ловят щелчок");
        }
    }
}
