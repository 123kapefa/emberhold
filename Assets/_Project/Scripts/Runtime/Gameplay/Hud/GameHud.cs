using System.Collections.Generic;
using Emberhold.Gameplay.Building;
using Emberhold.Gameplay.DayNight;
using Emberhold.Gameplay.Enemies;
using Emberhold.Gameplay.Lighting;
using Emberhold.Gameplay.Menu;
using Emberhold.Gameplay.Run;
using Emberhold.Gameplay.Workers;
using UnityEngine;
using UnityEngine.UIElements;
using Keys = Emberhold.Gameplay.Settings.KeyBindings;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>
    /// Игровой интерфейс на UI Toolkit (#185, разметка — UI/GameHud.uxml), вместо отладочного OnGUI. Системы сами не рисуют,
    /// а отдают данные; HUD каждый кадр показывает: строки состояния справа сверху (сутки, костры, ползуны, счёт)
    /// и кнопки отладки, панель инструментов слева, подсказку у курсора, надписи над рабочими, поддонами, приказами и зонами,
    /// полоски топлива над кострами, панель выбранной зоны, отсчёт и экран проигрыша. На паузе HUD спрятан целиком.
    /// Щелчок по кнопкам и панелям не проходит в мир (<see cref="HudPointer"/>).
    /// </summary>
    [RequireComponent(typeof(UIDocument))]
    public sealed class GameHud : MonoBehaviour
    {
        [Tooltip("Если пусто — Camera.main.")]
        [SerializeField] private Camera targetCamera;

        private VisualElement root;
        private VisualElement hud;
        private Label dayLine;
        private Label fuelLine;
        private Label crawlerLine;
        private Label scoreLine;
        private Button toggleFog;
        private Button spawnCrawler;
        private VisualElement tools;
        private readonly List<Label> toolLines = new();
        private Label cursorHint;
        private Label countdown;
        private VisualElement defeat;
        private Label defeatNights;
        private Label defeatKills;
        private Button restart;
        private WorldLabels workerLabels;
        private WorldLabels orderLabels;
        private WorldLabels zoneLabels;
        private FuelBars fuelBars;
        private ZonePanel zonePanel;

        private DayNightCycle dayNight;
        private CampfireFuelControls fuel;
        private CrawlerSpawner spawner;
        private RunController run;
        private BlockEditController blockEdit;
        private WorkerCrew crew;
        private PauseMenuController pause;

        public bool IsHidden => hud != null && hud.style.display == DisplayStyle.None;

        /// <summary>Сколько надписей над рабочими сейчас на экране (тесты).</summary>
        public int WorkerLabelCount => workerLabels?.Count ?? 0;

        public int FuelBarCount => fuelBars?.Count ?? 0;

        public bool IsZonePanelShown => zonePanel != null && zonePanel.IsShown;

        public bool IsDefeatShown => defeat != null && defeat.style.display == DisplayStyle.Flex;

        private void OnEnable()
        {
            root = GetComponent<UIDocument>().rootVisualElement;
            root.pickingMode = PickingMode.Ignore;
            hud = root.Q("hud");
            dayLine = root.Q<Label>("day-line");
            fuelLine = root.Q<Label>("fuel-line");
            crawlerLine = root.Q<Label>("crawler-line");
            scoreLine = root.Q<Label>("score-line");
            toggleFog = root.Q<Button>("toggle-fog");
            spawnCrawler = root.Q<Button>("spawn-crawler");
            tools = root.Q("tools");
            cursorHint = root.Q<Label>("cursor-hint");
            countdown = root.Q<Label>("countdown");
            defeat = root.Q("defeat");
            defeatNights = root.Q<Label>("defeat-nights");
            defeatKills = root.Q<Label>("defeat-kills");
            restart = root.Q<Button>("restart");
            var world = root.Q("world-labels");
            fuelBars = new FuelBars(world);
            zoneLabels = new WorldLabels(world, "world-label--zone");
            orderLabels = new WorldLabels(world, "world-label--order");
            workerLabels = new WorldLabels(world, "world-label--worker");
            zonePanel = new ZonePanel(root.Q("zone-panel"));

            toggleFog.clicked += ToggleFog;
            spawnCrawler.clicked += SpawnCrawler;
            restart.clicked += Restart;
            HudPointer.Register(IsOverUi);
        }

        private void OnDisable()
        {
            HudPointer.Unregister(IsOverUi);
            if (toggleFog != null)
                toggleFog.clicked -= ToggleFog;
            if (spawnCrawler != null)
                spawnCrawler.clicked -= SpawnCrawler;
            if (restart != null)
                restart.clicked -= Restart;
        }

        private void Start() => FindSystems();

        private void LateUpdate()
        {
            if (hud == null)
                return;
            if (pause != null && pause.IsPaused)
            {
                hud.style.display = DisplayStyle.None;
                return;
            }
            hud.style.display = DisplayStyle.Flex;
            var camera = targetCamera != null ? targetCamera : Camera.main;

            SetLine(dayLine, dayNight != null ? dayNight.HudLine : null);
            SetLine(fuelLine, fuel != null ? fuel.HudLine : null);
            if (fuel != null)
                fuelLine.style.color = fuel.HudColor;
            SetLine(crawlerLine, spawner != null ? spawner.HudLine : null);
            SetLine(scoreLine, run != null ? run.ScoreLine : null);
            toggleFog.style.display = spawner != null && spawner.HasFog ? DisplayStyle.Flex : DisplayStyle.None;
            spawnCrawler.style.display = spawner != null ? DisplayStyle.Flex : DisplayStyle.None;
            if (spawner != null)
                toggleFog.text = spawner.FogEnabled ? "Туман: выключить" : "Туман: включить";

            DrawTools();
            DrawCursorHint();
            DrawWorld(camera);
            zonePanel.Refresh(crew);
            DrawDefeat();
        }

        /// <summary>Найти системы сцены. Без какой-то системы её часть HUD просто пустая.</summary>
        public void FindSystems()
        {
            dayNight = FindAnyObjectByType<DayNightCycle>();
            fuel = FindAnyObjectByType<CampfireFuelControls>();
            spawner = FindAnyObjectByType<CrawlerSpawner>();
            run = FindAnyObjectByType<RunController>();
            blockEdit = FindAnyObjectByType<BlockEditController>();
            crew = FindAnyObjectByType<WorkerCrew>();
            pause = FindAnyObjectByType<PauseMenuController>();
        }

        private void DrawTools()
        {
            var i = 0;
            if (blockEdit != null && blockEdit.isActiveAndEnabled)
            {
                foreach (var (text, highlight) in blockEdit.HintLines())
                {
                    if (i == toolLines.Count)
                    {
                        var label = new Label { pickingMode = PickingMode.Ignore };
                        label.AddToClassList("tool-line");
                        tools.Add(label);
                        toolLines.Add(label);
                    }
                    var line = toolLines[i++];
                    line.text = highlight ? $"▶ {text}" : text;
                    line.EnableInClassList("tool-line--active", highlight);
                    line.style.display = DisplayStyle.Flex;
                }
            }
            for (var j = i; j < toolLines.Count; j++)
                toolLines[j].style.display = DisplayStyle.None;
            tools.style.display = i > 0 ? DisplayStyle.Flex : DisplayStyle.None;
        }

        private void DrawCursorHint()
        {
            var message = blockEdit != null && blockEdit.isActiveAndEnabled ? blockEdit.CursorMessage : null;
            if (message == null || root.panel == null)
            {
                cursorHint.style.display = DisplayStyle.None;
                return;
            }
            var pointer = blockEdit.PointerPosition;
            var position = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(pointer.x, Screen.height - pointer.y));
            cursorHint.style.left = position.x + 16f;
            cursorHint.style.top = position.y - 8f;
            cursorHint.text = message;
            cursorHint.style.display = DisplayStyle.Flex;
        }

        private void DrawWorld(Camera camera)
        {
            zoneLabels.Begin();
            orderLabels.Begin();
            workerLabels.Begin();
            if (camera != null && crew != null)
            {
                if (crew.ZoneView != null)
                {
                    foreach (var (world, text) in crew.ZoneView.WorldLabels())
                        zoneLabels.Add(camera, world, text);
                }
                foreach (var (world, text) in crew.WorldLabels())
                    orderLabels.Add(camera, world, text);
                if (crew.StatusView != null)
                {
                    foreach (var (world, text, color) in crew.StatusView.WorldLabels())
                        workerLabels.Add(camera, world, text, color);
                }
            }
            zoneLabels.End();
            orderLabels.End();
            workerLabels.End();
            fuelBars.Draw(camera, fuel);
        }

        private void DrawDefeat()
        {
            var counting = run != null && run.Countdown != null && run.Countdown.IsCounting;
            countdown.style.display = counting ? DisplayStyle.Flex : DisplayStyle.None;
            if (counting)
                countdown.text = $"Костёр погас! Разожгите его за {Mathf.CeilToInt(run.Countdown.Remaining)} с\n({Keys.Key("Lighting/AddFuel")} — подбросить полено)";
            var over = run != null && run.IsGameOver;
            defeat.style.display = over ? DisplayStyle.Flex : DisplayStyle.None;
            if (over)
            {
                defeatNights.text = $"Пережито ночей: {run.Score.NightsSurvived}";
                defeatKills.text = $"Убито ползунов: {run.Score.CrawlersKilled}";
                restart.text = $"Заново ({Keys.Key("Run/Restart")})";
            }
        }

        /// <summary>Курсор (экранные координаты ввода) над кнопкой или панелью HUD.</summary>
        public bool IsOverUi(Vector2 pointer)
        {
            if (root?.panel == null || IsHidden)
                return false;
            var position = RuntimePanelUtils.ScreenToPanel(root.panel, new Vector2(pointer.x, Screen.height - pointer.y));
            // Меню паузы живёт в той же панели (общие PanelSettings): считаем только элементы HUD.
            for (var e = root.panel.Pick(position); e != null; e = e.parent)
            {
                if (e == hud)
                    return true;
            }
            return false;
        }

        private void ToggleFog() => spawner?.ToggleFog();

        private void SpawnCrawler() => spawner?.TrySpawn();

        private void Restart() => run?.Restart();

        private static void SetLine(Label label, string text)
        {
            label.text = text ?? string.Empty;
            label.style.display = string.IsNullOrEmpty(text) ? DisplayStyle.None : DisplayStyle.Flex;
        }
    }
}
