using System;
using System.Collections.Generic;
using System.Linq;
using Emberhold.Gameplay.Settings;
using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Экран настроек (UI/Settings.uxml), общий для главного меню и паузы. Каждое изменение сразу применяется
    /// и сохраняется. «Назад» закрывает экран (<see cref="Closed"/>), «Сбросить» возвращает значения по умолчанию,
    /// «Управление» открывает страницу клавиш (<see cref="ControlsPage"/>).
    /// </summary>
    public sealed class SettingsScreen
    {
        private const string NoCap = "Без предела";

        private readonly VisualElement container;
        private readonly SettingsStore store;
        private readonly DropdownField resolution;
        private readonly DropdownField display;
        private readonly DropdownField quality;
        private readonly DropdownField frameCap;
        private readonly Toggle vsync;
        private readonly Slider master;
        private readonly Slider music;
        private readonly Slider effects;
        private readonly Button reset;
        private readonly Button back;
        private readonly Button controls;
        private readonly Button controlsBack;
        private readonly VisualElement settingsPage;
        private readonly List<Vector2Int> resolutions = new();

        /// <param name="container">Элемент экрана (Instance шаблона Settings) — его показываем и прячем.</param>
        /// <param name="store">Где хранить; по умолчанию — хранилище игры.</param>
        public SettingsScreen(VisualElement container, SettingsStore store = null)
        {
            this.container = container ?? throw new ArgumentNullException(nameof(container));
            this.store = store ?? SettingsStore.Main;
            resolution = container.Q<DropdownField>("resolution");
            display = container.Q<DropdownField>("display");
            quality = container.Q<DropdownField>("quality");
            frameCap = container.Q<DropdownField>("frame-cap");
            vsync = container.Q<Toggle>("vsync");
            master = container.Q<Slider>("master-volume");
            music = container.Q<Slider>("music-volume");
            effects = container.Q<Slider>("effects-volume");
            reset = container.Q<Button>("reset");
            back = container.Q<Button>("back");
            controls = container.Q<Button>("controls");
            controlsBack = container.Q<Button>("controls-back");
            settingsPage = container.Q("settings-page");
            Controls = new ControlsPage(container.Q("controls-page"));

            display.choices = new List<string> { "Во весь экран", "В окне" };
            quality.choices = QualitySettings.names.Select(QualityName).ToList();
            frameCap.choices = GameSettings.FrameCaps.Select(CapName).ToList();

            resolution.RegisterValueChangedCallback(_ => Change(s =>
            {
                var size = resolutions[Mathf.Max(0, resolution.index)];
                s.ResolutionWidth = size.x;
                s.ResolutionHeight = size.y;
            }, SettingsApplier.ApplyScreen));
            display.RegisterValueChangedCallback(_ => Change(s => s.Display = (DisplayMode)Mathf.Max(0, display.index), SettingsApplier.ApplyScreen));
            quality.RegisterValueChangedCallback(_ => Change(s => s.QualityLevel = Mathf.Max(0, quality.index), SettingsApplier.ApplyQuality));
            frameCap.RegisterValueChangedCallback(_ => Change(s => s.FrameCap = GameSettings.FrameCaps[Mathf.Max(0, frameCap.index)], SettingsApplier.ApplyFrameRate));
            vsync.RegisterValueChangedCallback(e => Change(s => s.VSync = e.newValue, SettingsApplier.ApplyFrameRate));
            master.RegisterValueChangedCallback(e => Change(s => s.MasterVolume = e.newValue, SettingsApplier.ApplyAudio));
            music.RegisterValueChangedCallback(e => Change(s => s.MusicVolume = e.newValue, SettingsApplier.ApplyAudio));
            effects.RegisterValueChangedCallback(e => Change(s => s.EffectsVolume = e.newValue, SettingsApplier.ApplyAudio));
            reset.clicked += ResetToDefaults;
            back.clicked += Close;
            controls.clicked += OpenControls;
            controlsBack.clicked += CloseControls;
            Show(false);
        }

        /// <summary>Закрыли кнопкой «Назад» или Esc.</summary>
        public event Action Closed;

        public bool IsOpen { get; private set; }

        /// <summary>Страница «Управление» (#184).</summary>
        public ControlsPage Controls { get; }

        public bool IsControlsOpen { get; private set; }

        /// <summary>Настройки, которые показывает экран (они же — текущие настройки игры).</summary>
        public GameSettings Settings => SettingsStore.Current;

        public void Open()
        {
            Fill();
            IsOpen = true;
            CloseControls();
            Show(true);
            back.Focus();
        }

        public void Close()
        {
            if (!IsOpen)
                return;
            IsOpen = false;
            Controls.Show(false);
            IsControlsOpen = false;
            Show(false);
            Closed?.Invoke();
        }

        /// <summary>Esc или «Назад»: из «Управления» — в настройки, из настроек — закрыть.</summary>
        public void Back()
        {
            if (IsControlsOpen)
                CloseControls();
            else
                Close();
        }

        public void OpenControls()
        {
            IsControlsOpen = true;
            settingsPage.style.display = DisplayStyle.None;
            Controls.Show(true);
        }

        public void CloseControls()
        {
            var wasOpen = IsControlsOpen;
            IsControlsOpen = false;
            Controls.Show(false);
            settingsPage.style.display = DisplayStyle.Flex;
            if (wasOpen)
                controls.Focus();
        }

        /// <summary>Вернуть всё по умолчанию: применить, сохранить, показать.</summary>
        public void ResetToDefaults()
        {
            var defaults = new GameSettings();
            defaults.Sanitize(QualitySettings.names.Length);
            SettingsApplier.Apply(defaults);
            store.Save(defaults);
            Fill();
        }

        private void Change(Action<GameSettings> edit, Action<GameSettings> apply)
        {
            var settings = SettingsStore.Current;
            edit(settings);
            apply(settings);
            store.Save(settings);
            frameCap.SetEnabled(!settings.VSync);
        }

        /// <summary>Значения в поля без событий изменения.</summary>
        private void Fill()
        {
            var s = SettingsStore.Current;
            FillResolutions(s);
            display.SetValueWithoutNotify(display.choices[(int)s.Display]);
            var level = s.QualityLevel >= 0 ? s.QualityLevel : QualitySettings.GetQualityLevel();
            quality.SetValueWithoutNotify(quality.choices.Count > level ? quality.choices[level] : null);
            frameCap.SetValueWithoutNotify(CapName(s.FrameCap));
            frameCap.SetEnabled(!s.VSync);
            vsync.SetValueWithoutNotify(s.VSync);
            master.SetValueWithoutNotify(s.MasterVolume);
            music.SetValueWithoutNotify(s.MusicVolume);
            effects.SetValueWithoutNotify(s.EffectsVolume);
        }

        private void FillResolutions(GameSettings s)
        {
            resolutions.Clear();
            foreach (var r in Screen.resolutions)
            {
                var size = new Vector2Int(r.width, r.height);
                if (!resolutions.Contains(size))
                    resolutions.Add(size);
            }
            var current = s.ResolutionWidth > 0 ? new Vector2Int(s.ResolutionWidth, s.ResolutionHeight) : new Vector2Int(Screen.width, Screen.height);
            if (!resolutions.Contains(current))
                resolutions.Add(current);
            resolutions.Sort((a, b) => b.x != a.x ? b.x.CompareTo(a.x) : b.y.CompareTo(a.y));
            resolution.choices = resolutions.Select(r => $"{r.x} × {r.y}").ToList();
            resolution.SetValueWithoutNotify(resolution.choices[resolutions.IndexOf(current)]);
        }

        private void Show(bool visible) => container.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;

        private static string CapName(int cap) => cap > 0 ? $"{cap} кадров" : NoCap;

        private static string QualityName(string name) => name switch
        {
            "Mobile" => "Низкое",
            "PC" => "Высокое",
            _ => name,
        };
    }
}
