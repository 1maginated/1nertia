'use strict';
// 1nertia docked in Resolve: the button, and a layout for Resolve's panel sizes.
// The window itself is moved by ui/docking.py.

let _dockSide = '';                    // 'right' (Metadata), 'left' (Media Pool), '' = floating
let _compactBeforeDock = false, _dockedBefore = false;

const DOCK_ICON = '<svg viewBox="0 0 24 24" fill="currentColor" fill-rule="evenodd">' +
  '<path d="M2 4h20v16H2V4Zm2 2v12h10V6H4Z"/></svg>';

function initDocked() {
  if (!backend.can_dock) return;
  backend.docking_changed.connect(onDockingChanged);
  backend.can_dock(can => {
    if (!can) return;                  // Windows only
    _addDockControls();
    backend.dock_again();
  });
}

function _addDockControls() {
  const btn = document.createElement('button');
  btn.className = 'icon-btn'; btn.id = 'btn-dock'; btn.innerHTML = DOCK_ICON;
  btn.dataset.tip = 'Dock in Resolve';
  btn.onclick = () => _dockSide ? backend.undock() : backend.dock_in_resolve('right');
  $('btn-compact').after(btn);

  const line = document.createElement('div');
  line.style.cssText = 'height:1px;background:var(--border);margin:3px 0';
  $('panel-menu').append(line);
  for (const [side, place] of [['right', 'Metadata'], ['left', 'Media Pool']]) {
    const item = document.createElement('div');
    item.className = 'ctx-item'; item.textContent = `Dock over ${place}`;
    item.onclick = () => { closePanelMenu(); backend.dock_in_resolve(side); };
    $('panel-menu').append(item);
  }
  fitToolbar();
}

function onDockingChanged(side, message) {
  const btn = $('btn-dock');
  btn.classList.toggle('waiting', side === 'pending');
  if (side === 'pending') return;
  if (side && !_dockSide && compact) { _compactBeforeDock = true; toggleCompact(); }
  _dockSide = side;
  if (side && !_dockedBefore) { _dockedBefore = true; setRPTab('presets'); }
  btn.classList.toggle('active', !!side);
  btn.dataset.tip = side ? 'Back to a floating window' : 'Dock in Resolve';
  fitDocked();
  if (!side && _compactBeforeDock) { _compactBeforeDock = false; if (!compact) toggleCompact(); }
  if (message) setStatus(message, 'var(--gold)', true);
}

function fitDocked() {
  const html = document.documentElement, W = innerWidth, H = innerHeight;
  const on = !!_dockSide, tabbed = on && (W < 720 || H < 420), low = tabbed && H < 340;
  const beside = tabbed && W > H * 1.05 && W >= 340;
  const room = H - (low ? 62 : 74);                 // without the two bars
  const tiny = tabbed && !beside && (W < 200 || room < 330);
  const set = (name, yes) => html.classList.toggle(name, yes);
  set('docked', on); set('tabbed', tabbed); set('low', low); set('beside', beside);
  set('stack', tabbed && !beside); set('tiny', tiny); set('narrow', tabbed && W < 560);
  set('slim', tabbed && W < 400); set('short', tabbed && H < 620);
  set('linked', on && $('conn-dot').classList.contains('on'));
  if (tabbed) {
    set('on-presets', html.dataset.tab === 'presets');
    // A square for the curve, with the timing strip under it if there is space
    html.style.setProperty('--curve-h', Math.round(Math.min(W + 64, room * .56)) + 'px');
    html.style.setProperty('--curve-w', Math.round(Math.min(room, W * .5)) + 'px');
  } else set('on-presets', false);
  fitToolbar();
  resizeCanvas();
}

// The third tab, for the presets that have no column of their own in the tabbed layout
(() => {
  const tab = document.createElement('button');
  tab.className = 'rp-tab'; tab.id = 'tab-presets'; tab.textContent = 'PRESETS';
  tab.onclick = () => setRPTab('presets');
  $('rp-tabs').prepend(tab);
  const other = setRPTab;
  setRPTab = name => {
    const html = document.documentElement;
    html.dataset.tab = name;
    html.classList.toggle('on-presets', html.classList.contains('tabbed') && name === 'presets');
    tab.classList.toggle('active', name === 'presets');
    if (name !== 'presets') other(name);
  };
})();

addEventListener('resize', () => { if (_dockSide) fitDocked(); });
new MutationObserver(() => { if (_dockSide) fitDocked(); }).observe($('conn-dot'), {attributeFilter: ['class']});

// Resolve's shortcuts work again as soon as the mouse is back over Resolve,
// unless a name or a number is being typed here, or a dialog is open
document.documentElement.addEventListener('mouseleave', e => {
  if (!_dockSide || e.buttons) return;
  const at = document.activeElement;
  if (at && (at.tagName === 'TEXTAREA' || at.tagName === 'INPUT' && !/range|checkbox|color/.test(at.type))) return;
  if (document.querySelector('.dlg-ov.open, #s-ov.open, #dbg-ov.open, #clr-picker.open, #wlc-ov:not(.hidden)')) return;
  backend.mouse_left();
});
