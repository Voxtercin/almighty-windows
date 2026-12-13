// The Oficina virtual: a hash-routed client over the portal's JSON API. It checks the session, asks for a
// login when there is none, and shows the invoice list (#/facturas) and one invoice (#/facturas/<id>).
http.csrf = { cookie: 'XSRF-TOKEN', header: 'X-XSRF-TOKEN' };
const view = $('#app');
const menu = $('#menu');
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre',
  'noviembre', 'diciembre'];
const SITE = 'Oficina virtual · Energía de la Sabana';
let account = null;

function esc(s) {
  return String(s).replace(/[&<>"']/g, ch => '&#' + ch.charCodeAt(0) + ';');
}

function pesos(v) {
  return '$ ' + String(v).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

function fecha(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return d + ' de ' + MESES[m - 1] + ' de ' + y;
}

function periodo(ym) {
  const [y, m] = ym.split('-').map(Number);
  const mes = MESES[m - 1];
  return mes.charAt(0).toUpperCase() + mes.slice(1) + ' ' + y;
}

function render(title, markup) {
  document.title = title + ' · ' + SITE;
  view.innerHTML = markup;
  window.scrollTo(0, 0);
}

function go(path) {
  if (window.location.hash === '#' + path) route();
  else window.location.hash = '#' + path;
}

function showLogin(back) {
  menu.hidden = true;
  render('Ingresar', '<section class="caja"><h1>Ingresa a tu Oficina virtual</h1>' +
    '<p class="error" role="alert" hidden></p><form id="ingreso" novalidate>' +
    '<label>Número de documento <input name="usuario" inputmode="numeric" autocomplete="username"></label>' +
    '<label>Contraseña <input name="clave" type="password" autocomplete="current-password"></label>' +
    '<button type="submit">Ingresar</button></form>' +
    '<p class="nota">¿Olvidaste tu contraseña? Llámanos a la línea de atención.</p></section>');
  const form = $('#ingreso');
  const msg = $('.caja .error');
  form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const usuario = form.elements.usuario.value.trim();
    const clave = form.elements.clave.value;
    if (!usuario || !clave) {
      msg.textContent = 'Escribe tu número de documento y tu contraseña.';
      msg.hidden = false;
      return;
    }
    const btn = form.querySelector('button');
    btn.disabled = true;
    const r = await http.post('/api/sesion', { json: { usuario: usuario, clave: clave }, raw: true });
    btn.disabled = false;
    if (!r.ok) {
      msg.textContent = (r.data && r.data.error) || 'No pudimos validar tus datos. Intenta de nuevo.';
      msg.hidden = false;
      return;
    }
    account = r.data;
    go(back);
  });
}

async function showInvoices() {
  const data = await http.get('/api/facturas');
  const rows = data.facturas.map(f => '<tr><td>' + periodo(f.periodo) + '</td><td>' + esc(f.numero) + '</td><td>' +
    fecha(f.emitida) + '</td><td class="valor">' + pesos(f.total) + '</td><td><span class="estado ' +
    f.estado.toLowerCase() + '">' + esc(f.estado) + '</span></td><td><a href="#/facturas/' + encodeURIComponent(f.id) +
    '">Ver detalle</a></td></tr>');
  render('Mis facturas', '<h1>Hola, ' + esc(data.cliente.split(' ')[0]) + '</h1><p>Cuenta contrato ' + esc(data.cuenta) +
    ' · ' + esc(data.direccion) + '</p><div class="resumen">Saldo total de la cuenta: <strong>' + pesos(data.saldo_total) +
    '</strong></div><h2>Mis facturas</h2><table><thead><tr><th>Periodo</th><th>Factura</th><th>Emitida</th>' +
    '<th>Valor total</th><th>Estado</th><th></th></tr></thead><tbody>' + rows.join('') + '</tbody></table>');
}

async function showInvoice(id) {
  const f = await http.get('/api/facturas/' + encodeURIComponent(id));
  const abono = f.pagado ? '<tr><th>Pagos y abonos aplicados</th><td class="valor">- ' + pesos(f.pagado) + '</td></tr>' : '';
  render('Factura ' + f.numero, '<p><a href="#/facturas">&larr; Volver a mis facturas</a></p><h1>Factura ' + esc(f.numero) +
    '</h1><p>Periodo facturado: ' + periodo(f.periodo) + ' · Emitida el ' + fecha(f.emitida) + ' · Consumo ' + f.consumo_kwh +
    ' kWh</p><table class="detalle"><tbody><tr><th>Valor total de la factura</th><td class="valor">' + pesos(f.total) +
    '</td></tr>' + abono + '<tr class="saldo"><th>Saldo pendiente</th><td class="valor">' + pesos(f.saldo) + '</td></tr>' +
    '<tr><th>Pago oportuno hasta</th><td>' + fecha(f.vence) + '</td></tr>' +
    '<tr><th>Fecha de suspensión</th><td>' + fecha(f.suspension) + '</td></tr></tbody></table>');
}

async function route() {
  const path = window.location.hash.slice(1) || '/facturas';
  if (!account) {
    const r = await http.get('/api/sesion', { raw: true });
    account = r.ok ? r.data : null;
  }
  if (!account) {
    showLogin(path === '/ingresar' ? '/facturas' : path);
    return;
  }
  if (path === '/ingresar') {
    go('/facturas');
    return;
  }
  menu.hidden = false;
  const m = path.match(/^\/facturas\/(\w+)$/);
  try {
    if (m) await showInvoice(m[1]);
    else await showInvoices();
  } catch (err) {
    if (err instanceof HttpError && err.status === 401) {
      account = null;
      showLogin(path);
      return;
    }
    render('Error', '<p class="error" role="alert">' + esc(err.message) + '</p>');
  }
}

$('#salir').addEventListener('click', async () => {
  await http.request('DELETE', '/api/sesion', { raw: true });
  account = null;
  go('/ingresar');
});
window.addEventListener('hashchange', route);
route();
