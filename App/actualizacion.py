# Compatibilidad: misma ruta que antes; implementación en dian.actualizacion_git.
from dian.actualizacion_git import *  # noqa: F403

if __name__ == "__main__":
    import sys
    from pathlib import Path

    from dian.actualizacion_git import (
        InformarResultadoActualizacion,
        InstalarDesdeGitRemoto,
        VerificarYActualizarSiAplica,
    )

    oRaiz = Path(__file__).resolve().parent.parent
    oUsarGui = "--gui" in sys.argv
    oCheckInstalacion = "--check-instalacion" in sys.argv
    oInstalarInicial = "--instalar-inicial" in sys.argv
    if oInstalarInicial:
        oResultado = InstalarDesdeGitRemoto(
            oRaiz,
            pUsarVentana=oUsarGui,
            pForzarPregunta=False,
        )
    else:
        oResultado = VerificarYActualizarSiAplica(
            oRaiz,
            pUsarVentana=oUsarGui,
            pForzarPregunta=not oCheckInstalacion,
        )
    InformarResultadoActualizacion(oResultado)
    if oResultado.get("motivo") in ("error_descarga", "error_git", "sin_git"):
        sys.exit(1)
    if oCheckInstalacion and oResultado.get("motivo") in (
        "sin_check_for_updates_remoto",
        "sin_senal_update",
        "sin_url_repo",
        "error_git",
        "sin_git",
    ):
        sys.exit(1)
