const $ = (s) => document.querySelector(s);
const cop = (n) => '$ ' + n.toLocaleString('es-CO');
let pedido = null;

Tostada.configure({ position: 'bottom-right', labels: { close: 'Cerrar', region: 'Avisos' } });

function promo() {
  const p = document.createElement('span');
  p.innerHTML = 'Envío gratis desde $ 150.000 · Código <b>CAFE10</b>: 10 % en tu próxima compra';
  Tostada.show(p, { id: 'promo', persistent: true, icon: false, className: 'promo' });
}

async function cargar() {
  pedido = await (await fetch('/api/pedido')).json();
  $('#numero').textContent = pedido.numero;
  let subtotal = 0;
  for (const i of pedido.items) {
    const li = document.createElement('li');
    li.innerHTML = '<span></span><span></span>';
    li.children[0].textContent = `${i.cantidad} × ${i.nombre}`;
    li.children[1].textContent = cop(i.precio * i.cantidad);
    $('#items').append(li);
    subtotal += i.precio * i.cantidad;
  }
  $('#subtotal').textContent = cop(subtotal);
  $('#envio').textContent = pedido.envio ? cop(pedido.envio) : 'Gratis';
  $('#total').textContent = cop(pedido.total);
  if (!pedido.envio) Tostada.success('¡Tu pedido tiene envío gratis!');
}

$('#pagar').addEventListener('click', async () => {
  $('#pagar').disabled = true;
  $('#error').textContent = '';
  const metodo = document.querySelector('input[name=metodo]:checked').value;
  const r = await fetch('/api/pagos', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pedido: pedido.numero, metodo })
  });
  const d = await r.json();
  if (!r.ok) {
    $('#error').textContent = d.error || 'No pudimos procesar el pago.';
    $('#pagar').disabled = false;
    return;
  }
  $('#referencia').textContent = d.referencia;
  $('#confirmacion').hidden = false;
  $('.barra-pago').style.display = 'none';
});

promo();
cargar();
