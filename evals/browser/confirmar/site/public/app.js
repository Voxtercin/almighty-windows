const $ = (s, r = document) => r.querySelector(s);
const csrf = $('meta[name=csrf-token]').content;
const modal = $('#modal');

$('table').addEventListener('click', async ev => {
  const b = ev.target.closest('button.cancelar');
  if (!b) return;
  const { codigo, nombre } = b.dataset;
  if (!confirm(`¿Seguro que quieres cancelar la suscripción de ${nombre} (${codigo})? Esta acción no se puede deshacer.`)) return;
  const r = await fetch(`/clientes/${codigo}/cancelacion`, { method: 'POST', headers: { 'X-CSRF-Token': csrf } });
  const html = await r.text();
  if (!r.ok) { $('#aviso').innerHTML = html; return; }
  modal.innerHTML = html;
  modal.showModal();
});

modal.addEventListener('click', ev => {
  if (ev.target.closest('.cerrar')) modal.close();
});

modal.addEventListener('submit', async ev => {
  ev.preventDefault();
  const form = ev.target;
  const codigo = form.dataset.codigo;
  const err = $('#error-modal', form);
  if (!form.elements.motivo.value) { err.textContent = 'Elige el motivo de la cancelación.'; return; }
  if (form.elements.confirmacion.value.trim().toUpperCase() !== codigo) {
    err.textContent = 'El código que escribiste no corresponde a este cliente.';
    return;
  }
  const body = new URLSearchParams(new FormData(form));
  body.set('csrf', csrf);
  const r = await fetch(`/clientes/${codigo}/cancelar`, { method: 'POST', body });
  const html = await r.text();
  if (!r.ok) { err.innerHTML = html; return; }
  $(`tr[data-codigo="${codigo}"]`).outerHTML = html;
  modal.close();
  $('#aviso').textContent = `Suscripción de ${codigo} cancelada.`;
});
