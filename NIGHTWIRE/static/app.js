/**
 * NIGHTWIRE OMEGA — Android Workstation Client Engine
 * Robust, modular, and non-blocking desktop control interface
 */

// Application State
const State = {
  activePage: 'page-overview',
  activeSerial: '',
  devices: [],
  lastEventId: 0,
  consoleData: {
    title: 'Ready',
    stdout: 'Ready. Target an authorized Android device and execute any command or workflow.',
    stderr: '',
    raw: null,
    status: 'READY',
    duration: 0
  },
  activeConsoleTab: 'out',
  installedPackages: [],
  currentAppFilter: 'user',
  currentFilePath: '/sdcard/Download',
  unreadsCount: 0,
  terminalHistory: [],
  terminalHistoryIndex: -1,
  terminalCwd: '/sdcard',
  terminalActiveUser: 'shell',
  cctvCameraOn: false,
  cctvSentinelTimer: null,
  torchActive: false,
  cctvPowerModeActive: false,
  remoteStreamActive: false,
  remoteStreamTimer: null,
  remoteDeviceWidth: 1080,
  remoteDeviceHeight: 2400,
  remoteSpeedDelay: 80,
  remoteSwipeStart: null
};

// ================= API TRANSPORT =================
async function api(path, data = {}, method = 'POST') {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json' }
  };
  if (method !== 'GET') {
    opts.body = JSON.stringify(data);
  }

  try {
    const res = await fetch(path, opts);
    const json = await res.json();
    return json;
  } catch (err) {
    return { ok: false, error: 'Network request failed: ' + err.message };
  }
}

// ================= OUTPUT CONSOLE (FIX FOR PART 5) =================
function setConsoleOutput(title, stdout, stderr = '', raw = null, status = 'SUCCEEDED', duration = 0) {
  State.consoleData = {
    title,
    stdout: stdout || (status === 'SUCCEEDED' ? 'Operation completed successfully.' : ''),
    stderr: stderr || '',
    raw: raw,
    status,
    duration
  };

  const badge = document.getElementById('consoleStatusBadge');
  badge.textContent = status;
  badge.className = 'badge ' + (status === 'SUCCEEDED' ? 'green' : (status === 'RUNNING' ? 'blue' : 'red'));

  document.getElementById('consoleDurationBadge').textContent = duration ? `${duration}ms` : '';
  renderConsoleBody();
}

function renderConsoleBody() {
  const pre = document.getElementById('consolePre');
  const d = State.consoleData;

  if (State.activeConsoleTab === 'out') {
    pre.textContent = d.stdout || (d.status === 'FAILED' ? '(No standard output; see Stderr tab)' : '(Empty output)');
    pre.style.color = '#e6edf3';
  } else if (State.activeConsoleTab === 'err') {
    pre.textContent = d.stderr || '(No standard error output)';
    pre.style.color = d.stderr ? '#f87171' : '#94a3b8';
  } else if (State.activeConsoleTab === 'raw') {
    pre.textContent = d.raw ? (typeof d.raw === 'string' ? d.raw : JSON.stringify(d.raw, null, 2)) : JSON.stringify(d, null, 2);
    pre.style.color = '#38bdf8';
  }
}

function switchConsoleTab(tabKey) {
  State.activeConsoleTab = tabKey;
  document.querySelectorAll('.console-tabs .tab-btn').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.ctab === tabKey);
  });
  renderConsoleBody();
}

function copyConsoleOutput() {
  const text = document.getElementById('consolePre').textContent;
  navigator.clipboard.writeText(text).then(() => {
    showToast('Copied', 'Console text copied to clipboard', 'info');
  }).catch(() => {
    showToast('Copy Failed', 'Clipboard access denied', 'warning');
  });
}

function downloadConsoleOutput() {
  const text = document.getElementById('consolePre').textContent;
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `nightwire_output_${Date.now()}.txt`;
  a.click();
  URL.revokeObjectURL(url);
}

function clearConsoleOutput() {
  setConsoleOutput('Cleared', '', '', null, 'READY', 0);
}

function toggleConsoleExpand() {
  const consoleEl = document.getElementById('outputConsole');
  if (consoleEl.classList.contains('expanded')) {
    consoleEl.classList.remove('expanded');
  } else {
    consoleEl.classList.remove('minimized');
    consoleEl.classList.add('expanded');
  }
}

function toggleConsoleMinimize() {
  const consoleEl = document.getElementById('outputConsole');
  consoleEl.classList.toggle('minimized');
}

// ================= TOAST NOTIFICATIONS =================
function showToast(title, message, severity = 'info') {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = `toast ${severity}`;
  toast.innerHTML = `
    <div class="toast-header">${esc(title)}</div>
    <div class="toast-msg">${esc(message)}</div>
  `;
  container.appendChild(toast);

  setTimeout(() => {
    toast.style.transition = 'opacity 0.3s, transform 0.3s';
    toast.style.opacity = '0';
    toast.style.transform = 'translateX(50px)';
    setTimeout(() => toast.remove(), 300);
  }, 4500);
}

function addNotificationRecord(title, message, severity) {
  State.unreadsCount++;
  const badge = document.getElementById('notifBadge');
  badge.textContent = State.unreadsCount;
  badge.classList.remove('hidden');

  const list = document.getElementById('notifList');
  const empty = list.querySelector('.empty-notif');
  if (empty) empty.remove();

  const item = document.createElement('div');
  item.className = 'feed-item';
  item.innerHTML = `
    <div class="feed-status ${severity === 'error' ? 'err' : 'ok'}"></div>
    <div class="feed-content">
      <div class="feed-title">${esc(title)}</div>
      <div class="feed-detail">${esc(message)}</div>
    </div>
  `;
  list.insertBefore(item, list.firstChild);
}

// ================= PAGE NAVIGATION =================
function navigateTo(pageId) {
  State.activePage = pageId;
  document.querySelectorAll('.page-container').forEach(el => {
    el.classList.toggle('active', el.id === pageId);
  });
  document.querySelectorAll('.nav-item').forEach(btn => {
    btn.classList.toggle('active', btn.dataset.page === pageId);
  });

  if (pageId !== 'page-remote') pauseRemoteStream();

  // Lazy load specific data on page activation
  if (pageId === 'page-apps') loadPackages();
  else if (pageId === 'page-files') loadDirectory(State.currentFilePath);
  else if (pageId === 'page-capture') loadCapturesList();
  else if (pageId === 'page-history') loadHistoryTable();
  else if (pageId === 'page-console') loadCommandPresets();
  else if (pageId === 'page-automation') { loadTaskDefinitions(); loadActiveTasks(); loadTaskRuns(); }
  else if (pageId === 'page-settings') { loadSettingsForm(); loadSystemHealth(); }
  else if (pageId === 'page-explorer') refreshDetailedInfo();
  else if (pageId === 'page-terminal') focusTerminalInput();
  else if (pageId === 'page-cctv') initCctvPage();
  else if (pageId === 'page-remote') startRemoteMirror();
}

// ================= MODAL HELPERS =================
function openModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.remove('hidden');
}

function closeModal(id) {
  const el = document.getElementById(id);
  if (el) el.classList.add('hidden');
}

function confirmAction(title, message, onConfirm) {
  document.getElementById('confirmModalTitle').textContent = title;
  document.getElementById('confirmModalMessage').textContent = message;
  const okBtn = document.getElementById('confirmModalOkBtn');
  okBtn.onclick = () => {
    closeModal('confirmModal');
    onConfirm();
  };
  openModal('confirmModal');
}

// ================= INITIALIZATION & PERIODIC SYNC =================
document.addEventListener('DOMContentLoaded', () => {
  setupNavigation();
  setupKeyboardShortcuts();
  setupDeviceSelector();
  initTerminal();
  initRemoteControl();
  
  // Initial sync
  refreshFullStatus();
  
  // Background polling (Status & Devices: every 8s, Event Bus: every 3s)
  setInterval(() => refreshFullStatus(false), 8000);
  setInterval(pollEventBus, 3000);
});

function setupNavigation() {
  document.querySelectorAll('.nav-item').forEach(btn => {
    btn.onclick = () => navigateTo(btn.dataset.page);
  });

  document.getElementById('sidebarToggleBtn').onclick = () => {
    document.getElementById('sidebar').classList.toggle('collapsed');
  };

  document.getElementById('toggleOutputBtn').onclick = () => {
    const consoleEl = document.getElementById('outputConsole');
    consoleEl.classList.toggle('hidden');
    document.getElementById('toggleOutputBtn').classList.toggle('active', !consoleEl.classList.contains('hidden'));
  };

  document.getElementById('notifBellBtn').onclick = () => {
    const p = document.getElementById('notifPanel');
    p.classList.toggle('hidden');
    if (!p.classList.contains('hidden')) {
      State.unreadsCount = 0;
      document.getElementById('notifBadge').classList.add('hidden');
    }
  };

  document.getElementById('clearNotifsBtn').onclick = () => {
    document.getElementById('notifList').innerHTML = '<div class="empty-notif">No new notifications</div>';
  };
}

function setupKeyboardShortcuts() {
  window.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === '`') {
      e.preventDefault();
      document.getElementById('toggleOutputBtn').click();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
      e.preventDefault();
      document.getElementById('sidebarToggleBtn').click();
    } else if (e.key === 'Escape') {
      document.querySelectorAll('.modal-backdrop').forEach(m => m.classList.add('hidden'));
      document.getElementById('notifPanel').classList.add('hidden');
    }
  });
}

function setupDeviceSelector() {
  const sel = document.getElementById('activeDeviceSelect');
  sel.addEventListener('change', async () => {
    const serial = sel.value;
    State.activeSerial = serial;
    await api('/api/devices/select', { serial });
    refreshFullStatus();
    showToast('Active Target Changed', `Commands will now target: ${serial || 'None'}`, 'info');
  });

  document.getElementById('refreshDevicesBtn').onclick = () => refreshDevicesList();
}

// ================= CORE STATUS SYNC =================
async function refreshFullStatus(updateConsole = false) {
  const j = await api('/api/status', {}, 'GET');
  const pill = document.getElementById('connectionPill');
  const sel = document.getElementById('activeDeviceSelect');

  if (!j.ok) {
    pill.className = 'status-badge offline';
    pill.querySelector('.status-text').textContent = 'ADB OFFLINE';
    return;
  }

  // Update Laptop IP
  if (j.laptop_ip) {
    document.getElementById('laptopIpValue').textContent = j.laptop_ip;
  }

  // Update Devices Dropdown
  const devices = j.devices || [];
  State.devices = devices;
  const currentVal = sel.value;
  sel.innerHTML = '';

  if (devices.length === 0) {
    const opt = document.createElement('option');
    opt.value = '';
    opt.textContent = 'No connected devices';
    sel.appendChild(opt);
    pill.className = 'status-badge offline';
    pill.querySelector('.status-text').textContent = 'NO DEVICE';
  } else {
    const usable = devices.filter(d => d.state === 'device');
    if (usable.length > 0) {
      pill.className = 'status-badge online';
      pill.querySelector('.status-text').textContent = `${usable.length} AUTHORIZED`;
    } else {
      pill.className = 'status-badge warn';
      pill.querySelector('.status-text').textContent = 'UNAUTHORIZED / OFFLINE';
    }

    devices.forEach(d => {
      const opt = document.createElement('option');
      opt.value = d.serial;
      opt.textContent = `${d.serial} [${d.state}] ${d.model ? `(${d.model})` : ''}`;
      if (d.serial === j.serial || d.serial === currentVal) {
        opt.selected = true;
      }
      sel.appendChild(opt);
    });
  }

  State.activeSerial = sel.value;

  // Update Overview Metrics
  if (j.info) {
    const p = j.info.properties || {};
    document.getElementById('overviewModel').textContent = p['ro.product.model'] || j.info.model || 'Android Device';
    document.getElementById('overviewSerial').textContent = j.serial || '—';
    document.getElementById('overviewAndroid').textContent = `Android ${p['ro.build.version.release'] || j.info.android_version || '—'}`;
    document.getElementById('overviewSdk').textContent = `API Level: ${p['ro.build.version.sdk'] || j.info.sdk_version || '—'}`;
    
    // Battery
    const batt = j.info.battery || {};
    if (batt.percentage !== undefined && batt.percentage !== null) {
      document.getElementById('overviewBattery').textContent = `${batt.percentage}%`;
      document.getElementById('overviewBatterySub').textContent = `${batt.status || ''} · ${batt.health || ''}`;
    } else {
      document.getElementById('overviewBattery').textContent = 'Available';
      document.getElementById('overviewBatterySub').textContent = 'Telemetry active';
    }

    document.getElementById('overviewUptime').textContent = j.info.uptime || 'Active';
    document.getElementById('overviewScreenRes').textContent = `Screen: ${j.info.screen_resolution || '—'}`;
  } else {
    document.getElementById('overviewModel').textContent = 'No Device Selected';
    document.getElementById('overviewSerial').textContent = 'Connect via Wireless Link';
    document.getElementById('overviewBattery').textContent = '—';
    document.getElementById('overviewAndroid').textContent = '—';
  }

  // Sync CCTV and Terminal overlays
  syncCctvTelemetry(j.info);
  updateTerminalPrompt();

  // Render Overview Tables
  renderOverviewDevices(devices);
  renderOverviewActivity(j.actions || []);

  if (updateConsole && j.actions && j.actions.length > 0) {
    const first = j.actions[0];
    setConsoleOutput(first.action, first.detail, '', null, first.status === 'OK' ? 'SUCCEEDED' : 'FAILED', 0);
  }
}

