const IS_PILLS = (window.HUD_MODE === 'pills');
const IS_POPUP = (window.HUD_MODE === 'popup');
const IS_SIGN = (window.HUD_MODE === 'sign');
const IS_ALERT = (window.HUD_MODE === 'alert');
const IS_CIRCLES = (window.HUD_MODE === 'circles');
let LAST_POPUP_HTML = '';
let POPUP_SHOWN = false;
let STATE = null;
let ACTIVE_APP = 'home';
let PROFILE_OPEN = false;
let GARAGE_TAB = 'fleet';
let FINANCE_TAB = 'summary';
let CLUB_TAB = 'spon';
let PIT_TAB = 'food';
let DEALER_SEARCH = '';
let COLL_FILTER = 'all';
let COLL_SEARCH = '';
let RACE_TAB = 'sprints';
let TA_TAB = 'obj';
let EXPANDED_SPRINT = null;
let EXPANDED_TA = null;
let POI_FILTER = 'All';
let POI_SEARCH = '';
let SEL = { daily: 0, tt: 0, dealer: null, owned: null, mod: null, garage: null, poi: null };
let SORT = {
  daily:   { key: null, dir: 1 },
  tt:      { key: 'from_me', dir: 1 },
  dealer:  { key: 'price', dir: 1 },
  owned:   { key: null, dir: 1 },
  mods:    { key: 'price', dir: 1 },
  garages: { key: 'price', dir: 1 },
  pois:    { key: 'from_me', dir: 1 }
};
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

const CARGO_ORD = { none: 0, small: 1, medium: 2, large: 3 };
let DEALER_FILTER = "All";
let VAR_IDX = 0;
let TRIM_IDX = 0;
let LAST_BANNER_TS = 0;
let LAST_FLASH_TS = 0;
let RESET_ARM = 0;
let CACHE = {};
let UI_SCALE = 1.0;
let DREAM_SLOTS_OPEN = false;
let _DMG_ICON_NOTIFIED = false;

function applyTextScale(pct) {
  if (IS_SIGN || IS_ALERT || IS_CIRCLES) return;
  const v = [85, 100, 115, 130].includes(Number(pct)) ? Number(pct) : 100;
  const z = v / 100;
  if (Math.abs(z - UI_SCALE) < 0.001) return;
  UI_SCALE = z;
  // Scale only the 3-tier CSS font-size variables (never CSS zoom, which clips 100vw/100vh or leaves black borders!)
  document.documentElement.style.zoom = '';
  document.documentElement.style.setProperty('--ui-scale', String(z));
  if (IS_PILLS) setTimeout(syncCompactSize, 40);
  if (IS_POPUP && POPUP_SHOWN) setTimeout(() => syncPopupSize(true), 40);
}

function showDreamSlots(open) {
  DREAM_SLOTS_OPEN = !!open;
  const w = document.getElementById('dream-welcome');
  const s = document.getElementById('dream-slots-wrap');
  if (w) w.style.display = DREAM_SLOTS_OPEN ? 'none' : 'flex';
  if (s) s.style.display = DREAM_SLOTS_OPEN ? 'flex' : 'none';
  if (DREAM_SLOTS_OPEN) {
    if (STATE) renderDreamSlots(STATE);
    else refreshState();
  }
}

let _PHONE_DIALOG_RESOLVE = null;

function openAwakeMenu(show) {
  const m = document.getElementById('awake-menu-modal');
  if (!m) return;
  if (show && STATE) {
    const t = document.getElementById('awake-menu-title');
    const sub = document.getElementById('awake-menu-sub');
    const fb = STATE.flashback || { remaining: 0, limit: 4, available: false };
    const fbBtn = document.getElementById('btn-awake-flashback');
    const fbHint = document.getElementById('awake-fb-hint');
    if (t) t.textContent = tr(STATE.status_label || 'AWAKE');
    if (sub) sub.textContent = `${tr('Balance')} ${Number(STATE.balance || 0).toLocaleString()} €`;
    if (fbHint) fbHint.textContent = `${fb.remaining} / ${fb.limit} ${tr('Dream Tokens left')} · ${tr('resets on the 1st')}`;
    if (fbBtn) fbBtn.disabled = !fb.available;
  }
  m.style.display = show ? 'flex' : 'none';
}

function awakeActionDream(openSlots) {
  openAwakeMenu(false);
  DREAM_SLOTS_OPEN = !!openSlots;
  pywebview.api.enter_dreaming().then(() => {
    showDreamSlots(!!openSlots);
    refreshState();
  });
}

function awakeActionFlashback() {
  openAwakeMenu(false);
  confirmFlashback();
}

function showPhoneDialog(opts) {
  return new Promise(resolve => {
    _PHONE_DIALOG_RESOLVE = resolve;
    const m = document.getElementById('phone-dialog-modal');
    const t = document.getElementById('pd-title');
    const msg = document.getElementById('pd-msg');
    const inp = document.getElementById('pd-input');
    const bCancel = document.getElementById('pd-cancel');
    const bOk = document.getElementById('pd-ok');
    if (!m) { resolve(null); return; }
    t.textContent = tr(opts.title || 'CONFIRM');
    msg.textContent = tr(opts.msg || '');
    if (opts.input) {
      inp.style.display = 'block';
      inp.value = opts.defaultVal ?? '';
      inp.placeholder = tr(opts.placeholder || '');
    } else {
      inp.style.display = 'none';
    }
    bCancel.style.display = opts.alertOnly ? 'none' : '';
    bOk.textContent = tr(opts.confirmText || 'Confirm');
    bOk.className = 'xs ' + (opts.confirmCls || 'green');
    m.style.display = 'flex';
    if (opts.input) setTimeout(() => { inp.focus(); inp.select(); }, 30);
  });
}

function resolvePhoneDialog(ok) {
  const m = document.getElementById('phone-dialog-modal');
  const inp = document.getElementById('pd-input');
  if (m) m.style.display = 'none';
  const fn = _PHONE_DIALOG_RESOLVE;
  _PHONE_DIALOG_RESOLVE = null;
  if (!fn) return;
  if (!ok) { fn(null); return; }
  if (inp && inp.style.display !== 'none') fn(inp.value);
  else fn(true);
}

function onStatusPillClick() {
  if (!STATE) return;
  if (STATE.is_awake) {
    openAwakeMenu(true);
  } else {
    showDreamSlots(!DREAM_SLOTS_OPEN);
  }
}

async function confirmFlashback() {
  const fb = (STATE && STATE.flashback) || { remaining: 0, limit: 4 };
  if (fb.remaining <= 0) {
    await showPhoneDialog({
      title: 'NO DREAM TOKENS LEFT',
      msg: `You have used all ${fb.limit} Dream Tokens this month (0/${fb.limit}). Your tokens automatically reset on the 1st of next month.`,
      confirmText: 'OK', confirmCls: 'cyan', alertOnly: true,
    });
    return;
  }
  const ok = await showPhoneDialog({
    title: 'IT WAS ALL A DREAM',
    msg: `Revert your entire current session back to when you woke up? Uses 1 of ${fb.remaining}/${fb.limit} Dream Tokens (resets on the 1st of every month).`,
    confirmText: 'Use 1 Token', confirmCls: 'amber',
  });
  if (!ok) return;
  pywebview.api.trigger_flashback().then(refreshState);
}

function renderDreamSlots(s) {
  const list = document.getElementById('dream-slots-list');
  if (!list) return;
  const slots = s.save_slots || [];
  const html = slots.map(sl => {
    if (sl.exists) {
      const hrs = sl.hours >= 1 ? `${sl.hours.toFixed(1)} hrs` : `${Math.round((sl.drive_sec || 0) / 60)} min`;
      return `
        <div class="dream-slot occupied">
          <div class="dream-slot-top">
            <span class="dream-slot-name">${esc(sl.name)}</span>
            <span class="dream-slot-cash">${Number(sl.balance || 0).toLocaleString()} €</span>
          </div>
          <div class="dream-slot-meta">${sl.cars} cars · ${sl.garages} garages · ${hrs} · ${fmtDistInt(sl.km || 0)}</div>
          <div class="dream-slot-btns">
            <button class="green xs" onclick="wakeSlot(${sl.slot})">Load</button>
            <button class="xs" onclick="renameSlotUI(${sl.slot}, '${esc(sl.name).replace(/'/g, "\\'")}')">Rename</button>
            <button class="xs" onclick="copySlotUI(${sl.slot})">Copy</button>
            <button class="amber xs" onclick="resetSlotUI(${sl.slot}, '${esc(sl.name).replace(/'/g, "\\'")}')">Reset</button>
            <button class="danger xs" onclick="deleteSlotUI(${sl.slot}, '${esc(sl.name).replace(/'/g, "\\'")}')">Delete</button>
          </div>
        </div>`;
    }
    return `
      <div class="dream-slot">
        <div class="dream-slot-top">
          <span class="dream-slot-name" style="color:var(--dim);">SLOT ${sl.slot} · EMPTY</span>
        </div>
        <div class="dream-slot-meta">Start a fresh career in this slot.</div>
        <div class="dream-slot-btns">
          <button class="cyan xs" onclick="wakeSlot(${sl.slot})">New Career</button>
        </div>
      </div>`;
  }).join('');
  setHtmlCached('dream-slots-list', html);
}

function wakeSlot(slot) {
  pywebview.api.wake_up_slot(slot).then(() => { DREAM_SLOTS_OPEN = false; goHome(); refreshState(); });
}
async function renameSlotUI(slot, cur) {
  const nn = await showPhoneDialog({
    title: `RENAME SLOT ${slot}`,
    msg: 'Enter a new career slot name:',
    input: true, defaultVal: cur || `SLOT ${slot}`,
    confirmText: 'Save Name', confirmCls: 'cyan',
  });
  if (nn === null || !String(nn).trim()) return;
  pywebview.api.rename_slot(slot, String(nn).trim()).then(refreshState);
}
async function copySlotUI(slot) {
  const dst = await showPhoneDialog({
    title: `COPY SLOT ${slot}`,
    msg: `Enter destination slot number (1, 2, or 3). The destination is backed up for 30 days before overwriting.`,
    input: true, defaultVal: '', placeholder: '1, 2, or 3',
    confirmText: 'Next', confirmCls: 'cyan',
  });
  if (!dst) return;
  const dn = parseInt(String(dst).trim(), 10);
  if (![1, 2, 3].includes(dn) || dn === slot) {
    await showPhoneDialog({
      title: 'INVALID SLOT',
      msg: 'Please enter a different slot number (1, 2, or 3).',
      confirmText: 'OK', confirmCls: 'amber', alertOnly: true,
    });
    return;
  }
  const ok = await showPhoneDialog({
    title: 'OVERWRITE SLOT?',
    msg: `Overwrite Slot ${dn} with a copy of Slot ${slot}? Previous Slot ${dn} will be backed up for 30 days.`,
    confirmText: 'Overwrite', confirmCls: 'amber',
  });
  if (!ok) return;
  pywebview.api.copy_slot(slot, dn).then(refreshState);
}
async function resetSlotUI(slot, name) {
  const ok = await showPhoneDialog({
    title: 'RESET SAVE SLOT?',
    msg: `Start over in "${name}" (Slot ${slot})? A 30-day backup will be saved automatically.`,
    confirmText: 'Reset Slot', confirmCls: 'amber',
  });
  if (!ok) return;
  pywebview.api.reset_slot(slot).then(refreshState);
}
async function deleteSlotUI(slot, name) {
  const ok = await showPhoneDialog({
    title: 'DELETE SAVE SLOT?',
    msg: `Delete "${name}" (Slot ${slot})? A 30-day backup will be archived in backups/.`,
    confirmText: 'Delete', confirmCls: 'red',
  });
  if (!ok) return;
  pywebview.api.delete_slot(slot).then(refreshState);
}

function toggleSort(tbl, key) {
  const cur = SORT[tbl] || { key: null, dir: 1 };
  if (cur.key === key) cur.dir = -cur.dir;
  else { cur.key = key; cur.dir = 1; }
  SORT[tbl] = cur;
  updateSortHeaders(tbl);
  if (STATE) renderActiveApp(STATE);
}

function updateSortHeaders(tbl) {
  const cur = SORT[tbl];
  document.querySelectorAll(`th[data-sort^="${tbl}:"]`).forEach(th => {
    th.classList.remove('sort-asc', 'sort-desc');
    if (cur && cur.key && th.dataset.sort === `${tbl}:${cur.key}`) {
      th.classList.add(cur.dir === 1 ? 'sort-asc' : 'sort-desc');
    }
  });
}

function sortList(list, tbl) {
  const cur = SORT[tbl];
  if (!cur || !cur.key) return list;
  const k = cur.key, d = cur.dir;
  return [...list].sort((a, b) => {
    let va = a[k], vb = b[k];
    if (k === 'cargo') { va = CARGO_ORD[va] ?? 0; vb = CARGO_ORD[vb] ?? 0; }
    if (typeof va === 'number' && typeof vb === 'number') return (va - vb) * d;
    return String(va ?? '').localeCompare(String(vb ?? ''), undefined, { numeric: true, sensitivity: 'base' }) * d;
  });
}

function toggleSprintAccordion(srId) {
  EXPANDED_SPRINT = (EXPANDED_SPRINT === srId) ? null : srId;
  if (STATE) renderActiveApp(STATE);
}

function toggleTaAccordion(ttId) {
  EXPANDED_TA = (EXPANDED_TA === ttId) ? null : ttId;
  if (STATE) renderActiveApp(STATE);
}

function setRaceTab(tab) {
  const valid = ['sprints', 'sched', 'hist'];
  RACE_TAB = valid.includes(tab) ? tab : 'sprints';
  valid.forEach(t => {
    const b = document.getElementById('btn-rtab-' + t);
    const p = document.getElementById('race-pane-' + t);
    if (b) b.classList.toggle('active', RACE_TAB === t);
    if (p) p.style.display = RACE_TAB === t ? 'flex' : 'none';
  });
  if (STATE) renderActiveApp(STATE);
}

function onPhoneHomePill() {
  const modal = document.getElementById('close-confirm-modal');
  if (modal && modal.style.display !== 'none') {
    openCloseConfirm(false);
    return;
  }
  if (PROFILE_OPEN) {
    toggleProfile(false);
  } else if (ACTIVE_APP !== 'home') {
    goHome();
  } else if (window.pywebview && pywebview.api) {
    pywebview.api.toggle_phone();
  }
}

function openCloseConfirm(show) {
  const m = document.getElementById('close-confirm-modal');
  if (m) m.style.display = show ? 'flex' : 'none';
}

function setTaTab(tab) {
  TA_TAB = (tab === 'hist') ? 'hist' : 'obj';
  const bO = document.getElementById('btn-ttab-obj');
  const bH = document.getElementById('btn-ttab-hist');
  const pO = document.getElementById('ta-pane-obj');
  const pH = document.getElementById('ta-pane-hist');
  if (bO) bO.classList.toggle('active', TA_TAB === 'obj');
  if (bH) bH.classList.toggle('active', TA_TAB === 'hist');
  if (pO) pO.style.display = TA_TAB === 'obj' ? 'flex' : 'none';
  if (pH) pH.style.display = TA_TAB === 'hist' ? 'flex' : 'none';
  if (STATE) renderActiveApp(STATE);
}

function _fmtSec(sec) {
  const s = Math.max(0, Number(sec) || 0);
  const m = Math.floor(s / 60);
  const rem = (s - m * 60).toFixed(2).padStart(5, '0');
  return `${m}:${rem}`;
}

function _medalCls(txt) {
  const u = String(txt || '').toUpperCase();
  if (u.includes('PLAT')) return 'plat';
  if (u.includes('GOLD') || u.includes('WIN') || u.includes('1ST')) return 'gold';
  if (u.includes('SILVER') || u.includes('PODIUM') || u.includes('2ND')) return 'silver';
  if (u.includes('BRONZE') || u.includes('TOP HALF') || u.includes('3RD')) return 'bronze';
  return 'muted';
}

function setGarageTab(tab) {
  GARAGE_TAB = tab;
  ['fleet', 'garages', 'collection'].forEach(t => {
    const b = document.getElementById('gtab-' + t);
    const p = document.getElementById('gpane-' + t);
    if (b) b.classList.toggle('active', t === tab);
    if (p) p.classList.toggle('active', t === tab);
  });
  if (STATE) renderActiveApp(STATE);
}

function setFinanceTab(tab) {
  const valid = ['summary', 'ins', 'loans'];
  FINANCE_TAB = valid.includes(tab) ? tab : 'summary';
  valid.forEach(t => {
    const b = document.getElementById('ftab-' + t);
    const p = document.getElementById('fpane-' + t);
    if (b) b.classList.toggle('active', t === FINANCE_TAB);
    if (p) p.classList.toggle('active', t === FINANCE_TAB);
  });
  if (STATE) renderActiveApp(STATE);
}

function setClubTab(tab) {
  const valid = ['spon', 'lic'];
  CLUB_TAB = valid.includes(tab) ? tab : 'spon';
  valid.forEach(t => {
    const b = document.getElementById('ctab-' + t);
    const p = document.getElementById('cpane-' + t);
    if (b) b.classList.toggle('active', t === CLUB_TAB);
    if (p) p.classList.toggle('active', t === CLUB_TAB);
  });
  if (STATE) renderActiveApp(STATE);
}

function setPitTab(tab) {
  PIT_TAB = tab;
  ['food', 'sleep', 'fuel'].forEach(t => {
    const b = document.getElementById('ptab-' + t);
    const p = document.getElementById('ppane-' + t);
    if (b) b.classList.toggle('active', t === tab);
    if (p) p.classList.toggle('active', t === tab);
  });
  if (STATE) renderActiveApp(STATE);
}

function setCompactMode(isCompact) {
  document.documentElement.classList.toggle('compact', !!isCompact);
  document.body.classList.toggle('compact', !!isCompact);
  document.documentElement.classList.toggle('popup-mode', IS_POPUP);
  document.body.classList.toggle('popup-mode', IS_POPUP);
  document.documentElement.classList.toggle('sign-mode', IS_SIGN);
  document.body.classList.toggle('sign-mode', IS_SIGN);
  document.documentElement.classList.toggle('alert-mode', IS_ALERT);
  document.body.classList.toggle('alert-mode', IS_ALERT);
  document.documentElement.classList.toggle('circles-mode', IS_CIRCLES);
  document.body.classList.toggle('circles-mode', IS_CIRCLES);
}

function syncCompactSize() {
  if (!IS_PILLS || !window.pywebview || !pywebview.api) return;
  const stack = document.getElementById('hud-stack');
  const ub = document.getElementById('under-banner');
  if (!stack) return;
  const stRect = stack.getBoundingClientRect();
  let needW = Math.max(Math.ceil(stRect.width), stack.scrollWidth || 0, stack.offsetWidth || 0) + 16;
  let needH = Math.max(Math.ceil(stRect.height), stack.scrollHeight || 0, stack.offsetHeight || 0) + 16;
  if (ub && ub.classList.contains('show')) {
    const ubRect = ub.getBoundingClientRect();
    needW = Math.max(needW, Math.ceil(ubRect.width) + 14, (ub.scrollWidth || 0) + 14);
    needH += Math.max(Math.ceil(ubRect.height), ub.scrollHeight || 0, ub.offsetHeight || 0) + 14;
  }
  pywebview.api.fit_compact_size(needW, needH);
}

function vitalBarColor(remPct) {
  if (remPct > 25) return '#F4F4F6';   // White > 25% (Phone / Pit / Profile)
  if (remPct > 10) return '#FACC15';   // Yellow <= 25% (shown on Driving HUD)
  return '#EF4444';                    // Red <= 10% critical
}

function renderTagPills(tags) {
  if (!Array.isArray(tags) || !tags.length) return '';
  return `<div class="mission-tags">` + tags.map(t => {
    const k = String(t || '').trim();
    const u = k.toUpperCase();
    let cls = 'm-tag';
    if (u.includes('CARGO')) cls += ' cargo';
    else if (u.includes('FRAGILE')) cls += ' fragile';
    else if (u.includes('URGENT') || u.includes('EXPRESS')) cls += ' urgent';
    else if (u.includes('STRICT')) cls += ' strict';
    else if (u.includes('HOT LAP')) cls += ' hotlap';
    else if (u.includes('DAREDEVIL')) cls += ' daredevil';
    else if (u.includes('VIP')) cls += ' vip';
    else if (u.includes('SIGHTSEEING')) cls += ' sightseeing';
    else if (u.includes('RARE')) cls += ' rare';
    else if (u.includes('OWNED')) cls += ' owned';
    return `<span class="${cls}">${esc(tr(k))}</span>`;
  }).join('') + `</div>`;
}

function syncPopupSize(isShown) {
  if (!IS_POPUP || !window.pywebview || !pywebview.api) return;
  if (!isShown) {
    if (POPUP_SHOWN) {
      POPUP_SHOWN = false;
      pywebview.api.fit_popup_size(340, 60, false);
    }
    return;
  }
  const el = document.getElementById('park-popup');
  if (!el) return;
  // Measure intrinsic width & final wrapped height tightly (min-width 340px, zero clipping, zero extra bottom padding)
  const prevW = el.style.width;
  const prevH = el.style.height;
  el.style.width = 'max-content';
  el.style.height = 'auto';
  el.style.maxHeight = 'none';
  const rect = el.getBoundingClientRect();
  const w = Math.max(340, Math.min(540, Math.ceil(rect.width || el.offsetWidth || 340)));
  el.style.width = w + 'px';
  void el.offsetHeight;
  const rect2 = el.getBoundingClientRect();
  const h = Math.max(58, Math.ceil(Math.max(rect2.height || 0, el.scrollHeight || 0, el.offsetHeight || 0)));
  el.style.width = prevW;
  el.style.height = prevH;
  POPUP_SHOWN = true;
  pywebview.api.fit_popup_size(w, h, true);
}

