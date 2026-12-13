"""Config flow for the Cookit Recipes integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import InvalidRecipeUrl, RecipeError, async_fetch_recipe
from .const import (
    CONF_EXCLUDE_WATER,
    CONF_INITIAL_URL,
    CONF_SHARE_URL,
    DEFAULT_EXCLUDE_WATER,
    DOMAIN,
    NAME,
)
from .coordinator import CookitRecipesCoordinator

OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Optional(CONF_EXCLUDE_WATER, default=DEFAULT_EXCLUDE_WATER): cv.boolean,
    }
)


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
    """Manage settings and import recipe links."""

    _imported_name: str | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the options menu."""
        return self.async_show_menu(step_id="init", menu_options=["settings", "add_recipe"])

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the shopping-list options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="settings",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )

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

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Finish without changing options."""
        return self.async_create_entry(data=dict(self.config_entry.options))
