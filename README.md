# NIGHTWIRE — Android Wireless Lab Controller

A local Windows dashboard for managing **your own, authorized Android device** through the official Android Debug Bridge (ADB). It uses Flask and the official Android Platform Tools. It does not install an agent APK, require root, bypass Android authorization, or access protected app-private data.

## Important limitations

ADB access depends on Android version, manufacturer build, the selected device, and authorization. Android 16 devices may restrict or change individual shell commands. NIGHTWIRE reports command failures rather than pretending access exists. This project has been tested locally for Python syntax and unit tests; **real-device operations have not been verified against your specific phone**.

## Windows setup

1. Install Python 3.10 or newer from the official Python website and enable the PATH option.
2. Download the official Android SDK Platform-Tools for Windows: https://developer.android.com/tools/releases/platform-tools
3. Extract the ZIP, for example to `C:\platform-tools`. Keep `adb.exe` in that folder.
4. Extract NIGHTWIRE to a folder you can write to.
5. Double-click `setup.bat`.
6. If ADB is not found automatically, open `config.json` and set `"adb_path"` to the full path, e.g. `"C:\\platform-tools\\adb.exe"`.
7. Double-click `run.bat`. Open the dashboard at `http://127.0.0.1:8765`.

The server binds to loopback (`127.0.0.1`) by default. Do not change this to `0.0.0.0`.

## Pair Android over Wi-Fi (no USB)

1. On the phone, open **Settings → About phone** and tap **Build number** seven times (the exact menu may differ). Authenticate if Android asks.
2. Open **Settings → System → Developer options** (manufacturer menus differ).
3. Enable **Wireless debugging**. Keep the phone and laptop on the same trusted Wi-Fi network.
4. In Wireless debugging, choose **Pair device with pairing code**. Android shows a pairing IP, pairing port, and six-digit pairing code.
5. In NIGHTWIRE's Wireless connection panel, enter the pairing IP, pairing port, and pairing code, then press **Pair**. The code is sent to `adb pair` and is not saved in configuration or the action log.
6. Return to the main Wireless debugging page. Note the separate **IP address & port** shown for debugging. Enter that host and port into NIGHTWIRE and press **Connect**. The pairing port and connection port are often different.
7. Accept any Android authorization prompt. NIGHTWIRE will show the ADB state and device details when available.

Android can rotate ports or revoke authorization after a network change or reboot. Re-check the displayed debugging endpoint and connect again. If pairing fails, restart ADB from the dashboard and repeat the official pairing process.

## Features

- Detect/configure ADB executable and report `adb version`.
- Pair and connect using official `adb pair` and `adb connect`.
- Connection status, model, Android release, serial/ID, authorization status.
- Battery, storage, memory, screen size, uptime, build details, Wi-Fi summary where available.
- Installed package list and launchable activities when Android permits listing.
- Screenshot and screen recording using supported `adb shell screencap` / `screenrecord`.
- Browse, upload, and download files only in shared-storage locations under `/sdcard/` selected through the UI.
- Launch apps by package name, force-stop an app after confirmation, open Settings pages.
- Install/uninstall APK with confirmation, reboot with confirmation, view recent logcat output.
- Active ADB connections and disconnect controls.
- Conservative TCP check for one explicitly entered private IPv4 LAN address and port.
- Timestamped action log (does not log pairing codes).

## Unsupported / intentionally excluded

- Root, exploits, privilege escalation, authorization bypass, lock-screen bypass.
- Reading another app's private `/data/data/...` files, private credentials, or protected key stores.
- Secret persistence, stealth, credential collection, public-range scanning, internet exposure.
- Guaranteed access to every Wi-Fi detail, all app activities, all files, or every shell command. Android/OEM restrictions apply.
- Arbitrary shell command execution. The command console only supports documented read-only diagnostics from an allowlist.

## Security notes

- The UI is bound to `127.0.0.1`; do not expose it on a LAN or the internet.
- Use only devices you own or are explicitly authorized to administer.
- ADB authorization grants powerful debugging capabilities. Keep your laptop account protected.
- Use the prominent **Disconnect** action when finished. On Android, turn off **Wireless debugging** in Developer options. You can also choose **Revoke USB debugging authorizations** if you want to invalidate remembered debugging authorizations.
- NIGHTWIRE does not save pairing codes. Command output is displayed in the current session; action log entries are truncated and omit command arguments likely to contain secrets.

## Troubleshooting

**ADB not found:** Set `adb_path` in `config.json` to the full `adb.exe` path. If `adb` works in Command Prompt, restart NIGHTWIRE after editing the config.

**Pairing code rejected:** Pairing codes expire quickly. Generate a new code and use the pairing port shown on the pairing dialog, not the debugging port.

**Connect fails:** Check same Wi-Fi, VPN/firewall settings, and the current debugging IP/port. Re-open Wireless debugging because the port can change. Pairing and connecting are separate steps.

**Unauthorized / no device:** Unlock the phone and accept the Android debugging authorization prompt. Do not try to bypass it. Check `adb devices -l` and re-authorize using Android settings if necessary.

**Command not supported:** Some commands vary by Android build and OEM. NIGHTWIRE displays the ADB error; it does not imply a successful operation.

**Screen recording stops or fails:** Android's `screenrecord` has device-specific constraints, including maximum duration and available storage. Recording is limited to 180 seconds by this app. Files are saved under the configured capture folder after transfer.

**Port check fails:** The checker accepts only RFC1918 private IPv4 addresses and one port at a time. A negative result can mean the service is closed or blocked by a firewall.

## Tests

Run from the project folder:
```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Tests cover input validation, disconnection/error paths, and command argument construction. They do not substitute for testing on a real Android 16 device.
