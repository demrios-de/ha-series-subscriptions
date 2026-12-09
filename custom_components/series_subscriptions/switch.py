from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.components.switch import SwitchEntity
from homeassistant.helpers.restore_state import RestoreEntity

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entry_store = hass.data[DOMAIN][entry.entry_id]
    coordinator = entry_store["coordinator"]
    entry_store["add_entities"] = async_add_entities

    entities = []
    for slug, info in (coordinator.data or {}).items():
        for u in entry_store["users"]:
            key = f"abo_{u['id']}_{slug}"
            if key not in entry_store["known_keys"]:
                entry_store["known_keys"].add(key)
                entities.append(SerienAboSwitch(coordinator, u, info))

    if entities:
        async_add_entities(entities)


class SerienAboSwitch(SwitchEntity, RestoreEntity):
    def __init__(self, coordinator, user_info: dict, series_info: dict):
        self.coordinator = coordinator
        self._user = user_info
        self._slug = series_info["slug"]
        self._key = f"abo_{user_info['id']}_{self._slug}"
        self.entity_id = f"switch.{self._key}"
        self._attr_unique_id = self._key
        self._attr_name = series_info["title"]
        self._attr_is_on = False
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"user_{user_info['id']}")},
            name=f"Serien-Abos {user_info['label']}",
            manufacturer="Sonarr & Seerr",
        )

    @property
    def entity_picture(self):
        info = (self.coordinator.data or {}).get(self._slug)
        return info.get("poster") if info else None

    @property
    def extra_state_attributes(self):
        info = (self.coordinator.data or {}).get(self._slug) or {}
        return {
            "user_id": self._user["id"],
            "user_label": self._user["label"],
            "tvdb_id": info.get("tvdb_id", 0),
        }

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state and last_state.state == "on":
            self._attr_is_on = True

    async def async_turn_on(self, **kwargs):
        self._attr_is_on = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs):
        self._attr_is_on = False
        self.async_write_ha_state()
