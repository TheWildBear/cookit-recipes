"""Constants for the Cookit Recipes integration."""

from __future__ import annotations

import re
from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "cookit_recipes"
NAME: Final = "Cookit Recipes"
VERSION: Final = "0.1.0"

PLATFORMS: Final = [Platform.SENSOR]

STORAGE_VERSION: Final = 1
STORAGE_KEY: Final = f"{DOMAIN}.store"

CONF_SHARE_URL: Final = "share_url"
CONF_EXCLUDE_WATER: Final = "exclude_water"
CONF_INITIAL_URL: Final = "initial_url"
CONF_INITIAL_IMPORTED: Final = "initial_imported"
CONF_APPLIANCE: Final = "appliance"

DEFAULT_EXCLUDE_WATER: Final = True
DEFAULT_APPLIANCE: Final = "cookit"

SHARE_HOST: Final = "home-connect.recipes"
SHARE_CODE_PATTERN: Final = re.compile(r"[a-z0-9]{6,12}")
SOURCE_ID_PATTERN: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
)
WATER_PATTERN: Final = re.compile(r"^[\d.,\s]*(ml|g|l)?\s*wasser\b", re.IGNORECASE)

REQUEST_TIMEOUT: Final = 20
MAX_RESPONSE_BYTES: Final = 1_000_000

SERVICE_IMPORT_RECIPE: Final = "import_recipe"
SERVICE_GET_RECIPE: Final = "get_recipe"
SERVICE_LIST_RECIPES: Final = "list_recipes"
SERVICE_SET_VARIANT: Final = "set_variant"
SERVICE_GET_SHOPPING_LIST: Final = "get_shopping_list"
SERVICE_REMOVE_RECIPE: Final = "remove_recipe"
SERVICE_EXPORT_DATA: Final = "export_data"
SERVICE_IMPORT_DATA: Final = "import_data"

EVENT_RECIPE_IMPORTED: Final = f"{DOMAIN}_recipe_imported"
EVENT_RECIPE_DETECTED: Final = f"{DOMAIN}_recipe_detected"

ISSUE_INITIAL_IMPORT: Final = "initial_import_failed"
