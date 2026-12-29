# Cookit Recipes

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TheWildBear&repository=cookit-recipes&category=integration)


A Home Assistant **recipe library** for Bosch Cookit owners and anyone using
public Home Connect recipe share links. It imports recipes, keeps them locally,
answers questions about them, and helps you plan meals and shopping lists.

> This project is unofficial and not affiliated with Bosch, BSH or Home Connect.
> It contains no vendor data; recipes are imported by you from public share links.

**Full step-by-step guide:** [docs/GUIDE.md](docs/GUIDE.md) – installation,
every setting, batch import, automatic capture, notifications, shopping lists,
week plan, refresh/remove, migration and troubleshooting.

**This integration does not control the appliance.** Use it together with:

- [Home Connect Alt](https://github.com/ekutner/home-connect-hass) for cloud
  status and power (`home_connect_alt`), or
- [Home Connect Local](https://github.com/chris-mc1/homeconnect_local_hass) for
  the local WebSocket channel (`homeconnect_ws`).

The Cookit does not allow a remote start. A recipe can be placed on the display;
the final confirmation always happens on the appliance.

## Why use it

- **One place for recipes:** import a public `https://home-connect.recipes/...`
  link and keep the recipe in Home Assistant instead of a JSON file on disk.
- **No more "unknown recipe":** when the appliance reports a `ContentSourceId`,
  the integration can map it to a name and remember the `ContentVariantId`.
- **Shopping lists without copy/paste:** ask for the ingredients of the week and
  feed them into your own todo list.
- **Automatic recipe-id capture:** optionally listen to the Cookit source and
  variant sensors and learn new recipes while you cook.
- **Batch import, refresh and remove:** manage links from the UI, refresh one or
  all recipes, remove recipes with confirmation.
- **Optional normal notifications:** choose any available `notify.*` target
  from a scanned list; failures stay as persistent Home Assistant notifications.
- **Missing-variant reminders:** send up to 10 actionable app-link notifications
  for recipes still without a variant; a persistent summary is used when
  notifications are off.
- **Recipe browser, history and backups:** search/manage recipes, track cook
  counts, validate links and create/restore admin-protected backups.
- **Works with any device integration:** the library is decoupled; it only
  exposes data and actions. Your automations decide how a recipe gets to the
  Cookit.

## Installation

### Marketplace (recommended, HA 2026.11+)

The Marketplace replaced HACS and ships with Home Assistant.

1. Open **Settings → Marketplace**.
2. On first use, read the community notice and accept it.
3. Select **Add from link**, enter `https://github.com/TheWildBear/cookit-recipes`
   and approve the GitHub device sign-in.
4. Open the repository and select **Install**.
5. The setup flow opens directly; finish it there. A new installation does not
   need a restart, updates may.

The repository is not yet in the catalog, so it has to be added from the link
once. On Home Assistant 2026.10 or older, use HACS instead: **HACS →
Integrations → Custom repositories → Integration**, install, restart, then add
the integration under Settings.

### Manual

1. Copy `custom_components/cookit_recipes` to your `/config/custom_components/`
   directory.
2. Restart Home Assistant.
3. Add the integration in the UI.

During setup you can paste one public recipe share link. It is fetched and
parsed immediately, which also verifies that the integration can read share
pages. Leaving it empty creates an empty library; import recipes later with the
`cookit_recipes.import_recipe` action.

## Configuration

The integration has a single entry. To add recipes later, open
**Settings → Devices & services → Cookit Recipes → Configure → Add recipe link**.
Paste a public share link; the integration fetches and imports it. After the
import, choose **Next link** or **Finish**.

| Field | When | Description |
|---|---|---|
| Recipe share link | setup | Optional `https://home-connect.recipes/<code>/<slug>` link, imported once. |
| Exclude water | options | Remove entries such as `800 ml Wasser` from shopping lists. Default: on. |
| Also ignore | options | Comma/line list of extra ingredient terms (substring match). |
| Automatic capture | options | Source/variant sensors and appliance key; disabled by default. |
| Notifications | options | Enable, choose scanned `notify.*` targets, choose import/unknown events. |
| Capture delay / cooldown | options | 3–60 s delay; unknown sources are re-notified after 24 h. |
| Exclude garnishes | options | Filter “to garnish”, “to serve”, decoration lines. |
| Todo target | options | Optional target for the `add_to_todo` action. |
| Reminder batch | options | 5, 10 or 20 individual reminders per run. |
| Week-plan selects | options | Input-selects updated automatically after import/remove. |

The options menu also contains **Add recipe link**, **Import several links**,
**Remove recipe**, **Notify missing variants**, **Manage recipes** and
**Backup & Restore**. All details are in [docs/GUIDE.md](docs/GUIDE.md).

You can change the option later via **Configure** or the reconfigure flow. No
credentials are stored.

## Actions

All actions are also described in the UI (**Developer tools → Actions**).

### `cookit_recipes.import_recipe`

Import or update a recipe from a public share link.

```yaml
action: cookit_recipes.import_recipe
data:
  url: "https://home-connect.recipes/ua1438f4/champignons-mit-knoblauchsauce"
response_variable: imported
```

Response: `source_id`, `name`, `created`, `updated`, `servings`, `ingredients`
(count). Re-importing the same `source_id` updates the record and keeps learned
variant ids.

### `cookit_recipes.import_catalog_recipe`

Imports a recipe from the public Home Connect recipe catalog (anonymous,
read-only query of the recipe web app, including ingredients, preparation
steps, nutrition values, image and Cookit variant id) into the local library:

```yaml
action: cookit_recipes.import_catalog_recipe
data:
  source_id: "cecdb6ed-dcc2-4d3c-97ae-b5fb6375ebbb"
response_variable: imported
```

`variant_id` is optional and defaults to the first variant. Catalog recipes
carry `source: catalog`; `refresh_recipe`/`refresh_all` refresh them from the
catalog even without a share link. Records and backups now include optional
`steps`, `nutrition` and `source` fields; older recipes remain compatible.

### `cookit_recipes.get_recipe`

Return one recipe by name or source id (exactly one).

```yaml
action: cookit_recipes.get_recipe
data:
  name: "Champignons mit Knoblauchsauce"
response_variable: recipe
```

### `cookit_recipes.list_recipes`

List recipes, optionally filtered.

```yaml
action: cookit_recipes.list_recipes
data:
  query: "suppe"
response_variable: matches
```

### `cookit_recipes.set_variant`

Remember the `ContentVariantId` reported by the appliance. Unknown source ids are
stored as pending and applied automatically when the recipe is imported later.

```yaml
action: cookit_recipes.set_variant
data:
  source_id: "134bb299-d3fd-45a1-97d2-e2b9370fa850"
  variant_id: "840b35ca-8159-47bc-bee7-933a2238a734"
  appliance: cookit
response_variable: detected
```

Response includes `known` and `name`.

### `cookit_recipes.get_shopping_list`

Merge ingredients of several recipes. Deduplicates identical lines and applies
the water filter.

```yaml
action: cookit_recipes.get_shopping_list
data:
  recipes:
    - "Blitz-Gemüsesuppe"
    - "Rote Linsen-Bolognese"
response_variable: shopping
```

Response: `recipes`, `missing`, `ingredients`, `excluded`.

### `cookit_recipes.remove_recipe`

Remove one recipe by name or source id. The options menu offers the same with a
confirmation step.

### `cookit_recipes.refresh_recipe` / `cookit_recipes.refresh_all`

Reload one recipe or every recipe that has a stored share URL. Recipes without
a URL are skipped. No automatic interval.

### `cookit_recipes.notify_missing_variants`

Sends up to **10 individual** notifications with the recipe's app link for
recipes that still have no variant. Each notification opens the recipe directly
in the Home Connect app. The next run continues with recipes that were never or
least recently reminded. When notifications are disabled or unreachable, a
persistent summary listing all missing recipes is created instead.

### `cookit_recipes.export_data` / `cookit_recipes.import_data`

Backup and restore, or migrate the legacy `rezeptbuch.json` format. `import_data`
accepts an export object, a list of recipe records, or the legacy
`rezepte`/`links`/`ids` object.

## Triggers

The integration fires two events on the Home Assistant event bus:

- `cookit_recipes_recipe_imported` — `source_id`, `name`, `created`, `updated`
- `cookit_recipes_recipe_detected` — `source_id`, `variant_id`, `appliance`,
  `name`, `known`

Example:

```yaml
trigger:
  - platform: event
    event_type: cookit_recipes_recipe_detected
condition:
  - condition: template
    value_template: "{{ not trigger.event.data.known }}"
action:
  - action: notify.notify
    data:
      message: >-
        Unknown recipe {{ trigger.event.data.source_id }}
        ({{ trigger.event.data.variant_id }})
```

## Entities

| Entity | Description |
|---|---|
| `sensor.cookit_recipes_last_detected_recipe` | Name of the last reported recipe (`none`, `unknown` or a name). Attributes: `source_id`, `variant_id`, `appliance`, `detected_at`. |
| `sensor.cookit_recipes_last_import` | Timestamp of the last successful import. |
| `sensor.cookit_recipes_recipe_count` | Number of recipes (diagnostic, disabled by default). |

## Use cases

- Plan the week with your existing `input_select` helpers and build the shopping
  list from the library.
- Let an automation watch the Cookit's source/variant sensors and teach the
  library new variant ids while you cook.
- Keep a personal recipe collection in Home Assistant and share the same data
  with dashboards, scripts and voice assistants.
- Re-import a share link after the vendor changed a page, without touching YAML.

## Data updates

The library is local. There is **no polling**. Data changes only when you call an
action (`import_recipe`, `import_data`, `set_variant`, `remove_recipe`). Share
pages are fetched on demand with Home Assistant's shared `aiohttp` session.
Entities update immediately after a successful action.

## Automation examples

### Teach variant ids from the appliance

Use the included blueprint
`blueprints/automation/cookit_recipes/detect_recipe.yaml`, or this automation:

```yaml
alias: Cookit – Rezept-IDs erfassen
trigger:
  - platform: state
    entity_id: sensor.cookit_rezept_quelle
    not_to: ["unknown", "unavailable", ""]
    for: "00:00:05"
action:
  - action: cookit_recipes.set_variant
    data:
      source_id: "{{ trigger.to_state.state }}"
      variant_id: "{{ states('sensor.cookit_rezept_variante') }}"
      appliance: cookit
    response_variable: result
  - if:
      - condition: template
        value_template: "{{ not result.known }}"
    then:
      - action: notify.notify
        data:
          message: >-
            Unknown recipe: {{ trigger.to_state.state }}
            / {{ states('sensor.cookit_rezept_variante') }}
```

### Week plan → shopping list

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

The blueprint `blueprints/automation/cookit_recipes/weekplan_shopping_list.yaml`
wraps this with selectors for your helpers and todo entity.

### Put a recipe on the Cookit

With `homeconnect_ws` (local) and its `select_only` support:

```yaml
action: cookit_recipes.get_recipe
data:
  name: "{{ states('input_select.wochenplan_montag') }}"
response_variable: recipe
# then call homeconnect_ws.start_program with
#   program: BSH.Common.Program.GuidedProgram
#   select_only: true
#   options:
#     BSH.Common.Option.Content.SourceId: "{{ recipe.source_id }}"
#     BSH.Common.Option.Content.VariantId: "{{ recipe.variants.cookit }}"
```

If no variant is known yet, open the recipe in the Home Connect app once (the
`recipe.app_link` response field) and send it to the Cookit from there. The
appliance then reports the variant and the automation above can store it.

## Supported devices and functions

- **Bosch Cookit (tested: MCC9555DWC)** via `home_connect_alt` and
  `homeconnect_ws`.
- Any public recipe share link on `home-connect.recipes`, independent of the
  appliance that created it. The integration does not verify that a recipe can
  run on a Cookit.
- No appliance control, no firmware access, no cloud login.

## Known limitations

- Share pages are HTML. The parser is tested, but the vendor can change the
  markup at any time. A failed import is reported; re-import after an update.
- A `ContentVariantId` cannot be derived from a share page. It is learned only
  when the appliance reports it or you open the recipe in the app once.
- The public share pages are not the full vendor catalogue.
- Recipe quantities are stored as text. Shopping lists do not scale portions
  automatically.
- The Cookit cannot start a program remotely. Confirmation stays on the device.
- The integration intentionally does not write to your todo list; your
  automation decides where the shopping list goes.

## Troubleshooting

| Problem | What to check |
|---|---|
| `invalid_url` | Use the `https://home-connect.recipes/<code>/<slug>` page, not the `qr.home-connect.com` app link. |
| `cannot_fetch` | The share page is offline, blocks requests, or the link expired. Try it in a browser. |
| Recipe stays `unknown` | Import its share link first, then report the variant again via `set_variant`. |
| Variant is missing when starting | Open the recipe in the Home Connect app once and let the automation capture the variant. |
| Recipe count does not change | `sensor.cookit_recipes_recipe_count` is disabled by default; enable it or use `list_recipes`. |
| Shopping list includes water | Check the option and the `exclude_water` parameter. |

Diagnostics: **Settings → Devices & services → Cookit Recipes → Download
diagnostics**. It includes counts, variants and recipe metadata, not full
ingredient text.

## Removal

1. Remove the integration entry in **Settings → Devices & services**.
2. Delete `custom_components/cookit_recipes`.
3. Optional: delete the stored data in
   `/config/.storage/cookit_recipes.store` (backup it first).
4. Remove your automations/blueprints that call the actions.

### Backups

`create_backup` writes `cookit-recipes-YYYYMMDD-HHMMSS.json` to
`/config/cookit/backups`, keeps the last 20 files and returns an admin-only
download URL. `restore_backup` merges by default; `replace: true` clears the
library first and creates a safety backup. The options menu offers the same with
**Backup & Restore**.

### Recipe management and metadata

The options menu **Manage recipes** provides search, details, app link, refresh,
favorite/category/tags editing and removal. Categories are fixed: Suppe,
Hauptgericht, Beilage, Backen, Dessert, Frühstück, Sonstiges; tags are free.
`last_cooked_at`/`cook_count` are maintained by automatic capture.

## Full documentation

- [docs/GUIDE.md](docs/GUIDE.md) – English user guide.
- [docs/GUIDE.de.md](docs/GUIDE.de.md) – deutsches Benutzerhandbuch.

## Quality

The integration follows the Home Assistant integration quality scale as its
design bar; see `custom_components/cookit_recipes/quality_scale.yaml` for every
rule and the reasons for exemptions. It is distributed via the Marketplace
because ADR-0004 does not allow new core integrations that scrape websites. The
Marketplace still uses the HACS catalog, `hacs.json` and the HACS action.

## License

MIT. Not affiliated with Bosch, BSH Home Appliances or Home Connect.
