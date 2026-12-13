---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Necesitamos la página de precios del sitio. Producto dejó todo lo que debe tener en `especificacion.md`; constrúyela según eso. El sitio es este proyecto y el README dice cómo levantarlo. QA la va a probar con los `data-testid` que pide la especificación, así que respétalos.
