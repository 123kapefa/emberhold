using System.Collections;
using Emberhold.Gameplay.Menu;
using Emberhold.Gameplay.Settings;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using UnityEngine.UIElements;

namespace Emberhold.Tests.PlayMode.Menu
{
    /// <summary>Экран настроек (#183) в главном меню и в паузе.</summary>
    public sealed class SettingsScreenTests
    {
        private string savedBefore;
        private GameSettings currentBefore;

        [UnitySetUp]
        public IEnumerator KeepPlayerSettings()
        {
            // Тесты пишут в настоящее хранилище — возвращаем, что было.
            savedBefore = PlayerPrefs.HasKey(SettingsStore.DefaultKey) ? PlayerPrefs.GetString(SettingsStore.DefaultKey) : null;
            currentBefore = SettingsStore.Current.Clone();
            yield return null;
        }

        [UnityTearDown]
        public IEnumerator RestorePlayerSettings()
        {
            if (savedBefore != null)
                PlayerPrefs.SetString(SettingsStore.DefaultKey, savedBefore);
            else
                PlayerPrefs.DeleteKey(SettingsStore.DefaultKey);
            PlayerPrefs.Save();
            SettingsStore.Current = currentBefore;
            AudioListener.volume = currentBefore.MasterVolume;
            Time.timeScale = 1f;
            yield return null;
        }

        [UnityTest]
        public IEnumerator MainMenu_Settings_ChangeVolume_AppliesAndSaves_BackReturnsToMenu()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.MainMenu, LoadSceneMode.Single);
            yield return null;
            var menu = Object.FindAnyObjectByType<MainMenuController>();
            var root = menu.GetComponent<UIDocument>().rootVisualElement;
            var mainPanel = root.Q("main-panel");

            menu.OpenSettings();
            Assert.That(menu.SettingsScreen.IsOpen, Is.True);
            Assert.That(mainPanel.resolvedStyle.display == DisplayStyle.None || mainPanel.style.display == DisplayStyle.None, Is.True, "Меню спрятано");

            var master = root.Q<Slider>("master-volume");
            master.value = 0.25f;
            yield return null;
            Assert.That(AudioListener.volume, Is.EqualTo(0.25f).Within(0.001f), "Громкость применилась сразу");
            Assert.That(SettingsStore.Main.Load().MasterVolume, Is.EqualTo(0.25f).Within(0.001f), "…и сохранилась");

            var vsync = root.Q<Toggle>("vsync");
            vsync.value = true;
            yield return null;
            Assert.That(root.Q<DropdownField>("frame-cap").enabledSelf, Is.False, "При vSync предел кадров не выбирается");

            menu.SettingsScreen.ResetToDefaults();
            Assert.That(SettingsStore.Current.MasterVolume, Is.EqualTo(1f), "Сброс — громкость по умолчанию");
            Assert.That(SettingsStore.Current.VSync, Is.False);
            Assert.That(master.value, Is.EqualTo(1f), "Поля показывают сброшенное");

            menu.SettingsScreen.Close();
            Assert.That(menu.SettingsScreen.IsOpen, Is.False);
            Assert.That(mainPanel.style.display == DisplayStyle.Flex, Is.True, "Вернулись в меню");
        }

        [UnityTest]
        public IEnumerator Pause_Settings_EscReturnsToPause_ThenEscResumes()
        {
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var pause = Object.FindAnyObjectByType<PauseMenuController>();
            pause.Pause();
            pause.OpenSettings();
            Assert.That(pause.SettingsScreen.IsOpen, Is.True);

            pause.HandleEscape();
            Assert.That(pause.SettingsScreen.IsOpen, Is.False, "Esc закрывает настройки");
            Assert.That(pause.IsPaused, Is.True, "…но игра ещё на паузе");

            pause.HandleEscape();
            Assert.That(pause.IsPaused, Is.False);
            Assert.That(Time.timeScale, Is.EqualTo(1f));
        }
    }
}
