# Заглушки: временная графика в коде

Модели, собранные кодом из примитивов. Под замену настоящими моделями (порядок работы с моделями — [stages.md](../global/stages.md)). В начале каждого файла — пометка `// ЗАГЛУШКА`. Когда заменяем — удаляем файл и строку отсюда.

Список составлен 2026-12-13 (#181).

| Что | Файлы (`Assets/_Project/Scripts/Runtime/…`) | Чем заменить |
|---|---|---|
| Поселенец: тело, снаряжение, ноша | `Gameplay/Workers/WorkerMeshBuilder.cs`, `WorkerGearBuilder.cs`, `WorkerCarryBuilder.cs` | Модель поселенца (#194) |
| Поселенец: кости, мягкая деформация, анимации | `Gameplay/Workers/WorkerSkeleton.cs`, `WorkerSkin.cs`, `WorkerAnimation.cs` | Скелет и анимации Mixamo (#194) |
| Ползун | `Gameplay/Enemies/Bestiary/CreatureModels.cs`, `CreatureBuilder.cs`, `CrawlerRig.cs` | Модель ползуна с анимациями |
| Деревья | `World/Trees/TreeMeshBuilder.cs`, `World/Meshing/FacetedMesh.cs` | Модели из Blender (#193) |
| Кусты | `World/Bushes/BushMeshBuilder.cs` | Модели из Blender |
| Мелочь на земле (пучки, цветы, грибы) | `World/Vegetation/GroundCoverMeshBuilder.cs` | Модели из Blender |

Отладочный интерфейс на `OnGUI` перенесён на UI Toolkit в #185 (см. [hud.md](hud.md)).