function renderOverviewDevices(devices) {
  const container = document.getElementById('overviewDevicesTable');
  if (!devices || devices.length === 0) {
    container.innerHTML = '<div class="empty-state">No connected devices detected. Open Wireless Link to pair or connect.</div>';
    return;
  }

  container.innerHTML = `
    <table class="data-table">
      <thead>
        <tr><th>Serial</th><th>State</th><th>Model</th><th>Select</th></tr>
      </thead>
      <tbody>
        ${devices.map(d => `
          <tr>
            <td class="mono font-bold">${esc(d.serial)}</td>
            <td><span class="status-badge ${d.state === 'device' ? 'online' : 'offline'}">${esc(d.state)}</span></td>
            <td>${esc(d.model || d.details || '—')}</td>
            <td>
              <button class="btn btn-secondary btn-sm" onclick="selectSpecificDevice('${esc(d.serial)}')">Target</button>
            </td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `;
}

function renderOverviewActivity(actions) {
  const container = document.getElementById('overviewActivityFeed');
  if (!actions || actions.length === 0) {
    container.innerHTML = '<div class="empty-state">No actions executed yet.</div>';
    return;
  }

  container.innerHTML = actions.slice(0, 10).map(a => `
    <div class="feed-item" onclick="inspectActionDetails('${esc(a.id || '')}', '${esc(a.action)}', '${esc(a.detail)}', '${a.status}')">
      <div class="feed-status ${a.status === 'OK' || a.status === 'SUCCEEDED' ? 'ok' : 'err'}"></div>
      <div class="feed-content">
        <div class="feed-title">${esc(a.action)}</div>
        <div class="feed-detail">${esc(a.detail)}</div>
      </div>
      <div class="feed-time">${esc(a.time)}</div>
    </div>
  `).join('');
}

function inspectActionDetails(id, name, detail, status) {
  setConsoleOutput(name, detail, status === 'ERROR' || status === 'FAILED' ? detail : '', null, status === 'OK' ? 'SUCCEEDED' : status, 0);
  showToast('Loaded into Console', name, 'info');
}

async function selectSpecificDevice(serial) {
  State.activeSerial = serial;
  await api('/api/devices/select', { serial });
  refreshFullStatus();
  showToast('Target Selected', serial, 'info');
}

// ================= EVENT BUS POLLER =================
async function pollEventBus() {
  const j = await api(`/api/events?since_id=${State.lastEventId}`, {}, 'GET');
  if (j.ok && j.events && j.events.length > 0) {
    j.events.forEach(evt => {
      State.lastEventId = Math.max(State.lastEventId, evt.id);
      showToast(evt.title, evt.message, evt.severity);
      addNotificationRecord(evt.title, evt.message, evt.severity);
    });
  }

  // Also check active tasks count
  const t = await api('/api/automation/active', {}, 'GET');
  if (t.ok && t.active_tasks) {
    const indicator = document.getElementById('taskIndicator');
    const cnt = t.active_tasks.length;
    if (cnt > 0) {
      indicator.classList.remove('hidden');
      document.getElementById('taskCount').textContent = `${cnt} task${cnt > 1 ? 's' : ''}`;
    } else {
      indicator.classList.add('hidden');
    }
  }
}

// ================= PAGE 2: WIRELESS LINK =================
const QrPairState = {
  sessionId: null,
  pollTimer: null,
  lastState: 'idle'
};

function switchPairMode(mode) {
  const codePanel = document.getElementById('pairModeCode');
  const qrPanel = document.getElementById('pairModeQr');
  const tabCode = document.getElementById('pairTabCode');
  const tabQr = document.getElementById('pairTabQr');
  if (!codePanel || !qrPanel) return;

  const isQr = mode === 'qr';
  codePanel.classList.toggle('hidden', isQr);
  qrPanel.classList.toggle('hidden', !isQr);
  tabCode.classList.toggle('active', !isQr);
  tabQr.classList.toggle('active', isQr);
  tabCode.setAttribute('aria-selected', String(!isQr));
  tabQr.setAttribute('aria-selected', String(isQr));

  if (!isQr && QrPairState.sessionId && (QrPairState.lastState === 'waiting' || QrPairState.lastState === 'pairing')) {
    cancelQrPairing();
  }
}

function stopQrPolling() {
  if (QrPairState.pollTimer) {
    clearInterval(QrPairState.pollTimer);
    QrPairState.pollTimer = null;
  }
}

function renderQrPairSession(session) {
  if (!session) return;
  const box = document.getElementById('qrPairBox');
  const img = document.getElementById('qrPairImage');
  const placeholder = document.getElementById('qrPairPlaceholder');
  const badge = document.getElementById('qrPairStateBadge');
  const timer = document.getElementById('qrPairCountdown');
  const text = document.getElementById('qrPairStatusText');
  const startBtn = document.getElementById('qrPairStartBtn');
  const cancelBtn = document.getElementById('qrPairCancelBtn');

  const state = session.state || 'idle';
  QrPairState.lastState = state;

  if (session.svg_data_uri && state !== 'idle') {
    img.src = session.svg_data_uri;
    img.classList.remove('hidden');
    placeholder.classList.add('hidden');
    box.classList.add('has-qr');
  } else {
    img.classList.add('hidden');
    img.removeAttribute('src');
    placeholder.classList.remove('hidden');
    box.classList.remove('has-qr');
  }

  const badgeMap = {
    idle: { label: 'Idle', cls: 'badge' },
    waiting: { label: 'Waiting for Scan', cls: 'badge blue' },
    pairing: { label: 'Pairing…', cls: 'badge blue' },
    paired: { label: 'Paired', cls: 'badge green' },
    connected: { label: 'Paired & Connected', cls: 'badge green' },
    failed: { label: 'Failed', cls: 'badge red' },
    expired: { label: 'Expired', cls: 'badge' },
    cancelled: { label: 'Cancelled', cls: 'badge' }
  };
  const info = badgeMap[state] || badgeMap.idle;
  badge.className = info.cls;
  badge.textContent = info.label;

  if (state === 'waiting' && typeof session.expires_in === 'number' && session.expires_in > 0) {
    timer.textContent = `${session.expires_in}s left`;
    timer.classList.remove('hidden');
  } else {
    timer.classList.add('hidden');
    timer.textContent = '';
  }

  text.textContent = session.error ? `${session.message || 'Pairing failed.'} (${session.error})` : (session.message || '');

  const isActive = state === 'waiting' || state === 'pairing';
  cancelBtn.classList.toggle('hidden', !isActive);
  startBtn.textContent = isActive ? 'Refresh QR Code' : 'Generate QR Code';
}

async function startQrPairing() {
  stopQrPolling();
  showToast('Generating QR…', 'Starting wireless debugging QR pairing session…', 'info');
  const res = await api('/api/pair/qr/start', {});
  if (!res.ok || !res.session) {
    showToast('QR Pairing Error', res.error || 'Failed to generate QR code.', 'error');
    return;
  }
  QrPairState.sessionId = res.session.session_id;
  renderQrPairSession(res.session);

  QrPairState.pollTimer = setInterval(pollQrPairingStatus, 1200);
}

async function pollQrPairingStatus() {
  if (!QrPairState.sessionId) {
    stopQrPolling();
    return;
  }
  const prevState = QrPairState.lastState;
  const res = await api(`/api/pair/qr/status?session_id=${encodeURIComponent(QrPairState.sessionId)}`, {}, 'GET');
  if (!res.ok || !res.session) return;

  const s = res.session;
  renderQrPairSession(s);

  if (s.state === 'connected' && prevState !== 'connected') {
    stopQrPolling();
    setConsoleOutput('QR Wireless Pair', s.output || s.message, '', res, 'SUCCEEDED', 0);
    showToast('Paired & Connected', s.message, 'success');
    refreshFullStatus();
  } else if (s.state === 'paired' && prevState !== 'paired') {
    setConsoleOutput('QR Wireless Pair', s.output || s.message, '', res, 'SUCCEEDED', 0);
    showToast('Device Paired', s.message, 'success');
    refreshFullStatus();
  } else if (s.state === 'failed' || s.state === 'expired' || s.state === 'cancelled' || s.state === 'idle') {
    stopQrPolling();
    if (s.state === 'failed') {
      setConsoleOutput('QR Wireless Pair', '', s.error || s.message, res, 'FAILED', 0);
      showToast('QR Pairing Failed', s.error || s.message, 'error');
    }
  }
}

async function cancelQrPairing() {
  stopQrPolling();
  const sid = QrPairState.sessionId;
  QrPairState.sessionId = null;
  const res = await api('/api/pair/qr/cancel', sid ? { session_id: sid } : {});
  if (res.ok && res.session) {
    renderQrPairSession(res.session);
  }
}

async function submitPairing() {
  const host = val('pairHost');
  const port = val('pairPort');
  const code = val('pairCode');

  if (!host || !port || !code) {
    showToast('Missing Fields', 'Host IP, Port, and 6-digit Code are required.', 'warning');
    return;
  }

  showToast('Pairing…', 'Sending pairing request to device…', 'info');
  const res = await api('/api/pair', { host, port, code });
  // Always clear pairing code from UI immediately
  document.getElementById('pairCode').value = '';

  if (res.ok) {
    setConsoleOutput('Wireless Pair', res.result, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Pairing Succeeded', 'Device paired successfully. Now connect on debugging port.', 'success');
  } else {
    setConsoleOutput('Wireless Pair', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Pairing Failed', res.error, 'error');
  }
  refreshFullStatus();
}

async function submitConnect() {
  const host = val('debugHost');
  const port = val('debugPort');
  if (!host || !port) {
    showToast('Missing Fields', 'Debugging IP and Port are required.', 'warning');
    return;
  }

  showToast('Connecting…', `Establishing session with ${host}:${port}`, 'info');
  const res = await api('/api/connect', { host, port });

  if (res.ok) {
    setConsoleOutput('Wireless Connect', res.result, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Session Connected', res.result, 'success');
  } else {
    setConsoleOutput('Wireless Connect', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Connect Failed', res.error, 'error');
  }
  refreshFullStatus();
}

async function disconnectActiveDevice() {
  confirmAction('Disconnect Session', 'Disconnect active ADB connection from phone?', async () => {
    const res = await api('/api/disconnect', { serial: State.activeSerial });
    if (res.ok) {
      setConsoleOutput('Disconnect', res.result, '', res, 'SUCCEEDED', res.duration_ms);
      showToast('Disconnected', res.result, 'info');
    } else {
      setConsoleOutput('Disconnect', '', res.error, res, 'FAILED', res.duration_ms);
    }
    refreshFullStatus();
  });
}

async function restartAdbServer() {
  confirmAction('Restart Local ADB Daemon', 'Restart local ADB server? Active sessions will disconnect.', async () => {
    showToast('Restarting ADB…', 'Killing and restarting local ADB daemon…', 'info');
    const res = await api('/api/restart-adb', {});
    if (res.ok) {
      setConsoleOutput('Restart ADB', res.result, '', res, 'SUCCEEDED', res.duration_ms);
      showToast('ADB Restarted', 'Daemon is ready.', 'success');
    } else {
      setConsoleOutput('Restart ADB', '', res.error, res, 'FAILED', res.duration_ms);
      showToast('Restart Failed', res.error, 'error');
    }
    refreshFullStatus();
  });
}

async function refreshDevicesList() {
  const res = await api('/api/devices/list', {}, 'GET');
  const profRes = await api('/api/devices/profiles', {}, 'GET');
  const profiles = profRes.profiles || [];
  const tbody = document.getElementById('devicesTableBody');

  if (!res.ok || !res.devices || res.devices.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center muted">No devices currently detected by ADB.</td></tr>';
    return;
  }

  tbody.innerHTML = res.devices.map(d => {
    const p = profiles.find(x => x.serial === d.serial) || {};
    return `
      <tr>
        <td class="mono font-bold">${esc(d.serial)}</td>
        <td><span class="status-badge ${d.state === 'device' ? 'online' : 'offline'}">${esc(d.state)}</span></td>
        <td>${esc(d.model || '—')}</td>
        <td>
          <input type="text" class="form-input form-input-sm" value="${esc(p.nickname || '')}" placeholder="Set nickname" onchange="updateProfileNickname('${esc(d.serial)}', this.value)">
        </td>
        <td>${esc(p.last_connected_at || 'Recently')}</td>
        <td>
          <button class="btn btn-secondary btn-sm" onclick="selectSpecificDevice('${esc(d.serial)}')">Target</button>
          <button class="btn btn-danger btn-sm" onclick="disconnectDeviceSerial('${esc(d.serial)}')">Disconnect</button>
        </td>
      </tr>
    `;
  }).join('');
}

async function updateProfileNickname(serial, nickname) {
  await api('/api/devices/profile', { serial, nickname });
  showToast('Profile Saved', `Nickname updated for ${serial}`, 'info');
}

async function disconnectDeviceSerial(serial) {
  await api('/api/disconnect', { serial });
  refreshFullStatus();
  refreshDevicesList();
}

// ================= PAGE 3: DEVICE EXPLORER =================
async function refreshDetailedInfo() {
  showToast('Snapshot', 'Retrieving hardware properties and telemetry…', 'info');
  const res = await api('/api/info', { serial: State.activeSerial });
  if (!res.ok) {
    setConsoleOutput('Device Info', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  const info = res.result;
  setConsoleOutput('Device Snapshot', JSON.stringify(info, null, 2), '', info, 'SUCCEEDED', res.duration_ms);

  document.getElementById('expModel').textContent = info.model || '—';
  document.getElementById('expManufacturer').textContent = info.manufacturer || '—';
  document.getElementById('expBrand').textContent = info.brand || '—';
  document.getElementById('expCpu').textContent = info.cpu_abi || '—';
  document.getElementById('expFingerprint').textContent = info.fingerprint || '—';

  document.getElementById('expRelease').textContent = `Android ${info.android_version || '—'}`;
  document.getElementById('expSdk').textContent = info.sdk_version || '—';
  document.getElementById('expPatch').textContent = info.security_patch || '—';
  document.getElementById('expUptime').textContent = info.uptime || '—';
  document.getElementById('expUserApps').textContent = `${info.user_packages_count || 0} applications`;

  const b = info.battery || {};
  document.getElementById('expBattPct').textContent = b.percentage !== undefined ? `${b.percentage}%` : '—';
  document.getElementById('expBattStatus').textContent = b.status || '—';
  document.getElementById('expBattHealth').textContent = b.health || '—';
  document.getElementById('expBattVolt').textContent = b.voltage || '—';
  document.getElementById('expBattTemp').textContent = b.temperature_c || '—';

  document.getElementById('expScreenRes').textContent = info.screen_resolution || '—';
  document.getElementById('expScreenDensity').textContent = info.screen_density || '—';
  const m = info.memory || {};
  document.getElementById('expMemTotal').textContent = m.total || '—';
  document.getElementById('expMemFree').textContent = m.free || '—';
  document.getElementById('expMemAvail').textContent = m.available || '—';

  const tbody = document.getElementById('expStorageBody');
  const partitions = info.storage || [];
  if (partitions.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center muted">No partition metrics returned.</td></tr>';
  } else {
    tbody.innerHTML = partitions.map(p => `
      <tr>
        <td class="mono">${esc(p.filesystem)}</td>
        <td>${esc(p.size)}</td>
        <td>${esc(p.used)}</td>
        <td>${esc(p.avail)}</td>
        <td><span class="badge ${parseInt(p.use_pct) > 85 ? 'red' : 'blue'}">${esc(p.use_pct)}</span></td>
        <td class="mono">${esc(p.mounted_on)}</td>
      </tr>
    `).join('');
  }
}

async function exportDeviceSnapshot() {
  const res = await api('/api/info', { serial: State.activeSerial });
  if (res.ok) {
    const exp = await api('/api/export', { type: 'diagnostics', format: 'json', report: res.result });
    if (exp.ok && exp.export) {
      window.open(exp.export.download_url, '_blank');
      showToast('Exported', 'Device snapshot exported to JSON file.', 'success');
    }
  }
}

// ================= PAGE 4: APPLICATIONS =================
async function loadPackages() {
  showToast('Reading Packages', 'Loading installed package list…', 'info');
  const res = await api('/api/apps', { serial: State.activeSerial, filter: State.currentAppFilter });
  if (!res.ok) {
    setConsoleOutput('List Packages', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  State.installedPackages = res.result.packages || [];
  document.getElementById('appCountLabel').textContent = `Installed Packages (${State.installedPackages.length})`;
  renderAppsTable(State.installedPackages);
}

function filterAppsTable() {
  const query = val('appSearchInput').toLowerCase();
  const filtered = State.installedPackages.filter(p => p.toLowerCase().includes(query));
  renderAppsTable(filtered);
}

function switchAppFilter(f) {
  State.currentAppFilter = f;
  document.querySelectorAll('.filter-tabs .tab-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.filter === f);
  });
  loadPackages();
}

function renderAppsTable(packages) {
  const tbody = document.getElementById('appsTableBody');
  if (packages.length === 0) {
    tbody.innerHTML = '<tr><td colspan="3" class="text-center muted">No packages match current query.</td></tr>';
    return;
  }

  tbody.innerHTML = packages.slice(0, 300).map(p => `
    <tr>
      <td class="mono font-bold">${esc(p)}</td>
      <td><span class="badge ${p.startsWith('com.android') || p.startsWith('com.google') ? 'purple' : 'blue'}">${p.startsWith('com.android') ? 'System' : '3rd-Party'}</span></td>
      <td>
        <button class="btn btn-secondary btn-sm" onclick="launchPackage('${esc(p)}')">Launch</button>
        <button class="btn btn-secondary btn-sm" onclick="inspectPackage('${esc(p)}')">Details</button>
        <button class="btn btn-danger btn-sm" onclick="forceStopPackage('${esc(p)}')">Force-Stop</button>
        <button class="btn btn-danger btn-sm" onclick="uninstallPackage('${esc(p)}')">Uninstall</button>
      </td>
    </tr>
  `).join('');
}

async function launchPackage(pkg) {
  const res = await api('/api/launch', { serial: State.activeSerial, package: pkg });
  if (res.ok) {
    setConsoleOutput(`Launch: ${pkg}`, res.result, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Launched', `Requested launch of ${pkg}`, 'success');
  } else {
    setConsoleOutput(`Launch: ${pkg}`, '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Launch Failed', res.error, 'error');
  }
}

async function forceStopPackage(pkg) {
  confirmAction('Force-Stop Application', `Force-stop ${pkg}? Any unsaved work in this app will be lost.`, async () => {
    const res = await api('/api/force-stop', { serial: State.activeSerial, package: pkg, confirm: true });
    if (res.ok) {
      setConsoleOutput(`Force-Stop: ${pkg}`, res.result, '', res, 'SUCCEEDED', res.duration_ms);
      showToast('Stopped', res.result, 'info');
    } else {
      setConsoleOutput(`Force-Stop: ${pkg}`, '', res.error, res, 'FAILED', res.duration_ms);
      showToast('Failed', res.error, 'error');
    }
  });
}

async function inspectPackage(pkg) {
  const res = await api('/api/apps/details', { serial: State.activeSerial, package: pkg });
  if (res.ok) {
    setConsoleOutput(`Details: ${pkg}`, JSON.stringify(res.result, null, 2), '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Inspection Ready', `View package details in console`, 'info');
  } else {
    setConsoleOutput(`Details: ${pkg}`, '', res.error, res, 'FAILED', res.duration_ms);
  }
}

async function uninstallPackage(pkg) {
  confirmAction('Uninstall Package', `Permanently uninstall ${pkg}? This removes the application and its local data.`, async () => {
    const res = await api('/api/uninstall', { serial: State.activeSerial, package: pkg, confirm: true });
    if (res.ok) {
      setConsoleOutput(`Uninstall: ${pkg}`, res.result.message || 'Uninstalled', '', res, 'SUCCEEDED', res.duration_ms);
      showToast('Uninstalled', `Removed ${pkg}`, 'success');
      loadPackages();
    } else {
      setConsoleOutput(`Uninstall: ${pkg}`, '', res.error, res, 'FAILED', res.duration_ms);
      showToast('Uninstall Failed', res.error, 'error');
    }
  });
}

function openInstallModal() {
  openModal('installModal');
}

async function submitInstallApk() {
  const path = val('installApkPath');
  const confirm = document.getElementById('installApkConfirm').checked;
  if (!path) {
    showToast('Missing Path', 'Please enter a valid local APK path.', 'warning');
    return;
  }
  if (!confirm) {
    showToast('Confirmation Required', 'Please check the verification checkbox.', 'warning');
    return;
  }

  closeModal('installModal');
  showToast('Installing APK…', 'Uploading and running package manager on phone…', 'info');
  const res = await api('/api/install', { serial: State.activeSerial, path, confirm: true });
  if (res.ok) {
    setConsoleOutput('Install APK', res.result.message || 'Installed', '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Installation Complete', res.result.message, 'success');
    loadPackages();
  } else {
    setConsoleOutput('Install APK', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Installation Failed', res.error, 'error');
  }
}

async function exportPackageList() {
  const res = await api('/api/export', { type: 'packages', format: 'txt', packages: State.installedPackages });
  if (res.ok && res.export) {
    window.open(res.export.download_url, '_blank');
    showToast('Exported', 'Saved package list to downloads.', 'success');
  }
}

async function launchSettingsScreen() {
  const page = val('quickSettingsSelect');
  const res = await api('/api/settings', { serial: State.activeSerial, page });
  if (res.ok) {
    setConsoleOutput(`Open Settings: ${page}`, res.result, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Settings Opened', `Opened ${page} settings on phone.`, 'info');
  } else {
    setConsoleOutput(`Open Settings: ${page}`, '', res.error, res, 'FAILED', res.duration_ms);
  }
}

// ================= PAGE 5: FILE MANAGER =================
async function loadDirectory(path) {
  State.currentFilePath = path;
  document.getElementById('currentFilePath').textContent = path;
  const res = await api('/api/files/list', { serial: State.activeSerial, path });

  if (!res.ok) {
    setConsoleOutput('List Directory', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  const data = res.result;
  const entries = data.entries || [];
  const tbody = document.getElementById('filesTableBody');

  document.getElementById('fileUpBtn').disabled = !data.can_go_up;

  if (entries.length === 0) {
    tbody.innerHTML = '<tr><td colspan="5" class="text-center muted">Directory is empty.</td></tr>';
    return;
  }

  tbody.innerHTML = entries.map(item => `
    <tr class="${item.is_dir ? 'clickable-row' : ''}">
      <td onclick="${item.is_dir ? `loadDirectory('${esc(item.path)}')` : ''}">
        <span class="file-icon">${item.is_dir ? '📁' : '📄'}</span>
        <span class="font-bold">${esc(item.name)}</span>
      </td>
      <td class="mono small-text">${esc(item.permissions)}</td>
      <td>${esc(item.size_human)}</td>
      <td>${esc(item.modified)}</td>
      <td>
        ${!item.is_dir ? `<button class="btn btn-secondary btn-sm" onclick="pullRemoteFile('${esc(item.path)}')">Pull to PC</button>` : ''}
        <button class="btn btn-secondary btn-sm" onclick="promptRenameFile('${esc(item.path)}', '${esc(item.name)}')">Rename</button>
        <button class="btn btn-danger btn-sm" onclick="deleteRemoteFile('${esc(item.path)}')">Delete</button>
      </td>
    </tr>
  `).join('');
}

function refreshDirectory() {
  loadDirectory(State.currentFilePath);
}

function navigateFileUp() {
  const parts = State.currentFilePath.split('/').filter(Boolean);
  if (parts.length > 1) {
    parts.pop();
    loadDirectory('/' + parts.join('/'));
  }
}

async function pullRemoteFile(remotePath) {
  showToast('Pulling File…', `Copying ${remotePath} to laptop…`, 'info');
  const res = await api('/api/files/pull', { serial: State.activeSerial, path: remotePath });
  if (res.ok) {
    setConsoleOutput(`Pull File`, res.result.message, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Download Ready', res.result.message, 'success');
  } else {
    setConsoleOutput(`Pull File`, '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Pull Failed', res.error, 'error');
  }
}

function openPushFileModal() {
  document.getElementById('pushRemotePath').value = State.currentFilePath + '/';
  openModal('pushModal');
}

async function submitPushFile() {
  const local = val('pushLocalPath');
  const remote = val('pushRemotePath');
  if (!local) {
    showToast('Missing Path', 'Local file path is required.', 'warning');
    return;
  }

  closeModal('pushModal');
  showToast('Pushing File…', 'Sending file to phone…', 'info');
  const res = await api('/api/files/push', { serial: State.activeSerial, local, remote });
  if (res.ok) {
    setConsoleOutput('Push File', res.result.message, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Push Complete', res.result.message, 'success');
    refreshDirectory();
  } else {
    setConsoleOutput('Push File', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Push Failed', res.error, 'error');
  }
}

function openNewFolderPrompt() {
  const name = window.prompt('Enter new folder name:');
  if (!name) return;
  const target = State.currentFilePath + '/' + name.trim();
  api('/api/files/mkdir', { serial: State.activeSerial, path: target }).then(res => {
    if (res.ok) {
      showToast('Created', `Directory created: ${name}`, 'success');
      refreshDirectory();
    } else {
      showToast('Failed', res.error, 'error');
    }
  });
}

function promptRenameFile(oldPath, oldName) {
  const newName = window.prompt('Enter new name:', oldName);
  if (!newName || newName === oldName) return;
  api('/api/files/rename', { serial: State.activeSerial, old_path: oldPath, new_name: newName.trim() }).then(res => {
    if (res.ok) {
      showToast('Renamed', `Renamed to ${newName}`, 'success');
      refreshDirectory();
    } else {
      showToast('Rename Failed', res.error, 'error');
    }
  });
}

function deleteRemoteFile(remotePath) {
  confirmAction('Delete File or Folder', `Permanently delete ${remotePath} from device storage?`, async () => {
    const res = await api('/api/files/delete', { serial: State.activeSerial, path: remotePath, confirm: true });
    if (res.ok) {
      showToast('Deleted', `Removed ${remotePath}`, 'info');
      refreshDirectory();
    } else {
      showToast('Delete Failed', res.error, 'error');
    }
  });
}

// ================= PAGE 6: SCREEN CAPTURE & RECORDING =================
async function takeScreenshot() {
  showToast('Capturing…', 'Snapping screen and pulling to PC…', 'info');
  const res = await api('/api/screenshot', { serial: State.activeSerial });
  if (res.ok) {
    setConsoleOutput('Screenshot', `Saved to ${res.result.filepath}`, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Captured', res.result.filename, 'success');
    loadCapturesList();
  } else {
    setConsoleOutput('Screenshot', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Capture Failed', res.error, 'error');
  }
}

async function startScreenRecording() {
  const sec = parseInt(val('recordSeconds') || '30');
  confirmAction('Start Screen Recording', `Record device screen for ${sec} seconds? Video will be pulled upon completion.`, async () => {
    showToast('Recording Started', `Capturing phone screen for ${sec}s…`, 'info');
    const res = await api('/api/record', { serial: State.activeSerial, seconds: sec });
    if (res.ok) {
      setConsoleOutput('Recording', `Saved to ${res.result.filepath}`, '', res, 'SUCCEEDED', res.duration_ms);
      showToast('Recording Finished', res.result.filename, 'success');
      loadCapturesList();
    } else {
      setConsoleOutput('Recording', '', res.error, res, 'FAILED', res.duration_ms);
      showToast('Recording Failed', res.error, 'error');
    }
  });
}

async function loadCapturesList() {
  const res = await api('/api/captures/list', {}, 'GET');
  const gallery = document.getElementById('capturesGallery');
  if (!res.ok || !res.captures || res.captures.length === 0) {
    gallery.innerHTML = '<div class="empty-state">No screenshots or recordings in local storage yet.</div>';
    return;
  }

  gallery.innerHTML = res.captures.map(c => `
    <div class="capture-card">
      <div class="capture-preview">
        ${c.capture_type === 'screenshot' && c.view_url ? 
          `<img src="${c.view_url}" alt="${esc(c.filename)}">` : 
          `<div class="mono small-text muted">VIDEO · ${c.duration_seconds}s</div>`}
      </div>
      <div class="capture-info">
        <div class="capture-filename" title="${esc(c.filename)}">${esc(c.filename)}</div>
        <div class="capture-meta">${(c.filesize / 1024).toFixed(1)} KB · ${esc(c.created_at)}</div>
      </div>
      <div class="capture-actions">
        ${c.view_url ? `<a href="${c.view_url}" target="_blank" class="btn btn-secondary btn-sm">View</a>` : ''}
        ${c.download_url ? `<a href="${c.download_url}" class="btn btn-secondary btn-sm">Download</a>` : ''}
        <button class="btn btn-danger btn-sm" onclick="deleteCaptureItem('${esc(c.id)}')">Delete</button>
      </div>
    </div>
  `).join('');
}

async function deleteCaptureItem(cid) {
  confirmAction('Delete Capture', 'Delete this screenshot/recording from local storage?', async () => {
    const res = await api(`/api/captures/${cid}`, {}, 'DELETE');
    if (res.ok) {
      showToast('Deleted', 'Capture file deleted.', 'info');
      loadCapturesList();
    } else {
      showToast('Failed', res.error, 'error');
    }
  });
}

// ================= PAGE 7: DIAGNOSTICS =================
async function runDiagnosticsCheck() {
  showToast('Diagnostics', 'Executing full health checklist…', 'info');
  const res = await api('/api/diagnostics/run', { serial: State.activeSerial });
  if (!res.ok) {
    setConsoleOutput('Diagnostics', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  const rep = res.result;
  setConsoleOutput('Diagnostics Report', JSON.stringify(rep, null, 2), '', rep, 'SUCCEEDED', res.duration_ms);
  document.getElementById('diagnosticTimestamp').textContent = rep.timestamp || 'Just now';

  const list = document.getElementById('diagnosticChecksList');
  list.innerHTML = (rep.checks || []).map(c => `
    <div class="feed-item" style="cursor: default;">
      <div class="feed-status ${c.status === 'PASS' ? 'ok' : 'err'}"></div>
      <div class="feed-content">
        <div class="feed-title">${esc(c.check)} · <span class="badge ${c.status === 'PASS' ? 'green' : (c.status === 'WARN' ? 'amber' : 'red')}">${c.status}</span></div>
        <div class="feed-detail" style="white-space: normal; margin-top: 2px;">${esc(c.summary)}</div>
        ${c.details ? `<div class="mono small-text muted" style="margin-top: 4px;">${esc(c.details)}</div>` : ''}
        ${c.recovery ? `<div class="notice-box info" style="margin-top: 6px; padding: 6px 10px; font-size: 11px;"><strong>Recommendation:</strong> ${esc(c.recovery)}</div>` : ''}
      </div>
    </div>
  `).join('');
}

async function runTcpProbe() {
  const host = val('tcpHostInput');
  const port = val('tcpPortInput');
  if (!host || !port) {
    showToast('Missing Fields', 'Target IP and port required.', 'warning');
    return;
  }

  const res = await api('/api/tcp-check', { host, port });
  if (res.ok) {
    setConsoleOutput('TCP Probe', res.result.message, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('TCP Probe Succeeded', res.result.message, 'success');
  } else {
    setConsoleOutput('TCP Probe', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('TCP Probe Failed', res.error, 'error');
  }
}

// ================= PAGE 8: LOGCAT =================
let logcatRead = 0;
let logcatCapture = null;

async function readLogcatStream() {
  const serial = State.activeSerial;
  const read = ++logcatRead;
  logcatCapture = null;
  const limit = parseInt(val('logLimitSelect') || '250');
  const level = val('logLevelSelect');
  const tag = val('logTagInput');
  const query = val('logQueryInput');

  showToast('Streaming Logcat', `Reading ${limit} lines…`, 'info');
  const res = await api('/api/logcat', {
    serial,
    limit,
    level,
    tag,
    query
  });
  if (read !== logcatRead || serial !== State.activeSerial) return;

  if (!res.ok) {
    setConsoleOutput('Read Logcat', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  const entries = res.result.entries || [];
  const formatted = entries.filter(entry => entry.time).map(entry =>
    `${entry.time} ${entry.pid} ${entry.tid} ${entry.level} ${entry.tag}: ${entry.message}`
  );
  if (formatted.length) logcatCapture = { serial, text: formatted.join('\n') + '\n' };
  const truncation = res.result.truncated ? 'Capture reached the output limit. The final partial line was dropped.' : '';
  setConsoleOutput('Logcat', `Read ${entries.length} logcat lines`, truncation, res.result.raw, 'SUCCEEDED', res.duration_ms);

  document.getElementById('logcatCountBadge').textContent = `${entries.length} lines`;
  const terminal = document.getElementById('logcatTerminal');

  if (entries.length === 0) {
    terminal.innerHTML = '<div class="logcat-empty">No log lines matched the criteria.</div>';
    return;
  }

  terminal.innerHTML = entries.map(l => `
    <div class="log-line lvl-${l.level}">
      <span class="log-time">${esc(l.time)}</span>
      <span class="log-pid">${esc(l.pid)}</span>
      <span class="log-level ${l.level}">${esc(l.level)}</span>
      <span class="log-tag">${esc(l.tag)}</span>
      <span class="log-msg">${esc(l.message)}</span>
    </div>
  `).join('');
  terminal.scrollTop = terminal.scrollHeight;
}

async function clearLogcatBuffer() {
  const serial = State.activeSerial;
  const read = logcatRead;
  const res = await api('/api/logcat/clear', { serial });
  if (res.ok && serial === State.activeSerial && read === logcatRead) {
    logcatRead++;
    logcatCapture = null;
    showToast('Buffer Cleared', 'Logcat ring-buffer emptied.', 'info');
    document.getElementById('logcatTerminal').innerHTML = '<div class="logcat-empty">Buffer cleared. Click Read Buffer to inspect new lines.</div>';
  }
}

function exportLogcat() {
  if (!logcatCapture || logcatCapture.serial !== State.activeSerial) {
    showToast('No capture to export', 'Read a buffer with timestamped events for the selected device first.', 'info');
    return;
  }
  const blob = new Blob([logcatCapture.text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `logcat_${Date.now()}.log`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  showToast('Exported', 'Saved the filtered Logcat capture in threadtime format.', 'success');
}

// ================= PAGE 9: COMMAND PRESETS =================
async function loadCommandPresets() {
  const res = await api('/api/console/presets', {}, 'GET');
  const grid = document.getElementById('presetsGrid');
  if (!res.ok || !res.presets) return;

  grid.innerHTML = res.presets.map(p => `
    <div class="preset-card" onclick="executePreset('${esc(p.id)}', '${esc(p.name)}')">
      <div class="preset-title">
        <span>${esc(p.name)}</span>
        <span class="badge blue">${esc(p.category)}</span>
      </div>
      <div class="preset-desc">${esc(p.description)}</div>
      <div class="preset-command">adb shell ${esc(p.command_args.replace(/[\[\]"]/g, '').replace(/,/g, ' '))}</div>
    </div>
  `).join('');
}

async function executePreset(pid, name) {
  showToast('Executing Preset', name, 'info');
  const res = await api('/api/console/run', { serial: State.activeSerial, preset_id: pid });
  if (res.ok) {
    setConsoleOutput(`Preset: ${name}`, res.result, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Success', `${name} executed successfully.`, 'success');
  } else {
    setConsoleOutput(`Preset: ${name}`, '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Failed', res.error, 'error');
  }
}

async function runCustomCommand() {
  const cmd = val('customCommandInput');
  if (!cmd) return;

  showToast('Running Command', cmd, 'info');
  const res = await api('/api/console/run', { serial: State.activeSerial, command_str: cmd });
  if (res.ok) {
    setConsoleOutput(`Command: ${cmd}`, res.result, '', res, 'SUCCEEDED', res.duration_ms);
  } else {
    setConsoleOutput(`Command: ${cmd}`, '', res.error, res, 'FAILED', res.duration_ms);
  }
}

// ================= PAGE 10: AUTOMATION & TASKS =================
async function loadTaskDefinitions() {
  const res = await api('/api/automation/tasks', {}, 'GET');
  const grid = document.getElementById('taskDefsGrid');
  if (!res.ok || !res.tasks) return;

  grid.innerHTML = res.tasks.map(t => `
    <div class="task-card">
      <div class="preset-title">
        <span>${esc(t.name)}</span>
        <span class="badge purple">${esc(t.category)}</span>
      </div>
      <div class="preset-desc" style="margin: 6px 0;">${esc(t.description)}</div>
      <div class="button-row">
        <button class="btn btn-primary btn-sm" onclick="runTaskWorkflow('${esc(t.id)}', '${esc(t.name)}')">Run Workflow</button>
        <button class="btn btn-danger btn-sm" onclick="deleteTaskDefinition('${esc(t.id)}')">Delete</button>
      </div>
    </div>
  `).join('');
}

async function runTaskWorkflow(tid, name) {
  showToast('Starting Task', `Launched ${name} in background`, 'info');
  const res = await api('/api/automation/run', { serial: State.activeSerial, task_id: tid });
  if (res.ok) {
    showToast('Task Queued', `Run ID: ${res.run_id}`, 'success');
    loadActiveTasks();
  } else {
    showToast('Launch Failed', res.error, 'error');
  }
}

async function loadActiveTasks() {
  const res = await api('/api/automation/active', {}, 'GET');
  const container = document.getElementById('activeTasksList');
  if (!res.ok || !res.active_tasks || res.active_tasks.length === 0) {
    container.innerHTML = '<div class="empty-state">No background tasks currently running.</div>';
    return;
  }

  container.innerHTML = `
    <table class="data-table">
      <thead><tr><th>Task</th><th>Target</th><th>Running Time</th><th>Cancel</th></tr></thead>
      <tbody>
        ${res.active_tasks.map(t => `
          <tr>
            <td class="font-bold">${esc(t.name)}</td>
            <td>${esc(t.target_device || '—')}</td>
            <td>${t.duration_seconds}s</td>
            <td><button class="btn btn-danger btn-sm" onclick="cancelRunningTask('${esc(t.run_id)}')">Cancel</button></td>
          </tr>
        `).join('')}
      </tbody>
    </table>
  `;
}

async function cancelRunningTask(runId) {
  const res = await api('/api/automation/cancel', { run_id: runId });
  if (res.ok) {
    showToast('Cancelled', 'Cancellation signal sent.', 'info');
    loadActiveTasks();
  }
}

async function loadTaskRuns() {
  const res = await api('/api/automation/runs', {}, 'GET');
  const tbody = document.getElementById('taskRunsTableBody');
  if (!res.ok || !res.runs || res.runs.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center muted">No past task runs recorded.</td></tr>';
    return;
  }

  tbody.innerHTML = res.runs.map(r => `
    <tr>
      <td class="font-bold">${esc(r.task_name)}</td>
      <td>${esc(r.target_device || '—')}</td>
      <td><span class="badge ${r.status === 'SUCCEEDED' ? 'green' : (r.status === 'RUNNING' ? 'blue' : 'red')}">${esc(r.status)}</span></td>
      <td>${esc(r.started_at ? r.started_at.slice(0, 19).replace('T', ' ') : '—')}</td>
      <td>${r.duration_ms}ms</td>
      <td>
        <button class="btn btn-secondary btn-sm" onclick="inspectTaskRun('${esc(r.id)}', '${esc(r.task_name)}', '${esc(r.output || '')}', '${esc(r.error || '')}')">Inspect Output</button>
      </td>
    </tr>
  `).join('');
}

function inspectTaskRun(id, name, output, error) {
  setConsoleOutput(`Workflow: ${name}`, output, error, null, error ? 'FAILED' : 'SUCCEEDED', 0);
  showToast('Output Loaded', name, 'info');
}

function openNewTaskModal() {
  openModal('newTaskModal');
}

async function submitNewTask() {
  const name = val('newTaskName');
  const desc = val('newTaskDesc');
  const category = val('newTaskCategory');
  const jsonStr = val('newTaskWorkflowJson');

  let workflow = [];
  try {
    workflow = JSON.parse(jsonStr);
  } catch (e) {
    showToast('Invalid JSON', 'Workflow steps must be a valid JSON array.', 'warning');
    return;
  }

  closeModal('newTaskModal');
  const res = await api('/api/automation/tasks', { name, description: desc, category, workflow });
  if (res.ok) {
    showToast('Task Created', name, 'success');
    loadTaskDefinitions();
  } else {
    showToast('Creation Failed', res.error, 'error');
  }
}

async function deleteTaskDefinition(tid) {
  confirmAction('Delete Task Workflow', 'Delete this reusable task definition?', async () => {
    const res = await api(`/api/automation/tasks/${tid}`, {}, 'DELETE');
    if (res.ok) {
      showToast('Deleted', 'Task definition deleted.', 'info');
      loadTaskDefinitions();
    }
  });
}

// ================= PAGE 11: ACTION HISTORY =================
let historyStatusFilter = '';

async function loadHistoryTable() {
  const query = val('historySearchInput');
  const res = await api(`/api/history/list?q=${encodeURIComponent(query)}&status=${encodeURIComponent(historyStatusFilter)}`, {}, 'GET');
  const tbody = document.getElementById('historyTableBody');

  if (!res.ok || !res.actions || res.actions.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="text-center muted">No matching action history found.</td></tr>';
    return;
  }

  tbody.innerHTML = res.actions.map(a => `
    <tr>
      <td class="font-bold">${esc(a.action_name)}</td>
      <td class="mono small-text">${esc(a.target_device || '—')}</td>
      <td><span class="badge ${a.status === 'SUCCEEDED' ? 'green' : (a.status === 'RUNNING' ? 'blue' : 'red')}">${esc(a.status)}</span></td>
      <td class="small-text">${esc(a.start_time ? a.start_time.slice(0, 19).replace('T', ' ') : '—')}</td>
      <td>${a.duration_ms}ms</td>
      <td>
        <button class="btn btn-secondary btn-sm" onclick="loadActionIntoConsole('${esc(a.id)}')">View Output</button>
      </td>
    </tr>
  `).join('');
}

function filterHistoryTable() {
  loadHistoryTable();
}

function filterHistoryStatus(st) {
  historyStatusFilter = st;
  document.querySelectorAll('[data-hfilter]').forEach(b => {
    b.classList.toggle('active', b.dataset.hfilter === st);
  });
  loadHistoryTable();
}

async function loadActionIntoConsole(actionId) {
  const res = await api(`/api/history/list?q=${encodeURIComponent(actionId)}`, {}, 'GET');
  if (res.ok && res.actions && res.actions.length > 0) {
    const a = res.actions[0];
    setConsoleOutput(a.action_name, a.stdout || a.result, a.stderr || a.error_details, a, a.status, a.duration_ms);
    showToast('Loaded into Console', a.action_name, 'info');
  }
}

async function clearHistoryWithPrompt() {
  confirmAction('Clear Action History', 'Permanently delete all stored action history records?', async () => {
    const res = await api('/api/history/clear', { confirm: true });
    if (res.ok) {
      showToast('Cleared', res.message, 'info');
      loadHistoryTable();
      refreshFullStatus();
    }
  });
}

async function exportHistory(format) {
  const res = await api('/api/export', { type: 'actions', format });
  if (res.ok && res.export) {
    window.open(res.export.download_url, '_blank');
    showToast('Exported', `Saved history to ${format.toUpperCase()}`, 'success');
  }
}

// ================= PAGE 12: SETTINGS & HEALTH =================
async function loadSettingsForm() {
  const res = await api('/api/settings/all', {}, 'GET');
  if (res.ok && res.settings) {
    const s = res.settings;
    if (s.adb_path) document.getElementById('settingAdbPath').value = s.adb_path;
    if (s.command_timeout_seconds) document.getElementById('settingTimeout').value = s.command_timeout_seconds;
    if (s.output_limit_chars) document.getElementById('settingOutputLimit').value = s.output_limit_chars;
    if (s.download_dir) document.getElementById('settingDownloadDir').value = s.download_dir;
    if (s.capture_dir) document.getElementById('settingCaptureDir').value = s.capture_dir;
  }
}

async function saveSettingsForm() {
  const data = {
    adb_path: val('settingAdbPath'),
    command_timeout_seconds: parseInt(val('settingTimeout')),
    output_limit_chars: parseInt(val('settingOutputLimit')),
    download_dir: val('settingDownloadDir'),
    capture_dir: val('settingCaptureDir')
  };

  const res = await api('/api/settings/save', data);
  if (res.ok) {
    showToast('Settings Saved', 'Configuration updated successfully.', 'success');
    refreshFullStatus();
  } else {
    showToast('Save Failed', res.error, 'error');
  }
}

async function loadSystemHealth() {
  const res = await api('/api/system/health', {}, 'GET');
  if (res.ok) {
    document.getElementById('healthPython').textContent = res.python_version || '—';
    document.getElementById('healthOs').textContent = res.os_platform || '—';
    document.getElementById('healthAdbExe').textContent = res.adb_status?.executable || 'Missing';
    document.getElementById('healthDbSize').textContent = `${(res.database_size_bytes / 1024).toFixed(1)} KB`;
    document.getElementById('healthActionsCount').textContent = res.action_stats?.total || 0;
  }
}

// ================= QUICK WRAPPERS =================
async function quickAction(endpoint) {
  showToast('Executing…', endpoint, 'info');
  const res = await api(endpoint, { serial: State.activeSerial });
  if (res.ok) {
    setConsoleOutput(endpoint, typeof res.result === 'string' ? res.result : JSON.stringify(res.result, null, 2), '', res, 'SUCCEEDED', res.duration_ms);
  } else {
    setConsoleOutput(endpoint, '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Failed', res.error, 'error');
  }
}

// Helper utilities
function val(id) {
  const el = document.getElementById(id);
  return el ? el.value.trim() : '';
}

function esc(str) {
  return String(str || '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
  }[c]));
}

// ================= INTERACTIVE TERMINAL (TERMUX) =================
function initTerminal() {
  const input = document.getElementById('termInput');
  if (!input) return;

  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      submitTerminalCommand();
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      navigateTerminalHistory(-1);
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      navigateTerminalHistory(1);
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') {
      e.preventDefault();
      clearTerminalScreen();
    }
  });

  updateTerminalPrompt();
}

function updateTerminalPrompt() {
  const promptLabel = document.getElementById('termPromptLabel');
  const cwdPill = document.getElementById('termCwdPill');
  const devPill = document.getElementById('termDevicePill');
  const winTitle = document.getElementById('termWindowTitle');

  const user = State.terminalActiveUser || 'shell';
  const cwd = State.terminalCwd || '/sdcard';
  const target = State.activeSerial || 'None';

  if (promptLabel) promptLabel.textContent = `${user}@android:${cwd} $`;
  if (cwdPill) cwdPill.textContent = `CWD: ${cwd}`;
  if (devPill) devPill.textContent = `TARGET: ${target}`;
  if (winTitle) winTitle.textContent = `${user}@android · ${cwd}`;
}

function focusTerminalInput() {
  const input = document.getElementById('termInput');
  if (input) input.focus();
  updateTerminalPrompt();
}

async function submitTerminalCommand() {
  const input = document.getElementById('termInput');
  if (!input) return;
  const cmd = input.value.trim();
  if (!cmd) return;

  // Add to history
  State.terminalHistory.push(cmd);
  State.terminalHistoryIndex = State.terminalHistory.length;
  input.value = '';

  await executeTerminalCmd(cmd);
}

function sendQuickTermCmd(cmd) {
  const input = document.getElementById('termInput');
  if (input) {
    input.value = cmd;
    submitTerminalCommand();
  }
}

async function executeTerminalCmd(cmd) {
  const historyLines = document.getElementById('termHistoryLines');
  const user = State.terminalActiveUser || 'shell';
  const cwd = State.terminalCwd || '/sdcard';
  const timeStr = new Date().toLocaleTimeString();

  // Create entry in terminal history
  const entry = document.createElement('div');
  entry.className = 'term-entry';
  entry.innerHTML = `
    <div class="term-cmd-line">
      <span class="term-prompt-prefix">${esc(user)}@android:${esc(cwd)} $</span>
      <span class="term-cmd-text">${esc(cmd)}</span>
      <span class="term-meta-tag">${timeStr} · Running…</span>
    </div>
    <div class="term-output-box"><span class="spinner-ring" style="width: 10px; height: 10px; border-width: 1.5px; display: inline-block;"></span> Executing…</div>
  `;
  historyLines.appendChild(entry);
  scrollTerminalToBottom();

  const res = await api('/api/terminal/exec', {
    serial: State.activeSerial,
    command: cmd,
    cwd: State.terminalCwd
  });

  const outBox = entry.querySelector('.term-output-box');
  const metaTag = entry.querySelector('.term-meta-tag');

  if (res.ok) {
    const isSuccess = res.returncode === 0;
    outBox.className = `term-output-box ${isSuccess ? 'success' : 'error'}`;
    const outputText = res.stdout || res.stderr || (isSuccess ? '(Command completed with no output)' : `(Exited with code ${res.returncode})`);
    outBox.textContent = outputText;
    metaTag.textContent = `${timeStr} · ${res.duration_ms}ms · exit ${res.returncode}`;

    if (res.cwd) {
      State.terminalCwd = res.cwd;
      updateTerminalPrompt();
    }
  } else {
    outBox.className = 'term-output-box error';
    outBox.textContent = res.stderr || res.error || 'Execution failed';
    metaTag.textContent = `${timeStr} · failed`;
  }

  scrollTerminalToBottom();
  focusTerminalInput();
}

function navigateTerminalHistory(direction) {
  if (State.terminalHistory.length === 0) return;
  const input = document.getElementById('termInput');
  if (!input) return;

  State.terminalHistoryIndex += direction;
  if (State.terminalHistoryIndex < 0) {
    State.terminalHistoryIndex = 0;
  } else if (State.terminalHistoryIndex >= State.terminalHistory.length) {
    State.terminalHistoryIndex = State.terminalHistory.length;
    input.value = '';
    return;
  }

  input.value = State.terminalHistory[State.terminalHistoryIndex] || '';
  setTimeout(() => {
    input.selectionStart = input.selectionEnd = input.value.length;
  }, 0);
}

function scrollTerminalToBottom() {
  const screen = document.getElementById('termScreen');
  if (screen) {
    screen.scrollTop = screen.scrollHeight;
  }
}

function clearTerminalScreen() {
  const historyLines = document.getElementById('termHistoryLines');
  if (historyLines) {
    historyLines.innerHTML = '';
  }
  showToast('Terminal Cleared', 'Screen buffer emptied.', 'info');
  focusTerminalInput();
}

function resetTerminalCwd() {
  State.terminalCwd = '/sdcard';
  updateTerminalPrompt();
  showToast('CWD Reset', 'Working directory reset to /sdcard', 'info');
}

function copyTerminalText() {
  const screen = document.getElementById('termScreen');
  if (!screen) return;
  const text = screen.innerText;
  navigator.clipboard.writeText(text).then(() => {
    showToast('Copied', 'Terminal text copied to clipboard.', 'success');
  }).catch(() => {
    showToast('Copy Failed', 'Clipboard access denied', 'warning');
  });
}

function exportTerminalSession() {
  const screen = document.getElementById('termScreen');
  if (!screen) return;
  const text = screen.innerText;
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `terminal_session_${Date.now()}.txt`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Exported', 'Saved terminal session log.', 'success');
}

// ================= CAMERA & CCTV SENTINEL STUDIO =================
function initCctvPage() {
  updateCctvHudClock();
  updateCctvLensLabels();
  syncCctvPowerUi();
  syncCctvTelemetry();
}

function updateCctvLensLabels() {
  const select = document.getElementById('cctvCameraId');
  const badge = document.getElementById('cctvCamIdBadge');
  const hudTag = document.getElementById('cctvHudCamTag');
  if (!select) return;

  const isFront = select.value === '1';
  if (badge) badge.textContent = isFront ? 'CAMERA 1 (FRONT)' : 'CAMERA 0 (BACK)';
  if (hudTag) hudTag.textContent = isFront ? 'CAM 02 · FRONT' : 'CAM 01 · REAR';
}

function syncCctvPowerUi() {
  const btn = document.getElementById('cctvPowerOnBtn');
  const btnText = document.getElementById('cctvPowerOnBtnText');
  const statusBadge = document.getElementById('cctvSentinelStatus');
  const placeholder = document.getElementById('cctvPlaceholder');

  const isOn = !!State.cctvCameraOn;
  if (btn) {
    btn.className = isOn ? 'btn btn-danger' : 'btn btn-primary';
  }
  if (btnText) {
    btnText.textContent = isOn ? 'Off' : 'On';
  }
  if (statusBadge && !State.cctvSentinelTimer) {
    statusBadge.textContent = isOn ? 'STANDBY' : 'OFF';
    statusBadge.className = isOn ? 'badge green' : 'badge';
  }
  if (placeholder) {
    const title = placeholder.querySelector('.cctv-placeholder-title');
    const desc = placeholder.querySelector('.muted.small-text');
    if (title) title.textContent = isOn ? 'Camera Feed Standby' : 'CCTV Camera Off';
    if (desc) {
      desc.innerHTML = isOn
        ? 'Click "Snap Camera Photo" or start the "Automated CCTV Sentinel" to capture surveillance photos.'
        : 'Click <strong>"On"</strong> above to open the camera on your phone. It will not open automatically.';
    }
  }
}

async function toggleCctvCameraOn() {
  if (State.cctvCameraOn) {
    if (State.cctvSentinelTimer) {
      clearInterval(State.cctvSentinelTimer);
      State.cctvSentinelTimer = null;
      const startBtn = document.getElementById('startSentinelBtn');
      const startBtnText = document.getElementById('startSentinelBtnText');
      if (startBtn) startBtn.className = 'btn btn-primary btn-lg';
      if (startBtnText) startBtnText.textContent = 'Start CCTV Sentinel';
    }
    State.cctvCameraOn = false;
    syncCctvPowerUi();
    showToast('CCTV Off', 'CCTV camera mode turned off.', 'info');
    return;
  }

  const select = document.getElementById('cctvCameraId');
  const isFront = select && select.value === '1';
  const lens = isFront ? 'front' : 'rear';
  updateCctvLensLabels();

  showToast('Turning On CCTV…', `Opening ${isFront ? 'Front' : 'Rear'} camera on device…`, 'info');
  const res = await api('/api/camera/open', {
    serial: State.activeSerial,
    lens
  });
  if (res.ok) {
    State.cctvCameraOn = true;
    syncCctvPowerUi();
    setConsoleOutput('CCTV On', res.result?.message || `Opened ${lens} camera`, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('CCTV On', res.result?.message || 'Camera active', 'success');
  } else {
    setConsoleOutput('CCTV On', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('CCTV Failed', res.error || 'Could not open camera on device.', 'error');
  }
}

function updateCctvHudClock() {
  const el = document.getElementById('cctvHudTimestamp');
  if (el) {
    el.textContent = new Date().toISOString().replace('T', ' ').substring(0, 19) + ' UTC';
  }
}

async function updateCctvLensSelection() {
  const select = document.getElementById('cctvCameraId');
  if (!select) return;

  const isFront = select.value === '1';
  const name = isFront ? 'CAMERA 1 (FRONT)' : 'CAMERA 0 (BACK)';
  updateCctvLensLabels();

  // Do not auto-open the camera if CCTV has not been turned on
  if (!State.cctvCameraOn) {
    showToast('Lens Selected', `${name} selected. Click "On" to open the camera.`, 'info');
    return;
  }

  showToast('Switching Lens', `Aligning camera lens to ${isFront ? 'Front' : 'Rear'}…`, 'info');
  const res = await api('/api/camera/flip-lens', {
    serial: State.activeSerial,
    lens: isFront ? 'front' : 'rear'
  });
  if (res.ok) {
    showToast('Lens Ready', res.result?.message || name, 'success');
  }
}

async function cctvFlipLensNow() {
  const select = document.getElementById('cctvCameraId');
  const currentVal = select ? select.value : '0';
  const newVal = currentVal === '1' ? '0' : '1';
  if (select) select.value = newVal;
  await updateCctvLensSelection();
}

function syncCctvTelemetry(info) {
  const el = document.getElementById('cctvHudThermal');
  const badge = document.getElementById('cctvTelemetryBadge');
  
  const battery = info?.battery;
  const temp = battery?.temperature_c || '--';
  const level = (battery?.percentage !== undefined && battery?.percentage !== null) ? battery.percentage : '--';
  const status = battery?.status || 'Active';

  if (el) {
    el.textContent = `TEMP: ${temp} · BATT: ${level}% (${status})`;
  }
  if (badge) {
    badge.innerHTML = `<span>⚡ Temp: ${temp} · Batt: ${level}%</span>`;
  }
}

async function triggerCameraSnap() {
  const snapBtn = document.getElementById('snapPhotoBtn');
  if (snapBtn) snapBtn.disabled = true;

  const camId = val('cctvCameraId') || '0';
  const method = val('cctvCaptureMethod') || 'auto';

  showToast('Snapping Camera…', `Triggering lens ${camId}…`, 'info');
  updateCctvHudClock();

  const res = await api('/api/camera/snap', {
    serial: State.activeSerial,
    camera_id: camId,
    method: method
  });

  if (snapBtn) snapBtn.disabled = false;

  if (res.ok && res.result) {
    const item = res.result;
    setConsoleOutput('Camera Photo', `Captured photo ${item.filename} via ${item.method}`, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Photo Captured', item.filename, 'success');

    // Display image in CCTV Viewport
    const img = document.getElementById('cctvLiveImage');
    const placeholder = document.getElementById('cctvPlaceholder');
    const iframe = document.getElementById('cctvStreamFrame');

    if (img && item.view_url) {
      img.src = item.view_url + '?t=' + Date.now();
      img.classList.remove('hidden');
      if (placeholder) placeholder.classList.add('hidden');
      if (iframe) iframe.classList.add('hidden');
    }

    updateCctvHudClock();
    if (typeof loadCapturesList === 'function') loadCapturesList();
  } else {
    setConsoleOutput('Camera Snapshot', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Capture Failed', res.error, 'error');
  }
}

function toggleSentinelLoop() {
  const statusBadge = document.getElementById('cctvSentinelStatus');
  const btnText = document.getElementById('startSentinelBtnText');
  const btn = document.getElementById('startSentinelBtn');

  if (State.cctvSentinelTimer) {
    // Stop loop
    clearInterval(State.cctvSentinelTimer);
    State.cctvSentinelTimer = null;
    if (statusBadge) {
      statusBadge.textContent = 'STANDBY';
      statusBadge.className = 'badge green';
    }
    if (btnText) btnText.textContent = 'Start CCTV Sentinel';
    if (btn) btn.className = 'btn btn-danger';
    showToast('Sentinel Stopped', 'Surveillance loop stopped.', 'info');
  } else {
    // Start loop
    const sec = parseInt(val('cctvIntervalSelect') || '10');
    showToast('Sentinel Activated', `Capturing surveillance snapshot every ${sec}s…`, 'success');

    if (statusBadge) {
      statusBadge.textContent = `SENTINEL ACTIVE (${sec}s)`;
      statusBadge.className = 'badge red';
    }
    if (btnText) btnText.textContent = 'Stop CCTV Sentinel';
    if (btn) btn.className = 'btn btn-secondary';

    // Trigger immediate first snap
    triggerCameraSnap();

    // Set recurring timer
    State.cctvSentinelTimer = setInterval(() => {
      triggerCameraSnap();
    }, sec * 1000);
  }
}

async function toggleTorch() {
  const btn = document.getElementById('torchToggleBtn');
  State.torchActive = !State.torchActive;
  const stateStr = State.torchActive ? 'on' : 'off';

  showToast('Torch Command', `Setting flashlight ${stateStr.toUpperCase()}…`, 'info');
  const res = await api('/api/camera/torch', {
    serial: State.activeSerial,
    state: stateStr
  });

  if (res.ok) {
    setConsoleOutput('Torch', `Flashlight turned ${stateStr}`, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Torch ' + stateStr.toUpperCase(), res.result?.details || '', 'success');
    if (btn) {
      btn.textContent = State.torchActive ? 'Turn Torch OFF' : 'Turn Torch ON';
      btn.className = State.torchActive ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm';
    }
  } else {
    State.torchActive = !State.torchActive; // revert
    setConsoleOutput('Torch', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Torch Failed', res.error, 'error');
  }
}

async function toggleCctvPowerMode() {
  const btn = document.getElementById('cctvPowerModeBtn');
  State.cctvPowerModeActive = !State.cctvPowerModeActive;

  showToast('CCTV Power Mode', State.cctvPowerModeActive ? 'Enabling low heat sentinel mode…' : 'Restoring normal screen…', 'info');
  const res = await api('/api/camera/cctv-mode', {
    serial: State.activeSerial,
    enabled: State.cctvPowerModeActive
  });

  if (res.ok) {
    showToast('Power Mode', res.result?.message || 'Updated', 'success');
    setConsoleOutput('CCTV Power Mode', res.result?.message, '', res, 'SUCCEEDED', res.duration_ms);
    if (btn) {
      btn.textContent = State.cctvPowerModeActive ? 'Restore Normal Screen' : 'Enable Low Heat Mode';
      btn.className = State.cctvPowerModeActive ? 'btn btn-primary btn-sm' : 'btn btn-secondary btn-sm';
    }
  } else {
    State.cctvPowerModeActive = !State.cctvPowerModeActive;
    showToast('Power Mode Failed', res.error, 'error');
  }
}

async function sendScreenAction(action) {
  showToast('Screen Power', `Sending ${action.toUpperCase()}…`, 'info');
  const res = await api('/api/camera/screen', {
    serial: State.activeSerial,
    action: action
  });
  if (res.ok) {
    showToast('Screen ' + action.toUpperCase(), 'Command sent successfully', 'success');
  } else {
    showToast('Failed', res.error, 'error');
  }
}

async function triggerVibrate(ms) {
  showToast('Haptic Pulse', `Vibrating ${ms}ms…`, 'info');
  const res = await api('/api/camera/vibrate', {
    serial: State.activeSerial,
    duration_ms: ms
  });
  if (res.ok) {
    showToast('Vibrated', `Device vibrated for ${ms}ms`, 'success');
  } else {
    showToast('Failed', res.error, 'error');
  }
}

async function triggerTtsBroadcast() {
  const text = val('ttsInput');
  if (!text) return;

  showToast('Broadcasting Audio', text, 'info');
  const res = await api('/api/camera/tts', {
    serial: State.activeSerial,
    text: text
  });
  if (res.ok) {
    setConsoleOutput('Audio Broadcast', res.result?.message || text, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Voice Alert Sent', text, 'success');
  } else {
    setConsoleOutput('Audio Broadcast', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Broadcast Failed', res.error, 'error');
  }
}

async function triggerSoundAlert(soundType) {
  const label = soundType === 'alarm' ? 'Alarm Siren' : 'Notification Chime';
  showToast('Playing Alert', `Broadcasting ${label} on phone speaker…`, 'info');
  const res = await api('/api/camera/sound-alert', {
    serial: State.activeSerial,
    sound: soundType
  });
  if (res.ok) {
    setConsoleOutput('Sound Alert', res.result?.message || label, '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Alert Playing', `${label} active on phone!`, 'success');
  } else {
    setConsoleOutput('Sound Alert', '', res.error, res, 'FAILED', res.duration_ms);
    showToast('Failed to Play', res.error, 'error');
  }
}

async function triggerStopAudio() {
  showToast('Silencing', 'Stopping speaker audio on phone…', 'info');
  const res = await api('/api/camera/stop-audio', {
    serial: State.activeSerial
  });
  if (res.ok) {
    setConsoleOutput('Audio Silenced', res.result?.message || 'Silenced', '', res, 'SUCCEEDED', res.duration_ms);
    showToast('Silenced', 'Speaker audio stopped.', 'success');
  } else {
    showToast('Failed', res.error, 'error');
  }
}

function connectIpWebcam() {
  const port = val('ipWebcamPort') || '8080';
  const ip = (document.getElementById('laptopIpValue')?.textContent) || '127.0.0.1';
  const streamUrl = `http://${ip}:${port}/video`;
  
  const iframe = document.getElementById('cctvStreamFrame');
  const img = document.getElementById('cctvLiveImage');
  const placeholder = document.getElementById('cctvPlaceholder');

  if (iframe) {
    iframe.src = streamUrl;
    iframe.classList.remove('hidden');
    if (img) img.classList.add('hidden');
    if (placeholder) placeholder.classList.add('hidden');
    showToast('Stream Connected', `Streaming from ${streamUrl}`, 'success');
  }
}

function stopIpWebcam() {
  const iframe = document.getElementById('cctvStreamFrame');
  const placeholder = document.getElementById('cctvPlaceholder');
  if (iframe) {
    iframe.src = '';
    iframe.classList.add('hidden');
    if (placeholder) placeholder.classList.remove('hidden');
    showToast('Stream Detached', 'Stream viewer closed.', 'info');
  }
}

// ================= DEVICE REMOTE CONTROL (LIVE MIRROR & TOUCH) =================
function initRemoteControl() {
  setupRemoteTouchListeners();
}

async function startRemoteMirror() {
  State.remoteStreamActive = true;
  updateRemoteStreamBtnUI();

  // Fetch true device screen size
  try {
    const res = await api('/api/remote/screen/size', {}, 'GET');
    if (res.ok && res.width && res.height) {
      State.remoteDeviceWidth = res.width;
      State.remoteDeviceHeight = res.height;
      const resBadge = document.getElementById('remoteResBadge');
      if (resBadge) resBadge.textContent = `RESOLUTION: ${res.width}x${res.height}`;
    }
  } catch (e) {
    // default fallback
  }

  loadNextRemoteFrame();
}

function pauseRemoteStream() {
  State.remoteStreamActive = false;
  if (State.remoteStreamTimer) {
    clearTimeout(State.remoteStreamTimer);
    State.remoteStreamTimer = null;
  }
  updateRemoteStreamBtnUI();
}

function toggleRemoteStream() {
  if (State.remoteStreamActive) {
    pauseRemoteStream();
    showToast('Mirror Paused', 'Screen frame stream paused.', 'info');
  } else {
    State.remoteStreamActive = true;
    updateRemoteStreamBtnUI();
    showToast('Mirror Resumed', 'Streaming screen frames…', 'success');
    loadNextRemoteFrame();
  }
}

function updateRemoteStreamBtnUI() {
  const btn = document.getElementById('toggleMirrorStreamBtn');
  const txt = document.getElementById('mirrorStreamBtnText');
  const badge = document.getElementById('remoteStatusBadge');
  if (btn && txt) {
    if (State.remoteStreamActive) {
      btn.className = 'btn btn-primary';
      txt.textContent = 'Stream Active';
      if (badge) {
        badge.className = 'term-badge green';
        badge.innerHTML = '<span class="pulse-dot"></span> LIVE MIRROR';
      }
    } else {
      btn.className = 'btn btn-secondary';
      txt.textContent = 'Stream Paused';
      if (badge) {
        badge.className = 'term-badge';
        badge.innerHTML = 'STREAM PAUSED';
      }
    }
  }
}

function changeRemoteStreamSpeed() {
  const rate = val('remoteRefreshRate');
  if (rate === 'turbo') State.remoteSpeedDelay = 50;
  else if (rate === 'normal') State.remoteSpeedDelay = 350;
  else if (rate === 'eco') State.remoteSpeedDelay = 1500;
  else if (rate === 'manual') State.remoteSpeedDelay = -1;
  showToast('Stream Rate', `Updated frequency: ${rate.toUpperCase()}`, 'info');
}

function manualRefreshRemoteFrame() {
  loadNextRemoteFrame(true);
}

function loadNextRemoteFrame(force = false) {
  if (!force && (!State.remoteStreamActive || State.activePage !== 'page-remote')) return;
  if (!force && State.remoteSpeedDelay < 0) return;

  const img = document.getElementById('remoteScreenImg');
  const placeholder = document.getElementById('remoteScreenPlaceholder');
  if (!img) return;

  const serial = State.activeSerial || '';
  const startTime = Date.now();
  const url = `/api/remote/screen/frame?serial=${encodeURIComponent(serial)}&t=${startTime}`;

  const nextImg = new Image();
  nextImg.onload = () => {
    const latency = Date.now() - startTime;
    img.src = nextImg.src;
    if (placeholder) placeholder.classList.add('hidden');

    // Calculate FPS
    if (State.remoteLastFrameTime > 0) {
      const delta = (Date.now() - State.remoteLastFrameTime) / 1000;
      if (delta > 0) {
        const fps = (1 / delta).toFixed(1);
        const fpsBadge = document.getElementById('remoteFpsBadge');
        if (fpsBadge) fpsBadge.textContent = `FPS: ~${fps}`;
      }
    }
    State.remoteLastFrameTime = Date.now();

    const latencyBadge = document.getElementById('remoteLatencyBadge');
    if (latencyBadge) latencyBadge.textContent = `LATENCY: ${latency}ms`;

    // Schedule next frame
    if (State.remoteStreamActive && State.activePage === 'page-remote' && State.remoteSpeedDelay >= 0) {
      State.remoteStreamTimer = setTimeout(() => {
        loadNextRemoteFrame();
      }, State.remoteSpeedDelay);
    }
  };

  nextImg.onerror = () => {
    if (State.remoteStreamActive && State.activePage === 'page-remote' && State.remoteSpeedDelay >= 0) {
      State.remoteStreamTimer = setTimeout(() => {
        loadNextRemoteFrame();
      }, 1000);
    }
  };

  nextImg.src = url;
}

function setupRemoteTouchListeners() {
  const viewport = document.getElementById('remoteViewport');
  const img = document.getElementById('remoteScreenImg');
  if (!viewport || !img) return;

  let isMouseDown = false;
  let dragStartX = 0;
  let dragStartY = 0;
  let dragStartTime = 0;

  viewport.addEventListener('mousedown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault(); // Stop native browser drag of image
    isMouseDown = true;
    dragStartX = e.clientX;
    dragStartY = e.clientY;
    dragStartTime = Date.now();
  });

  window.addEventListener('mouseup', async (e) => {
    if (!isMouseDown) return;
    isMouseDown = false;

    const dx = e.clientX - dragStartX;
    const dy = e.clientY - dragStartY;
    const dist = Math.sqrt(dx * dx + dy * dy);
    const duration = Math.max(100, Math.min(Date.now() - dragStartTime, 1500));

    const rect = img.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const scaleX = (State.remoteDeviceWidth || 720) / rect.width;
    const scaleY = (State.remoteDeviceHeight || 1608) / rect.height;

    if (dist < 12) {
      // Direct Touch Tap
      const clickX = e.clientX - rect.left;
      const clickY = e.clientY - rect.top;
      if (clickX < 0 || clickX > rect.width || clickY < 0 || clickY > rect.height) return;

      const tapX = Math.round(clickX * scaleX);
      const tapY = Math.round(clickY * scaleY);

      triggerTouchRipple(e.clientX - viewport.getBoundingClientRect().left, e.clientY - viewport.getBoundingClientRect().top);

      await api('/api/remote/input/tap', {
        serial: State.activeSerial,
        x: tapX,
        y: tapY
      });

      setTimeout(() => loadNextRemoteFrame(true), 160);
    } else {
      // Drag / Swipe gesture
      const x1 = Math.round((dragStartX - rect.left) * scaleX);
      const y1 = Math.round((dragStartY - rect.top) * scaleY);
      const x2 = Math.round((e.clientX - rect.left) * scaleX);
      const y2 = Math.round((e.clientY - rect.top) * scaleY);

      await api('/api/remote/input/swipe', {
        serial: State.activeSerial,
        x1, y1, x2, y2,
        duration_ms: duration
      });

      setTimeout(() => loadNextRemoteFrame(true), 250);
    }
  });

  // Mouse Wheel & Trackpad Scrolling
  let wheelThrottleTimer = null;
  let accumDeltaY = 0;
  let accumDeltaX = 0;

  viewport.addEventListener('wheel', (e) => {
    e.preventDefault(); // Prevent webpage itself from scrolling
    accumDeltaY += e.deltaY;
    accumDeltaX += e.deltaX;

    if (wheelThrottleTimer) return;

    wheelThrottleTimer = setTimeout(async () => {
      const dy = accumDeltaY;
      const dx = accumDeltaX;
      accumDeltaY = 0;
      accumDeltaX = 0;
      wheelThrottleTimer = null;

      if (Math.abs(dy) < 6 && Math.abs(dx) < 6) return;

      const w = State.remoteDeviceWidth || 720;
      const h = State.remoteDeviceHeight || 1608;
      const cx = Math.round(w / 2);
      const cy = Math.round(h / 2);

      if (Math.abs(dy) >= Math.abs(dx)) {
        // Vertical Scroll:
        // dy > 0: Scroll Down -> Swipe UP on touch screen
        // dy < 0: Scroll Up -> Swipe DOWN on touch screen
        const swipeDist = Math.min(Math.round(h * 0.45), Math.max(160, Math.round(Math.abs(dy) * 2.4)));
        const half = Math.round(swipeDist / 2);
        let y1, y2;

        if (dy > 0) {
          y1 = Math.min(h - 100, cy + half);
          y2 = Math.max(100, cy - half);
        } else {
          y1 = Math.max(100, cy - half);
          y2 = Math.min(h - 100, cy + half);
        }

        await api('/api/remote/input/swipe', {
          serial: State.activeSerial,
          x1: cx,
          y1: y1,
          x2: cx,
          y2: y2,
          duration_ms: 200
        });

        setTimeout(() => loadNextRemoteFrame(true), 180);
      } else {
        // Horizontal Swipe:
        // dx > 0: Swipe Left; dx < 0: Swipe Right
        const swipeDist = Math.min(Math.round(w * 0.5), Math.max(140, Math.round(Math.abs(dx) * 2.2)));
        const half = Math.round(swipeDist / 2);
        let x1, x2;

        if (dx > 0) {
          x1 = Math.min(w - 50, cx + half);
          x2 = Math.max(50, cx - half);
        } else {
          x1 = Math.max(50, cx - half);
          x2 = Math.min(w - 50, cx + half);
        }

        await api('/api/remote/input/swipe', {
          serial: State.activeSerial,
          x1: x1,
          y1: cy,
          x2: x2,
          y2: cy,
          duration_ms: 200
        });

        setTimeout(() => loadNextRemoteFrame(true), 180);
      }
    }, 140);
  }, { passive: false });

  // Keyboard navigation when on Remote Page
  window.addEventListener('keydown', (e) => {
    if (State.activePage !== 'page-remote') return;
    const active = document.activeElement;
    if (active && (active.tagName === 'INPUT' || active.tagName === 'TEXTAREA' || active.isContentEditable)) {
      return;
    }

    if (e.key === 'ArrowUp') {
      e.preventDefault();
      remoteScroll('up');
    } else if (e.key === 'ArrowDown') {
      e.preventDefault();
      remoteScroll('down');
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      remoteScroll('left');
    } else if (e.key === 'ArrowRight') {
      e.preventDefault();
      remoteScroll('right');
    } else if (e.key === 'PageUp') {
      e.preventDefault();
      remoteScroll('top');
    } else if (e.key === 'PageDown') {
      e.preventDefault();
      remoteScroll('bottom');
    }
  });
}

async function remoteScroll(direction) {
  const w = State.remoteDeviceWidth || 720;
  const h = State.remoteDeviceHeight || 1608;
  const cx = Math.round(w / 2);
  const cy = Math.round(h / 2);

  let x1 = cx, y1 = cy, x2 = cx, y2 = cy;
  let dur = 220;

  if (direction === 'up') {
    // Scroll UP -> Swipe DOWN
    y1 = Math.round(h * 0.28);
    y2 = Math.round(h * 0.76);
  } else if (direction === 'down') {
    // Scroll DOWN -> Swipe UP
    y1 = Math.round(h * 0.76);
    y2 = Math.round(h * 0.28);
  } else if (direction === 'left') {
    // Swipe screen LEFT
    x1 = Math.round(w * 0.85);
    x2 = Math.round(w * 0.15);
    y1 = cy;
    y2 = cy;
  } else if (direction === 'right') {
    // Swipe screen RIGHT
    x1 = Math.round(w * 0.15);
    x2 = Math.round(w * 0.85);
    y1 = cy;
    y2 = cy;
  } else if (direction === 'top') {
    // Fast scroll to top
    y1 = Math.round(h * 0.15);
    y2 = Math.round(h * 0.90);
    dur = 150;
  } else if (direction === 'bottom') {
    // Fast scroll to bottom
    y1 = Math.round(h * 0.90);
    y2 = Math.round(h * 0.15);
    dur = 150;
  }

  showToast('Scroll Gesture', `${direction.toUpperCase()} swipe sent`, 'info');
  const res = await api('/api/remote/input/swipe', {
    serial: State.activeSerial,
    x1, y1, x2, y2,
    duration_ms: dur
  });

  if (res.ok) {
    setTimeout(() => loadNextRemoteFrame(true), 200);
  } else {
    showToast('Scroll Failed', res.error, 'error');
  }
}

async function openCameraApp(lens = '0') {
  const isFront = lens === '1' || lens === 'front';
  showToast('Opening Camera', `Launching ${isFront ? 'Front' : 'Rear'} camera on device…`, 'info');
  const res = await api('/api/camera/open', {
    serial: State.activeSerial,
    lens: isFront ? '1' : '0'
  });
  if (res.ok) {
    showToast('Camera Opened', res.result?.message || 'Camera active', 'success');
    setTimeout(() => loadNextRemoteFrame(true), 1200);
  } else {
    showToast('Failed to Open', res.error, 'error');
  }
}

function triggerTouchRipple(x, y) {
  const ripple = document.getElementById('touchRipple');
  if (!ripple) return;
  ripple.style.left = `${x}px`;
  ripple.style.top = `${y}px`;
  ripple.classList.remove('active');
  void ripple.offsetWidth;
  ripple.classList.add('active');
  setTimeout(() => ripple.classList.remove('active'), 320);
}

async function sendRemoteKey(keycode) {
  showToast('Key Event', `Keycode ${keycode} sent`, 'info');
  const res = await api('/api/remote/input/keyevent', {
    serial: State.activeSerial,
    keycode: keycode
  });
  if (res.ok) {
    setTimeout(() => loadNextRemoteFrame(true), 180);
  } else {
    showToast('Failed', res.error, 'error');
  }
}

async function sendRemoteTextInput() {
  const input = document.getElementById('remoteTextInput');
  if (!input) return;
  const text = input.value;
  if (!text) return;

  showToast('Typing Text', text, 'info');
  const res = await api('/api/remote/input/text', {
    serial: State.activeSerial,
    text: text
  });
  if (res.ok) {
    input.value = '';
    setTimeout(() => loadNextRemoteFrame(true), 250);
  } else {
    showToast('Failed', res.error, 'error');
  }
}

async function submitManualTap() {
  const x = parseInt(val('manualTapX') || '540');
  const y = parseInt(val('manualTapY') || '1200');
  showToast('Manual Tap', `(${x}, ${y})`, 'info');
  const res = await api('/api/remote/input/tap', {
    serial: State.activeSerial,
    x: x,
    y: y
  });
  if (res.ok) {
    setTimeout(() => loadNextRemoteFrame(true), 180);
  }
}

async function flipCameraLensAction() {
  showToast('Camera Lens', 'Switching front / rear camera lens…', 'info');
  const res = await api('/api/camera/flip-lens', {
    serial: State.activeSerial,
    lens: 'toggle'
  });
  if (res.ok) {
    showToast('Lens Switched', res.result?.message || 'Camera flipped', 'success');
    setTimeout(() => loadNextRemoteFrame(true), 600);
  } else {
    showToast('Flip Failed', res.error, 'error');
  }
}


