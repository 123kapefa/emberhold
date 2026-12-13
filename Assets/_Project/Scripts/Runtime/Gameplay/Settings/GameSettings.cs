using System;
using UnityEngine;

namespace Emberhold.Gameplay.Settings
{
    public enum DisplayMode
    {
        /// <summary>Во весь экран без рамки (FullScreenWindow).</summary>
        Fullscreen,
        Windowed,
    }

    /// <summary>
    /// Настройки игрока: графика и звук (#183). Хранятся JSON-ом в <see cref="SettingsStore"/>, применяются
    /// <see cref="SettingsApplier"/>. Поля открыты для JsonUtility.
    /// </summary>
    [Serializable]
    public sealed class GameSettings
    {
        /// <summary>Пределы кадров в выпадающем списке; 0 — без предела.</summary>
        public static readonly int[] FrameCaps = { 30, 60, 120, 144, 0 };

        public const int DefaultFrameCap = 60;

        /// <summary>Разрешение; 0 × 0 — как сейчас у экрана (первый запуск).</summary>
        public int ResolutionWidth;
        public int ResolutionHeight;
        public DisplayMode Display = DisplayMode.Fullscreen;
        /// <summary>Уровень качества из QualitySettings; -1 — уровень проекта по умолчанию.</summary>
        public int QualityLevel = -1;
        /// <summary>Кадров в секунду; 0 — без предела. Без предела ноутбук греется (#151).</summary>
        public int FrameCap = DefaultFrameCap;
        /// <summary>Вертикальная синхронизация: кадры по частоте экрана, предел кадров тогда не действует.</summary>
        public bool VSync;
        public float MasterVolume = 1f;
        public float MusicVolume = 0.8f;
        public float EffectsVolume = 1f;

        public GameSettings Clone() => (GameSettings)MemberwiseClone();

        /// <summary>Привести в порядок то, что пришло из файла: громкость 0–1, известный предел, существующий уровень качества.</summary>
        public void Sanitize(int qualityLevelCount)
        {
            MasterVolume = Mathf.Clamp01(MasterVolume);
            MusicVolume = Mathf.Clamp01(MusicVolume);
            EffectsVolume = Mathf.Clamp01(EffectsVolume);
            if (Array.IndexOf(FrameCaps, FrameCap) < 0)
                FrameCap = DefaultFrameCap;
            if (QualityLevel < -1 || QualityLevel >= qualityLevelCount)
                QualityLevel = -1;
            if (ResolutionWidth <= 0 || ResolutionHeight <= 0)
                ResolutionWidth = ResolutionHeight = 0;
            if (!Enum.IsDefined(typeof(DisplayMode), Display))
                Display = DisplayMode.Fullscreen;
        }
    }
}
