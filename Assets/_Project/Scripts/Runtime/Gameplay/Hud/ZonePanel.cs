using System;
using System.Collections.Generic;
using Emberhold.Gameplay.Workers;
using UnityEngine.UIElements;
using Keys = Emberhold.Gameplay.Settings.KeyBindings;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>
    /// Панель выбранной зоны (#167, #136, #88) внизу по центру: радиус круга или режим, размер и высоты зоны копки,
    /// приоритет, сколько людей, «Начать» у черновика, «Снять зону», «Закрыть». Строки собраны один раз, каждый кадр
    /// обновляются значения и доступность кнопок; кнопки читают зону в момент нажатия.
    /// </summary>
    public sealed class ZonePanel
    {
        private readonly VisualElement panel;
        private readonly Label draftNote;
        private readonly Label kindNote;
        private readonly VisualElement modeRow;
        private readonly Dictionary<LevelZoneMode, Button> modeButtons = new();
        private readonly Stepper radius;
        private readonly Stepper length;
        private readonly Stepper width;
        private readonly Stepper top;
        private readonly Stepper level;
        private readonly Stepper bottom;
        private readonly Stepper priority;
        private readonly Stepper people;
        private readonly Label orders;
        private readonly Button start;
        private WorkerCrew crew;

        public ZonePanel(VisualElement panel)
        {
            this.panel = panel;
            draftNote = Note("Черновик: рабочие не придут, пока не нажмёшь «Начать»");
            kindNote = Note(null);

            modeRow = Row("Режим");
            foreach (var mode in WorkZoneView.Modes)
            {
                var m = mode;
                var button = new Button(() => Do(z => { if (z is LevelZone lz && lz.Mode != m) crew.Zones.SetMode(lz, m, crew.Orders); }))
                    { text = WorkZoneView.ModeVerb(mode) };
                button.AddToClassList("hud-button");
                button.AddToClassList("zone-mode");
                modeButtons[mode] = button;
                modeRow.Add(button);
            }
            panel.Add(modeRow);

            radius = new Stepper(this, "Радиус", step => Do(z => { if (z is CircleZone c) crew.Zones.SetRadius(c, c.Radius + step, crew.Orders); }));
            length = new Stepper(this, "Длина", step => Do(z => { if (z is LevelZone l) crew.Zones.SetSize(l, l.Size + new UnityEngine.Vector2Int(step, 0), crew.Orders); }));
            width = new Stepper(this, "Ширина", step => Do(z => { if (z is LevelZone l) crew.Zones.SetSize(l, l.Size + new UnityEngine.Vector2Int(0, step), crew.Orders); }));
            top = new Stepper(this, "Верх", step => Do(z => { if (z is LevelZone l) crew.Zones.SetTop(l, l.Top + step, crew.Orders); }));
            level = new Stepper(this, "Уровень", step => Do(z => { if (z is LevelZone l) crew.Zones.SetLevel(l, l.Level + step, crew.Orders); }));
            bottom = new Stepper(this, "Низ", step => Do(z => { if (z is LevelZone l) crew.Zones.SetBottom(l, l.Bottom + step, crew.Orders); }));
            priority = new Stepper(this, "Приоритет", step => Do(z => crew.Zones.SetPriority(z, z.Priority + step)));
            people = new Stepper(this, "Людей", step => Do(z => crew.Zones.SetMaxWorkers(z, z.Assignment.MaxWorkers + step, crew.Workers.Count)));
            orders = Note(null);

            var buttons = new VisualElement { pickingMode = PickingMode.Ignore };
            buttons.AddToClassList("zone-buttons");
            start = Button(buttons, null, () => Do(z => crew.StartZone(z)));
            Button(buttons, "Снять зону", () => Do(z => crew.RemoveZone(z)));
            Button(buttons, "Закрыть", () => { if (crew != null) crew.SelectedZone = null; });
            panel.Add(buttons);
            panel.style.display = DisplayStyle.None;
        }

        public bool IsShown => panel.style.display == DisplayStyle.Flex;

        /// <summary>Показать панель зоны, если вид зон её открыл; иначе спрятать.</summary>
        public void Refresh(WorkerCrew crew)
        {
            this.crew = crew;
            var zone = crew != null && crew.ZoneView != null && crew.ZoneView.PanelShown ? crew.SelectedZone : null;
            panel.style.display = zone != null ? DisplayStyle.Flex : DisplayStyle.None;
            if (zone == null)
                return;

            Show(draftNote, zone.IsDraft);
            var circle = zone as CircleZone;
            var levelZone = zone as LevelZone;
            kindNote.text = levelZone != null ? WorkZoneView.ModeHint(levelZone.Mode)
                : zone is GatherZone ? "Зона сбора: трава с кустов в круге, голые ждут"
                : "Зона рубки: деревья и пни в круге";

            radius.Show(circle != null);
            if (circle != null)
                radius.Set(circle.Radius.ToString(), circle.Radius > CircleZone.MinRadius, circle.Radius < CircleZone.MaxRadius);

            Show(modeRow, levelZone != null);
            length.Show(levelZone != null);
            width.Show(levelZone != null);
            top.Show(levelZone != null);
            level.Show(levelZone != null);
            bottom.Show(levelZone != null);
            if (levelZone != null)
            {
                foreach (var (mode, button) in modeButtons)
                    button.EnableInClassList("zone-mode--active", levelZone.Mode == mode);
                length.Set(levelZone.Size.x.ToString(), levelZone.Size.x > LevelZone.MinSize, levelZone.Size.x < LevelZone.MaxSize);
                width.Set(levelZone.Size.y.ToString(), levelZone.Size.y > LevelZone.MinSize, levelZone.Size.y < LevelZone.MaxSize);
                top.Set($"высота {levelZone.Top}", levelZone.Top > 0, true);
                level.Set($"высота {levelZone.Level}", levelZone.Level > 0, true);
                bottom.Set($"высота {levelZone.Bottom}", levelZone.Bottom > 0, true);
            }

            priority.Set(PriorityLabel.Name(zone.Priority), zone.Priority > OrderPriority.Normal, zone.Priority < OrderPriority.Urgent);
            var max = zone.Assignment.MaxWorkers;
            people.Set($"{max} (сейчас {zone.Assignment.Workers.Count})", max > 1, max < crew.Workers.Count);
            orders.text = $"Приказов в зоне: {zone.Assignment.Orders.Count}";
            Show(start, zone.IsDraft);
            start.text = $"Начать ({Keys.Key("Building/StartZone")})";
        }

        private void Do(Action<WorkZone> action)
        {
            if (crew != null && crew.SelectedZone is { } zone)
                action(zone);
        }

        private Label Note(string text)
        {
            var label = new Label(text) { pickingMode = PickingMode.Ignore };
            label.AddToClassList("zone-note");
            panel.Add(label);
            return label;
        }

        private VisualElement Row(string title)
        {
            var row = new VisualElement { pickingMode = PickingMode.Ignore };
            row.AddToClassList("zone-row");
            var label = new Label(title) { pickingMode = PickingMode.Ignore };
            label.AddToClassList("zone-row__title");
            row.Add(label);
            return row;
        }

        private static Button Button(VisualElement parent, string text, Action onClick)
        {
            var button = new Button(onClick) { text = text };
            button.AddToClassList("hud-button");
            parent.Add(button);
            return button;
        }

        private static void Show(VisualElement element, bool visible) =>
            element.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;

        /// <summary>Строка «название [−] значение [+]».</summary>
        private sealed class Stepper
        {
            private readonly VisualElement row;
            private readonly Button lower;
            private readonly Button raise;
            private readonly Label value;

            public Stepper(ZonePanel owner, string title, Action<int> step)
            {
                row = owner.Row(title);
                lower = ZonePanel.Button(row, "−", () => step(-1));
                lower.AddToClassList("zone-step");
                value = new Label { pickingMode = PickingMode.Ignore };
                value.AddToClassList("zone-row__value");
                row.Add(value);
                raise = ZonePanel.Button(row, "+", () => step(1));
                raise.AddToClassList("zone-step");
                owner.panel.Add(row);
            }

            public void Show(bool visible) => ZonePanel.Show(row, visible);

            public void Set(string text, bool canLower, bool canRaise)
            {
                value.text = text;
                lower.SetEnabled(canLower);
                raise.SetEnabled(canRaise);
            }
        }
    }
}
