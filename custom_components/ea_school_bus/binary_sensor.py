"""On while the portal shows the bus driving."""
from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .const import DOMAIN
from .entity import EABusEntity


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator, _ = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([EADrivingSensor(coordinator)])


class EADrivingSensor(EABusEntity, BinarySensorEntity):
    _attr_name = "Driving"               # -> binary_sensor.ea_school_bus_driving
    _attr_device_class = BinarySensorDeviceClass.MOVING

    def __init__(self, coordinator):
        super().__init__(coordinator, "driving")

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.get("active") is not None
