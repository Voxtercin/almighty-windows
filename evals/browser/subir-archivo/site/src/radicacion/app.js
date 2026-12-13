// The filing form: the document chosen in the drop zone is uploaded at once and comes back as a file
// id; the filing then names that id, the type and the purchase order.
http.csrf = { meta: 'csrf-token', header: 'X-CSRF-Token' };
const form = $('#radicar'), zona = $('#zona'), input = $('#archivo');
const CON_ORDEN = ['FV', 'ND', 'CC'];
let archivo = null, archivoId = null, turno = 0;

function kb(n) { return (n / 1024).toFixed(1).replace('.', ',') + ' KB'; }

function ready() {
  const tipo = form.elements.tipo.value;
  $('#campo-orden').hidden = !CON_ORDEN.includes(tipo);
  $('#enviar').disabled = !(archivoId && tipo && (!CON_ORDEN.includes(tipo) || form.elements.orden.value.trim()));
}

function carga(texto, lista) {
  $('#carga').textContent = texto;
  $('#carga').classList.toggle('lista', !!lista);
}

async function subir(f) {
  const mio = ++turno;
  carga('Subiendo…');
  const body = new FormData();
  body.append('archivo', f, f.name);
  let r;
  try {
    r = await http.post('/api/archivos', { body: body, raw: true });
  } catch (err) {
    r = { status: 0, data: {} };
  }
  if (mio !== turno) return;
  if (r.status !== 201) {
    choose(null);
    $('#error').textContent = (r.data && r.data.error) || 'No se pudo subir el documento.';
    return;
  }
  archivoId = r.data.id;
  carga('Cargado', true);
  ready();
}

function choose(f) {
  $('#error').textContent = '';
  if (f && !(f.type === 'application/pdf' || /\.pdf$/i.test(f.name))) {
    $('#error').textContent = 'El documento debe ser un PDF.';
    f = null;
  }
  turno++;
  archivo = f || null;
  archivoId = null;
  zona.classList.toggle('lleno', !!archivo);
  zona.querySelector('.vacia').hidden = !!archivo;
  zona.querySelector('.elegido').hidden = !archivo;
  if (archivo) {
    $('#nombre').textContent = archivo.name;
    $('#peso').textContent = kb(archivo.size);
    subir(archivo);
  }
  ready();
}

zona.addEventListener('click', ev => { if (!ev.target.closest('#quitar')) input.click(); });
zona.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); input.click(); } });
zona.addEventListener('dragover', ev => { ev.preventDefault(); zona.classList.add('encima'); });
zona.addEventListener('dragleave', () => zona.classList.remove('encima'));
zona.addEventListener('drop', ev => {
  ev.preventDefault();
  zona.classList.remove('encima');
  const fs = ev.dataTransfer.files;
  if (fs.length > 1) { $('#error').textContent = 'Radica un documento a la vez.'; return; }
  choose(fs[0]);
});
input.addEventListener('change', () => { choose(input.files[0]); input.value = ''; });
$('#quitar').addEventListener('click', () => choose(null));
form.addEventListener('input', ready);
form.addEventListener('change', ready);

form.addEventListener('submit', async ev => {
  ev.preventDefault();
  if (!archivoId) return;
  const tipo = form.elements.tipo.value;
  const datos = { archivo: archivoId, tipo: tipo };
  if (CON_ORDEN.includes(tipo)) datos.orden = form.elements.orden.value.trim();
  $('#enviar').disabled = true;
  $('#error').textContent = '';
  const r = await http.post('/api/radicaciones', { json: datos, raw: true });
  const res = r.data;
  if (r.status !== 201) {
    if (r.status === 404 || r.status === 409) choose(null);
    $('#error').textContent = res.error || 'No se pudo radicar.';
    ready();
    return;
  }
  $('#hecho-doc').textContent = res.documento;
  $('#hecho-tipo').textContent = res.tipo;
  $('#radicado').textContent = res.radicado;
  form.hidden = true;
  $('#hecho').hidden = false;
});

$('#otro').addEventListener('click', () => {
  form.reset();
  choose(null);
  form.hidden = false;
  $('#hecho').hidden = true;
});
