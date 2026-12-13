using System.Collections.Generic;
using Emberhold.Gameplay.Settings;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Menu
{
    /// <summary>
    /// Страница «Управление» в настройках (#184): все действия с клавишами, щелчок по клавише — ждать новую
    /// (Esc — отмена), предупреждение, если клавиша уже у другого действия, «Сбросить клавиши».
    /// Каждое назначение сразу сохраняется (<see cref="KeyBindings"/>).
    /// </summary>
    public sealed class ControlsPage
    {
        private static int lastRebindFrame = -1;
        private static bool rebinding;

        private readonly VisualElement page;
        private readonly ScrollView list;
        private readonly Label conflictsLabel;
        private readonly InputActionAsset asset;
        private readonly List<KeyBindingRow> rows;
        private readonly Dictionary<(InputAction, int), Button> buttons = new();
        private InputActionRebindingExtensions.RebindingOperation operation;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics()
        {
            lastRebindFrame = -1;
            rebinding = false;
        }

        public ControlsPage(VisualElement page, InputActionAsset asset = null)
        {
            this.page = page;
            this.asset = asset != null ? asset : InputSystem.actions;
            list = page.Q<ScrollView>("bindings");
            conflictsLabel = page.Q<Label>("conflicts");
            page.Q<Button>("reset-keys").clicked += ResetAll;
            rows = KeyBindings.Rows(this.asset);
            Build();
        }

        /// <summary>Esc сейчас занят ожиданием клавиши (или только что отменил его) — паузе его не трогать.</summary>
        public static bool BlocksEscape => rebinding || lastRebindFrame == Time.frameCount;

        public IReadOnlyList<KeyBindingRow> Rows => rows;

        public bool IsWaitingForKey => operation != null;

        public void Show(bool visible)
        {
            if (!visible)
                CancelRebind();
            else
                Refresh();
            page.style.display = visible ? DisplayStyle.Flex : DisplayStyle.None;
        }

        public void ResetAll()
        {
            CancelRebind();
            KeyBindings.ResetAll(asset);
            Refresh();
        }

        /// <summary>Назначить клавишу без ожидания нажатия (тесты): путь вида «&lt;Keyboard&gt;/g».</summary>
        public void Assign(KeyBindingRow row, int bindingIndex, string path)
        {
            row.Action.ApplyBindingOverride(bindingIndex, path);
            KeyBindings.Save(asset);
            Refresh();
        }

        /// <summary>Тексты клавиш и конфликты по текущим назначениям.</summary>
        public void Refresh()
        {
            foreach (var ((action, index), button) in buttons)
            {
                button.text = KeyBindings.Key(action, index);
                button.RemoveFromClassList("binding-key--conflict");
            }
            var conflicts = KeyBindings.Conflicts(rows);
            var lines = new List<string>();
            foreach (var c in conflicts)
            {
                Mark(c.A.Action, c.BindingA);
                Mark(c.B.Action, c.BindingB);
                lines.Add($"«{c.Key}» у двух действий: {c.A.Label} и {c.B.Label}");
            }
            conflictsLabel.text = string.Join("\n", lines);
            conflictsLabel.style.display = lines.Count > 0 ? DisplayStyle.Flex : DisplayStyle.None;
        }

        private void Build()
        {
            list.Clear();
            buttons.Clear();
            string section = null;
            foreach (var row in rows)
            {
                if (row.Section != section)
                {
                    section = row.Section;
                    var header = new Label(section);
                    header.AddToClassList("section");
                    list.Add(header);
                }
                var line = new VisualElement();
                line.AddToClassList("binding-row");
                var label = new Label(row.Label);
                label.AddToClassList("binding-label");
                line.Add(label);
                foreach (var index in row.BindingIndices)
                {
                    var button = new Button();
                    button.AddToClassList("binding-key");
                    var r = row;
                    var i = index;
                    button.clicked += () => StartRebind(r, i);
                    buttons[(row.Action, index)] = button;
                    line.Add(button);
                }
                list.Add(line);
            }
        }

        private void StartRebind(KeyBindingRow row, int bindingIndex)
        {
            if (operation != null)
                return;
            var action = row.Action;
            var wasEnabled = action.enabled;
            action.Disable(); // Включённое действие Input System переназначать не даёт.
            buttons[(action, bindingIndex)].text = "Нажмите клавишу…";
            rebinding = true;
            operation = action.PerformInteractiveRebinding(bindingIndex)
                .WithControlsHavingToMatchPath("<Keyboard>")
                .WithControlsHavingToMatchPath("<Mouse>")
                .WithControlsExcluding("<Mouse>/position")
                .WithControlsExcluding("<Mouse>/delta")
                .WithControlsExcluding("<Mouse>/scroll")
                .WithExpectedControlType("Button")
                .WithCancelingThrough("<Keyboard>/escape")
                .OnMatchWaitForAnother(0.1f)
                .OnComplete(_ => Finish(action, wasEnabled, true))
                .OnCancel(_ => Finish(action, wasEnabled, false))
                .Start();
        }

        private void Finish(InputAction action, bool wasEnabled, bool assigned)
        {
            operation?.Dispose();
            operation = null;
            rebinding = false;
            lastRebindFrame = Time.frameCount;
            if (wasEnabled)
                action.Enable();
            if (assigned)
                KeyBindings.Save(asset);
            Refresh();
        }

        private void CancelRebind() => operation?.Cancel();

        private void Mark(InputAction action, int index)
        {
            if (buttons.TryGetValue((action, index), out var button))
                button.AddToClassList("binding-key--conflict");
        }
    }
}