function renderParkPopups(pp) {
  if (!IS_POPUP) return;
  setCompactMode(IS_PILLS);
  const pillEl = document.getElementById('park-popup');
  const hostEl = document.getElementById('popup-hud');
  if (!pillEl) return;
  if (!pp) {
    if (pillEl.classList.contains('show') && !pillEl.classList.contains('hiding')) {
      pillEl.classList.remove('show');
      pillEl.classList.add('hiding');
      LAST_POPUP_HTML = '';
      clearTimeout(window._popHideT);
      window._popHideT = setTimeout(() => {
        pillEl.classList.remove('hiding');
        setHtmlCached('park-popup', '');
        syncPopupSize(false);
      }, 190);
    } else if (!pillEl.classList.contains('hiding')) {
      LAST_POPUP_HTML = '';
      syncPopupSize(false);
    }
    return;
  }
  clearTimeout(window._popHideT);
  pillEl.classList.remove('hiding');
  const zid = (pp.zone_id || '').replace(/'/g, "\\'");
  const SVG_BUY = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><circle cx="9" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/><path d="M2 3h3l2.4 12h11.6l2-8H6.2"/></svg>`;
  const tagsHtml = renderTagPills(pp.tags);
  const payBadgeHtml = pp.pay_badge ? `<span class="mc-pay">${esc(pp.pay_badge)}</span>` : '';
  const itemHtml = pp.item_line ? `<div class="offer-item-line no-i18n">${esc(convertUnitsText(pp.item_line))}</div>` : '';
  const routeHtml = pp.route_line ? `<div class="offer-route-line no-i18n">${esc(tr(pp.route_line))}</div>` : '';
  const linesHtml = (pp.lines && pp.lines.length)
    ? `<div class="receipt-pop-list">`
      + pp.lines.map(ln => {
          const rightEl = ln.cmd
            ? `<button class="inline-buy-btn ${ln.cls || ''}${ln.disabled ? ' buy-unavail' : ''}"${ln.disabled ? ' disabled' : ''} onclick="pywebview.api.park_action('${ln.cmd}','${zid}').then(refreshState)" title="${esc(tr(ln.disabled ? 'Insufficient funds' : 'Buy'))}">${SVG_BUY}<span>${esc(tr(ln.amount || ''))}</span></button>`
            : (ln.amount ? `<span class="receipt-pop-amt${ln.pos ? ' pos' : ''}">${esc(tr(ln.amount))}</span>` : '');
          return `<div class="receipt-pop-row"><span>${esc(tr(ln.label))}</span>${rightEl}</div>`;
        }).join('')
      + (pp.total_line ? `<div class="receipt-pop-total"><span>${esc(tr(pp.total_line.label))}</span><span class="receipt-pop-amt${pp.total_line.pos ? ' pos' : ''}">${esc(tr(pp.total_line.amount))}</span></div>` : '')
      + `</div>`
    : '';
  const infoHtml = pp.info ? `<div class="park-popup-info">${tr(pp.info)}</div>` : '';
  const actions = Array.isArray(pp.actions) ? pp.actions : [];
  const btnsHtml = actions.length
    ? `<div class="park-popup-btns">${actions.map(a => `<button class="${a.cls || ''}${a.disabled ? ' buy-unavail' : ''}"${a.disabled ? ' disabled' : ''} onclick="pywebview.api.park_action('${a.cmd}','${zid}').then(refreshState)">${tr(a.label)}</button>`).join('')}</div>`
    : '';
  const closeBtnHtml = actions.length === 0
    ? `<button class="xs" onclick="pywebview.api.dismiss_park_prompt('${zid}').then(refreshState)">✕</button>`
    : '';
  const html = `
    <div class="park-popup-hdr">
      <span class="park-popup-hdr-left">${tr(pp.title)}</span>
      <span class="park-popup-hdr-right">
        ${payBadgeHtml}
        ${tagsHtml}
        ${closeBtnHtml}
      </span>
    </div>
    ${itemHtml}
    ${routeHtml}
    ${linesHtml}
    ${infoHtml}
    ${btnsHtml}
  `;
  const kindCls = (pp.kind === 'fine') ? ' fine'
    : (pp.kind === 'payment' ? ' payment'
    : (pp.kind === 'tutorial' ? ' tutorial'
    : (pp.kind === 'shift' || pp.kind === 'event' ? ' shift'
    : (pp.kind === 'repair' ? ' repair' : ''))));
  const bgMap = { fine: '#180C0F', payment: '#12141A', tutorial: '#0D1520', shift: '#0C1510', event: '#0C1510', repair: '#16120B' };
  const bgCol = bgMap[pp.kind] || '#17161B';
  if (hostEl) hostEl.style.background = bgCol;
  document.documentElement.style.background = bgCol;
  document.body.style.background = bgCol;
  const clsTarget = 'park-popup show' + kindCls;
  const changed = (html !== LAST_POPUP_HTML) || !POPUP_SHOWN || (pillEl.className !== clsTarget);
  LAST_POPUP_HTML = html;
  pillEl.className = clsTarget;
  setHtmlCached('park-popup', html);
  // Equalize all inline buy buttons in this popup to the width of the longest one (re-run after font/layout settle)
  const eqBuy = () => {
    const buyBtns = pillEl.querySelectorAll('.inline-buy-btn');
    if (buyBtns.length > 1) {
      buyBtns.forEach(b => { b.style.minWidth = ''; b.style.width = 'max-content'; });
      void pillEl.offsetWidth;
      let maxBw = 0;
      buyBtns.forEach(b => { maxBw = Math.max(maxBw, Math.ceil(Math.max(b.getBoundingClientRect().width, b.scrollWidth))); });
      if (maxBw > 0) buyBtns.forEach(b => { b.style.width = maxBw + 'px'; b.style.minWidth = maxBw + 'px'; });
    }
  };
  eqBuy();
  if (changed) {
    syncPopupSize(true);
    requestAnimationFrame(() => { eqBuy(); syncPopupSize(true); });
    setTimeout(() => { eqBuy(); if (POPUP_SHOWN) syncPopupSize(true); }, 70);
    setTimeout(() => { eqBuy(); if (POPUP_SHOWN) syncPopupSize(true); }, 180);
  }
}

function toggleProfile(forceState) {
  PROFILE_OPEN = (typeof forceState === 'boolean') ? forceState : !PROFILE_OPEN;
  const drawer = document.getElementById('profile-drawer');
  const dock = document.getElementById('career-dock');
  const chev = document.getElementById('dock-chevron');
  if (drawer) drawer.classList.toggle('open', PROFILE_OPEN);
  if (dock) dock.classList.toggle('expanded', PROFILE_OPEN);
  if (chev) chev.textContent = PROFILE_OPEN ? '▼' : '▲';
  if (PROFILE_OPEN && STATE) renderProfileDrawer(STATE);
}

function renderProfileDrawer(s) {
  const p = s.profile;
  if (!p) return;
  const v = p.veh || {};
  const foodCol = p.food_pct > 25 ? '#F4F4F6' : (p.food_pct > 10 ? 'var(--gold)' : 'var(--red)');
  const enerCol = p.energy_pct > 25 ? '#F4F4F6' : (p.energy_pct > 10 ? 'var(--gold)' : 'var(--red)');
  const fuelCol = v.fuel_pct > 25 ? '#F4F5F7' : (v.fuel_pct > 12 ? 'var(--gold)' : 'var(--red)');
  const dmgCls = v.damage_pct >= 25 ? 'red' : (v.damage_pct > 0 ? 'gold' : 'green');
  const wearCls = v.wear_pct >= 65 ? 'red' : (v.wear_pct >= 35 ? 'gold' : '');
  const xpTxt = p.xp_next_lvl > 0 ? `${p.xp_in_lvl.toLocaleString()} / ${p.xp_next_lvl.toLocaleString()} XP` : `MAX LEVEL (${p.xp_total.toLocaleString()} XP)`;
  const SVG_BOLT = `<svg viewBox="0 0 24 24" fill="currentColor" style="width:12px;height:12px;display:block;flex-shrink:0;"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`;
  const boostBadge = p.boost_min > 0 ? `<span class="tag ico-inline" style="background:rgba(56,189,248,0.2);color:#F4F5F7;">${SVG_BOLT}<span>BOOST ${p.boost_min}m</span></span>` : '';
  const freeRepBadge = p.free_repair ? `<span class="tag" style="background:rgba(34,197,94,0.22);color:#4ADE80;">FREE REPAIR CREDIT</span>` : '';

  const SVG_STAR = `<svg class="star-svg" viewBox="0 0 24 24" fill="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>`;

  setHtmlCached('profile-body', `
    <div class="prof-hero-bar">
      <span class="dock-money num">${Math.round(s.balance).toLocaleString()} €</span>
      <div class="dock-stats-right">
        <span class="dock-lvl num">LVL ${s.level}</span>
        <span class="car-spec-sep">·</span>
        <span class="dock-rep num">${SVG_STAR}<span>${s.rating.toFixed(1)}</span></span>
      </div>
    </div>

    <div class="prof-sec accent-red">
      <div class="prof-sec-title"><span>DRIVER VITALS &amp; PROGRESSION</span><span>${boostBadge}</span></div>
      <div class="prof-bar-block">
        <div class="prof-bar-hdr"><span>LVL ${s.level} / 20 · ${p.level_title || 'Rookie'} · ${p.license}</span><span style="color:var(--dim);">${xpTxt}</span></div>
        <div class="progress-wrap"><div class="progress-fill" style="width:${p.xp_pct}%;background:#F8FAFC;"></div></div>
      </div>
      <div class="prof-grid">
        <div class="prof-bar-block">
          <div class="prof-bar-hdr"><span>NUTRITION</span><span style="color:${foodCol};">${Math.round(p.food_pct)}%</span></div>
          <div class="progress-wrap"><div class="progress-fill" style="width:${p.food_pct}%;background:${foodCol};"></div></div>
        </div>
        <div class="prof-bar-block">
          <div class="prof-bar-hdr"><span>ENERGY</span><span style="color:${enerCol};">${Math.round(p.energy_pct)}%</span></div>
          <div class="progress-wrap"><div class="progress-fill" style="width:${p.energy_pct}%;background:${enerCol};"></div></div>
        </div>
      </div>
      <div class="prof-grid">
        <div class="prof-stat"><span class="prof-stat-k">Net Worth</span><span class="prof-stat-v green">${p.net_worth.toLocaleString()} €</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Active Debt</span><span class="prof-stat-v ${p.debt > 0 ? 'red' : ''}">${p.debt > 0 ? '-' + p.debt.toLocaleString() + ' €' : '0 €'}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Sponsor</span><span class="prof-stat-v no-i18n">${esc(p.sponsor)}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">License</span><span class="prof-stat-v cyan">${p.license}</span></div>
      </div>
    </div>

    <div class="prof-sec accent-cyan">
      <div class="prof-sec-title"><span>ACTIVE VEHICLE</span><span>${freeRepBadge}</span></div>
      <div class="prof-veh-name">${v.name || 'No Active Vehicle'}</div>
      <div class="prof-veh-sub">${v.ownership || 'No vehicle in session'}${v.has_car ? ' · ' + v.legal : ''}</div>
      ${v.has_car ? `
      <div class="prof-bar-block">
        <div class="prof-bar-hdr"><span>FUEL TANK</span><span style="color:${fuelCol};">${v.fuel_l.toFixed(1)} / ${Math.round(v.max_fuel_l)} L (${Math.round(v.fuel_pct)}%)</span></div>
        <div class="progress-wrap"><div class="progress-fill" style="width:${v.fuel_pct}%;background:${fuelCol};"></div></div>
      </div>
      <div class="prof-grid">
        <div class="prof-stat"><span class="prof-stat-k">Variant</span><span class="prof-stat-v no-i18n">${esc(v.variant)}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Trim</span><span class="prof-stat-v no-i18n">${esc(v.trim)}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Insurance</span><span class="prof-stat-v cyan">${esc(tr(v.insurance || p.ins_summary))}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Cargo / Seats</span><span class="prof-stat-v">${esc(tr(v.cargo))} · ${esc(tr(v.seats_txt))}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Damage</span><span class="prof-stat-v ${dmgCls}">${Math.round(v.damage_pct)}%</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Car Odometer</span><span class="prof-stat-v">${fmtDist(v.odometer_km, 1)}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Oil &amp; Brakes</span><span class="prof-stat-v ${wearCls}">${Math.max(0, Math.round(100 - v.wear_pct))}%</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Resale Value</span><span class="prof-stat-v green">${v.resale > 0 ? v.resale.toLocaleString() + ' €' : '—'}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Workshop Spend</span><span class="prof-stat-v">${v.workshop_spend > 0 ? v.workshop_spend.toLocaleString() + ' €' : '0 €'}</span></div>
      </div>` : ''}
    </div>

    ${(() => {
      const ps = p.session || { session_min: 1, session_earned: 0, session_spent: 0, session_net: 0, session_km: 0, session_jobs: 0, costs: {} };
      const c = ps.costs || { fuel: 0, repairs: 0, fines: 0, rentals: 0, other: 0 };
      const net = Number(ps.session_net || 0);
      const netCls = net >= 0 ? 'green' : 'red';
      const netStr = (net >= 0 ? '+' : '-') + Math.abs(net).toLocaleString() + ' €';
      return `
      <div class="prof-sec accent-gold">
        <div class="prof-sec-title"><span>THIS SESSION · EARNED VS SPENT</span><span class="num" style="color:var(--dim);">${ps.session_min} min · ${fmtDist(ps.session_km, 1)}</span></div>
        <div class="prof-grid">
          <div class="prof-stat"><span class="prof-stat-k">Earned</span><span class="prof-stat-v green">+${(ps.session_earned || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">Spent</span><span class="prof-stat-v red">-${(ps.session_spent || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">Session Net</span><span class="prof-stat-v ${netCls}">${netStr}</span></div>
          <div class="prof-stat"><span class="prof-stat-k">Jobs Done</span><span class="prof-stat-v">${ps.session_jobs || 0}</span></div>
        </div>
        <div class="prof-cost-strip num">
          <span>Fuel: <strong>-${(c.fuel || 0).toLocaleString()} €</strong></span>
          <span>Repairs: <strong>-${(c.repairs || 0).toLocaleString()} €</strong></span>
          <span>Fines: <strong>-${(c.fines || 0).toLocaleString()} €</strong></span>
          <span>Rentals: <strong>-${(c.rentals || 0).toLocaleString()} €</strong></span>
          ${(c.other || 0) > 0 ? `<span>Other: <strong>-${c.other.toLocaleString()} €</strong></span>` : ''}
        </div>
      </div>`;
    })()}

    <div class="prof-sec accent-gold">
      <div class="prof-sec-title"><span>CAREER STATISTICS</span><span class="dock-rep num" style="font-size:12px;">${SVG_STAR}<span>${s.rating.toFixed(2)} (${p.rated_trips} rated)</span></span></div>
      <div class="prof-grid">
        <div class="prof-stat"><span class="prof-stat-k">Garage Fleet</span><span class="prof-stat-v">${p.cars_owned} / ${p.total_slots} cars</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Owned Garages</span><span class="prof-stat-v">${p.garages_owned} / ${p.total_garages}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Total Distance</span><span class="prof-stat-v cyan">${fmtDistInt(p.km_driven)}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Time Driven</span><span class="prof-stat-v cyan">${p.drive_time_str || '0m'}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Lifetime Earned</span><span class="prof-stat-v green">${p.total_earned.toLocaleString()} €</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Contracts Done</span><span class="prof-stat-v">${p.jobs_completed}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Cars Delivered</span><span class="prof-stat-v">${p.cars_delivered}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Daily Races</span><span class="prof-stat-v">${p.daily_races} (${p.wins}W · ${p.podiums}P)</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Time Trials</span><span class="prof-stat-v">${p.tt_beaten} / ${p.tt_total} stages</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Nordschleife BTG</span><span class="prof-stat-v gold">${p.btg_best}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Clean Ring Laps</span><span class="prof-stat-v">${p.clean_ring_laps ?? 0}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Eifel Landmarks</span><span class="prof-stat-v green">${p.pois_found ?? 0} / ${p.pois_total ?? 71}</span></div>
        <div class="prof-stat"><span class="prof-stat-k">Blitzer Fines</span><span class="prof-stat-v ${p.speed_fines > 0 ? 'red' : ''}">${p.speed_fines ?? 0}</span></div>
      </div>
    </div>

    <div class="prof-sec accent-red">
      <div class="prof-sec-title"><span>CAREER LEVELS &amp; UNLOCKS</span><span class="num" style="color:var(--gold);">LVL ${s.level} / 20</span></div>
      <div class="lvl-list">
        ${(p.level_milestones || []).map(m => `
          <div class="lvl-row ${m.unlocked ? 'done' : (m.is_next ? 'next' : '')}">
            <div class="lvl-top">
              <span class="lvl-tag num">LVL ${m.level} · ${m.title}</span>
              <span class="lvl-state ${m.unlocked ? 'done' : (m.is_next ? 'next' : '')}">${m.unlocked ? 'UNLOCKED' : (m.is_next ? 'NEXT' : 'LOCKED')}</span>
            </div>
            <div class="lvl-desc">${m.unlocks}</div>
          </div>
        `).join('')}
      </div>
    </div>

    <div class="prof-sec accent-cyan">
      <div class="prof-sec-title"><span>ACHIEVEMENTS &amp; MILESTONES</span><span class="num" style="color:var(--gold);">${p.ach_done ?? 0} / ${p.ach_total ?? 22}</span></div>
      <div class="ach-list">
        ${(p.achievements || []).slice().sort((a, b) => (a.unlocked ? 1 : 0) - (b.unlocked ? 1 : 0)).map(a => `
          <div class="ach-row ${a.unlocked ? 'done' : ''}">
            <div style="min-width:0;">
              <div class="ach-name">${a.unlocked ? '✓ ' : ''}${a.name}</div>
              <div class="ach-desc">${a.desc}</div>
            </div>
            <span class="ach-rew num">${a.unlocked ? 'DONE' : ('+' + a.reward.toLocaleString() + ' €')}</span>
          </div>
        `).join('')}
      </div>
    </div>
  `);
}

function openApp(id) {
  if (PROFILE_OPEN) toggleProfile(false);
  ACTIVE_APP = id;
  const shell = document.getElementById('phone-shell');
  if (shell) shell.dataset.app = id;
  document.querySelectorAll('.app-screen').forEach(s => s.classList.remove('active'));
  document.getElementById('app-' + id).classList.add('active');
  if (window.pywebview && pywebview.api && pywebview.api.set_phone_app) {
    pywebview.api.set_phone_app(id);
  }
  if (STATE) renderActiveApp(STATE);
}

function buildMissionCardHtml(m) {
  const SVG_PIN   = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/></svg>`;
  const SVG_CLK   = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/></svg>`;
  const SVG_COMF  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><circle cx="9" cy="10" r="1" fill="currentColor"/><circle cx="15" cy="10" r="1" fill="currentColor"/></svg>`;
  const SVG_BOX   = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><polyline points="3.3 8 12 13 20.7 8"/><line x1="12" y1="13" x2="12" y2="21"/></svg>`;
  const SVG_CAR   = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/></svg>`;
  const SVG_FLAG  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M4 21V4h12l-2 4 2 4H4"/></svg>`;
  const SVG_TAXI  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="9" y="3" width="6" height="3"/><path d="M5 17H3v-5l2-6h14l2 6v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/></svg>`;
  const SVG_FLAME = `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2c.7 3.2-1.8 5.2-1.8 7.5 0 1.4 1 2.5 2.3 2.5 1.7 0 2.7-1.6 2.7-3.4 2.3 1.7 3.8 4.4 3.8 7.4a7 7 0 1 1-14 0c0-3.7 2.2-6.7 4.7-9.1.7-.7 1.6-1.8 2.3-4.9z"/></svg>`;
  const SVG_ARROW = `<svg viewBox="0 0 24 24" fill="currentColor"><polygon points="12 2 20 20 12 15.5 4 20 12 2"/></svg>`;

  const catIcon = (m.title === 'CARGO' || m.title === 'FREIGHT') ? SVG_BOX
    : (m.title === 'DAILY RACE' || m.title === 'CIRCUIT RACE' || m.title === 'EIFEL SPRINT' || m.title === 'SPRINT RACE' || m.title === 'NORDSCHLEIFE') ? SVG_FLAG
    : (m.title === 'TIME TRIAL' || m.title === 'TIME ATTACK') ? SVG_CLK
    : (m.title === 'TAXI' || m.title === 'RING TAXI') ? SVG_TAXI
    : SVG_CAR;

  const phase = m.phase || (m.has_pace_bar ? 'dropoff' : 'pickup');
  const isPickupOnly = (phase === 'pickup' || phase === 'ready');
  const isLoading = (phase === 'loading');
  const isUnloading = (phase === 'unloading');
  const showMissionBars = (phase === 'dropoff' || phase === 'unloading' || !m.phase);

  // Direction Arrow + Live Distance toward next waypoint (pickup or drop-off)
  const hasArrow = (m.nav_angle !== null && m.nav_angle !== undefined);
  const arrowHtml = hasArrow
    ? `<span class="mc-nav-arrow" title="Direction to waypoint"><span style="display:inline-flex;transform:rotate(${Number(m.nav_angle).toFixed(1)}deg);">${SVG_ARROW}</span></span>`
    : SVG_PIN;
  // Only show distance next to route when progress bar isn't already showing destination distance!
  const showDistOnRoute = (isPickupOnly || isLoading || !m.has_pace_bar);
  const navDistHtml = (showDistOnRoute && m.nav_dist) ? `<span class="mc-nav-dist num">${esc(convertUnitsText(m.nav_dist))}</span>` : '';

  const subjSubHtml = m.subject_sub ? `<div class="mc-subj-sub no-i18n">${esc(m.subject_sub)}</div>` : '';
  const destSubHtml = m.dest_preview ? `<div class="mc-dest-sub no-i18n">${SVG_FLAG}<span>${esc(convertUnitsText(m.dest_preview))}</span></div>` : '';
  const streakTag = m.shift_streak_pct > 0 ? ` · +${m.shift_streak_pct}%` : '';

  // Clean Loading Bar ONLY (no % or seconds!)
  let holdHtml = '';
  if ((isLoading || isUnloading) && m.hold_pct > 0 && m.hold_label) {
    const hp = Math.max(0, Math.min(100, Number(m.hold_pct)));
    holdHtml = `
      <div class="mc-hold-row">
        <div class="mc-hold-hdr"><span>${esc(tr(m.hold_label))}</span></div>
        <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${hp.toFixed(1)}%;background:#4ADE80;"></div></div>
      </div>`;
  }

  let barsBlock = '';
  if (showMissionBars && !isPickupOnly && !isLoading) {
    const timePct = Math.max(0, Math.min(100, Number(m.time_pct || 0)));
    const distPct = Math.max(0, Math.min(100, Number(m.dist_pct || 0)));
    const hasPace = !!m.has_pace_bar;
    let tCol = '#CBD5E1';
    let mCol = '#4ADE80';
    if (hasPace) {
      const behind = timePct - distPct;
      if (behind <= 0) { tCol = '#CBD5E1'; mCol = '#4ADE80'; }
      else if (behind < 15 && timePct < 88) { tCol = 'var(--gold)'; mCol = '#FDE047'; }
      else { tCol = 'var(--red)'; mCol = '#FF4D5E'; }
    }
    const markerHtml = hasPace
      ? `<div class="mc-dist-marker" style="left:${distPct.toFixed(1)}%;background:${mCol};color:${mCol};"></div>`
      : '';
    const distHdrHtml = m.dist_label
      ? `<span class="mc-bar-ico" style="color:${hasPace ? mCol : '#C5CCD8'};">${SVG_PIN}<span>${esc(tr(m.dist_label))}</span></span>`
      : '';

    let condHtml = '';
    if (m.cond_label) {
      const cp = Math.round(m.cond_pct);
      const isAdr = (m.cond_label === 'ADRENALINE');
      const cCol = isAdr
        ? (cp >= 80 ? '#4ADE80' : (cp >= 45 ? '#F8FAFC' : '#FF2A3B'))
        : (cp >= 70 ? '#F4F5F7' : (cp >= 40 ? 'var(--gold)' : 'var(--red)'));
      const cIco = isAdr ? SVG_FLAME : ((m.cond_label === 'COMFORT') ? SVG_COMF : (m.cond_label === 'CARGO' ? SVG_BOX : SVG_CAR));
      const regTag = (!isUnloading && m.cond_regen) ? ` <span style="color:#4ADE80;">▲</span>` : '';
      const valTxt = (m.cond_label === 'CAR') ? `${cp}%` : `${cp}%`;
      condHtml = `
        <div class="mc-bar-row">
          <div class="mc-bar-hdr"><span class="mc-bar-ico" title="${tr(m.cond_label)}">${cIco}<span>${tr(m.cond_label)}</span>${regTag}</span><span style="color:${cCol};">${valTxt}</span></div>
          <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${cp}%;background:${cCol};"></div></div>
        </div>`;
    }
    if (m.extra_dmg_pct !== null && m.extra_dmg_pct !== undefined) {
      const dPct = Math.max(0, Math.min(100, Math.round(m.extra_dmg_pct)));
      const intact = 100 - dPct;
      const dCol = dPct >= 25 ? 'var(--red)' : (dPct > 0 ? 'var(--gold)' : '#F4F5F7');
      condHtml += `
        <div class="mc-bar-row">
          <div class="mc-bar-hdr"><span class="mc-bar-ico" title="Damage">${SVG_CAR}<span>DMG</span></span><span style="color:${dCol};">${dPct}%</span></div>
          <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${intact}%;background:${dCol};"></div></div>
        </div>`;
    }

    barsBlock = `
      <div class="mc-bar-row">
        <div class="mc-bar-hdr">
          <span class="mc-bar-ico" style="color:${hasPace ? tCol : '#F4F5F7'};" title="Time">${SVG_CLK}<span>${esc(m.time_label)}</span></span>
          ${distHdrHtml}
        </div>
        <div class="mc-pace-wrap">
          <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${timePct.toFixed(1)}%;background:${tCol};"></div></div>
          ${markerHtml}
        </div>
      </div>
      ${condHtml}
    `;
  }

  const mcTagsHtml = renderTagPills((m.tags && m.tags.length) ? m.tags : (m.tier ? [m.tier + streakTag] : []));
  const estPayHtml = (m.est_payout && Number(m.est_payout) > 0)
    ? `<span class="mc-pay">${Math.round(Number(m.est_payout)).toLocaleString()} €</span>`
    : (streakTag ? `<span class="mc-tier">${esc(streakTag.trim())}</span>` : '');
  return `
    <div class="mc-top">
      <span class="mc-cat">${catIcon}<span>${esc(tr(m.title))}</span></span>
      <span class="mc-top-right">${estPayHtml}${mcTagsHtml}</span>
    </div>
    <div class="mc-subj no-i18n">${esc(m.subject)}</div>
    ${subjSubHtml}
    <div class="mc-nav-row">
      <span class="mc-nav-left">${arrowHtml}<span class="no-i18n">${esc(tr(m.route))}</span></span>
      ${navDistHtml}
    </div>
    ${destSubHtml}
    ${isLoading ? holdHtml : (barsBlock + (isUnloading ? holdHtml : ''))}
  `;
}

function goHome() { openApp('home'); }

window.addEventListener('keydown', e => {
  const tag = (e.target && e.target.tagName || '').toLowerCase();
  const typing = ['input', 'textarea', 'select'].includes(tag);
  if (e.key === 'Tab' && !e.altKey && !e.ctrlKey) {
    // Prevent WebView2 focus traversal; Win32 hotkey_worker handles TAB / Shift+TAB authoritatively (zero double-fire!)
    e.preventDefault();
    if (document.activeElement && typeof document.activeElement.blur === 'function') {
      document.activeElement.blur();
    }
    return;
  }
  if (!typing && (e.key === 'm' || e.key === 'M') && !e.ctrlKey && !e.altKey && !e.metaKey) {
    if (window.pywebview && pywebview.api && pywebview.api.focus_game_key) {
      e.preventDefault();
      pywebview.api.focus_game_key('M');
    }
    return;
  }
  if (e.key === 'Escape') {
    const cm = document.getElementById('close-confirm-modal');
    if (cm && cm.style.display !== 'none') openCloseConfirm(false);
    else if (PROFILE_OPEN) toggleProfile(false);
    else if (ACTIVE_APP !== 'home') goHome();
  }
});

function showNotifications(msg, kind) {
  if (!IS_PILLS) {
    if (window.pywebview && pywebview.api) pywebview.api.push_notice(msg, kind || 'info');
    return;
  }
  const ub = document.getElementById('under-banner');
  if (!ub) return;
  clearTimeout(window._toastT);
  clearTimeout(window._toastOutT);
  ub.textContent = tr(msg).toUpperCase();
  ub.className = 'under-pill-banner show ' + (kind || 'info');

  window._toastT = setTimeout(() => {
    ub.classList.remove('show');
    ub.classList.add('hiding');
    window._toastOutT = setTimeout(() => {
      ub.className = 'under-pill-banner';
      requestAnimationFrame(syncCompactSize);
    }, 230);
  }, 11000);
  requestAnimationFrame(syncCompactSize);
}

function setHtmlCached(id, html) {
  if (CACHE[id] !== html) {
    CACHE[id] = html;
    const el = document.getElementById(id);
    if (el) {
      el.innerHTML = html;
      if (typeof applyI18nToContainer === 'function' && (window.UI_LANG !== 'en' || window.UI_UNIT !== 'km')) {
        applyI18nToContainer(el);
      }
    }
  }
}

function buildReceiptHtml(r, showAck) {
  if (!r) return '';
  const full = Math.max(1, Math.min(5, Math.round(r.stars)));
  const stars = '★'.repeat(full) + '☆'.repeat(5 - full);
  const tips = (r.speed_tip + r.comfort_tip).toFixed(0);
  return `
    <div style="display:flex;justify-content:space-between;align-items:center;">
      <span class="receipt-stars">${stars} ${full}/5</span>
      <span class="num" style="font-size:12px;color:var(--dim);">${r.time_mmss}</span>
    </div>
    <div style="font-size:12px;font-weight:600;color:#fff;">${r.title} -> ${r.dest}</div>
    <div class="receipt-row"><span>Base Fare:</span><span>+${r.base.toFixed(0)} EUR</span></div>
    <div class="receipt-row" style="color:var(--cyan);"><span>Speed & Smooth Tips:</span><span>+${tips} EUR</span></div>
    ${r.deductions > 0 ? `<div class="receipt-row" style="color:var(--red);"><span>Penalties / Damage:</span><span>-${r.deductions.toFixed(0)} EUR</span></div>` : ''}
    ${r.loan_paid > 0 ? `<div class="receipt-row" style="color:var(--amber);"><span>Bank Loan Auto-Pay (25%):</span><span>-${r.loan_paid.toFixed(0)} EUR</span></div>` : ''}
    <div class="receipt-row" style="color:var(--green);font-weight:600;border-top:1px solid rgba(255,255,255,0.1);padding-top:3px;margin-top:2px;">
      <span>TOTAL CREDITED (+${r.xp} XP):</span><span>+${r.total.toFixed(0)} EUR</span>
    </div>
    ${showAck ? `<button class="green xs" style="margin-top:6px;width:100%;" onclick="pywebview.api.park_action('ack_job_receipt','__job_receipt__').then(refreshState)">${esc(tr('OK'))}</button>` : ''}
  `;
}

let _BUY_CONFIRM_CB = null;
function askBuyConfirm(title, desc, btnLbl, cb, descHtml) {
  _BUY_CONFIRM_CB = cb;
  const m = document.getElementById('buy-confirm-modal');
  const t = document.getElementById('buy-confirm-title');
  const d = document.getElementById('buy-confirm-desc');
  const b = document.getElementById('buy-confirm-ok');
  if (t) t.textContent = title || 'CONFIRM PURCHASE';
  if (d) {
    if (descHtml) d.innerHTML = descHtml;
    else d.textContent = desc || '';
  }
  if (b) b.textContent = btnLbl || 'Confirm';
  if (m) m.style.display = 'flex';
}
function closeBuyConfirm() {
  _BUY_CONFIRM_CB = null;
  const m = document.getElementById('buy-confirm-modal');
  if (m) m.style.display = 'none';
}
function execBuyConfirm() {
  const cb = _BUY_CONFIRM_CB;
  closeBuyConfirm();
  if (typeof cb === 'function') cb();
}

function buyCar(isFinance) {
  if (!SEL.dealer) return showNotifications("Select a vehicle first", "error");
  const car = (STATE && STATE.dealer_cars || []).find(c => c.id === SEL.dealer);
  const cName = car ? car.name : SEL.dealer;
  const vObj = car && car.variants ? (car.variants[VAR_IDX] || car.variants[0]) : null;
  const tObj = vObj && vObj.trims ? (vObj.trims[TRIM_IDX] || vObj.trims[0]) : null;
  const price = tObj ? Number(tObj.price || 0) : Number(car && car.price || 0);
  const cid = SEL.dealer, ti = TRIM_IDX, vi = VAR_IDX;
  if (isFinance) {
    const down = Math.round(price * 0.25);
    const rem = Math.max(0, price - down);
    const fin = Math.round(rem * 1.055);
    const fee = Math.max(0, fin - rem);
    const descHtml = `
      <div class="fin-receipt num">
        <div class="fin-kv-row"><span>${esc(tr('Car Price'))}</span><strong>${price.toLocaleString()} €</strong></div>
        <div class="fin-kv-row"><span>${esc(tr('Down Payment (25% now)'))}</span><strong style="color:#4ADE80;">-${down.toLocaleString()} €</strong></div>
        <div class="fin-kv-row"><span>${esc(tr('Remaining Principal'))}</span><strong>${rem.toLocaleString()} €</strong></div>
        <div class="fin-kv-row"><span>${esc(tr('Financing Fee (5.5%)'))}</span><strong style="color:#FCA5A5;">+${fee.toLocaleString()} €</strong></div>
        <div class="fin-kv-row fin-rcpt-total"><span>${esc(tr('Total Loan'))}</span><strong style="color:var(--cyan);">${fin.toLocaleString()} €</strong></div>
        <div class="fin-rcpt-note">${esc(tr('25% of every job, race & Time Attack payout auto-pays it off.'))}</div>
      </div>
    `;
    askBuyConfirm(
      `FINANCE ${cName.toUpperCase()}?`,
      '',
      `Finance (${down.toLocaleString()} €)`,
      () => pywebview.api.buy_car(cid, ti, true, vi).then(refreshState),
      descHtml
    );
  } else {
    const balNow = Number((STATE && STATE.balance) || 0);
    const balAfter = balNow - price;
    const descHtml = `
      <div class="fin-receipt num">
        <div class="fin-kv-row"><span>${esc(tr('Car Price'))}</span><strong>${price.toLocaleString()} €</strong></div>
        <div class="fin-kv-row fin-rcpt-total"><span>${esc(tr('Balance After'))}</span><strong style="color:${balAfter >= 0 ? '#4ADE80' : '#FCA5A5'};">${Math.round(balAfter).toLocaleString()} €</strong></div>
      </div>
    `;
    askBuyConfirm(
      `BUY ${cName.toUpperCase()}?`,
      '',
      `Buy (${price.toLocaleString()} €)`,
      () => pywebview.api.buy_car(cid, ti, false, vi).then(refreshState),
      descHtml
    );
  }
}
function activateCar() { if (SEL.owned) pywebview.api.activate_car(SEL.owned).then(refreshState); }
function serviceCar() { if (SEL.owned) pywebview.api.service_car(SEL.owned).then(refreshState); }
function sellCar() { if (SEL.owned) pywebview.api.sell_car(SEL.owned).then(refreshState); }
function buyGarage() {
  if (!SEL.garage) return showNotifications("Select an official garage first", "error");
  const g = (STATE && STATE.garages || []).find(x => x.id === SEL.garage);
  const gid = SEL.garage;
  const desc = g ? `Buy ${g.name} (${g.slots} slots) for ${Number(g.price || 0).toLocaleString()} €?` : 'Complete garage purchase?';
  askBuyConfirm('BUY GARAGE?', desc, g ? `Buy (${Number(g.price || 0).toLocaleString()} €)` : 'Buy', () => pywebview.api.buy_garage(gid).then(refreshState));
}
function buyCarInsConfirm(uid, tier, label, price) {
  askBuyConfirm(
    `BUY ${label.toUpperCase()}?`,
    `Cover this vehicle for 300 km at ${Number(price || 0).toLocaleString()} €?`,
    `Buy (${Number(price || 0).toLocaleString()} €)`,
    () => pywebview.api.buy_car_ins(uid, tier).then(refreshState)
  );
}

function resetCareer() {
  const now = Date.now();
  if (now - RESET_ARM > 5000) {
    RESET_ARM = now;
    showNotifications("Click Reset Save again within 5s to confirm wipe", "error");
    return;
  }
  RESET_ARM = 0;
  pywebview.api.reset_career().then(refreshState);
}

let _signSlideT = null;
function onSignSlider() {
  const r = parseInt(document.getElementById('rng-sign-r').value, 10) || 0;
  const b = parseInt(document.getElementById('rng-sign-b').value, 10) || 0;
  const lbl = document.getElementById('lbl-sign-xy');
  if (lbl) lbl.textContent = `R ${r} · B ${b}`;
  clearTimeout(_signSlideT);
  _signSlideT = setTimeout(() => {
    if (window.pywebview && pywebview.api) pywebview.api.set_sign_pos(r, b);
  }, 45);
}

let _gforceSlideT = null;
function onGforceSlider() {
  const gx = parseInt(document.getElementById('rng-gforce-x').value, 10) || 0;
  const gy = parseInt(document.getElementById('rng-gforce-y').value, 10) || 0;
  clearTimeout(_gforceSlideT);
  _gforceSlideT = setTimeout(() => {
    if (window.pywebview && pywebview.api && pywebview.api.set_gforce_pos) pywebview.api.set_gforce_pos(gx, gy);
  }, 45);
}

let _circlesSlideT = null;
function onCirclesSlider() {
  const cx = parseInt(document.getElementById('rng-circles-x').value, 10) || 0;
  const cy = parseInt(document.getElementById('rng-circles-y').value, 10) || 0;
  clearTimeout(_circlesSlideT);
  _circlesSlideT = setTimeout(() => {
    if (window.pywebview && pywebview.api && pywebview.api.set_circles_pos) pywebview.api.set_circles_pos(cx, cy);
  }, 45);
}

let _safeSlideT = null;
function onSafezoneSlider() {
  const hx = parseInt(document.getElementById('rng-safe-x').value, 10) || 0;
  const hy = parseInt(document.getElementById('rng-safe-y').value, 10) || 0;
  const lbl = document.getElementById('lbl-safe-xy');
  if (lbl) lbl.textContent = `H ${hx} · V ${hy} px`;
  clearTimeout(_safeSlideT);
  _safeSlideT = setTimeout(() => {
    if (window.pywebview && pywebview.api) pywebview.api.set_hud_safezone(hx, hy);
  }, 45);
}

function renderActiveApp(s) {
  if (ACTIVE_APP === 'home') {
    const ms = s.motorsport || {};
    const ev = ms.active_event;
    const shBadge = (s.shift_info && s.shift_info.active);
    const hasOffer = Boolean(shBadge && s.shift_info.pending_offer && !s.active_job);
    const bdDisp = document.getElementById('badge-dispatch');
    if (bdDisp) {
      bdDisp.style.display = (s.active_job || shBadge) ? 'inline-block' : 'none';
      bdDisp.textContent = hasOffer ? 'NEW' : (s.active_job ? 'ACTIVE' : 'SHIFT');
      bdDisp.classList.toggle('pulse', hasOffer);
    }
    const raceActive = Boolean(
      s.active_daily_race ||
      ms.pending_race ||
      (ev && (ev.kind === 'circuit_race' || ev.kind === 'sprint'))
    );
    const bdEl = document.getElementById('badge-daily');
    bdEl.style.display = raceActive ? 'inline-block' : 'none';
    bdEl.textContent = ms.pending_race ? 'CLAIM' : 'RACE';
    const btEl = document.getElementById('badge-tt');
    if (btEl) btEl.style.display = (ev && ev.kind === 'time_attack') ? 'inline-block' : 'none';
    const dmgCar = s.owned_cars.some(c => Number(c.damage_pct || 0) >= 1);
    const oilCar = !dmgCar && s.owned_cars.some(c => Number(c.wear_pct || 0) >= 65);
    const bwEl = document.getElementById('badge-wear');
    if (bwEl) {
      if (dmgCar) {
        bwEl.textContent = 'DMG';
        bwEl.style.display = 'inline-block';
      } else if (oilCar) {
        bwEl.textContent = 'OIL';
        bwEl.style.display = 'inline-block';
      } else {
        bwEl.style.display = 'none';
      }
    }

    const bdFin = document.getElementById('badge-finance');
    if (bdFin) {
      bdFin.style.display = s.active_road_uninsured ? 'inline-block' : 'none';
      bdFin.textContent = tr('NO INS');
    }
    const bdClub = document.getElementById('badge-club');
    if (bdClub) {
      const hasActiveSp = Boolean(ms.sponsor_data && ms.sponsor_data.active);
      const spOffers = ((ms.sponsor_data && ms.sponsor_data.offers) || []).length;
      const licReady = (ms.licenses || []).some(l => l.ready && !l.unlocked);
      bdClub.style.display = ((!hasActiveSp && spOffers > 0) || licReady) ? 'inline-block' : 'none';
      bdClub.textContent = tr(licReady ? 'READY' : 'NEW');
    }

    const hr = document.getElementById('home-receipt');
    const hg = document.getElementById('home-guide');
    const recHome = s.pending_job_receipt || s.last_receipt;
    if (recHome) {
      hr.style.display = 'flex';
      hg.style.display = 'none';
      setHtmlCached('home-receipt', buildReceiptHtml(recHome, Boolean(s.pending_job_receipt)));
    } else {
      hr.style.display = 'none';
      hg.style.display = 'block';
    }
    return;
  }

  if (ACTIVE_APP === 'dispatch') {
    const refBtn = document.getElementById('btn-board-refresh');
    const sh = s.shift_info || { active: false, options: [] };
    if (s.active_job) {
      if (refBtn) refBtn.style.visibility = 'hidden';
      const j = s.active_job;
      document.getElementById('dispatch-idle').style.display = 'none';
      document.getElementById('dispatch-active').style.display = 'flex';
      const mirEl = document.getElementById('phone-mission-mirror');
      if (mirEl && s.hud_mission) {
        const m = s.hud_mission;
        mirEl.className = 'mission-card phone-mirror' + (m.frozen ? ' frozen-bars' : '');
        setHtmlCached('phone-mission-mirror', buildMissionCardHtml(m));
      }
      const stopBtn = document.getElementById('btn-stop-shift-live');
      if (stopBtn) stopBtn.style.display = sh.active ? 'block' : 'none';

      const isPickup = j.stage === 'pickup';
      const isReady = j.stage === 'ready';
      const isTfTaxi = (j.kind === 'tf_taxi' || j.kind === 'tf_client_car');
      const isTfClient = (j.kind === 'tf_client_car');
      const hintEl = document.getElementById('job-auto-hint');
      if (hintEl) {
        if (isTfClient) {
          hintEl.textContent = isPickup ? "Swap into client car at TF Garage." : (isReady ? "Cross TF Gate to start Nordschleife lap." : "Finish lap and stop at TF Garage.");
        } else if (isTfTaxi) {
          hintEl.textContent = isPickup ? "Stop at Touristenfahrten to board." : (isReady ? "Cross TF Gate to start Nordschleife lap." : "Return and stop at Touristenfahrten.");
        } else if (j.kind === 'car_delivery') {
          hintEl.textContent = isPickup ? "Swap into target car at origin garage." : (isReady ? "Drive off to start timer." : "Stop at destination to complete handover.");
        } else {
          hintEl.textContent = isPickup ? "Stop at pickup point to load." : (isReady ? "Drive off to start timer." : "Stop at destination to unload.");
        }
      }
    } else {
      if (refBtn) refBtn.style.visibility = 'visible';
      document.getElementById('dispatch-idle').style.display = 'flex';
      document.getElementById('dispatch-active').style.display = 'none';

      const SVG_SH_TAXI = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="9" y="3" width="6" height="3"/><path d="M5 17H3v-5l2-6h14l2 6v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/></svg>`;
      const SVG_SH_DEL  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><polyline points="3.3 8 12 13 20.7 8"/><line x1="12" y1="13" x2="12" y2="21"/></svg>`;
      const SVG_SH_RING = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M4 21V4h13l-2.5 4.5L17 13H4"/></svg>`;
      const SH_ICO = { taxi: SVG_SH_TAXI, freight: SVG_SH_DEL, tf_taxi: SVG_SH_RING };

      const shBar = document.getElementById('shift-banner');
      const shSec = document.getElementById('shift-section');
      if (sh.active) {
        if (shSec) shSec.style.display = 'none';
        if (shBar) {
          shBar.style.display = 'flex';
          const strkTxt = sh.streak_pct > 0 ? `${tr('Streak')} +${sh.streak_pct}%` : `${sh.jobs_done} ${tr('done')}`;
          let bodyHtml = '';
          let btnsHtml = `<button class="danger xs" onclick="pywebview.api.stop_shift().then(refreshState)">${esc(tr('End Shift'))}</button>`;
          if (sh.pending_offer) {
            const po = sh.pending_offer;
            const poTags = renderTagPills((po.tags && po.tags.length) ? po.tags : (po.tier ? [po.tier] : []));
            const pkTxt = (po.pickup_km && Number(po.pickup_km) > 0) ? `${tr('Pickup')} ${fmtDist(po.pickup_km, 1)} · ` : '';
            bodyHtml = `
              <div class="offer-item-line no-i18n">${esc(po.title)}</div>
              <div class="offer-route-line no-i18n">${esc(pkTxt)}${esc(po.route)}${po.dist_km ? ` (${fmtDist(po.dist_km, 1)})` : ''}</div>`;
            btnsHtml = `
              <button class="green xs" onclick="pywebview.api.accept_shift_offer().then(refreshState)">${esc(tr('Accept'))}</button>
              <button class="amber xs" onclick="pywebview.api.decline_shift_offer().then(refreshState)">${esc(tr('Decline'))}</button>
              <button class="danger xs" onclick="pywebview.api.stop_shift().then(refreshState)">${esc(tr('End Shift'))}</button>`;
            setHtmlCached('shift-banner', `
              <div class="shift-active-top">
                <span>${esc(tr('ON DUTY'))} · ${esc(tr(sh.name).toUpperCase())}</span>
                <span class="mc-top-right"><span class="mc-pay">${Math.round(po.payout).toLocaleString()} €</span>${poTags}</span>
              </div>
              ${bodyHtml}
              <div class="shift-active-btns">${btnsHtml}</div>
            `);
          } else {
            if (sh.no_jobs_msg) {
              bodyHtml = `<div class="shift-active-sub" style="color:var(--gold);">${esc(tr('No other jobs available right now.'))}</div>`;
              btnsHtml = `
                <button class="cyan xs" onclick="pywebview.api.retry_shift_search().then(refreshState)">${esc(tr('Wait'))}</button>
                <button class="danger xs" onclick="pywebview.api.stop_shift().then(refreshState)">${esc(tr('End Shift'))}</button>`;
            } else {
              bodyHtml = `<div class="shift-active-sub">${esc(tr('Searching'))} (${esc(tr(sh.name))})</div>`;
            }
            setHtmlCached('shift-banner', `
              <div class="shift-active-top">
                <span>${esc(tr('ON DUTY'))} · ${esc(tr(sh.name).toUpperCase())}</span>
                <span class="num">${strkTxt}</span>
              </div>
              ${bodyHtml}
              <div class="shift-active-btns">${btnsHtml}</div>
            `);
          }
        }
      } else {
        if (shBar) shBar.style.display = 'none';
        if (shSec) shSec.style.display = 'flex';
        const opts = sh.options || [];
        setHtmlCached('shift-btn-grid', opts.map(o => {
          const cls = `shift-card kind-${o.kind}` + (o.eligible ? (o.is_max ? ' max-tier' : '') : ' locked');
          const clk = o.eligible ? `onclick="pywebview.api.start_shift('${o.kind}').then(refreshState)"` : '';
          const tierDisp = tr(o.tier);
          const tierTxt = o.eligible ? (o.is_max ? `★ ${tierDisp}` : tierDisp) : `🔒 ${tierDisp}`;
          return `<button class="${cls}" ${clk} title="${esc(o.eligible ? (tr(o.name) + ' (' + tierDisp + ')') : tr(o.lock_reason))}">
            <span class="shift-ico-box">${SH_ICO[o.kind] || SVG_SH_TAXI}</span>
            <span class="shift-card-body">
              <span class="shift-card-top">
                <span class="shift-btn-name">${esc(tr(o.name))}</span>
                <span class="shift-tier-pill">${esc(tierTxt)}</span>
              </span>
              <span class="shift-card-desc">${esc(tr(o.desc || ''))}</span>
              <span class="shift-card-stats num">${esc(tr(o.eligible ? (o.stats || '') : (o.lock_reason || o.stats || '')))}</span>
            </span>
          </button>`;
        }).join(''));
      }

      const board = s.job_board || [];
      const CAT_META = {
        'CAR DELIVERY': { cls: 'cat-delivery',  ico: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="7.5" cy="15.5" r="4"/><path d="M10.5 12.5L19 4"/><path d="M16 7l3 3"/></svg>` },
        'PIT DELIVERY': { cls: 'cat-delivery',  ico: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="7.5" cy="15.5" r="4"/><path d="M10.5 12.5L19 4"/><path d="M16 7l3 3"/></svg>` },
        'RING COACH':   { cls: 'cat-ringcoach', ico: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="13" r="8"/><polyline points="12 9 12 13 15 15"/><line x1="9" y1="2" x2="15" y2="2"/></svg>` },
      };
      const TIER_CLS = {
        'STRICT': 't-strict', 'URGENT': 't-urgent', 'DAREDEVIL': 't-daredevil',
        'FRAGILE': 't-fragile', 'HOT LAP': 't-hotlap', 'SIGHTSEEING': 't-sightseeing'
      };
      const ICO_SC_CAR   = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/></svg>`;
      const ICO_SC_TRIM  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><line x1="4" y1="7" x2="20" y2="7"/><circle cx="9" cy="7" r="2"/><line x1="4" y1="17" x2="20" y2="17"/><circle cx="15" cy="17" r="2"/></svg>`;
      const ICO_SC_ROUTE = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.2"/></svg>`;
      const ICO_SC_INFO  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><circle cx="12" cy="12" r="9"/><line x1="12" y1="10" x2="12" y2="16"/><line x1="12" y1="7" x2="12.01" y2="7"/></svg>`;
      setHtmlCached('dispatch-board', board.length ? board.map(o => {
        const cls = 'offer-card' + (o.is_rare ? ' rare' : ' high') + (o.eligible ? '' : ' locked');
        const cm = CAT_META[o.cat_label] || CAT_META['CAR DELIVERY'];
        const tc = TIER_CLS[o.tier] || '';
        const specialTag = o.is_rare ? `<span class="tag rare-tag">✦ RARE</span>` : '';
        const cargoTag = o.cargo_size ? `<span class="m-tag cargo">${esc(o.cargo_size)}</span>` : '';
        const actionHtml = o.eligible
          ? `<button class="${o.is_rare ? 'amber' : 'green'} xs" style="padding:5px 12px;font-size:12px;" onclick="pywebview.api.accept_offer('${o.offer_id}').then(refreshState)">ACCEPT</button>`
          : `<span class="offer-lock">🔒 ${esc(o.lock_reason)}</span>`;
        const carLine = o.car_name || o.title;
        const trimLine = o.variant_trim || o.sub_title || 'Standard · Factory';
        const routeLine = o.pickup_name && o.dest_name ? `${o.pickup_name} → ${o.dest_name}` : (o.route || '');
        return `<div class="${cls}">
          <div class="offer-top">
            <div class="offer-tags">
              <span class="offer-cat-badge ${cm.cls}">${cm.ico}<span>${esc(o.cat_label)}</span></span>
              <span class="tier-pill ${tc}">${esc(o.tier)}</span>
              ${cargoTag}
              ${specialTag}
            </div>
            <span class="offer-pay">${Math.round(o.payout).toLocaleString()} €</span>
          </div>
          <div class="sc-rows">
            <div class="sc-row car"><span class="sc-ico">${ICO_SC_CAR}</span><span>${esc(carLine)}</span></div>
            <div class="sc-row trim"><span class="sc-ico">${ICO_SC_TRIM}</span><span>${esc(trimLine)}</span></div>
            <div class="sc-row route"><span class="sc-ico">${ICO_SC_ROUTE}</span><span>${esc(routeLine)}</span></div>
            <div class="sc-row desc"><span class="sc-ico">${ICO_SC_INFO}</span><span>${esc(o.desc)}</span></div>
          </div>
          <div class="offer-foot">
            <span class="offer-meta">
              ${o.pickup_km > 0 ? `<span>${o.pickup_km} km away</span>` : ''}
              <span>Trip ${o.dist_km} km</span>
              <span>⏱ ${o.limit_mmss}</span>
              <span>+${o.xp} XP</span>
            </span>
            ${actionHtml}
          </div>
        </div>`;
      }).join('') : `<div class="card" style="font-size:12.5px;color:var(--dim);text-align:center;padding:12px;">No special contracts available right now. Check back later or refresh.</div>`);
      const drCard = document.getElementById('dispatch-receipt');
      const recDisp = s.pending_job_receipt || s.last_receipt;
      if (recDisp) {
        drCard.style.display = 'flex';
        setHtmlCached('dispatch-receipt', buildReceiptHtml(recDisp, Boolean(s.pending_job_receipt)));
      } else {
        drCard.style.display = 'none';
      }
      const histWrap = document.getElementById('dispatch-history-wrap');
      const histEl = document.getElementById('dispatch-history');
      const hist = Array.isArray(s.mission_history) ? s.mission_history : [];
      if (histWrap && histEl && hist.length > 0) {
        histWrap.style.display = 'flex';
        const today = new Date().toISOString().slice(0, 10);
        const todayItems = hist.filter(h => h.date === today);
        const latest = hist[0];
        const fmtRow = (h, tag) => {
          const ok = h.status === 'done';
          const pay = ok ? `+${Number(h.payout || 0).toLocaleString()} €` : 'CANCELLED';
          const stars = (ok && h.stars) ? ` · ${Number(h.stars).toFixed(1)}★` : '';
          return `<div class="disp-hist-row ${ok ? 'ok' : 'err'}">
            <div class="disp-hist-top">
              <span class="disp-hist-title">${tag ? `<span class="disp-hist-tag">${tag}</span>` : ''}${esc(h.title || h.kind || 'Job')}</span>
              <span class="disp-hist-pay num ${ok ? 'pos' : 'neg'}">${pay}</span>
            </div>
            <div class="disp-hist-sub">${esc(h.route || '')}${stars}</div>
          </div>`;
        };
        let rowsHtml = fmtRow(latest, 'LAST');
        const restToday = todayItems.filter(h => h !== latest).slice(0, 12);
        if (restToday.length > 0) {
          rowsHtml += `<div class="disp-hist-lbl">TODAY (${todayItems.length})</div>`;
          rowsHtml += restToday.map(h => fmtRow(h, '')).join('');
        }
        setHtmlCached('dispatch-history', rowsHtml);
      } else if (histWrap) {
        histWrap.style.display = 'none';
      }
    }
    return;
  }

  if (ACTIVE_APP === 'daily') {
    const ms = s.motorsport || {};
    const ev = ms.active_event;
    const pr = ms.pending_race;
    const spData = ms.sponsor_data || { active: null, offers: [] };
    const licList = ms.licenses || [];

    // Live Race Banner (only shown during an actual in-game race/sprint)
    const liveCard = document.getElementById('race-live-card');
    if (ev && (ev.kind === 'circuit_race' || ev.kind === 'sprint')) {
      liveCard.style.display = 'flex';
      const isUnof = Boolean(ev.unofficial);
      liveCard.className = isUnof ? 'ms-card ta-live' : 'ms-card live';
      const kLbl = isUnof
        ? 'UNOFFICIAL RACE (NO LICENSE)'
        : (ev.kind === 'sprint' ? 'LIVE EIFEL SPRINT' : 'LIVE CIRCUIT RACE');
      const subTxt = isUnof
        ? `Requires ${ev.req_license || 'higher license'} for prize money & podiums — awards Practice XP only.`
        : 'Detected automatically from AC EVO. Complete the race to unlock payout claim.';
      setHtmlCached('race-live-card', `
        <div class="ms-top-row"><span class="ms-badge ${isUnof ? 'gold' : 'live'}">${kLbl}</span><span class="ms-class-pill">${ms.car_class || 'Street Class'}</span></div>
        <div class="ms-title">${ev.name || 'Race Session'} · ${ev.car_name || 'Active Car'}</div>
        <div class="ms-sub">${subTxt}</div>
      `);
    } else {
      liveCard.style.display = 'none';
    }

    // Pending Race Claim Card (ONLY visible when AC EVO genuinely detected a completed race/sprint — anti-cheat!)
    const pendCard = document.getElementById('race-pending-card');
    if (pr) {
      pendCard.style.display = 'flex';
      const kLbl = pr.kind === 'sprint' ? 'EIFEL SPRINT FINISHED' : 'CIRCUIT RACE FINISHED';
      setHtmlCached('race-pending-head', `
        <div class="ms-top-row"><span class="ms-badge pending">${kLbl}</span><span class="ms-class-pill">${ms.car_class || 'Street Class'}</span></div>
        <div class="ms-title">${pr.name || 'Race Event'} · ${pr.car_name || 'Active Car'}</div>
        <div class="ms-sub">Select your finishing tier to collect your purse &amp; XP:</div>
      `);
      const purses = (pr.kind === 'sprint') ? (ms.sprint_purses || {}) : (ms.circuit_purses || {});
      setHtmlCached('race-tier-grid', `
        <button class="ms-tier-btn green" onclick="pywebview.api.claim_race('win').then(refreshState)">
          <span class="ms-tier-lbl">WIN (P1)</span>
          <span class="ms-tier-pay num">${(purses.win || 0).toLocaleString()} €</span>
        </button>
        <button class="ms-tier-btn amber" onclick="pywebview.api.claim_race('podium').then(refreshState)">
          <span class="ms-tier-lbl">PODIUM (P2–P3)</span>
          <span class="ms-tier-pay num">${(purses.podium || 0).toLocaleString()} €</span>
        </button>
        <button class="ms-tier-btn cyan" onclick="pywebview.api.claim_race('top_half').then(refreshState)">
          <span class="ms-tier-lbl">TOP HALF</span>
          <span class="ms-tier-pay num">${(purses.top_half || 0).toLocaleString()} €</span>
        </button>
        <button class="ms-tier-btn" onclick="pywebview.api.claim_race('finish').then(refreshState)">
          <span class="ms-tier-lbl">FINISHED</span>
          <span class="ms-tier-pay num">${(purses.finish || 0).toLocaleString()} €</span>
        </button>
      `);
    } else {
      pendCard.style.display = 'none';
    }

    // TAB 1: Official Eifel Sprint Races (auto-detected & scored like Time Attacks!) — expandable single-row accordion
    const sprList = ms.sprint_objectives || [];
    setHtmlCached('sprint-obj-list', sprList.length ? sprList.map(o => {
      const bCls = o.best_tier ? `medal-txt-${_medalCls(o.best_label)}` : '';
      const isOpen = (EXPANDED_SPRINT === o.sr_id);
      const recs = o.car_records || [];
      const recCnt = Number(o.recorded_count || 0);
      const countLbl = recCnt === 1 ? `1 ${tr('car')}` : `${recCnt} ${tr('cars')}`;
      const chev = isOpen ? '▴' : '▾';
      const srAttr = String(o.sr_id || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
      const carRowsHtml = recs.length ? recs.map(r => {
        const rCls = r.is_unrun ? 'unrun' : (r.tier ? `medal-txt-${_medalCls(r.tier_label)}` : '');
        const nowBadge = r.is_current ? `<span class="stage-car-now">${esc(tr('NOW'))}</span>` : '';
        return `
          <div class="stage-car-row${r.is_current ? ' current' : ''}${r.is_unrun ? ' unrun' : ''}">
            <span class="stage-car-name no-i18n">${esc(r.car_name)}${nowBadge}</span>
            <span class="stage-car-res num ${rCls}">${esc(tr(r.tier_label))}</span>
          </div>`;
      }).join('') : `<div class="stage-car-empty">${esc(tr('No recorded finishes yet.'))}</div>`;
      return `
      <div class="ta-obj-card stage-acc-card ${o.type || ''}${isOpen ? ' expanded' : ''}" onclick="toggleSprintAccordion('${srAttr}')">
        <div class="gg-top">
          <span class="ta-obj-tag">${esc(o.tag)}</span>
          <span class="gg-purse num">+${o.bonus || 450} € Bonus</span>
        </div>
        <div class="gg-title no-i18n">${esc(o.name)}</div>
        <div class="gg-meta">${esc(o.subtitle)}</div>
        <div class="gg-foot">
          <span class="num">${fmtDist(o.dist_km, 1)} · ${esc(o.start_name)}</span>
          <span class="stage-foot-right">
            <span class="num ${bCls}" style="${bCls ? 'font-weight:600;' : 'color:var(--dim);'}">${esc(o.best_label)}</span>
            <span class="stage-car-pill">${esc(countLbl)} ${chev}</span>
          </span>
        </div>
        ${isOpen ? `<div class="stage-cars-panel" onclick="event.stopPropagation()">${carRowsHtml}</div>` : ''}
      </div>
    `;
    }).join('') : `<div class="ms-sub" style="padding:6px 2px;">Drive in Eifel to load Eifel Sprint Races.</div>`);

    // TAB 2: Live acevo.gg Race Schedule (License gate + Owned / Works Seat / Arrive & Drive Rental)
    const gg = ms.acevo_gg || {};
    const syncEl = document.getElementById('acevo-sync-meta');
    if (syncEl) {
      if (gg.fetching) syncEl.textContent = "SYNCING LIVE SCHEDULE FROM ACEVO.GG...";
      else if (gg.last_error) syncEl.textContent = `ACEVO.GG (${gg.last_error}) · CACHED SCHEDULE`;
      else if (gg.updated_ago_min !== null && gg.updated_ago_min !== undefined) syncEl.textContent = `ACEVO.GG LIVE RACES · UPDATED ${gg.updated_ago_min}m AGO`;
      else syncEl.textContent = "LIVE SCHEDULE FROM ACEVO.GG";
    }
    const ggList = gg.races || [];
    setHtmlCached('acevo-race-list', ggList.length ? ggList.map(r => {
      const carsTxt = (r.cars && r.cars.length)
        ? (r.cars.length > 2 ? `${r.cars.slice(0, 2).join(', ')} +${r.cars_count - 2} more` : r.cars.join(', '))
        : (r.car_class || 'Open');
      const timesTxt = (r.next_times && r.next_times.length) ? `Next: ${r.next_times.join(' · ')}` : '';
      const srBadge = (r.sr_req && r.sr_req.toLowerCase() !== 'open to all') ? `<span class="gg-cat">${r.sr_req}</span>` : '';
      const mode = r.access_mode || (r.via_works_seat ? 'works' : 'owned');
      let cardMod = 'locked';
      let statusHtml = `<span class="gg-status no">LOCKED</span>`;
      let footRight = `<span class="gg-lock-txt">${r.lock_reason || 'Need License'}</span>`;
      if (r.eligible) {
        if (mode === 'owned') {
          cardMod = '';
          statusHtml = `<span class="gg-status ok">OWNED CAR</span>`;
          footRight = `<span style="color:#4ADE80;font-weight:600;">Owned: ${(r.owned_match && r.owned_match[0]) || r.car_class}</span>`;
        } else if (mode === 'works') {
          cardMod = 'works-seat';
          statusHtml = `<span class="gg-status seat">TEAM SEAT (${r.driver_split_pct}%)</span>`;
          footRight = `<span style="color:var(--cyan);font-weight:600;">Loaner: ${(r.loaner_match && r.loaner_match[0]) || r.car_class}</span>`;
        } else {
          cardMod = 'rent-mode';
          statusHtml = `<span class="gg-status rent">RENTAL (-${(r.rental_fee || 0).toLocaleString()}€)</span>`;
          footRight = `<span style="color:var(--gold);font-weight:600;">Arrive &amp; Drive · Rent on finish</span>`;
        }
      }
      return `<div class="gg-card ${cardMod}">
        <div class="gg-top">
          <div class="gg-tags">
            <span class="gg-cat">${r.category}</span>
            <span class="gg-cat">${r.req_license}</span>
            ${srBadge}
            ${statusHtml}
          </div>
          <span class="gg-purse num">P1 ${(r.win_purse || 0).toLocaleString()} €</span>
        </div>
        <div class="gg-title">${r.title}</div>
        <div class="gg-meta">${r.track} · ${r.format_txt}${r.pitstops === 'Pitstops' ? ' · Pitstops' : ''}</div>
        <div class="gg-cars">Cars: ${carsTxt}</div>
        <div class="gg-foot">
          <span class="num">${timesTxt}</span>
          ${footRight}
        </div>
      </div>`;
    }).join('') : `<div class="ms-sub" style="padding:8px 2px;">${gg.fetching ? 'Loading live schedule from acevo.gg...' : 'No acevo.gg races loaded yet. Click refresh above.'}</div>`);

    // TAB 3: Recent Races & Sprints History (Daily Racing, Circuit Races & Eifel Sprints)
    const rHist = (ms.history || []).filter(h => h.kind === 'circuit_race' || h.kind === 'sprint' || h.kind === 'daily_race');
    setHtmlCached('race-history-list', rHist.length ? rHist.map(h => {
      const mCls = _medalCls(h.result);
      const trkLbl = h.track || h.name || 'Race';
      const payVal = Number(h.payout || 0);
      const payTxt = payVal >= 0 ? `+${payVal.toLocaleString()} €` : `${payVal.toLocaleString()} €`;
      const payCol = payVal > 0 ? '#4ADE80' : (payVal < 0 ? '#FCA5A5' : 'var(--dim)');
      return `
      <div class="ms-hist-row medal-${mCls}">
        <div class="ms-hist-l">
          <div class="ms-hist-name">${esc(trkLbl)}</div>
          <div class="ms-hist-meta">${esc(h.car || 'Active Car')}${h.detail ? ' · ' + esc(h.detail) : ''}</div>
        </div>
        <div class="ms-hist-r num">
          <div class="ms-hist-pay" style="color:${payCol};">${payTxt}</div>
          <div class="ms-hist-res ${mCls}">${esc(h.result || 'FINISHED')} · +${h.xp || 0} XP</div>
        </div>
      </div>
    `;
    }).join('') : `<div class="ms-sub" style="padding:6px 2px;">No races or sprints logged yet. Enter any Daily Race, Circuit Race, or Eifel Sprint in AC EVO!</div>`);
    return;
  }

  if (ACTIVE_APP === 'tt') {
    const ms = s.motorsport || {};
    const ev = ms.active_event;
    const liveEl = document.getElementById('ta-live-card');
    if (ev && ev.kind === 'time_attack') {
      liveEl.style.display = 'flex';
      liveEl.className = 'ms-card ta-live';
      const refs = ev.lb_refs || {};
      const refKeys = Object.keys(refs).sort((a, b) => Number(a) - Number(b));
      let chipsHtml = '';
      if (refKeys.length) {
        const wrSec = Number(ev.wr_sec || refs[refKeys[0]]?.sec || 0);
        const goldSec = Number(ev.gold_sec || (wrSec > 0 ? wrSec * 1.11 : 0));
        chipsHtml = `<div class="ms-lb-chips">` +
          (goldSec > 0 ? `<span class="ms-lb-chip num" style="color:var(--gold);background:rgba(255,217,0,0.14);">GOLD ${_fmtSec(goldSec)}</span>` : '') +
          refKeys.slice(0, 6).map(k => {
            const r = refs[k];
            const isWr = (Number(k) === 1);
            return `<span class="ms-lb-chip ${isWr ? 'wr' : ''} num">${isWr ? 'WR' : 'P' + k} ${_fmtSec(r.sec)}</span>`;
          }).join('') + (ev.lb_entries ? `<span class="ms-lb-chip num">${ev.lb_entries} drivers</span>` : '') + `</div>`;
      } else {
        chipsHtml = `<div class="ms-sub">Syncing AC EVO online leaderboard benchmarks...</div>`;
      }
      setHtmlCached('ta-live-card', `
        <div class="ms-top-row"><span class="ms-badge gold">LIVE TIME ATTACK</span><span class="ms-class-pill">${ev.car_name || 'Active Car'}</span></div>
        <div class="ms-title">${ev.name || 'Eifel Time Attack'}</div>
        ${chipsHtml}
      `);
    } else {
      liveEl.style.display = 'none';
    }

    // Eifel Time Attack Objectives (NO TIME SET -> NEW CAR -> BEAT PB) — expandable single-row accordion
    const objs = ms.ta_objectives || [];
    setHtmlCached('ta-obj-list', objs.length ? objs.map(o => {
      const pbCls = o.pb_medal ? `medal-txt-${_medalCls(o.pb_medal)}` : '';
      const isOpen = (EXPANDED_TA === o.tt_id);
      const recs = o.car_records || [];
      const recCnt = Number(o.recorded_count || 0);
      const countLbl = recCnt === 1 ? `1 ${tr('car')}` : `${recCnt} ${tr('cars')}`;
      const chev = isOpen ? '▴' : '▾';
      const ttAttr = String(o.tt_id || '').replace(/\\/g, '\\\\').replace(/'/g, "\\'");
      const carRowsHtml = recs.length ? recs.map(r => {
        const mCls = r.medal ? `medal-txt-${_medalCls(r.medal)}` : (r.is_pb ? 'medal-txt-plat' : '');
        const nowBadge = r.is_current ? `<span class="stage-car-now">${esc(tr('NOW'))}</span>` : '';
        const rightHtml = r.is_unrun
          ? `<span class="stage-car-res num unrun">${esc(tr('NO TIME'))}</span>`
          : `<span class="stage-car-right num">
              <span class="stage-car-delta${r.is_pb ? ' pb' : ''}">${esc(r.delta_str)}</span>
              <span class="stage-car-time ${mCls}">${esc(r.time_str)}</span>
            </span>`;
        return `
          <div class="stage-car-row${r.is_current ? ' current' : ''}${r.is_unrun ? ' unrun' : ''}">
            <span class="stage-car-name no-i18n">${esc(r.car_name)}${nowBadge}</span>
            ${rightHtml}
          </div>`;
      }).join('') : `<div class="stage-car-empty">${esc(tr('No recorded times yet.'))}</div>`;
      return `
      <div class="ta-obj-card stage-acc-card ${o.type || ''}${isOpen ? ' expanded' : ''}" onclick="toggleTaAccordion('${ttAttr}')">
        <div class="gg-top">
          <span class="ta-obj-tag">${esc(o.tag)}</span>
          <span class="gg-purse num">+${o.bonus || 350} € Bonus</span>
        </div>
        <div class="gg-title no-i18n">${esc(o.name)}</div>
        <div class="gg-meta">${esc(o.subtitle)}</div>
        <div class="gg-foot">
          <span class="num">${fmtDist(o.dist_km, 1)} · ${esc(o.start_name)}</span>
          <span class="stage-foot-right">
            <span class="num ${pbCls}" style="${pbCls ? 'font-weight:600;' : 'color:var(--dim);'}">${esc(o.pb_str)}${o.pb_medal ? ' · ' + esc(o.pb_medal) : ''}</span>
            <span class="stage-car-pill">${esc(countLbl)} ${chev}</span>
          </span>
        </div>
        ${isOpen ? `<div class="stage-cars-panel" onclick="event.stopPropagation()">${carRowsHtml}</div>` : ''}
      </div>
    `;
    }).join('') : `<div class="ms-sub" style="padding:6px 2px;">Drive in Eifel to load nearby Time Attack objectives.</div>`);

    const taHist = (ms.history || []).filter(h => h.kind === 'time_attack');
    setHtmlCached('ta-history-list', taHist.length ? taHist.map(h => {
      const mCls = _medalCls(h.medal || h.result);
      return `
      <div class="ms-hist-row medal-${mCls}">
        <div class="ms-hist-l">
          <div class="ms-hist-name">${h.name}</div>
          <div class="ms-hist-meta">${h.car} · ${h.detail || ''}</div>
        </div>
        <div class="ms-hist-r num">
          <div class="ms-hist-pay">+${(h.payout || 0).toLocaleString()} €</div>
          <div class="ms-hist-res ${mCls}">${h.result}</div>
        </div>
      </div>
    `;
    }).join('') : `<div class="ms-sub" style="padding:6px 2px;">No Time Attack runs logged yet. Enter any stage in Eifel!</div>`);

    document.getElementById('lbl-btg').textContent = `TF Tickets: ${s.tf_tickets_txt} | BTG Best: ${s.btg_best}`;
    const abBtn = document.getElementById('btn-abort-btg');
    if (abBtn) abBtn.style.display = s.btg_active ? 'inline-block' : 'none';
    return;
  }

  if (ACTIVE_APP === 'dealer') {
    updateSortHeaders('dealer');
    const q = (DEALER_SEARCH || '').trim().toLowerCase();
    const filteredCars = sortList(s.dealer_cars.filter(c => {
      if (q && !c.name.toLowerCase().includes(q)) return false;
      if (DEALER_FILTER === "Used Deals") return c.is_used;
      if (c.is_used) return false;
      if (DEALER_FILTER === "0.10 New") return c.new;
      if (DEALER_FILTER === "Starters (<=25k)") return c.price <= 25000;
      if (DEALER_FILTER === "Large Cargo") return c.cargo === "large";
      if (DEALER_FILTER === "4+ Seats") return c.seats >= 4;
      if (DEALER_FILTER === "Daily Race Cars") return !c.legal;
      return true;
    }), 'dealer');
    const CARGO_SHORT = { none: '-', small: 'S', medium: 'M', large: 'L' };
    setHtmlCached('tbody-dealer', filteredCars.map(c => {
      const cShort = CARGO_SHORT[(c.cargo || 'none').toLowerCase()] || '-';
      return `<tr class="${SEL.dealer === c.id ? 'selected' : ''}" onclick="SEL.dealer='${c.id}';VAR_IDX=0;TRIM_IDX=0;renderActiveApp(STATE)">
        <td class="no-i18n">${c.name}</td><td class="num td-nowrap">${c.price.toLocaleString()} €</td><td class="num td-nowrap" style="color:var(--gold);">${c.rent}€</td><td class="td-center td-nowrap">${cShort}</td><td class="num td-center td-nowrap">${c.seats}</td>
      </tr>`;
    }).join(''));
    const selDeal = s.dealer_cars.find(c => c.id === SEL.dealer);
    const vbEl = document.getElementById('variant-bar');
    const tcEl = document.getElementById('trim-cards');
    if (selDeal && selDeal.variants && selDeal.variants.length) {
      if (VAR_IDX >= selDeal.variants.length) VAR_IDX = 0;
      const curVar = selDeal.variants[VAR_IDX];
      const curTrims = (curVar && curVar.trims) ? curVar.trims : [];
      if (TRIM_IDX >= curTrims.length) TRIM_IDX = 0;

      // Show Variant selector bar (always shows the exact AC EVO in-game variant(s))
      if (vbEl) {
        vbEl.style.display = 'flex';
        setHtmlCached('variant-bar',
          `<span class="variant-lbl">VARIANT:</span>` +
          selDeal.variants.map(v =>
            `<button class="variant-btn no-i18n ${VAR_IDX === v.idx ? 'active' : ''}" onclick="VAR_IDX=${v.idx};TRIM_IDX=0;renderActiveApp(STATE)">${v.name}</button>`
          ).join('')
        );
      }

      // Show Trim cards for the active Variant
      if (curTrims.length > 0) {
        tcEl.style.display = 'grid';
        setHtmlCached('trim-cards', curTrims.map(t => {
          const tsLbl = `${t.seats} ${t.seats === 1 ? 'seat' : 'seats'}`;
          return `<button class="trim-card ${TRIM_IDX === t.idx ? 'active' : ''}" onclick="TRIM_IDX=${t.idx};renderActiveApp(STATE)" title="${curVar.name} / ${t.name} — Cash: ${t.price.toLocaleString()} EUR | Finance 25%: ${Math.round(t.price*0.25).toLocaleString()} EUR">
            <span class="trim-card-name no-i18n">${t.name}</span>
            <span class="trim-card-meta"><span>${t.price.toLocaleString()} €</span><span style="color:var(--cyan);">${tsLbl}</span></span>
          </button>`;
        }).join(''));
      } else {
        tcEl.style.display = 'none';
      }
      const selTrimObj = curTrims[TRIM_IDX] || curTrims[0] || null;
      const buyPrice = selTrimObj ? Number(selTrimObj.price || 0) : Number(selDeal.price || 0);
      const balD = Number(s.balance || 0);
      const bCash = document.getElementById('btn-buy-cash');
      const bFin = document.getElementById('btn-buy-fin');
      if (bCash) { bCash.disabled = balD < buyPrice; bCash.classList.toggle('buy-unavail', balD < buyPrice); }
      if (bFin) { bFin.disabled = balD < Math.round(buyPrice * 0.25); bFin.classList.toggle('buy-unavail', balD < Math.round(buyPrice * 0.25)); }
    } else {
      if (vbEl) vbEl.style.display = 'none';
      if (tcEl) tcEl.style.display = 'none';
      const bCash = document.getElementById('btn-buy-cash');
      const bFin = document.getElementById('btn-buy-fin');
      if (bCash) { bCash.disabled = true; bCash.classList.add('buy-unavail'); }
      if (bFin) { bFin.disabled = true; bFin.classList.add('buy-unavail'); }
    }
    return;
  }

  if (ACTIVE_APP === 'garage') {
    if ((!SEL.owned || !s.owned_cars.some(c => c.uid === SEL.owned)) && s.owned_cars.length > 0) {
      const act = s.owned_cars.find(c => c.state === 'ACT') || s.owned_cars[0];
      SEL.owned = act.uid;
    }
    const selCar = s.owned_cars.find(c => c.uid === SEL.owned) || null;

    if (GARAGE_TAB === 'fleet') {
      updateSortHeaders('owned');
      const ownedRows = sortList(s.owned_cars, 'owned');
      setHtmlCached('tbody-owned', ownedRows.map(oc => {
        const oil = oc.oil_health_pct ?? Math.round(100 - (oc.wear_pct || 0));
        const oilCol = oil <= 0 ? 'var(--red)' : (oil <= 20 ? 'var(--gold)' : '#4ADE80');
        const dmgCol = oc.damage_pct >= 25 ? 'var(--red)' : (oc.damage_pct > 0 ? 'var(--gold)' : 'var(--dim)');
        const isAct = (oc.state === 'ACT');
        const rowCls = (SEL.owned === oc.uid ? 'selected' : '') + (isAct ? ' active-car' : '');
        return `<tr class="${rowCls.trim()}" onclick="SEL.owned='${oc.uid}';renderActiveApp(STATE)">
          <td class="no-i18n">${esc(oc.name)}</td><td class="num td-nowrap">${fmtDist(oc.odometer_km, 0)}</td><td class="num td-nowrap" style="color:${oilCol};">${Math.round(oil)}%</td><td class="num td-nowrap" style="color:${dmgCol};">${oc.damage_pct}%</td>
        </tr>`;
      }).join(''));
      const srvBtn = document.getElementById('btn-service-car');
      if (srvBtn) {
        const srvCost = selCar ? Number(selCar.service_cost || 240) : 240;
        const noSrv = !selCar || Number(s.balance || 0) < srvCost;
        srvBtn.textContent = selCar ? `Oil Service ${srvCost}€` : 'Oil Service';
        srvBtn.disabled = noSrv;
        srvBtn.classList.toggle('buy-unavail', noSrv);
      }
      const modsList = [];
      if (selCar && selCar.mech_preset) modsList.push(selCar.mech_preset);
      if (selCar && Array.isArray(selCar.mods) && selCar.mods.length) modsList.push(...selCar.mods);
      else if (selCar && Number(selCar.custom_parts_count || 0) > 0) modsList.push(`${selCar.custom_parts_count} custom parts`);
      const modsHtml = modsList.length
        ? `<div class="fleet-hist-line">Mods: ${esc(modsList.slice(0, 6).join(' · '))}</div>`
        : '';
      const histHtml = (selCar && selCar.workshop_history && selCar.workshop_history.length)
        ? `<div class="fleet-hist-line">Recent: ${esc(selCar.workshop_history.slice(-2).join(' · '))}</div>`
        : '';
      const specBadge = selCar
        ? ((selCar.variant_name && selCar.variant_name.toLowerCase() !== (selCar.trim_name || '').toLowerCase())
            ? `${selCar.variant_name} · ${selCar.trim_name}`
            : (selCar.trim_name || 'Standard'))
        : '';
      setHtmlCached('fleet-detail', selCar
        ? `<div class="fleet-spec-name no-i18n">${esc(selCar.name)}</div>
           <div class="fleet-spec-trim no-i18n">${esc(specBadge)}</div>
           <div class="fleet-spec-row num">
             <span class="fleet-spec-pair"><span>Paint:</span><strong>${esc(selCar.paint_color)}</strong></span>
             <span class="fleet-spec-pair"><span>Invested:</span><strong style="color:var(--amber);">${(selCar.workshop_spend || 0).toLocaleString()} €</strong></span>
             <span class="fleet-spec-pair"><span>Value:</span><strong style="color:var(--green);">${selCar.resale.toLocaleString()} €</strong></span>
           </div>${modsHtml}${histHtml}`
        : "No owned cars yet. Buy your first car in the Dealership or pick any unowned car in AC EVO to auto-rent it."
      );
    } else if (GARAGE_TAB === 'garages') {
      updateSortHeaders('garages');
      const gRows = sortList(s.garages, 'garages');
      setHtmlCached('tbody-garages', gRows.map(g =>
        `<tr class="${SEL.garage === g.id ? 'selected' : ''}" onclick="SEL.garage='${g.id}';renderActiveApp(STATE)">
          <td class="no-i18n">${g.name}</td><td>${g.slots}</td><td>${Math.round(g.price/1000)}k</td><td>${g.state}</td>
        </tr>`
      ).join(''));
      const selG = s.garages.find(g => g.id === SEL.garage) || null;
      const gBtn = document.getElementById('btn-buy-garage');
      if (gBtn) {
        const cantBuyG = !selG || String(selG.state || '').startsWith('OWN') || Number(s.balance || 0) < Number(selG.price || 0);
        gBtn.disabled = cantBuyG;
        gBtn.classList.toggle('buy-unavail', cantBuyG);
      }
    } else if (GARAGE_TAB === 'collection') {
      const col = s.collection || { driven: 0, owned: 0, total: 0, pct: 0, cars: [] };
      setHtmlCached('coll-summary-bar', `
        <div class="poi-disc-row">
          <span>CAR COLLECTION BOOK</span>
          <span class="num" style="color:var(--cyan);">${col.driven} / ${col.total} DRIVEN (${col.pct}%) · ${col.owned} OWNED</span>
        </div>
        <div class="progress-wrap"><div class="progress-fill" style="width:${col.pct}%;background:var(--cyan);"></div></div>
      `);
      const q = (COLL_SEARCH || '').trim().toLowerCase();
      const rows = (col.cars || []).filter(c => {
        if (q && !c.name.toLowerCase().includes(q)) return false;
        if (COLL_FILTER === 'driven') return c.driven;
        if (COLL_FILTER === 'undriven') return !c.driven;
        if (COLL_FILTER === 'owned') return c.owned;
        return true;
      });
      setHtmlCached('coll-list', rows.length ? rows.map(c => {
        const cls = c.owned ? 'owned' : (c.driven ? 'driven' : 'undriven');
        const bOwn = c.owned ? `<span class="coll-badge own">OWNED</span>` : '';
        const bDrv = c.driven ? `<span class="coll-badge drv">DRIVEN</span>` : `<span class="coll-badge">UNDRIVEN</span>`;
        return `<div class="coll-row ${cls}">
          <div class="coll-top">
            <span class="coll-name">${c.name}</span>
            <span class="coll-badges">${bOwn}${bDrv}</span>
          </div>
          <div class="coll-meta num">
            <span>${window.UI_UNIT === 'mi' ? 'MI' : 'KM'}: <strong>${(window.UI_UNIT === 'mi' ? c.km * KM_TO_MI : c.km).toFixed(1)}</strong></span>
            <span>BTG: <strong>${c.best_btg}</strong></span>
            <span>TA: <strong>${c.ta_medals}</strong></span>
            <span>Races: <strong>${c.races}</strong></span>
          </div>
        </div>`;
      }).join('') : `<div class="ms-sub" style="padding:8px 2px;">No matching cars in Collection Book.</div>`);
    }
    return;
  }

  if (ACTIVE_APP === 'finance') {
    if (FINANCE_TAB === 'summary') {
      const p = s.profile || {};
      const ps = p.session || { session_min: 1, session_earned: 0, session_spent: 0, session_net: 0, session_km: 0, session_jobs: 0, costs: {} };
      const c = ps.costs || { fuel: 0, repairs: 0, fines: 0, rentals: 0, other: 0 };
      const net = Number(ps.session_net || 0);
      const netCls = net >= 0 ? 'green' : 'red';
      const netStr = (net >= 0 ? '+' : '-') + Math.abs(net).toLocaleString() + ' €';
      setHtmlCached('fin-summary-card', `
        <div class="prof-grid">
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Balance'))}</span><span class="prof-stat-v green">${Math.round(s.balance || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Net Worth'))}</span><span class="prof-stat-v cyan">${Math.round(p.net_worth || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Earned'))}</span><span class="prof-stat-v green">+${(ps.session_earned || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Spent'))}</span><span class="prof-stat-v red">-${(ps.session_spent || 0).toLocaleString()} €</span></div>
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Session Net'))}</span><span class="prof-stat-v ${netCls}">${netStr}</span></div>
          <div class="prof-stat"><span class="prof-stat-k">${esc(tr('Active Debt'))}</span><span class="prof-stat-v ${(p.debt || 0) > 0 ? 'red' : ''}">${(p.debt || 0) > 0 ? '-' + Math.round(p.debt).toLocaleString() + ' €' : '0 €'}</span></div>
        </div>
        <div class="prof-cost-strip num">
          <span>${esc(tr('Fuel'))}: <strong>-${(c.fuel || 0).toLocaleString()} €</strong></span>
          <span>${esc(tr('Repairs'))}: <strong>-${(c.repairs || 0).toLocaleString()} €</strong></span>
          <span>${esc(tr('Fines'))}: <strong>-${(c.fines || 0).toLocaleString()} €</strong></span>
          <span>${esc(tr('Rentals'))}: <strong>-${(c.rentals || 0).toLocaleString()} €</strong></span>
          ${(c.other || 0) > 0 ? `<span>${esc(tr('Other'))}: <strong>-${c.other.toLocaleString()} €</strong></span>` : ''}
        </div>
      `);
      const txs = s.tx_history || [];
      setHtmlCached('fin-tx-list', txs.length ? txs.slice(0, 15).map(t => {
        const amt = Number(t.amount || 0);
        const pos = amt >= 0;
        const itLines = (Array.isArray(t.items) && t.items.length)
          ? `<div class="fin-tx-items num">${t.items.map(it => {
              const ia = Number(it.amount || 0);
              const iStr = (ia >= 0 ? '' : '-') + Math.abs(Math.round(ia)).toLocaleString() + ' €';
              return `<div class="fin-tx-item-row"><span>${esc(tr(it.label || ''))}</span><span>${iStr}</span></div>`;
            }).join('')}</div>`
          : '';
        return `<div class="disp-hist-row ${pos ? 'ok' : 'err'}">
          <div class="disp-hist-top">
            <span class="disp-hist-title">${esc(tr(t.reason || 'Transaction'))}</span>
            <span class="disp-hist-pay num ${pos ? 'pos' : 'neg'}">${pos ? '+' : '-'}${Math.abs(Math.round(amt)).toLocaleString()} €</span>
          </div>
          ${itLines}
          <div class="disp-hist-sub">${esc(t.time_str || '')} · ${esc(tr((t.category || 'other').toUpperCase()))}</div>
        </div>`;
      }).join('') : `<div class="card" style="font-size:13px;color:var(--dim);text-align:center;">${esc(tr('No recent transactions yet.'))}</div>`);
    } else if (FINANCE_TAB === 'ins') {
      const ins = s.ins_info || { sf: { sf_class: 1, sf_label: 'Standard', disc_pct: 0, policy_km: 300 }, cars: [] };
      const sf = ins.sf || { sf_class: 1, sf_label: 'Standard', disc_pct: 0, policy_km: 300 };
      const sfDiscTxt = sf.disc_pct > 0
        ? `-${sf.disc_pct}% Discount`
        : (sf.disc_pct < 0 ? `+${Math.abs(sf.disc_pct)}% Surcharge` : 'Standard Rate');
      const sfDiscCol = sf.disc_pct > 0 ? '#4ADE80' : (sf.disc_pct < 0 ? 'var(--red)' : 'var(--cyan)');
      setHtmlCached('ins-status-card', `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="font-size:14px;color:#fff;">DRIVER RATING · <span style="color:${sfDiscCol};">${esc(sf.sf_label || 'Standard')}</span></strong>
          <span class="tag num" style="color:${sfDiscCol};">${sfDiscTxt}</span>
        </div>
        <div class="ins-rule-list">
          <div class="ins-rule-line"><strong style="color:var(--cyan);">Liability (Mandatory)</strong><span>Required for road jobs. Covers <span class="nw">Not&#8209;At&#8209;Fault</span> repairs <span class="nw">(0 €)</span>.</span></div>
          <div class="ins-rule-line"><strong style="color:#4ADE80;">Full Cover</strong><span>Includes Liability, <span class="nw">At&#8209;Fault</span> crash cover <span class="nw">(300 €</span> deductible or pay cash), and Free Towing.</span></div>
          <div class="ins-rule-line"><span style="color:#CBD5E1;">Renewals add <span class="nw">+300 km</span> · <span class="nw">+1 Rating</span> per clean term · <span class="nw">-2 Rating</span> per <span class="nw">at&#8209;fault</span> claim.</span></div>
        </div>
      `);

      const cars = ins.cars || [];
      setHtmlCached('ins-cars-list', cars.length ? cars.map(c => {
        const actTag = c.is_active ? `<span class="tag" style="color:var(--gold);margin-left:5px;">ACTIVE</span>` : '';
        if (c.track_exempt) {
          return `<div class="ins-car-card track_exempt">
            <div class="ins-car-top">
              <span class="ins-car-name no-i18n">${esc(c.name)}${actTag}</span>
              <span class="ins-badge track_exempt">${esc(tr('Track Exempt'))}</span>
            </div>
            <div class="ins-renew-row"><span>Track-only race car — no road insurance needed (Sponsors cover track repairs).</span></div>
          </div>`;
        }
        const usedPct = Math.max(0, Math.min(100, Number(c.used_pct ?? (100 - (c.pct || 0)))));
        const usedKm = Number(c.used_km ?? Math.max(0, (c.total_km || 300) - (c.remaining_km || 0)));
        const remKm = Number(c.remaining_km || 0);
        const barCol = usedPct >= 90 ? 'var(--red)' : (usedPct >= 75 ? 'var(--gold)' : '#F4F5F7');
        const kmHtml = c.active
          ? `<div class="ins-renew-row num">
               <span>Driven: <strong style="color:${barCol};">${fmtDist(usedKm, 0)} / ${fmtDist(c.total_km, 0)}</strong></span>
               <span style="color:var(--dim);">${fmtDist(remKm, 0)} left</span>
             </div>
             <div class="progress-wrap"><div class="progress-fill" style="width:${usedPct.toFixed(1)}%;background:${barCol};"></div></div>`
          : `<div class="ins-renew-row">
               <span style="color:#FCA5A5;font-weight:600;">${esc(tr('Expired'))} — ${esc(tr('Liability'))} / ${esc(tr('Full Cover'))}</span>
             </div>`;
        let btnsHtml = '';
        const termTxt = fmtDist(c.total_km || 300, 0);
        const balIns = Number(s.balance || 0);
        if (!c.active) {
          const noL = balIns < Number(c.liab_price || 0), noV = balIns < Number(c.vk_price || 0);
          btnsHtml = `<div class="ins-car-btns">
            <button class="cyan xs${noL ? ' buy-unavail' : ''}"${noL ? ' disabled' : ''} style="padding:7px 5px;" onclick="buyCarInsConfirm('${c.uid}', 'liability', '${esc(tr('Liability'))}', ${c.liab_price})">${esc(tr('Liability'))} · ${c.liab_price}€</button>
            <button class="green xs${noV ? ' buy-unavail' : ''}"${noV ? ' disabled' : ''} style="padding:7px 5px;" onclick="buyCarInsConfirm('${c.uid}', 'vollkasko', '${esc(tr('Full Cover'))}', ${c.vk_price})">${esc(tr('Full Cover'))} · ${c.vk_price}€</button>
          </div>`;
        } else if (c.tier === 'liability') {
          const upgCost = c.upg_vk_price ?? c.vk_price;
          const noL = balIns < Number(c.liab_price || 0), noU = balIns < Number(upgCost || 0);
          btnsHtml = `<div class="ins-car-btns">
            <button class="cyan xs${noL ? ' buy-unavail' : ''}"${noL ? ' disabled' : ''} style="padding:7px 5px;" onclick="buyCarInsConfirm('${c.uid}', 'liability', '${esc(tr('Liability'))}', ${c.liab_price})">+${termTxt} · ${c.liab_price}€</button>
            <button class="green xs${noU ? ' buy-unavail' : ''}"${noU ? ' disabled' : ''} style="padding:7px 5px;" onclick="buyCarInsConfirm('${c.uid}', 'vollkasko', '${esc(tr('Full Cover'))}', ${upgCost})">${esc(tr('Full Cover'))} · +${upgCost}€</button>
          </div>`;
        } else {
          const noV = balIns < Number(c.vk_price || 0);
          btnsHtml = `<div class="ins-car-btns single">
            <button class="green xs${noV ? ' buy-unavail' : ''}"${noV ? ' disabled' : ''} style="padding:7px 5px;" onclick="buyCarInsConfirm('${c.uid}', 'vollkasko', '${esc(tr('Full Cover'))}', ${c.vk_price})">+${termTxt} ${esc(tr('Full Cover'))} · ${c.vk_price}€</button>
          </div>`;
        }
        const badgeLbl = c.active ? tr(c.short_label || c.label) : tr('Expired');
        return `<div class="ins-car-card ${c.tier}">
          <div class="ins-car-top">
            <span class="ins-car-name no-i18n">${esc(c.name)}${actTag}</span>
            <span class="ins-badge ${c.tier}">${esc(badgeLbl)}</span>
          </div>
          ${kmHtml}
          ${btnsHtml}
        </div>`;
      }).join('') : `<div class="card" style="font-size:13px;color:var(--dim);text-align:center;">Buy a street car in Dealership — each road car carries a 300 km Liability or Full Cover policy.</div>`);
    } else if (FINANCE_TAB === 'loans') {
      const li = s.loans_info || { total_debt: 0, credit_limit: 23000, avail_credit: 23000, loans: [] };
      setHtmlCached('loan-summary-card', `
        <div class="num" style="display:flex;justify-content:space-between;font-size:13px;">
          <span>Total Debt: <strong style="color:${li.total_debt > 0 ? 'var(--amber)' : 'var(--green)'};">${Math.round(li.total_debt).toLocaleString()} €</strong></span>
          <span>Credit Left: <strong style="color:var(--cyan);">${Math.round(li.avail_credit).toLocaleString()} €</strong></span>
        </div>
        <div style="font-size:12px;color:var(--dim);">25% of every job, race, and time trial payout automatically repays your debt. Pay down early anytime below.</div>
      `);
      setHtmlCached('loans-list', li.loans.length
        ? li.loans.map(ln => {
            const pctPaid = Math.min(100, Math.max(0, Math.round((1 - ln.remaining / Math.max(1, ln.original)) * 100)));
            return `<div class="card" style="display:flex;flex-direction:column;gap:5px;">
              <div style="display:flex;justify-content:space-between;font-size:13px;font-weight:600;">
                <span>${ln.label}</span>
                <span class="num" style="color:var(--amber);">${Math.round(ln.remaining).toLocaleString()} € left</span>
              </div>
              <div class="progress-wrap"><div class="progress-fill" style="width:${pctPaid}%;background:var(--cyan);"></div></div>
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;">
                <button class="xs" onclick="pywebview.api.pay_loan('${ln.id}', 1000).then(refreshState)">Pay 1k€</button>
                <button class="xs" onclick="pywebview.api.pay_loan('${ln.id}', 5000).then(refreshState)">Pay 5k€</button>
                <button class="green xs" onclick="pywebview.api.pay_loan('${ln.id}', 0).then(refreshState)">Pay Off</button>
              </div>
            </div>`;
          }).join('')
        : `<div class="card" style="font-size:12.5px;color:var(--dim);text-align:center;">No active loans — you keep 100% of your earnings!</div>`
      );
    }
    return;
  }

  if (ACTIVE_APP === 'club') {
    const ms = s.motorsport || {};
    const spData = ms.sponsor_data || {};
    const licList = ms.licenses || [];
    const offerCnt = (spData.offers || []).length;
    const readyLicCnt = licList.filter(l => !l.owned && l.merit_met).length;
    const bSp = document.getElementById('ctab-spon');
    if (bSp) bSp.textContent = (!spData.active && offerCnt > 0) ? `${tr('Sponsors')} (${offerCnt})` : tr('Sponsors');
    const bLc = document.getElementById('ctab-lic');
    if (bLc) bLc.textContent = readyLicCnt > 0 ? `${tr('Licenses')} (${readyLicCnt}!)` : tr('Licenses');

    if (CLUB_TAB === 'spon') {
      const actSp = spData.active;
      const actSpEl = document.getElementById('sponsor-active-card');
      if (actSp) {
        actSpEl.style.display = 'flex';
        actSpEl.className = `sp-card ${actSp.archetype || ''}`;
        const progTxt = `Events: ${actSp.events_done}/${actSp.duration}` + (actSp.target_needed > 0 ? ` · Target: ${actSp.target_hits}/${actSp.target_needed}` : '');
        const chipsHtml = (actSp.chips || []).map(ch => `<span class="sp-chip ${ch.startsWith('Loaner:') ? 'loaner' : ''}">${ch}</span>`).join('');
        setHtmlCached('sponsor-active-card', `
          <div class="ms-top-row">
            <span class="ms-badge pending">ACTIVE · ${actSp.archetype_label}</span>
            <span class="num" style="font-size:11px;color:var(--green);font-weight:600;">+${(actSp.completion_bonus || 0).toLocaleString()} € Bonus</span>
          </div>
          <div class="ms-title no-i18n">${actSp.name}</div>
          <div class="sp-chips">${chipsHtml}</div>
          <div class="sp-clause">Clause: ${actSp.clause_label}</div>
          <div class="sp-foot">
            <span class="ms-sub num">${progTxt}</span>
            <button class="danger xs" onclick="pywebview.api.terminate_sponsor().then(refreshState)">LEAVE</button>
          </div>
        `);
      } else {
        actSpEl.style.display = 'none';
      }
      const offers = spData.offers || [];
      const ohEl = document.getElementById('sponsor-offers-hdr');
      if (ohEl) ohEl.textContent = offers.length ? `SCOUTED OFFERS (${offers.length}) — BASED ON YOUR TRACK FORM` : 'SCOUTED SPONSOR OFFERS';
      setHtmlCached('sponsor-offers-list', offers.length ? offers.map(sp => {
        const chipsHtml = (sp.chips || []).map(ch => `<span class="sp-chip ${ch.startsWith('Loaner:') ? 'loaner' : ''}">${ch}</span>`).join('');
        const btnLbl = actSp ? 'SWITCH SPONSOR' : 'SIGN CONTRACT';
        return `<div class="sp-card ${sp.archetype || ''}">
          <div class="ms-top-row">
            <span class="ms-badge">${sp.archetype_label}</span>
            <span class="num" style="font-size:11px;color:var(--gold);font-weight:600;">${sp.duration} Events · +${(sp.completion_bonus || 0).toLocaleString()} €</span>
          </div>
          <div class="ms-title no-i18n">${sp.name}</div>
          <div class="ms-sub">${sp.pitch}</div>
          <div class="sp-chips">${chipsHtml}</div>
          <div class="sp-clause">Clause: ${sp.clause_label}</div>
          <div class="sp-foot">
            <span class="ms-sub">Tier ${sp.tier}</span>
            <button class="green xs" onclick="pywebview.api.accept_sponsor('${sp.id}').then(refreshState)">${btnLbl}</button>
          </div>
        </div>`;
      }).join('') : `<div class="ms-card"><div class="ms-title">No Sponsor Scouts Yet</div><div class="ms-sub">Maintain a 4.5★+ driver rating and score clean Time Attack medals or Top-Half+ Sprint/Circuit Race finishes to attract Eifel Parts, Club, Works Seat &amp; Factory contracts!</div></div>`);
    } else if (CLUB_TAB === 'lic') {
      setHtmlCached('license-list', licList.map(lc => {
        const cls = lc.owned ? 'owned' : (lc.merit_met ? 'ready' : 'locked');
        const badge = lc.owned
          ? `<span class="gg-status ok">HELD</span>`
          : (lc.merit_met ? `<span class="ms-badge gold">MERIT MET</span>` : `<span class="gg-status no">LOCKED</span>`);
        const chksHtml = (lc.checks && lc.checks.length)
          ? `<div class="lic-checks">` + lc.checks.map(c => `
              <div class="lic-chk ${c.met ? 'met' : 'miss'}">
                <span>${c.met ? '✓' : '○'} ${c.label}</span>
                <span class="num">${c.val}</span>
              </div>`).join('') + `</div>`
          : '';
        let feeHtml = '';
        if (!lc.owned) {
          const feeTxt = lc.final_fee === 0
            ? `<span style="color:#4ADE80;font-weight:700;">FREE</span>`
            : (lc.final_fee < lc.base_fee
              ? `<span class="lic-strike">${lc.base_fee.toLocaleString()} €</span><span style="color:#4ADE80;font-weight:700;">${lc.final_fee.toLocaleString()} €</span>`
              : `<span style="color:#fff;font-weight:700;">${lc.base_fee.toLocaleString()} €</span>`);
          const discLine = lc.discount_txt ? `<div style="font-size:10px;color:var(--cyan);">${lc.discount_txt}</div>` : '';
          const btnHtml = lc.merit_met
            ? `<button class="${lc.can_buy ? 'green' : ''} xs" ${lc.can_buy ? '' : 'disabled'} onclick="pywebview.api.purchase_license('${lc.name}').then(refreshState)">${lc.final_fee === 0 ? 'CLAIM FREE' : 'OBTAIN LICENSE'}</button>`
            : `<span class="ms-sub">Complete Merit First</span>`;
          feeHtml = `<div class="lic-fee-row"><div class="num">Fee: ${feeTxt}${discLine}</div>${btnHtml}</div>`;
        }
        return `<div class="lic-card ${cls}">
          <div class="ms-top-row">
            <span class="ms-title">${lc.name}</span>
            ${badge}
          </div>
          <div class="lic-rl">${lc.real_life}</div>
          <div class="lic-unlocks"><strong>Unlocks:</strong> ${lc.unlocks}</div>
          ${chksHtml}
          ${feeHtml}
        </div>`;
      }).join(''));
    }
    return;
  }

  if (ACTIVE_APP === 'survival') {
    const pit = s.pit_info || {};
    const foodVal = Math.max(0, Math.min(100, Math.round(100 - (s.hunger || 0))));
    const enerVal = Math.max(0, Math.min(100, Math.round(100 - (s.fatigue || 0))));
    const fCol = vitalBarColor(foodVal);
    const eCol = vitalBarColor(enerVal);
    const SVG_NUTR = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M4 3v7a3 3 0 0 0 6 0V3"/><path d="M7 3v18"/><path d="M16 3v18"/><path d="M16 3c3 0 4 3 4 6v4h-4"/></svg>`;
    const SVG_ENER = `<svg viewBox="0 0 24 24" fill="currentColor"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`;
    const boostHtml = pit.boost_min > 0
      ? `<span class="tag ico-inline" style="color:#F4F5F7;">${SVG_ENER}<span>BOOST ${pit.boost_min}m</span></span>`
      : '';
    setHtmlCached('pit-vitals-card', `
      <div class="pit-vitals-grid">
        <div class="pit-vital-col">
          <div class="pit-vital-hdr"><span class="ico-inline" style="color:${fCol};">${SVG_NUTR}<span>NUTRITION</span></span><span style="color:${fCol};">${foodVal}%</span></div>
          <div class="progress-wrap"><div class="progress-fill" style="width:${foodVal}%;background:${fCol};"></div></div>
        </div>
        <div class="pit-vital-col">
          <div class="pit-vital-hdr"><span class="ico-inline" style="color:${eCol};">${SVG_ENER}<span>ENERGY</span></span><span style="color:${eCol};">${enerVal}%</span></div>
          <div class="progress-wrap"><div class="progress-fill" style="width:${enerVal}%;background:${eCol};"></div></div>
        </div>
      </div>
      <div class="num" style="display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:12px;color:var(--dim);">
        <span style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${pit.zone_lbl || s.zone_text}</span>
        ${boostHtml}
      </div>
    `);

    if (PIT_TAB === 'food') {
      const nf = pit.nearest_food;
      const ng = pit.nearest_owned_garage;
      let foodVenueHtml = '';
      if (pit.at_owned_garage) {
        foodVenueHtml = `<div class="pit-venue-row"><strong style="color:var(--green);">✓ PARKED AT ${pit.at_owned_garage_name}</strong><span class="tag" style="color:var(--green);">FREE MEAL</span></div>`;
      } else if (pit.at_food) {
        foodVenueHtml = `<div class="pit-venue-row"><strong style="color:var(--green);">✓ PARKED AT ${pit.at_food_name}</strong><span class="tag" style="color:var(--green);">READY</span></div>`;
      } else {
        foodVenueHtml = `
          ${ng ? `<div class="pit-venue-row"><span style="color:var(--dim);">Nearest Garage: <strong style="color:var(--green);">${ng.name}</strong></span><span class="tag num" style="color:var(--green);">${ng.dist_km} km</span></div>` : ''}
          <div class="pit-venue-row">
            <span style="color:var(--dim);">Nearest Dining: <strong style="color:#fff;">${nf ? nf.name : '—'}</strong></span>
            ${nf ? `<span class="tag num" style="color:var(--cyan);">${nf.dist_km} km</span>` : ''}
          </div>
        `;
      }
      setHtmlCached('pit-food-venue', foodVenueHtml);
    } else if (PIT_TAB === 'sleep') {
      const nh = pit.nearest_hotel;
      const ng = pit.nearest_owned_garage;
      let sleepVenueHtml = '';
      if (pit.at_owned_garage) {
        sleepVenueHtml = `<div class="pit-venue-row"><strong style="color:var(--green);">✓ PARKED AT ${pit.at_owned_garage_name}</strong><span class="tag" style="color:var(--green);">FREE REST</span></div>`;
      } else if (pit.at_hotel) {
        sleepVenueHtml = `<div class="pit-venue-row"><strong style="color:var(--cyan);">✓ PARKED AT ${pit.at_hotel_name}</strong><span class="tag" style="color:var(--cyan);">HOTEL READY</span></div>`;
      } else {
        sleepVenueHtml = `
          ${ng ? `<div class="pit-venue-row"><span style="color:var(--dim);">Nearest Garage: <strong style="color:var(--green);">${ng.name}</strong></span><span class="tag num" style="color:var(--green);">${ng.dist_km} km</span></div>` : ''}
          ${nh ? `<div class="pit-venue-row"><span style="color:var(--dim);">Nearest Hotel: <strong style="color:#fff;">${nh.name}</strong></span><span class="tag num" style="color:var(--cyan);">${nh.dist_km} km</span></div>` : ''}
        `;
      }
      setHtmlCached('pit-sleep-venue', sleepVenueHtml);
    } else if (PIT_TAB === 'fuel') {
      const fp = pit.fuel_pct ?? 0;
      const fBarCol = fp <= 15 ? 'var(--red)' : (fp <= 30 ? 'var(--amber)' : 'var(--green)');
      setHtmlCached('pit-fuel-card', `
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <strong style="font-size:12.5px;color:#fff;">FUEL TANK</strong>
          <span class="num" style="font-size:12.5px;font-weight:600;color:${fBarCol};">${pit.fuel_l ?? '--'} / ${pit.max_fuel_l ?? '--'} L (${Math.round(fp)}%)</span>
        </div>
        <div class="progress-wrap"><div class="progress-fill" style="width:${fp}%;background:${fBarCol};"></div></div>
        <div class="num" style="display:flex;justify-content:space-between;font-size:12px;color:var(--dim);">
          <span>Rate: 1.85 €/L</span>
          <span>Est. Full Fill: <strong style="color:var(--amber);">~${pit.fill_cost ?? 0} €</strong></span>
        </div>
      `);
      const ngas = pit.nearest_gas;
      const gasVenueHtml = pit.at_gas
        ? `<div class="pit-venue-row"><strong style="color:var(--green);">✓ PARKED AT ${pit.at_gas_name}</strong><span class="tag num" style="color:var(--amber);">1.85 €/L</span></div>`
        : `<div class="pit-venue-row">
             <span style="color:var(--dim);">Nearest Fuel Station: <strong style="color:#fff;">${ngas ? ngas.name : '—'}</strong></span>
             ${ngas ? `<span class="tag num" style="color:var(--amber);">${ngas.dist_km} km</span>` : ''}
           </div>`;
      setHtmlCached('pit-gas-venue', gasVenueHtml);
    }
    return;
  }

  if (ACTIVE_APP === 'log') {
    const entries = s.log || [];
    setHtmlCached('log-full-list', entries.length
      ? entries.map((line, i) => {
          const u = line.toUpperCase();
          let cls = i === 0 ? 'latest' : '';
          if (u.includes('COMPLETED') || u.includes('PAID') || u.includes('CREDITED') || u.includes('SOLD') || u.includes('FREE REPAIR')) cls = 'ok';
          else if (u.includes('FINE') || u.includes('CRASH') || u.includes('TOW') || u.includes('DEBT') || u.includes('INSUFFICIENT')) cls = 'err';
          else if (u.includes('RENTAL') || u.includes('REFUEL') || u.includes('WORKSHOP') || u.includes('LOAN') || u.includes('BOUGHT')) cls = 'warn';
          return `<div class="log-entry ${cls}">${line}</div>`;
        }).join('')
      : `<div class="card" style="font-size:10px;color:var(--dim);text-align:center;">No career activity logged yet.</div>`
    );
    return;
  }

  if (ACTIVE_APP === 'pois') {
    updateSortHeaders('pois');
    const disc = s.discovery || { visited: 0, total: s.pois.length, pct: 0 };
    setHtmlCached('poi-discovery-bar', `
      <div class="poi-disc-row">
        <span>EIFEL LANDMARK DISCOVERY (+XP EACH)</span>
        <span class="num" style="color:var(--green);">${disc.visited} / ${disc.total} (${Math.round(disc.pct)}%)</span>
      </div>
      <div class="progress-wrap"><div class="progress-fill" style="width:${disc.pct}%;background:var(--green);"></div></div>
    `);
    const q = (POI_SEARCH || '').trim().toLowerCase();
    const filteredPois = s.pois.filter(p => {
      if (POI_FILTER !== 'All' && p.type !== POI_FILTER) return false;
      if (q && !p.name.toLowerCase().includes(q) && !(p.town || '').toLowerCase().includes(q)) return false;
      return true;
    });
    const hdr = document.getElementById('pois-hdr-title');
    if (hdr) hdr.textContent = `Eifel GPS (${disc.visited}/${disc.total})`;
    const poiRows = sortList(filteredPois, 'pois');
    setHtmlCached('tbody-pois', poiRows.map(p =>
      `<tr>
        <td class="no-i18n">${p.visited ? '<span style="color:#4ADE80;margin-right:4px;">✓</span>' : ''}${p.name}</td><td>${esc(tr(p.type))}</td><td class="no-i18n" style="color:var(--dim);">${p.town || '—'}</td><td class="num td-nowrap" style="color:var(--cyan);">${fmtDist(p.from_me, 1)}</td>
      </tr>`
    ).join(''));
    return;
  }

  if (ACTIVE_APP === 'settings') {
    const adminRow = document.getElementById('set-admin-panel-row');
    if (adminRow) adminRow.style.display = s.is_dev ? '' : 'none';
    const connEl = document.getElementById('lbl-set-conn');
    if (connEl) {
      connEl.textContent = s.shm_connected ? `${tr('Connected')} · ${s.session_tag}` : tr('Waiting for AC EVO...');
      connEl.style.color = s.shm_connected ? '#4ADE80' : 'var(--dim)';
    }
    const hsChk = document.getElementById('chk-hud-stats');
    if (hsChk) hsChk.checked = !!s.show_hud_stats;
    const slotLbl = document.getElementById('lbl-active-slot');
    if (slotLbl) {
      slotLbl.textContent = tr(s.status_label || (s.is_awake ? 'AWAKE' : 'DREAMING'));
      slotLbl.style.color = s.is_awake ? 'var(--green-hi)' : 'var(--dim)';
    }
    const fbBtn = document.getElementById('btn-flashback');
    if (fbBtn) {
      const fb = s.flashback || { remaining: 0, limit: 4, available: false };
      fbBtn.textContent = `${tr('Dream Token')} (${fb.remaining}/${fb.limit})`;
      fbBtn.disabled = !fb.available;
    }
    const tbChk = document.getElementById('chk-taskbar');
    if (tbChk) tbChk.checked = !!s.show_taskbar_icon;
    const curScale = Number(s.text_scale || 100);
    [85, 100, 115, 130].forEach(v => {
      const b = document.getElementById('btn-scale-' + v);
      if (b) b.classList.toggle('active', v === curScale);
    });
    const curUnit = (s.distance_unit || 'km').toLowerCase();
    ['km', 'mi'].forEach(u => {
      const b = document.getElementById('btn-unit-' + u);
      if (b) b.classList.toggle('active', u === curUnit);
    });
    const curLang = (s.language || 'en').toLowerCase();
    ['en', 'de', 'fr', 'es', 'it'].forEach(lg => {
      const b = document.getElementById('btn-lang-' + lg);
      if (b) b.classList.toggle('active', lg === curLang);
    });
    const tutChk = document.getElementById('chk-tutorials');
    if (tutChk) tutChk.checked = (s.show_tutorials !== false);
    const acChk = document.getElementById('chk-autoclose');
    if (acChk) acChk.checked = !!s.auto_close;
    const rSr = document.getElementById('rng-sign-r');
    const rSb = document.getElementById('rng-sign-b');
    if (rSr && document.activeElement !== rSr) rSr.value = s.sign_right ?? 190;
    if (rSb && document.activeElement !== rSb) rSb.value = s.sign_bottom ?? 175;
    const rGx = document.getElementById('rng-gforce-x');
    const rGy = document.getElementById('rng-gforce-y');
    if (rGx && document.activeElement !== rGx) rGx.value = s.gforce_offset_x ?? 0;
    if (rGy && document.activeElement !== rGy) rGy.value = s.gforce_offset_y ?? 0;
    const rCx = document.getElementById('rng-circles-x');
    const rCy = document.getElementById('rng-circles-y');
    if (rCx && document.activeElement !== rCx) rCx.value = s.circles_offset_x ?? 0;
    if (rCy && document.activeElement !== rCy) rCy.value = s.circles_offset_y ?? 0;
    const rHx = document.getElementById('rng-safe-x');
    const rHy = document.getElementById('rng-safe-y');
    if (rHx && document.activeElement !== rHx) rHx.value = s.hud_safe_x ?? 0;
    if (rHy && document.activeElement !== rHy) rHy.value = s.hud_safe_y ?? 0;
    const bp = document.getElementById('lbl-bind-phone');
    const bh = document.getElementById('lbl-bind-hud');
    if (bp) bp.textContent = (s.input_binds && s.input_binds.phone) || 'TAB';
    if (bh) bh.textContent = (s.input_binds && s.input_binds.hud) || 'Shift+TAB';

    const verEl = document.getElementById('lbl-app-ver');
    if (verEl) verEl.textContent = `v${s.app_version || '0.4.0'}${s.portable_mode ? ' (Portable)' : ''}`;
    const ls = s.ace_logs || {};
    const lsEl = document.getElementById('lbl-logs-status');
    if (lsEl) {
      lsEl.textContent = tr(ls.has_logs ? 'Found (Active)' : (ls.found ? 'Folder Found' : 'Not Found'));
      lsEl.style.color = ls.found ? '#4ADE80' : 'var(--gold)';
    }
    const liEl = document.getElementById('inp-ace-logs');
    if (liEl && document.activeElement !== liEl) {
      liEl.value = ls.custom_dir || '';
      liEl.placeholder = ls.default_dir ? `Auto: ${ls.default_dir}` : tr('Auto-detected (leave blank for default)');
    }
    const ddEl = document.getElementById('lbl-data-dir');
    if (ddEl && s.data_dir) ddEl.textContent = s.data_dir;
    const upd = s.update_info || {};
    const usEl = document.getElementById('lbl-upd-status');
    const uiBtn = document.getElementById('btn-upd-install');
    if (usEl) {
      if (upd.checking) usEl.textContent = tr('Checking GitHub Releases...');
      else if (upd.updating) usEl.textContent = tr('Downloading & applying update...');
      else if (upd.status === 'available') {
        usEl.innerHTML = `<strong style="color:#4ADE80;">v${esc(upd.latest_version)} ${esc(tr('available'))}!</strong> ${esc(tr('Your save data stays untouched.'))}`;
      } else if (upd.status === 'up_to_date') {
        usEl.textContent = `${tr('Up to date')} (v${upd.current_version || s.app_version || '0.5.0'}).`;
      } else if (upd.status === 'error') {
        usEl.textContent = `${tr('Check failed')}: ${upd.error_msg || 'offline'}`;
      } else {
        usEl.textContent = upd.repo ? `Repo: ${upd.repo}` : tr('Check GitHub Releases for newer versions.');
      }
    }
    if (uiBtn) {
      uiBtn.style.display = (upd.status === 'available') ? 'inline-block' : 'none';
      uiBtn.textContent = tr(upd.can_auto_install ? 'Install' : 'Download');
    }
  }
}

function renderState(s) {
  STATE = s;
  setCompactMode(IS_PILLS);
  applyTextScale(s.text_scale || 100);
  if (typeof setLanguageAndUnit === 'function') {
    setLanguageAndUnit(s.language || 'en', s.distance_unit || 'km');
  }

  if (IS_POPUP) {
    renderParkPopups(s.is_awake ? s.park_prompt : null);
    return;
  }

  if (IS_SIGN) {
    if (!s.is_awake) {
      if (window.pywebview && pywebview.api) pywebview.api.set_sign_visible(false);
      return;
    }
    const sl = s.speed_limit || { visible: false, limit: 100, speeding: false, changed: false, change_dir: 'down' };
    const signEl = document.getElementById('hud-speed-sign');
    const txtEl = document.getElementById('hud-speed-txt');
    if (signEl && txtEl) {
      const showSign = Boolean(sl && sl.visible && sl.limit > 0);
      if (window.pywebview && pywebview.api) pywebview.api.set_sign_visible(showSign);
      if (!showSign) {
        signEl.style.display = 'none';
        return;
      }
      signEl.style.display = 'flex';
      const dispLim = fmtLimit(sl.limit);
      let cls = 'speed-sign-wrap';
      if (dispLim < 100) cls += ' d2';
      // Flash ONCE when speed limit changes (green up / yellow down), then settle cleanly!
      if (sl.change_ts && sl.change_ts !== window._lastSignChangeTs) {
        window._lastSignChangeTs = sl.change_ts;
        window._signFlashUntil = Date.now() + 720;
        window._signFlashDir = sl.change_dir === 'up' ? 'up' : 'down';
        signEl.className = 'speed-sign-wrap' + (dispLim < 100 ? ' d2' : '');
        void signEl.offsetWidth;
      }
      if (Date.now() < (window._signFlashUntil || 0)) {
        cls += (window._signFlashDir === 'up' ? ' changed-up' : ' changed-down');
      } else if (sl.speeding) {
        cls += ' speeding';
      }
      txtEl.textContent = String(dispLim);
      if (signEl.className !== cls) signEl.className = cls;
    }
    return;
  }

  if (IS_ALERT) {
    if (!s.is_awake) {
      if (window.pywebview && pywebview.api) pywebview.api.set_alert_visible(false);
      return;
    }
    const rh = document.getElementById('radar-hud');
    const ra = s.radar_alert;
    const rr = s.radar_result;
    const hasRes = Boolean(rr && rr.ts);
    const hasRadar = Boolean(!hasRes && ra && ra.dist_m !== undefined);
    if (window.pywebview && pywebview.api) pywebview.api.set_alert_visible(hasRadar);

    if (!window._radarBlinkTimer) {
      window._radarBlinkDim = false;
      window._radarBlinkTimer = setInterval(() => {
        window._radarBlinkDim = !window._radarBlinkDim;
        const rEl = document.getElementById('radar-hud');
        if (rEl && rEl.classList.contains('show')) {
          rEl.classList.toggle('blink-dim', window._radarBlinkDim);
        }
      }, 240);
    }

    if (rh) {
      if (hasRadar) {
        const d = Number(ra.dist_m || 100);
        const lvl = (d <= 20) ? 5 : (d <= 40 ? 4 : (d <= 60 ? 3 : (d <= 80 ? 2 : 1)));
        const dimCls = window._radarBlinkDim ? ' blink-dim' : '';
        const cls = `radar-hud show lvl-${lvl}` + (ra.speeding ? ' over' : '') + dimCls;
        if (rh.className !== cls) rh.className = cls;
        const arrEl = document.getElementById('radar-arrow');
        if (arrEl) {
          const deg = Math.max(-75, Math.min(75, Number(ra.rel_deg || 0)));
          arrEl.style.transform = `rotate(${deg}deg)`;
        }
      } else if (rh.classList.contains('show')) {
        rh.className = 'radar-hud';
      }
    }
    return;
  }

  if (IS_CIRCLES) {
    if (!s.is_awake) {
      if (window.pywebview && pywebview.api && pywebview.api.set_circles_visible) pywebview.api.set_circles_visible(false);
      return;
    }
    const cf = document.getElementById('center-flash');
    const rrEl = document.getElementById('radar-result');
    const fa = s.flash_alert;
    const rr = s.radar_result;
    const hasFlash = Boolean(fa && fa.icon);
    const hasRes = Boolean(rr && rr.ts);
    if (window.pywebview && pywebview.api && pywebview.api.set_circles_visible) pywebview.api.set_circles_visible(hasFlash || hasRes);

    if (rrEl) {
      if (hasRes) {
        if (rr.ts !== window._lastRadarResTs) {
          window._lastRadarResTs = rr.ts;
          rrEl.className = 'radar-result';
          void rrEl.offsetWidth;
        }
        const rCls = 'radar-result show' + (rr.caught ? ' caught' : '');
        if (rrEl.className !== rCls) rrEl.className = rCls;
      } else if (rrEl.classList.contains('show')) {
        rrEl.className = 'radar-result';
      }
    }

    if (cf) {
      if (hasFlash) {
        const ICONS = {
          comfort: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="6" r="3"/><path d="M5 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2"/><path d="M2 10l2-2-2-2"/><path d="M22 10l-2-2 2-2"/></svg>`,
          speed: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 17a9 9 0 1 1 15 0"/><line x1="12" y1="13" x2="17" y2="8"/><circle cx="12" cy="13" r="1.5" fill="currentColor"/></svg>`,
          cargo: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><path d="M12 3v6l-2 3 3 2-1 7"/></svg>`,
          car: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/><path d="M12 3v3M8 4l1.5 2M16 4l-1.5 2"/></svg>`,
          camera: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`,
          bored: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="8" y1="10" x2="10.5" y2="10"/><line x1="13.5" y1="10" x2="16" y2="10"/><line x1="9" y1="15.5" x2="15" y2="15.5"/></svg>`,
          thrill: `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2c.7 3.2-1.8 5.2-1.8 7.5 0 1.4 1 2.5 2.3 2.5 1.7 0 2.7-1.6 2.7-3.4 2.3 1.7 3.8 4.4 3.8 7.4a7 7 0 1 1-14 0c0-3.7 2.2-6.7 4.7-9.1.7-.7 1.6-1.8 2.3-4.9z"/></svg>`,
          smooth: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 14s1.5 2.2 4 2.2 4-2.2 4-2.2"/><circle cx="9" cy="10" r="1" fill="currentColor"/><circle cx="15" cy="10" r="1" fill="currentColor"/></svg>`,
          cargo_ok: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 8l-9-5-9 5v8l9 5 9-5V8z"/><polyline points="8.5 12.5 11 15 16 9.5"/></svg>`
        };
        const newCls = 'center-flash show ' + (fa.kind || 'warn');
        const tsChanged = Boolean(fa.ts && fa.ts !== LAST_FLASH_TS);
        if (tsChanged) {
          LAST_FLASH_TS = fa.ts;
          if (fa.kind === 'ok') {
            cf.className = 'center-flash';
            void cf.offsetWidth;
          }
        }
        if (cf.className !== newCls) cf.className = newCls;
        setHtmlCached('center-flash', ICONS[fa.icon] || ICONS.comfort);
      } else if (cf.classList.contains('show')) {
        LAST_FLASH_TS = 0;
        cf.className = 'center-flash';
        setHtmlCached('center-flash', '');
      }
    }
    return;
  }

  if (IS_PILLS) {
    if (!s.is_awake) {
      ['hud-row-stats','row-food','row-energy','hud-mission-card','hud-map-gps','hud-car-select','hud-recovery-card','hud-gps-card'].forEach(id => {
        const el = document.getElementById(id); if (el) el.style.display = 'none';
      });
      const ub0 = document.getElementById('under-banner');
      if (ub0) ub0.className = 'under-pill-banner';
      return;
    }
    const isMap = Boolean(s.shm_connected && s.map_open);
    const inCarSel = Boolean(s.shm_connected && s.in_car_select && !isMap);
    const inMenu = Boolean(s.shm_connected && (s.is_paused || s.leaderboard_open || s.in_garage_ui) && !isMap);
    const isDriving = Boolean(s.shm_connected && !s.is_paused && !isMap && !s.leaderboard_open && !s.in_garage_ui && !inCarSel);

    const suppressDup = Boolean(s.park_prompt && (s.park_prompt.kind === 'payment' || s.park_prompt.kind === 'fine' || s.park_prompt.kind === 'event'));
    if (s.banner && s.banner.ts > LAST_BANNER_TS && s.banner.msg) {
      LAST_BANNER_TS = s.banner.ts;
      if (!suppressDup && isDriving) showNotifications(s.banner.msg, s.banner.kind);
    }
    // Hide notification banners in pause menus, World Map, Leaderboards, Car Selection, and during Payment/Fine/Event Receipts
    const ubEl = document.getElementById('under-banner');
    if (ubEl && (isMap || inMenu || inCarSel || suppressDup)) ubEl.className = 'under-pill-banner';

    // WORLD MAP MODE: show ONLY the minimal GPS destination hint, hide every other HUD element
    const mapGpsEl = document.getElementById('hud-map-gps');
    if (mapGpsEl) {
      const mh = isMap ? s.map_gps_hint : null;
      if (mh && mh.target) {
        const SVG_PIN_M = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/></svg>`;
        const nextTxt = mh.next_dest ? `<span class="map-gps-next">→ ${mh.next_dest}</span>` : '';
        mapGpsEl.style.display = 'inline-flex';
        setHtmlCached('hud-map-gps', `${SVG_PIN_M}<span class="map-gps-tag">${mh.stage}</span><span class="map-gps-tgt">${mh.target}</span>${nextTxt}`);
      } else {
        mapGpsEl.style.display = 'none';
      }
    }

    // CAR SELECTION MODE: show ONLY target car name, trim & variant when on a car delivery / client car job
    const carSelEl = document.getElementById('hud-car-select');
    if (carSelEl) {
      const cs = (!isMap && (inCarSel || (s.in_garage_ui && s.car_select_hint))) ? s.car_select_hint : null;
      if (cs && cs.car_name) {
        const SVG_CAR_M = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M5 17H3v-5l2-5h14l2 5v5h-2"/><circle cx="7.5" cy="17.5" r="2"/><circle cx="16.5" cy="17.5" r="2"/></svg>`;
        const vtHtml = cs.variant_trim ? `<span class="map-gps-trim no-i18n">${esc(cs.variant_trim)}</span>` : '';
        carSelEl.style.display = 'inline-flex';
        setHtmlCached('hud-car-select', `${SVG_CAR_M}<span class="map-gps-tag">${esc(tr('TARGET CAR'))}</span><span class="map-gps-tgt no-i18n">${esc(cs.car_name)}</span>${vtHtml}`);
      } else {
        carSelEl.style.display = 'none';
      }
    }

    // Row 1: Money · Level · Rating (always shown if enabled OR auto-pops for 5.5s with live roll whenever any value changes!)
    const nowMs = Date.now();
    const curBal = Math.round(Number(s.balance || 0));
    const curLvl = Number(s.level || 1);
    const curRep = Number((s.rating || 5.0).toFixed(1));
    if (window._hudPrevBal === undefined) {
      window._hudPrevBal = curBal;
      window._hudDispBal = curBal;
      window._hudPrevLvl = curLvl;
      window._hudPrevRep = curRep;
      window._hudStatsUntil = 0;
    } else {
      let statChanged = false;
      if (curBal !== window._hudPrevBal) {
        const startV = window._hudDispBal ?? window._hudPrevBal;
        const endV = curBal;
        window._hudPrevBal = curBal;
        window._hudStatsUntil = nowMs + 5800;
        statChanged = true;
        const mEl = document.getElementById('fp-money');
        if (mEl) {
          mEl.classList.remove('stat-bump');
          void mEl.offsetWidth;
          mEl.classList.add('stat-bump');
          const t0 = performance.now();
          const dur = 620;
          if (window._balAnimRaf) cancelAnimationFrame(window._balAnimRaf);
          const stepBal = (t) => {
            const k = Math.min(1, (t - t0) / dur);
            const eased = 1 - Math.pow(1 - k, 3);
            const val = Math.round(startV + (endV - startV) * eased);
            window._hudDispBal = val;
            mEl.textContent = `${val.toLocaleString()} €`;
            if (k < 1) window._balAnimRaf = requestAnimationFrame(stepBal);
          };
          window._balAnimRaf = requestAnimationFrame(stepBal);
        }
      }
      if (curLvl !== window._hudPrevLvl) {
        window._hudPrevLvl = curLvl;
        window._hudStatsUntil = nowMs + 5800;
        statChanged = true;
        const lw = document.getElementById('fp-lvl-wrap');
        if (lw) { lw.classList.remove('stat-bump'); void lw.offsetWidth; lw.classList.add('stat-bump'); }
      }
      if (Math.abs(curRep - window._hudPrevRep) >= 0.05) {
        window._hudPrevRep = curRep;
        window._hudStatsUntil = nowMs + 5800;
        statChanged = true;
        const rw = document.getElementById('fp-rep-wrap');
        if (rw) { rw.classList.remove('stat-bump'); void rw.offsetWidth; rw.classList.add('stat-bump'); }
      }
      if (statChanged) requestAnimationFrame(syncCompactSize);
    }

    // Inline icon micro-badges inside #hud-row-stats (text-only style: key + time + price, wrench + %, red shield for uninsured road cars)
    const SVG_KEY = `<svg class="hud-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><circle cx="7.5" cy="15.5" r="4.5"/><path d="M11 12l9-9"/><path d="M17 6l3 3"/></svg>`;
    const SVG_DMG = `<svg class="hud-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M14.7 6.3a4 4 0 0 0-5.4 5.4l-6 6 2.8 2.8 6-6a4 4 0 0 0 5.4-5.4l-2.1 2.1-2.8-2.8 2.1-2.1z"/></svg>`;
    const SVG_NOINS = `<svg class="hud-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z"/><line x1="12" y1="8" x2="12" y2="13"/><circle cx="12" cy="16.5" r="0.8" fill="currentColor"/></svg>`;
    const micros = [];
    let hasDmgIcon = false;
    if (isDriving) {
      if (s.active_road_uninsured) {
        micros.push(`<span class="hud-stat-pair red" title="${esc(tr('Insurance Expired'))}">${SVG_NOINS}<span>${esc(tr('NO INS'))}</span></span>`);
      } else if (Number(s.active_road_ins_low_km || 0) > 0) {
        micros.push(`<span class="hud-stat-pair amber" title="${esc(tr('Insurance Low'))}">${SVG_NOINS}<span>${fmtDist(s.active_road_ins_low_km, 0)}</span></span>`);
      }
      const rh = s.active_rental_hud;
      if (rh && rh.rate > 0) {
        if (rh.in_trial) {
          micros.push(`<span class="hud-stat-pair green" title="Free 10-min test drive remaining">${SVG_KEY}<span>${rh.trial_rem_mmss}</span></span>`);
        } else {
          micros.push(`<span class="hud-stat-pair amber" title="${esc(rh.name)} · ${rh.rate} €/min">${SVG_KEY}<span>${rh.elapsed_mmss} ${rh.accrued.toLocaleString()}€</span></span>`);
        }
      } else if (s.active_rental_rate > 0) {
        micros.push(`<span class="hud-stat-pair amber" title="Active Rental">${SVG_KEY}<span>${s.active_rental_rate}€/m</span></span>`);
      }
      if (s.active_dmg_pct > 0) {
        hasDmgIcon = true;
        const dCls = s.free_repair ? 'green' : (s.active_dmg_pct >= 25 ? 'red' : 'amber');
        const dTip = s.free_repair ? 'Free Not-At-Fault Repair Pass' : 'Vehicle Damage';
        micros.push(`<span class="hud-stat-pair ${dCls}" title="${dTip}">${SVG_DMG}<span>${Math.round(s.active_dmg_pct)}%</span></span>`);
      }
    }
    if (hasDmgIcon && !_DMG_ICON_NOTIFIED) {
      _DMG_ICON_NOTIFIED = true;
      if (window.pywebview && pywebview.api && pywebview.api.note_damage_icon_seen) pywebview.api.note_damage_icon_seen();
    } else if (!hasDmgIcon) {
      _DMG_ICON_NOTIFIED = false;
    }

    const rowStats = document.getElementById('hud-row-stats');
    const coreStats = document.getElementById('hud-stats-core');
    const inlineMicros = document.getElementById('hud-inline-micros');
    const inPaintshop = Boolean(s.paintshop_preview) && !isMap && !s.leaderboard_open && !inCarSel;
    const showCoreStats = (isDriving && (Boolean(s.show_hud_stats) || nowMs < (window._hudStatsUntil || 0))) || inPaintshop;
    const showRowStats = showCoreStats || micros.length > 0;
    if (rowStats) {
      rowStats.style.display = showRowStats ? 'flex' : 'none';
      if (inlineMicros) {
        if (micros.length > 0) {
          inlineMicros.style.display = 'inline-flex';
          setHtmlCached('hud-inline-micros', micros.join('<span class="hud-sep">·</span>') + (showCoreStats ? '<span class="hud-sep">·</span>' : ''));
        } else {
          inlineMicros.style.display = 'none';
        }
      }
      if (coreStats) coreStats.style.display = showCoreStats ? 'inline-flex' : 'none';
      if (showCoreStats) {
        if (!window._balAnimRaf) {
          document.getElementById('fp-money').textContent = `${curBal.toLocaleString()} €`;
        }
        document.getElementById('fp-lvl').textContent = `${curLvl}`;
        document.getElementById('fp-rep').textContent = `${curRep.toFixed(1)}`;
      }
    }

    // Rows 2 & 3: Nutrition & Energy bars (driving only, visible <= 25%: Yellow 10-25%, Red <= 10%)
    const foodRem = Math.max(0, Math.min(100, 100 - (s.hunger || 0)));
    const enerRem = Math.max(0, Math.min(100, 100 - (s.fatigue || 0)));
    const rFood = document.getElementById('row-food');
    const rEner = document.getElementById('row-energy');
    const bHng = document.getElementById('bar-hng');
    const bFtg = document.getElementById('bar-ftg');
    if (rFood) rFood.style.display = (isDriving && foodRem <= 25) ? 'flex' : 'none';
    if (rEner) rEner.style.display = (isDriving && enerRem <= 25) ? 'flex' : 'none';
    if (bHng) {
      bHng.style.width = `${foodRem.toFixed(1)}%`;
      bHng.style.background = vitalBarColor(foodRem);
    }
    if (bFtg) {
      bFtg.style.width = `${enerRem.toFixed(1)}%`;
      bFtg.style.background = vitalBarColor(enerRem);
    }

    // Live Eating / Sleeping / Owned-Garage Recovery Progress Card (driving/parked only, hidden on map/pause)
    const rcEl = document.getElementById('hud-recovery-card');
    const rc = isDriving ? s.hud_recovery : null;
    if (rcEl && rc) {
      const SVG_PIN_R  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/></svg>`;
      const SVG_MEAL_R = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M4 3v7a3 3 0 0 0 6 0V3"/><path d="M7 3v18"/><path d="M16 3v18"/><path d="M16 3c3 0 4 3 4 6v4h-4"/></svg>`;
      const SVG_SLP_R  = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="square"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>`;
      const SVG_BOLT_R = `<svg viewBox="0 0 24 24" fill="currentColor"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`;
      const rIco = (rc.kind === 'meal') ? SVG_MEAL_R : SVG_SLP_R;
      const pPct = Math.max(0, Math.min(100, Number(rc.progress_pct || 0)));
      const fPct = Math.max(0, Math.min(100, Math.round(rc.food_pct || 0)));
      const ePct = Math.max(0, Math.min(100, Math.round(rc.energy_pct || 0)));
      const showFoodBar = Boolean(rc.filling_food) || (!rc.filling_energy && rc.kind === 'meal');
      const showEnerBar = Boolean(rc.filling_energy) || (!rc.filling_food && rc.kind !== 'meal');
      const barsHtml = `
        ${showFoodBar ? `
        <div class="mc-bar-row">
          <div class="mc-bar-hdr"><span class="mc-bar-ico">${SVG_MEAL_R}<span>${esc(tr('NUTRITION'))}</span> <span style="color:#4ADE80;">▲</span></span><span style="color:#4ADE80;">${fPct}%</span></div>
          <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${fPct}%;background:#4ADE80;"></div></div>
        </div>` : ''}
        ${showEnerBar ? `
        <div class="mc-bar-row">
          <div class="mc-bar-hdr"><span class="mc-bar-ico">${SVG_BOLT_R}<span>${esc(tr('ENERGY'))}</span> <span style="color:#4ADE80;">▲</span></span><span style="color:#4ADE80;">${ePct}%</span></div>
          <div class="mc-bar-track"><div class="mc-bar-fill" style="width:${ePct}%;background:#4ADE80;"></div></div>
        </div>` : ''}
      `;
      rcEl.style.display = 'flex';
      setHtmlCached('hud-recovery-card', `
        <div class="mc-top">
          <span class="mc-cat">${rIco}<span>${esc(tr(rc.title))}</span></span>
          <span class="mc-tier" style="color:#4ADE80;">${esc(tr('STAY PARKED'))} · ${rc.rem_sec}s</span>
        </div>
        <div class="mc-subj">${esc(tr(rc.subject))}</div>
        <div class="mc-route">${SVG_PIN_R}<span class="no-i18n">${esc(rc.venue)}</span></div>
        ${barsHtml}
      `);
    } else if (rcEl) {
      rcEl.style.display = 'none';
    }

    // Free Roam Single-Line In-Game AC EVO GPS Target & Distance (driving only, auto-clears on arrival)
    const gpsEl = document.getElementById('hud-gps-card');
    const gNav = (isDriving && !s.hud_mission) ? s.hud_gps : null;
    if (gpsEl && gNav) {
      const SVG_PIN_G = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s7-6.2 7-12a7 7 0 1 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/></svg>`;
      gpsEl.style.display = 'flex';
      setHtmlCached('hud-gps-card', `
        <span class="gps-hud-main">${SVG_PIN_G}<span class="gps-hud-name no-i18n">${gNav.name}</span></span>
        <span class="gps-hud-dist num">${convertUnitsText(gNav.dist_label || '')}</span>
      `);
    } else if (gpsEl) {
      gpsEl.style.display = 'none';
    }

    // Active Mission Card (hidden on HUD in pause/menus/map OR when Phone is open on Dispatch & already mirroring it!)
    const mcEl = document.getElementById('hud-mission-card');
    const mirroredOnPhone = Boolean(s.phone_visible && s.phone_active_app === 'dispatch' && s.active_job);
    const m = (isDriving && !mirroredOnPhone) ? s.hud_mission : null;
    if (m) {
      mcEl.style.display = 'flex';
      mcEl.className = 'mission-card' + (m.frozen ? ' frozen-bars' : '');
      setHtmlCached('hud-mission-card', buildMissionCardHtml(m));
    } else {
      mcEl.style.display = 'none';
    }

    syncCompactSize();
    requestAnimationFrame(syncCompactSize);
    setTimeout(syncCompactSize, 80);
    return;
  }

  // Phone window rendering (compact clock + live map status bar + bottom Career & Vehicle dock)
  const clkEl = document.getElementById('lbl-clock');
  if (clkEl && s.clock_txt) {
    clkEl.textContent = s.clock_txt;
    clkEl.title = s.clock_is_game ? 'In-Game Clock (AC EVO)' : 'Local PC Time (in-game clock not detected yet)';
  }
  const shmEl = document.getElementById('lbl-shm');
  shmEl.className = (s.is_awake && s.shm_connected) ? "shm-pill live" : "shm-pill";
  document.getElementById('shm-txt').textContent = tr(s.status_label || (s.is_awake ? "AWAKE" : "DREAMING"));

  // Dreaming / WAKE UP 3-slot overlay
  const dreamEl = document.getElementById('dream-overlay');
  const shellEl = document.getElementById('phone-shell');
  const dockEl = document.getElementById('career-dock');
  const botBarEl = document.getElementById('phone-bottom-bar');
  if (dreamEl) {
    const showDream = !s.is_awake;
    dreamEl.classList.toggle('show', showDream);
    if (shellEl) shellEl.classList.toggle('dreaming', showDream);
    if (dockEl) dockEl.style.display = showDream ? 'none' : '';
    if (botBarEl) botBarEl.style.display = showDream ? 'none' : '';
    if (showDream) {
      const dw = document.getElementById('dream-welcome');
      const ds = document.getElementById('dream-slots-wrap');
      if (dw) dw.style.display = DREAM_SLOTS_OPEN ? 'none' : 'flex';
      if (ds) ds.style.display = DREAM_SLOTS_OPEN ? 'flex' : 'none';
      if (DREAM_SLOTS_OPEN) renderDreamSlots(s);
    }
  }

  // Live Activity mini-strip on top of the bottom dock (active shift / active job / active rental)
  const liveStrip = document.getElementById('dock-live-strip');
  if (liveStrip) {
    const shD = s.shift_info || {};
    const hmD = s.hud_mission;
    const rhD = s.active_rental_hud;
    if (shD.active) {
      const strk = shD.streak_pct > 0 ? ` · +${shD.streak_pct}%` : '';
      const sub = hmD ? `${hmD.nav_dist ? hmD.nav_dist + ' → ' : ''}${hmD.route}${strk}` : (shD.pending_offer ? `NEW OFFER · ${shD.pending_offer.route}` : `Searching${strk}`);
      liveStrip.style.display = 'flex';
      setHtmlCached('dock-live-strip', `<span class="dock-live-tag">ON DUTY · ${esc(shD.name.toUpperCase())}</span><span class="dock-live-txt">${esc(sub)}</span>`);
    } else if (hmD && s.active_job) {
      const sub = `${hmD.nav_dist ? hmD.nav_dist + ' → ' : ''}${hmD.route}`;
      liveStrip.style.display = 'flex';
      setHtmlCached('dock-live-strip', `<span class="dock-live-tag">${esc(hmD.title)}</span><span class="dock-live-txt">${esc(sub)}</span>`);
    } else if (s.btg_active) {
      liveStrip.style.display = 'flex';
      setHtmlCached('dock-live-strip', `<span class="dock-live-tag" style="background:#38BDF8;color:#090A0D;">BTG LAP</span><span class="dock-live-txt num">${esc(s.btg_elapsed_mmss || '')}</span><button class="danger xs" style="margin-left:auto;padding:2px 8px;" onclick="event.stopPropagation(); pywebview.api.abort_btg_lap().then(refreshState)">Abort</button>`);
    } else if (rhD && rhD.rate > 0) {
      liveStrip.style.display = 'flex';
      setHtmlCached('dock-live-strip', `<span class="dock-live-tag" style="background:var(--gold);color:#090A0D;">RENTAL</span><span class="dock-live-txt num">${rhD.elapsed_mmss} · ${rhD.accrued.toLocaleString()} €</span>`);
    } else {
      liveStrip.style.display = 'none';
    }
  }
  const dMoney = document.getElementById('dock-money');
  if (dMoney) dMoney.textContent = `${Math.round(s.balance).toLocaleString()} €`;
  const dLvl = document.getElementById('dock-lvl');
  if (dLvl) dLvl.textContent = `LVL ${s.level}`;
  const dRep = document.getElementById('dock-rep');
  if (dRep) dRep.textContent = s.rating.toFixed(1);
  const vi = s.veh_info || { name: 'No Active Vehicle', cargo: 'None', seats: 0, dmg_pct: 0, mode: 'none', status_tag: 'NO VEHICLE', is_rental: false, rent_per_min: 0, has_car: false };
  const cMode = document.getElementById('v-car-mode');
  if (cMode) {
    const vm = vi.mode || (vi.is_rental ? 'rental' : (vi.has_car ? 'owned' : 'none'));
    const tag = vi.status_tag || (vm === 'rental' ? `RENTAL · ${vi.rent_per_min || 0} €/MIN` : (vi.has_car ? 'OWNED' : 'NO VEHICLE'));
    if (!vi.has_car) {
      cMode.innerHTML = 'NOW DRIVING <span class="car-status-tag none">NO VEHICLE</span>';
      cMode.className = "car-footer-lbl";
    } else {
      cMode.innerHTML = `NOW DRIVING <span class="car-status-tag ${vm}">${esc(tag)}</span>`;
      cMode.className = `car-footer-lbl ${vm}`;
    }
  }
  const cName = document.getElementById('v-car-name');
  if (cName) {
    cName.textContent = vi.name;
    const vm = vi.mode || (vi.is_rental ? 'rental' : 'owned');
    cName.style.color = (vm === 'rental' || vm === 'race_rental') ? 'var(--gold)'
      : (vm === 'delivery' || vm === 'client') ? 'var(--cyan)'
      : (vm === 'works') ? '#4ADE80'
      : (vi.has_car ? '#fff' : 'var(--dim)');
  }
  const cCargo = document.getElementById('v-car-cargo');
  if (cCargo) cCargo.textContent = `${tr('Cargo')}: ${tr(vi.cargo)}`;
  const cSeats = document.getElementById('v-car-seats');
  if (cSeats) cSeats.textContent = `${vi.seats} ${tr(vi.seats === 1 ? 'seat' : 'seats')}`;
  const cDmg = document.getElementById('v-car-dmg');
  if (cDmg) {
    const dVal = Math.round(vi.dmg_pct || 0);
    cDmg.textContent = `${tr('Damage')}: ${dVal}%`;
    cDmg.className = 'car-footer-dmg' + (dVal >= 25 ? ' crit' : (dVal > 0 ? ' warn' : ''));
  }
  const pBtn = document.getElementById('btn-pills-toggle');
  if (pBtn) {
    pBtn.textContent = tr(s.pills_visible ? "HUD" : "HUD Off");
    pBtn.className = s.pills_visible ? "xs top-hud-btn" : "amber xs top-hud-btn";
  }

  if (PROFILE_OPEN) renderProfileDrawer(s);
  renderActiveApp(s);
}

function refreshState() {
  if (window.pywebview && pywebview.api) {
    pywebview.api.get_state().then(renderState);
  }
}

// Movable Phone window: native Win32 drag from the top status bar (ignoring button clicks)
if (!IS_PILLS && !IS_POPUP && !IS_SIGN && !IS_ALERT && !IS_CIRCLES) {
  const sb = document.querySelector('#phone-shell .status-bar');
  if (sb) {
    sb.addEventListener('mousedown', e => {
      if (e.button !== 0 || !window.pywebview || !pywebview.api) return;
      if (e.target && e.target.closest('button')) return;
      e.preventDefault();
      pywebview.api.start_phone_drag();
    });
  }
}

// Movable Driving Pills: native Win32 drag moves ALL pills together as one rigid bar
if (IS_PILLS) {
  const pillRow = document.querySelector('#driving-hud .pill-row');
  if (pillRow) {
    pillRow.title = "Drag to move all Driving Pills together (active while Phone HUD is open)";
    pillRow.addEventListener('mousedown', e => {
      if (e.button !== 0 || !window.pywebview || !pywebview.api) return;
      e.preventDefault();
      pillRow.classList.add('dragging');
      pywebview.api.start_pills_drag().finally(() => {
        pillRow.classList.remove('dragging');
      });
    });
  }
}

setCompactMode(IS_PILLS);
window.addEventListener('pywebviewready', () => {
  setCompactMode(IS_PILLS);
  refreshState();
  setInterval(refreshState, (IS_ALERT || IS_CIRCLES) ? 180 : (IS_SIGN ? 450 : 600));
});
