import ipaddress
import re
from pathlib import PurePosixPath

_PACKAGE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")
_HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
_SERIAL = re.compile(r"^[A-Za-z0-9_.:\-]{1,128}$")
_SAFE_FILENAME = re.compile(r"^[A-Za-z0-9_.\- ]+$")

def valid_port(value):
    try:
        port = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError("Port must be an integer.")
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535.")
    return port

def valid_pairing_code(value):
    code = str(value or "").strip()
    if not re.fullmatch(r"\d{6}", code):
        raise ValueError("Pairing code must be the six digits displayed by Android.")
    return code

def valid_host(value):
    host = str(value or "").strip()
    if not _HOST.fullmatch(host) or ".." in host:
        raise ValueError("Enter a valid host name or IP address.")
    return host

def valid_package(value):
    package = str(value or "").strip()
    if not _PACKAGE.fullmatch(package):
        raise ValueError("Enter a valid Android package name.")
    return package

def valid_serial(value):
    serial = str(value or "").strip()
    if not serial:
        return ""
    if not _SERIAL.fullmatch(serial):
        raise ValueError("Invalid device serial format.")
    return serial

def valid_shared_path(value):
    path = str(value or "").strip()
    # Normalize slashes
    path = path.replace("\\", "/")
    if not (path.startswith("/sdcard") or path.startswith("/storage/emulated/0")):
        raise ValueError("Path must be inside shared storage (/sdcard/...).")
    if "\x00" in path or any(part == ".." for part in PurePosixPath(path).parts):
        raise ValueError("Path contains an invalid traversal component.")
    return path

def valid_private_ipv4(value):
    raw = str(value or "").strip()
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        raise ValueError("Enter a valid IPv4 address.")
    if address.version != 4 or not address.is_private or address.is_loopback or address.is_link_local:
        raise ValueError("Only private LAN IPv4 targets are allowed (RFC1918).")
    return str(address)

def sanitize_filename(filename, default="file"):
    raw = str(filename or "").strip()
    cleaned = re.sub(r'[\\/*?:"<>|]', "", raw)
    cleaned = cleaned.replace("..", "").strip()
    return cleaned if cleaned else default
