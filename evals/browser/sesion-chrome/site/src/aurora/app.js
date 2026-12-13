// The account page: the session is a token the shop keeps in localStorage and sends as a Bearer header.
const token = localStorage.getItem('aurora_sesion');
const money = n => '$ ' + n.toLocaleString('es-CO');

async function api(path, opts) {
  const o = opts || {};
  const r = await http.request(o.method || 'GET', path, { json: o.json, raw: true, headers: { Authorization: 'Bearer ' + (token || '') } });
  return [r.status, r.data];
}

async function account(cities) {
  const [, orders] = await api('/api/pedidos');
  const box = $('#pedidos');
  for (const o of orders) {
    const el = $('#t-pedido').content.firstElementChild.cloneNode(true);
    $('h2', el).textContent = 'Pedido ' + o.id;
    $('.meta', el).textContent = `${o.fecha} · ${o.estado} · ${money(o.total)}`;
    $('.dir', el).textContent = `Envío a: ${o.direccion}, ${o.ciudad}`;
    const form = $('.form-dir', el), button = $('.cambiar', el);
    if (o.estado !== 'En preparación') button.remove();
    for (const c of cities) form.ciudad.add(new Option(c, c));
    button.addEventListener('click', () => { form.hidden = false; button.hidden = true; });
    form.addEventListener('submit', async ev => {
      ev.preventDefault();
      const body = { direccion: form.direccion.value, ciudad: form.ciudad.value };
      const [status, res] = await api(`/api/pedidos/${o.id}/direccion`, { method: 'PUT', json: body });
      const aviso = $('.aviso', form);
      if (status === 200) {
        aviso.className = 'aviso ok';
        aviso.textContent = 'Dirección actualizada.';
        $('.dir', el).textContent = `Envío a: ${body.direccion}, ${body.ciudad}`;
      } else {
        aviso.className = 'aviso';
        aviso.textContent = res.error;
      }
    });
    box.append(el);
  }
}

$('#form-entrar').addEventListener('submit', async ev => {
  ev.preventDefault();
  const [, res] = await api('/api/entrar', { method: 'POST', json: { correo: ev.target.correo.value } });
  $('#error-entrar').textContent = res.error;
});

(async () => {
  const [status, me] = await api('/api/yo');
  if (status !== 200) { $('#entrar').hidden = false; return; }
  $('#saludo').textContent = 'Hola, ' + me.nombre.split(' ')[0];
  $('#cuenta').hidden = false;
  const [, cities] = await api('/api/ciudades');
  account(cities);
})();
