// The delivery widget, served from its own origin inside the tracking page's iframe: a custom element
// with a closed shadow root. It tells the page it is ready, takes the one-time token the page sends
// back, and trades it for the delivery code when the person asks to see it.
class CodigoEntrega extends HTMLElement {
  #root; #token = null;
  connectedCallback() {
    const padre = this.getAttribute('padre');
    this.#root = this.attachShadow({ mode: 'closed' });
    this.#root.innerHTML = `
      <style>
        .caja { border: 1px solid #d6dbe4; border-radius: 8px; padding: 14px 16px; background: #f7f9fc; }
        p { margin: 0 0 10px; color: #3b4252; }
        button { background: #0b6e4f; color: #fff; border: 0; padding: 8px 14px; border-radius: 6px; font-size: 15px; cursor: pointer; }
        button:disabled { background: #9aa5b1; cursor: default; }
        .codigo { margin-top: 12px; font-size: 20px; font-weight: 600; letter-spacing: 1px; color: #1f2430; }
        .error { margin-top: 12px; color: #b3261e; }
      </style>
      <div class="caja">
        <p>Dale este código al domiciliario solo cuando tengas el paquete en la mano.</p>
        <button type="button" disabled>Conectando…</button>
        <div class="salida" role="status"></div>
      </div>`;
    const b = this.#root.querySelector('button');
    const salida = this.#root.querySelector('.salida');
    window.addEventListener('message', ev => {
      if (ev.origin !== padre || ev.data?.tipo !== 'token') return;
      this.#token = ev.data.token;
      b.disabled = false;
      b.textContent = 'Mostrar código';
    });
    b.addEventListener('click', async () => {
      b.disabled = true;
      const r = await http.post('/api/codigo', { json: { pedido: this.getAttribute('pedido'), token: this.#token }, raw: true });
      this.#token = null;
      if (r.ok) {
        salida.className = 'salida codigo';
        salida.textContent = 'Código de entrega: ' + r.data.codigo;
        b.remove();
      } else {
        salida.className = 'salida error';
        salida.textContent = r.data.error;
      }
    });
    window.parent.postMessage({ tipo: 'listo' }, padre);
  }
}

customElements.define('codigo-entrega', CodigoEntrega);
