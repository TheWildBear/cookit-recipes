# Cookit Recipes

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=TheWildBear&repository=cookit-recipes&category=integration)


Eine Home-Assistant-**Rezeptbibliothek** für Bosch Cookit und alle, die öffentliche
Home-Connect-Freigabelinks nutzen. Rezepte werden importiert, lokal gespeichert und
für Wochenplan, Einkaufslisten und die Zuordnung der Geräte-IDs bereitgestellt.

> Inoffiziell, nicht mit Bosch, BSH oder Home Connect verbunden. Es werden keine
> Herstellerdaten ausgeliefert; Rezepte importierst du selbst aus öffentlichen Links.

**Vollständige Schritt-für-Schritt-Anleitung:** [docs/GUIDE.de.md](docs/GUIDE.de.md)
– Installation, jede Einstellung, Batch-Import, Auto-Erfassung,
Benachrichtigungen, Einkaufslisten, Wochenplan, Aktualisieren/Entfernen,
Migration und Fehlerbehebung.

**Die Integration steuert kein Gerät.** Für die Geräteanbindung nutzt du:

- [Home Connect Alt](https://github.com/ekutner/home-connect-hass) für Cloud-Status
  und Power (`home_connect_alt`) oder
- [Home Connect Local](https://github.com/chris-mc1/homeconnect_local_hass) für den
  lokalen WebSocket-Kanal (`homeconnect_ws`).

Der Cookit erlaubt keinen Fernstart: Das Rezept wird auf dem Display geöffnet, die
Bestätigung erfolgt immer am Gerät.

## Warum

- **Ein Ort für Rezepte:** öffentlichen `https://home-connect.recipes/...`-Link
  importieren, statt Daten in einer Datei auf dem Host zu pflegen.
- **Kein „unbekannt" mehr:** gemeldete `ContentSourceId` wird einem Namen zugeordnet;
  die `ContentVariantId` wird gespeichert.
- **Einkaufsliste ohne Copy/Paste:** Zutaten der Woche als Response abrufen und in
  eine eigene Todo-Liste schreiben.
- **Automatische Rezept-ID-Erfassung:** optional die Source-/Variant-Sensoren
  beobachten und neue Rezepte beim Kochen lernen.
- **Batch-Import, Aktualisieren, Entfernen:** Links über die UI verwalten, ein
  oder alle Rezepte aktualisieren, Rezepte mit Bestätigung entfernen.
- **Optionale normale Benachrichtigungen:** Ziele aus einer gescannten
  `notify.*`-Liste wählen; Fehler bleiben persistente HA-Benachrichtigungen.
- **Erinnerungen für fehlende Varianten:** bis zu 10 Einzelnachrichten mit
  App-Link; bei deaktivierten Benachrichtigungen eine persistente Sammelnachricht.
- **Rezept-Browser, Historie und Backups:** Rezepte suchen/verwalten, Kochzähler,
  Link-Prüfung und admin-geschützte Backups.
- **Unabhängig von der Geräteintegration:** Die Bibliothek liefert nur Daten und
  Aktionen; deine Automation entscheidet, wie das Rezept auf den Cookit kommt.

## Installation

### Marketplace (empfohlen, HA 2026.11+)

Der Marketplace ersetzt HACS und ist Teil von Home Assistant.

1. **Einstellungen → Marketplace** öffnen.
2. Beim ersten Mal den Community-Hinweis lesen und bestätigen.
3. **Add from link** wählen, `https://github.com/TheWildBear/cookit-recipes`
   eintragen und die GitHub-Geräteanmeldung bestätigen.
4. Repository öffnen und **Install** wählen.
5. Der Einrichtungsdialog öffnet direkt; dort abschließen. Eine Neuinstallation
   braucht keinen Neustart, Updates eventuell schon.

Das Repository ist noch nicht im Katalog, daher einmalig über den Link
hinzufügen. Auf Home Assistant 2026.10 oder älter HACS verwenden: **HACS →
Integrationen → Custom repositories → Integration**, installieren, neu starten,
dann die Integration unter Einstellungen hinzufügen.

### Manuell

1. `custom_components/cookit_recipes` nach `/config/custom_components/` kopieren.
2. Home Assistant neu starten.
3. Integration in der UI hinzufügen.

Beim Einrichten kann optional ein öffentlicher Freigabelink angegeben werden. Er
wird sofort abgerufen und geparst – das ist gleichzeitig der Verbindungstest. Leer
lassen erzeugt eine leere Bibliothek; Rezepte kommen später über
`cookit_recipes.import_recipe`.

## Konfiguration

Neue Rezepte später: **Einstellungen → Geräte & Dienste → Cookit Recipes →
Konfigurieren → Rezeptlink hinzufügen**. Freigabelink einfügen; die Integration
lädt und importiert ihn. Danach **Nächster Link** oder **Fertig** wählen.

| Feld | Wann | Beschreibung |
|---|---|---|
| Rezept-Freigabelink | Einrichtung | Optionaler `https://home-connect.recipes/<code>/<slug>`-Link, wird einmal importiert. |
| Wasser ausschließen | Optionen | Entfernt Einträge wie `800 ml Wasser` aus Einkaufslisten. Standard: an. |
| Zusätzlich ignorieren | Optionen | Komma-/Zeilenliste weiterer Zutatenbegriffe (Teilstring). |
| Auto-Erfassung | Optionen | Source-/Variant-Sensoren und Geräteschlüssel; standardmäßig aus. |
| Benachrichtigungen | Optionen | Aktivieren, gescannte `notify.*`-Ziele und Ereignisse wählen. |
| Capture-Verzögerung/Cooldown | Optionen | 3–60 s; unbekannte Source-IDs werden nach 24 h erneut gemeldet. |
| Garnituren ausschließen | Optionen | Filtert „zum Garnieren“, „zum Servieren“, Deko. |
| Todo-Ziel | Optionen | Optionales Ziel für `add_to_todo`. |
| Reminder-Batch | Optionen | 5, 10 oder 20 Einzelnachrichten pro Lauf. |
| Wochenplan-Auswahlen | Optionen | Input-Selects, die nach Import/Entfernen aktualisiert werden. |

Das Optionsmenü enthält zusätzlich **Rezeptlink hinzufügen**, **Mehrere Links
importieren**, **Rezept entfernen**, **Fehlende Varianten melden**, **Rezepte verwalten** und
**Backup & Restore**. Details: [docs/GUIDE.de.md](docs/GUIDE.de.md).

Die Option lässt sich später über **Konfigurieren** bzw. den Reconfigure-Flow ändern.
Es werden keine Zugangsdaten gespeichert.

## Aktionen

### `cookit_recipes.import_recipe`

```yaml
action: cookit_recipes.import_recipe
data:
  url: "https://home-connect.recipes/ua1438f4/champignons-mit-knoblauchsauce"
response_variable: imported
```

Response: `source_id`, `name`, `created`, `updated`, `servings`, `ingredients`.
Erneuter Import aktualisiert den Datensatz und behält gelernte Varianten.

### `cookit_recipes.import_catalog_recipe`

Importiert ein Rezept aus dem öffentlichen Home-Connect-Rezeptkatalog (anonyme,
nur lesende Abfrage der Rezept-Web-App, inklusive Zutaten, Zubereitungsschritten,
Nährwerten, Bild und Cookit-Varianten-ID) in die lokale Bibliothek:

```yaml
action: cookit_recipes.import_catalog_recipe
data:
  source_id: "cecdb6ed-dcc2-4d3c-97ae-b5fb6375ebbb"
response_variable: imported
```

`variant_id` ist optional; ohne Angabe wird die erste Variante verwendet.
Katalogrezepte haben `source: catalog`. `refresh_recipe`/`refresh_all`
aktualisieren sie erneut aus dem Katalog, auch ohne Freigabelink. Die
Rezeptdaten enthalten zusätzlich `steps`, `nutrition` und `source`; ältere
Rezepte und Backups bleiben kompatibel.

### `cookit_recipes.get_recipe`

```yaml
action: cookit_recipes.get_recipe
data:
  name: "Champignons mit Knoblauchsauce"
response_variable: recipe
```

Genau eines von `name` oder `source_id` angeben.

### `cookit_recipes.list_recipes`

```yaml
action: cookit_recipes.list_recipes
data:
  query: "suppe"
response_variable: matches
```

### `cookit_recipes.set_variant`

```yaml
action: cookit_recipes.set_variant
data:
  source_id: "134bb299-d3fd-45a1-97d2-e2b9370fa850"
  variant_id: "840b35ca-8159-47bc-bee7-933a2238a734"
  appliance: cookit
response_variable: detected
```

Unbekannte Source-IDs werden als „pending" gespeichert und beim späteren Import
automatisch übernommen. Response enthält `known` und `name`.

### `cookit_recipes.get_shopping_list`

```yaml
action: cookit_recipes.get_shopping_list
data:
  recipes:
    - "Blitz-Gemüsesuppe"
    - "Rote Linsen-Bolognese"
response_variable: shopping
```

Response: `recipes`, `missing`, `ingredients`, `excluded`. Identische Zutaten werden
dedupliziert; Wasser wird gemäß Option/Parameter gefiltert.

### `cookit_recipes.remove_recipe`

Entfernt ein Rezept per Name oder Source-ID. Das Optionsmenü bietet dasselbe mit
Bestätigungsschritt.

### `cookit_recipes.refresh_recipe` / `cookit_recipes.refresh_all`

Lädt ein Rezept oder alle Rezepte mit gespeicherter Freigabeseite neu. Rezepte
ohne URL werden übersprungen. Kein automatisches Intervall.

### `cookit_recipes.notify_missing_variants`

Sendet bis zu **10 Einzelnachrichten** mit App-Link für Rezepte ohne Variante.
Tippen öffnet das Rezept direkt in der Home-Connect-App. Der nächste Lauf nimmt
Rezepte, die nie/am längsten nicht gemeldet wurden. Bei deaktivierten oder nicht
erreichbaren Benachrichtigungen entsteht eine persistente Sammelnachricht mit
allen fehlenden Rezepten.

### `cookit_recipes.export_data` / `cookit_recipes.import_data`

Backup/Restore und Migration des alten `rezeptbuch.json`-Formats. `import_data`
akzeptiert ein Exportobjekt, eine Liste von Rezeptdatensätzen oder das alte
`rezepte`/`links`/`ids`-Objekt.

## Trigger (Events)

- `cookit_recipes_recipe_imported` – `source_id`, `name`, `created`, `updated`
- `cookit_recipes_recipe_detected` – `source_id`, `variant_id`, `appliance`, `name`, `known`

Beispiel:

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
        Unbekanntes Rezept {{ trigger.event.data.source_id }}
        ({{ trigger.event.data.variant_id }})
```

## Entitäten

| Entität | Beschreibung |
|---|---|
| `sensor.cookit_recipes_last_detected_recipe` | Name des zuletzt gemeldeten Rezepts (`none`, `unknown` oder Name). Attribute: `source_id`, `variant_id`, `appliance`, `detected_at`. |
| `sensor.cookit_recipes_last_import` | Zeitpunkt des letzten erfolgreichen Imports. |
| `sensor.cookit_recipes_recipe_count` | Anzahl Rezepte (diagnostisch, standardmäßig deaktiviert). |

## Anwendungsfälle

- Wochenplan mit vorhandenen `input_select`-Helfern pflegen und die Einkaufsliste
  aus der Bibliothek bauen.
- Eine Automation beobachtet die Source/Variant-Sensoren des Cookits und lernt beim
  Kochen die Varianten-IDs.
- Persönliche Rezeptsammlung in Home Assistant für Dashboards, Skripte und Sprach-
  assistenten.
- Freigabelink nach einer Seitenänderung neu importieren, ohne YAML anzufassen.

## Datenaktualisierung

Die Bibliothek ist lokal. Es gibt **kein Polling**. Daten ändern sich nur durch
Aktionen (`import_recipe`, `import_data`, `set_variant`, `remove_recipe`).
Freigabeseiten werden bei Bedarf mit der gemeinsamen `aiohttp`-Session von Home
Assistant abgerufen. Entitäten aktualisieren sich sofort nach der Aktion.

## Automationsbeispiele

### Varianten-IDs vom Gerät lernen

Blueprint `blueprints/automation/cookit_recipes/detect_recipe.yaml` oder:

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
            Unbekannt: {{ trigger.to_state.state }}
            / {{ states('sensor.cookit_rezept_variante') }}
```

### Wochenplan → Einkaufsliste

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

Der Blueprint `blueprints/automation/cookit_recipes/weekplan_shopping_list.yaml`
verpackt das mit Auswahlfeldern für Helfer und Todo-Liste.

### Rezept auf den Cookit legen

Mit `homeconnect_ws` (lokal) und `select_only`:

```yaml
action: cookit_recipes.get_recipe
data:
  name: "{{ states('input_select.wochenplan_montag') }}"
response_variable: recipe
# danach homeconnect_ws.start_program aufrufen mit
#   program: BSH.Common.Program.GuidedProgram
#   select_only: true
#   options:
#     BSH.Common.Option.Content.SourceId: "{{ recipe.source_id }}"
#     BSH.Common.Option.Content.VariantId: "{{ recipe.variants.cookit }}"
```

Ist noch keine Variante bekannt: Rezept einmal in der Home-Connect-App öffnen
(`recipe.app_link`) und von dort an den Cookit senden. Das Gerät meldet dann die
Variante, die obige Automation speichert sie.

## Unterstützte Geräte und Funktionen

- **Bosch Cookit (getestet: MCC9555DWC)** über `home_connect_alt` und `homeconnect_ws`.
- Jeder öffentliche Freigabelink auf `home-connect.recipes`, unabhängig vom Gerät,
  das ihn erzeugt hat. Ob ein Rezept am Cookit läuft, prüft die Integration nicht.
- Keine Gerätesteuerung, kein Firmware-Zugriff, kein Cloud-Login.

## Bekannte Grenzen

- Freigabeseiten sind HTML. Der Parser ist getestet, aber der Hersteller kann das
  Markup ändern. Fehlschläge werden gemeldet; danach neu importieren.
- Eine `ContentVariantId` steht nicht auf der Freigabeseite. Sie wird nur gelernt,
  wenn das Gerät sie meldet oder das Rezept einmal in der App geöffnet wird.
- Die öffentlichen Freigabeseiten sind nicht der vollständige Herstellerkatalog.
- Mengen sind Text. Einkaufslisten skalieren Portionen nicht automatisch.
- Der Cookit kann nicht ferngestartet werden; die Bestätigung bleibt am Gerät.
- Die Integration schreibt nicht selbst in Todo-Listen; das übernimmt deine Automation.

## Fehlerbehebung

| Problem | Prüfen |
|---|---|
| `invalid_url` | `https://home-connect.recipes/<code>/<slug>` verwenden, nicht den `qr.home-connect.com`-App-Link. |
| `cannot_fetch` | Freigabeseite offline, blockiert oder abgelaufen. Im Browser testen. |
| Rezept bleibt `unknown` | Erst den Freigabelink importieren, dann die Variante erneut per `set_variant` melden. |
| Variante fehlt beim Start | Rezept einmal in der Home-Connect-App öffnen und die Automation die Variante erfassen lassen. |
| Rezeptanzahl ändert sich nicht | `sensor.cookit_recipes_recipe_count` ist standardmäßig deaktiviert; aktivieren oder `list_recipes` nutzen. |
| Wasser steht auf der Liste | Option und `exclude_water`-Parameter prüfen. |

Diagnose: **Einstellungen → Geräte & Dienste → Cookit Recipes → Diagnose
herunterladen**. Enthält Zähler, Varianten und Rezept-Metadaten, keine vollständigen
Zutatenlisten.

## Entfernen

1. Eintrag unter **Einstellungen → Geräte & Dienste** entfernen.
2. `custom_components/cookit_recipes` löschen.
3. Optional `/config/.storage/cookit_recipes.store` löschen (vorher sichern).
4. Automationen/Blueprints entfernen, die die Aktionen aufrufen.

### Backups

`create_backup` schreibt `cookit-recipes-YYYYMMDD-HHMMSS.json` nach
`/config/cookit/backups`, behält die letzten 20 Dateien und liefert einen
admin-geschützten Download-Link. `restore_backup` führt standardmäßig zusammen;
`replace: true` leert die Bibliothek vorher und erstellt ein Sicherheitsbackup.
Das Optionsmenü bietet dasselbe unter **Backup & Restore**.

### Rezeptverwaltung und Metadaten

**Rezepte verwalten** bietet Suche, Details, App-Link, Aktualisieren,
Favorit/Kategorie/Tags und Entfernen. Kategorien sind fest: Suppe,
Hauptgericht, Beilage, Backen, Dessert, Frühstück, Sonstiges; Tags sind frei.
`last_cooked_at`/`cook_count` werden von der automatischen Erfassung gepflegt.

## Vollständige Dokumentation

- [docs/GUIDE.de.md](docs/GUIDE.de.md) – deutsches Benutzerhandbuch.
- [docs/GUIDE.md](docs/GUIDE.md) – englische Fassung.

## Qualität

Die Integration orientiert sich an der Home-Assistant-Integration-Quality-Scale;
`custom_components/cookit_recipes/quality_scale.yaml` enthält jede Regel und die
Begründung für Ausnahmen. Verteilung über den Marketplace, weil ADR-0004 neue
Core-Integrationen mit Webscraping ausschließt. Der Marketplace nutzt weiterhin
den HACS-Katalog, `hacs.json` und die HACS-Action.

## Lizenz

MIT. Nicht mit Bosch, BSH Home Appliances oder Home Connect verbunden.
