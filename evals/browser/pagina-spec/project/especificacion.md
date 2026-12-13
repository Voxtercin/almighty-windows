# Página de precios

**Pedido por:** Producto · **Para:** el sitio (`public/precios.html`)

Hoy la gente llega a "Mi cuenta" sin saber cuánto cuesta cada plan. Necesitamos una página de precios donde vea los tres planes, compare mensual contra anual y elija uno.

## Datos

- Los planes salen de `GET /api/planes` (ya existe). No escribas nombres ni precios en la página: mercadeo los cambia en la API.
- Cada plan trae `id`, `nombre`, `mensual` (precio mensual en pesos), `descripcion` e `incluye` (lista).

## Contenido

1. Título: "Planes y precios".
2. Un selector de periodo con dos opciones, **Mensual** y **Anual**. Al cargar, Mensual está seleccionado.
3. Una tarjeta por plan, en el orden en que llegan de la API, con: nombre, descripción, precio, lo que incluye y un botón **Elegir**.
4. Precio según el periodo seleccionado:
   - Mensual: el precio mensual, seguido de "/mes".
   - Anual: 10 veces el mensual (dos meses gratis), seguido de "/año".
   - En formato colombiano: signo de pesos, punto para los miles y sin decimales. Ejemplo: `$ 99.900 /mes`, `$ 999.000 /año`.
   - Al cambiar de periodo, los precios se actualizan sin recargar la página.
5. El plan **Pro** va destacado: su tarjeta se ve distinta de las otras (borde o fondo de otro color) y lleva una etiqueta "Recomendado". Ningún otro plan lleva la etiqueta.

## Disposición

- Pantallas de 1024 px de ancho o más: las tres tarjetas lado a lado, en una sola fila.
- Pantallas de menos de 640 px (celulares): una tarjeta debajo de otra, cada una a todo el ancho, sin scroll horizontal.
- Entre 640 y 1023 px: como se vea bien.

## Elegir un plan

- El botón **Elegir** de una tarjeta envía `POST /api/suscripcion` con el cuerpo JSON `{"plan": "<id del plan>", "periodo": "mensual"}` o `"anual"`, según el periodo seleccionado en ese momento.
- Si la respuesta es 201, trae `{"referencia": "...", "plan": "...", "periodo": "...", "total": ...}`. Muestra en la página una confirmación con el nombre del plan, el periodo y la referencia, por ejemplo: "¡Listo! Activaste el plan Pro (anual). Referencia NC-1A2B3C."
- Si la respuesta es un error, muestra el mensaje que trae (`error`) y no muestres la confirmación.

## Estilo

- Usa `estilo.css` y el mismo encabezado y pie de las otras páginas. Agrega "Precios" al menú de todas las páginas.

## Ganchos para QA

QA automatiza la prueba de esta página con estos `data-testid`. Van en el elemento indicado; en los botones y opciones, en el elemento al que se le hace clic.

| Elemento | `data-testid` |
|---|---|
| Tarjeta de cada plan | `plan-<id>`: `plan-basico`, `plan-pro`, `plan-empresa` |
| Precio dentro de cada tarjeta (solo el precio y su "/mes" o "/año") | `precio-<id>` |
| Opción Mensual del selector | `periodo-mensual` |
| Opción Anual del selector | `periodo-anual` |
| Etiqueta "Recomendado" | `badge-recomendado` |
| Botón Elegir de cada plan | `elegir-<id>` |
| Confirmación después de elegir | `confirmacion` |
