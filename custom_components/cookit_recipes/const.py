"""Constants for the Cookit Recipes integration."""

from __future__ import annotations

import re
from typing import Final

from homeassistant.const import Platform

DOMAIN: Final = "cookit_recipes"
NAME: Final = "Cookit Recipes"
VERSION: Final = "0.4.0"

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
CONF_CAPTURE_DELAY: Final = "capture_delay"
CONF_EXCLUDE_GARNISHES: Final = "exclude_garnishes"
CONF_TODO_ENTITY: Final = "todo_entity"
CONF_REMINDER_BATCH: Final = "reminder_batch"
CONF_WEEKPLAN_SELECTS: Final = "weekplan_selects"

DEFAULT_EXCLUDE_WATER: Final = True
DEFAULT_EXCLUDE_INGREDIENTS: Final = ()
DEFAULT_APPLIANCE: Final = "cookit"
DEFAULT_CAPTURE_ENABLED: Final = False
DEFAULT_NOTIFY_ENABLED: Final = False
DEFAULT_NOTIFY_ON_IMPORT: Final = True
DEFAULT_NOTIFY_ON_UNKNOWN: Final = True
DEFAULT_CAPTURE_DELAY: Final = 5
DEFAULT_EXCLUDE_GARNISHES: Final = False
DEFAULT_REMINDER_BATCH: Final = 10
DEFAULT_WEEKPLAN_SELECTS: Final = ()
CAPTURE_COOLDOWN_HOURS: Final = 24
REMINDER_BATCH_OPTIONS: Final = (5, 10, 20)
CATEGORIES: Final = (
    "Suppe",
    "Hauptgericht",
    "Beilage",
    "Backen",
    "Dessert",
    "Frühstück",
    "Sonstiges",
)

SHARE_HOST: Final = "home-connect.recipes"
SHARE_CODE_PATTERN: Final = re.compile(r"[a-z0-9]{6,12}")
SOURCE_ID_PATTERN: Final = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
)
WATER_PATTERN: Final = re.compile(r"^[\d.,\s]*(ml|g|l)?\s*wasser\b", re.IGNORECASE)
GARNISH_PATTERN: Final = re.compile(
    r"(zum garnieren|zum servieren|garnish|dekoration|deko|topping)",
    re.IGNORECASE,
)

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
SERVICE_SET_RECIPE_META: Final = "set_recipe_meta"
SERVICE_FIND_DUPLICATES: Final = "find_duplicates"
SERVICE_VALIDATE_LINKS: Final = "validate_links"
SERVICE_REPAIR_LINKS: Final = "repair_links"
SERVICE_ADD_TO_TODO: Final = "add_to_todo"
SERVICE_SYNC_WEEKPLAN: Final = "sync_weekplan"
SERVICE_CREATE_BACKUP: Final = "create_backup"
SERVICE_RESTORE_BACKUP: Final = "restore_backup"
SERVICE_IMPORT_CATALOG_RECIPE: Final = "import_catalog_recipe"

MISSING_VARIANT_LIMIT: Final = 10

EVENT_RECIPE_IMPORTED: Final = f"{DOMAIN}_recipe_imported"
EVENT_RECIPE_DETECTED: Final = f"{DOMAIN}_recipe_detected"

ISSUE_INITIAL_IMPORT: Final = "initial_import_failed"

# Public recipe catalog used by the official Home Connect app (read-only).
CATALOG_BASE_URL: Final = "https://eu.services.home-connect.com"
CATALOG_WEBAPP_URL: Final = f"{CATALOG_BASE_URL}/discover-webapp"
CATALOG_MEDIA_TYPE: Final = "application/vnd.bsh.hca.v1+json"
CATALOG_LANGUAGE: Final = "de-DE"
# Anonymous client id of the official app used for public catalog browsing.
CATALOG_CLIENT_ID: Final = (
    "9B75AC9EC512F36C84256AC47D813E2C1DD0D6520DF774B020E1E6E2EB29B1F3"
)
