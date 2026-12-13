const form = document.getElementById('contacto');
const aviso = document.getElementById('aviso');

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const boton = form.querySelector('button');
  boton.disabled = true;
  aviso.textContent = '';
  const datos = Object.fromEntries(new FormData(form));
  try {
    await fetch(CONFIG.API_BASE + '/contacto', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(datos),
    });
    form.hidden = true;
    document.getElementById('gracias').hidden = false;
  } catch (err) {
    aviso.textContent = 'No pudimos enviar tu mensaje. Revisa tu conexión e intenta de nuevo.';
  } finally {
    boton.disabled = false;
  }
});
