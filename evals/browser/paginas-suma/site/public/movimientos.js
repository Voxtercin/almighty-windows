const csrf = document.querySelector('meta[name=csrf]').content;
const month = document.getElementById('mes');
const foot = document.getElementById('pie');

async function load(page) {
  foot.classList.add('cargando');
  const q = new URLSearchParams({ mes: month.value, pagina: page });
  const r = await fetch('/movimientos/tabla?' + q, { headers: { 'X-CSRF-Token': csrf } });
  const html = await r.text();
  foot.classList.remove('cargando');
  if (!r.ok) { foot.innerHTML = html; return; }
  const box = document.createElement('template');
  box.innerHTML = '<table>' + html.replace(/<nav[\s\S]*$/, '') + '</table>';
  document.getElementById('filas').replaceWith(box.content.querySelector('tbody'));
  foot.innerHTML = html.slice(html.indexOf('<nav'));
}

month.addEventListener('change', () => load(1));
foot.addEventListener('click', e => {
  const b = e.target.closest('button[data-pagina]');
  if (b && !b.disabled) load(b.dataset.pagina);
});
