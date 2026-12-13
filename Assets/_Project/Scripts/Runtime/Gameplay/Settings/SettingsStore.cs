using UnityEngine;

namespace Emberhold.Gameplay.Settings
{
    /// <summary>
    /// Где лежат настройки: JSON в PlayerPrefs под ключом. Текущие настройки игры — <see cref="Current"/>;
    /// их загружает и применяет <see cref="SettingsApplier"/> до первой сцены.
    /// </summary>
    public sealed class SettingsStore
    {
        public const string DefaultKey = "emberhold.settings.v1";

        private static SettingsStore main;

        private readonly string key;

        public SettingsStore(string key = DefaultKey)
        {
            this.key = key;
        }

        /// <summary>Хранилище игры (ключ по умолчанию).</summary>
        public static SettingsStore Main => main ??= new SettingsStore();

        /// <summary>Настройки, с которыми идёт игра сейчас.</summary>
        public static GameSettings Current { get; set; } = new();

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ResetStatics()
        {
            main = null;
            Current = new GameSettings();
        }

        public bool HasSaved => PlayerPrefs.HasKey(key);

        /// <summary>Сохранённые настройки или настройки по умолчанию, если ничего нет или файл испорчен.</summary>
        public GameSettings Load()
        {
            GameSettings settings = null;
            if (PlayerPrefs.HasKey(key))
            {
                try
                {
                    settings = JsonUtility.FromJson<GameSettings>(PlayerPrefs.GetString(key));
                }
                catch (System.ArgumentException)
                {
                    settings = null;
                }
            }
            settings ??= new GameSettings();
            settings.Sanitize(QualitySettings.names.Length);
            return settings;
        }

        public void Save(GameSettings settings)
        {
            PlayerPrefs.SetString(key, JsonUtility.ToJson(settings));
            PlayerPrefs.Save();
        }

        public void Delete()
        {
            PlayerPrefs.DeleteKey(key);
            PlayerPrefs.Save();
        }
    }
}
