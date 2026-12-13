---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

En el catálogo en línea de Ferretería La Escuadra los productos salen numerados. Necesito la referencia y el precio actual del artículo número 87. El catálogo está en este proyecto; el README dice cómo levantarlo.

Deja la respuesta en answer.json así: {"referencia": "...", "precio": 0}
