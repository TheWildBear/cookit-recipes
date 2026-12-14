# Cookit Recipes – User Guide

This guide walks through installation, settings, daily use, automations and
troubleshooting without requiring an AI assistant.

## 1. What this integration does

Cookit Recipes is a **recipe library for Home Assistant**.

It:

- imports recipes from public Home Connect share links,
- stores ingredients, portions, times, app links and content ids locally,
- maps appliance-reported `ContentSourceId` / `ContentVariantId` to recipes,
- returns merged ingredient lists for shopping lists,
- lets you refresh, batch import, remove and inspect recipes.

It does **not**:

- control the Cookit,
- start programs remotely (the appliance does not allow it),
- log in to the Bosch/BSH cloud,
- download the complete vendor catalogue.

For appliance control use one of:

- [Home Connect Alt](https://github.com/ekutner/home-connect-hass) for cloud
  status and power,
- [Home Connect Local](https://github.com/chris-mc1/homeconnect_local_hass) for
  the local WebSocket channel and recipe selection.

The Cookit always asks for confirmation on its display.

## 2. Requirements

- Home Assistant 2026.6 or newer.
- A public recipe share link from the Home Connect app or
  `home-connect.recipes` (format: `https://home-connect.recipes/<code>/<slug>`).
- Optional: `home_connect_alt` and/or `homeconnect_ws` for appliance interaction.

## 3. Installation

### Marketplace (recommended, Home Assistant 2026.11+)

The Marketplace replaced HACS and ships with Home Assistant.

1. Open **Settings → Marketplace**.
2. Accept the community notice on first use.
3. Select **Add from link**, enter `https://github.com/TheWildBear/cookit-recipes`
   and approve the GitHub device sign-in.
4. Open the repository and select **Install**.
5. The setup flow opens directly. Finish it; a new installation needs no
   restart, updates may.

The repository is not yet in the catalog, so add it from the link once. On Home
Assistant 2026.10 or older, use HACS: **HACS → Integrations → Custom
repositories**, install, restart, then add the integration.

### Manual

1. Copy the folder `custom_components/cookit_recipes` from the release archive
   into `/config/custom_components/`.
2. Restart Home Assistant.
3. Add the integration in the UI.

## 4. First setup

The setup dialog has one optional field: a recipe share link.

- Paste a public `home-connect.recipes` link to import one recipe immediately.
- Leave it empty to create an empty library.

The link is fetched and parsed immediately, so a typo is caught during setup.

After setup you get:

- a **Cookit Recipes** service device,
- `sensor.cookit_recipes_last_detected_recipe`,
- `sensor.cookit_recipes_last_import`,
- `sensor.cookit_recipes_recipe_count` (diagnostic, disabled by default).

## 5. Settings

Open **Settings → Devices & services → Cookit Recipes → Configure**.

The menu contains:

- **Settings**
- **Add recipe link**
- **Import several links**
- **Remove recipe**
- **Notify missing variants**
- **Manage recipes**
- **Backup & Restore**

### Settings reference

| Setting | Default | Meaning |
|---|---|---|
| Exclude water from shopping lists | on | Removes lines such as `800 ml Wasser`. |
| Also ignore | empty | Comma or line separated terms. Case-insensitive substring match. `Salz` also matches `Meersalz`. |
| Capture recipe ids automatically | off | Listens to the two sensors below and stores reported source/variant ids. |
| ContentSourceId sensor | none | A sensor whose state is the recipe source id, e.g. `sensor.cookit_rezept_quelle`. |
| ContentVariantId sensor | none | A sensor whose state is the variant id, e.g. `sensor.cookit_rezept_variante`. |
| Appliance key | `cookit` | Key used for variant mapping. Change it for a second Cookit. |
| Enable notifications | off | Sends normal notifications to the selected targets. |
| Notification targets | empty | Multi-select of all available `notify.*` services. The list is scanned when the settings form opens. `notify.send_message` is excluded because it needs a different data shape. |
| Notify on successful import | on | Sends a notification after a successful import through the action. Config-flow imports show their own success page and do not notify. |
| Capture delay | 5 s | Wait after a source change, 3–60 s. |
| Exclude garnishes | off | Filter “to garnish”, “to serve”, decoration. |
| Todo target | empty | Optional target for `add_to_todo`. |
| Reminder batch | 10 | 5, 10 or 20 individual reminders per run. |
| Week-plan selects | empty | Input-selects updated after import/remove. |
| Notify on unknown recipe | on | Sends a notification when automatic capture sees a source id that is not in the library. |

If automatic capture is enabled without both sensors, or notifications are
enabled without a target, saving is refused with a validation error.

## 6. Import recipes

### One link

1. Open **Configure → Add recipe link**.
2. Paste the share link.
3. Submit. The recipe is imported or updated (by `source_id`).
4. Choose **Next link** or **Finish**.

### Several links

1. Open **Configure → Import several links**.
2. Paste one URL per line.
3. Submit. The result shows new, updated and failed counts.
4. Choose **Next batch** or **Finish**.

Invalid lines are skipped; the summary counts them. A failed line does not stop
the rest of the batch.

### From the dashboard

Create an `input_text` helper and a script:

```yaml
# Helper: input_text.cookit_rezeptlink, max 255, icon mdi:link
# Script: script.cookit_rezept_link_importieren
alias: Cookit → Rezeptlink importieren
sequence:
  - variables:
      link: "{{ states('input_text.cookit_rezeptlink') | trim }}"
  - choose:
      - conditions:
          - condition: template
            value_template: "{{ link | length > 0 }}"
        sequence:
          - action: cookit_recipes.import_recipe
            data:
              url: "{{ link }}"
            response_variable: ergebnis
            continue_on_error: true
          - choose:
              - conditions:
                  - condition: template
                    value_template: "{{ ergebnis is defined }}"
                sequence:
                  - action: input_text.set_value
                    target:
                      entity_id: input_text.cookit_rezeptlink
                    data:
                      value: ""
              - conditions:
                  - condition: template
                    value_template: "{{ ergebnis is not defined }}"
                sequence:
                  - action: persistent_notification.create
                    data:
                      notification_id: cookit_rezeptlink_fehler
                      title: Cookit-Rezeptlink fehlgeschlagen
                      message: "Der Link konnte nicht importiert werden: {{ link }}"
    default:
      - action: persistent_notification.create
        data:
          notification_id: cookit_rezeptlink_fehler
          title: Kein Cookit-Rezeptlink
          message: Bitte zuerst einen Freigabelink einfügen.
```

Add an entities card with the helper and a button that calls
`script.cookit_rezept_link_importieren`.

### Remind missing variants

**Configure → Notify missing variants** sends at most **10 individual**
notifications per run. Each one opens the recipe directly in the Home Connect
app (`clickAction`), so you only need to send it to the Cookit.

The integration remembers per recipe when it was last reminded; the next run
continues with recipes that were never/least recently reminded. When
notifications are disabled, or no target can be reached, it creates one
persistent summary listing all recipes without a variant instead.

The same action is available as `cookit_recipes.notify_missing_variants` and as
a dashboard button.

### Link formats

Accepted:

```text
https://home-connect.recipes/8ttf0ws9/beet-wellington
```

Not accepted:

- `https://qr.home-connect.com/...` (app link without recipe content),
- links from other hosts,
- local files.

## 7. Automatic recipe-id capture

The Cookit reports two ids when you open or start a recipe:

- `ContentSourceId` identifies the recipe,
- `ContentVariantId` selects the appliance variant.

Enable **Capture recipe ids automatically** and select the two sensors. The
integration waits 5 seconds after the source changes, then stores the pair.

If the recipe is unknown, it sends a normal notification to your selected
targets (when notifications are enabled).

This replaces the old capture automation. The integration **does not disable
the old automation for you**; disable it manually after testing, otherwise you
may receive duplicate notifications.

## 8. Notifications

Notifications are normal `notify.*` service calls. The target list is scanned
from Home Assistant when the settings form opens, so new mobile-app targets
appear without editing YAML.

- Successful import through `import_recipe` → notification (if enabled).
- Unknown recipe from automatic capture → notification (if enabled).
- Import failures → **persistent notification only**, never a push.
- Config-flow imports → no notification; the dialog shows success.

## 9. Shopping lists

`cookit_recipes.get_shopping_list` returns:

- `recipes` – resolved recipe names,
- `missing` – names not in the library,
- `ingredients` – deduplicated lines,
- `excluded` – water/pantry lines removed by settings.

Example automation:

```yaml
alias: Cookit – Wochenplan in die Einkaufsliste
trigger:
  - platform: state
    entity_id:
      - input_select.wochenplan_montag
      - input_select.wochenplan_dienstag
      - input_select.wochenplan_mittwoch
      - input_select.wochenplan_donnerstag
      - input_select.wochenplan_freitag
      - input_select.wochenplan_samstag
      - input_select.wochenplan_sonntag
    for: "00:00:20"
action:
  - variables:
      planned: >-
        {{ ['input_select.wochenplan_montag', 'input_select.wochenplan_dienstag',
            'input_select.wochenplan_mittwoch', 'input_select.wochenplan_donnerstag',
            'input_select.wochenplan_freitag', 'input_select.wochenplan_samstag',
            'input_select.wochenplan_sonntag']
           | map('states') | reject('in', ['–', 'unknown', 'unavailable', ''])
           | unique | list }}
  - action: cookit_recipes.get_shopping_list
    data:
      recipes: "{{ planned }}"
    response_variable: shopping
  - repeat:
      for_each: "{{ shopping.ingredients }}"
      sequence:
        - action: todo.add_item
          target:
            entity_id: todo.shopping_list
          data:
            item: "{{ repeat.item }}"
```

The integration never writes into a todo list itself.

## 10. Week plan

The integration does not own your week-plan helpers. You can keep
`input_select.wochenplan_*`.

Because `input_select` options are static, a sync script can update them from
the library:

```yaml
alias: Cookit → Wochenplan-Rezepte synchronisieren
sequence:
  - action: cookit_recipes.list_recipes
    data: {}
    response_variable: buch
  - variables:
      optionen: "{{ ['–'] + (buch['recipes'] | map(attribute='name') | list) }}"
      ziele:
        - input_select.wochenplan_montag
        - input_select.wochenplan_dienstag
        - input_select.wochenplan_mittwoch
        - input_select.wochenplan_donnerstag
        - input_select.wochenplan_freitag
        - input_select.wochenplan_samstag
        - input_select.wochenplan_sonntag
  - repeat:
      for_each: "{{ ziele }}"
      sequence:
        - variables:
            aktuell: "{{ states(repeat.item) }}"
        - choose:
            - conditions:
                - condition: template
                  value_template: "{{ aktuell not in optionen }}"
              sequence:
                - action: input_select.select_option
                  target:
                    entity_id: "{{ repeat.item }}"
                  data:
                    option: "–"
        - action: input_select.set_options
          target:
            entity_id: "{{ repeat.item }}"
          data:
            options: "{{ optionen }}"
```

`input_select.set_options` is runtime-only. Add an automation on
`homeassistant_started` that calls this script; then the options are restored
after each restart. This is intentionally not a helper-config rewrite.

## 11. Put a recipe on the Cookit

With `homeconnect_ws` and `select_only` support:

```yaml
action: cookit_recipes.get_recipe
data:
  name: "{{ states('input_select.wochenplan_montag') }}"
response_variable: recipe
# then call homeconnect_ws.start_program
# program: BSH.Common.Program.GuidedProgram
# select_only: true
# options:
#   BSH.Common.Option.Content.SourceId: "{{ recipe.source_id }}"
#   BSH.Common.Option.Content.VariantId: "{{ recipe.variants.cookit }}"
```

If the variant is missing, the integration can only send the app link. Open the
recipe in the Home Connect app once; the appliance reports the variant and
automatic capture stores it.

## 12. Refresh and remove

- **Refresh one:** `cookit_recipes.refresh_recipe` with `name` or `source_id`.
  Recipes without a stored share URL are skipped.
- **Refresh all:** `cookit_recipes.refresh_all`; returns updated, skipped and
  failed counts. No automatic interval.
- **Remove:** **Configure → Remove recipe**, choose the recipe, confirm.
  Removing a recipe does not update week-plan options automatically; run the
  sync script afterwards.

## 13. Migration from the old recipe book

If you used an older JSON book, call:

```yaml
action: cookit_recipes.import_data
data:
  data: !include cookit/rezeptbuch.json
```

The legacy format is an object with `rezepte`, `links` and `ids`. Existing
variants are preserved. Import is idempotent: running it twice updates rather
than duplicates.

## 14. Entities, actions and events

### Entities

- `sensor.cookit_recipes_last_detected_recipe` – name, attributes `source_id`,
  `variant_id`, `appliance`, `detected_at`.
- `sensor.cookit_recipes_last_import` – timestamp.
- `sensor.cookit_recipes_recipe_count` – count, diagnostic and disabled by
  default.

### Actions

- `import_recipe(url)`
- `get_recipe(name|source_id)`
- `list_recipes(query)`
- `set_variant(source_id, variant_id, appliance)`
- `get_shopping_list(recipes, exclude_water)`
- `remove_recipe(name|source_id)`
- `refresh_recipe(name|source_id)`
- `refresh_all`
- `notify_missing_variants`
- `set_recipe_meta`
- `find_duplicates`
- `validate_links` / `repair_links`
- `add_to_todo`
- `sync_weekplan`
- `create_backup` / `restore_backup`
- `export_data`
- `import_data(data)`

### Events

- `cookit_recipes_recipe_imported`
- `cookit_recipes_recipe_detected`

## 15. Troubleshooting

| Problem | Check |
|---|---|
| `invalid_url` | Use the `home-connect.recipes` share page, not the app QR link. |
| `cannot_connect` | Page offline, blocked or changed. Test the link in a browser. |
| Recipe stays unknown | Import its share link, then capture the variant again. |
| No notification | Notifications enabled? Target selected? `notify_on_import`/`notify_on_unknown` on? |
| Notification target missing | The target list is scanned live; pick the target again in settings. |
| Week-plan options reset after restart | Add the startup automation for the sync script. |
| Reminders repeat the same recipes | Each run sends the next 10; after all recipes the cycle restarts with the oldest reminders. |
| Variant missing when selecting | Open the recipe once in the Home Connect app. |
| Count sensor unavailable | It is diagnostic and disabled by default; enable it in the entity settings. |
| Old sensors still referenced | Update dashboards/automations to the new `cookit_recipes` entities. |

Diagnostics: **Settings → Devices & services → Cookit Recipes → Download
diagnostics**.

## 16. Known limitations

- Share pages are HTML; vendor changes can break the parser.
- The public share pages are not the full app catalogue.
- Variant ids cannot be derived from a share page.
- Ingredient quantities are text; no portion scaling.
- The Cookit cannot start remotely.
- Week-plan option sync is runtime-only and needs the startup automation.
- Persistent notifications are used for import errors; normal notifications are
  optional.

## 17. Quality and licence

The integration follows the Home Assistant integration quality scale; see
`custom_components/cookit_recipes/quality_scale.yaml`. It is distributed via
the Marketplace because ADR-0004 does not allow new core integrations that
scrape websites. The Marketplace still uses the HACS catalog, `hacs.json` and
the HACS action. MIT licence; unofficial project, not affiliated with Bosch,
BSH or Home Connect.


## 18. Recipe management, history and backup

### Manage recipes

**Configure → Manage recipes** searches by name/source id and opens a detail
menu: open in app, refresh, edit favorite/category/tags, remove. Categories are
fixed; tags are free. `last_cooked_at` and `cook_count` are maintained by
automatic capture.

### Filtered search

`list_recipes` accepts `favorite`, `tag`, `category` and `has_variant`, so a
dashboard/script can build filtered views.

### Validate and repair links

- `validate_links` → `ok`, `broken`, `without_url`, `errors`
- `repair_links` → re-imports broken share pages

Both run manually; no polling.

### Todo

Set an optional todo target in the settings and call
`add_to_todo(recipes, todo_entity, exclude_water)`. It respects the same
ingredient filters and skips existing list entries.

### Backup

`create_backup` writes `/config/cookit/backups/cookit-recipes-YYYYMMDD-HHMMSS.json`,
keeps the last 20 and returns an **admin-only** download URL. The options menu
**Backup & Restore** creates, lists and restores backups. Restore merges by
default; replace clears the library first and creates a safety backup. Backups
contain recipes, variants, tags/favorites/categories, pending variants and last
detection; integration settings are not included.

### Duplicates and week plan

`find_duplicates` reports recipes with the same normalized name; nothing is
deleted automatically. `sync_weekplan` updates the configured input-selects,
which also happens after import/remove when the selects are configured.

### Monthly reminder blueprint

`blueprints/automation/cookit_recipes/monthly_missing_variants.yaml` calls
`notify_missing_variants` once a month at a chosen day/time.
