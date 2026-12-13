using System.Collections;
using Emberhold.Gameplay.Dev;
using Emberhold.Gameplay.Menu;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace Emberhold.Tests.PlayMode.Menu
{
    /// <summary>Кнопки паузы нажимаются настоящим щелчком (событиями указателя в панели), а не вызовом метода.</summary>
    public sealed class PauseClickTests
    {
        [UnityTearDown]
        public IEnumerator RestoreTime()
        {
            Time.timeScale = 1f;
            yield return null;
        }

        [UnityTest]
        public IEnumerator Click_Resume_ClosesPause()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var controller = Object.FindAnyObjectByType<PauseMenuController>();
            controller.Pause();
            yield return null;
            yield return null;
            var root = controller.GetComponent<UIDocument>().rootVisualElement;
            Log(root, "resume");
            yield return Click(root.Q<Button>("resume"));
            Assert.That(controller.IsPaused, Is.False, "Щелчок по «Продолжить» снимает паузу");
        }

        [UnityTest]
        public IEnumerator Click_DevMode_OpensPanel()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var controller = Object.FindAnyObjectByType<PauseMenuController>();
            var dev = Object.FindAnyObjectByType<DevMode>();
            controller.Pause();
            yield return null;
            yield return null;
            var root = controller.GetComponent<UIDocument>().rootVisualElement;
            Log(root, "dev-mode");
            yield return Click(root.Q<Button>("dev-mode"));
            Assert.That(controller.IsPaused, Is.False, "Щелчок снимает паузу");
            Assert.That(dev.IsOpen, Is.True, "…и открывает режим разработчика");
        }

        private static void Log(VisualElement root, string name)
        {
            var button = root.Q<Button>(name);
            var center = button.worldBound.center;
            var picked = root.panel.Pick(center);
            Debug.Log($"[PauseClick] {name}: bound={button.worldBound} display={button.resolvedStyle.display} enabled={button.enabledInHierarchy} picked={Path(picked)}");
        }

        private static string Path(VisualElement e)
        {
            var s = "";
            for (; e != null; e = e.parent)
                s = $"{e.GetType().Name}#{e.name}/" + s;
            return s;
        }

        private static IEnumerator Click(Button button)
        {
            var position = button.worldBound.center;
            var panel = button.panel;
            using (var down = PointerDownEvent.GetPooled(new Event { type = EventType.MouseDown, mousePosition = position, button = 0, clickCount = 1 }))
                panel.visualTree.SendEvent(down);
            yield return null;
            using (var up = PointerUpEvent.GetPooled(new Event { type = EventType.MouseUp, mousePosition = position, button = 0, clickCount = 1 }))
                panel.visualTree.SendEvent(up);
            yield return null;
            yield return null;
        }
    }
}
