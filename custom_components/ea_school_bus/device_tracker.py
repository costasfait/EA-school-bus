"""Bus position as a GPS device tracker (drives zone enter/leave)."""
from homeassistant.components.device_tracker import SourceType, TrackerEntity

from .const import DOMAIN
from .entity import EABusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([EABusTracker(coordinator)])


class EABusTracker(EABusEntity, TrackerEntity):
    _attr_name = None                    # -> device_tracker.ea_school_bus
    _attr_icon = "mdi:bus-school"
    _attr_entity_picture = "/ea_school_bus/bus.svg"   # yellow bus on the map instead of "ESB"

    def __init__(self, coordinator):
        super().__init__(coordinator, "tracker")

    @property
    def source_type(self) -> SourceType:
        return SourceType.GPS

    @property
    def latitude(self):
        return self.coordinator.data.get("latitude")

    @property
    def longitude(self):
        return self.coordinator.data.get("longitude")

    @property
    def location_accuracy(self) -> int:
        return 30

    @property
    def extra_state_attributes(self):
        d = self.coordinator.data
        return {
            "driving": d.get("active") is not None,
            "route": d.get("active"),
            "vehicle": d.get("vehicle"),
            "gps_time": d.get("gps_time").isoformat() if d.get("gps_time") else None,
            "stale": d.get("stale"),
        }
