async function api(path, data={}, method='POST'){
  const opts={method,headers:{'Content-Type':'application/json'}};
  if(method!=='GET')opts.body=JSON.stringify(data);
  try{
    const r=await fetch(path,opts);const j=await r.json();
    show(j.ok ? (j.result ?? 'Completed') : (j.error ?? 'Request failed'),!j.ok);
    return j;
  }catch(e){show('Request failed: '+e.message,true);return {ok:false,error:e.message};}
}
function show(text,error=false){document.getElementById('message').textContent=String(text);document.getElementById('message').style.color=error?'#ff6874':'#bed0df';}
function val(id){return document.getElementById(id).value.trim();}
function confirmDo(message){return window.confirm(message);}
async function pair(){const code=val('pairCode');if(!confirmDo('Send the temporary pairing code to the official ADB pairing command? It will not be saved.'))return;await api('/api/pair',{host:val('pairHost'),port:val('pairPort'),code});document.getElementById('pairCode').value='';await refresh();}
async function connectDevice(){await api('/api/connect',{host:val('debugHost'),port:val('debugPort')});await refresh();}
async function disconnectDevice(){if(!confirmDo('Disconnect the selected ADB session?'))return;const s=selectedSerial();await api('/api/disconnect',{serial:s});await refresh();}
function selectedSerial(){const el=document.querySelector('[data-serial].selected');return el?el.dataset.serial:'';}
async function restartAdb(){if(!confirmDo('Restart the local ADB server? Existing sessions will disconnect.'))return;await api('/api/restart-adb',{});await refresh();}
async function saveAdb(){await api('/api/config/adb',{path:val('adbPath')});await refresh();}
async function action(path,data){const j=await api(path,{...data,serial:selectedSerial()});if(j.ok&&typeof j.result==='string'&&j.result.includes(':\\')){}await refresh(false);}
async function record(){if(!confirmDo('Record the phone screen for '+val('recordSeconds')+' seconds?'))return;await action('/api/record',{seconds:Number(val('recordSeconds'))});}
async function listFiles(){await action('/api/files/list',{path:val('remotePath')});}
async function pullFile(){if(!confirmDo('Copy this selected shared-storage path to the laptop downloads folder?'))return;await action('/api/files/pull',{path:val('remotePath')});}
async function pushFile(){if(!confirmDo('Copy the selected local file to the phone shared-storage destination?'))return;await action('/api/files/push',{local:val('localPath'),remote:val('remoteDest')});}
async function installApk(){if(!confirmDo('Install this APK on the connected phone? Only install software you trust.'))return;await action('/api/install',{path:val('localPath'),confirm:true});}
async function uninstallApp(){if(!confirmDo('UNINSTALL '+val('packageName')+'? This can remove the app and its local data.'))return;await action('/api/uninstall',{package:val('packageName'),confirm:true});}
async function forceStop(){if(!confirmDo('Force-stop '+val('packageName')+'? Unsaved app work may be lost.'))return;await action('/api/force-stop',{package:val('packageName'),confirm:true});}
async function reboot(){if(!confirmDo('Reboot the connected Android device now?'))return;await action('/api/reboot',{confirm:true});}
async function launchApp(){await action('/api/launch',{package:val('packageName')});}
async function listApps(){await action('/api/apps',{});}
async function listLaunchables(){await action('/api/launchables',{});}
async function openSettings(){await action('/api/settings',{page:val('settingsPage')});}
async function safeCommand(){await action('/api/safe-command',{command:val('safeCommand')});}
async function readLogcat(){await action('/api/logcat',{});}
async function tcpCheck(){await api('/api/tcp-check',{host:val('tcpHost'),port:val('tcpPort')});await refresh(false);}
async function refresh(showInfo=true){
 const j=await api('/api/status',{},'GET');
 const pill=document.getElementById('connection'), devices=document.getElementById('devices');
 if(!j.ok){pill.textContent='ADB UNAVAILABLE';pill.className='status-pill offline';devices.textContent=j.error||'';renderActions(j.actions||[]);return;}
 const usable=(j.devices||[]).filter(d=>d.state==='device');
 pill.textContent=usable.length?'DEVICE AUTHORIZED':'NO AUTHORIZED DEVICE';pill.className='status-pill '+(usable.length?'online':'offline');
 devices.innerHTML='';
 (j.devices||[]).forEach(d=>{const row=document.createElement('div');row.style.padding='7px 0';const btn=document.createElement('button');btn.className='subtle';btn.textContent=d.serial+' · '+d.state;btn.dataset.serial=d.serial;btn.onclick=()=>{document.querySelectorAll('[data-serial]').forEach(x=>x.classList.remove('selected'));btn.classList.add('selected');document.getElementById('deviceId').textContent=d.serial;};row.appendChild(btn);const span=document.createElement('span');span.textContent=' '+d.details;row.appendChild(span);devices.appendChild(row);});
 if(j.serial){document.getElementById('deviceId').textContent=j.serial;document.querySelectorAll('[data-serial]').forEach(x=>{if(x.dataset.serial===j.serial)x.classList.add('selected')});}
 if(j.info){const p=j.info.properties||{};document.getElementById('metrics').innerHTML=`<div><span>MODEL</span><b>${esc(p['ro.product.model']||'—')}</b></div><div><span>ANDROID</span><b>${esc(p['ro.build.version.release']||'—')} (SDK ${esc(p['ro.build.version.sdk']||'—')})</b></div><div><span>BATTERY</span><b>${esc((j.info.battery||'').match(/level: \d+/)?.[0]||'See details')}</b></div><div><span>SCREEN</span><b>${esc((j.info.screen||'').replace('Physical size: ','').slice(0,90)||'—')}</b></div>`;if(showInfo)document.getElementById('deviceInfo').textContent=JSON.stringify(j.info,null,2);}
 renderActions(j.actions||[]);
}
function esc(s){return String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function refreshInfo(){const j=await api('/api/info',{});if(j.ok)document.getElementById('deviceInfo').textContent=j.result;await refresh(false);}
function renderActions(items){document.getElementById('actions').innerHTML=(items||[]).map(a=>`<div class="action"><time>${esc(a.time)}</time><div><b class="${a.status==='ERROR'?'err':''}">${esc(a.status)}</b> · ${esc(a.action)}<div class="muted">${esc(a.detail)}</div></div></div>`).join('')||'<div class="muted small">No actions recorded yet.</div>';}
refresh();setInterval(()=>refresh(false),10000);
