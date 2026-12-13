using System.Collections.Generic;
using Emberhold.Gameplay.Lighting;
using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>Полоски топлива над кострами (данные и цвета — <see cref="CampfireFuelControls"/>) и число поленьев под ними.</summary>
    public sealed class FuelBars
    {
        private readonly VisualElement layer;
        private readonly List<(VisualElement root, VisualElement fill, Label number)> pool = new();
        private int used;

        public FuelBars(VisualElement layer) => this.layer = layer;

        public int Count => used;

        public void Draw(Camera camera, CampfireFuelControls fuel)
        {
            used = 0;
            if (fuel != null && camera != null && layer.panel != null)
            {
                foreach (var fire in fuel.BarSources)
                {
                    var screen = camera.WorldToScreenPoint(fuel.BarAnchor(fire));
                    if (screen.z <= 0f)
                        continue;
                    var bar = Next();
                    var position = RuntimePanelUtils.ScreenToPanel(layer.panel, new Vector2(screen.x, Screen.height - screen.y));
                    bar.root.style.left = position.x;
                    bar.root.style.top = position.y;
                    bar.fill.style.width = Length.Percent(CampfireFuelControls.BarFraction(fire) * 100f);
                    bar.fill.style.backgroundColor = fuel.BarColor(fire);
                    bar.number.text = CampfireFuelControls.BarText(fire);
                    bar.root.style.display = DisplayStyle.Flex;
                }
            }
            for (var i = used; i < pool.Count; i++)
                pool[i].root.style.display = DisplayStyle.None;
        }

        private (VisualElement root, VisualElement fill, Label number) Next()
        {
            if (used < pool.Count)
                return pool[used++];
            var root = new VisualElement { pickingMode = PickingMode.Ignore };
            root.AddToClassList("fuel-bar");
            root.style.position = Position.Absolute;
            root.style.translate = new Translate(Length.Percent(-50), Length.Percent(-100));
            var frame = new VisualElement { pickingMode = PickingMode.Ignore };
            frame.AddToClassList("fuel-bar__frame");
            var fill = new VisualElement { pickingMode = PickingMode.Ignore };
            fill.AddToClassList("fuel-bar__fill");
            frame.Add(fill);
            var number = new Label { pickingMode = PickingMode.Ignore };
            number.AddToClassList("fuel-bar__number");
            root.Add(frame);
            root.Add(number);
            layer.Add(root);
            var bar = (root, fill, number);
            pool.Add(bar);
            used++;
            return bar;
        }
    }
}
