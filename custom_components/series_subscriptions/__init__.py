import asyncio
import logging
import os
import re
import secrets
from datetime import timedelta
import aiohttp

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.webhook import async_register, async_unregister
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    CONF_SONARR_URL,
    CONF_SONARR_API_KEY,
    CONF_SCAN_INTERVAL,
    CONF_USERS,
    CONF_WEBHOOK_SEERR,
    CONF_WEBHOOK_SONARR,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["switch"]
CARD_BASE_URL = "/series_subscriptions_static/series-subscriptions-card.js"
CARD_URL = f"{CARD_BASE_URL}?v=1.1.1"

def generate_webhook_id(kind: str) -> str:
    return f"series_subscriptions_{kind}_{secrets.token_hex(16)}"

def notification_texts(hass: HomeAssistant) -> tuple[str, str, str]:
    """Titel-Präfix, Standardtext und Fallback-Titel in der Sprache von Home Assistant."""
    if str(hass.config.language).startswith("de"):
        return "Neue Folge", "Jetzt verfügbar!", "Neue Folge"
    return "New episode", "Available now!", "New episode"

def make_slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")

async def _ensure_lovelace_resource(hass: HomeAssistant) -> None:
    try:
        lovelace = hass.data.get("lovelace")
        resources = getattr(lovelace, "resources", None) if lovelace else None
        if resources is None:
            return
        if not resources.loaded:
            await resources.async_load()
        existing = [
            item for item in resources.async_items()
            if item.get("url", "").startswith(CARD_BASE_URL)
        ]
        if not existing:
            await resources.async_create_item({"res_type": "module", "url": CARD_URL})
        elif existing[0].get("url") != CARD_URL:
            await resources.async_update_item(
                existing[0]["id"], {"res_type": "module", "url": CARD_URL}
            )
    except Exception as err:
        _LOGGER.debug("Lovelace-Ressource konnte nicht automatisch angelegt werden: %s", err)

async def _register_frontend_card(hass: HomeAssistant) -> None:
    if not hass.data.get(f"{DOMAIN}_static_registered"):
        www_dir = os.path.join(os.path.dirname(__file__), "www")
        if not os.path.isdir(www_dir):
            _LOGGER.warning("Kartenordner fehlt: %s", www_dir)
            return
        await hass.http.async_register_static_paths(
            [StaticPathConfig("/series_subscriptions_static", www_dir, cache_headers=False)]
        )
        add_extra_js_url(hass, CARD_URL)
        hass.data[f"{DOMAIN}_static_registered"] = True

    async_at_started(hass, _ensure_lovelace_resource)

