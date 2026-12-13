using System.Linq;
using Emberhold.Gameplay.Dev;
using NUnit.Framework;

namespace Emberhold.Tests.EditMode.Dev
{
    /// <summary>Каркас режима разработчика (#186): вкладки находятся сами, режим есть в редакторе.</summary>
    public sealed class DevTabsTests
    {
        [Test]
        public void TabTypes_FindsEveryDevTabClass()
        {
            var types = DevMode.TabTypes();
            Assert.That(types, Does.Contain(typeof(InfoTab)), "Вкладка «Сведения» найдена без регистрации");
            Assert.That(types.All(t => !t.IsAbstract), Is.True);
        }

        [Test]
        public void Available_InEditor() => Assert.That(DevMode.IsAvailable, Is.True);
    }
}
