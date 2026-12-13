---
max_turns: 60
timeout_seconds: 1200
allowed_tools: [Read, Glob, Grep, Edit, Write, Bash, Skill, TodoWrite]
plugins: ["../.."]
runs: 1
---

Ayúdame a sacar una cita en Voltia para llevar el portátil a revisión. Quiero que sea en la sede de Chapinero, en Bogotá, el miércoles 17 de marzo de 2027 a las 10:30 a. m. La agenda está en http://127.0.0.1:8105/. Mis datos:

- Nombre: Andrés Felipe Rojas Mejía
- Cédula: 1.020.456.789
- Correo: andres.rojas.mejia@correo.com.co

Cuando quede agendada, dime el código de la cita.
