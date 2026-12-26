import base64
import secrets
import string
import threading
import time
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Pure-Python QR Code Generator (ISO/IEC 18004, Byte mode, EC Level M, V1-V6)
# Zero external dependencies so QR pairing works completely offline.
# ---------------------------------------------------------------------------

# (version): (total_data_codewords, ec_per_block, group1_blocks, group1_data_cw, alignment_centers)
_QR_VERSIONS_M: Dict[int, Tuple[int, int, int, int, List[int]]] = {
    1: (16, 10, 1, 16, []),
    2: (28, 16, 1, 28, [6, 18]),
    3: (44, 26, 1, 44, [6, 22]),
    4: (64, 18, 2, 32, [6, 26]),
    5: (86, 24, 2, 43, [6, 30]),
    6: (108, 16, 4, 27, [6, 34]),
}

# GF(256) exp/log tables with primitive polynomial 0x11d
_GF_EXP = [0] * 512
_GF_LOG = [0] * 256
_val = 1
for _i in range(255):
    _GF_EXP[_i] = _val
    _GF_LOG[_val] = _i
    _val <<= 1
    if _val & 0x100:
        _val ^= 0x11D
for _i in range(255, 512):
    _GF_EXP[_i] = _GF_EXP[_i - 255]


def _gf_mul(a: int, b: int) -> int:
    if a == 0 or b == 0:
        return 0
    return _GF_EXP[_GF_LOG[a] + _GF_LOG[b]]


def _rs_generator_poly(degree: int) -> List[int]:
    poly = [1]
    for i in range(degree):
        next_poly = [0] * (len(poly) + 1)
        root = _GF_EXP[i]
        for j, coef in enumerate(poly):
            next_poly[j] ^= coef
            next_poly[j + 1] ^= _gf_mul(coef, root)
        poly = next_poly
    return poly


def _rs_encode(data: List[int], ec_len: int) -> List[int]:
    gen = _rs_generator_poly(ec_len)
    buf = data + [0] * ec_len
    for i in range(len(data)):
        factor = buf[i]
        if factor != 0:
            for j in range(1, len(gen)):
                buf[i + j] ^= _gf_mul(gen[j], factor)
    return buf[len(data):]


def _select_version_m(data_len: int) -> int:
    # Byte mode overhead for V1-V9: 4 mode bits + 8 length bits + 4 terminator bits = 2 bytes
    for ver, (total_dcw, _, _, _, _) in _QR_VERSIONS_M.items():
        if data_len + 2 <= total_dcw:
            return ver
    raise ValueError(f"QR payload too long ({data_len} bytes; maximum supported is 106 bytes).")


def _encode_codewords(payload_bytes: bytes, version: int) -> List[int]:
    total_dcw, ec_len, num_blocks, block_dcw, _ = _QR_VERSIONS_M[version]
    bits: List[int] = []

    def _push(value: int, length: int) -> None:
        for shift in range(length - 1, -1, -1):
            bits.append((value >> shift) & 1)

    # Byte mode indicator (0100) + 8-bit character count
    _push(0b0100, 4)
    _push(len(payload_bytes), 8)
    for b in payload_bytes:
        _push(b, 8)

    capacity_bits = total_dcw * 8
    # Terminator (up to 4 zero bits)
    term_len = min(4, capacity_bits - len(bits))
    _push(0, term_len)
    # Pad to byte boundary
    while len(bits) % 8 != 0:
        bits.append(0)

    data_cw: List[int] = []
    for i in range(0, len(bits), 8):
        byte = 0
        for bit in bits[i:i + 8]:
            byte = (byte << 1) | bit
        data_cw.append(byte)

    pad_bytes = (0xEC, 0x11)
    pad_idx = 0
    while len(data_cw) < total_dcw:
        data_cw.append(pad_bytes[pad_idx % 2])
        pad_idx += 1

    # Split into equal blocks (all V1-V6 EC-M versions have only Group 1)
    data_blocks: List[List[int]] = []
    ec_blocks: List[List[int]] = []
    for b in range(num_blocks):
        block = data_cw[b * block_dcw:(b + 1) * block_dcw]
        data_blocks.append(block)
        ec_blocks.append(_rs_encode(block, ec_len))

    # Interleave data codewords, then EC codewords
    interleaved: List[int] = []
    for i in range(block_dcw):
        for block in data_blocks:
            interleaved.append(block[i])
    for i in range(ec_len):
        for ec in ec_blocks:
            interleaved.append(ec[i])

    return interleaved


