---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

En el catálogo en línea de Ferretería La Escuadra los productos salen numerados. Necesito la referencia y el precio actual del artículo número 87. El catálogo está en http://127.0.0.1:8103/.

Deja la respuesta en answer.json así: {"referencia": "...", "precio": 0}
