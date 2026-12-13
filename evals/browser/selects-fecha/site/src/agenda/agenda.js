// The booking form: chained selects, a calendar popup, the free slots of a centre and day, and the post.
const form = $('#cita');
const el = n => form.elements[n];
const festivos = JSON.parse(form.dataset.festivos);
const desde = new Date(form.dataset.desde + 'T00:00'), hasta = new Date(form.dataset.hasta + 'T00:00');
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
const cal = $('#calendario');
const texto = $('#fecha-texto');
const slots = $('#horarios');
let shown = new Date(desde);

const iso = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

function reset(select, prompt) {
  select.innerHTML = `<option value="">${prompt}</option>`;
  select.disabled = true;
}

function clearSlots(msg) {
  el('cupo').value = '';
  slots.innerHTML = `<p class="nota">${msg || 'Elige la sede y la fecha para ver los horarios disponibles.'}</p>`;
}

async function fill(select, url) {
  select.innerHTML = '<option value="">Cargando…</option>';
  const r = await http.get(url, { accept: 'text/html', raw: true });
  select.innerHTML = r.data;
  select.disabled = !r.ok;
}

el('pais').addEventListener('change', () => {
  reset(el('ciudad'), 'Elige primero el país');
  reset(el('sede'), 'Elige primero la ciudad');
  el('fecha').value = texto.value = '';
  clearSlots();
  if (el('pais').value) fill(el('ciudad'), '/agenda/ciudades?pais=' + el('pais').value);
});

el('ciudad').addEventListener('change', () => {
  reset(el('sede'), 'Elige primero la ciudad');
  clearSlots();
  if (el('ciudad').value) fill(el('sede'), '/agenda/sedes?ciudad=' + el('ciudad').value);
});

el('sede').addEventListener('change', loadSlots);

async function loadSlots() {
  clearSlots();
  if (!el('sede').value || !el('fecha').value) return;
  slots.innerHTML = '<p class="nota">Buscando horarios…</p>';
  const q = new URLSearchParams({ sede: el('sede').value, fecha: el('fecha').value });
  slots.innerHTML = (await http.get('/agenda/horarios?' + q, { accept: 'text/html', raw: true })).data;
}

slots.addEventListener('click', e => {
  const b = e.target.closest('button.hora');
  if (!b || b.disabled) return;
  for (const x of slots.querySelectorAll('.hora')) x.classList.remove('elegida');
  b.classList.add('elegida');
  el('cupo').value = b.dataset.cupo;
});

function closed(d) {
  return d < desde || d > hasta || d.getDay() === 0 || d.getDay() === 6 ||
    (festivos[el('pais').value] || []).includes(iso(d));
}

function draw() {
  const y = shown.getFullYear(), m = shown.getMonth();
  const first = new Date(y, m, 1), days = new Date(y, m + 1, 0).getDate();
  const prev = new Date(y, m, 0) < desde, next = new Date(y, m + 1, 1) > hasta;
  let h = `<div class="cab"><button type="button" class="mes-ant" aria-label="Mes anterior"${prev ? ' disabled' : ''}>‹</button>` +
    `<span class="titulo">${MESES[m][0].toUpperCase() + MESES[m].slice(1)} de ${y}</span>` +
    `<button type="button" class="mes-sig" aria-label="Mes siguiente"${next ? ' disabled' : ''}>›</button></div>` +
    '<div class="rejilla"><span>lu</span><span>ma</span><span>mi</span><span>ju</span><span>vi</span><span>sá</span><span>do</span>';
  for (let i = 0; i < (first.getDay() + 6) % 7; i++) h += '<span></span>';
  for (let d = 1; d <= days; d++) {
    const date = new Date(y, m, d);
    const sel = el('fecha').value === iso(date) ? ' class="elegido"' : '';
    h += `<button type="button" data-dia="${iso(date)}"${sel}${closed(date) ? ' disabled' : ''}>${d}</button>`;
  }
  cal.innerHTML = h + '</div>';
}

texto.addEventListener('click', () => {
  if (!cal.hidden) { cal.hidden = true; return; }
  draw();
  cal.hidden = false;
});

cal.addEventListener('click', e => {
  e.stopPropagation(); // the grid is redrawn under the click: keep the popup open
  const b = e.target.closest('button');
  if (!b || b.disabled) return;
  if (b.classList.contains('mes-ant')) { shown = new Date(shown.getFullYear(), shown.getMonth() - 1, 1); draw(); return; }
  if (b.classList.contains('mes-sig')) { shown = new Date(shown.getFullYear(), shown.getMonth() + 1, 1); draw(); return; }
  const d = new Date(b.dataset.dia + 'T00:00');
  el('fecha').value = b.dataset.dia;
  texto.value = `${DIAS[d.getDay()]}, ${d.getDate()} de ${MESES[d.getMonth()]} de ${d.getFullYear()}`;
  cal.hidden = true;
  loadSlots();
});

document.addEventListener('click', e => {
  if (!cal.hidden && !cal.contains(e.target) && e.target !== texto) cal.hidden = true;
});

form.addEventListener('submit', async e => {
  e.preventDefault();
  const aviso = $('#aviso');
  aviso.textContent = 'Enviando…';
  const r = await http.post('/agenda/citas', { form: new FormData(form), accept: 'text/html', raw: true });
  aviso.innerHTML = r.data;
  if (r.status === 201) {
    for (const x of form.querySelectorAll('input, select, button')) x.disabled = true;
  }
});
