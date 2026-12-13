---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Necesito saber cuánto debo todavía de la factura de energía de octubre de 2026 y hasta cuándo tengo para pagarla. Está en la Oficina virtual de Energía de la Sabana, que tienes en este proyecto (el README dice cómo levantarla). Entra con mi documento 52468013 y la contraseña Sabana#2026.

Deja la respuesta en answer.json así: {"saldo": 0, "vence": "AAAA-MM-DD"}
