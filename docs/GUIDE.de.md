# Cookit Recipes – Benutzerhandbuch

Dieses Handbuch erklärt Installation, Einstellungen, Alltag, Automationen und
Fehlerbehebung – ohne KI.

## 1. Was die Integration macht

Cookit Recipes ist eine **Rezeptbibliothek für Home Assistant**.

Sie:

- importiert Rezepte aus öffentlichen Home-Connect-Freigabelinks,
- speichert Zutaten, Portionen, Zeiten, App-Links und Content-IDs lokal,
- ordnet gemeldete `ContentSourceId` / `ContentVariantId` Rezepten zu,
- liefert zusammengeführte Zutaten für Einkaufslisten,
- kann Rezepte aktualisieren, im Batch importieren, entfernen und anzeigen.

Sie **steuert den Cookit nicht**, startet keine Programme und meldet sich nicht
an der Bosch-/BSH-Cloud an. Der komplette Herstellerkatalog ist nicht
verfügbar. Für das Gerät nutzt du:

- [Home Connect Alt](https://github.com/ekutner/home-connect-hass) für Cloud-
  Status und Power,
- [Home Connect Local](https://github.com/chris-mc1/homeconnect_local_hass) für
  den lokalen Kanal und die Rezeptauswahl.

Die Bestätigung „Anfangen?" erfolgt immer am Cookit.

## 2. Voraussetzungen

- Home Assistant 2026.6 oder neuer.
- Ein öffentlicher Rezept-Freigabelink, Format
  `https://home-connect.recipes/<code>/<slug>`.
- Optional `home_connect_alt` und/oder `homeconnect_ws`.

## 3. Installation

### Marketplace (empfohlen, Home Assistant 2026.11+)

Der Marketplace ersetzt HACS und ist Teil von Home Assistant.

1. **Einstellungen → Marketplace** öffnen.
2. Beim ersten Mal den Community-Hinweis bestätigen.
3. **Add from link** wählen, `https://github.com/TheWildBear/cookit-recipes`
   eintragen und die GitHub-Geräteanmeldung bestätigen.
4. Repository öffnen und **Install** wählen.
5. Der Einrichtungsdialog öffnet direkt; dort abschließen. Eine Neuinstallation
   braucht keinen Neustart, Updates eventuell.

Das Repository ist noch nicht im Katalog, daher einmalig über den Link
hinzufügen. Auf Home Assistant 2026.10 oder älter HACS verwenden: **HACS →
Integrationen → Custom repositories**, installieren, neu starten, dann die
Integration hinzufügen.

### Manuell

1. Ordner `custom_components/cookit_recipes` aus dem Release nach
   `/config/custom_components/` kopieren.
2. Home Assistant neu starten.
3. Integration in der UI hinzufügen.

## 4. Erste Einrichtung

Das Setup hat ein optionales Feld für einen Freigabelink:

- Link einfügen → ein Rezept wird sofort importiert.
- Leer lassen → leere Bibliothek.

Der Link wird beim Speichern wirklich abgerufen; Tippfehler fallen sofort auf.

Anschließend gibt es:

- ein Dienst-Gerät **Cookit Recipes**,
- `sensor.cookit_recipes_last_detected_recipe`,
- `sensor.cookit_recipes_last_import`,
- `sensor.cookit_recipes_recipe_count` (diagnostisch, standardmäßig deaktiviert).

## 5. Einstellungen

**Einstellungen → Geräte & Dienste → Cookit Recipes → Konfigurieren**

Menü:

- **Einstellungen**
- **Rezeptlink hinzufügen**
- **Mehrere Links importieren**
- **Rezept entfernen**
- **Fehlende Varianten melden**
- **Rezepte verwalten**
- **Backup & Restore**

### Einstellungsreferenz

| Einstellung | Standard | Bedeutung |
|---|---|---|
| Wasser aus Einkaufslisten entfernen | an | Entfernt Zeilen wie `800 ml Wasser`. |
| Zusätzlich ignorieren | leer | Komma- oder Zeilenliste. Case-insensitives Teilstring-Matching: `Salz` trifft auch `Meersalz`. |
| Rezept-IDs automatisch erfassen | aus | Hört auf die beiden Sensoren und speichert Source/Variant. |
| Sensor für ContentSourceId | keiner | Sensor mit der Rezept-Source-ID, z. B. `sensor.cookit_rezept_quelle`. |
| Sensor für ContentVariantId | keiner | Sensor mit der Variant-ID, z. B. `sensor.cookit_rezept_variante`. |
| Geräteschlüssel | `cookit` | Schlüssel für die Variantenzuordnung; bei einem zweiten Cookit ändern. |
| Benachrichtigungen aktivieren | aus | Sendet normale Benachrichtigungen an die Ziele. |
| Benachrichtigungsziele | leer | Multi-Select aller verfügbaren `notify.*`-Services; wird beim Öffnen gescannt. `notify.send_message` ist ausgeschlossen. |
| Erfolgreichen Import melden | an | Meldet einen erfolgreichen Import über die Aktion. Config-Flow-Importe zeigen ihre eigene Erfolgsseite. |
| Capture-Verzögerung | 5 s | Wartezeit nach Source-Änderung, 3–60 s. |
| Garnituren ausschließen | aus | Filtert Garnier-/Servier-/Deko-Einträge. |
| Todo-Ziel | leer | Optionales Ziel für `add_to_todo`. |
| Reminder-Batch | 10 | 5, 10 oder 20 Einzelnachrichten pro Lauf. |
| Wochenplan-Auswahlen | leer | Input-Selects, die nach Import/Entfernen aktualisiert werden. |
| Unbekanntes Rezept melden | an | Meldet eine unbekannte Source-ID aus der automatischen Erfassung. |

Automatische Erfassung ohne beide Sensoren oder Benachrichtigungen ohne Ziel
werden beim Speichern abgelehnt.

## 6. Rezepte importieren

### Ein Link

1. **Konfigurieren → Rezeptlink hinzufügen**.
2. Freigabelink einfügen.
3. Absenden. Das Rezept wird anhand der `source_id` neu angelegt oder aktualisiert.
4. **Nächster Link** oder **Fertig**.

### Mehrere Links

1. **Konfigurieren → Mehrere Links importieren**.
2. Eine URL pro Zeile einfügen.
3. Absenden. Die Zusammenfassung zeigt neu, aktualisiert und fehlerhaft.
4. **Nächster Batch** oder **Fertig**.

Fehlerhafte Zeilen stoppen den Rest nicht.

### Vom Dashboard

`input_text`-Helfer und Script:

```yaml
# Helfer: input_text.cookit_rezeptlink, max 255, Icon mdi:link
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

Dazu eine Entities-Karte mit dem Helfer und einen Button auf das Script.

### Fehlende Varianten melden

**Konfigurieren → Fehlende Varianten melden** sendet pro Lauf maximal **10
Einzelnachrichten**. Jede öffnet das Rezept direkt in der Home-Connect-App
(`clickAction`); von dort nur noch an den Cookit senden.

Die Integration merkt sich pro Rezept, wann es zuletzt gemeldet wurde; der
nächste Lauf nimmt die nie/am längsten nicht gemeldeten. Sind Benachrichtigungen
aus oder kein Ziel erreichbar, entsteht eine persistente Sammelnachricht mit
allen Rezepten ohne Variante.

Dieselbe Aktion gibt es als `cookit_recipes.notify_missing_variants` und als
Dashboard-Button.

### Link-Formate

Gültig:

```text
https://home-connect.recipes/8ttf0ws9/beet-wellington
```

Nicht gültig:

- `https://qr.home-connect.com/...` (App-Link ohne Rezeptinhalt),
- Links von anderen Hosts,
- lokale Dateien.

## 7. Automatische Rezept-ID-Erfassung

Der Cookit meldet beim Öffnen/Start:

- `ContentSourceId` – das Rezept,
- `ContentVariantId` – die Gerätevariante.

**Rezept-IDs automatisch erfassen** aktivieren und beide Sensoren auswählen.
Die Integration wartet 5 Sekunden nach einer Source-Änderung und speichert das
Paar.

Unbekannte Rezepte lösen eine normale Benachrichtigung aus, wenn
Benachrichtigungen aktiv sind.

Die alte Erfassungs-Automation wird **nicht** automatisch deaktiviert. Nach dem
Test manuell ausschalten, sonst gibt es doppelte Meldungen.

## 8. Benachrichtigungen

Benachrichtigungen sind normale `notify.*`-Aufrufe. Die Zielliste wird beim
Öffnen der Einstellungen aus Home Assistant gescannt; neue Mobile-App-Ziele
erscheinen ohne YAML-Bearbeitung.

- Erfolgreicher Import über `import_recipe` → Meldung (wenn aktiv).
- Unbekanntes Rezept aus Auto-Erfassung → Meldung (wenn aktiv).
- Importfehler → **nur persistente Benachrichtigung**, nie Push.
- Config-Flow-Import → keine Meldung; der Dialog zeigt den Erfolg.

## 9. Einkaufslisten

`cookit_recipes.get_shopping_list` liefert:

- `recipes` – gefundene Rezeptnamen,
- `missing` – Namen, die nicht in der Bibliothek sind,
- `ingredients` – deduplizierte Zutaten,
- `excluded` – Wasser-/Vorratseinträge, die gefiltert wurden.

Beispiel-Automation:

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

Die Integration schreibt selbst nie in eine Todo-Liste.

## 10. Wochenplan

Die Integration besitzt keine eigenen Wochenplan-Helfer. Die vorhandenen
`input_select.wochenplan_*` bleiben bestehen.

Da `input_select`-Optionen statisch sind, aktualisiert ein Sync-Script sie:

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

`input_select.set_options` gilt nur zur Laufzeit. Eine Automation auf
`homeassistant_started` ruft das Script nach jedem Neustart auf. Bewusst keine
Manipulation der Helper-Konfiguration.

## 11. Rezept auf den Cookit legen

Mit `homeconnect_ws` und `select_only`:

```yaml
action: cookit_recipes.get_recipe
data:
  name: "{{ states('input_select.wochenplan_montag') }}"
response_variable: recipe
# danach homeconnect_ws.start_program:
# program: BSH.Common.Program.GuidedProgram
# select_only: true
# options:
#   BSH.Common.Option.Content.SourceId: "{{ recipe.source_id }}"
#   BSH.Common.Option.Content.VariantId: "{{ recipe.variants.cookit }}"
```

Fehlt die Variante, bleibt nur der App-Link. Rezept einmal in der
Home-Connect-App öffnen; das Gerät meldet die Variante, die Auto-Erfassung
speichert sie.

## 12. Aktualisieren und entfernen

- **Ein Rezept aktualisieren:** `cookit_recipes.refresh_recipe` mit `name` oder
  `source_id`. Rezepte ohne gespeicherte Freigabeseite werden übersprungen.
- **Alle aktualisieren:** `cookit_recipes.refresh_all`; liefert aktualisiert,
  übersprungen und fehlerhaft. Kein automatisches Intervall.
- **Entfernen:** **Konfigurieren → Rezept entfernen**, Rezept wählen,
  bestätigen. Die Wochenplan-Optionen werden nicht automatisch bereinigt;
  danach das Sync-Script laufen lassen.

## 13. Migration aus dem alten Rezeptbuch

Altes JSON-Buch:

```yaml
action: cookit_recipes.import_data
data:
  data: !include cookit/rezeptbuch.json
```

Das alte Format ist ein Objekt mit `rezepte`, `links` und `ids`. Varianten
bleiben erhalten. Der Import ist idempotent: zweimal ausführen aktualisiert,
statt zu duplizieren.

## 14. Entitäten, Aktionen, Events

### Entitäten

- `sensor.cookit_recipes_last_detected_recipe` – Name, Attribute `source_id`,
  `variant_id`, `appliance`, `detected_at`.
- `sensor.cookit_recipes_last_import` – Zeitstempel.
- `sensor.cookit_recipes_recipe_count` – Anzahl, diagnostisch, standardmäßig aus.

### Aktionen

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

## 15. Fehlerbehebung

| Problem | Prüfen |
|---|---|
| `invalid_url` | `home-connect.recipes`-Freigabeseite statt App-QR-Link verwenden. |
| `cannot_connect` | Seite offline, blockiert oder geändert. Im Browser testen. |
| Rezept bleibt unbekannt | Freigabelink importieren, dann Variante erneut erfassen. |
| Keine Benachrichtigung | Benachrichtigungen aktiv? Ziel gewählt? `notify_on_import`/`notify_on_unknown` an? |
| Ziel fehlt | Liste wird live gescannt; Ziel erneut in den Einstellungen wählen. |
| Wochenplan-Optionen nach Neustart weg | Startup-Automation für das Sync-Script anlegen. |
| Erinnerungen wiederholen dieselben Rezepte | Jeder Lauf sendet die nächsten 10; nach allen Rezepten beginnt der Zyklus mit den ältesten Erinnerungen. |
| Variante fehlt beim Vorwählen | Rezept einmal in der Home-Connect-App öffnen. |
| Zähler nicht verfügbar | Diagnose-Sensor ist standardmäßig aus; in den Entitäts-Einstellungen aktivieren. |
| Alte Sensoren werden referenziert | Dashboards/Automationen auf `cookit_recipes` umstellen. |

Diagnose: **Einstellungen → Geräte & Dienste → Cookit Recipes → Diagnose
herunterladen**.

## 16. Bekannte Grenzen

- Freigabeseiten sind HTML; Herstelleränderungen können den Parser brechen.
- Öffentliche Freigabeseiten sind nicht der vollständige App-Katalog.
- Varianten-IDs lassen sich nicht aus der Freigabeseite ableiten.
- Zutatenmengen sind Text; keine Portionsskalierung.
- Der Cookit kann nicht ferngestartet werden.
- Wochenplan-Sync ist Laufzeit-only und braucht die Startup-Automation.
- Importfehler sind persistente Benachrichtigungen; normale Notifications sind optional.

## 17. Qualität und Lizenz

Die Integration orientiert sich an der Home-Assistant-Quality-Scale; siehe
`custom_components/cookit_recipes/quality_scale.yaml`. Verteilung über den
Marketplace, weil ADR-0004 neue Core-Integrationen mit Webscraping ausschließt.
Der Marketplace nutzt weiterhin den HACS-Katalog, `hacs.json` und die HACS-Action.
MIT-Lizenz;
inoffiziell, nicht mit Bosch, BSH oder Home Connect verbunden.


## 18. Rezeptverwaltung, Historie und Backup

### Rezepte verwalten

**Konfigurieren → Rezepte verwalten** sucht nach Name/Source-ID und öffnet ein
Detailmenü: in App öffnen, aktualisieren, Favorit/Kategorie/Tags bearbeiten,
entfernen. Kategorien sind fest, Tags frei. `last_cooked_at` und `cook_count`
werden von der automatischen Erfassung gepflegt.

### Gefilterte Suche

`list_recipes` akzeptiert `favorite`, `tag`, `category` und `has_variant`.

### Links prüfen/reparieren

- `validate_links` → `ok`, `broken`, `without_url`, `errors`
- `repair_links` → importiert fehlerhafte Freigabeseiten erneut

Nur manuell, kein Polling.

### Todo

Optionales Todo-Ziel in den Einstellungen; `add_to_todo(recipes, todo_entity,
exclude_water)` respektiert die Zutatenfilter und überspringt vorhandene
Einträge.

### Backup

`create_backup` schreibt `/config/cookit/backups/cookit-recipes-YYYYMMDD-HHMMSS.json`,
behält die letzten 20 und liefert einen **admin-geschützten** Download-Link.
Das Optionsmenü **Backup & Restore** erstellt, listet und restauriert Backups.
Restore führt standardmäßig zusammen; Ersetzen leert vorher und erstellt ein
Sicherheitsbackup. Backups enthalten Rezepte, Varianten, Tags/Favoriten/
Kategorien, Pending-Varianten und letzte Erkennung; Einstellungen nicht.

### Duplikate und Wochenplan

`find_duplicates` meldet Rezepte mit gleichem normalisiertem Namen; nichts wird
automatisch gelöscht. `sync_weekplan` aktualisiert die konfigurierten
Input-Selects; das passiert bei konfigurierten Selects auch nach Import/Entfernen.

### Monatlicher Erinnerungs-Blueprint

`blueprints/automation/cookit_recipes/monthly_missing_variants.yaml` ruft
`notify_missing_variants` monatlich am gewählten Tag/Uhrzeit auf.
