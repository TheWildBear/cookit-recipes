"""Tests for the bundled automation blueprints."""

from __future__ import annotations

from pathlib import Path

import jinja2
import yaml
from homeassistant.helpers.template import Template

ROOT = Path(__file__).resolve().parent.parent
BLUEPRINTS = ROOT / "blueprints" / "automation" / "cookit_recipes"


class BlueprintLoader(yaml.SafeLoader):
    """SafeLoader that understands Home Assistant's !input tag."""


BlueprintLoader.add_constructor(
    "!input", lambda loader, node: f"!input {loader.construct_scalar(node)}"
)


def load(name: str) -> dict:
    return yaml.load((BLUEPRINTS / name).read_text(encoding="utf-8"), Loader=BlueprintLoader)


def test_blueprint_metadata() -> None:
    detect = load("detect_recipe.yaml")
    assert detect["blueprint"]["domain"] == "automation"
    assert set(detect["blueprint"]["input"]) == {
        "source_entity",
        "variant_entity",
        "appliance",
        "notify_service",
    }
    assert detect["triggers"][0]["trigger"] == "state"
    assert detect["mode"] == "queued"

    weekplan = load("weekplan_shopping_list.yaml")
    assert weekplan["blueprint"]["domain"] == "automation"
    assert set(weekplan["blueprint"]["input"]) == {
        "weekplan",
        "todo_entity",
        "notify_service",
    }
    assert weekplan["triggers"][0]["trigger"] == "state"
    assert weekplan["mode"] == "single"

    monthly = load("monthly_missing_variants.yaml")
    assert monthly["blueprint"]["domain"] == "automation"
    assert monthly["triggers"][0]["trigger"] == "time"


def test_all_templates_compile() -> None:
    environment = jinja2.Environment()
    for file in BLUEPRINTS.glob("*.yaml"):
        data = load(file.name)
        for value in _walk_strings(data):
            if "{" in value:
                environment.parse(value)


def _walk_strings(data) -> list[str]:
    if isinstance(data, str):
        return [data]
    if isinstance(data, dict):
        result: list[str] = []
        for value in data.values():
            result.extend(_walk_strings(value))
        return result
    if isinstance(data, list):
        result = []
        for value in data:
            result.extend(_walk_strings(value))
        return result
    return []


async def test_weekplan_template_renders(hass) -> None:
    data = load("weekplan_shopping_list.yaml")
    template = data["variables"]["planned"]
    hass.states.async_set("input_select.wochenplan_montag", "Suppe")
    hass.states.async_set("input_select.wochenplan_dienstag", "\u2013")
    rendered = Template(template, hass).async_render(
        variables={
            "weekplan": [
                "input_select.wochenplan_montag",
                "input_select.wochenplan_dienstag",
            ]
        }
    )
    assert "Suppe" in str(rendered)
    assert "\u2013" not in str(rendered)
