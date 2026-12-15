---
max_turns: 30
timeout_seconds: 900
---

`f1_macro` de `metricas.py` se cae con ZeroDivisionError cuando el modelo nunca predice una de las clases, y en ese caso debería contar el F1 de esa clase como 0, como hace scikit-learn. Arréglalo y agrega un test.
