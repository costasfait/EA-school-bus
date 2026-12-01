"""Constants for EA School Bus."""
DOMAIN = "ea_school_bus"
PLATFORMS = ["device_tracker", "sensor", "binary_sensor"]

CONF_SST_ID = "sst_id"
CONF_POLL = "poll_seconds"
CONF_PICKUP_BEFORE = "pickup_before_min"
CONF_PICKUP_AFTER = "pickup_after_min"
CONF_DELIVERY_BEFORE = "delivery_before_min"
CONF_DELIVERY_AFTER = "delivery_after_min"

DEFAULTS = {
    CONF_POLL: 30,
    CONF_PICKUP_BEFORE: 45,
    CONF_PICKUP_AFTER: 75,
    CONF_DELIVERY_BEFORE: 90,
    CONF_DELIVERY_AFTER: 45,
}

IDLE_SECONDS = 300          # outside the watch windows (no portal calls are made)
WAITING_SECONDS = 60        # inside a window, waiting for the route to go live
