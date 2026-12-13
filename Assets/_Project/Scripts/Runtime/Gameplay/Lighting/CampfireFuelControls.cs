using System.Collections.Generic;
using UnityEngine;
using Keys = Emberhold.Gameplay.Settings.KeyBindings;
using UnityEngine.InputSystem;

namespace Emberhold.Gameplay.Lighting
{
    /// <summary>
    /// Топливо костров для игрока. Над каждым костром HUD рисует полоску топлива (данные — отсюда): жёлтая, на исходе — оранжевая,
    /// мигает красным, пока ползуны гасят огонь, у погасшего — серая. В углу — итог по всем кострам зоны: сколько горят,
    /// сколько топлива всего, сколько под атакой, и расход за ночь. Поленья в костры носят рабочие, сначала в самый пустой;
    /// клавиша L (карта ввода «Lighting», действие AddFuel) подбрасывает полено из ниоткуда в главный костёр — только для отладки.
    /// Стоит только на главном костре: у построенных копий снимается.
    /// </summary>
    public sealed class CampfireFuelControls : MonoBehaviour
    {
        private const string ActionMapName = "Lighting";

        [SerializeField] private LightSource source;
        [Tooltip("Сколько поленьев подбрасывает одно нажатие.")]
        [Min(0.1f)]
        [SerializeField] private float fuelPerPress = 1f;
        [Tooltip("На сколько выше огня полоска топлива, в единицах сцены.")]
        [SerializeField] private float barLift = 1.6f;
        [Tooltip("Ниже этой доли запаса полоска оранжевая.")]
        [Range(0f, 1f)]
        [SerializeField] private float lowFraction = 0.3f;
        [Tooltip("Если пусто — проектные действия (InputSystem.actions).")]
        [SerializeField] private InputActionAsset actions;

        private InputActionMap map;
        private InputAction addFuel;

        private void Awake()
        {
            if (source == null)
                source = GetComponent<LightSource>();
        }

        private void OnEnable()
        {
            var asset = actions != null ? actions : InputSystem.actions;
            map = asset != null ? asset.FindActionMap(ActionMapName) : null;
            addFuel = map?.FindAction("AddFuel");
            map?.Enable();
        }

        private void OnDisable()
        {
            map?.Disable();
            map = null;
            addFuel = null;
        }

        private void Update()
        {
            if (source != null && addFuel != null && addFuel.WasPressedThisFrame())
                source.AddFuel(fuelPerPress);
        }

        /// <summary>Огни, над которыми HUD рисует полоску топлива: все костры зоны или только этот.</summary>
        public IEnumerable<LightSource> BarSources
        {
            get
            {
                if (source == null || source.Fuel == null)
                    yield break;
                if (source.Zone == null)
                {
                    yield return source;
                    yield break;
                }
                foreach (var fire in source.Zone.Sources)
                {
                    if (fire != null && fire.Fuel != null)
                        yield return fire;
                }
            }
        }

        /// <summary>Точка полоски над огнём, в мире.</summary>
        public Vector3 BarAnchor(LightSource fire) => fire.transform.position + Vector3.up * barLift;

        public static float BarFraction(LightSource fire) =>
            fire.Fuel.Capacity > 0f ? Mathf.Clamp01(fire.Fuel.Amount / fire.Fuel.Capacity) : 0f;

        /// <summary>Жёлтая, на исходе — оранжевая, мигает красным под атакой, у погасшего — серая.</summary>
        public Color BarColor(LightSource fire) =>
            !fire.IsLit ? new Color(0.5f, 0.5f, 0.5f)
            : fire.UnderAttack ? AttackColor()
            : BarFraction(fire) < lowFraction ? new Color(1f, 0.5f, 0.1f)
            : new Color(1f, 0.85f, 0.25f);

        public static string BarText(LightSource fire) => fire.IsLit ? $"{fire.Fuel.Amount:0.#} / {fire.Fuel.Capacity:0}" : "погас";

        /// <summary>Итог по кострам для HUD; null — нет огня с топливом.</summary>
        public string HudLine
        {
            get
            {
                if (source == null || source.Fuel == null)
                    return null;
                int fires = 0, lit = 0, attacked = 0;
                float amount = 0f, capacity = 0f;
                foreach (var fire in BarSources)
                {
                    fires++;
                    lit += fire.IsLit ? 1 : 0;
                    attacked += fire.UnderAttack ? 1 : 0;
                    amount += fire.Fuel.Amount;
                    capacity += fire.Fuel.Capacity;
                }
                var burn = source.BurnPerSecond * 60f;
                var text = $"Костры: горят {lit} из {fires}, топливо {amount:0.0} / {capacity:0}";
                if (attacked > 0)
                    text += $", гасят ползуны: {attacked}";
                return text + $"   ночь {source.Night}: {burn:0.#} в мин на костёр   ({Keys.Key("Lighting/AddFuel")} — полено, отладка)";
            }
        }

        /// <summary>Цвет строки: красный мигающий, пока ползуны гасят хоть один костёр.</summary>
        public Color HudColor
        {
            get
            {
                foreach (var fire in BarSources)
                {
                    if (fire.UnderAttack)
                        return AttackColor();
                }
                return Color.white;
            }
        }

        /// <summary>Красный, мигает: ползуны гасят огонь.</summary>
        private static Color AttackColor() => Color.Lerp(new Color(1f, 0.15f, 0.1f), new Color(1f, 0.6f, 0.5f), Mathf.PingPong(Time.unscaledTime * 3f, 1f));
    }
}
