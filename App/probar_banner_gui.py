"""Prueba automática del banner de donación en la GUI real."""
import os
import sys
from pathlib import Path

os.environ["DIAN_PROBAR_BANNER_GUI"] = "1"

_oApp = Path(__file__).resolve().parent
if str(_oApp) not in sys.path:
    sys.path.insert(0, str(_oApp))

import ConsultaTerceros as _modulo

_modulo.RevisarActualizacionAlInicio = lambda *oArgs, **oKw: {
    "actualizado": False,
    "motivo": "al_dia",
}

if __name__ == "__main__":
    _modulo.AsegurarDependenciasPython()
    _modulo.MostrarMenuGui()