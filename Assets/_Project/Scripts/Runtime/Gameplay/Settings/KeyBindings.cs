using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Emberhold.Gameplay.Settings
{
    /// <summary>Строка экрана «Управление»: действие (или часть составного, например «вперёд» у WASD) и его клавиши.</summary>
    public sealed class KeyBindingRow
    {
        public KeyBindingRow(string section, string label, InputAction action, IReadOnlyList<int> bindingIndices)
        {
            Section = section;
            Label = label;
            Action = action;
            BindingIndices = bindingIndices;
        }

        public string Section { get; }
        public string Label { get; }
        public InputAction Action { get; }
        /// <summary>Номера привязок в <see cref="InputAction.bindings"/>: основная и, если есть, дополнительная.</summary>
        public IReadOnlyList<int> BindingIndices { get; }
    }

    /// <summary>Клавиша, назначенная двум действиям, которые не должны её делить.</summary>
    public readonly struct KeyConflict
    {
        public KeyConflict(KeyBindingRow a, int bindingA, KeyBindingRow b, int bindingB, string key)
        {
            A = a;
            BindingA = bindingA;
            B = b;
            BindingB = bindingB;
            Key = key;
        }

        public KeyBindingRow A { get; }
        public int BindingA { get; }
        public KeyBindingRow B { get; }
        public int BindingB { get; }
        public string Key { get; }
    }

    /// <summary>
    /// Переназначение клавиш (#184): какие действия показывать и как их назвать, конфликты, сохранение.
    /// Назначения игрока — это binding overrides проектных действий, JSON в PlayerPrefs; применяются при запуске
    /// до первой сцены. Подсказки в игре берут клавиши через <see cref="Key(string)"/>, а не пишут их в текст.
    /// Esc (Menu/Pause) не переназначается: им же отменяется ожидание клавиши.
    /// </summary>
    public static class KeyBindings
    {
        public const string DefaultKey = "emberhold.bindings.v1";
        public const string Group = "Keyboard&Mouse";

        private const string CameraSection = "Камера";
        private const string BuildSection = "Стройка и приказы";
        private const string OtherSection = "Прочее";

        /// <summary>Действия на экране по порядку. У составных — подписи частей.</summary>
        private static readonly (string section, string path, string label, (string part, string label)[] parts)[] Catalog =
        {
            (CameraSection, "Camera/Pan", null, new[] { ("up", "Камера: вперёд"), ("down", "Камера: назад"), ("left", "Камера: влево"), ("right", "Камера: вправо") }),
            (CameraSection, "Camera/Rotate", null, new[] { ("negative", "Камера: повернуть влево"), ("positive", "Камера: повернуть вправо") }),
            (CameraSection, "Camera/ZoomKeys", null, new[] { ("positive", "Камера: приблизить"), ("negative", "Камера: отдалить") }),
            (CameraSection, "Camera/OrbitHold", "Камера: вращать мышью (держать)", null),
            (CameraSection, "Camera/PanHold", "Камера: двигать мышью (держать)", null),
            (BuildSection, "Building/Use", "Применить инструмент", null),
            (BuildSection, "Building/ToolDig", "Инструмент: копать", null),
            (BuildSection, "Building/ToolRemove", "Инструмент: убрать сразу", null),
            (BuildSection, "Building/ToolBuild", "Инструмент: строить сразу", null),
            (BuildSection, "Building/ToolBlueprint", "Инструмент: чертёж", null),
            (BuildSection, "Building/ToolDigOrder", "Инструмент: поручить копать и рубить", null),
            (BuildSection, "Building/ToolPallet", "Инструмент: поддон", null),
            (BuildSection, "Building/ToolCampfire", "Инструмент: костёр", null),
            (BuildSection, "Building/ToolChopZone", "Инструмент: зона рубки", null),
            (BuildSection, "Building/ToolDigZone", "Инструмент: зона копки", null),
            (BuildSection, "Building/ToolGatherZone", "Инструмент: зона сбора", null),
            (BuildSection, "Building/ToolNone", "Без инструмента", null),
            (BuildSection, "Building/StartZone", "Начать зону", null),
            (BuildSection, "Building/RaisePriority", "Поднять уровень приказа (вместе с кликом)", null),
            (BuildSection, "Building/NextForm", "Следующая форма блока", null),
            (BuildSection, "Building/NextMaterial", "Следующий материал", null),
            (BuildSection, "Building/Rotate", "Повернуть блок", null),
            (BuildSection, "Building/SlabHigher", "Полублок выше, зона больше", null),
            (BuildSection, "Building/SlabLower", "Полублок ниже, зона меньше", null),
            (OtherSection, "Enemies/Strike", "Ударить ползуна", null),
            (OtherSection, "Run/Restart", "Заново после поражения", null),
            (OtherSection, "DayNight/NextPhase", "Отладка: следующая фаза суток", null),
            (OtherSection, "Lighting/AddFuel", "Отладка: полено в костёр", null),
        };

        /// <summary>Действия, которые делят клавишу по замыслу и работают в разных случаях.</summary>
        private static readonly string[][] SharedByDesign =
        {
            new[] { "Building/Use", "Enemies/Strike" },
            new[] { "Camera/OrbitHold", "Building/Rotate" },
            new[] { "Building/StartZone", "Run/Restart" },
        };

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void LoadOnStartup()
        {
            if (InputSystem.actions != null)
                Load(InputSystem.actions);
        }

        /// <summary>Строки экрана для набора действий.</summary>
        public static List<KeyBindingRow> Rows(InputActionAsset asset)
        {
            var rows = new List<KeyBindingRow>();
            foreach (var (section, path, label, parts) in Catalog)
            {
                var action = asset.FindAction(path);
                if (action == null)
                    continue;
                if (parts == null)
                {
                    var indices = new List<int>();
                    for (var i = 0; i < action.bindings.Count; i++)
                    {
                        var b = action.bindings[i];
                        if (!b.isComposite && !b.isPartOfComposite && InGroup(b))
                            indices.Add(i);
                    }
                    if (indices.Count > 0)
                        rows.Add(new KeyBindingRow(section, label, action, indices));
                    continue;
                }
                foreach (var (part, partLabel) in parts)
                {
                    var indices = new List<int>();
                    for (var i = 0; i < action.bindings.Count; i++)
                    {
                        var b = action.bindings[i];
                        if (b.isPartOfComposite && b.name == part && InGroup(b))
                            indices.Add(i);
                    }
                    if (indices.Count > 0)
                        rows.Add(new KeyBindingRow(section, partLabel, action, indices));
                }
            }
            return rows;
        }

        /// <summary>Все пары разных действий с одной клавишей, кроме общих по замыслу.</summary>
        public static List<KeyConflict> Conflicts(IReadOnlyList<KeyBindingRow> rows)
        {
            var conflicts = new List<KeyConflict>();
            var all = rows.SelectMany(r => r.BindingIndices.Select(i => (row: r, index: i))).ToList();
            for (var x = 0; x < all.Count; x++)
            for (var y = x + 1; y < all.Count; y++)
            {
                var (ra, ia) = all[x];
                var (rb, ib) = all[y];
                if (ra.Action == rb.Action)
                    continue;
                var pathA = ra.Action.bindings[ia].effectivePath;
                if (string.IsNullOrEmpty(pathA) || !string.Equals(pathA, rb.Action.bindings[ib].effectivePath, StringComparison.OrdinalIgnoreCase))
                    continue;
                if (Shared(ra.Action, rb.Action))
                    continue;
                conflicts.Add(new KeyConflict(ra, ia, rb, ib, KeyName(pathA)));
            }
            return conflicts;
        }

        public static void Save(InputActionAsset asset, string key = DefaultKey)
        {
            var json = asset.SaveBindingOverridesAsJson();
            if (string.IsNullOrEmpty(json) || json == "{\"bindings\":[]}")
                PlayerPrefs.DeleteKey(key);
            else
                PlayerPrefs.SetString(key, json);
            PlayerPrefs.Save();
        }

        public static void Load(InputActionAsset asset, string key = DefaultKey)
        {
            if (!PlayerPrefs.HasKey(key))
                return;
            try
            {
                asset.LoadBindingOverridesFromJson(PlayerPrefs.GetString(key));
            }
            catch (Exception e)
            {
                Debug.LogWarning($"[KeyBindings] Не удалось загрузить клавиши, остаются по умолчанию: {e.Message}");
                asset.RemoveAllBindingOverrides();
            }
        }

        /// <summary>Вернуть все клавиши по умолчанию и забыть сохранённые.</summary>
        public static void ResetAll(InputActionAsset asset, string key = DefaultKey)
        {
            asset.RemoveAllBindingOverrides();
            PlayerPrefs.DeleteKey(key);
            PlayerPrefs.Save();
        }

        /// <summary>
        /// Клавиша действия для подсказки, например «1», «ЛКМ», «Enter». У составных — части через «/».
        /// Путь — «Карта/Действие» в проектных действиях.
        /// </summary>
        public static string Key(string actionPath)
        {
            var action = InputSystem.actions != null ? InputSystem.actions.FindAction(actionPath) : null;
            return action != null ? Key(action) : "?";
        }

        public static string Key(InputAction action)
        {
            var names = new List<string>();
            var inComposite = false;
            for (var i = 0; i < action.bindings.Count; i++)
            {
                var b = action.bindings[i];
                if (b.isComposite)
                {
                    if (inComposite)
                        break; // У составных в подсказке — только первый набор (WASD, а не стрелки).
                    inComposite = true;
                    continue;
                }
                if (!InGroup(b))
                    continue;
                var name = KeyName(b.effectivePath);
                if (!names.Contains(name))
                    names.Add(name);
                if (!b.isPartOfComposite)
                    break; // У простых действий в подсказке — только основная клавиша.
            }
            return names.Count > 0 ? string.Join("/", names) : "—";
        }

        /// <summary>Клавиша одной привязки.</summary>
        public static string Key(InputAction action, int bindingIndex) => KeyName(action.bindings[bindingIndex].effectivePath);

        /// <summary>Понятное имя клавиши: кнопки мыши по-русски, клавиатура — как в Input System без имени устройства.</summary>
        public static string KeyName(string path)
        {
            if (string.IsNullOrEmpty(path))
                return "—";
            switch (path.ToLowerInvariant())
            {
                case "<mouse>/leftbutton": return "ЛКМ";
                case "<mouse>/rightbutton": return "ПКМ";
                case "<mouse>/middlebutton": return "СКМ";
                case "<mouse>/forwardbutton": return "Мышь 5";
                case "<mouse>/backbutton": return "Мышь 4";
                case "<keyboard>/leftshift": return "Shift";
                case "<keyboard>/rightshift": return "Правый Shift";
                case "<keyboard>/numpadenter": return "Enter (цифр.)";
            }
            return InputControlPath.ToHumanReadableString(path, InputControlPath.HumanReadableStringOptions.OmitDevice);
        }

        private static bool InGroup(InputBinding b) =>
            !string.IsNullOrEmpty(b.groups) && b.groups.Split(InputBinding.Separator).Contains(Group);

        private static bool Shared(InputAction a, InputAction b)
        {
            var pa = $"{a.actionMap.name}/{a.name}";
            var pb = $"{b.actionMap.name}/{b.name}";
            return SharedByDesign.Any(g => g.Contains(pa) && g.Contains(pb));
        }
    }
}
