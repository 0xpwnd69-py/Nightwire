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
  unreadsCount: 0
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

  // Lazy load specific data on page activation
  if (pageId === 'page-apps') loadPackages();
  else if (pageId === 'page-files') loadDirectory(State.currentFilePath);
  else if (pageId === 'page-capture') loadCapturesList();
  else if (pageId === 'page-history') loadHistoryTable();
  else if (pageId === 'page-console') loadCommandPresets();
  else if (pageId === 'page-automation') { loadTaskDefinitions(); loadActiveTasks(); loadTaskRuns(); }
  else if (pageId === 'page-settings') { loadSettingsForm(); loadSystemHealth(); }
  else if (pageId === 'page-explorer') refreshDetailedInfo();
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
async function readLogcatStream() {
  const limit = parseInt(val('logLimitSelect') || '250');
  const level = val('logLevelSelect');
  const tag = val('logTagInput');
  const query = val('logQueryInput');

  showToast('Streaming Logcat', `Reading ${limit} lines…`, 'info');
  const res = await api('/api/logcat', {
    serial: State.activeSerial,
    limit,
    level,
    tag,
    query
  });

  if (!res.ok) {
    setConsoleOutput('Read Logcat', '', res.error, res, 'FAILED', res.duration_ms);
    return;
  }

  const entries = res.result.entries || [];
  setConsoleOutput('Logcat', `Read ${entries.length} logcat lines`, '', res.result.raw, 'SUCCEEDED', res.duration_ms);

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
  const res = await api('/api/logcat/clear', { serial: State.activeSerial });
  if (res.ok) {
    showToast('Buffer Cleared', 'Logcat ring-buffer emptied.', 'info');
    document.getElementById('logcatTerminal').innerHTML = '<div class="logcat-empty">Buffer cleared. Click Read Buffer to inspect new lines.</div>';
  }
}

async function exportLogcat() {
  const text = document.getElementById('logcatTerminal').textContent;
  const blob = new Blob([text], { type: 'text/plain;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `logcat_${Date.now()}.txt`;
  a.click();
  URL.revokeObjectURL(url);
  showToast('Exported', 'Saved logcat buffer to text file.', 'success');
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