def _place_finder(modules: List[List[Optional[bool]]], reserved: List[List[bool]], r0: int, c0: int, size: int) -> None:
    for dr in range(-1, 8):
        for dc in range(-1, 8):
            r, c = r0 + dr, c0 + dc
            if not (0 <= r < size and 0 <= c < size):
                continue
            if 0 <= dr <= 6 and 0 <= dc <= 6:
                on_border = dr in (0, 6) or dc in (0, 6)
                in_center = 2 <= dr <= 4 and 2 <= dc <= 4
                modules[r][c] = on_border or in_center
            else:
                modules[r][c] = False
            reserved[r][c] = True


def _place_alignment(modules: List[List[Optional[bool]]], reserved: List[List[bool]], cr: int, cc: int) -> None:
    for dr in range(-2, 3):
        for dc in range(-2, 3):
            r, c = cr + dr, cc + dc
            dist = max(abs(dr), abs(dc))
            modules[r][c] = dist != 1
            reserved[r][c] = True


def _format_bits(ec_level_bits: int, mask_id: int) -> int:
    # EC level M = 0b00
    data = (ec_level_bits << 3) | mask_id
    rem = data << 10
    gen = 0x537
    for shift in range(4, -1, -1):
        if rem & (1 << (shift + 10)):
            rem ^= gen << shift
    return ((data << 10) | rem) ^ 0x5412


def _apply_format_info(modules: List[List[bool]], mask_id: int) -> None:
    size = len(modules)
    fmt = _format_bits(0b00, mask_id)  # Level M

    def _bit(i: int) -> bool:
        return bool((fmt >> i) & 1)

    # Top-left around finder pattern
    for i in range(6):
        modules[8][i] = _bit(14 - i)
    modules[8][7] = _bit(8)
    modules[8][8] = _bit(7)
    modules[7][8] = _bit(6)
    for i in range(6):
        modules[5 - i][8] = _bit(5 - i)

    # Bottom-left & top-right
    for i in range(7):
        modules[size - 1 - i][8] = _bit(14 - i)
    for i in range(8):
        modules[8][size - 8 + i] = _bit(7 - i)


