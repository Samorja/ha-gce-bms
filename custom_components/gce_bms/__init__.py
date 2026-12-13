"""The GCE BMS integration."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import CONF_CELL_SCAN_INTERVAL, CONF_MODULE_COUNT, DEFAULT_CELL_SCAN_INTERVAL, DOMAIN
from .coordinator import (
    GceBmsCellCoordinator,
    GceBmsConfigCoordinator,
    GceBmsConfigEntry,
    GceBmsCoordinator,
    GceBmsRuntimeData,
)

PLATFORMS: list[Platform] = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: GceBmsConfigEntry) -> bool:
    """Set up a GCE BMS battery cabinet from a config entry."""
    status = GceBmsCoordinator(hass, entry)
    await status.async_config_entry_first_refresh()

    cells = None
    if entry.options.get(CONF_CELL_SCAN_INTERVAL, DEFAULT_CELL_SCAN_INTERVAL) > 0:
        if module_count := int(entry.options.get(CONF_MODULE_COUNT, 0)):
            modules = list(range(1, module_count + 1))
        else:
            # One battery module per working BMU
            modules = status.data.bmu_working
        cells = GceBmsCellCoordinator(hass, entry, status.client, modules)
        await cells.async_config_entry_first_refresh()

    # Undocumented block; firmware without it simply gets no threshold sensors
    config: GceBmsConfigCoordinator | None = GceBmsConfigCoordinator(hass, entry, status.client)
    await config.async_refresh()
    if not config.last_update_success:
        config = None

    entry.runtime_data = GceBmsRuntimeData(status=status, cells=cells, config=config)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: GceBmsConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: GceBmsConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Allow removing a device that no longer belongs to this entry.

    A reconfigure to another host, port or unit ID changes the entry's unique ID,
    so the device for the old address stays behind with its entities. Such a stale
    device can be deleted; the device for the current address cannot, since the
    integration would create it again on the next reload.
    """
    return not any(
        identifier == (DOMAIN, entry.unique_id) for identifier in device_entry.identifiers
    )


async def _async_update_listener(hass: HomeAssistant, entry: GceBmsConfigEntry) -> None:
    """Reload when options change."""
    await hass.config_entries.async_reload(entry.entry_id)
