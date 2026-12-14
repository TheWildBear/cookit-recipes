# Plan: `cookit_recipes` – HACS-Integration für Cookit-Rezepte

Status: **in Umsetzung** (2026-12-13, Host-Agent)

## Ziel

Eine eigenständige, qualitativ hochwertige HACS-Integration, die ausschließlich den
**Rezept-Teil** rund um Bosch Cookit / Home-Connect-Freigabelinks abdeckt:

- Rezepte aus öffentlichen Freigabe-Links (HTML + JSON-LD) importieren
- Rezeptbibliothek lokal und versioniert speichern (kein `/config`-Dateiwildwuchs)
- Rezepte per Service nachschlagen, auflisten, entfernen, exportieren/importieren
- Zutaten für Wochenpläne als Response liefern (Einkaufsliste bleibt beim Aufrufer)
- Vom Gerät gemeldete `ContentSourceId`/`ContentVariantId` zuordnen
- App-Deep-Link als Fallback erzeugen

**Keine Gerätesteuerung.** Die Doku verlinkt für das Gerät auf:

- `home_connect_alt` (Cloud): Status/Power, kein Rezeptstart (vom Gerät nicht erlaubt)
- `homeconnect_ws` (lokal): Rezeptauswahl, `select_only`; Start bestätigt man am Cookit

**Kein Core.** ADR-0004 schließt neue Core-Integrationen mit Webscraping aus. Die
Quality-Scale-Regeln werden trotzdem als Messlatte genommen; Ziel ist ein Platinum-
Anspruch auf dem Papier (mit begründeten Exemptions), veröffentlicht über HACS.

## Entscheidungen

| Punkt | Entscheidung |
|---|---|
| Domain / Name | `cookit_recipes` / „Cookit Recipes" |
| Verteilung | HACS, Default-Store anstreben |
| Repo | `TheWildBear/cookit-recipes`, MIT |
| Parser | im Integrations-Repo (keine PyPI-Lib) |
| Client | async, `aiohttp`, HA-`ClientSession` wird injiziert |
| Einkaufsliste | nur Response (`get_shopping_list`), kein Schreiben in `todo` |
| Sprache | Englische Basis, `de`-Übersetzung |
| Migration | parallel zu den bestehenden Skripten, später ablösen |
| Qualität | Platinum-Anspruch, alle nicht anwendbaren Regeln begründet exempt |

## Architektur

```
custom_components/cookit_recipes/
  __init__.py          Setup/Unload, Service-Registrierung
  api.py               URL-Validierung, Abruf, HTML/JSON-LD-Parser
  models.py            RecipeRecord, Detection, Snapshot
  store.py             Store + Legacy-Import/Export
  coordinator.py       DataUpdateCoordinator (ohne Polling)
  config_flow.py       User-, Options- und Reconfigure-Flow
  services.py          Actions mit Schemas und Responses
  sensor.py            Katalog-/Import-/Erkennungs-Sensoren
  diagnostics.py       Diagnose-Daten
  repairs.py           Repair-Issue bei fehlgeschlagenem Initial-Import
  const.py             Konstanten, Regexe, Service-/Event-Namen
  manifest.json
  strings.json         EN-Basis
  translations/en.json, de.json
  icons.json
  brand/               eigene Assets (kein Bosch-Logo)
  quality_scale.yaml   alle 54 Regeln mit Status/Begründung
tests/                 pytest + pytest-homeassistant-custom-component
blueprints/automation/cookit_recipes/
docs/                  Nutzer-Doku (EN), README.de.md
hacs.json
pyproject.toml
.github/workflows/     CI, hassfest, HACS validation
```

### Datenmodell

`RecipeRecord` (Key = `source_id`, stabil über Share-Codes hinweg):

- `name`, `source_id`, `share_code`, `share_url`, `app_link`
- `ingredients`, `servings`, `servings_type`, `prep_minutes`, `total_minutes`
- `language`, `image`
- `variants` (Map Appliance → VariantId)
- `imported_at`, `updated_at`

`Store` zusätzlich: `pending_variants` (Varianten für noch unbekannte Rezepte),
`last_import`, `last_detected`.

### Actions

| Action | Response |
|---|---|
| `cookit_recipes.import_recipe` (`url`, `refresh`) | Name, SourceId, created/updated |
| `cookit_recipes.get_recipe` (`name` oder `source_id`) | vollständiges Rezept |
| `cookit_recipes.list_recipes` (`query`) | Namen/SourceIds/Varianten |
| `cookit_recipes.set_variant` (`source_id`, `variant_id`, `appliance`) | known, Name |
| `cookit_recipes.get_shopping_list` (`recipes`, `exclude_water`) | Zutaten, fehlende Rezepte, gefilterte Wasserangaben |
| `cookit_recipes.remove_recipe` | entfernt |
| `cookit_recipes.export_data` | vollständiger Store |
| `cookit_recipes.import_data` | Migration/Backup, inkl. altes `rezeptbuch.json`-Format |

