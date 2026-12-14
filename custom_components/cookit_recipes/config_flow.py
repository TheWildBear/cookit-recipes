"""Config flow for the Cookit Recipes integration."""

from __future__ import annotations

import json
import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import InvalidRecipeUrl, RecipeError, async_fetch_recipe
from .backup import async_create_backup, async_list_backups, async_restore_backup
from .const import (
    CATEGORIES,
    CONF_APPLIANCE,
    CONF_CAPTURE_DELAY,
    CONF_CAPTURE_ENABLED,
    CONF_EXCLUDE_GARNISHES,
    CONF_EXCLUDE_INGREDIENTS,
    CONF_EXCLUDE_WATER,
    CONF_INITIAL_URL,
    CONF_NOTIFY_ENABLED,
    CONF_NOTIFY_ON_IMPORT,
    CONF_NOTIFY_ON_UNKNOWN,
    CONF_NOTIFY_TARGETS,
    CONF_REMINDER_BATCH,
    CONF_SHARE_URL,
    CONF_SOURCE_ENTITY,
    CONF_TODO_ENTITY,
    CONF_VARIANT_ENTITY,
    CONF_WEEKPLAN_SELECTS,
    DEFAULT_APPLIANCE,
    DEFAULT_CAPTURE_DELAY,
    DEFAULT_CAPTURE_ENABLED,
    DEFAULT_EXCLUDE_GARNISHES,
    DEFAULT_EXCLUDE_WATER,
    DEFAULT_NOTIFY_ENABLED,
    DEFAULT_NOTIFY_ON_IMPORT,
    DEFAULT_NOTIFY_ON_UNKNOWN,
    DEFAULT_REMINDER_BATCH,
    DEFAULT_WEEKPLAN_SELECTS,
    DOMAIN,
    NAME,
    REMINDER_BATCH_OPTIONS,
)
from .coordinator import CookitRecipesCoordinator
from .models import RecipeRecord
from .services import async_notify_missing_variants_batch, async_sync_weekplan

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_EXCLUDE_WATER, default=DEFAULT_EXCLUDE_WATER): cv.boolean,
    }
)


def _split_terms(value: Any) -> list[str]:
    if not isinstance(value, str):
        return []
    return [part.strip() for part in re.split(r"[,;\n]+", value) if part.strip()]


class CookitRecipesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up the recipe library."""

    VERSION = 1
    MINOR_VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Create the single config entry, optionally importing one link."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            share_url = str(user_input.get(CONF_SHARE_URL, "")).strip()
            if share_url:
                try:
                    await async_fetch_recipe(async_get_clientsession(self.hass), share_url)
                except InvalidRecipeUrl:
                    errors["base"] = "invalid_url"
                except RecipeError:
                    errors["base"] = "cannot_connect"
                else:
                    return self._create_entry(share_url)
            else:
                return self._create_entry(None)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_SHARE_URL, default=""): cv.string,
                }
            ),
            errors=errors,
        )

    def _create_entry(self, share_url: str | None) -> ConfigFlowResult:
        data = {CONF_INITIAL_URL: share_url} if share_url else {}
        return self.async_create_entry(
            title=NAME,
            data=data,
            options={CONF_EXCLUDE_WATER: DEFAULT_EXCLUDE_WATER},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the integration options without removing the entry."""
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(entry, options=user_input)
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, entry.options),
        )

    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow."""
        return CookitRecipesOptionsFlow()


class CookitRecipesOptionsFlow(OptionsFlow):
    """Manage settings, imports, removals and maintenance."""

    _imported_name: str | None = None
    _batch_created: int = 0
    _batch_updated: int = 0
    _batch_errors: list[str] | None = None
    _remove_name: str | None = None
    _manage_name: str | None = None
    _manage_query: str = ""

    def __init__(self) -> None:
        super().__init__()
        self._missing_result: dict[str, Any] | None = None
        self._manage_matches: list[str] = []
        self._backup_result: dict[str, Any] | None = None
        self._restore_result: dict[str, Any] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options menu."""
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "settings",
                "add_recipe",
                "add_recipes",
                "remove_recipe",
                "missing_variants",
                "manage_recipes",
                "backup",
            ],
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change integration settings."""
        schema = self._settings_schema()
        errors: dict[str, str] = {}
        if user_input is not None:
            options = dict(self.config_entry.options)
            options.update(user_input)
            options[CONF_EXCLUDE_INGREDIENTS] = _split_terms(
                user_input.get(CONF_EXCLUDE_INGREDIENTS, "")
            )
            options[CONF_EXCLUDE_WATER] = bool(
                user_input.get(CONF_EXCLUDE_WATER, DEFAULT_EXCLUDE_WATER)
            )
            options[CONF_CAPTURE_ENABLED] = bool(
                user_input.get(CONF_CAPTURE_ENABLED, DEFAULT_CAPTURE_ENABLED)
            )
            options[CONF_NOTIFY_ENABLED] = bool(
                user_input.get(CONF_NOTIFY_ENABLED, DEFAULT_NOTIFY_ENABLED)
            )
            options[CONF_NOTIFY_ON_IMPORT] = bool(
                user_input.get(CONF_NOTIFY_ON_IMPORT, DEFAULT_NOTIFY_ON_IMPORT)
            )
            options[CONF_NOTIFY_ON_UNKNOWN] = bool(
                user_input.get(CONF_NOTIFY_ON_UNKNOWN, DEFAULT_NOTIFY_ON_UNKNOWN)
            )
            options[CONF_APPLIANCE] = (
                str(user_input.get(CONF_APPLIANCE, "")).strip() or DEFAULT_APPLIANCE
            )
            delay = int(user_input.get(CONF_CAPTURE_DELAY, DEFAULT_CAPTURE_DELAY))
            options[CONF_CAPTURE_DELAY] = max(3, min(60, delay))
            options[CONF_EXCLUDE_GARNISHES] = bool(
                user_input.get(CONF_EXCLUDE_GARNISHES, DEFAULT_EXCLUDE_GARNISHES)
            )
            todo = user_input.get(CONF_TODO_ENTITY)
            options[CONF_TODO_ENTITY] = str(todo) if todo else ""
            batch = int(user_input.get(CONF_REMINDER_BATCH, DEFAULT_REMINDER_BATCH))
            options[CONF_REMINDER_BATCH] = (
                batch if batch in REMINDER_BATCH_OPTIONS else DEFAULT_REMINDER_BATCH
            )
            selects = user_input.get(CONF_WEEKPLAN_SELECTS) or []
            options[CONF_WEEKPLAN_SELECTS] = [
                str(select) for select in selects if isinstance(select, str)
            ] or list(DEFAULT_WEEKPLAN_SELECTS)
            if options[CONF_CAPTURE_ENABLED] and not (
                options.get(CONF_SOURCE_ENTITY) and options.get(CONF_VARIANT_ENTITY)
            ):
                errors["base"] = "capture_entities_required"
            if options[CONF_NOTIFY_ENABLED] and not options.get(CONF_NOTIFY_TARGETS):
                errors["base"] = "notify_targets_required"
            if not errors:
                return self.async_create_entry(data=options)
            return self.async_show_form(
                step_id="settings",
                data_schema=self.add_suggested_values_to_schema(schema, options),
                errors=errors,
            )
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                schema, self._settings_suggested()
            ),
        )

    def _settings_schema(self) -> vol.Schema:
        notify_options = self._notify_targets()
        return vol.Schema(
            {
                vol.Optional(
                    CONF_EXCLUDE_WATER, default=DEFAULT_EXCLUDE_WATER
                ): cv.boolean,
                vol.Optional(
                    CONF_EXCLUDE_INGREDIENTS, default=""
                ): selector.TextSelector(selector.TextSelectorConfig(multiline=True)),
                vol.Optional(
                    CONF_CAPTURE_ENABLED, default=DEFAULT_CAPTURE_ENABLED
                ): cv.boolean,
                vol.Optional(CONF_SOURCE_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_VARIANT_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_APPLIANCE, default=DEFAULT_APPLIANCE): cv.string,
                vol.Optional(
                    CONF_NOTIFY_ENABLED, default=DEFAULT_NOTIFY_ENABLED
                ): cv.boolean,
                vol.Optional(CONF_NOTIFY_TARGETS): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=notify_options,
                        multiple=True,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    CONF_NOTIFY_ON_IMPORT, default=DEFAULT_NOTIFY_ON_IMPORT
                ): cv.boolean,
                vol.Optional(
                    CONF_NOTIFY_ON_UNKNOWN, default=DEFAULT_NOTIFY_ON_UNKNOWN
                ): cv.boolean,
                vol.Optional(
                    CONF_CAPTURE_DELAY, default=DEFAULT_CAPTURE_DELAY
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=3,
                        max=60,
                        step=1,
                        mode=selector.NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(
                    CONF_EXCLUDE_GARNISHES, default=DEFAULT_EXCLUDE_GARNISHES
                ): cv.boolean,
                vol.Optional(CONF_TODO_ENTITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="todo")
                ),
                vol.Optional(
                    CONF_REMINDER_BATCH, default=str(DEFAULT_REMINDER_BATCH)
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[str(value) for value in REMINDER_BATCH_OPTIONS],
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(CONF_WEEKPLAN_SELECTS): selector.EntitySelector(
                    selector.EntitySelectorConfig(
                        domain="input_select", multiple=True, reorder=False
                    )
                ),
            }
        )

    def _settings_suggested(self) -> dict[str, Any]:
        options = self.config_entry.options
        terms = options.get(CONF_EXCLUDE_INGREDIENTS) or []
        return {
            CONF_EXCLUDE_WATER: options.get(CONF_EXCLUDE_WATER, DEFAULT_EXCLUDE_WATER),
            CONF_EXCLUDE_INGREDIENTS: ", ".join(str(term) for term in terms),
            CONF_CAPTURE_ENABLED: options.get(CONF_CAPTURE_ENABLED, DEFAULT_CAPTURE_ENABLED),
            CONF_SOURCE_ENTITY: options.get(CONF_SOURCE_ENTITY),
            CONF_VARIANT_ENTITY: options.get(CONF_VARIANT_ENTITY),
            CONF_APPLIANCE: options.get(CONF_APPLIANCE, DEFAULT_APPLIANCE),
            CONF_NOTIFY_ENABLED: options.get(CONF_NOTIFY_ENABLED, DEFAULT_NOTIFY_ENABLED),
            CONF_NOTIFY_TARGETS: options.get(CONF_NOTIFY_TARGETS) or [],
            CONF_NOTIFY_ON_IMPORT: options.get(CONF_NOTIFY_ON_IMPORT, DEFAULT_NOTIFY_ON_IMPORT),
            CONF_NOTIFY_ON_UNKNOWN: options.get(
                CONF_NOTIFY_ON_UNKNOWN, DEFAULT_NOTIFY_ON_UNKNOWN
            ),
            CONF_CAPTURE_DELAY: options.get(
                CONF_CAPTURE_DELAY, DEFAULT_CAPTURE_DELAY
            ),
            CONF_EXCLUDE_GARNISHES: options.get(
                CONF_EXCLUDE_GARNISHES, DEFAULT_EXCLUDE_GARNISHES
            ),
            CONF_TODO_ENTITY: options.get(CONF_TODO_ENTITY) or None,
            CONF_REMINDER_BATCH: str(
                options.get(CONF_REMINDER_BATCH, DEFAULT_REMINDER_BATCH)
            ),
            CONF_WEEKPLAN_SELECTS: options.get(
                CONF_WEEKPLAN_SELECTS, list(DEFAULT_WEEKPLAN_SELECTS)
            ),
        }

    def _notify_targets(self) -> list[str]:
        services = self.hass.services.async_services().get("notify", {})
        targets = {
            f"notify.{name}" for name in services if name != "send_message"
        }
        configured = self.config_entry.options.get(CONF_NOTIFY_TARGETS) or []
        targets.update(str(target) for target in configured if isinstance(target, str))
        return sorted(targets)

    async def async_step_add_recipe(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Import one recipe link and offer another one."""
        errors: dict[str, str] = {}
        if user_input is not None:
            url = str(user_input.get(CONF_SHARE_URL, "")).strip()
            try:
                record = await async_fetch_recipe(async_get_clientsession(self.hass), url)
            except InvalidRecipeUrl:
                errors["base"] = "invalid_url"
            except RecipeError:
                errors["base"] = "cannot_connect"
            else:
                coordinator = getattr(self.config_entry, "runtime_data", None)
                if not isinstance(coordinator, CookitRecipesCoordinator):
                    errors["base"] = "not_loaded"
                else:
                    await coordinator.async_import_recipe(record)
                    self._imported_name = record.name
                    return await self.async_step_add_recipe_done()

        return self.async_show_form(
            step_id="add_recipe",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SHARE_URL): cv.string,
                }
            ),
            errors=errors,
        )

    async def async_step_add_recipe_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer another link or finish."""
        return self.async_show_menu(
            step_id="add_recipe_done",
            menu_options=["add_recipe", "finish"],
            description_placeholders={"name": self._imported_name or ""},
        )

    async def async_step_add_recipes(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Import several links at once."""
        errors: dict[str, str] = {}
        if user_input is not None:
            urls = [
                line.strip()
                for line in str(user_input.get("links", "")).splitlines()
                if line.strip()
            ]
            if not urls:
                errors["base"] = "no_links"
            else:
                coordinator = getattr(self.config_entry, "runtime_data", None)
                if not isinstance(coordinator, CookitRecipesCoordinator):
                    errors["base"] = "not_loaded"
                else:
                    self._batch_created = 0
                    self._batch_updated = 0
                    self._batch_errors = []
                    for url in urls:
                        try:
                            record = await async_fetch_recipe(
                                async_get_clientsession(self.hass), url
                            )
                        except (InvalidRecipeUrl, RecipeError):
                            self._batch_errors.append(url)
                            continue
                        created, updated = await coordinator.async_import_recipe(record)
                        self._batch_created += int(created)
                        self._batch_updated += int(updated)
                    return await self.async_step_batch_done()

        return self.async_show_form(
            step_id="add_recipes",
            data_schema=vol.Schema(
                {
                    vol.Required("links"): selector.TextSelector(
                        selector.TextSelectorConfig(multiline=True)
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_batch_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the batch result and offer another batch or finish."""
        return self.async_show_menu(
            step_id="batch_done",
            menu_options=["add_recipes", "finish"],
            description_placeholders={
                "created": str(self._batch_created),
                "updated": str(self._batch_updated),
                "errors": str(len(self._batch_errors or [])),
                "error_list": "\n".join(self._batch_errors or []) or "\u2013",
            },
        )

    async def async_step_remove_recipe(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Choose a recipe to remove."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return self.async_abort(reason="not_loaded")
        names = sorted(record.name for record in coordinator.store.recipes.values())
        if not names:
            return self.async_abort(reason="no_recipes")
        errors: dict[str, str] = {}
        if user_input is not None:
            name = str(user_input.get("name", "")).strip()
            record = coordinator.store.resolve(name=name)
            if record is None:
                errors["base"] = "unknown_recipe"
            else:
                self._remove_name = record.name
                return await self.async_step_remove_recipe_confirm()
        return self.async_show_form(
            step_id="remove_recipe",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=names,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                }
            ),
            errors=errors,
            description_placeholders={"count": str(len(names))},
        )

    async def async_step_remove_recipe_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation."""
        name = self._remove_name or ""
        if user_input is not None:
            if not user_input.get("confirm"):
                return self.async_show_form(
                    step_id="remove_recipe_confirm",
                    data_schema=vol.Schema({vol.Required("confirm", default=False): cv.boolean}),
                    errors={"base": "not_confirmed"},
                    description_placeholders={"name": name},
                )
            coordinator = getattr(self.config_entry, "runtime_data", None)
            if not isinstance(coordinator, CookitRecipesCoordinator):
                return self.async_abort(reason="not_loaded")
            record = coordinator.store.resolve(name=name)
            if record is None:
                return self.async_abort(reason="unknown_recipe")
            await coordinator.async_remove_recipe(record.source_id)
            return await self.async_step_remove_done()
        return self.async_show_form(
            step_id="remove_recipe_confirm",
            data_schema=vol.Schema({vol.Required("confirm", default=False): cv.boolean}),
            description_placeholders={"name": name},
        )

    async def async_step_remove_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Offer another removal or finish."""
        return self.async_show_menu(
            step_id="remove_done",
            menu_options=["remove_recipe", "finish"],
            description_placeholders={"name": self._remove_name or ""},
        )

    async def async_step_missing_variants(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Send reminders for recipes without a variant."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return self.async_abort(reason="not_loaded")
        appliance = str(
            self.config_entry.options.get(CONF_APPLIANCE, DEFAULT_APPLIANCE)
        )
        missing = [
            record
            for record in coordinator.store.recipes.values()
            if not record.variants.get(appliance)
        ]
        if not missing:
            return self.async_abort(reason="no_missing_variants")
        if user_input is not None:
            if not user_input.get("confirm"):
                return self.async_show_form(
                    step_id="missing_variants",
                    data_schema=vol.Schema(
                        {vol.Required("confirm", default=False): cv.boolean}
                    ),
                    errors={"base": "not_confirmed"},
                    description_placeholders={
                        "count": str(len(missing)),
                        "limit": str(min(len(missing), 10)),
                    },
                )
            self._missing_result = await async_notify_missing_variants_batch(
                self.hass, self.config_entry, coordinator
            )
            return await self.async_step_missing_done()
        return self.async_show_form(
            step_id="missing_variants",
            data_schema=vol.Schema(
                {vol.Required("confirm", default=False): cv.boolean}
            ),
            description_placeholders={
                "count": str(len(missing)),
                "limit": str(min(len(missing), 10)),
            },
        )

    async def async_step_missing_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the reminder result and offer another run."""
        result = self._missing_result or {}
        return self.async_show_menu(
            step_id="missing_done",
            menu_options=["missing_variants", "finish"],
            description_placeholders={
                "sent": str(result.get("sent", 0)),
                "missing": str(result.get("missing_total", 0)),
                "mode": "persistent" if result.get("persistent") else "push",
            },
        )

    async def async_step_manage_recipes(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Search and select a recipe to manage."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return self.async_abort(reason="not_loaded")
        errors: dict[str, str] = {}
        if user_input is not None:
            self._manage_query = str(user_input.get("query", "")).strip()
            query = self._manage_query.casefold()
            names = sorted(
                (
                    record.name
                    for record in coordinator.store.recipes.values()
                    if not query
                    or query in record.name.casefold()
                    or query in record.source_id.casefold()
                ),
                key=str.casefold,
            )
            if not names:
                errors["base"] = "no_matches"
            else:
                self._manage_matches = names[:20]
                return self.async_show_form(
                    step_id="manage_results",
                    data_schema=vol.Schema(
                        {
                            vol.Required("name"): selector.SelectSelector(
                                selector.SelectSelectorConfig(
                                    options=self._manage_matches,
                                    mode=selector.SelectSelectorMode.DROPDOWN,
                                )
                            )
                        }
                    ),
                )
        return self.async_show_form(
            step_id="manage_recipes",
            data_schema=vol.Schema(
                {vol.Optional("query", default=self._manage_query): cv.string}
            ),
            errors=errors,
        )

    async def async_step_manage_results(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Open the selected recipe."""
        if user_input is not None:
            self._manage_name = str(user_input.get("name", "")).strip()
            return await self.async_step_manage_detail()
        return self.async_show_form(
            step_id="manage_results",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=self._manage_matches,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    def _manage_record(
        self,
    ) -> tuple[CookitRecipesCoordinator | None, RecipeRecord | None]:
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return None, None
        return coordinator, coordinator.store.resolve(name=self._manage_name or "")

    async def async_step_manage_detail(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show actions and metadata for one recipe."""
        coordinator, record = self._manage_record()
        if coordinator is None:
            return self.async_abort(reason="not_loaded")
        if record is None:
            return self.async_abort(reason="unknown_recipe")
        variants = ", ".join(record.variants) or "keine"
        return self.async_show_menu(
            step_id="manage_detail",
            menu_options=[
                "manage_app",
                "manage_refresh",
                "manage_meta",
                "manage_remove",
                "manage_back",
                "finish",
            ],
            description_placeholders={
                "name": record.name,
                "category": record.category or "keine",
                "tags": ", ".join(record.tags) or "keine",
                "variants": variants,
                "cooked": str(record.cook_count),
            },
        )

    async def async_step_manage_app(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create a persistent notification with the app link."""
        _coordinator, record = self._manage_record()
        if record is None:
            return self.async_abort(reason="unknown_recipe")
        await self.hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "notification_id": "cookit_recipe_app",
                "title": record.name,
                "message": f"[Rezept in der Home-Connect-App öffnen]({record.app_link})",
            },
            blocking=False,
        )
        return await self.async_step_manage_detail()

    async def async_step_manage_refresh(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Refresh the selected recipe from its share page."""
        coordinator, record = self._manage_record()
        if coordinator is None or record is None:
            return self.async_abort(reason="not_loaded")
        if record.share_url:
            try:
                fresh = await async_fetch_recipe(
                    async_get_clientsession(self.hass), record.share_url
                )
            except RecipeError:
                await self.hass.services.async_call(
                    "persistent_notification",
                    "create",
                    {
                        "notification_id": "cookit_recipe_refresh",
                        "title": "Rezept konnte nicht aktualisiert werden",
                        "message": record.name,
                    },
                    blocking=False,
                )
            else:
                await coordinator.async_import_recipe(fresh)
        return await self.async_step_manage_detail()

    async def async_step_manage_meta(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit favorite, category and tags."""
        coordinator, record = self._manage_record()
        if coordinator is None or record is None:
            return self.async_abort(reason="unknown_recipe")
        if user_input is not None:
            coordinator.store.set_metadata(
                record.source_id,
                favorite=bool(user_input.get("favorite", False)),
                category=str(user_input.get("category", "")),
                tags=_split_terms(user_input.get("tags", "")),
            )
            await coordinator.async_save()
            return await self.async_step_manage_detail()
        return self.async_show_form(
            step_id="manage_meta",
            data_schema=vol.Schema(
                {
                    vol.Optional("favorite", default=record.favorite): cv.boolean,
                    vol.Optional(
                        "category", default=record.category
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=["", *CATEGORIES],
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional("tags", default=", ".join(record.tags)): cv.string,
                }
            ),
        )

    async def async_step_manage_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Remove the managed recipe with confirmation."""
        _coordinator, record = self._manage_record()
        if record is None:
            return self.async_abort(reason="unknown_recipe")
        self._remove_name = record.name
        return await self.async_step_remove_recipe_confirm()

    async def async_step_manage_back(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Return to the recipe search."""
        return await self.async_step_manage_recipes()

    async def async_step_backup(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Backup menu."""
        return self.async_show_menu(
            step_id="backup",
            menu_options=["backup_create", "backup_restore", "finish"],
        )

    async def async_step_backup_create(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Create a backup."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return self.async_abort(reason="not_loaded")
        self._backup_result = await async_create_backup(self.hass, coordinator)
        return await self.async_step_backup_done()

    async def async_step_backup_done(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the backup result."""
        result = self._backup_result or {}
        return self.async_show_menu(
            step_id="backup_done",
            menu_options=["backup", "finish"],
            description_placeholders={
                "path": str(result.get("path", "")),
                "url": str(result.get("url", "")),
            },
        )

    async def async_step_backup_restore(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Select and restore a backup."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        if not isinstance(coordinator, CookitRecipesCoordinator):
            return self.async_abort(reason="not_loaded")
        files = await async_list_backups(self.hass)
        if not files:
            return self.async_abort(reason="no_backups")
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._restore_result = await async_restore_backup(
                    self.hass,
                    coordinator,
                    str(user_input.get("file", "")),
                    replace=bool(user_input.get("replace", False)),
                )
            except (OSError, TypeError, ValueError, json.JSONDecodeError):
                errors["base"] = "invalid_backup"
            else:
                await async_sync_weekplan(
                    self.hass,
                    coordinator,
                    list(self.config_entry.options.get(CONF_WEEKPLAN_SELECTS) or []),
                )
                return await self.async_step_backup_restored()
        return self.async_show_form(
            step_id="backup_restore",
            data_schema=vol.Schema(
                {
                    vol.Required("file"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=files,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional("replace", default=False): cv.boolean,
                }
            ),
            errors=errors,
        )

    async def async_step_backup_restored(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show restore result."""
        result = self._restore_result or {}
        return self.async_show_menu(
            step_id="backup_restored",
            menu_options=["backup", "finish"],
            description_placeholders={
                "created": str(result.get("created", 0)),
                "updated": str(result.get("updated", 0)),
                "replace": "ja" if result.get("replace") else "nein",
            },
        )

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Finish without changing options."""
        return self.async_create_entry(data=dict(self.config_entry.options))
