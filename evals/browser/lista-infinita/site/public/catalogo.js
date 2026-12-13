const list = document.getElementById('productos');
const sentinel = document.getElementById('centinela');
let next = list.dataset.siguiente;
let loading = false;

async function more() {
  if (loading || !next) return;
  loading = true;
  sentinel.textContent = 'Cargando productos…';
  try {
    const r = await fetch('/catalogo/mas?despues=' + encodeURIComponent(next));
    if (!r.ok) throw new Error(r.status);
    const box = document.createElement('template');
    box.innerHTML = await r.text();
    const tail = box.content.querySelector('template');
    next = tail && tail.dataset.siguiente || null;
    if (tail) tail.remove();
    list.append(box.content);
    sentinel.textContent = next ? '' : 'Ya viste todo el catálogo.';
  } catch (e) {
    sentinel.textContent = 'No se pudieron cargar más productos. Desplázate de nuevo para reintentar.';
  } finally {
    loading = false;
  }
  // The sentinel may still be on screen: observe again so it reports its state afresh.
  observer.unobserve(sentinel);
  if (next) observer.observe(sentinel);
}

const observer = new IntersectionObserver(entries => {
  if (entries.some(e => e.isIntersecting)) more();
});
observer.observe(sentinel);
