// The sales report: the rows of a region as the server renders them, and the CSV built here from those
// rows once the server issues an export id.
http.csrf = { meta: 'csrf-token', header: 'X-CSRF-Token' };
let region = null;

function pesos(n) { return '$ ' + String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }

async function cargar(r) {
  $('#exportar').disabled = true;
  $('#resumen').textContent = 'Cargando…';
  const res = await http.get('/ventas/filas?region=' + encodeURIComponent(r),
    { accept: 'text/html', headers: { 'X-CSRF-Token': meta('csrf-token') }, raw: true });
  $('#filas').innerHTML = res.data;
  region = r;
  const filas = [...$('#filas').rows];
  const total = filas.reduce((s, tr) => s + neto(tr.dataset), 0);
  $('#resumen').textContent = `${filas.length} ventas · ${pesos(total)}`;
  $('#exportar').disabled = !filas.length;
}

function neto(d) { return Number(d.unidades) * Number(d.precio) * (100 - Number(d.descuento)) / 100; }

function celda(v) {
  v = String(v);
  return /[;"\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
}

$('#region').addEventListener('change', ev => cargar(ev.target.value));

$('#exportar').addEventListener('click', async () => {
  const b = $('#exportar');
  b.disabled = true;
  $('#aviso').textContent = 'Preparando la exportación…';
  const r = await http.post('/api/exportaciones', { json: { region }, raw: true });
  const res = r.data;
  if (r.status !== 201) { $('#aviso').textContent = res.error || 'No se pudo exportar.'; b.disabled = false; return; }
  const nombre = $('#region').selectedOptions[0].text;
  const lineas = [`# exportación ${res.id} · región ${region === 'todas' ? 'todas' : nombre}`,
    'fecha;factura;cliente;ciudad;producto;unidades;precio_unitario;descuento_pct;total_neto'];
  for (const tr of $('#filas').rows) {
    const d = tr.dataset;
    lineas.push([d.fecha, d.factura, d.cliente, d.ciudad, d.producto, d.unidades, d.precio, d.descuento, neto(d)].map(celda).join(';'));
  }
  const blob = new Blob(['\uFEFF' + lineas.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `ventas-${region}-${res.id}.csv`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  $('#aviso').textContent = `Exportación ${res.id} lista.`;
  b.disabled = false;
});

cargar($('#region').value);
