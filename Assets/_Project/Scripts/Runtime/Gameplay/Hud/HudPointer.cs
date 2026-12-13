using System;
using UnityEngine;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>
    /// Курсор над интерфейсом (кнопки, панель зоны, экран проигрыша): щелчок достаётся интерфейсу, а не миру.
    /// Проверку ставит <see cref="GameHud"/>; без HUD интерфейса нет и курсор никогда не над ним.
    /// </summary>
    public static class HudPointer
    {
        private static Func<Vector2, bool> check;

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => check = null;

        /// <param name="pointer">Экранные координаты ввода (от левого нижнего угла).</param>
        public static bool IsOverUi(Vector2 pointer) => check != null && check(pointer);

        internal static void Register(Func<Vector2, bool> isOver) => check = isOver;

        internal static void Unregister(Func<Vector2, bool> isOver)
        {
            if (check == isOver)
                check = null;
        }
    }
}
