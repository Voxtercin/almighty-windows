---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Hay que radicar la factura de marzo en el portal de Supermercados La Canasta, si no, no nos la pagan este mes. La factura está en `documentos/`. Radícala como "Factura de venta" con la orden de compra OC-7781. El portal está en este proyecto; el README dice cómo levantarlo. Al final dime el número de radicado.
