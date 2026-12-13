using UnityEngine;

namespace Emberhold.Gameplay.Dev
{
    /// <summary>
    /// Переключатели режима разработчика, которые читают игровые системы (#187). Действуют только там, где режим есть
    /// (<see cref="DevMode.IsAvailable"/>), и сбрасываются при каждом запуске Play и при новой игре.
    /// </summary>
    public static class DevCheats
    {
        private static bool immortalFires;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => immortalFires = false;

        /// <summary>Костры не тратят топливо и ползуны их не гасят.</summary>
        public static bool ImmortalFires
        {
            get => immortalFires && DevMode.IsAvailable;
            set => immortalFires = value;
        }

        /// <summary>Снять все переключатели (новая игра).</summary>
        public static void Reset() => immortalFires = false;
    }
}
