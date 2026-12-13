using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>
    /// Надписи над точками мира (над рабочими, поддонами, зонами, кострами) в слое HUD. Каждый кадр: <see cref="Begin"/>,
    /// <see cref="Add"/> на каждую надпись, <see cref="End"/>. Элементы переиспользуются; надпись нижним краем по центру над точкой.
    /// </summary>
    public sealed class WorldLabels
    {
        private readonly VisualElement layer;
        private readonly string className;
        private readonly List<Label> pool = new();
        private int used;

        public WorldLabels(VisualElement layer, string className)
        {
            this.layer = layer;
            this.className = className;
        }

        public int Count => used;

        public void Begin() => used = 0;

        /// <summary>Надпись над точкой мира; за камерой не рисуется. Возвращает элемент (для полосок и цвета) или null.</summary>
        public Label Add(Camera camera, Vector3 world, string text, Color? color = null)
        {
            if (string.IsNullOrEmpty(text) || layer.panel == null)
                return null;
            var screen = camera.WorldToScreenPoint(world);
            if (screen.z <= 0f)
                return null;
            var label = Next();
            var position = RuntimePanelUtils.ScreenToPanel(layer.panel, new Vector2(screen.x, Screen.height - screen.y));
            label.style.left = position.x;
            label.style.top = position.y;
            label.text = text;
            if (color.HasValue)
                label.style.color = color.Value;
            else
                label.style.color = StyleKeyword.Null;
            label.style.display = DisplayStyle.Flex;
            return label;
        }

        public void End()
        {
            for (var i = used; i < pool.Count; i++)
                pool[i].style.display = DisplayStyle.None;
        }

        private Label Next()
        {
            if (used < pool.Count)
                return pool[used++];
            var label = new Label { pickingMode = PickingMode.Ignore };
            label.AddToClassList("world-label");
            label.AddToClassList(className);
            label.style.position = Position.Absolute;
            label.style.translate = new Translate(Length.Percent(-50), Length.Percent(-100));
            layer.Add(label);
            pool.Add(label);
            used++;
            return label;
        }
    }
}