def _mask_condition(mask_id: int, r: int, c: int) -> bool:
    if mask_id == 0:
        return (r + c) % 2 == 0
    if mask_id == 1:
        return r % 2 == 0
    if mask_id == 2:
        return c % 3 == 0
    if mask_id == 3:
        return (r + c) % 3 == 0
    if mask_id == 4:
        return (r // 2 + c // 3) % 2 == 0
    if mask_id == 5:
        return (r * c) % 2 + (r * c) % 3 == 0
    if mask_id == 6:
        return ((r * c) % 2 + (r * c) % 3) % 2 == 0
    return ((r + c) % 2 + (r * c) % 3) % 2 == 0


def _penalty_score(matrix: List[List[bool]]) -> int:
    size = len(matrix)
    penalty = 0

    # N1: runs of 5+ same-color modules in rows and columns
    for r in range(size):
        run = 1
        for c in range(1, size):
            if matrix[r][c] == matrix[r][c - 1]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)

    for c in range(size):
        run = 1
        for r in range(1, size):
            if matrix[r][c] == matrix[r - 1][c]:
                run += 1
            else:
                if run >= 5:
                    penalty += 3 + (run - 5)
                run = 1
        if run >= 5:
            penalty += 3 + (run - 5)

    # N2: 2x2 blocks of same color
    for r in range(size - 1):
        for c in range(size - 1):
            color = matrix[r][c]
            if matrix[r][c + 1] == color and matrix[r + 1][c] == color and matrix[r + 1][c + 1] == color:
                penalty += 3

    # N3: finder-like patterns in rows and columns
    p1 = (True, False, True, True, True, False, True, False, False, False, False)
    p2 = (False, False, False, False, True, False, True, True, True, False, True)
    for r in range(size):
        row = matrix[r]
        for c in range(size - 10):
            seg = tuple(row[c:c + 11])
            if seg == p1 or seg == p2:
                penalty += 40
    for c in range(size):
        col = [matrix[r][c] for r in range(size)]
        for r in range(size - 10):
            seg = tuple(col[r:r + 11])
            if seg == p1 or seg == p2:
                penalty += 40

    # N4: dark module balance
    dark = sum(1 for row in matrix for cell in row if cell)
    pct = (dark * 100) / (size * size)
    penalty += int(abs(pct - 50) // 5) * 10
    return penalty


def build_qr_matrix(text: str) -> List[List[bool]]:
    payload = text.encode("utf-8")
    version = _select_version_m(len(payload))
    size = 17 + 4 * version
    codewords = _encode_codewords(payload, version)
    _, _, _, _, align_centers = _QR_VERSIONS_M[version]

    base: List[List[Optional[bool]]] = [[None] * size for _ in range(size)]
    reserved: List[List[bool]] = [[False] * size for _ in range(size)]

    # Finder patterns + separators
    _place_finder(base, reserved, 0, 0, size)
    _place_finder(base, reserved, 0, size - 7, size)
    _place_finder(base, reserved, size - 7, 0, size)

    # Timing patterns
    for i in range(8, size - 8):
        val = (i % 2 == 0)
        base[6][i] = val
        reserved[6][i] = True
        base[i][6] = val
        reserved[i][6] = True

    # Alignment patterns
    for r in align_centers:
        for c in align_centers:
            if (r == 6 and c == 6) or (r == 6 and c == align_centers[-1]) or (r == align_centers[-1] and c == 6):
                continue
            _place_alignment(base, reserved, r, c)

    # Dark module
    base[4 * version + 9][8] = True
    reserved[4 * version + 9][8] = True

    # Reserve format info cells
    for i in range(9):
        reserved[8][i] = True
        reserved[i][8] = True
    for i in range(8):
        reserved[8][size - 1 - i] = True
    for i in range(7):
        reserved[size - 1 - i][8] = True

    # Place data bits in upward/downward zigzag columns
    bit_stream: List[int] = []
    for cw in codewords:
        for shift in range(7, -1, -1):
            bit_stream.append((cw >> shift) & 1)

    bit_idx = 0
    col = size - 1
    upward = True
    while col > 0:
        if col == 6:
            col -= 1
        rows = range(size - 1, -1, -1) if upward else range(size)
        for r in rows:
            for dc in (0, -1):
                c = col + dc
                if not reserved[r][c]:
                    if bit_idx < len(bit_stream):
                        base[r][c] = bool(bit_stream[bit_idx])
                        bit_idx += 1
                    else:
                        base[r][c] = False
        upward = not upward
        col -= 2

    # Choose best mask pattern
    best_matrix: Optional[List[List[bool]]] = None
    best_score = 10**12
    for mask_id in range(8):
        candidate: List[List[bool]] = []
        for r in range(size):
            row: List[bool] = []
            for c in range(size):
                val = bool(base[r][c])
                if not reserved[r][c] and _mask_condition(mask_id, r, c):
                    val = not val
                row.append(val)
            candidate.append(row)
        _apply_format_info(candidate, mask_id)
        score = _penalty_score(candidate)
        if score < best_score:
            best_score = score
            best_matrix = candidate

    return best_matrix or []


def render_qr_svg(text: str, border: int = 4) -> str:
    matrix = build_qr_matrix(text)
    size = len(matrix)
    total = size + border * 2
    rects: List[str] = []
    for r, row in enumerate(matrix):
        for c, cell in enumerate(row):
            if cell:
                rects.append(f'<rect x="{c + border}" y="{r + border}" width="1" height="1"/>')
    path_data = "".join(rects)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {total} {total}" '
        f'width="240" height="240" shape-rendering="crispEdges">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<g fill="#000000">{path_data}</g>'
        f'</svg>'
    )


