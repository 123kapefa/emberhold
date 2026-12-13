using Emberhold.Gameplay.Settings;
using NUnit.Framework;
using UnityEngine;

namespace Emberhold.Tests.EditMode.Settings
{
    /// <summary>Настройки игрока (#183): значения по умолчанию, починка испорченных, сохранение и загрузка.</summary>
    public sealed class GameSettingsTests
    {
        private const string TestKey = "emberhold.settings.tests";

        private SettingsStore store;

        [SetUp]
        public void SetUp()
        {
            store = new SettingsStore(TestKey);
            store.Delete();
        }

        [TearDown]
        public void TearDown() => store.Delete();

        [Test]
        public void Defaults_Cap60_NoVSync_FullVolume()
        {
            var s = new GameSettings();
            Assert.That(s.FrameCap, Is.EqualTo(60), "Без предела ноутбук греется (#151)");
            Assert.That(s.VSync, Is.False);
            Assert.That(s.MasterVolume, Is.EqualTo(1f));
            Assert.That(s.Display, Is.EqualTo(DisplayMode.Fullscreen));
            Assert.That(s.QualityLevel, Is.EqualTo(-1), "Качество — как в проекте");
        }

        [Test]
        public void Sanitize_FixesOutOfRangeValues()
        {
            var s = new GameSettings
            {
                MasterVolume = 3f, MusicVolume = -1f, EffectsVolume = 0.5f,
                FrameCap = 77, QualityLevel = 9, ResolutionWidth = -5, ResolutionHeight = 600,
                Display = (DisplayMode)42,
            };
            s.Sanitize(qualityLevelCount: 2);
            Assert.That(s.MasterVolume, Is.EqualTo(1f));
            Assert.That(s.MusicVolume, Is.EqualTo(0f));
            Assert.That(s.EffectsVolume, Is.EqualTo(0.5f));
            Assert.That(s.FrameCap, Is.EqualTo(GameSettings.DefaultFrameCap), "Неизвестный предел — по умолчанию");
            Assert.That(s.QualityLevel, Is.EqualTo(-1), "Нет такого уровня — уровень проекта");
            Assert.That(s.ResolutionWidth, Is.Zero);
            Assert.That(s.ResolutionHeight, Is.Zero);
            Assert.That(s.Display, Is.EqualTo(DisplayMode.Fullscreen));
        }

        [Test]
        public void Load_WithoutSaved_GivesDefaults()
        {
            Assert.That(store.HasSaved, Is.False);
            var s = store.Load();
            Assert.That(s.FrameCap, Is.EqualTo(GameSettings.DefaultFrameCap));
            Assert.That(s.MasterVolume, Is.EqualTo(1f));
        }

        [Test]
        public void SaveThenLoad_KeepsEveryField()
        {
            var saved = new GameSettings
            {
                ResolutionWidth = 1280, ResolutionHeight = 720, Display = DisplayMode.Windowed, QualityLevel = 0,
                FrameCap = 144, VSync = true, MasterVolume = 0.3f, MusicVolume = 0.2f, EffectsVolume = 0.7f,
            };
            store.Save(saved);
            var loaded = store.Load();
            Assert.That(JsonUtility.ToJson(loaded), Is.EqualTo(JsonUtility.ToJson(saved)));
        }

        [Test]
        public void Load_BrokenJson_GivesDefaults()
        {
            PlayerPrefs.SetString(TestKey, "{ это не json");
            var s = store.Load();
            Assert.That(s.FrameCap, Is.EqualTo(GameSettings.DefaultFrameCap));
            Assert.That(s.MasterVolume, Is.EqualTo(1f));
        }

        [Test]
        public void Applier_FrameCap_And_VSync()
        {
            var vsync = QualitySettings.vSyncCount;
            var target = Application.targetFrameRate;
            try
            {
                SettingsApplier.ApplyFrameRate(new GameSettings { FrameCap = 60 });
                Assert.That(Application.targetFrameRate, Is.EqualTo(60));
                Assert.That(QualitySettings.vSyncCount, Is.Zero);
                SettingsApplier.ApplyFrameRate(new GameSettings { FrameCap = 0 });
                Assert.That(Application.targetFrameRate, Is.EqualTo(-1), "Без предела");
                SettingsApplier.ApplyFrameRate(new GameSettings { FrameCap = 60, VSync = true });
                Assert.That(QualitySettings.vSyncCount, Is.EqualTo(1));
                Assert.That(Application.targetFrameRate, Is.EqualTo(-1), "При vSync кадры по экрану");
            }
            finally
            {
                QualitySettings.vSyncCount = vsync;
                Application.targetFrameRate = target;
            }
        }
    }
}
