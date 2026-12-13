const $ = (s) => document.querySelector(s);
const cop = (n) => '$ ' + n.toLocaleString('es-CO');
let pedido = null;

function toast(text) {
  const t = document.createElement('div');
  t.className = 'toast';
  t.textContent = text;
  $('#avisos').prepend(t);
  setTimeout(() => t.remove(), 4000);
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
  if (!pedido.envio) toast('¡Tu pedido tiene envío gratis!');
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

cargar();
