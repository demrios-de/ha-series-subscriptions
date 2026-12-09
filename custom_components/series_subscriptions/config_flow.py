import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from . import generate_webhook_id, make_slug
from .seerr import fetch_users
from .const import (
    CONF_SEERR_URL,
    CONF_SEERR_API_KEY,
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

def _seerr_field(seerr_users: list[str]):
    """Dropdown mit den Seerr-Benutzern, oder ein Textfeld, falls Seerr nicht verbunden ist."""
    if not seerr_users:
        return str
    return selector.SelectSelector(
        selector.SelectSelectorConfig(
            options=seerr_users,
            multiple=True,
            custom_value=True,
            mode=selector.SelectSelectorMode.DROPDOWN,
        )
    )


def _seerr_value(raw) -> str:
    """Formularwert (Liste oder Text) als kommagetrennten Text speichern."""
    if isinstance(raw, list):
        return ", ".join(str(v).strip() for v in raw if str(v).strip())
    return str(raw or "").strip()


def _seerr_schema(url: str = "", key: str = ""):
    return vol.Schema(
        {
            vol.Optional(CONF_SEERR_URL, description={"suggested_value": url}): str,
            vol.Optional(CONF_SEERR_API_KEY, description={"suggested_value": key}): str,
        }
    )


class SerienAbosConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self._sonarr_url = ""
        self._sonarr_api_key = ""
        self._users = []
        self._seerr_url = ""
        self._seerr_api_key = ""
        self._seerr_users = []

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
                return await self.async_step_seerr()

        schema = vol.Schema(
            {
                vol.Required(CONF_SONARR_URL, default="http://sonarr.local:8989"): str,
                vol.Required(CONF_SONARR_API_KEY): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_seerr(self, user_input=None):
        errors = {}
        if user_input is not None:
            url = (user_input.get(CONF_SEERR_URL) or "").strip().rstrip("/")
            key = (user_input.get(CONF_SEERR_API_KEY) or "").strip()
            if not url and not key:
                return await self.async_step_add_user()
            if not url or not key:
                errors["base"] = "seerr_incomplete"
            else:
                names, error = await fetch_users(async_get_clientsession(self.hass), url, key)
                if error:
                    errors["base"] = error
                else:
                    self._seerr_url, self._seerr_api_key, self._seerr_users = url, key, names
                    return await self.async_step_add_user()
        return self.async_show_form(
            step_id="seerr",
            data_schema=_seerr_schema(*(
                (user_input.get(CONF_SEERR_URL, ""), user_input.get(CONF_SEERR_API_KEY, ""))
                if user_input else ("", "")
            )),
            errors=errors,
        )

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
                        "seerr": _seerr_value(user_input.get("seerr")) or label.lower(),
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
                        CONF_SEERR_URL: self._seerr_url,
                        CONF_SEERR_API_KEY: self._seerr_api_key,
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
                vol.Optional("seerr", default=[] if self._seerr_users else ""): _seerr_field(self._seerr_users),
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
            menu_options=["add_user", "remove_user", "seerr", "settings"],
        )

    async def _seerr_users(self) -> list[str]:
        url = self.config_entry.data.get(CONF_SEERR_URL, "")
        key = self.config_entry.data.get(CONF_SEERR_API_KEY, "")
        if not url or not key:
            return []
        names, _error = await fetch_users(async_get_clientsession(self.hass), url, key)
        return names

    async def async_step_seerr(self, user_input=None):
        self._ensure_loaded()
        errors = {}
        if user_input is not None:
            url = (user_input.get(CONF_SEERR_URL) or "").strip().rstrip("/")
            key = (user_input.get(CONF_SEERR_API_KEY) or "").strip()
            if bool(url) != bool(key):
                errors["base"] = "seerr_incomplete"
            else:
                if url:
                    _names, error = await fetch_users(async_get_clientsession(self.hass), url, key)
                    if error:
                        errors["base"] = error
                if not errors:
                    self.hass.config_entries.async_update_entry(
                        self.config_entry,
                        data={**self.config_entry.data, CONF_SEERR_URL: url, CONF_SEERR_API_KEY: key},
                    )
                    return self.async_create_entry(
                        title="",
                        data={CONF_SCAN_INTERVAL: self._scan_interval, CONF_USERS: self._users},
                    )
            url, key = user_input.get(CONF_SEERR_URL, ""), user_input.get(CONF_SEERR_API_KEY, "")
        else:
            url = self.config_entry.data.get(CONF_SEERR_URL, "")
            key = self.config_entry.data.get(CONF_SEERR_API_KEY, "")
        return self.async_show_form(step_id="seerr", data_schema=_seerr_schema(url, key), errors=errors)

    async def async_step_add_user(self, user_input=None):
        self._ensure_loaded()
        seerr_users = await self._seerr_users()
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
                        "seerr": _seerr_value(user_input.get("seerr")) or label.lower(),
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
                vol.Optional("seerr", default=[] if seerr_users else ""): _seerr_field(seerr_users),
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
