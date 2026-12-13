// The shared front-end kit every site's bundle starts with: DOM helpers and an HTTP client that sends
// JSON or forms, keeps the session cookie, echoes the anti-forgery token and throws on errors.

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

function on(el, type, sel, fn) {
  el.addEventListener(type, ev => {
    const hit = ev.target.closest(sel);
    if (hit && el.contains(hit)) fn(ev, hit);
  });
}

function cookie(name) {
  const m = document.cookie.match(new RegExp('(?:^|; )' + name.replace(/[.$?*|{}()[\]\\/+^]/g, '\\$&') + '=([^;]*)'));
  return m ? decodeURIComponent(m[1]) : null;
}

function meta(name) {
  const el = document.querySelector('meta[name="' + name + '"]');
  return el ? el.content : null;
}

const sleep = ms => new Promise(res => setTimeout(res, ms));

class HttpError extends Error {
  constructor(status, body) {
    super((body && (body.error || body.message)) || 'HTTP ' + status);
    this.status = status;
    this.body = body;
  }
}

const http = {
  // How this site proves a request came from its own pages: a token from a cookie or a meta tag,
  // sent back in a header. Set once by the site.
  csrf: null,
  base: '',
  async request(method, url, opts) {
    const o = opts || {};
    const headers = Object.assign({ Accept: o.accept || 'application/json' }, o.headers || {});
    let body = o.body;
    if (o.json !== undefined) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(o.json);
    } else if (o.form) {
      body = new URLSearchParams(o.form);
    }
    if (http.csrf && method !== 'GET') {
      const token = http.csrf.cookie ? cookie(http.csrf.cookie) : meta(http.csrf.meta);
      if (token) headers[http.csrf.header] = token;
    }
    const r = await fetch(http.base + url, { method: method, headers: headers, body: body, credentials: 'same-origin' });
    const type = r.headers.get('Content-Type') || '';
    const data = type.includes('json') ? await r.json() : await r.text();
    if (!r.ok && !o.raw) throw new HttpError(r.status, data);
    return o.raw ? { status: r.status, ok: r.ok, data: data, headers: r.headers } : data;
  },
  get(url, opts) { return http.request('GET', url, opts); },
  post(url, opts) { return http.request('POST', url, opts); },
  put(url, opts) { return http.request('PUT', url, opts); }
};
