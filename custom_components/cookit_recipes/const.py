"""Constants for the Cookit Recipes integration."""

from __future__ import annotations

import re
from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "cookit_recipes"
NAME: Final = "Cookit Recipes"
VERSION: Final = "0.2.1"

PLATFORMS: Final = [Platform.SENSOR]

STORAGE_VERSION: Final = 1
STORAGE_KEY: Final = f"{DOMAIN}.store"

CONF_SHARE_URL: Final = "share_url"
CONF_EXCLUDE_WATER: Final = "exclude_water"
CONF_EXCLUDE_INGREDIENTS: Final = "exclude_ingredients"
CONF_INITIAL_URL: Final = "initial_url"
CONF_INITIAL_IMPORTED: Final = "initial_imported"
CONF_APPLIANCE: Final = "appliance"
CONF_CAPTURE_ENABLED: Final = "capture_enabled"
CONF_SOURCE_ENTITY: Final = "source_entity"
CONF_VARIANT_ENTITY: Final = "variant_entity"
CONF_NOTIFY_ENABLED: Final = "notify_enabled"
CONF_NOTIFY_TARGETS: Final = "notify_targets"
CONF_NOTIFY_ON_IMPORT: Final = "notify_on_import"
CONF_NOTIFY_ON_UNKNOWN: Final = "notify_on_unknown"

DEFAULT_EXCLUDE_WATER: Final = True
DEFAULT_EXCLUDE_INGREDIENTS: Final = ()
DEFAULT_APPLIANCE: Final = "cookit"
DEFAULT_CAPTURE_ENABLED: Final = False
DEFAULT_NOTIFY_ENABLED: Final = False
DEFAULT_NOTIFY_ON_IMPORT: Final = True
DEFAULT_NOTIFY_ON_UNKNOWN: Final = True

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
SERVICE_REFRESH_RECIPE: Final = "refresh_recipe"
SERVICE_REFRESH_ALL: Final = "refresh_all"
SERVICE_NOTIFY_MISSING_VARIANTS: Final = "notify_missing_variants"

MISSING_VARIANT_LIMIT: Final = 10

EVENT_RECIPE_IMPORTED: Final = f"{DOMAIN}_recipe_imported"
EVENT_RECIPE_DETECTED: Final = f"{DOMAIN}_recipe_detected"

ISSUE_INITIAL_IMPORT: Final = "initial_import_failed"