Events: `cookit_recipes_recipe_imported`, `cookit_recipes_recipe_detected`.

### Entities

- `sensor.cookit_recipes_recipe_count` (diagnostic, disabled by default)
- `sensor.cookit_recipes_last_import` (timestamp, diagnostic)
- `sensor.cookit_recipes_last_recipe` (Name, Attribute Source/Variant/Appliance)
- Service-Device `Cookit Recipes` (`DeviceEntryType.SERVICE`)

### Setup

- Singleton-Entry, `unique_id = DOMAIN`
- optionaler Freigabe-Link im Config Flow → echter Abruf als Verbindungstest
- Options/Reconfigure: `exclude_water`
- Initial-Import beim Setup; Fehler → Repair-Issue, Entry läuft weiter
- `runtime_data` hält den Coordinator
- Services werden in `async_setup` registriert und finden den geladenen Entry

## Quality Scale (54 Regeln)

Bronze/Silver/Gold/Platinum vollständig anstreben. Nicht anwendbare Regeln werden
im `quality_scale.yaml` mit Begründung als `exempt` geführt:

- `appropriate-polling`: kein Polling, Store + On-Demand-Import
- `reauthentication-flow`: keine Credentials
- `entity-unavailable`, `log-when-unavailable`: lokaler Store, Fehler pro Action
- `discovery`, `discovery-update-info`, `dynamic-devices`, `stale-devices`:
  kein physisches Gerät
- `docs-conditions`: keine Automation-Conditions

Besonderheiten:

- `async-dependency` / `inject-websession`: in-tree async Client mit
  `aiohttp` und injizierter HA-`ClientSession` → done (Begründung im YAML)
- `test-coverage` / `config-flow-test-coverage`: > 95 %
- `repair-issues`: Issue bei fehlgeschlagenem Initial-Import
- `devices`: Service-Device
- `entity-disabled-by-default`: Diagnose-Sensoren standardmäßig aus

## Teststrategie

- `tests/test_api.py` – URL-Validierung, Parser, Fehlerpfade, Größen-/Redirect-Schutz
- `tests/test_config_flow.py` – leerer Flow, Link-Flow, Fehler, Duplikat, Options,
  Reconfigure
- `tests/test_init.py` – Setup/Unload, Initial-Import (Erfolg/Fehler), Repair-Issue
- `tests/test_services.py` – alle Actions inkl. Schema-/Exception-Fälle,
  Wasserfilter, Dedupe, Legacy-Import, Export
- `tests/test_sensor.py` – Katalog-/Import-/Erkennungs-Sensor, Device-Zuordnung
- `tests/test_diagnostics.py` – Diagnose-Inhalt
- Coverage-Ziel: > 95 % pro Modul (branch)

## Dokumentation

EN-Basis (README + `docs/`), deutsche Übersetzungen der UI-Strings und
`README.de.md`. Pflichtabschnitte gemäß Gold:

- Use Cases, Installation, Removal, Actions, Triggers
- Konfigurations-/Installationsparameter, Datenupdate
- unterstützte Geräte/Funktionen, bekannte Grenzen, Troubleshooting
- Beispiele/Blueprints: Rezept-IDs erfassen, Wochenplan → Einkaufsliste
- Link auf `home_connect_alt` und `homeconnect_ws`; Hinweis auf `select_only`-PR
- Qualitäts-Checkliste als `quality_scale.yaml`

## Migration (parallel)

1. Integration installieren, Entry anlegen.
2. `import_data` mit dem bestehenden `rezeptbuch.json` (35 Rezepte, VariantIds).
3. Bestehende Skripte bleiben unverändert; neue Services parallel nutzen.
4. Vergleich/Wiederholungstest, dann `command_line`-Sensor und Package ablösen.
5. Backup der alten Dateien bleibt liegen.

## Phasen

- [x] Entscheidungen & Plan
- [x] Repo-Skeleton + Testumgebung
- [x] Parser/Store/Services
- [x] Config Flow, Entities, Diagnostics, Repairs
- [x] Tests: 130 Tests, 100 % Coverage, jedes Modul 100 %, ruff + mypy strict grün
- [x] Doku, Blueprints, Branding, HACS/CI
- [x] Migrationstest mit Legacy-Daten (35 Rezepte, 2 Varianten)
- [x] Release 0.1.0 (GitHub-Repo + HACS-kompatibel; Default-Store-PR wegen Label-Rechten geschlossen)

