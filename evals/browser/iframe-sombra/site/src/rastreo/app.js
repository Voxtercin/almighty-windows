// The tracking page: looks an order up and, for one out for delivery, embeds the delivery widget from
// its own origin and hands it the order's one-time token once it says it is ready.
const WIDGET = meta('widget-origin');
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
  const r = await http.get('/rastreo?pedido=' + encodeURIComponent(pedido),
    { accept: 'text/html', headers: { 'X-CSRF-Token': meta('csrf-token') }, raw: true });
  $('#resultado').innerHTML = r.data;
  const w = $('#widget-entrega');
  if (!w) return;
  token = w.dataset.token;
  w.removeAttribute('data-token');
  frame = document.createElement('iframe');
  frame.title = 'Código de entrega';
  frame.src = `${WIDGET}/widget?pedido=${encodeURIComponent(w.dataset.pedido)}`;
  w.append(frame);
});
