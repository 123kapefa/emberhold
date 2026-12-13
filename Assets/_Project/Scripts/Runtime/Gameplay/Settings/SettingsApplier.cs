using UnityEngine;

namespace Emberhold.Gameplay.Settings
{
    /// <summary>
    /// Применяет настройки к движку. При запуске игры, до первой сцены, загружает сохранённые и применяет их —
    /// так же раньше ставился предел 60 кадров (#151). В batchmode (тесты на Маке) экран и кадры не трогаем:
    /// там кадры не показываются, а PlayMode-тесты, ждущие кадры, шли бы медленнее.
    /// </summary>
    public static class SettingsApplier
    {
        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void ApplyOnStartup()
        {
            var settings = SettingsStore.Main.Load();
            SettingsStore.Current = settings;
            if (Application.isBatchMode)
                return;
            Apply(settings);
        }

        public static void Apply(GameSettings settings)
        {
            SettingsStore.Current = settings;
            ApplyQuality(settings);
            ApplyFrameRate(settings);
            ApplyAudio(settings);
            ApplyScreen(settings);
        }

        public static void ApplyQuality(GameSettings settings)
        {
            if (settings.QualityLevel >= 0 && settings.QualityLevel != QualitySettings.GetQualityLevel())
                QualitySettings.SetQualityLevel(settings.QualityLevel, true);
        }

        /// <summary>vSync перекрывает предел кадров: при нём кадры идут по частоте экрана.</summary>
        public static void ApplyFrameRate(GameSettings settings)
        {
            QualitySettings.vSyncCount = settings.VSync ? 1 : 0;
            Application.targetFrameRate = settings.VSync || settings.FrameCap <= 0 ? -1 : settings.FrameCap;
        }

        /// <summary>
        /// Общая громкость — сразу на весь звук. Громкость музыки и эффектов хранится в <see cref="SettingsStore.Current"/>,
        /// её прочитают источники звука, когда они появятся.
        /// </summary>
        public static void ApplyAudio(GameSettings settings)
        {
            AudioListener.volume = settings.MasterVolume;
        }

        /// <summary>Разрешение и режим окна. В редакторе окно Game не трогаем.</summary>
        public static void ApplyScreen(GameSettings settings)
        {
#if !UNITY_EDITOR
            var mode = settings.Display == DisplayMode.Fullscreen ? FullScreenMode.FullScreenWindow : FullScreenMode.Windowed;
            var width = settings.ResolutionWidth > 0 ? settings.ResolutionWidth : Screen.width;
            var height = settings.ResolutionHeight > 0 ? settings.ResolutionHeight : Screen.height;
            if (width != Screen.width || height != Screen.height || mode != Screen.fullScreenMode)
                Screen.SetResolution(width, height, mode);
#endif
        }
    }
}