async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await _register_frontend_card(hass)

    # Jede Installation bekommt ihre eigenen, zufälligen Webhook-IDs.
    # Bestehende Einträge ohne IDs werden hier nachgerüstet.
    if not (entry.data.get(CONF_WEBHOOK_SEERR) and entry.data.get(CONF_WEBHOOK_SONARR)):
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF_WEBHOOK_SEERR: entry.data.get(CONF_WEBHOOK_SEERR) or generate_webhook_id("seerr"),
                CONF_WEBHOOK_SONARR: entry.data.get(CONF_WEBHOOK_SONARR) or generate_webhook_id("sonarr"),
            },
        )
    seerr_hook = entry.data[CONF_WEBHOOK_SEERR]
    sonarr_hook = entry.data[CONF_WEBHOOK_SONARR]

    sonarr_base = entry.data[CONF_SONARR_URL].rstrip("/")
    api_url = f"{sonarr_base}/api/v3/series"
    api_key = entry.data[CONF_SONARR_API_KEY]
    scan_minutes = entry.options.get(CONF_SCAN_INTERVAL, 5)
    users = entry.options.get(CONF_USERS, [])

    entry_store = {
        "known_keys": set(),
        "add_entities": None,
        "users": users,
    }
    hass.data[DOMAIN][entry.entry_id] = entry_store

    async def async_update_data():
        headers = {"X-Api-Key": api_key}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(api_url, headers=headers, timeout=15) as resp:
                    resp.raise_for_status()
                    series_list = await resp.json()
        except Exception as err:
            raise UpdateFailed(f"Fehler beim Abrufen von Sonarr: {err}") from err

        parsed = {}
        for s in series_list:
            raw_slug = s.get("titleSlug") or s.get("title") or ""
            if not raw_slug:
                continue
            slug = make_slug(raw_slug)
            poster = ""
            for img in s.get("images", []):
                if img.get("coverType") == "poster" and img.get("remoteUrl"):
                    poster = img["remoteUrl"]
                    break
            parsed[slug] = {
                "slug": slug,
                "title": s.get("title", raw_slug),
                "tvdb_id": int(s.get("tvdbId") or 0),
                "poster": poster,
            }

        add_fn = entry_store.get("add_entities")
        if add_fn:
            from .switch import SerienAboSwitch
            new_entities = []
            for slug, info in parsed.items():
                for u in entry_store["users"]:
                    key = f"abo_{u['id']}_{slug}"
                    if key not in entry_store["known_keys"]:
                        entry_store["known_keys"].add(key)
                        new_entities.append(SerienAboSwitch(coordinator, u, info))
            if new_entities:
                add_fn(new_entities, True)

        return parsed

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name=f"{DOMAIN}_{entry.entry_id}",
        update_method=async_update_data,
        update_interval=timedelta(minutes=scan_minutes),
    )
    entry_store["coordinator"] = coordinator
    await coordinator.async_config_entry_first_refresh()

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def handle_seerr_webhook(hass: HomeAssistant, webhook_id: str, request):
        try:
            data = await request.json()
        except Exception:
            return
        media = data.get("media") or {}
        if media.get("media_type") != "tv":
            return

        req_info = data.get("request") or {}
        req_user = str(
            req_info.get("requestedBy_username")
            or req_info.get("requestedBy_email")
            or data.get("username")
            or ""
        ).lower().strip()

        tvdb_id = int(media.get("tvdbId") or 0)
        subject = str(data.get("subject") or "")
        title = re.sub(r"\s*\(\d{4}\)\s*$", "", subject).strip()

        target_user = None
        for u in entry_store["users"]:
            aliases = [a.strip().lower() for a in u.get("seerr", "").split(",") if a.strip()]
            if any(alias in req_user for alias in aliases):
                target_user = u
                break
        if not target_user:
            return

        await asyncio.sleep(10)
        await coordinator.async_refresh()
        await asyncio.sleep(2)

        title_slug = make_slug(title)
        for slug, info in (coordinator.data or {}).items():
            if (tvdb_id and info.get("tvdb_id") == tvdb_id) or slug == title_slug or make_slug(info["title"]) == title_slug:
                entity_id = f"switch.abo_{target_user['id']}_{slug}"
                await hass.services.async_call("switch", "turn_on", {"entity_id": entity_id})
                _LOGGER.info("Seerr Auto-Abo aktiviert: %s für %s", info["title"], target_user["label"])
                return

    async def handle_sonarr_webhook(hass: HomeAssistant, webhook_id: str, request):
        try:
            data = await request.json()
        except Exception:
            return
        if data.get("eventType") != "Download":
            return

        series = data.get("series") or {}
        episodes = data.get("episodes") or []
        headline, default_message, fallback_title = notification_texts(hass)
        title = series.get("title", fallback_title)
        tvdb_id = int(series.get("tvdbId") or 0)
        raw_slug = series.get("titleSlug") or title
        slug = make_slug(raw_slug)

        ep_text = ""
        if episodes:
            ep = episodes[0]
            s_num = str(ep.get("seasonNumber", 0)).zfill(2)
            e_num = str(ep.get("episodeNumber", 0)).zfill(2)
            ep_title = ep.get("title", "")
            ep_text = f"S{s_num}E{e_num} – {ep_title}".strip(" –")

        matched_slug = None
        poster_url = ""
        for s_key, info in (coordinator.data or {}).items():
            if (tvdb_id and info.get("tvdb_id") == tvdb_id) or s_key == slug:
                matched_slug = s_key
                poster_url = info.get("poster", "")
                title = info.get("title", title)
                break

        if not matched_slug:
            return

        for u in entry_store["users"]:
            notify_target = u.get("notify", "").replace("notify.", "")
            if not notify_target:
                continue
            entity_id = f"switch.abo_{u['id']}_{matched_slug}"
            state = hass.states.get(entity_id)
            if state and state.state == "on":
                service_data = {
                    "title": f"{headline}: {title}",
                    "message": ep_text or default_message,
                }
                if poster_url:
                    service_data["data"] = {"image": poster_url}
                await hass.services.async_call("notify", notify_target, service_data)

    async_register(hass, DOMAIN, "Seerr Auto-Abo", seerr_hook, handle_seerr_webhook)
    async_register(hass, DOMAIN, "Sonarr Neue Folge", sonarr_hook, handle_sonarr_webhook)
    entry.async_on_unload(lambda: async_unregister(hass, seerr_hook))
    entry.async_on_unload(lambda: async_unregister(hass, sonarr_hook))

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True

async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)

async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
