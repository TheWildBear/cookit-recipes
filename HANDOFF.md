# Handoff: Cookit-Rezepte → HACS-Integration

Dieser Chat wurde vom lokalen Rechner (`/home/thewildbear`) auf den Host-Agenten
importiert. Session-ID: `ses_d8eddcef5ffegtgfeZ34vigcgS`
Arbeitsverzeichnis: `/home/agent/cookit-recipes`

## Stand (aus dem Chat)

- Bestehende Rezeptdaten (35 Rezepte, VariantIds) liegen als Referenz unter
  `/home/agent/cookit/daten/rezeptbuch.json`.
- Werkzeuge/Notizen: `/home/agent/cookit/{werkzeuge,plan,ha-host,README.md}`.
- Die alten absoluten Pfade `/home/thewildbear/...` aus dem Transkript existieren
  hier nicht; die Kopie liegt unter `/home/agent/cookit/`.
- Home-Assistant-MCP ist auf dem Host konfiguriert (`~/.config/opencode/opencode.json`).

## Beschlossen

- Eigenständige **HACS-Integration, nur Rezepte**; keine Gerätesteuerung.
- **Kein Core**: ADR-0004 verbietet neue Integrationen, die Websites scrapen.
- Doku verlinkt für das Gerät auf `home_connect_alt` (Cloud) und
  `homeconnect_ws` (lokal, `select_only`); Fernstart am Cookit bleibt unmöglich.

## Noch zu entscheiden (siehe Chat)

1. Domain: `cookit_recipes` vs. `home_connect_recipes`.
2. Quality-Ziel: Silver vs. Gold/Platinum.
3. Parser im Integration-Repo vs. eigene PyPI-Lib.
4. Einkaufsliste: nur Response vs. direkt in `todo` schreiben.
5. Doku-Sprache: Englisch + Deutsch oder Deutsch zuerst.
6. Repo: `TheWildBear/cookit-recipes`, MIT, HACS.

## Nächster Schritt

Entscheidungen festhalten, dann Repo-Skeleton anlegen:
`custom_components/cookit_recipes/` (config_flow, coordinator, store, services,
sensor, api/parser, strings/translations, icons, brand), `tests/`, `hacs.json`,
CI, Doku + Blueprints.
