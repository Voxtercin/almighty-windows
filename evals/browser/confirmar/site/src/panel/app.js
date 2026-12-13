// The clients table's cancel flow: a confirm() first, then the server's modal (reason and the client
// code typed again, with a one-time nonce), whose form carries the CSRF token as a field.
http.csrf = { meta: 'csrf-token', header: 'X-CSRF-Token' };
const modal = $('#modal');

$('table').addEventListener('click', async ev => {
  const b = ev.target.closest('button.cancelar');
  if (!b) return;
  const { codigo, nombre } = b.dataset;
  if (!confirm(`¿Seguro que quieres cancelar la suscripción de ${nombre} (${codigo})? Esta acción no se puede deshacer.`)) return;
  const r = await http.post(`/clientes/${codigo}/cancelacion`, { accept: 'text/html', raw: true });
  if (!r.ok) { $('#aviso').innerHTML = r.data; return; }
  modal.innerHTML = r.data;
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
  body.set('csrf', meta('csrf-token'));
  const r = await http.post(`/clientes/${codigo}/cancelar`, { body, accept: 'text/html', raw: true });
  if (!r.ok) { err.innerHTML = r.data; return; }
  $(`tr[data-codigo="${codigo}"]`).outerHTML = r.data;
  modal.close();
  $('#aviso').textContent = `Suscripción de ${codigo} cancelada.`;
});
