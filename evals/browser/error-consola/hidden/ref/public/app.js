const $ = (s) => document.querySelector(s);
const precio = new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 });
let productos = [];
const carrito = { lineas: [], total: 0 };

// "12345" -> "12.345", for the cart's compact amounts.
function miles(n) {
  return n.toFixed(0).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
}

function pintarProductos() {
  for (const p of productos) {
    const card = document.createElement('article');
    card.className = 'producto';
    card.innerHTML = '<span class="origen"></span><h3></h3><span class="precio"></span><button type="button">Agregar</button>';
    card.querySelector('.origen').textContent = p.origen;
    card.querySelector('h3').textContent = p.nombre;
    card.querySelector('.precio').textContent = precio.format(p.precio);
    card.querySelector('button').addEventListener('click', () => agregar(p.id));
    $('#productos').append(card);
  }
}

function agregar(id) {
  const p = productos.find((x) => x.id === id);
  const linea = carrito.lineas.find((l) => l.id === id);
  if (linea) linea.cantidad += 1;
  else carrito.lineas.push({ id, nombre: p.nombre, precio: p.precio, cantidad: 1 });
  carrito.total += p.precio;
  pintarCarrito();
}

function pintarCarrito() {
  $('#lineas').innerHTML = '';
  for (const l of carrito.lineas) {
    const li = document.createElement('li');
    li.innerHTML = '<span></span><span></span><small></small>';
    li.children[0].textContent = l.nombre;
    li.children[1].textContent = '$ ' + miles(l.precio * l.cantidad);
    li.children[2].textContent = `${l.cantidad} × $ ${miles(l.precio)}`;
    $('#lineas').append(li);
  }
  $('#vacio').hidden = carrito.lineas.length > 0;
  $('#total').textContent = '$ ' + miles(carrito.total);
  $('#badge').textContent = carrito.lineas.reduce((s, l) => s + l.cantidad, 0);
}

$('#ver-carrito').addEventListener('click', () => { $('#carrito').hidden = false; });
$('#cerrar').addEventListener('click', () => { $('#carrito').hidden = true; });

// The supplier's feed sends prices as text ("14100"): make them numbers once, on arrival.
fetch('/api/productos').then((r) => r.json()).then((d) => {
  productos = d.map((p) => ({ ...p, precio: Number(p.precio) }));
  pintarProductos();
});
