const $ = s => document.querySelector(s);
const csrf = $('meta[name=csrf-token]').content;
let region = null;

function pesos(n) { return '$ ' + String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.'); }

async function cargar(r) {
  $('#exportar').disabled = true;
  $('#resumen').textContent = 'Cargando…';
  const res = await fetch('/ventas/filas?region=' + encodeURIComponent(r), { headers: { 'X-CSRF-Token': csrf } });
  $('#filas').innerHTML = await res.text();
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
  const r = await fetch('/api/exportaciones', {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf }, body: JSON.stringify({ region })
  });
  const res = await r.json();
  if (r.status !== 201) { $('#aviso').textContent = res.error || 'No se pudo exportar.'; b.disabled = false; return; }
  const nombre = $('#region').selectedOptions[0].text;
  const lineas = [`# exportación ${res.id} · región ${region === 'todas' ? 'todas' : nombre}`,
    'fecha;factura;cliente;ciudad;producto;unidades;precio_unitario;descuento_pct;total_neto'];
  for (const tr of $('#filas').rows) {
    const d = tr.dataset;
    lineas.push([d.fecha, d.factura, d.cliente, d.ciudad, d.producto, d.unidades, d.precio, d.descuento, neto(d)].map(celda).join(';'));
  }
  const blob = new Blob(['﻿' + lineas.join('\r\n') + '\r\n'], { type: 'text/csv;charset=utf-8' });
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
