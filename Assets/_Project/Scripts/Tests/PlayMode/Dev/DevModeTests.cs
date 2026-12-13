using System.Collections;
using Emberhold.Gameplay.Dev;
using Emberhold.Gameplay.Hud;
using Emberhold.Gameplay.Menu;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace Emberhold.Tests.PlayMode.Dev
{
    /// <summary>Режим разработчика (#186): открытие и закрытие, вкладки, щелчок по панели не идёт в мир, пауза.</summary>
    public sealed class DevModeTests
    {
        private DevMode dev;

        [UnitySetUp]
        public IEnumerator LoadScene()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            dev = Object.FindAnyObjectByType<DevMode>();
            Assert.That(dev, Is.Not.Null, "В сцене игры есть режим разработчика");
        }

        [UnityTearDown]
        public IEnumerator RestoreTime()
        {
            Time.timeScale = 1f;
            yield return null;
        }

        [UnityTest]
        public IEnumerator Toggle_OpensWithFirstTab_AndCloses()
        {
            Assert.That(dev.IsOpen, Is.False, "Закрыт при старте");
            dev.Toggle();
            yield return null;
            Assert.That(dev.IsOpen, Is.True);
            Assert.That(dev.Current, Is.InstanceOf<InfoTab>(), "Первая вкладка — «Сведения»");
            var root = dev.GetComponent<UIDocument>().rootVisualElement;
            Assert.That(root.Q("dev-panel").style.display == DisplayStyle.Flex, Is.True);
            Assert.That(root.Q("dev-tabs").childCount, Is.EqualTo(dev.Tabs.Count), "Кнопка на каждую вкладку");
            Assert.That(root.Q<ScrollView>("dev-content").Q<Label>(className: "dev-line").text, Does.Contain("Кадров в секунду"));

            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width - 30f, Screen.height * 0.5f)), Is.True, "Щелчок по панели не идёт в мир");

            dev.Toggle();
            yield return null;
            Assert.That(dev.IsOpen, Is.False);
            Assert.That(HudPointer.IsOverUi(new Vector2(Screen.width - 30f, Screen.height * 0.5f)), Is.False);
        }

        [UnityTest]
        public IEnumerator Pause_HidesPanel_AndPauseButtonOpensDevMode()
        {
            var pause = Object.FindAnyObjectByType<PauseMenuController>();
            var root = dev.GetComponent<UIDocument>().rootVisualElement;
            dev.Open();
            pause.Pause();
            yield return null;
            Assert.That(root.Q("dev-panel").style.display == DisplayStyle.None, Is.True, "На паузе панель спрятана");
            pause.Resume();
            dev.Close();

            pause.Pause();
            pause.OpenDevMode();
            yield return null;
            Assert.That(pause.IsPaused, Is.False, "Кнопка в паузе снимает паузу…");
            Assert.That(dev.IsOpen, Is.True, "…и открывает режим разработчика");
        }
    }
}
