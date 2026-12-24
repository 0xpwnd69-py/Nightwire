# NIGHTWIRE OMEGA — Professional Android Device Workstation

NIGHTWIRE OMEGA is a professional-grade, desktop control center for managing your own authorized Android devices over Wireless Android Debug Bridge (ADB).

Built with Python, Flask, and a dark technical workstation interface, it operates strictly over authenticated ADB protocols without requiring root privileges, permanent USB cables, or custom agent APKs.

---

## ⚡ Quick Launch

### Windows 11 / 10

```powershell
cd C:\NIGHTWIRE
& ".\.venv\Scripts\python.exe" -m NIGHTWIRE
```

Or double-click `run.bat`.

The workstation interface will be immediately available at:
👉 **`http://127.0.0.1:8765`**

---

## 🌟 Key Architecture & Capabilities

### 1. Robust Output Architecture & Durable History
- **Persistent Output Console:** A bottom drawer console that **never gets overwritten by periodic status polling**. Supports Stdout, Stderr, and Raw JSON payload tabs, with instant copy, file export, and clear controls.
- **SQLite Database:** Action history, device profiles, custom tasks, command presets, and capture records survive page reloads and application restarts.
- **Durable Action Auditing:** Every command records a unique action ID, start time, duration in milliseconds, standard output, standard error, and exit status (`SUCCEEDED`, `FAILED`, `TIMED_OUT`, `RUNNING`).

### 2. Official Wireless ADB Link Center
- **Dedicated Pairing Interface:** Implements Android's official `adb pair` protocol. Accepts the temporary 6-digit code and pairing port, immediately clearing the code from memory after submission.
- **Dedicated Session Connection:** Connect to the device's debugging port over Wi-Fi.
- **Multi-Device Target Selector:** Seamlessly switch between multiple connected devices or emulators from the top application header.

### 3. Device Explorer & Telemetry
- Inspect hardware identity (Model, Manufacturer, Brand, CPU ABI, Build Fingerprint).
- OS details (Android version, SDK API level, Security Patch date, System Uptime).
- Real-time battery diagnostics (Percentage, Health, Status, Voltage, Temperature).
- Display specifications (Physical Resolution and DPI Density).
- Storage breakdown of `/data` and `/sdcard` partitions.
- Memory telemetry from `/proc/meminfo`.

### 4. Shared Storage File Manager
- Visual directory browser for `/sdcard` shared storage.
- File icons, permissions, human-readable file sizes, and modification timestamps.
- Download (pull) files to the PC's download directory.
- Push files from PC to any shared storage directory.
- Directory creation (`mkdir -p`), renaming (`mv`), and deletion (`rm -rf`) with confirmation.

### 5. Application Manager
- Filter installed packages by: User (3rd-Party), All, System, and Launchable activities.
- Instant package search.
- Launch apps, view package metadata (`versionName`, `versionCode`, `targetSdk`), and force-stop apps.
- Install local APK files with validation and explicit confirmation.
- Uninstall packages with confirmation.
- Direct shortcuts to Android settings pages (Developer Options, Wi-Fi, Display, Battery, Apps).

### 6. Device Remote Control & Screen Mirroring
- **High-Frequency Live Mirror:** High-speed display streaming via direct `exec-out screencap -p` binary pipeline with configurable frame rate (Turbo ~3-4 FPS, Normal, Eco, Manual) and latency counter.
- **Direct Touch & Gestures:**
  - Click anywhere on the phone mirror display to trigger `adb shell input tap X Y` with automatic coordinate scaling and visual ripple animation.
  - Click and drag to execute `adb shell input swipe X1 Y1 X2 Y2 <duration>` gestures.
- **Hardware Keys & Navigation Deck:** One-click shortcuts for Back (`4`), Home (`3`), Recents (`187`), Power (`26`), Volume Up/Down (`24`/`25`), Enter (`66`), Backspace (`67`), and Camera Shutter (`27`).
- **Remote Keyboard Typing:** Type text directly into focused Android input fields via `adb shell input text`.
- **Lens Flip Control:** Switch between front and rear cameras on the fly.

### 7. Camera & CCTV Sentinel Lab
- **Remote Camera Shutter:** Capture live photos from rear (ID 0) or front/selfie (ID 1) lenses via Termux:API (`termux-camera-photo`) or native Android camera intent and shutter keycodes. Automatically pulls photos to PC storage.
- **Automated CCTV Sentinel Loop:** Configure continuous surveillance snapshot intervals (every 5s, 10s, 30s, 60s) with live HUD timestamping, battery/thermal gauges, and auto-refresh.
- **Hardware & Cool Tools Deck:**
  - 🔦 Camera Torch (Flashlight) control for night surveillance.
  - 🌙 Low-Power 24/7 CCTV Mode (dims screen to 5% and enables keep-awake to prevent overheating).
  - 📳 Remote haptic vibration pulse.
  - 🗣️ Voice text-to-speech (TTS) speaker broadcast alerts.
  - 📱 Remote screen wake and sleep commands.
  - 🌐 Live IP Webcam / RTSP stream embed viewer.

### 7. Screen Capture & Media Studio
- Instant high-resolution screenshots pulled directly to the local captures repository.
- Non-blocking screen recordings for 1–180 seconds with background execution.
- Captures gallery with live previews, download links, and deletion tools.

### 8. Diagnostics & Logcat Stream
- Automated system health check verifying ADB availability, daemon state, device authorization, and round-trip latency.
- Color-coded Logcat reader with priority level filtering (Verbose, Debug, Info, Warning, Error, Fatal), tag search, and buffer clearing.
- Private LAN IPv4 TCP probe tool.

### 9. Interactive Linux Terminal (Termux Environment)
- **Full Shell Interactivity:** Execute Linux shell commands over ADB (`ls`, `ps`, `df`, `cat`, `uname`, `grep`, `awk`, pipelines `|`, redirects `>`).
- **Working Directory (CWD) Tracking:** Directory navigation via `cd` is tracked across subsequent commands.
- **Command History:** Cycle through command history with `↑` and `↓` arrow keys just like Termux / bash.
- **Quick Command Deck:** One-click shortcuts for common diagnostic and Linux utility commands.
- **Log Export & Clean Buffer:** Clear screen (`Ctrl+L`) and export full session logs.

### 10. Automation & Command Presets
- Reusable multi-step diagnostic workflows executed in the background without freezing the interface.
- Allowlist of diagnostic command presets (Battery Dump, Memory, Uptime, Screen Resolution, Density, Wi-Fi Status, Installed Packages).
- Export capabilities for Action History, Installed Package lists, and Diagnostic reports (CSV, JSON, TXT).

---

## 🔒 Security & Authorization Boundaries

1. **Loopback Binding:** NIGHTWIRE binds strictly to `127.0.0.1` (localhost). It is never exposed to external networks by default.
2. **Honest State:** Success is only reported when the underlying device operation actually succeeds.
3. **No Credential Persistence:** Pairing codes are temporary and are never logged, stored in the database, or written to disk.
4. **Legitimate ADB Control:** NIGHTWIRE does not attempt privilege escalation, root bypassing, or lock-screen circumvention.

---

## 🧪 Testing & Verification

Run the comprehensive test suite (32 automated unit and integration tests):

```powershell
cd C:\NIGHTWIRE
& ".\.venv\Scripts\python.exe" -m unittest discover tests
```