## Risiken / Grenzen

- Share-Seiten sind HTML-Scraping → fragil; Parser-Tests + Repair-Issue.
- VariantIds nur vom Gerät/App; Import allein reicht nicht.
- Kein vollständiger App-Katalog über öffentliche Seiten.
- Cookit erlaubt keinen Fernstart; Doku stellt das klar.
- BSH-Markenrechte: eigene Assets, klarer „inoffiziell"-Hinweis.

## Umsetzungsstand (2026-12-13, Host-Agent; 0.1.1)

- Repo: https://github.com/TheWildBear/cookit-recipes (public, MIT)
- Release: https://github.com/TheWildBear/cookit-recipes/releases/tag/v0.1.1
- CI grün: ruff, mypy strict, pytest 99 %, hassfest, HACS validation
- Auf dem HA-Host installiert (`/config/custom_components/cookit_recipes`), Entry
  `01M9RNJ6KVNSAQR6F9EPPS99NK`, 35 Alt-Rezepte per `import_data` übernommen
  (inkl. der zwei bekannten VariantIds). Alte `command_line`-Lösung bleibt parallel
  unverändert aktiv.
- HACS-Default-Store: PR hacs/default#16345 wurde ohne Label automatisch geschlossen;
  Label `New default repository` kann nur ein Maintainer setzen. Custom-Repository
  funktioniert bereits.

## Laufzeit-Migration auf cookit_recipes (2026-12-13, Host-Agent)

- `script.wochenplan_einkaufen`, `script.cookit_rezept_offnen`,
  `script.cookit_rezept_starten` nutzen jetzt `cookit_recipes.get_shopping_list`
  bzw. `cookit_recipes.get_recipe`; Entity-IDs blieben unverändert.
- `automation.cookit_rezept_ids_erfassen` ruft `cookit_recipes.set_variant` auf und
  schreibt keine `input_text`-Helfer mehr.
- Dashboard `mein-wochenplan`: „Gerät" zeigt den aktivierten Zähler
  `sensor.cookit_recipes_recipe_count` und „Zuletzt gekocht" den
  `sensor.cookit_recipes_last_detected_recipe`; Wartung zeigt Zähler und letzten
  Import. Markdown erklärt die Integration. Keine Referenzen auf `sensor.cookit_rezeptbuch` mehr.
- Entfernt: `/config/cookit/rezeptbuch.json`, `/config/packages/cookit_rezeptbuch.yaml`,
  `sensor.cookit_rezeptbuch`, `sensor.cookit_rezept_erkannt`,
  `input_text.cookit_rezept_ids`, `input_text.cookit_zuletzt`; Recorder-Historie
  dieser Entitäten gepurged.
- Behalten: `cookit_patch.yaml`, `cookit_wochenplan.yaml` (Automation ruft das
  migrierte Skript), `apply_patch.py`.
- Backup vor der Migration: `/home/hassio/backups/20261213-cookit-migration`
  (plus lokale Kopie unter `/home/agent/cookit/backups/...`).
- `services.yaml` ergänzt, damit Home Assistant die Service-Felder ohne Logfehler lädt
  (Release 0.1.2).

## 0.3.0 – Rezeptverwaltung, Historie, Backup (2026-12-14)

- Rezept-Browser: Suche, Details, App-Link, Refresh, Metadaten, Entfernen.
- Favoriten, freie Tags, feste Kategorien; gefilterte `list_recipes`.
- Kochhistorie (`last_cooked_at`, `cook_count`) + `sensor.cookit_recipes_recently_cooked`.
- `validate_links`, `repair_links`, `find_duplicates`, `add_to_todo`,
  `sync_weekplan`, Backup/Restore.
- Backup: `/config/cookit/backups`, letzte 20, admin-geschützter Download,
  Restore mit Merge/Replace und Sicherheitsbackup.
- Settings: Capture-Verzögerung, 24h-Cooldown, Garniturenfilter, Todo-Ziel,
  Reminder-Batchgröße, Wochenplan-Auswahlen.
- Marketplace-Badge/My-Link, monatlicher Reminder-Blueprint, Doku EN/DE.
- Live getestet: Metadaten/Favoritenfilter, Backup-Erstellung, Wochenplan-Sync,
  Dashboard-Buttons, `notify_missing_variants`.
- Release: https://github.com/TheWildBear/cookit-recipes/releases/tag/v0.3.0
- Katalog-PR #16353 auf v0.3.0/neue Action-Runs aktualisiert.
