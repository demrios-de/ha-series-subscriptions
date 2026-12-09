import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector

from . import generate_webhook_id, make_slug
from .const import (
    DOMAIN,
    CONF_SONARR_URL,
    CONF_SONARR_API_KEY,
    CONF_SCAN_INTERVAL,
    CONF_USERS,
    CONF_WEBHOOK_SEERR,
    CONF_WEBHOOK_SONARR,
)

def _get_notify_services(hass) -> list[str]:
    services = hass.services.async_services().get("notify", {})
    mobile = sorted([f"notify.{s}" for s in services.keys() if s.startswith("mobile_app_")])
    others = sorted([f"notify.{s}" for s in services.keys() if not s.startswith("mobile_app_") and s != "send_message"])
    return mobile + others

def _build_notify_selector(notify_options: list[str]):
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=notify_options,
            mode=selector.SelectSelectorMode.DROPDOWN,
            custom_value=True,
        )
    )

class SerienAbosConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._sonarr_url = ""
        self._sonarr_api_key = ""
        self._users = []

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = user_input[CONF_SONARR_URL].rstrip("/")
            key = user_input[CONF_SONARR_API_KEY].strip()
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        f"{url}/api/v3/system/status",
                        headers={"X-Api-Key": key},
                        timeout=10,
                    ) as resp:
                        if resp.status == 401:
                            errors["base"] = "invalid_auth"
                        elif resp.status != 200:
                            errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "cannot_connect"

            if not errors:
                self._sonarr_url = url
                self._sonarr_api_key = key
                return await self.async_step_add_user()

        schema = vol.Schema(
            {
                vol.Required(CONF_SONARR_URL, default="http://sonarr.local:8989"): str,
                vol.Required(CONF_SONARR_API_KEY): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_add_user(self, user_input=None):
        errors = {}
        notify_options = _get_notify_services(self.hass)

        if user_input is not None:
            label = user_input["label"].strip()
            user_id = make_slug(label)
            if not user_id:
                errors["label"] = "invalid_name"
            else:
                self._users = [u for u in self._users if u["id"] != user_id]
                self._users.append(
                    {
                        "id": user_id,
                        "label": label,
                        "seerr": user_input.get("seerr", label.lower()),
                        "notify": user_input.get("notify", ""),
                    }
                )
                if user_input.get("add_another"):
                    return await self.async_step_add_user()

                return self.async_create_entry(
                    title="Series Subscriptions (Sonarr & Seerr)",
                    data={
                        CONF_SONARR_URL: self._sonarr_url,
                        CONF_SONARR_API_KEY: self._sonarr_api_key,
                        CONF_WEBHOOK_SEERR: generate_webhook_id("seerr"),
                        CONF_WEBHOOK_SONARR: generate_webhook_id("sonarr"),
                    },
                    options={
                        CONF_SCAN_INTERVAL: 5,
                        CONF_USERS: self._users,
                    },
                )

        schema = vol.Schema(
            {
                vol.Required("label"): str,
                vol.Optional("seerr", default=""): str,
                vol.Optional("notify", default=notify_options[0] if notify_options else ""): _build_notify_selector(notify_options),
                vol.Optional("add_another", default=False): bool,
            }
        )
        return self.async_show_form(step_id="add_user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SerienAbosOptionsFlow()

class SerienAbosOptionsFlow(config_entries.OptionsFlow):
    def __init__(self):
        self._users = None
        self._scan_interval = None

    def _ensure_loaded(self):
        if self._users is None:
            self._users = list(self.config_entry.options.get(CONF_USERS, []))
        if self._scan_interval is None:
            self._scan_interval = self.config_entry.options.get(CONF_SCAN_INTERVAL, 5)

    async def async_step_init(self, user_input=None):
        self._ensure_loaded()
        return self.async_show_menu(
            step_id="init",
            menu_options=["add_user", "remove_user", "settings"],
        )

    async def async_step_add_user(self, user_input=None):
        self._ensure_loaded()
        notify_options = _get_notify_services(self.hass)
        if user_input is not None:
            label = user_input["label"].strip()
            user_id = make_slug(label)
            if user_id:
                self._users = [u for u in self._users if u["id"] != user_id]
                self._users.append(
                    {
                        "id": user_id,
                        "label": label,
                        "seerr": user_input.get("seerr", label.lower()),
                        "notify": user_input.get("notify", ""),
                    }
                )
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: self._scan_interval,
                    CONF_USERS: self._users,
                },
            )

        schema = vol.Schema(
            {
                vol.Required("label"): str,
                vol.Optional("seerr", default=""): str,
                vol.Optional("notify", default=notify_options[0] if notify_options else ""): _build_notify_selector(notify_options),
            }
        )
        return self.async_show_form(step_id="add_user", data_schema=schema)

    async def async_step_remove_user(self, user_input=None):
        self._ensure_loaded()
        if user_input is not None:
            to_remove = set(user_input.get("remove_ids", []))
            self._users = [u for u in self._users if u["id"] not in to_remove]
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: self._scan_interval,
                    CONF_USERS: self._users,
                },
            )

        options = {u["id"]: f"{u['label']} ({u.get('notify', 'kein Handy')})" for u in self._users}
        schema = vol.Schema(
            {
                vol.Optional("remove_ids", default=[]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[{"value": k, "label": v} for k, v in options.items()],
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(step_id="remove_user", data_schema=schema)

    async def async_step_settings(self, user_input=None):
        self._ensure_loaded()
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: user_input[CONF_SCAN_INTERVAL],
                    CONF_USERS: self._users,
                },
            )

        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=self._scan_interval): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=120)
                )
            }
        )
        return self.async_show_form(
            step_id="settings",
            data_schema=schema,
            description_placeholders={
                "seerr_webhook": f"/api/webhook/{self.config_entry.data.get(CONF_WEBHOOK_SEERR, '')}",
                "sonarr_webhook": f"/api/webhook/{self.config_entry.data.get(CONF_WEBHOOK_SONARR, '')}",
            },
        )
