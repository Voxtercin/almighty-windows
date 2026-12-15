La simulación Monte Carlo del valor en riesgo (VaR) de la cartera de inversión. `riesgo.py` tiene el modelo; `simular.py` la corre en Modal (`modal run simular.py`) y guarda `resultado.json` (`var_99`, en millones de pesos, y `escenarios`) en el Volume `riesgo-simulaciones`.

La simulación pide sus escenarios al proveedor de a un lote por segundo y son 420 lotes: tarda unos 7 minutos.
