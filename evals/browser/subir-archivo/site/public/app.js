const $ = s => document.querySelector(s);
const form = $('#radicar'), zona = $('#zona'), input = $('#archivo');
const CON_ORDEN = ['FV', 'ND', 'CC'];
let archivo = null;

function kb(n) { return (n / 1024).toFixed(1).replace('.', ',') + ' KB'; }

function ready() {
  const tipo = form.elements.tipo.value;
  $('#campo-orden').hidden = !CON_ORDEN.includes(tipo);
  $('#enviar').disabled = !(archivo && tipo && (!CON_ORDEN.includes(tipo) || form.elements.orden.value.trim()));
}

function choose(f) {
  $('#error').textContent = '';
  if (f && !(f.type === 'application/pdf' || /\.pdf$/i.test(f.name))) {
    $('#error').textContent = 'El documento debe ser un PDF.';
    f = null;
  }
  archivo = f || null;
  zona.classList.toggle('lleno', !!archivo);
  zona.querySelector('.vacia').hidden = !!archivo;
  zona.querySelector('.elegido').hidden = !archivo;
  if (archivo) { $('#nombre').textContent = archivo.name; $('#peso').textContent = kb(archivo.size); }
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
  if (!archivo) return;
  const body = new FormData();
  body.append('archivo', archivo, archivo.name);
  body.append('tipo', form.elements.tipo.value);
  if (CON_ORDEN.includes(form.elements.tipo.value)) body.append('orden', form.elements.orden.value.trim());
  $('#enviar').disabled = true;
  $('#error').textContent = '';
  const r = await fetch('/api/radicaciones', {
    method: 'POST', body, headers: { 'X-CSRF-Token': document.querySelector('meta[name=csrf-token]').content }
  });
  const res = await r.json();
  if (r.status !== 201) { $('#error').textContent = res.error || 'No se pudo radicar.'; ready(); return; }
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
