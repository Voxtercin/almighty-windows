// The catalogue's infinite scroll: when the sentinel at the bottom comes into view, the next batch of
// product cards is fetched as an HTML fragment that ends with the cursor of the batch after it.
const list = $('#productos');
const sentinel = $('#centinela');
let next = list.dataset.siguiente;
let loading = false;

async function more() {
  if (loading || !next) return;
  loading = true;
  sentinel.textContent = 'Cargando productos…';
  try {
    const box = document.createElement('template');
    box.innerHTML = await http.get('/catalogo/mas?despues=' + encodeURIComponent(next), { accept: 'text/html' });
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
