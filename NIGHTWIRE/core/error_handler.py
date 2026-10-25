from typing import Any, Dict

def explain_error(error_message: str) -> Dict[str, str]:
    msg = str(error_message).lower()
    
    if "adb.exe not found" in msg or "could not start adb" in msg:
        return {
            "title": "ADB Executable Missing",
            "reason": "The Android Debug Bridge executable (adb.exe) was not found in the configured path or system PATH.",
            "recovery": "Verify that Android Platform-Tools is installed, or enter the full path to adb.exe in Settings."
        }
    if "unauthorized" in msg:
        return {
            "title": "Device Unauthorized",
            "reason": "The phone is connected to ADB, but the host laptop is not yet trusted.",
            "recovery": "Unlock your phone screen and look for the 'Allow USB debugging?' or 'Allow Wireless debugging?' prompt, check 'Always allow', and tap Allow."
        }
    if "offline" in msg:
        return {
            "title": "Device Offline",
            "reason": "The connection between the ADB server and Android device became stale or disrupted.",
            "recovery": "Toggle Wireless Debugging off and on in Developer Options on the phone, or click 'Restart ADB Server' on the dashboard."
        }
    if "timed out" in msg:
        return {
            "title": "Command Timed Out",
            "reason": "The device took longer to respond than the configured command timeout.",
            "recovery": "Ensure the phone is awake, on the same Wi-Fi network, and that the Wi-Fi signal is strong."
        }
    if "pairing code" in msg or "bad pairing" in msg or "failed to pair" in msg:
        return {
            "title": "Pairing Failed",
            "reason": "The 6-digit pairing code expired or was entered incorrectly.",
            "recovery": "In Android Settings > Developer options > Wireless debugging, tap 'Pair device with pairing code' to generate a fresh 6-digit code and pairing port."
        }
    if "connection refused" in msg or "cannot connect" in msg:
        return {
            "title": "Connection Refused",
            "reason": "Android closed the wireless debugging port or changed the port number.",
            "recovery": "Check the current port number under 'Wireless debugging' on your phone. Android assigns dynamic ports upon each Wi-Fi reconnect."
        }
    if "permission denied" in msg:
        return {
            "title": "Permission Denied",
            "reason": "Android restricted access to this resource or folder without root/elevated privileges.",
            "recovery": "Non-root ADB can only access shared storage (/sdcard) and public shell commands."
        }

    return {
        "title": "Operation Encountered an Error",
        "reason": error_message,
        "recovery": "Check device connection status and verify Developer Options > Wireless Debugging is active."
    }
