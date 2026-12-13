// tostada: small, dependency-free toast notifications for the browser. One region per page, in a
// corner (or the middle) of the viewport; toasts stack, time out, pause while hovered or while the tab
// is hidden, and can be updated, dismissed or tied to a promise. Published as window.Tostada.
(function () {
  'use strict';

  const VERSION = '2.4.1';
  const SLOT = 48;
  const POSITIONS = ['top-left', 'top-center', 'top-right', 'bottom-left', 'bottom-center', 'bottom-right'];
  const ICONS = {
    info: '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10 9v5M10 6v.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    success: '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M6 10.5l2.5 2.5L14 7.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    warning: '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2l9 16H1z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M10 8v4M10 14.5v.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    error: '<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M7 7l6 6M13 7l-6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    loading: '<svg class="tdx-spin" viewBox="0 0 20 20" aria-hidden="true"><path d="M10 2a8 8 0 1 1-8 8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
  };
  const CSS = [
    '.tdx-region{position:fixed;display:flex;flex-direction:column-reverse;justify-content:flex-start;gap:8px;',
    'width:360px;max-width:calc(100vw - 48px);box-sizing:border-box;margin:0;padding:0;list-style:none;font:inherit}',
    '.tdx-region[data-y=top]{flex-direction:column;top:24px}',
    '.tdx-region[data-y=bottom]{bottom:24px}',
    '.tdx-region[data-x=left]{left:24px}',
    '.tdx-region[data-x=right]{right:24px}',
    '.tdx-region[data-x=center]{left:50%;transform:translateX(-50%)}',
    '.tdx-toast{display:flex;align-items:flex-start;gap:10px;box-sizing:border-box;min-height:' + SLOT + 'px;padding:12px 14px;',
    'border-radius:8px;background:#fff;color:#1f2328;box-shadow:0 4px 14px rgba(0,0,0,.12),0 1px 3px rgba(0,0,0,.08);',
    'font-size:14px;line-height:1.4;animation:tdx-in .18s ease-out;transition:opacity .2s,transform .2s}',
    '.tdx-toast.tdx-leaving{opacity:0;transform:translateY(6px)}',
    '.tdx-region[data-y=top] .tdx-toast.tdx-leaving{transform:translateY(-6px)}',
    '.tdx-icon{flex:none;width:20px;height:20px}',
    '.tdx-icon svg{width:20px;height:20px;display:block}',
    '.tdx-body{flex:1;min-width:0}',
    '.tdx-title{font-weight:600;margin-bottom:2px}',
    '.tdx-info .tdx-icon{color:#0969da}',
    '.tdx-success .tdx-icon{color:#1a7f37}',
    '.tdx-warning .tdx-icon{color:#9a6700}',
    '.tdx-error .tdx-icon{color:#cf222e}',
    '.tdx-action{flex:none;border:0;background:none;color:#0969da;font:inherit;font-weight:600;cursor:pointer;padding:0 4px}',
    '.tdx-close{flex:none;border:0;background:none;color:inherit;opacity:.55;font-size:18px;line-height:20px;cursor:pointer;padding:0 2px}',
    '.tdx-close:hover{opacity:1}',
    '.tdx-spin{animation:tdx-spin .8s linear infinite}',
    '@keyframes tdx-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}',
    '@keyframes tdx-spin{to{transform:rotate(360deg)}}',
    '@media (max-width:600px){',
    '.tdx-region[data-x]{left:0;right:0;width:auto;max-width:none;transform:none;gap:4px}',
    '.tdx-region[data-y=bottom]{bottom:0}',
    '.tdx-region[data-y=top]{top:0}',
    '.tdx-toast{border-radius:0;margin:0 8px}}',
    '@media (prefers-reduced-motion:reduce){.tdx-toast{animation:none;transition:none}}'
  ].join('');

  const defaults = {
    position: 'bottom-right',
    duration: 4000,
    visible: 3,
    zIndex: 9000,
    icons: true,
    pauseOnHover: true,
    labels: { close: 'Close', region: 'Notifications' }
  };
  let settings = Object.assign({}, defaults);
  let region = null;
  let seq = 0;
  let paused = false;
  const shown = [];
  const queue = [];

  function injectStyle() {
    if (document.getElementById('tdx-style')) {
      return;
    }
    const style = document.createElement('style');
    style.id = 'tdx-style';
    style.textContent = CSS;
    // First in <head>, so the page's own stylesheets can restyle toasts without !important.
    document.head.insertBefore(style, document.head.firstChild);
  }

  function place(el) {
    const where = POSITIONS.indexOf(settings.position) >= 0 ? settings.position : defaults.position;
    const parts = where.split('-');
    el.dataset.y = parts[0];
    el.dataset.x = parts[1];
    el.style.zIndex = String(settings.zIndex);
    // Keep room for a full stack, so a toast that arrives does not make the region grow under the
    // pointer while someone is reading or about to click the one below it.
    el.style.minHeight = settings.visible * SLOT + (settings.visible - 1) * 8 + 'px';
  }

  function mount() {
    if (region && region.isConnected) {
      return region;
    }
    injectStyle();
    region = document.createElement('div');
    region.className = 'tdx-region';
    region.setAttribute('role', 'region');
    region.setAttribute('aria-live', 'polite');
    region.setAttribute('aria-label', settings.labels.region);
    region.tabIndex = -1;
    place(region);
    region.addEventListener('mouseenter', function () {
      if (settings.pauseOnHover) {
        pauseAll();
      }
    });
    region.addEventListener('mouseleave', function () {
      if (settings.pauseOnHover) {
        resumeAll();
      }
    });
    document.body.appendChild(region);
    return region;
  }

  function configure(opts) {
    const labels = Object.assign({}, settings.labels, (opts && opts.labels) || {});
    settings = Object.assign({}, settings, opts || {}, { labels });
    if (region) {
      place(region);
      region.setAttribute('aria-label', settings.labels.region);
    }
    return settings;
  }

  function find(id) {
    for (let i = 0; i < shown.length; i += 1) {
      if (shown[i].id === id) {
        return shown[i];
      }
    }
    return null;
  }

  function fill(t) {
    const el = t.el;
    el.className = 'tdx-toast tdx-' + t.type + (t.className ? ' ' + t.className : '');
    el.setAttribute('role', t.type === 'error' ? 'alert' : 'status');
    el.replaceChildren();
    if (settings.icons && t.icon !== false && ICONS[t.type]) {
      const icon = document.createElement('div');
      icon.className = 'tdx-icon';
      icon.innerHTML = typeof t.icon === 'string' ? t.icon : ICONS[t.type];
      el.appendChild(icon);
    }
    const body = document.createElement('div');
    body.className = 'tdx-body';
    if (t.title) {
      const title = document.createElement('div');
      title.className = 'tdx-title';
      title.textContent = t.title;
      body.appendChild(title);
    }
    if (t.content instanceof Node) {
      body.appendChild(t.content);
    } else if (t.html) {
      const span = document.createElement('div');
      span.innerHTML = String(t.content);
      body.appendChild(span);
    } else {
      body.appendChild(document.createTextNode(String(t.content)));
    }
    el.appendChild(body);
    if (t.action && t.action.label) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'tdx-action';
      btn.textContent = t.action.label;
      btn.addEventListener('click', function () {
        if (typeof t.action.onClick === 'function') {
          t.action.onClick(t.id);
        }
        dismiss(t.id);
      });
      el.appendChild(btn);
    }
    if (t.dismissible) {
      const x = document.createElement('button');
      x.type = 'button';
      x.className = 'tdx-close';
      x.setAttribute('aria-label', settings.labels.close);
      x.textContent = '×';
      x.addEventListener('click', function () {
        dismiss(t.id);
      });
      el.appendChild(x);
    }
  }

  function arm(t) {
    clearTimeout(t.timer);
    t.timer = null;
    if (t.persistent || t.duration === Infinity || t.duration <= 0) {
      return;
    }
    t.started = Date.now();
    if (!paused) {
      t.timer = setTimeout(function () {
        dismiss(t.id);
      }, t.left);
    }
  }

  function pauseAll() {
    if (paused) {
      return;
    }
    paused = true;
    const now = Date.now();
    for (const t of shown) {
      if (t.timer) {
        clearTimeout(t.timer);
        t.timer = null;
        t.left = Math.max(0, t.left - (now - t.started));
      }
    }
  }

  function resumeAll() {
    if (!paused) {
      return;
    }
    paused = false;
    for (const t of shown) {
      arm(t);
    }
  }

  function open(t) {
    t.el = document.createElement('div');
    t.el.dataset.toast = String(t.id);
    fill(t);
    mount().appendChild(t.el);
    shown.push(t);
    arm(t);
    if (typeof t.onShow === 'function') {
      t.onShow(t.id);
    }
  }

  function room() {
    let used = 0;
    for (const t of shown) {
      if (!t.leaving) {
        used += 1;
      }
    }
    return used < settings.visible;
  }

  function drain() {
    while (queue.length && room()) {
      open(queue.shift());
    }
  }

  function show(content, opts) {
    const o = opts || {};
    if (o.id != null && find(o.id)) {
      return update(o.id, content, o);
    }
    seq += 1;
    const t = {
      id: o.id != null ? o.id : seq,
      content,
      type: o.type || 'info',
      title: o.title || '',
      html: !!o.html,
      icon: o.icon,
      className: o.className || '',
      persistent: !!o.persistent,
      dismissible: o.dismissible != null ? !!o.dismissible : !o.persistent,
      action: o.action || null,
      duration: o.duration != null ? o.duration : settings.duration,
      onShow: o.onShow,
      onDismiss: o.onDismiss,
      timer: null,
      leaving: false,
      started: 0
    };
    t.left = t.duration;
    if (document.body) {
      queue.push(t);
      drain();
    } else {
      document.addEventListener('DOMContentLoaded', function () {
        queue.push(t);
        drain();
      }, { once: true });
    }
    return t.id;
  }

  function update(id, content, opts) {
    const t = find(id);
    if (!t) {
      return null;
    }
    const o = opts || {};
    if (content != null) {
      t.content = content;
    }
    for (const k of ['type', 'title', 'html', 'icon', 'className', 'action', 'persistent']) {
      if (o[k] !== undefined) {
        t[k] = o[k];
      }
    }
    if (o.duration !== undefined) {
      t.duration = o.duration;
    }
    t.left = t.duration;
    fill(t);
    arm(t);
    return id;
  }

  function remove(t) {
    const i = shown.indexOf(t);
    if (i >= 0) {
      shown.splice(i, 1);
    }
    if (t.el && t.el.parentNode) {
      t.el.parentNode.removeChild(t.el);
    }
    if (typeof t.onDismiss === 'function') {
      t.onDismiss(t.id);
    }
    drain();
  }

  function dismiss(id) {
    const t = find(id);
    if (!t || t.leaving) {
      const q = queue.findIndex(function (x) {
        return x.id === id;
      });
      if (q >= 0) {
        queue.splice(q, 1);
      }
      return;
    }
    t.leaving = true;
    clearTimeout(t.timer);
    t.el.classList.add('tdx-leaving');
    let gone = false;
    const finish = function () {
      if (!gone) {
        gone = true;
        remove(t);
      }
    };
    t.el.addEventListener('transitionend', finish, { once: true });
    setTimeout(finish, 240);
  }

  function dismissAll(keepPersistent) {
    queue.length = 0;
    for (const t of shown.slice()) {
      if (!(keepPersistent && t.persistent)) {
        dismiss(t.id);
      }
    }
  }

  function promise(p, msgs, opts) {
    const id = show(msgs.loading || '…', Object.assign({}, opts, { type: 'loading', persistent: true, dismissible: false }));
    return Promise.resolve(p).then(function (value) {
      const text = typeof msgs.success === 'function' ? msgs.success(value) : msgs.success;
      update(id, text, { type: 'success', persistent: false, duration: settings.duration });
      return value;
    }, function (err) {
      const text = typeof msgs.error === 'function' ? msgs.error(err) : msgs.error;
      update(id, text, { type: 'error', persistent: false, duration: settings.duration });
      throw err;
    });
  }

  function typed(kind) {
    return function (content, opts) {
      return show(content, Object.assign({}, opts, { type: kind }));
    };
  }

  document.addEventListener('visibilitychange', function () {
    if (document.hidden) {
      pauseAll();
    } else {
      resumeAll();
    }
  });

  window.Tostada = {
    version: VERSION,
    configure,
    show,
    info: typed('info'),
    success: typed('success'),
    warning: typed('warning'),
    error: typed('error'),
    update,
    dismiss,
    dismissAll,
    promise
  };
})();
