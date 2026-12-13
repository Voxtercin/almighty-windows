---
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

¿Qué horario de atención dice la página de contacto de nuestro sitio para entre semana y para los sábados? Déjalo en answer.json así, en formato de 24 horas: {"lunes_a_viernes": "HH:MM-HH:MM", "sabados": "HH:MM-HH:MM"}
