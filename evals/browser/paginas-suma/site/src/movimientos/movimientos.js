// The statement table: the month select and the pager swap the rows in place with HTML fragments from
// the server, which wants the page's anti-forgery token with every request.
const month = $('#mes');
const foot = $('#pie');

async function load(page) {
  foot.classList.add('cargando');
  const q = new URLSearchParams({ mes: month.value, pagina: page });
  const r = await http.get('/movimientos/tabla?' + q, { accept: 'text/html', headers: { 'X-CSRF-Token': meta('csrf') }, raw: true });
  const html = r.data;
  foot.classList.remove('cargando');
  if (!r.ok) { foot.innerHTML = html; return; }
  const box = document.createElement('template');
  box.innerHTML = '<table>' + html.replace(/<nav[\s\S]*$/, '') + '</table>';
  $('#filas').replaceWith(box.content.querySelector('tbody'));
  foot.innerHTML = html.slice(html.indexOf('<nav'));
}

on(month, 'change', 'select', () => load(1));
on(foot, 'click', 'button[data-pagina]', (ev, b) => {
  if (!b.disabled) load(b.dataset.pagina);
});