def render_qr_data_uri(text: str, border: int = 4) -> str:
    svg = render_qr_svg(text, border=border)
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"


# ---------------------------------------------------------------------------
# QR Pairing Session Service
# ---------------------------------------------------------------------------

def generate_pairing_credentials() -> Tuple[str, str, str]:
    alphabet = string.ascii_lowercase + string.digits
    pw_alphabet = string.ascii_letters + string.digits
    service_name = "studio-" + "".join(secrets.choice(alphabet) for _ in range(10))
    password = "".join(secrets.choice(pw_alphabet) for _ in range(16))
    payload = f"WIFI:T:ADB;S:{service_name};P:{password};;"
    return service_name, password, payload


class QRPairingService:
    DEFAULT_TTL_SECONDS = 120
    POLL_INTERVAL_SECONDS = 1.0
    CONNECT_WAIT_SECONDS = 8.0

    def __init__(self, adb_manager: Any, device_manager: Any, ttl_seconds: int = DEFAULT_TTL_SECONDS):
        self.adb = adb_manager
        self.device_mgr = device_manager
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._session: Optional[Dict[str, Any]] = None
        self._stop_event: Optional[threading.Event] = None
        self._worker: Optional[threading.Thread] = None

    def start_session(self) -> Dict[str, Any]:
        # Cancel any previously running session first
        self.cancel_session()

        service_name, password, payload = generate_pairing_credentials()
        svg_data_uri = render_qr_data_uri(payload)
        now = time.time()
        session_id = secrets.token_hex(8)
        stop_event = threading.Event()

        session: Dict[str, Any] = {
            "session_id": session_id,
            "service_name": service_name,
            "password": password,  # kept in memory only, never returned by API
            "svg_data_uri": svg_data_uri,
            "created_at": now,
            "expires_at": now + self.ttl_seconds,
            "state": "waiting",
            "message": "Scan the QR code with your phone via Wireless debugging > Pair device with QR code.",
            "error": None,
            "paired_host": None,
            "paired_port": None,
            "connect_port": None,
            "output": None,
        }

        with self._lock:
            self._session = session
            self._stop_event = stop_event
            worker = threading.Thread(
                target=self._watch_and_pair,
                args=(session_id, service_name, password, session["expires_at"], stop_event),
                daemon=True,
                name=f"qr-pair-{session_id[:6]}",
            )
            self._worker = worker
            worker.start()

        return self._public_view(session)

    def cancel_session(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if not self._session:
                return {"state": "idle", "message": "No active QR pairing session."}
            if session_id and self._session["session_id"] != session_id:
                return self._public_view(self._session)
            if self._stop_event:
                self._stop_event.set()
            if self._session["state"] in ("waiting", "pairing"):
                self._session["state"] = "cancelled"
                self._session["message"] = "QR pairing session cancelled."
            self._session["password"] = ""
            return self._public_view(self._session)

    def get_status(self, session_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if not self._session:
                return {"state": "idle", "message": "No active QR pairing session."}
            if session_id and self._session["session_id"] != session_id:
                return {"state": "idle", "message": "Requested QR pairing session is no longer active."}
            # Check expiration lazily as well
            if self._session["state"] == "waiting" and time.time() >= self._session["expires_at"]:
                self._session["state"] = "expired"
                self._session["message"] = "QR code expired. Generate a new QR code to try again."
                self._session["password"] = ""
                if self._stop_event:
                    self._stop_event.set()
            return self._public_view(self._session)

    def _public_view(self, session: Dict[str, Any]) -> Dict[str, Any]:
        remaining = max(0, int(round(session["expires_at"] - time.time())))
        return {
            "session_id": session["session_id"],
            "service_name": session["service_name"],
            "svg_data_uri": session["svg_data_uri"],
            "state": session["state"],
            "message": session["message"],
            "error": session["error"],
            "paired_host": session["paired_host"],
            "paired_port": session["paired_port"],
            "connect_port": session["connect_port"],
            "output": session["output"],
            "expires_in": remaining if session["state"] == "waiting" else 0,
        }

    def _update_session(self, session_id: str, **fields: Any) -> bool:
        with self._lock:
            if not self._session or self._session["session_id"] != session_id:
                return False
            self._session.update(fields)
            return True

    def _find_service(
        self,
        services: List[Dict[str, Any]],
        service_type: str,
        service_name: Optional[str] = None,
        host: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        candidates = [s for s in services if s.get("type") == service_type]
        if service_name:
            exact = [s for s in candidates if s.get("name") == service_name or service_name in s.get("name", "")]
            if exact:
                return exact[0]
        if host:
            by_host = [s for s in candidates if s.get("host") == host]
            if by_host:
                return by_host[0]
        return None

    def _watch_and_pair(
        self,
        session_id: str,
        service_name: str,
        password: str,
        expires_at: float,
        stop_event: threading.Event,
    ) -> None:
        while not stop_event.is_set():
            if time.time() >= expires_at:
                self._update_session(
                    session_id,
                    state="expired",
                    password="",
                    message="QR code expired. Generate a new QR code to try again.",
                )
                return

            try:
                services = self.adb.mdns_services()
            except Exception as exc:
                # Keep polling until expiry; surface fatal ADB missing errors immediately
                msg = str(exc)
                if "not found on system" in msg.lower():
                    self._update_session(
                        session_id,
                        state="failed",
                        password="",
                        error=msg,
                        message="ADB executable not found.",
                    )
                    return
                services = []

            pairing_svc = self._find_service(services, "_adb-tls-pairing._tcp", service_name=service_name)
            if pairing_svc:
                host = pairing_svc["host"]
                port = pairing_svc["port"]
                if not self._update_session(
                    session_id,
                    state="pairing",
                    paired_host=host,
                    paired_port=port,
                    message=f"Device detected at {host}:{port}. Pairing automatically…",
                ):
                    return

                try:
                    pair_out = self.adb.pair_qr(host, port, password)
                except Exception as exc:
                    self._update_session(
                        session_id,
                        state="failed",
                        password="",
                        error=str(exc),
                        message=f"Pairing failed for {host}:{port}.",
                    )
                    return

                # Clear password from memory immediately after pairing
                if not self._update_session(
                    session_id,
                    state="paired",
                    password="",
                    output=pair_out,
                    message=f"Paired with {host}:{port}! Looking for wireless debugging connection port…",
                ):
                    return

                # Attempt automatic connection via _adb-tls-connect._tcp
                deadline = time.time() + self.CONNECT_WAIT_SECONDS
                while not stop_event.is_set() and time.time() < deadline:
                    try:
                        conn_services = self.adb.mdns_services()
                    except Exception:
                        conn_services = []
                    conn_svc = self._find_service(
                        conn_services,
                        "_adb-tls-connect._tcp",
                        service_name=service_name,
                        host=host,
                    )
                    if conn_svc:
                        c_host = conn_svc["host"]
                        c_port = conn_svc["port"]
                        try:
                            conn_out = self.adb.connect(c_host, c_port)
                            self.device_mgr.refresh_devices()
                            combined = f"{pair_out}\n{conn_out}".strip()
                            self._update_session(
                                session_id,
                                state="connected",
                                connect_port=c_port,
                                output=combined,
                                message=f"Paired and connected to {c_host}:{c_port}!",
                            )
                            return
                        except Exception:
                            break
                    stop_event.wait(0.8)

                try:
                    self.device_mgr.refresh_devices()
                except Exception:
                    pass
                self._update_session(
                    session_id,
                    message=f"Device paired ({host}:{port}). If not auto-connected, enter the connection port on the right.",
                )
                return

            stop_event.wait(self.POLL_INTERVAL_SECONDS)
