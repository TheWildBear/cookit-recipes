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
    """Options for shopping list generation."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                OPTIONS_SCHEMA, self.config_entry.options
            ),
        )
