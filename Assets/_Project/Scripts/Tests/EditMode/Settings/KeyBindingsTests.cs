using System.Linq;
using Emberhold.Gameplay.Settings;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;
using UnityEngine.InputSystem;

namespace Emberhold.Tests.EditMode.Settings
{
    /// <summary>Переназначение клавиш (#184): список действий, конфликты, сохранение, имена клавиш. На копии действий.</summary>
    public sealed class KeyBindingsTests
    {
        private const string AssetPath = "Assets/_Project/Input/EmberholdControls.inputactions";
        private const string TestKey = "emberhold.bindings.tests";

        private InputActionAsset asset;

        [SetUp]
        public void SetUp()
        {
            asset = Object.Instantiate(AssetDatabase.LoadAssetAtPath<InputActionAsset>(AssetPath));
            PlayerPrefs.DeleteKey(TestKey);
        }

        [TearDown]
        public void TearDown()
        {
            Object.DestroyImmediate(asset);
            PlayerPrefs.DeleteKey(TestKey);
        }

        [Test]
        public void Rows_CoverEveryKeyAndMouseButton_ExceptPointerScrollAndEsc()
        {
            var rows = KeyBindings.Rows(asset);
            var covered = rows.SelectMany(r => r.BindingIndices.Select(i => (r.Action, i))).ToHashSet();
            foreach (var map in asset.actionMaps)
            {
                if (map.name is "Player" or "UI" or "Menu" or "Dev")
                    continue;
                foreach (var action in map.actions)
                for (var i = 0; i < action.bindings.Count; i++)
                {
                    var b = action.bindings[i];
                    if (b.isComposite || b.groups != KeyBindings.Group)
                        continue;
                    if (b.path is "<Mouse>/position" or "<Mouse>/delta" or "<Mouse>/scroll/y")
                        continue;
                    Assert.That(covered.Contains((action, i)), Is.True, $"Нет строки на экране для {map.name}/{action.name} ({b.path}) — добавить в KeyBindings.Catalog");
                }
            }
            Assert.That(rows.All(r => !string.IsNullOrEmpty(r.Label)), Is.True);
        }

        [Test]
        public void Defaults_HaveNoConflicts()
        {
            var conflicts = KeyBindings.Conflicts(KeyBindings.Rows(asset));
            Assert.That(conflicts.Select(c => $"{c.Key}: {c.A.Label} / {c.B.Label}"), Is.Empty,
                "ЛКМ (стройка и удар), ПКМ (камера и поворот блока), Enter (зона и «Заново») — общие по замыслу");
        }

        [Test]
        public void ToolOnFormKey_IsConflict()
        {
            asset.FindAction("Building/ToolDig").ApplyBindingOverride(0, "<Keyboard>/g");
            var conflicts = KeyBindings.Conflicts(KeyBindings.Rows(asset));
            Assert.That(conflicts, Has.Count.EqualTo(1));
            var labels = new[] { conflicts[0].A.Label, conflicts[0].B.Label };
            Assert.That(labels, Is.EquivalentTo(new[] { "Инструмент: копать", "Следующая форма блока" }));
            Assert.That(conflicts[0].Key, Is.EqualTo("G"));
        }

        [Test]
        public void SaveLoadReset_RoundTrip()
        {
            asset.FindAction("Building/ToolDig").ApplyBindingOverride(0, "<Keyboard>/z");
            KeyBindings.Save(asset, TestKey);
            asset.RemoveAllBindingOverrides();
            Assert.That(asset.FindAction("Building/ToolDig").bindings[0].effectivePath, Is.EqualTo("<Keyboard>/1"));

            KeyBindings.Load(asset, TestKey);
            Assert.That(asset.FindAction("Building/ToolDig").bindings[0].effectivePath, Is.EqualTo("<Keyboard>/z"), "Назначение вернулось из сохранения");

            KeyBindings.ResetAll(asset, TestKey);
            Assert.That(asset.FindAction("Building/ToolDig").bindings[0].effectivePath, Is.EqualTo("<Keyboard>/1"));
            Assert.That(PlayerPrefs.HasKey(TestKey), Is.False, "Сброс забывает сохранённое");
        }

        [Test]
        public void KeyNames_ForHints()
        {
            Assert.That(KeyBindings.Key(asset.FindAction("Building/ToolDig")), Is.EqualTo("1"));
            Assert.That(KeyBindings.Key(asset.FindAction("Building/Use")), Is.EqualTo("ЛКМ"));
            Assert.That(KeyBindings.Key(asset.FindAction("Building/Rotate")), Is.EqualTo("ПКМ"));
            Assert.That(KeyBindings.Key(asset.FindAction("Building/RaisePriority")), Is.EqualTo("Shift"), "Только основная клавиша");
            Assert.That(KeyBindings.Key(asset.FindAction("Camera/Pan")), Is.EqualTo("W/S/A/D"), "Только первый набор составного");

            asset.FindAction("Building/ToolDig").ApplyBindingOverride(0, "<Keyboard>/z");
            Assert.That(KeyBindings.Key(asset.FindAction("Building/ToolDig")), Is.EqualTo("Z"), "Подсказка берёт новую клавишу");
        }
    }
}
