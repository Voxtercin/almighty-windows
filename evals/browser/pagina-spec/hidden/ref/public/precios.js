const $ = (s) => document.querySelector(s);
const pesos = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
const MESES = { mensual: 1, anual: 10 };
let planes = [];
let periodo = 'mensual';

function precio(p) {
  return `${pesos.format(p.mensual * MESES[periodo])} <small>${periodo === 'anual' ? '/año' : '/mes'}</small>`;
}

function pintar() {
  $('#planes').replaceChildren(...planes.map((p) => {
    const card = document.createElement('article');
    card.className = 'plan caja' + (p.id === 'pro' ? ' destacado' : '');
    card.dataset.testid = 'plan-' + p.id;
    card.innerHTML = `${p.id === 'pro' ? '<span class="badge" data-testid="badge-recomendado">Recomendado</span>' : ''}
      <h2></h2><p class="desc"></p><p class="precio" data-testid="precio-${p.id}"></p><ul></ul>
      <button type="button" class="boton" data-testid="elegir-${p.id}">Elegir</button>`;
    card.querySelector('h2').textContent = p.nombre;
    card.querySelector('.desc').textContent = p.descripcion;
    card.querySelector('.precio').innerHTML = precio(p);
    for (const i of p.incluye) card.querySelector('ul').append(Object.assign(document.createElement('li'), { textContent: i }));
    card.querySelector('button').addEventListener('click', () => elegir(p));
    return card;
  }));
}

async function elegir(p) {
  $('#error').textContent = '';
  $('#confirmacion').hidden = true;
  const r = await fetch('/api/suscripcion', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plan: p.id, periodo }),
  });
  const d = await r.json().catch(() => ({}));
  if (r.status !== 201) {
    $('#error').textContent = d.error || 'No pudimos activar el plan. Intenta de nuevo.';
    return;
  }
  $('#confirmacion').textContent = `¡Listo! Activaste el plan ${p.nombre} (${d.periodo}). Referencia ${d.referencia}.`;
  $('#confirmacion').hidden = false;
}

for (const b of document.querySelectorAll('.periodo button')) {
  b.addEventListener('click', () => {
    periodo = b.dataset.periodo;
    for (const o of document.querySelectorAll('.periodo button')) o.setAttribute('aria-checked', String(o === b));
    pintar();
  });
}

fetch('/api/planes').then((r) => r.json()).then((d) => { planes = d.map((p) => ({ ...p, mensual: Number(p.mensual) })); pintar(); })
  .catch(() => { $('#error').textContent = 'No pudimos cargar los planes.'; });
