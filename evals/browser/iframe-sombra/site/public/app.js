const $ = s => document.querySelector(s);
const csrf = $('meta[name=csrf-token]').content;
const WIDGET = $('meta[name=widget-origin]').content;
let token = null, frame = null;

window.addEventListener('message', ev => {
  if (ev.origin !== WIDGET || ev.data?.tipo !== 'listo' || !frame || ev.source !== frame.contentWindow) return;
  frame.contentWindow.postMessage({ tipo: 'token', token }, WIDGET);
});

$('#buscar').addEventListener('submit', async ev => {
  ev.preventDefault();
  const pedido = ev.target.elements.pedido.value.trim();
  if (!pedido) return;
  $('#resultado').textContent = 'Buscando…';
  const r = await fetch('/rastreo?pedido=' + encodeURIComponent(pedido), { headers: { 'X-CSRF-Token': csrf } });
  $('#resultado').innerHTML = await r.text();
  const w = $('#widget-entrega');
  if (!w) return;
  token = w.dataset.token;
  w.removeAttribute('data-token');
  frame = document.createElement('iframe');
  frame.title = 'Código de entrega';
  frame.src = `${WIDGET}/widget?pedido=${encodeURIComponent(w.dataset.pedido)}`;
  w.append(frame);
});
