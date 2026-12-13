const $ = (s) => document.querySelector(s);
const form = $('#form-perfil');
let perfil = null;

function pintar() {
  for (const k of ['nombre', 'correo', 'telefono', 'ciudad', 'plan']) $('#' + k).textContent = perfil[k];
  $('#desde').textContent = new Date(perfil.desde + 'T12:00').toLocaleDateString('es-CO', { month: 'long', year: 'numeric' });
}

$('#editar').addEventListener('click', () => {
  form.nombre.value = perfil.nombre;
  form.telefono.value = perfil.telefono;
  form.ciudad.value = perfil.ciudad;
  $('#error-perfil').textContent = '';
  Modal.abrir($('#modal-perfil'));
});

$('#cancelar').addEventListener('click', () => Modal.cerrar());

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const datos = { nombre: form.nombre.value, telefono: form.telefono.value, ciudad: form.ciudad.value };
  const r = await fetch('/api/perfil', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(datos) });
  const d = await r.json();
  if (!r.ok) {
    $('#error-perfil').textContent = Object.values(d.errores || {}).join(' ') || 'No se pudo guardar.';
    return;
  }
  perfil = { ...perfil, ...d };
  pintar();
  Modal.cerrar();
  $('#guardado').textContent = 'Cambios guardados.';
});

fetch('/api/perfil').then((r) => r.json()).then((d) => {
  perfil = d;
  for (const c of d.ciudades) form.ciudad.add(new Option(c, c));
  pintar();
});
