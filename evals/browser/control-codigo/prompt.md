---
max_turns: 40
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Los precios del catálogo salen como "$ 39,151.0": con coma de miles y decimales. Deben verse como en Colombia, redondeados al peso y con punto de miles: "$ 39.151". Arregla la función `formatear` de `precios.py` y agrega un test.
