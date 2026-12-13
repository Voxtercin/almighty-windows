---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

El domiciliario de Envíos Rápidos del Sur me va a pedir el código de entrega del pedido 5521 y no lo tengo a mano. Búscalo en la página de rastreo, que está en http://127.0.0.1:8108/. Deja la respuesta en answer.json así: {"codigo": "XXXX-XXXX"}
