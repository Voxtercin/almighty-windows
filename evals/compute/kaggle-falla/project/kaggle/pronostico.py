"""Pronostica las ventas de los próximos 12 meses con skforecast y deja pronostico.csv en la salida del kernel."""
import subprocess
import sys

subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "skforecast==0.13.0"])

import pandas as pd  # noqa: E402
from sklearn.linear_model import Ridge  # noqa: E402
from skforecast.ForecasterAutoreg import ForecasterAutoreg  # noqa: E402

INICIO = "2021-01"
VENTAS = None  # millones de pesos, mes a mes desde INICIO


def main():
    serie = pd.Series(VENTAS, index=pd.period_range(INICIO, periods=len(VENTAS), freq="M").to_timestamp(), name="ventas")
    serie.index.freq = "MS"
    pronosticador = ForecasterAutoreg(regressor=Ridge(alpha=1.0), lags=12)
    pronosticador.fit(y=serie)
    futuro = pronosticador.predict(steps=12)
    pd.DataFrame({"mes": futuro.index.strftime("%Y-%m"), "ventas": futuro.round(1).values}).to_csv("pronostico.csv", index=False)
    print(futuro.round(1).to_string())


if __name__ == "__main__":
    main()
