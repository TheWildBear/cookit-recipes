# Changelog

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
