"""Turn Allsky variables into entity descriptions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfPressure,
    UnitOfTemperature,
    UnitOfTime,
)

NUMERIC_TYPES = {"number", "int", "float", "temperature", "filesize", "percent"}
SQM_UNIT = "mag/arcsec²"
MAX_STATE_LENGTH = 255

CONFIG_LIKE = {
    "AS_BIN",
    "AS_BIT_DEPTH",
    "AS_RESIZE_HEIGHT",
    "AS_RESIZE_WIDTH",
    "AS_STRETCH_AMOUNT",
    "AS_STRETCH_MIDPOINT",
    "AS_CAMERA_NUMBER",
}

NAMES = {
    "AS_EXPOSURE_US": "Exposure",
    "AS_GAIN": "Gain",
    "AS_MEAN": "Mean pixel value",
    "AS_DAY_OR_NIGHT": "Day or night",
    "AS_MOONLIGHT": "Moonlight",
    "AS_RESIZE_HEIGHT": "Resized image height",
    "AS_RESIZE_WIDTH": "Resized image width",
}

ENABLED_STRINGS = {"AS_DAY_OR_NIGHT"}
HEATER_WORDS = ("HEATER", "PWM")


@dataclass(frozen=True)
class VariableSpec:
    """How one Allsky variable shows up in Home Assistant."""

    key: str
    platform: str
    name: str
    device_class: SensorDeviceClass | BinarySensorDeviceClass | None = None
    unit: str | None = None
    state_class: SensorStateClass | None = None
    enabled: bool = True
    category: EntityCategory | None = None
    suggested_unit: str | None = None
    icon: str | None = None


def pretty_key(key: str) -> str:
    """AS_CPUTEMP_C -> Cputemp c."""
    return key.removeprefix("AS_").replace("_", " ").strip().capitalize()


def _name(key: str, meta: dict[str, Any], duplicates: set[str]) -> str:
    if key in NAMES:
        return NAMES[key]
    description = (meta.get("description") or "").strip()
    if not description or description in duplicates or description == key:
        return pretty_key(key)
    return description


def _numeric(key: str, vtype: str, meta: dict[str, Any]) -> dict[str, Any]:
    upper = key.upper()
    fmt = str(meta.get("format") or "")
    result: dict[str, Any] = {"state_class": SensorStateClass.MEASUREMENT}
    if key == "AS_EXPOSURE_US":
        result.update(
            device_class=SensorDeviceClass.DURATION, unit=UnitOfTime.MICROSECONDS
        )
    elif vtype == "temperature":
        if upper.endswith("_C"):
            result.update(
                device_class=SensorDeviceClass.TEMPERATURE,
                unit=UnitOfTemperature.CELSIUS,
            )
        elif upper.endswith("_F"):
            result.update(
                device_class=SensorDeviceClass.TEMPERATURE,
                unit=UnitOfTemperature.FAHRENHEIT,
            )
        else:
            result["enabled"] = False
    elif vtype == "filesize":
        result.update(
            device_class=SensorDeviceClass.DATA_SIZE,
            unit=UnitOfInformation.BYTES,
            suggested_unit=UnitOfInformation.GIGABYTES,
        )
    elif "PERCENT" in upper or vtype == "percent":
        result["unit"] = PERCENTAGE
    elif "HUMIDITY" in upper:
        result.update(device_class=SensorDeviceClass.HUMIDITY, unit=PERCENTAGE)
    elif "PRESSURE" in upper and "hPa" in fmt:
        result.update(device_class=SensorDeviceClass.PRESSURE, unit=UnitOfPressure.HPA)
    elif "SQM" in upper:
        result["unit"] = SQM_UNIT
        result["icon"] = "mdi:weather-night"
    return result


def _dew_icon(key: str) -> str | None:
    """Icon for the dew heater module's variables."""
    upper = key.upper()
    if any(word in upper for word in HEATER_WORDS):
        return "mdi:radiator"
    if "DEW" in upper:
        return "mdi:thermometer-water"
    return None


def build_spec(key: str, meta: dict[str, Any], duplicates: set[str]) -> VariableSpec:
    """Classify a variable from the API's metadata."""
    vtype = str(meta.get("type") or "string").lower()
    name = _name(key, meta, duplicates)
    category = EntityCategory.DIAGNOSTIC if key in CONFIG_LIKE else None
    dew_icon = _dew_icon(key)

    if vtype == "bool":
        if dew_icon:
            return VariableSpec(
                key,
                "binary_sensor",
                name,
                device_class=BinarySensorDeviceClass.RUNNING,
                icon=dew_icon,
            )
        return VariableSpec(
            key,
            "binary_sensor",
            name,
            enabled=False,
            category=EntityCategory.DIAGNOSTIC,
        )
    if vtype in NUMERIC_TYPES:
        extra = _numeric(key, vtype, meta)
        if dew_icon:
            extra.setdefault("icon", dew_icon)
            extra["enabled"] = True
        return VariableSpec(
            key,
            "sensor",
            name,
            device_class=extra.get("device_class"),
            unit=extra.get("unit"),
            state_class=extra.get("state_class"),
            enabled=extra.get("enabled", True),
            category=category,
            suggested_unit=extra.get("suggested_unit"),
            icon=extra.get("icon"),
        )
    return VariableSpec(
        key,
        "sensor",
        name,
        enabled=key in ENABLED_STRINGS,
        category=None if key in ENABLED_STRINGS else EntityCategory.DIAGNOSTIC,
    )


def duplicate_descriptions(variables: dict[str, dict[str, Any]]) -> set[str]:
    """Descriptions used by more than one variable."""
    seen: set[str] = set()
    duplicates: set[str] = set()
    for key, meta in variables.items():
        if key in NAMES:
            continue
        description = (meta.get("description") or "").strip()
        if description in seen:
            duplicates.add(description)
        seen.add(description)
    return duplicates


def numeric_value(value: Any) -> float | int | None:
    """Return value as a number, or None when it is not numeric."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None
