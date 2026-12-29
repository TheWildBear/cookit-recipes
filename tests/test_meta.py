"""Meta tests: translations, manifest, quality scale and documentation."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "cookit_recipes"

QUALITY_RULES = {
    "action-setup",
    "appropriate-polling",
    "brands",
    "common-modules",
    "config-flow",
    "config-flow-test-coverage",
    "dependency-transparency",
    "docs-actions",
    "docs-conditions",
    "docs-high-level-description",
    "docs-installation-instructions",
    "docs-removal-instructions",
    "docs-triggers",
    "entity-event-setup",
    "entity-unique-id",
    "has-entity-name",
    "runtime-data",
    "test-before-configure",
    "test-before-setup",
    "unique-config-entry",
    "action-exceptions",
    "config-entry-unloading",
    "docs-configuration-parameters",
    "docs-installation-parameters",
    "entity-unavailable",
    "integration-owner",
    "log-when-unavailable",
    "parallel-updates",
    "reauthentication-flow",
    "test-coverage",
    "devices",
    "diagnostics",
    "discovery",
    "discovery-update-info",
    "docs-data-update",
    "docs-examples",
    "docs-known-limitations",
    "docs-supported-devices",
    "docs-supported-functions",
    "docs-troubleshooting",
    "docs-use-cases",
    "dynamic-devices",
    "entity-category",
    "entity-device-class",
    "entity-disabled-by-default",
    "entity-translations",
    "exception-translations",
    "icon-translations",
    "reconfiguration-flow",
    "repair-issues",
    "stale-devices",
    "async-dependency",
    "inject-websession",
    "strict-typing",
}


def _keys(data, prefix: str = "") -> set[str]:
    result: set[str] = set()
    if isinstance(data, dict):
        for key, value in data.items():
            path = f"{prefix}/{key}"
            result.add(path)
            result |= _keys(value, path)
    return result


def _strings(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


async def test_translation_key_parity() -> None:
    base = _keys(_strings(COMPONENT / "strings.json"))
    for name in ("en.json", "de.json"):
        other = _keys(_strings(COMPONENT / "translations" / name))
        assert other == base, name


async def test_translations_contain_no_urls() -> None:
    for path in (
        COMPONENT / "strings.json",
        COMPONENT / "translations" / "en.json",
        COMPONENT / "translations" / "de.json",
    ):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), path


async def test_manifest() -> None:
    manifest = json.loads((COMPONENT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["domain"] == "cookit_recipes"
    assert manifest["config_flow"] is True
    assert manifest["quality_scale"] == "platinum"
    assert manifest["codeowners"] == ["@TheWildBear"]
    assert manifest["version"] == "0.4.0"


async def test_quality_scale_complete() -> None:
    data = yaml.safe_load((COMPONENT / "quality_scale.yaml").read_text(encoding="utf-8"))
    rules = data["rules"]
    assert set(rules) == QUALITY_RULES
    for rule, value in rules.items():
        status = value if isinstance(value, str) else value.get("status")
        assert status in ("done", "exempt"), rule
        if status == "exempt":
            assert value.get("comment"), rule


async def test_brand_and_icon_assets() -> None:
    assert (COMPONENT / "brand" / "icon.png").is_file()
    assert (COMPONENT / "brand" / "logo.png").is_file()
    icons = json.loads((COMPONENT / "icons.json").read_text(encoding="utf-8"))
    assert "entity" in icons
    assert "services" in icons


async def test_documentation_sections() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for heading in (
        "## Installation",
        "## Configuration",
        "## Actions",
        "## Triggers",
        "## Use cases",
        "## Data updates",
        "## Automation examples",
        "## Supported devices and functions",
        "## Known limitations",
        "## Troubleshooting",
        "## Removal",
        "## Quality",
    ):
        assert heading in readme, heading
    assert (ROOT / "README.de.md").is_file()


async def test_hacs_manifest() -> None:
    hacs = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))
    assert hacs["name"] == "Cookit Recipes"
    assert hacs["render_readme"] is True
    assert "homeassistant" in hacs


async def test_services_yaml() -> None:
    services = yaml.safe_load((COMPONENT / "services.yaml").read_text(encoding="utf-8"))
    assert set(services) == {
        "import_recipe",
        "import_catalog_recipe",
        "get_recipe",
        "list_recipes",
        "set_variant",
        "get_shopping_list",
        "remove_recipe",
        "export_data",
        "import_data",
        "refresh_recipe",
        "refresh_all",
        "notify_missing_variants",
        "set_recipe_meta",
        "find_duplicates",
        "validate_links",
        "repair_links",
        "add_to_todo",
        "sync_weekplan",
        "create_backup",
        "restore_backup",
    }
    assert services["import_recipe"]["fields"]["url"]["required"] is True


async def test_blueprints_exist() -> None:
    folder = ROOT / "blueprints" / "automation" / "cookit_recipes"
    assert (folder / "detect_recipe.yaml").is_file()
    assert (folder / "weekplan_shopping_list.yaml").is_file()
    assert (folder / "monthly_missing_variants.yaml").is_file()
