import os
import re
import time
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from ..core.adb_manager import ADBManager, ADBError
from ..database.repositories import CaptureRepository
from ..validation import valid_serial

class CameraService:
    def __init__(self, adb: ADBManager, capture_dir: Path):
        self.adb = adb
        self.capture_dir = capture_dir
        self.capture_dir.mkdir(parents=True, exist_ok=True)
        self._cached_switch_coords: Dict[str, Tuple[int, int]] = {}
        self._cached_shutter_coords: Dict[str, Tuple[int, int]] = {}
        self._current_lens: Dict[str, str] = {}

    def _has_termux_api(self, serial: str) -> bool:
        try:
            out = self.adb.shell(serial, ["which", "termux-camera-photo"], timeout=4)
            return bool(out.strip() and not out.strip().startswith("which:"))
        except Exception:
            return False

    def _get_display_size(self, serial: str) -> Tuple[int, int]:
        try:
            out = self.adb.shell(serial, ["wm", "size"], timeout=4)
            m = re.search(r"(\d+)\s*x\s*(\d+)", out)
            if m:
                return (int(m.group(1)), int(m.group(2)))
        except Exception:
            pass
        return (720, 1608)

    def _get_switch_coords(self, serial: str) -> Tuple[int, int]:
        if serial in self._cached_switch_coords:
            return self._cached_switch_coords[serial]
        w, h = self._get_display_size(serial)
        coords = (int(w * 0.886), int(h * 0.841))
        self._cached_switch_coords[serial] = coords
        return coords

    def _get_shutter_coords(self, serial: str) -> Tuple[int, int]:
        if serial in self._cached_shutter_coords:
            return self._cached_shutter_coords[serial]
        w, h = self._get_display_size(serial)
        coords = (int(w * 0.5), int(h * 0.841))
        self._cached_shutter_coords[serial] = coords
        return coords

    def _get_camera_state(self, serial: str) -> Dict[str, Any]:
        """
        Inspects camera UI hierarchy to find switch button and current active lens.
        """
        cx, cy = self._get_switch_coords(serial)
        current_lens = self._current_lens.get(serial, "unknown")

        try:
            temp_dump = "/sdcard/.cam_state_dump.xml"
            self.adb.shell(serial, ["uiautomator", "dump", temp_dump], timeout=6)
            xml = self.adb.run_binary(["-s", serial, "exec-out", "cat", temp_dump], timeout=5).decode("utf-8", errors="ignore")
            for node in xml.split("<node "):
                if "camera_switch" in node or "switchfront" in node.lower() or "switchrear" in node.lower() or "switchback" in node.lower():
                    bm = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
                    if bm:
                        x1, y1, x2, y2 = map(int, bm.groups())
                        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
                        self._cached_switch_coords[serial] = (cx, cy)
                    dm = re.search(r'content-desc="([^"]*)"', node)
                    desc = (dm.group(1) if dm else "").lower()
                    if "switchrear" in desc or "switchback" in desc:
                        current_lens = "front"
                        self._current_lens[serial] = "front"
                    elif "switchfront" in desc:
                        current_lens = "rear"
                        self._current_lens[serial] = "rear"
                    break
        except Exception:
            pass

        return {"coords": (cx, cy), "current_lens": current_lens}

    def _ensure_camera_lens(self, serial: str, target: str) -> str:
        """
        Ensures the camera preview is displaying the requested target lens ('front' or 'rear').
        """
        info = self._get_camera_state(serial)
        current = info["current_lens"]
        cx, cy = info["coords"]

        should_tap = False
        if target == "front":
            if current != "front":
                should_tap = True
        elif target == "rear":
            if current != "rear":
                should_tap = True

        if should_tap:
            try:
                self.adb.shell(serial, ["input", "tap", str(cx), str(cy)], timeout=5)
                time.sleep(1.0)
                self._current_lens[serial] = target
            except Exception:
                pass
            return target

        return current if current != "unknown" else target

    def take_camera_photo(
        self,
        serial: str,
        camera_id: str = "0",
        method: str = "auto"
    ) -> Dict[str, Any]:
        s = valid_serial(serial)
        ts = time.strftime("%Y%m%d_%H%M%S")
        filename = f"camera_photo_{ts}.jpg"
        local_path = self.capture_dir / filename
        method_used = "standard_camera"

        # Check for Termux:API capability
        has_termux = self._has_termux_api(s)
        use_termux = (method == "termux") or (method == "auto" and has_termux)

        if use_termux:
            # Termux:API photo capture (zero viewfinder UI required)
            remote_temp = f"/sdcard/cctv_termux_{ts}.jpg"
            cid = "0" if str(camera_id) not in ("0", "1") else str(camera_id)
            try:
                self.adb.shell(s, ["termux-camera-photo", "-c", cid, remote_temp], timeout=15)
                self.adb.run(["-s", s, "pull", remote_temp, str(local_path)], timeout=25)
                method_used = "termux_api"
            finally:
                try:
                    self.adb.shell(s, ["rm", "-f", remote_temp], timeout=5)
                except Exception:
                    pass

        # If Termux capture did not create file or not available, use Android Camera Shutter
        if not local_path.is_file():
            # 1. Wake screen and unlock keyguard
            try:
                self.adb.shell(s, ["input", "keyevent", "224"], timeout=3)
                self.adb.shell(s, ["wm", "dismiss-keyguard"], timeout=3)
            except Exception:
                pass

            # 2. Record initial photos list
            initial_files = set()
            try:
                out = self.adb.shell(s, ["ls", "-1", "/sdcard/DCIM/Camera"], timeout=4)
                initial_files = set(f.strip() for f in out.splitlines() if f.strip())
            except Exception:
                pass

            # 3. Launch camera intent with explicit front/rear extras
            is_front = str(camera_id) == "1"
            intent_cmd = [
                "am", "start",
                "-a", "android.media.action.STILL_IMAGE_CAMERA",
                "-f", "0x14000000",
                "--ei", "android.intent.extras.CAMERA_FACING", "1" if is_front else "0",
                "--ez", "android.intent.extra.USE_FRONT_CAMERA", "true" if is_front else "false",
                "--ez", "com.google.assistant.extra.USE_FRONT_CAMERA", "true" if is_front else "false",
                "--ei", "android.intent.extras.LENS_FACING_FRONT", "1" if is_front else "0"
            ]
            self.adb.shell(s, intent_cmd, timeout=6)
            time.sleep(1.5)

            # 4. Actively ensure correct lens (handles OEM camera apps that ignore intent extras)
            target_lens = "front" if is_front else "rear"
            self._ensure_camera_lens(s, target_lens)

            # 5. Trigger shutter via on-screen shutter button tap and KEYCODE_CAMERA (27)
            shutter_x, shutter_y = self._get_shutter_coords(s)
            try:
                self.adb.shell(s, ["input", "tap", str(shutter_x), str(shutter_y)], timeout=4)
            except Exception:
                pass
            try:
                self.adb.shell(s, ["input", "keyevent", "27"], timeout=4)
            except Exception:
                pass
            time.sleep(1.8)

            # 6. Search for newly written photo in DCIM/Camera
            new_remote_path = None
            try:
                out = self.adb.shell(s, ["ls", "-t1", "/sdcard/DCIM/Camera"], timeout=5)
                for line in out.splitlines():
                    f = line.strip()
                    if f.lower().endswith((".jpg", ".jpeg", ".png")) and f not in initial_files:
                        new_remote_path = f"/sdcard/DCIM/Camera/{f}"
                        break
                if not new_remote_path and out.strip():
                    first_file = out.splitlines()[0].strip()
                    if first_file.lower().endswith((".jpg", ".jpeg", ".png")):
                        new_remote_path = f"/sdcard/DCIM/Camera/{first_file}"
            except Exception:
                pass

            # 7. Pull the photo or fallback to viewfinder capture
            if new_remote_path:
                self.adb.run(["-s", s, "pull", new_remote_path, str(local_path)], timeout=30)
                method_used = "android_shutter"
            else:
                # Viewfinder snapshot fallback
                viewfinder_remote = f"/sdcard/cctv_viewfinder_{ts}.png"
                filename = f"cctv_viewfinder_{ts}.png"
                local_path = self.capture_dir / filename
                self.adb.shell(s, ["screencap", "-p", viewfinder_remote], timeout=10)
                try:
                    self.adb.run(["-s", s, "pull", viewfinder_remote, str(local_path)], timeout=25)
                finally:
                    try:
                        self.adb.shell(s, ["rm", "-f", viewfinder_remote], timeout=4)
                    except Exception:
                        pass
                method_used = "viewfinder_screencap"

            # 8. Press Home to return to background
            try:
                self.adb.shell(s, ["input", "keyevent", "3"], timeout=3)
            except Exception:
                pass

        if not local_path.is_file():
            raise ADBError("Camera capture failed: output image was not created.")

        filesize = local_path.stat().st_size
        cid = CaptureRepository.add_capture(
            capture_type="camera_photo",
            filename=filename,
            filepath=str(local_path.resolve()),
            filesize=filesize,
            duration_seconds=0.0,
            serial=s
        )

        return {
            "id": cid,
            "filename": filename,
            "filepath": str(local_path.resolve()),
            "filesize": filesize,
            "method": method_used,
            "view_url": f"/api/captures/view/{filename}",
            "download_url": f"/api/download?path={str(local_path.resolve())}",
            "timestamp": ts
        }

    def open_camera(self, serial: str, lens: str = "0") -> Dict[str, Any]:
        s = valid_serial(serial)
        try:
            self.adb.shell(s, ["input", "keyevent", "224"], timeout=3)
            self.adb.shell(s, ["wm", "dismiss-keyguard"], timeout=3)
            is_front = str(lens) in ("1", "front")
            intent_cmd = [
                "am", "start",
                "-a", "android.media.action.STILL_IMAGE_CAMERA",
                "-f", "0x14000000",
                "--ei", "android.intent.extras.CAMERA_FACING", "1" if is_front else "0",
                "--ez", "android.intent.extra.USE_FRONT_CAMERA", "true" if is_front else "false"
            ]
            self.adb.shell(s, intent_cmd, timeout=5)
            time.sleep(1.2)
            if is_front:
                self._ensure_camera_lens(s, "front")
            return {"ok": True, "message": "Camera launched successfully."}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def flip_lens(self, serial: str, lens: str = "toggle") -> Dict[str, Any]:
        s = valid_serial(serial)
        try:
            # 1. Wake screen and dismiss keyguard
            self.adb.shell(s, ["input", "keyevent", "224"], timeout=3)
            self.adb.shell(s, ["wm", "dismiss-keyguard"], timeout=3)

            # 2. Check if camera is currently focused; if not, launch it
            cam_open = False
            try:
                focus_out = self.adb.shell(s, ["dumpsys", "window", "windows"], timeout=4)
                if "camera" in focus_out.lower():
                    cam_open = True
            except Exception:
                pass

            if not cam_open:
                intent_cmd = [
                    "am", "start",
                    "-a", "android.media.action.STILL_IMAGE_CAMERA",
                    "-f", "0x14000000"
                ]
                self.adb.shell(s, intent_cmd, timeout=5)
                time.sleep(1.2)

            # 3. Flip or ensure lens
            info = self._get_camera_state(s)
            cx, cy = info["coords"]
            current = info["current_lens"]

            if lens in ("1", "front"):
                final_lens = self._ensure_camera_lens(s, "front")
                msg = "Switched to Front Camera (Selfie)."
            elif lens in ("0", "rear"):
                final_lens = self._ensure_camera_lens(s, "rear")
                msg = "Switched to Rear Camera."
            else: # toggle
                self.adb.shell(s, ["input", "tap", str(cx), str(cy)], timeout=5)
                time.sleep(0.8)
                new_lens = "front" if current == "rear" else ("rear" if current == "front" else "toggled")
                self._current_lens[s] = new_lens
                final_lens = new_lens
                msg = f"Camera flipped to {new_lens} lens."

            return {"ok": True, "lens": final_lens, "message": msg}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def toggle_torch(self, serial: str, state: str = "on") -> Dict[str, Any]:
        s = valid_serial(serial)
        enable = state.lower() in ("on", "true", "1")
        success = False
        details = ""
        try:
            val_arg = "1" if enable else "0"
            out = self.adb.shell(s, ["cmd", "media.camera", "set-torch", "0", val_arg], timeout=5)
            success = True
            details = out.strip() or "Torch command sent via media.camera"
        except Exception:
            # Fallback to Termux API
            try:
                t_arg = "on" if enable else "off"
                out = self.adb.shell(s, ["termux-torch", t_arg], timeout=5)
                success = True
                details = out.strip() or "Torch toggled via Termux:API"
            except Exception as e2:
                details = f"Device does not support remote torch control or camera ID 0 torch unavailable: {e2}"

        return {
            "ok": success,
            "state": "on" if enable else "off",
            "details": details
        }

    def _get_music_component(self, serial: str) -> Optional[str]:
        try:
            out = self.adb.shell(serial, ["pm", "path", "com.android.bbkmusic"], timeout=4)
            if "package:" in out:
                return "com.android.bbkmusic/com.android.bbkmusic.ui.PlayActivity"
        except Exception:
            pass
        return None

    def vibrate(self, serial: str, duration_ms: int = 500) -> Dict[str, Any]:
        s = valid_serial(serial)
        dur = max(50, min(int(duration_ms), 5000))

        # 1. Modern Android 12+ (Vivo, Samsung, Pixel): cmd vibrator_manager synced oneshot
        try:
            self.adb.shell(s, ["cmd", "vibrator_manager", "synced", "-f", "oneshot", str(dur)], timeout=5)
            return {"ok": True, "duration_ms": dur, "method": "vibrator_manager", "message": f"Device vibrated for {dur}ms"}
        except Exception:
            pass

        # 2. Android 9-11: cmd vibrator vibrate
        try:
            self.adb.shell(s, ["cmd", "vibrator", "vibrate", str(dur)], timeout=5)
            return {"ok": True, "duration_ms": dur, "method": "cmd_vibrator", "message": f"Device vibrated for {dur}ms"}
        except Exception:
            pass

        # 3. Termux:API fallback
        try:
            self.adb.shell(s, ["termux-vibrate", "-d", str(dur)], timeout=5)
            return {"ok": True, "duration_ms": dur, "method": "termux_vibrate", "message": f"Device vibrated for {dur}ms"}
        except Exception:
            pass

        # 4. Haptic feedback constant fallback
        try:
            self.adb.shell(s, ["cmd", "vibrator_manager", "feedback", "1"], timeout=4)
            return {"ok": True, "duration_ms": dur, "method": "haptic_feedback", "message": "Triggered haptic pulse"}
        except Exception as exc:
            return {"ok": False, "error": f"Vibration unavailable: {exc}"}

    def tts_speak(self, serial: str, text: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        clean_text = re.sub(r'["\']', '', text.strip()) or "Alert"

        # 1. Maximize speaker volume for broadcast
        try:
            self.adb.shell(s, ["cmd", "media_session", "volume", "--stream", "3", "--set", "15"], timeout=3)
            self.adb.shell(s, ["cmd", "media_session", "volume", "--stream", "5", "--set", "15"], timeout=3)
        except Exception:
            pass

        # 2. Synthesize WAV speech audio on host using Windows SpeechSynthesizer
        temp_wav = self.capture_dir / f"tts_{int(time.time() * 1000)}.wav"
        temp_wav_str = str(temp_wav.resolve()).replace("\\", "/")
        ps_script = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile('{temp_wav_str}')
$synth.Speak('{clean_text}')
$synth.Dispose()
"""
        generated = False
        try:
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            if temp_wav.is_file() and temp_wav.stat().st_size > 1000:
                generated = True
        except Exception:
            generated = False

        if generated:
            try:
                # Push audio to phone music folder
                remote_dest = "/sdcard/Music/nightwire_broadcast.wav"
                self.adb.run(["-s", s, "push", str(temp_wav.resolve()), remote_dest], timeout=15)

                # Trigger MediaScanner to index the file in MediaStore
                self.adb.shell(s, ["am", "broadcast", "-a", "android.intent.action.MEDIA_SCANNER_SCAN_FILE", "-d", f"file://{remote_dest}"], timeout=5)
                time.sleep(1.0)

                # Query MediaStore URI
                uri = None
                try:
                    out = self.adb.shell(s, ["content", "query", "--uri", "content://media/external/audio/media", "--projection", "_id:_data"], timeout=5)
                    for line in out.splitlines():
                        if "nightwire_broadcast.wav" in line:
                            m = re.search(r'_id=(\d+)', line)
                            if m:
                                uri = f"content://media/external/audio/media/{m.group(1)}"
                                break
                except Exception:
                    pass

                # Play via Music Player
                music_cmp = self._get_music_component(s)
                play_uri = uri or f"file://{remote_dest}"

                if music_cmp:
                    self.adb.shell(s, ["am", "start", "-n", music_cmp, "-d", play_uri, "-t", "audio/*"], timeout=5)
                else:
                    self.adb.shell(s, ["am", "start", "-a", "android.intent.action.VIEW", "-d", play_uri, "-t", "audio/*"], timeout=5)

                # Post notification so text is visible in status bar
                try:
                    self.adb.shell(s, ["cmd", "notification", "post", "-t", "NIGHTWIRE BROADCAST", "cctv_tts", clean_text], timeout=3)
                except Exception:
                    pass

                return {
                    "ok": True,
                    "method": "windows_sapi_broadcast",
                    "text": clean_text,
                    "message": f"Spoken announcement broadcast over phone speaker: \"{clean_text}\""
                }
            except Exception as exc:
                pass
            finally:
                try:
                    if temp_wav.is_file():
                        temp_wav.unlink(missing_ok=True)
                except Exception:
                    pass

        # 3. Fallback to Termux:API TTS if available on device
        try:
            self.adb.shell(s, ["termux-tts-speak", f"'{clean_text}'"], timeout=8)
            return {"ok": True, "method": "termux_tts", "message": f"Spoke via Termux: {clean_text}"}
        except Exception:
            pass

        # 4. Fallback to system notification
        try:
            self.adb.shell(s, ["cmd", "notification", "post", "-t", "NIGHTWIRE CCTV", "nightwire_cctv", clean_text], timeout=4)
            return {"ok": True, "method": "notification", "message": f"Posted alert notification: {clean_text}"}
        except Exception as exc:
            return {"ok": False, "error": f"Audio broadcast failed: {exc}"}

    def play_alert_sound(self, serial: str, sound_type: str = "alarm") -> Dict[str, Any]:
        s = valid_serial(serial)
        st = sound_type.lower()
        is_siren = (st in ("alarm", "siren", "emergency"))

        # Maximize volume
        try:
            self.adb.shell(s, ["cmd", "media_session", "volume", "--stream", "3", "--set", "15"], timeout=3)
            self.adb.shell(s, ["cmd", "media_session", "volume", "--stream", "4", "--set", "15"], timeout=3)
            self.adb.shell(s, ["cmd", "media_session", "volume", "--stream", "5", "--set", "15"], timeout=3)
        except Exception:
            pass

        # System MediaStore URIs (6 = Clock Alert siren, 31 = Ding chime)
        uri = "content://media/internal/audio/media/6" if is_siren else "content://media/internal/audio/media/31"
        music_cmp = self._get_music_component(s)

        try:
            if music_cmp:
                self.adb.shell(s, ["am", "start", "-n", music_cmp, "-d", uri, "-t", "audio/*"], timeout=5)
            else:
                self.adb.shell(s, ["am", "start", "-a", "android.intent.action.VIEW", "-d", uri, "-t", "audio/*"], timeout=5)
            
            label = "Emergency Alarm Siren" if is_siren else "Notification Chime"
            return {"ok": True, "sound": st, "message": f"Playing {label} over phone speaker."}
        except Exception as exc:
            return {"ok": False, "error": f"Failed to play alert sound: {exc}"}

    def stop_audio(self, serial: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        try:
            # Send media pause keycode
            self.adb.shell(s, ["input", "keyevent", "127"], timeout=4)
            # Force stop music player if open
            music_cmp = self._get_music_component(s)
            if music_cmp:
                pkg = music_cmp.split("/")[0]
                self.adb.shell(s, ["am", "force-stop", pkg], timeout=4)
            return {"ok": True, "message": "Speaker audio silenced."}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def set_cctv_mode(self, serial: str, enabled: bool = True) -> Dict[str, Any]:
        s = valid_serial(serial)
        try:
            if enabled:
                self.adb.shell(s, ["svc", "power", "stayon", "true"], timeout=5)
                self.adb.shell(s, ["settings", "put", "system", "screen_brightness", "10"], timeout=5)
                mode_desc = "CCTV Sentinel Active: Display dimmed and keep-awake enabled."
            else:
                self.adb.shell(s, ["svc", "power", "stayon", "false"], timeout=5)
                self.adb.shell(s, ["settings", "put", "system", "screen_brightness", "120"], timeout=5)
                mode_desc = "CCTV Mode Deactivated: Normal power and brightness restored."
            return {"ok": True, "enabled": enabled, "message": mode_desc}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def wake_screen(self, serial: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        self.adb.shell(s, ["input", "keyevent", "224"], timeout=4)
        return {"ok": True, "message": "Screen wake command sent."}

    def sleep_screen(self, serial: str) -> Dict[str, Any]:
        s = valid_serial(serial)
        self.adb.shell(s, ["input", "keyevent", "223"], timeout=4)
        return {"ok": True, "message": "Screen sleep command sent."}
