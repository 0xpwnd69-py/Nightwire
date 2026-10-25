import re
from typing import Any, Dict

def parse_battery_dumpsys(raw_text: str) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "level": None,
        "scale": 100,
        "percentage": None,
        "status": "Unknown",
        "health": "Unknown",
        "present": True,
        "voltage": None,
        "temperature_c": None,
        "technology": "Li-ion",
        "ac_powered": False,
        "usb_powered": False,
        "wireless_powered": False,
        "raw": raw_text
    }
    
    status_map = {
        "1": "Unknown",
        "2": "Charging",
        "3": "Discharging",
        "4": "Not charging",
        "5": "Full"
    }
    health_map = {
        "1": "Unknown",
        "2": "Good",
        "3": "Overheat",
        "4": "Dead",
        "5": "Over voltage",
        "6": "Unspecified failure",
        "7": "Cold"
    }

    for line in raw_text.splitlines():
        line = line.strip()
        if ":" not in line:
            continue
        k, v = [x.strip() for x in line.split(":", 1)]
        k_lower = k.lower()
        if k_lower == "level":
            try:
                data["level"] = int(v)
            except ValueError:
                pass
        elif k_lower == "scale":
            try:
                data["scale"] = int(v)
            except ValueError:
                pass
        elif k_lower == "status":
            data["status"] = status_map.get(v, v)
        elif k_lower == "health":
            data["health"] = health_map.get(v, v)
        elif k_lower == "voltage":
            try:
                data["voltage"] = f"{int(v) / 1000.0:.2f} V"
            except ValueError:
                pass
        elif k_lower == "temperature":
            try:
                data["temperature_c"] = f"{int(v) / 10.0:.1f} °C"
            except ValueError:
                pass
        elif k_lower == "technology":
            data["technology"] = v
        elif k_lower == "ac powered":
            data["ac_powered"] = (v.lower() == "true")
        elif k_lower == "usb powered":
            data["usb_powered"] = (v.lower() == "true")
        elif k_lower == "wireless powered":
            data["wireless_powered"] = (v.lower() == "true")

    if data["level"] is not None and data["scale"]:
        data["percentage"] = int((data["level"] / data["scale"]) * 100)
    
    return data
