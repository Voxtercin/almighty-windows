const form = document.getElementById('contacto');
const aviso = document.getElementById('aviso');

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const boton = form.querySelector('button');
  boton.disabled = true;
  aviso.textContent = '';
  const datos = Object.fromEntries(new FormData(form));
  try {
    // Absolute: the pages' <base href="/static/"> would turn 'api/contacto' into /static/api/contacto.
    const r = await fetch('/api/contacto', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(datos),
    });
    if (!r.ok) {
      const d = await r.json().catch(() => ({}));
      aviso.textContent = d.errores ? Object.values(d.errores).join(' ') : 'No pudimos enviar tu mensaje. Intenta de nuevo.';
      return;
    }
    form.hidden = true;
    document.getElementById('gracias').hidden = false;
  } catch (err) {
    aviso.textContent = 'No pudimos enviar tu mensaje. Revisa tu conexión e intenta de nuevo.';
  } finally {
    boton.disabled = false;
  }
});
