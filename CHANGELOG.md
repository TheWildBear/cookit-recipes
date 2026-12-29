## 0.4.0

- New `cookit_recipes.import_catalog_recipe` service: imports a recipe from the public Home Connect recipe catalog (anonymous, read-only) into the local library, including ingredients, preparation steps, nutrition values, image and Cookit variant id.
- Recipes from the catalog are marked with `source: catalog`; `refresh_recipe` and `refresh_all` refresh them from the catalog without a share link.
- `RecipeRecord` and backups now carry optional `steps`, `nutrition` and `source` fields (older records and exports remain compatible).

# Changelog

## 0.3.0

- Recipe browser with search, details, app link, refresh, metadata and removal.
- Recipe metadata: favorites, free tags, fixed categories.
- Cook history (`last_cooked_at`, `cook_count`) and upcoming `recently_cooked` sensor.
- Filtered `list_recipes` (favorite, tag, category, variant status).
- New actions: `set_recipe_meta`, `find_duplicates`, `validate_links`,
  `repair_links`, `add_to_todo`, `sync_weekplan`, `create_backup`,
  `restore_backup`.
- Backup files under `/config/cookit/backups`, admin-only download link, restore
  with merge or replace and automatic safety backup.
- Settings: capture delay, garnish filter, todo target, reminder batch size,
  week-plan selects, 24 h capture cooldown.
- Marketplace badge/My link and monthly missing-variant blueprint.

## 0.2.1

- New `notify_missing_variants` action and options/dashboard entry: up to 10
  app-link notifications per run, remember per-recipe reminders, persistent
  summary when notifications are off.
- Documentation updated for the Home Assistant Marketplace (formerly HACS).

## 0.2.0

- Settings: extra ingredient filters, default appliance, automatic recipe-id capture,
  normal notification targets with automatic service scan.
- Options menu: batch import, remove recipe with confirmation.
- Maintenance actions: refresh one recipe / refresh all recipes.
- Week-plan recipes sync script and startup automation.
- Documentation expanded for non-AI users.

## 0.1.3

- Options flow is now a menu with **Settings** and **Add recipe link**.
- The add-recipe step validates and imports the link, then offers **Next link** or **Finish**.
- Documentation for adding recipes later via the integration page.

## 0.1.2 (2026-12-13)

- Add `services.yaml` so Home Assistant can load service field metadata without an error.

## 0.1.1 (2026-12-13)

- Test suite expanded to 130 tests; every module at 100 % coverage.
- `import_data` restores pending variants and the last detection from an export.
- The last-detected sensor now fills in the recipe name after a later import.
- `get_shopping_list` deduplicates repeated recipe names in its response.

## 0.1.0 (2026-12-13)

- Initial release.
- Import recipes from public Home Connect share links (`home-connect.recipes`).
- Persistent local recipe store with export/import and legacy recipe-book migration.
- Actions: `import_recipe`, `get_recipe`, `list_recipes`, `set_variant`,
  `get_shopping_list`, `remove_recipe`, `export_data`, `import_data`.
- Entities: last detected recipe, last import, recipe count (diagnostic).
- Events for imports and detections.
- Repair issue when the initial import fails.
- English UI base and German translation.
- Blueprints for variant capture and week-plan shopping lists.
