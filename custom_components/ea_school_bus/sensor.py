"""Route + schedule sensors."""
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import EntityCategory

from .const import DOMAIN
from .entity import EABusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        EARouteSensor(coordinator),
        EATimeSensor(coordinator, "pickup", "Pickup", "mdi:home-export-outline"),
        EATimeSensor(coordinator, "delivery", "Delivery", "mdi:home-import-outline"),
        EATimeSensor(coordinator, "gps_time", "GPS time", "mdi:crosshairs-gps"),
        EATimeSensor(coordinator, "last_success", "Last portal update", "mdi:cloud-check-outline",
                     EntityCategory.DIAGNOSTIC),
    ])


class EARouteSensor(EABusEntity, SensorEntity):
    _attr_name = "Route"                 # -> sensor.ea_school_bus_route
    _attr_icon = "mdi:routes"

    def __init__(self, coordinator):
        super().__init__(coordinator, "route")

    @property
    def native_value(self):
        return self.coordinator.data.get("active") or "none"

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        return {"today": d.get("routes"), "vehicle": d.get("vehicle"), "watch_window": d.get("window")}


class EATimeSensor(EABusEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator, key, name, icon, category=None):
        super().__init__(coordinator, key)
        self._attr_entity_category = category
        self._key = key
        self._attr_name = name           # -> sensor.ea_school_bus_pickup / _delivery / _gps_time
        self._attr_icon = icon

    @property
    def native_value(self):
        return self.coordinator.data.get(self._key)
