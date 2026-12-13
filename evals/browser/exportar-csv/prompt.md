---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Necesito el reporte de ventas de la región Andina en CSV, tal como lo exporta el módulo de reportes, para mandárselo a contabilidad. El módulo está en http://127.0.0.1:8107/. Déjame el archivo en `reportes/ventas-andina.csv`.
