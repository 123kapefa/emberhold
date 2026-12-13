using System.Linq;
using Emberhold.Gameplay.DayNight;
using Emberhold.Gameplay.Enemies;
using Emberhold.Gameplay.Items;
using Emberhold.Gameplay.Run;
using Emberhold.World;
using Emberhold.World.Items;
using UnityEngine;
using UnityEngine.UIElements;

namespace Emberhold.Gameplay.Dev
{
    /// <summary>
    /// Вкладка «Мир» (#187): быстро попасть в нужную ситуацию. Время — к ночи или к утру, скорость ×1/×4/×10;
    /// ползуны — выпустить или убрать всех, туман; ресурсы у главного костра; бессмертные костры.
    /// Команды — открытые методы: их же зовут тесты.
    /// </summary>
    public sealed class WorldTab : DevTab
    {
        /// <summary>Что и сколько кладёт «Выдать ресурсы».</summary>
        public static readonly (string itemId, int count, string name)[] GivenResources = { ("wood", 10, "брёвна"), ("stone", 10, "камень"), ("grass", 10, "трава") };

        public static readonly float[] Speeds = { 1f, 4f, 10f };

        private Label timeLine;
        private Label crawlerLine;
        private Button fog;
        private Button immortal;

        public override string Title => "Мир";

        public override int Order => 10;

        public override VisualElement Build()
        {
            var root = new VisualElement();
            root.Add(Section("Время"));
            root.Add(timeLine = Line());
            root.Add(Row(DevButton("К ночи", SkipToNight), DevButton("К утру", SkipToMorning)));
            root.Add(Row(Speeds.Select(s => DevButton($"×{s:0}", () => SetSpeed(s))).ToArray()));

            root.Add(Section("Ползуны"));
            root.Add(crawlerLine = Line());
            root.Add(Row(DevButton("Выпустить 1", () => SpawnCrawlers(1)), DevButton("Выпустить 5", () => SpawnCrawlers(5)),
                DevButton("Убрать всех", ClearCrawlers)));
            root.Add(Line("Ползун — пока единственный враг. Выходят только при горящем огне, не больше предела живых."));
            root.Add(fog = DevButton(null, ToggleFog));

            root.Add(Section("Ресурсы и костры"));
            root.Add(DevButton("Выдать ресурсы у костра", () => GiveResources()));
            root.Add(Line(string.Join(", ", GivenResources.Select(r => $"{r.name} ×{r.count}")) + " — кучками рядом, рабочие разнесут по поддонам"));
            root.Add(immortal = DevButton(null, () => DevCheats.ImmortalFires = !DevCheats.ImmortalFires));
            root.Add(Line("Границы света видны всегда (жёлтый круг), зоны работ — при выбранном инструменте зон."));
            return root;
        }

        public override void Tick()
        {
            var dayNight = Object.FindAnyObjectByType<DayNightCycle>();
            timeLine.text = dayNight != null
                ? $"Сутки {dayNight.DayNumber}, {PhaseName(dayNight.Phase)}; скорость ×{Time.timeScale:0.##}"
                : "Смены суток в сцене нет";
            var spawner = Object.FindAnyObjectByType<CrawlerSpawner>();
            crawlerLine.text = spawner != null ? $"Живых ползунов: {spawner.Crawlers.Count}" : "Спаунера ползунов в сцене нет";
            fog.text = spawner != null && spawner.FogEnabled ? "Туман: выключить" : "Туман: включить";
            fog.SetEnabled(spawner != null && spawner.HasFog);
            immortal.text = DevCheats.ImmortalFires ? "Бессмертные костры: включены" : "Бессмертные костры: выключены";
            immortal.EnableInClassList("dev-button--on", DevCheats.ImmortalFires);
        }

        /// <summary>Пропустить фазы до ночи (если уже ночь — до следующей).</summary>
        public void SkipToNight() => SkipTo(DayPhase.Night);

        /// <summary>Пропустить фазы до дня (утро после рассвета).</summary>
        public void SkipToMorning() => SkipTo(DayPhase.Day);

        public void SetSpeed(float speed)
        {
            var run = Object.FindAnyObjectByType<RunController>();
            if (run != null && run.IsGameOver)
                return; // Под экраном проигрыша время стоит.
            Time.timeScale = speed;
        }

        /// <summary>Выпустить ползунов; возвращает, сколько вышло (предел живых и горящий огонь — как в игре).</summary>
        public int SpawnCrawlers(int count)
        {
            var spawner = Object.FindAnyObjectByType<CrawlerSpawner>();
            if (spawner == null)
                return 0;
            var spawned = 0;
            for (var i = 0; i < count; i++)
                spawned += spawner.TrySpawn() != null ? 1 : 0;
            return spawned;
        }

        /// <summary>Убрать всех ползунов (растворяются, в счёт убитых не идут).</summary>
        public void ClearCrawlers()
        {
            var spawner = Object.FindAnyObjectByType<CrawlerSpawner>();
            if (spawner == null)
                return;
            foreach (var crawler in spawner.Crawlers.ToList())
                crawler.Dissolve();
        }

        public void ToggleFog() => Object.FindAnyObjectByType<CrawlerSpawner>()?.ToggleFog();

        /// <summary>Положить ресурсы кучками на землю рядом с главным костром; рабочие разнесут их по поддонам.</summary>
        public bool GiveResources()
        {
            var run = Object.FindAnyObjectByType<RunController>();
            var view = Object.FindAnyObjectByType<VoxelWorldView>();
            var dropped = Object.FindAnyObjectByType<DroppedItemsView>();
            if (run == null || run.Campfire == null || view == null || view.World == null || dropped == null || dropped.Items == null)
                return false;
            var fire = view.transform.InverseTransformPoint(run.Campfire.transform.position);
            for (var i = 0; i < GivenResources.Length; i++)
            {
                var (itemId, count, _) = GivenResources[i];
                var cell = new Vector3Int(Mathf.FloorToInt(fire.x) + 2 + i, Mathf.FloorToInt(fire.y) + 3, Mathf.FloorToInt(fire.z) + 2);
                dropped.Items.Drop(view.World, cell, new ItemDrop(itemId, count));
            }
            return true;
        }

        private static void SkipTo(DayPhase phase)
        {
            var dayNight = Object.FindAnyObjectByType<DayNightCycle>();
            if (dayNight == null)
                return;
            for (var i = 0; i < 4; i++)
            {
                dayNight.SkipToNextPhase();
                if (dayNight.Phase == phase)
                    return;
            }
        }

        private static VisualElement Row(params VisualElement[] items)
        {
            var row = new VisualElement();
            row.AddToClassList("dev-row");
            foreach (var item in items)
                row.Add(item);
            return row;
        }

        private static string PhaseName(DayPhase phase) => phase switch
        {
            DayPhase.Day => "день",
            DayPhase.Dusk => "сумерки",
            DayPhase.Night => "ночь",
            _ => "рассвет",
        };
    }
}
