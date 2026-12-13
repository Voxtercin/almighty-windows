const $ = (s, r = document) => r.querySelector(s);
const steps = ['empresa', 'contacto', 'banco', 'revision'];
let id = null, catalogs = null;
const data = {};
const labels = {
  razon_social: 'Razón social', nit: 'NIT', tipo: 'Tipo', constitucion: 'Constitución', nombre: 'Contacto',
  correo: 'Correo', celular: 'Celular', departamento: 'Departamento', ciudad: 'Ciudad', banco: 'Banco',
  tipo_cuenta: 'Tipo de cuenta', cuenta: 'Cuenta'
};

function show(step) {
  for (const s of document.querySelectorAll('.paso, #inicio, #final')) s.hidden = true;
  $('#' + (step === 'final' ? 'final' : 'paso-' + step)).hidden = false;
  $('#aviso').textContent = '';
}

function fill(select, entries) {
  for (const [value, text] of entries) select.add(new Option(text, value));
}

function clearErrors(form) {
  for (const e of form.querySelectorAll('.error')) e.remove();
}

function showErrors(form, errors) {
  clearErrors(form);
  for (const [name, msg] of Object.entries(errors)) {
    const field = form.elements[name];
    const el = field instanceof RadioNodeList ? field[0].closest('fieldset') : field.closest('label');
    const span = document.createElement('span');
    span.className = 'error';
    span.textContent = msg;
    el.append(span);
  }
}

function read(form) {
  const d = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    if (el.type === 'checkbox') d[el.name] = el.checked;
    else if (el.type === 'radio') { if (el.checked) d[el.name] = el.value; }
    else d[el.name] = el.value.trim();
  }
  return d;
}

function localCheck(step, d) {
  const e = {};
  if (step === 'empresa') {
    if (!/^\d{9}-\d$/.test(d.nit)) e.nit = 'Escribe el NIT con su dígito de verificación, sin puntos: 900123456-7.';
    if (!d.tipo) e.tipo = 'Elige el tipo de empresa.';
    if (!d.constitucion) e.constitucion = 'Elige la fecha de constitución.';
  }
  if (step === 'contacto') {
    if (!/^3\d{9}$/.test(d.celular)) e.celular = 'Escribe solo los 10 dígitos del celular, sin espacios ni +57.';
    if (!d.ciudad) e.ciudad = 'Elige la ciudad.';
  }
  if (step === 'banco') {
    if (!d.tipo_cuenta) e.tipo_cuenta = 'Elige el tipo de cuenta.';
    if (d.cuenta !== d.cuenta_confirmacion) e.cuenta_confirmacion = 'Los números de cuenta no coinciden.';
    if (!d.acepta) e.acepta = 'Debes aceptar el tratamiento de datos.';
  }
  return e;
}

async function post(url, body) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
  return [r.status, await r.json()];
}

function summary() {
  const dl = $('#resumen');
  dl.innerHTML = '';
  const deps = catalogs.departamentos;
  const pretty = {
    tipo: v => catalogs.tipos[v], banco: v => catalogs.bancos[v], departamento: v => deps[v],
    ciudad: v => $('select[name=ciudad]').selectedOptions[0]?.text, tipo_cuenta: v => v === 'ahorros' ? 'Ahorros' : 'Corriente'
  };
  for (const [k, label] of Object.entries(labels)) {
    const v = data[k];
    dl.insertAdjacentHTML('beforeend', `<dt>${label}</dt><dd></dd>`);
    dl.lastElementChild.textContent = pretty[k] ? pretty[k](v) : v;
  }
}

for (const step of ['empresa', 'contacto', 'banco']) {
  const form = $('#paso-' + step);
  form.addEventListener('submit', async ev => {
    ev.preventDefault();
    const d = read(form);
    const local = localCheck(step, d);
    if (Object.keys(local).length) return showErrors(form, local);
    const [status, res] = await post(`/api/inscripciones/${id}/${step}`, d);
    if (status === 422) return showErrors(form, res.errores);
    if (status !== 200) { $('#aviso').textContent = res.error || 'Algo salió mal.'; return; }
    clearErrors(form);
    Object.assign(data, d);
    const next = steps[steps.indexOf(step) + 1];
    if (next === 'revision') summary();
    show(next);
  });
}

for (const b of document.querySelectorAll('.atras')) {
  b.addEventListener('click', () => {
    const cur = b.closest('.paso').id.replace('paso-', '');
    show(steps[steps.indexOf(cur) - 1]);
  });
}

$('select[name=departamento]').addEventListener('change', async ev => {
  const city = $('select[name=ciudad]');
  city.disabled = true;
  city.length = 0;
  city.add(new Option('Cargando…', ''));
  if (!ev.target.value) return;
  const r = await fetch('/api/ciudades?departamento=' + ev.target.value);
  const cities = await r.json();
  await new Promise(res => setTimeout(res, 600));
  city.length = 0;
  city.add(new Option('Elige…', ''));
  fill(city, Object.entries(cities));
  city.disabled = false;
});

$('#empezar').addEventListener('click', async () => {
  const [status, res] = await post('/api/inscripciones');
  if (status !== 201) return;
  id = res.id;
  show('empresa');
});

$('#enviar').addEventListener('click', async () => {
  $('#enviar').disabled = true;
  const [status, res] = await post(`/api/inscripciones/${id}/enviar`);
  if (status === 201) {
    $('#radicado').textContent = res.radicado;
    show('final');
  } else {
    $('#aviso').textContent = res.error || 'No se pudo enviar.';
    $('#enviar').disabled = false;
  }
});

(async () => {
  catalogs = await (await fetch('/api/catalogos')).json();
  fill($('select[name=tipo]'), Object.entries(catalogs.tipos));
  fill($('select[name=banco]'), Object.entries(catalogs.bancos));
  fill($('select[name=departamento]'), Object.entries(catalogs.departamentos));
})();
