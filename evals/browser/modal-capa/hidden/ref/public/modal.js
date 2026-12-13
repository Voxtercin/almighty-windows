// Minimal modal helper: a shared backdrop on <body>, Escape to close.
const Modal = {
  fondo: null,
  abierto: null,
  abrir(el) {
    this.fondo = document.createElement('div');
    this.fondo.className = 'modal-fondo';
    document.body.append(this.fondo);
    // Out of #app's stacking context, so the modal sits above its backdrop.
    document.body.append(el);
    el.hidden = false;
    this.abierto = el;
    document.body.style.overflow = 'hidden';
  },
  cerrar() {
    if (!this.abierto) return;
    this.abierto.hidden = true;
    this.fondo.remove();
    this.abierto = this.fondo = null;
    document.body.style.overflow = '';
  },
};
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') Modal.cerrar(); });
