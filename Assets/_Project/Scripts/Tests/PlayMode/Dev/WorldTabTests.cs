using System.Collections;
using System.Linq;
using Emberhold.Gameplay.DayNight;
using Emberhold.Gameplay.Dev;
using Emberhold.Gameplay.Enemies;
using Emberhold.Gameplay.Items;
using Emberhold.Gameplay.Menu;
using Emberhold.Gameplay.Run;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;

namespace Emberhold.Tests.PlayMode.Dev
{
    /// <summary>Вкладка «Мир» режима разработчика (#187): время, ползуны, ресурсы, бессмертные костры.</summary>
    public sealed class WorldTabTests
    {
        private WorldTab tab;
        private DayNightCycle cycle;

        [UnitySetUp]
        public IEnumerator LoadScene()
        {
            DevCheats.Reset();
            yield return SceneManager.LoadSceneAsync(GameScenes.Game, LoadSceneMode.Single);
            yield return null;
            var dev = Object.FindAnyObjectByType<DevMode>();
            tab = dev.Tab<WorldTab>();
            Assert.That(tab, Is.Not.Null, "Вкладка «Мир» найдена сама");
            dev.Open();
            dev.Select(tab);
            cycle = Object.FindAnyObjectByType<DayNightCycle>();
        }

        [UnityTearDown]
        public IEnumerator Restore()
        {
            Time.timeScale = 1f;
            DevCheats.Reset();
            yield return null;
        }

        [UnityTest]
        public IEnumerator Time_ToNight_ToMorning_Speed()
        {
            var day = cycle.DayNumber;
            tab.SkipToNight();
            Assert.That(cycle.Phase, Is.EqualTo(DayPhase.Night));
            tab.SkipToMorning();
            Assert.That(cycle.Phase, Is.EqualTo(DayPhase.Day));
            Assert.That(cycle.DayNumber, Is.EqualTo(day + 1), "Утро — уже следующие сутки");

            tab.SetSpeed(4f);
            Assert.That(Time.timeScale, Is.EqualTo(4f));
            tab.SetSpeed(1f);
            Assert.That(Time.timeScale, Is.EqualTo(1f));
            yield return null;
        }

        [UnityTest]
        public IEnumerator GiveResources_DropsPilesNearCampfire()
        {
            var items = Object.FindAnyObjectByType<DroppedItemsView>().Items;
            int Count(string id) => items.Items.Where(i => i.Drop.ItemId == id).Sum(i => i.Drop.Count);
            var before = WorldTab.GivenResources.Select(r => Count(r.itemId)).ToArray();

            Assert.That(tab.GiveResources(), Is.True);
            for (var i = 0; i < WorldTab.GivenResources.Length; i++)
                Assert.That(Count(WorldTab.GivenResources[i].itemId), Is.EqualTo(before[i] + WorldTab.GivenResources[i].count),
                    WorldTab.GivenResources[i].name);
            yield return null;
        }

        [UnityTest]
        public IEnumerator ImmortalFires_NoDrain_ThenNormalAgain()
        {
            var fire = Object.FindAnyObjectByType<RunController>().Campfire;
            var fuel = fire.Fuel.Amount;
            DevCheats.ImmortalFires = true;
            Assert.That(fire.DrainFuel(1f), Is.Zero, "Ползуны не гасят");
            fire.BurnFuel(60f);
            Assert.That(fire.Fuel.Amount, Is.EqualTo(fuel), "Ночь не сжигает топливо");

            DevCheats.ImmortalFires = false;
            Assert.That(fire.DrainFuel(1f), Is.GreaterThan(0f), "Выключили — всё как в игре");
            yield return null;
        }

        [UnityTest]
        public IEnumerator Crawlers_SpawnAtNight_ClearAll()
        {
            tab.SkipToNight();
            var spawner = Object.FindAnyObjectByType<CrawlerSpawner>();
            Random.InitState(0);
            Assert.That(tab.SpawnCrawlers(2), Is.GreaterThan(0), "Ползуны выходят");
            tab.ClearCrawlers();
            yield return null;
            Assert.That(spawner.Crawlers.All(c => c == null || !c.IsAlive), Is.True, "Все растворяются");

            var fogOn = spawner.FogEnabled;
            tab.ToggleFog();
            Assert.That(spawner.FogEnabled, Is.Not.EqualTo(fogOn));
            tab.ToggleFog();
        }
    }
}
