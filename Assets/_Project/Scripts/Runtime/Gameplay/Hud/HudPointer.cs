using System;
using System.Collections.Generic;
using UnityEngine;

namespace Emberhold.Gameplay.Hud
{
    /// <summary>
    /// Курсор над интерфейсом (кнопки и панели HUD, панель режима разработчика): щелчок достаётся интерфейсу, а не миру.
    /// Проверки ставят сами панели (<see cref="GameHud"/>, режим разработчика); без них курсор никогда не над интерфейсом.
    /// </summary>
    public static class HudPointer
    {
        private static readonly List<Func<Vector2, bool>> checks = new();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics() => checks.Clear();

        /// <param name="pointer">Экранные координаты ввода (от левого нижнего угла).</param>
        public static bool IsOverUi(Vector2 pointer)
        {
            foreach (var check in checks)
            {
                if (check(pointer))
                    return true;
            }
            return false;
        }

        public static void Register(Func<Vector2, bool> isOver)
        {
            if (!checks.Contains(isOver))
                checks.Add(isOver);
        }

        public static void Unregister(Func<Vector2, bool> isOver) => checks.Remove(isOver);
    }
}
