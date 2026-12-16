import argparse
import contextlib
import os
import io
import queue
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import traceback
import zipfile
from datetime import datetime
from pathlib import Path

from dian.config_env import ConfigEnv
from dian.mensaje_banner import (
    ConstruirBannerEnMarco,
    ObtenerBannerRemoto,
    ProgramarCargaBannerConReintentos,
    ReiniciarProgramacionBanner,
    UrlMensajeDonacion,
)
from dian.consola import (
    HabilitarColorConsola,
    ImprimirAmarillo,
    ImprimirRojo,
    ImprimirVerde,
)

oPasosConfianzaVba = [
    "Abre Excel (sin necesidad de tener un libro abierto).",
    "Archivo → Opciones → Centro de confianza.",
    "Botón «Configuración del centro de confianza».",
    "Pestaña «Configuración de macros».",
    "Activar «Confiar en el acceso al modelo de objetos de proyectos de VBA».",
    "Aceptar, cerrar Excel por completo y volver a ejecutar la opción 1.",
]

oPasosMacrosHabilitadas = [
    "Abre el archivo .xlsm (no el .xlsx).",
    "Si aparece la barra amarilla «Habilitar contenido», pulsa Habilitar contenido.",
    "Archivo → Opciones → Centro de confianza → Configuración de macros.",
    "Usa «Habilitar todas las macros» o «Habilitar macros con notificación».",
]

_oRutaModulo = Path(__file__).resolve()
if _oRutaModulo.parent.name.lower() == "app":
    oDirectorioApp = _oRutaModulo.parent
    oDirectorio = oDirectorioApp.parent
else:
    oDirectorio = _oRutaModulo.parent
    oDirectorioApp = oDirectorio / "App"

oDirectorioBk = oDirectorio / "BK"
oDirectorioLog = oDirectorio / "Log"
oDirectorioVbs = oDirectorioApp / "VBS"
oDirectorioDb = oDirectorioApp / "DB"
oDirectorioPs = oDirectorioApp / "PS"
oArchivoBasMacro = oDirectorioVbs / "consultar_tercero.bas"
oNombreBasImportacionTemp = "ConsultaTerceros_dian_import.bas"
oRutaScriptPy = _oRutaModulo
oArchivoNits = oDirectorio / "NITConsulta.txt"
oArchivoNitsErrores = oDirectorio / "NitErrores.txt"
oTextoPlaceholderNits = "Un NIT por línea (solo dígitos)."
oTextoPlaceholderLog = "Aquí aparecerá el registro del proceso (instalación, consultas, avisos)."
oArchivoReemplazarCaracteres = oDirectorio / "ReemplazarCaracteresEspeciales.txt"
oRutaDb = oDirectorioDb / "TercerosDIAN.db"
_oCacheReemplazosCaracteres = None
_oCacheReemplazosCaracteresMtime = None
oDbTimeout = 30
oProgresoInstalacion = None
oClaveCarpetaAppEnv = ConfigEnv.CLAVE_CARPETA_APP
oConsultaHilosPorDefecto = 5
oConsultaHilosMaximo = 32

def LeerArchivoEnv(pRutaArchivo):
    return ConfigEnv.leer_archivo(pRutaArchivo)

# Función para ubicar el .env (carpeta DIAN o App)

def RutaArchivoEnv():
    for oCandidato in (oDirectorio / ".env", oDirectorioApp / ".env"):
        if oCandidato.is_file():
            return oCandidato
    return oDirectorio / ".env"

def _HilosConsultaDianDesdeEnv(pClave):
    oVariables = LeerArchivoEnv(RutaArchivoEnv())
    oValor = (oVariables.get(pClave) or "").strip()
    if not oValor:
        return oConsultaHilosPorDefecto
    try:
        oHilos = int(oValor)
    except ValueError:
        return oConsultaHilosPorDefecto
    return max(1, min(oHilos, oConsultaHilosMaximo))


def HilosMasivaDesdeEnv():
    return _HilosConsultaDianDesdeEnv(ConfigEnv.CLAVE_MASIVA_HILOS)


def HilosReconsultaDesdeEnv():
    return _HilosConsultaDianDesdeEnv(ConfigEnv.CLAVE_RECONSULTA_HILOS)

# Función para normalizar la ruta del .env a la carpeta que contiene ConsultaTerceros.py

def ResolverCarpetaApp(pCarpeta):
    oCarpeta = Path(pCarpeta).expanduser().resolve()
    if not oCarpeta.is_dir():
        return None
    if (oCarpeta / "ConsultaTerceros.py").is_file():
        return oCarpeta
    oSubApp = oCarpeta / "App"
    if (oSubApp / "ConsultaTerceros.py").is_file():
        return oSubApp
    return None

# Función para obtener la carpeta App definida en .env (None si no aplica)

def CarpetaAppDesdeEnv():
    oVariables = LeerArchivoEnv(RutaArchivoEnv())
    oValor = (oVariables.get(oClaveCarpetaAppEnv) or "").strip()
    if not oValor:
        return None
    return ResolverCarpetaApp(oValor)

# Función para aplicar rutas de script y base de datos según la carpeta configurada

def AplicarCarpetaAppConfigurada(pCarpeta):
    global oDirectorio, oDirectorioApp, oDirectorioDb, oDirectorioVbs, oRutaDb, oRutaScriptPy, oArchivoBasMacro
    oDirectorioApp = pCarpeta
    oDirectorio = oDirectorioApp.parent
    oDirectorioVbs = oDirectorioApp / "VBS"
    oDirectorioDb = oDirectorioApp / "DB"
    oRutaDb = oDirectorioDb / "TercerosDIAN.db"
    oRutaScriptPy = oDirectorioApp / "ConsultaTerceros.py"
    oArchivoBasMacro = oDirectorioVbs / "consultar_tercero.bas"

def ActualizarClaveEnEnv(pClave, pValor):
    ConfigEnv.actualizar_clave(RutaArchivoEnv(), pClave, pValor)

# Función para alinear DIAN_CARPETA_APP con la carpeta App real del proyecto

def SincronizarDianCarpetaAppEnEnv():
    oAppReal = _oRutaModulo.parent.resolve()
    oDesdeEnv = CarpetaAppDesdeEnv()
    if oDesdeEnv is not None and oDesdeEnv.resolve() == oAppReal:
        return
    ActualizarClaveEnEnv(oClaveCarpetaAppEnv, oAppReal.as_posix())

# Función para cargar DIAN_CARPETA_APP desde .env al iniciar el script

def AplicarConfiguracionEnv():
    oCarpeta = CarpetaAppDesdeEnv()
    if oCarpeta is not None:
        AplicarCarpetaAppConfigurada(oCarpeta)

# Función para la ruta que se incrusta en la macro de Excel

def ObtenerCarpetaAppParaMacro():
    oCarpeta = CarpetaAppDesdeEnv()
    if oCarpeta is not None:
        return oCarpeta
    return oDirectorioApp.resolve()

# Función para formatear la carpeta sin barras invertidas problemáticas en VBA

def RutaCarpetaAppParaVba():
    return ObtenerCarpetaAppParaMacro().as_posix()

# Función para sustituir marcadores de la plantilla VBA al instalar

def AplicarMarcadoresPlantillaVba(pCodigo):
    return pCodigo.replace("__DIAN_CARPETA_APP__", RutaCarpetaAppParaVba())

SincronizarDianCarpetaAppEnEnv()
AplicarConfiguracionEnv()

# Función para obtener la ruta del archivo de log del día (nombre DD-MM-YYYY.log)

def ObtenerRutaArchivoLogDelDia():
    oNombre = datetime.now().strftime("%d-%m-%Y") + ".log"
    return oDirectorioLog / oNombre

# Función para registrar un evento en el archivo de log del día

def RegistrarLog(pMensaje, pOrigen="", pNivel="ERROR"):
    oDirectorioLog.mkdir(parents=True, exist_ok=True)
    oMarca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    oLinea = f"{oMarca} | {pNivel}"
    if pOrigen:
        oLinea += f" | {pOrigen}"
    oLinea += f" | {pMensaje}\n"
    with ObtenerRutaArchivoLogDelDia().open("a", encoding="utf-8") as oArchivo:
        oArchivo.write(oLinea)

# Función para registrar un error en Log/

def RegistrarError(pMensaje, pOrigen=""):
    RegistrarLog(pMensaje, pOrigen, "ERROR")
    try:
        from dian.reporte_errores import (
            EncolarReporteErrorRemoto,
            MarcarPreguntaContactoPendiente,
        )

        EncolarReporteErrorRemoto(
            pMensaje,
            pOrigen,
            pDirectorioRaiz=oDirectorio,
            pDirectorioApp=oDirectorioApp,
            pDirectorioPs=oDirectorioPs,
        )
        MarcarPreguntaContactoPendiente(pMensaje, pOrigen)
    except Exception:
        pass

def _PreguntarContactoTrasErrorGui():
    try:
        from dian.reporte_errores import ProcesarPreguntaContactoPendiente

        ProcesarPreguntaContactoPendiente(oDirectorio, oDirectorioApp, oDirectorioPs)
    except Exception:
        pass

def _InstalarCapturaErroresGlobal():
    try:
        from dian.reporte_errores import (
            InstalarCapturaExcepcionesGlobales,
            ProcesarPreguntaContactoPendiente,
        )

        InstalarCapturaExcepcionesGlobales(
            RegistrarError,
            lambda: ProcesarPreguntaContactoPendiente(
                oDirectorio, oDirectorioApp, oDirectorioPs
            ),
        )
    except Exception:
        pass

_InstalarCapturaErroresGlobal()

# Función para informar el avance de la instalación (consola y ventana)

def NotificarProgreso(pMensaje):
    if oProgresoInstalacion:
        oProgresoInstalacion(pMensaje)
    else:
        print(pMensaje, flush=True)

# Función para abrir conexión SQLite (timeout y WAL para lecturas concurrentes)

def ConectarDb():
    oConexion = sqlite3.connect(oRutaDb, timeout=oDbTimeout)
    oConexion.execute("PRAGMA journal_mode=WAL")
    return oConexion

# Función para realizar peticiones HTTP

def Peticion(pUrl, pData=None, pHeaders=None):
    import requests

    oData = pData if pData else []
    oHeaders = pHeaders if pHeaders else {}

    if isinstance(oHeaders, list) and not oHeaders:
        oHeaders = {}

    oKwargs = {"url": pUrl, "headers": oHeaders}

    if isinstance(oData, dict):
        if oHeaders.get("Content-Type") == "application/x-www-form-urlencoded":
            oKwargs["data"] = oData
        else:
            oKwargs["json"] = oData
    elif isinstance(oData, list):
        oKwargs["json"] = oData
    elif oData:
        oKwargs["data"] = oData
    else:
        oKwargs["json"] = []

    oResponse = requests.post(**oKwargs)
    return oResponse

# Función para extraer el contenido entre dos cadenas

def desde_hasta(pDesde, pHasta, pContenido):
    oRetorno = pContenido.split(pDesde)
    if len(oRetorno) > 1:
        oRetorno = oRetorno[1].split(pHasta)
        return oRetorno[0]
    return ""

# Función para leer un valor de la tabla DIAN según la etiqueta visible (personas naturales)

def ExtraerValorPorEtiquetaDian(pHtml, pEtiqueta):
    oPatron = (
        ">"
        + re.escape(pEtiqueta)
        + r'</td>\s*<td class="tipoFilaNormalVerde">'
        + r'(?:<span[^>]*>)?([^<]+)(?:</span>)?'
    )
    oCoincidencia = re.search(oPatron, pHtml, re.IGNORECASE)
    if not oCoincidencia:
        return ""
    return oCoincidencia.group(1).strip()

# Función para armar nombre completo de persona natural (la DIAN no usa razonSocial)

def ArmarNombrePersonaNatural(pHtml):
    oPrimerApellido = ExtraerValorPorEtiquetaDian(pHtml, "Primer Apellido")
    oSegundoApellido = ExtraerValorPorEtiquetaDian(pHtml, "Segundo Apellido")
    oPrimerNombre = ExtraerValorPorEtiquetaDian(pHtml, "Primer Nombre")
    oSegundoNombre = ExtraerValorPorEtiquetaDian(pHtml, "Otros Nombres")
    if not oSegundoNombre:
        oSegundoNombre = ExtraerValorPorEtiquetaDian(pHtml, "Segundo Nombre")
    if not any((oPrimerApellido, oSegundoApellido, oPrimerNombre, oSegundoNombre)):
        return ""
    # Orden: primer apellido, segundo apellido, primer nombre, segundo nombre
    oPartes = [oPrimerApellido, oSegundoApellido, oPrimerNombre, oSegundoNombre]
    return " ".join(oParte for oParte in oPartes if oParte).strip()

# Función para extraer razón social (jurídica) o nombre completo (natural) del HTML DIAN

def ExtraerRazonSocialDesdeHtml(pHtml):
    oRazon = desde_hasta('razonSocial">', "<", pHtml).strip()
    if oRazon:
        return LimpiarRazonSocial(oRazon)
    return LimpiarRazonSocial(ArmarNombrePersonaNatural(pHtml))

# Función para calcular el dígito de verificación del NIT (algoritmo DIAN)

def CalcularDvNit(pNit):
    oPrimos = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]
    oNit = "".join(oCar for oCar in str(pNit) if oCar.isdigit())
    oSuma = 0
    for oIndice, oDigito in enumerate(reversed(oNit)):
        oSuma += int(oDigito) * oPrimos[oIndice]
    oResiduo = oSuma % 11
    if oResiduo in (0, 1):
        return str(oResiduo)
    return str(11 - oResiduo)

# Función para dejar solo el NIT sin dígito de verificación

def NitSinDv(pNit):
    oDigitos = "".join(oCar for oCar in str(pNit) if oCar.isdigit())
    if len(oDigitos) <= 1:
        return oDigitos
    if CalcularDvNit(oDigitos[:-1]) != oDigitos[-1]:
        return oDigitos
    # Último dígito = DV de la parte anterior (ej. Excel pegó NIT+DV). No quitar si
    # el número completo es el NIT real (ej. 890937070 → DV 7, no base 89093707 + DV 0).
    if CalcularDvNit(oDigitos) != oDigitos[-1]:
        return oDigitos
    return oDigitos[:-1]

# Función para extraer solo dígitos (sin quitar DV)

def SoloDigitosNit(pValor):
    return "".join(oCar for oCar in str(pValor) if oCar.isdigit())

# Función para explicar por qué la edición deja el mismo NIT base

def MensajeEdicionNitSinCambio(pNitAnterior, pNitNuevo):
    oDigAnterior = SoloDigitosNit(pNitAnterior)
    oDigNuevo = SoloDigitosNit(pNitNuevo)
    if oDigAnterior == oDigNuevo:
        return "Ingresaste el mismo NIT."
    return (
        "El NIT en la base no cambió.\n\n"
        "El NIT y el dígito de verificación (DV) se guardan por separado; "
        "escribe solo el NIT en este cuadro, sin el DV al final."
    )

# Función para convertir una fila SQLite en dict de tercero

def TerceroDesdeFila(pFila):
    return {
        "nit": pFila[0],
        "dv": pFila[1],
        "razon_social": LimpiarRazonSocial(pFila[2] or ""),
        "estado": pFila[3],
        "fecha_modificacion": pFila[4] if len(pFila) > 4 else "",
    }

# Función para claves posibles del NIT en BD (sin DV y como viene en Excel)

def ClavesNitParaBusqueda(pNit):
    oDigitos = "".join(oCar for oCar in str(pNit) if oCar.isdigit())
    oSinDv = NitSinDv(oDigitos)
    oClaves = []
    for oClave in (oSinDv, oDigitos):
        if oClave and oClave not in oClaves:
            oClaves.append(oClave)
    return oClaves

def _PuntajeFilaTerceroParaCanonico(pFila, pNitCanonico):
    oNit, oDv, oRazon, oEstado, _oCrea, _oMod = pFila
    oPts = 0
    if oNit == pNitCanonico:
        oPts += 200
    if oEstado == "ok":
        oPts += 80
    elif oEstado == "sin_razon_social":
        oPts += 25
    if (oRazon or "").strip():
        oPts += 50
    return oPts

def UnificarDuplicadosEnBd():
    """Una fila por NIT base (claves antiguas con DV pegado al nit)."""
    InicializarDb()
    oConexion = ConectarDb()
    try:
        oFilas = oConexion.execute(
            """
            SELECT nit, dv, razon_social, estado, fecha_creacion, fecha_modificacion
            FROM terceros
            """
        ).fetchall()
    finally:
        oConexion.close()
    if not oFilas:
        return 0
    oGrupos = {}
    for oFila in oFilas:
        oCanon = NitSinDv(oFila[0])
        if not oCanon:
            continue
        oGrupos.setdefault(oCanon, []).append(oFila)
    oFusionados = 0
    for oCanon, oMiembros in oGrupos.items():
        oNecesita = len(oMiembros) > 1 or oMiembros[0][0] != oCanon
        if not oNecesita:
            continue
        oMejor = max(oMiembros, key=lambda oF: _PuntajeFilaTerceroParaCanonico(oF, oCanon))
        oDv = oMejor[1] or CalcularDvNit(oCanon)
        GuardarTercero(oCanon, oDv, oMejor[2], oMejor[3], oMejor[0])
        EliminarClavesDuplicadasTercero(oCanon, oMejor[0])
        oFusionados += len(oMiembros) - 1
    return oFusionados

# Función para listar todos los NIT guardados en la base de datos (uno por NIT base)

def ListarNitsEnBd():
    InicializarDb()
    UnificarDuplicadosEnBd()
    oConexion = ConectarDb()
    try:
        oFilas = oConexion.execute(
            "SELECT nit FROM terceros ORDER BY nit COLLATE NOCASE"
        ).fetchall()
        oVistos = set()
        oLista = []
        for (oNit,) in oFilas:
            if not oNit:
                continue
            oCanon = NitSinDv(oNit)
            if oCanon in oVistos:
                continue
            oVistos.add(oCanon)
            oLista.append(oCanon)
        return oLista
    finally:
        oConexion.close()

# Función para listar filas de terceros (pestaña Base de datos en la GUI)

def ListarFilasTercerosParaTabla():
    InicializarDb()
    UnificarDuplicadosEnBd()
    oConexion = ConectarDb()
    try:
        oFilas = oConexion.execute(
            """
            SELECT nit, dv, razon_social, estado, fecha_creacion, fecha_modificacion
            FROM terceros
            ORDER BY nit COLLATE NOCASE
            """
        ).fetchall()
    finally:
        oConexion.close()
    oPorCanon = {}
    for oFila in oFilas:
        oNitFila = SoloDigitosNit(oFila[0])
        if not oNitFila:
            continue
        oRegistro = {
            "nit": oNitFila,
            "dv": FormatearDvSalida(oFila[1] or CalcularDvNit(oNitFila)),
            "razon_social": LimpiarRazonSocial(oFila[2] or ""),
            "estado": oFila[3] or "",
            "fecha_creacion": oFila[4] or "",
            "fecha_modificacion": oFila[5] or "",
        }
        oActual = oPorCanon.get(oNitFila)
        if oActual is None:
            oPorCanon[oNitFila] = oRegistro
            continue
        oPuntajeNuevo = _PuntajeFilaTerceroParaCanonico(oFila, oNitFila)
        oFilaActual = (
            oActual["nit"],
            oActual["dv"],
            oActual["razon_social"],
            oActual["estado"],
            oActual["fecha_creacion"],
            oActual["fecha_modificacion"],
        )
        oPuntajeActual = _PuntajeFilaTerceroParaCanonico(oFilaActual, oNitFila)
        if oPuntajeNuevo >= oPuntajeActual:
            oPorCanon[oNitFila] = oRegistro
    oOrden = sorted(oPorCanon.keys(), key=lambda oClave: oClave.casefold())
    return [oPorCanon[oClave] for oClave in oOrden]

# Función para buscar un tercero en la base de datos por NIT

def BuscarTerceroEnDb(pNit):
    oClaves = ClavesNitParaBusqueda(pNit)
    if not oClaves:
        return None
    oConexion = ConectarDb()
    try:
        oMejor = None
        for oClave in oClaves:
            oFila = oConexion.execute(
                """
                SELECT nit, dv, razon_social, estado, fecha_modificacion
                FROM terceros
                WHERE nit = ?
                """,
                (oClave,),
            ).fetchone()
            if not oFila:
                continue
            oTercero = TerceroDesdeFila(oFila)
            if TerceroEnBdListo(oTercero):
                return oTercero
            if oMejor is None:
                oMejor = oTercero
        return oMejor
    finally:
        oConexion.close()

# Función para armar respuesta estándar de un tercero

def TerceroRespuesta(pNitBase, pDv, pRazonSocial):
    return {
        "nit": pNitBase,
        "dv": pDv,
        "razon_social": pRazonSocial,
    }

# Función para respuesta desde fila de base de datos

def TerceroRespuestaDesdeBd(pTerceroBd, pNitBase):
    oDv = pTerceroBd.get("dv") or CalcularDvNit(pNitBase)
    return TerceroRespuesta(pNitBase, oDv, pTerceroBd.get("razon_social") or "")

# Función para persistir el resultado de una consulta DIAN

def GuardarResultadoConsultaDian(pNit, pNitReferencia):
    oResultado = ConsultaTerceros(pNitReferencia)
    oNit = SoloDigitosNit(oResultado["nit"])
    oDv = oResultado["dv"]
    oRazonSocial = oResultado["razon_social"]
    if oRazonSocial:
        GuardarTercero(oNit, oDv, oRazonSocial, "ok", pNitReferencia)
        return TerceroRespuesta(oNit, oDv, oRazonSocial)
    GuardarTercero(oNit, oDv, "", "sin_razon_social", pNitReferencia)
    return TerceroRespuesta(oNit, oDv, "")

# Función para forzar consulta DIAN y reemplazar lo guardado en BD

def ForzarTerceroDesdeDian(pNit):
    InicializarDb()
    oNit = NitSinDv(pNit)
    if not EsNitValido(oNit):
        raise ValueError(f"NIT inválido: {pNit}")
    return GuardarResultadoConsultaDian(oNit, pNit)

# Función usada por Excel (--obtener): primero BD; si no hay registro útil, DIAN y guardar

def ObtenerTercero(pNit, pForzar=False):
    if pForzar:
        return ForzarTerceroDesdeDian(pNit)
    InicializarDb()
    oNit = NitSinDv(pNit)
    if not EsNitValido(oNit):
        raise ValueError(f"NIT inválido: {pNit}")
    oTerceroBd = BuscarTerceroEnDb(pNit)
    if TerceroEnBdListo(oTerceroBd):
        return TerceroRespuestaDesdeBd(oTerceroBd, oNit)
    return GuardarResultadoConsultaDian(oNit, pNit)

# Función para descargar un tercero (alias: misma regla BD primero, luego DIAN)

def DescargarTercero(pNit):
    return ObtenerTercero(pNit)

# Función para saber si el registro en BD es confiable para las fórmulas normales

def RecomendacionRegistroBd(pTercero):
    if not pTercero:
        return "no_en_bd"
    if TerceroEnBdListo(pTercero):
        return "usar_bd"
    if pTercero.get("estado") in ("sin_razon_social", "error", "error_red"):
        return "reconsultar_dian"
    if not (pTercero.get("razon_social") or "").strip():
        return "reconsultar_dian"
    return "revisar_manual"

# Función para inspeccionar el registro en BD (sin llamar a la DIAN)

def ConsultarEstadoTerceroEnBd(pNit):
    InicializarDb()
    oTercero = BuscarTerceroEnDb(pNit)
    if not oTercero:
        return {
            "en_bd": False,
            "estado": "no_en_bd",
            "fecha_modificacion": "",
            "dv": "",
            "razon_social": "",
            "recomendacion": "reconsultar_dian",
        }
    return {
        "en_bd": True,
        "nit": oTercero.get("nit"),
        "estado": oTercero.get("estado") or "",
        "fecha_modificacion": oTercero.get("fecha_modificacion") or "",
        "dv": oTercero.get("dv") or "",
        "razon_social": oTercero.get("razon_social") or "",
        "recomendacion": RecomendacionRegistroBd(oTercero),
    }

# Salida TSV para Excel: estado, fecha, acción sugerida, DV, razón social

def FormatearLineaEstadoBd(pInfo):
    oMapaAccion = {
        "usar_bd": "ok_en_bd",
        "reconsultar_dian": "reemplazar_desde_dian",
        "revisar_manual": "revisar_o_forzar",
        "no_en_bd": "consultar_dian",
    }
    oAccion = oMapaAccion.get(pInfo.get("recomendacion"), "revisar_o_forzar")
    return "\t".join(
        [
            pInfo.get("estado") or "no_en_bd",
            pInfo.get("fecha_modificacion") or "",
            oAccion,
            FormatearDvSalida(pInfo.get("dv")),
            (pInfo.get("razon_social") or "").replace("\t", " "),
        ]
    )

# Función para mostrar en pantalla el registro de un NIT en la base de datos

def FormatearTextoEstadoBd(pInfo):
    if not pInfo.get("en_bd"):
        return (
            "No hay registro en TercerosDIAN.db para este NIT.\n\n"
            "Sugerencia: usa consulta masiva o las fórmulas en Excel para consultar la DIAN."
        )
    oSugerencias = {
        "usar_bd": "Los datos parecen válidos; las fórmulas usarán la base sin llamar a la DIAN.",
        "reconsultar_dian": "El registro falló antes; al consultar de nuevo se intentará la DIAN.",
        "revisar_manual": "Revisa el nombre. Si está mal, elimina el NIT de la BD y vuelve a consultar.",
        "no_en_bd": "Consulta la DIAN para crear el registro.",
    }
    oClave = pInfo.get("recomendacion") or "revisar_manual"
    oNitBase = pInfo.get("nit") or ""
    oDv = FormatearDvSalida(pInfo.get("dv"))
    return (
        f"NIT en base (sin DV): {oNitBase}\n"
        f"Dígito de verificación: {oDv}\n"
        f"Razón social / nombre: {pInfo.get('razon_social') or '(vacío)'}\n"
        f"Estado: {pInfo.get('estado') or '(sin estado)'}\n"
        f"Fecha consulta: {pInfo.get('fecha_modificacion') or '(sin fecha)'}\n\n"
        f"Sugerencia: {oSugerencias.get(oClave, oSugerencias['revisar_manual'])}"
    )

# Función para eliminar un NIT de la base (permite consultar de nuevo desde cero)

def EliminarTerceroDeBd(pNit):
    InicializarDb()
    oNitBase = NitSinDv(pNit)
    if not EsNitValido(oNitBase):
        raise ValueError(f"NIT inválido: {pNit}")
    oClaves = ClavesNitParaBusqueda(pNit)
    oFilas = 0
    oConexion = ConectarDb()
    try:
        for oClave in oClaves:
            oCursor = oConexion.execute("DELETE FROM terceros WHERE nit = ?", (oClave,))
            oFilas += oCursor.rowcount if oCursor.rowcount else 0
        oConexion.commit()
    finally:
        oConexion.close()
    return {"nit_base": oNitBase, "filas_eliminadas": oFilas, "claves": oClaves}

# Función para cambiar el NIT guardado (mismo registro; recalcula DV)

def CambiarNitEnBd(pNitAnterior, pNitNuevo):
    InicializarDb()
    oAnterior = SoloDigitosNit(pNitAnterior)
    oNuevo = SoloDigitosNit(pNitNuevo)
    if not EsNitValido(oAnterior):
        raise ValueError(f"NIT actual inválido: {pNitAnterior}")
    if not EsNitValido(oNuevo):
        raise ValueError(f"NIT nuevo inválido: {pNitNuevo}")
    if oAnterior == oNuevo:
        return {
            "nit_anterior": oAnterior,
            "nit_nuevo": oNuevo,
            "actualizado": False,
            "mensaje": MensajeEdicionNitSinCambio(pNitAnterior, pNitNuevo),
        }
    oClavesViejas = ClavesNitParaBusqueda(pNitAnterior)
    oConexion = ConectarDb()
    try:
        oFila = None
        oClaveEncontrada = None
        for oClave in oClavesViejas:
            oFila = oConexion.execute(
                """
                SELECT nit, dv, razon_social, estado, fecha_creacion, fecha_modificacion
                FROM terceros
                WHERE nit = ?
                """,
                (oClave,),
            ).fetchone()
            if oFila:
                oClaveEncontrada = oClave
                break
        if not oFila or not oClaveEncontrada:
            raise ValueError(f"No hay registro en la BD para el NIT {oAnterior}")
        for (oNitFila,) in oConexion.execute("SELECT nit FROM terceros").fetchall():
            if not oNitFila:
                continue
            if SoloDigitosNit(oNitFila) == oNuevo and SoloDigitosNit(oNitFila) not in {
                SoloDigitosNit(oC) for oC in oClavesViejas
            }:
                raise ValueError(f"Ya existe otro registro con el NIT {oNuevo}")
        oDvNuevo = CalcularDvNit(oNuevo)
        oAhora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        oConexion.execute(
            """
            UPDATE terceros
            SET nit = ?, dv = ?, fecha_modificacion = ?
            WHERE nit = ?
            """,
            (oNuevo, oDvNuevo, oAhora, oClaveEncontrada),
        )
        for oClave in oClavesViejas:
            if oClave != oClaveEncontrada:
                oConexion.execute("DELETE FROM terceros WHERE nit = ?", (oClave,))
        oConexion.commit()
    finally:
        oConexion.close()
    EliminarClavesDuplicadasTercero(oNuevo, oNuevo)
    return {
        "nit_anterior": oAnterior,
        "nit_nuevo": oNuevo,
        "actualizado": True,
        "dv": oDvNuevo,
    }

# Función para consultar un NIT en la base de datos (menú consola / ventana)

def ConsultarNitEnBaseDatos(pNit=None):
    if pNit is None:
        oNit = input("NIT a consultar en la base de datos: ").strip()
    else:
        oNit = str(pNit).strip()
    if not oNit:
        print("No ingresaste un NIT.")
        return
    oInfo = ConsultarEstadoTerceroEnBd(oNit)
    print()
    print(FormatearTextoEstadoBd(oInfo))
    print()

# Función para eliminar un NIT de la base de datos (menú consola / ventana)

def EliminarNitDeBaseDatos(pNit=None):
    if pNit is None:
        oNit = input("NIT a eliminar de la base de datos: ").strip()
    else:
        oNit = str(pNit).strip()
    if not oNit:
        print("No ingresaste un NIT.")
        return
    oConfirmar = input(
        f"¿Eliminar de la BD el NIT {oNit} (y claves equivalentes)? [s/N]: "
    ).strip()
    if oConfirmar.lower() not in ("s", "si", "sí", "y", "yes"):
        print("Cancelado.")
        return
    try:
        oResultado = EliminarTerceroDeBd(oNit)
    except ValueError as oError:
        print(oError)
        return
    if oResultado["filas_eliminadas"] == 0:
        print(f"No había registros en la BD para {oNit}.")
        return
    print(
        f"Eliminado(s) {oResultado['filas_eliminadas']} registro(s) "
        f"(NIT base {oResultado['nit_base']}). Ya puedes consultar de nuevo en la DIAN."
    )

# Función para validar si el tercero en BD tiene datos utilizables

def TerceroEnBdListo(pTercero):
    if not pTercero:
        return False
    if pTercero["estado"] != "ok":
        return False
    return bool(LimpiarRazonSocial(pTercero.get("razon_social") or "").strip())

# Función para quitar filas duplicadas (mismo tercero con/sin DV en la clave nit)

def EliminarClavesDuplicadasTercero(pNitCanonico, pNitReferencia=None):
    oCanon = NitSinDv(pNitCanonico)
    oBorrar = set()
    if pNitReferencia is not None:
        for oClave in ClavesNitParaBusqueda(pNitReferencia):
            if oClave != oCanon:
                oBorrar.add(oClave)
    oConexion = ConectarDb()
    try:
        for (oNitFila,) in oConexion.execute("SELECT nit FROM terceros").fetchall():
            if not oNitFila or oNitFila == oCanon:
                continue
            if NitSinDv(oNitFila) == oCanon:
                oBorrar.add(oNitFila)
        for oClave in oBorrar:
            oConexion.execute("DELETE FROM terceros WHERE nit = ?", (oClave,))
        oConexion.commit()
    finally:
        oConexion.close()

# Función para ubicar ReemplazarCaracteresEspeciales.txt en la raíz del proyecto

def RutaArchivoCaracteresMalos():
    return oArchivoReemplazarCaracteres

# Función para leer pares malo=bueno desde ReemplazarCaracteresEspeciales.txt

def CargarReemplazosCaracteresMalos():
    global _oCacheReemplazosCaracteres, _oCacheReemplazosCaracteresMtime
    oRuta = RutaArchivoCaracteresMalos()
    oMtime = oRuta.stat().st_mtime if oRuta.is_file() else None
    if _oCacheReemplazosCaracteres is not None and oMtime == _oCacheReemplazosCaracteresMtime:
        return _oCacheReemplazosCaracteres
    oPares = []
    if oRuta.is_file():
        try:
            oTexto = oRuta.read_text(encoding="utf-8")
        except OSError:
            oTexto = ""
        for oLinea in oTexto.splitlines():
            oLinea = oLinea.strip()
            if not oLinea or oLinea.startswith("#"):
                continue
            if "=" not in oLinea:
                continue
            oMalo, oBueno = oLinea.split("=", 1)
            oMalo = oMalo.strip()
            if oMalo:
                oPares.append((oMalo, oBueno))
    oPares.sort(key=lambda pItem: len(pItem[0]), reverse=True)
    _oCacheReemplazosCaracteres = oPares
    _oCacheReemplazosCaracteresMtime = oMtime
    return oPares

# Función para corregir entidades HTML u otros caracteres en la razón social

def LimpiarRazonSocial(pTexto):
    if not pTexto:
        return ""
    oTexto = str(pTexto)
    for oMalo, oBueno in CargarReemplazosCaracteresMalos():
        oTexto = oTexto.replace(oMalo, oBueno)
    return oTexto

# Función para formatear el DV como número entero en la salida TSV (incluye DV 0)

def FormatearDvSalida(pDv):
    if pDv is None:
        return ""
    oTexto = str(pDv).strip()
    if not oTexto:
        return ""
    if oTexto.isdigit():
        return str(int(oTexto))
    return oTexto

# Función para formatear salida TSV para Excel (dígito de verificación, razón social)

def FormatearLineaTercero(pTercero):
    oRazon = LimpiarRazonSocial(pTercero.get("razon_social") or "")
    oRazon = oRazon.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return "\t".join([FormatearDvSalida(pTercero.get("dv")), oRazon])

# Función para imprimir un tercero en formato para la macro de Excel

def ImprimirLineaTercero(pTercero):
    print(FormatearLineaTercero(pTercero))

# Clave NIT tal como la usa Excel (solo dígitos de la celda)

def ClaveNitExcel(pNit):
    return "".join(oCar for oCar in str(pNit) if oCar.isdigit())

# Línea TSV para precarga en lote (clave NIT + DV + razón social)

def FormatearLineaTerceroLote(pNitEntrada, pTercero):
    oRazon = LimpiarRazonSocial(pTercero.get("razon_social") or "")
    oRazon = oRazon.replace("\t", " ").replace("\r", " ").replace("\n", " ")
    return "\t".join([ClaveNitExcel(pNitEntrada), FormatearDvSalida(pTercero.get("dv")), oRazon])

# Varios NIT en un solo proceso Python (menos arranques desde Excel)

def ObtenerTercerosLote(pListaNits):
    InicializarDb()
    oLineas = []
    for oNit in pListaNits:
        oTexto = str(oNit).strip()
        if not oTexto:
            continue
        try:
            oResultado = ObtenerTercero(oTexto)
        except Exception:
            oResultado = {"dv": "", "razon_social": ""}
        oLineas.append(FormatearLineaTerceroLote(oTexto, oResultado))
    return "\n".join(oLineas)

# Función para generar marca de fecha y hora en archivos de instalación

def GenerarMarcaFechaHora():
    return datetime.now().strftime("%Y%m%d_%H%M%S")

# Función para ruta del .xlsm con macro: YYYYMMDD_HHMMSS_nombreOriginal.xlsm (misma carpeta del libro)

def RutaXlsmInstalacion(pRutaOrigen, pMarca):
    oRuta = Path(pRutaOrigen).resolve()
    return oRuta.parent / f"{pMarca}_{oRuta.stem}.xlsm"

# Función para crear copia de respaldo del libro de Excel antes de instalar la macro
# Nombre en BK/: igual al archivo original (ej. Test.xlsx)

def CrearRespaldoExcel(pRutaArchivo):
    oRuta = Path(pRutaArchivo).resolve()
    if not oRuta.is_file():
        raise FileNotFoundError(f"No existe el archivo: {oRuta}")
    oDirectorioBk.mkdir(parents=True, exist_ok=True)
    oRespaldo = oDirectorioBk / oRuta.name
    shutil.copy2(oRuta, oRespaldo)
    return oRespaldo

# Función para leer el código VBA de la macro con la ruta del script Python

def ObtenerCodigoVbaMacro():
    oPlantilla = oArchivoBasMacro.read_text(encoding="utf-8")
    oCodigo = AplicarMarcadoresPlantillaVba(oPlantilla)
    oLineas = [
        oLinea
        for oLinea in oCodigo.splitlines()
        if not oLinea.startswith("Attribute VB_Name")
    ]
    return "\r\n".join(oLineas)

# Función para generar un .bas temporal para importar en Excel manualmente (no queda en App/)

def ExportarBasParaImportacion():
    oPlantilla = oArchivoBasMacro.read_text(encoding="utf-8")
    oCodigo = AplicarMarcadoresPlantillaVba(oPlantilla)
    oDestino = Path(tempfile.gettempdir()) / oNombreBasImportacionTemp
    oDestino.write_text(oCodigo, encoding="utf-8")
    return oDestino

# Función para comprobar si Python está disponible en la ruta del sistema

def PythonEnPath():
    return shutil.which("python") is not None

def EsErrorExcelSinConfianzaVba(pTexto):
    oTexto = (pTexto or "").lower()
    return any(
        oMarca in oTexto
        for oMarca in (
            "proyecto de visual basic",
            "visual basic",
            "not trusted",
            "programmatic access",
            "acceso al proyecto",
            "modelo de objetos",
        )
    )

def TextoAyudaConfianzaVba(pRutaBas=None):
    oLineas = [
        "Excel bloquea la instalación automática de la macro.",
        "",
        "Activa en Excel:",
        "«Confiar en el acceso al modelo de objetos de proyectos de VBA».",
        "",
        "Pasos:",
    ]
    for oIndice, oPaso in enumerate(oPasosConfianzaVba, start=1):
        oLineas.append(f"{oIndice}. {oPaso}")
    if pRutaBas:
        oLineas.extend(
            [
                "",
                "Alternativa: Alt+F11 → Archivo → Importar →",
                str(pRutaBas),
            ]
        )
    return "\n".join(oLineas)

def MostrarDialogoConfianzaVba(pParent=None, pRutaBas=None):
    from tkinter import messagebox

    messagebox.showwarning(
        "Instalar macro — configurar Excel",
        TextoAyudaConfianzaVba(pRutaBas),
        parent=pParent,
    )

def ResultadoInstalacionMacroVbaNoConfiable(pTitulo=None, pRutaBas=None):
    oBas = pRutaBas or str(ExportarBasParaImportacion())
    return {
        "ok": False,
        "codigo": "vba_trust",
        "titulo": pTitulo or "",
        "bas": oBas,
    }

# Función para comprobar si Excel permite acceso programático al proyecto VBA

def ExcelPermiteAccesoVba():
    try:
        import win32com.client
    except ImportError:
        return False, "pywin32"
    oExcel = None
    oLibro = None
    try:
        oExcel = win32com.client.Dispatch("Excel.Application")
        oExcel.Visible = False
        oExcel.DisplayAlerts = False
        oLibro = oExcel.Workbooks.Add()
        _ = oLibro.VBProject.VBComponents.Count
        return True, None
    except Exception as oError:
        oTexto = str(oError)
        if EsErrorExcelSinConfianzaVba(oTexto):
            return False, "vba_trust"
        return False, oTexto
    finally:
        if oLibro is not None:
            oLibro.Close(SaveChanges=False)
        if oExcel is not None:
            oExcel.Quit()

# Función para reunir lo que falta antes o después de instalar la macro

def RecopilarFaltantesMacro(pRutaArchivo=None, pSoloVerificarLibro=False):
    oFaltantes = []

    if not PythonEnPath():
        oFaltantes.append(
            {
                "codigo": "python_path",
                "titulo": "Python no está en el PATH (la macro no podrá llamar al script).",
                "pasos": [
                    "Instala Python desde python.org marcando «Add python.exe to PATH».",
                    "O en terminal verifica: python --version",
                ],
            }
        )

    if not oRutaScriptPy.is_file():
        oFaltantes.append(
            {
                "codigo": "script_py",
                "titulo": f"No se encuentra ConsultaTerceros.py en {oRutaScriptPy}.",
                "pasos": [
                    f"Revisa DIAN_CARPETA_APP en {RutaArchivoEnv()} "
                    "(carpeta del proyecto o su subcarpeta App, con ConsultaTerceros.py)."
                ],
            }
        )

    if not oArchivoBasMacro.is_file():
        oFaltantes.append(
            {
                "codigo": "bas_plantilla",
                "titulo": f"Falta la plantilla {oArchivoBasMacro.name}.",
                "pasos": [f"Restaura consultar_tercero.bas en la carpeta {oDirectorioVbs}."],
            }
        )

    try:
        import win32com.client  # noqa: F401
    except ImportError:
        oFaltantes.append(
            {
                "codigo": "pywin32",
                "titulo": "No está instalado pywin32 (instalación automática en Excel).",
                "pasos": ["En terminal ejecuta: python -m pip install pywin32"],
            }
        )

    if not pSoloVerificarLibro:
        oPermite, oMotivo = ExcelPermiteAccesoVba()
        if not oPermite:
            if oMotivo == "pywin32":
                pass
            elif oMotivo == "vba_trust":
                oFaltantes.append(
                    {
                        "codigo": "vba_trust",
                        "titulo": "Excel bloquea incrustar el .bas por programación (acceso VBA no confiable).",
                        "pasos": list(oPasosConfianzaVba),
                    }
                )
            else:
                oFaltantes.append(
                    {
                        "codigo": "excel_vba",
                        "titulo": f"Excel no permitió abrir el proyecto VBA: {oMotivo}",
                        "pasos": list(oPasosConfianzaVba),
                    }
                )

    if pRutaArchivo:
        oRuta = Path(pRutaArchivo).resolve()
        if not oRuta.is_file():
            oFaltantes.append(
                {
                    "codigo": "archivo",
                    "titulo": f"No existe el archivo: {oRuta}",
                    "pasos": ["Comprueba la ruta que escribiste en la opción 1."],
                }
            )
        elif oRuta.suffix.lower() not in (".xlsx", ".xlsm", ".xls"):
            oFaltantes.append(
                {
                    "codigo": "extension",
                    "titulo": "El archivo no es un Excel válido (.xlsx, .xlsm o .xls).",
                    "pasos": ["Indica la ruta completa del libro de Excel."],
                }
            )
        else:
            if pSoloVerificarLibro:
                oLibroMacros = BuscarLibroConMacros(oRuta)
                if oRuta.suffix.lower() == ".xlsx" and not oLibroMacros:
                    oFaltantes.append(
                        {
                            "codigo": "solo_xlsx",
                            "titulo": "Solo tienes .xlsx: las macros no funcionan en ese formato.",
                            "pasos": [
                                "Instala la macro (opción 1); si falla, importa el .bas temporal que se genera.",
                                "Se generará un .xlsm con fecha, hora y nombre original (ej. 20260412_161530_Test.xlsm).",
                            ]
                            + list(oPasosMacrosHabilitadas),
                        }
                    )
                elif oRuta.suffix.lower() == ".xlsx" and oLibroMacros:
                    oFaltantes.append(
                        {
                            "codigo": "abrir_xlsm",
                            "titulo": f"Debes trabajar en {oLibroMacros.name}, no en el .xlsx.",
                            "pasos": [
                                f"Cierra {oRuta.name} y abre: {oLibroMacros}",
                            ],
                        }
                    )
                oLibro = oLibroMacros if oLibroMacros and oRuta.suffix.lower() == ".xlsx" else oRuta
                if oLibro.is_file() and oLibro.suffix.lower() in (".xlsm", ".xls") and not LibroTieneMacros(oLibro):
                    oFaltantes.append(
                        {
                            "codigo": "sin_vba",
                            "titulo": f"{oLibro.name} no contiene la macro consultar_tercero.",
                            "pasos": [
                                "Ejecuta opción 1 con acceso VBA confiable, o importa el .bas temporal indicado al fallar.",
                            ],
                        }
                    )

    return oFaltantes

# Función para mostrar en rojo los faltantes y los pasos para corregirlos

def MostrarFaltantesMacro(pFaltantes):
    if not pFaltantes:
        ImprimirVerde("No se detectaron bloqueos para la instalación o uso de la macro.")
        return False
    ImprimirRojo("")
    ImprimirRojo("=== FALTA CONFIGURAR / CORREGIR ===")
    for oIndice, oItem in enumerate(pFaltantes, start=1):
        ImprimirRojo(f"{oIndice}. {oItem['titulo']}")
        for oPaso in oItem["pasos"]:
            ImprimirRojo(f"   → {oPaso}")
    ImprimirRojo("")
    return True

# Función para localizar un .xlsm con macros generado desde el mismo libro base

def BuscarLibroConMacros(pRutaOrigen):
    oRuta = Path(pRutaOrigen).resolve()
    oCandidatos = []
    oLegacy = oRuta.with_suffix(".xlsm")
    if oLegacy.is_file():
        oCandidatos.append(oLegacy)
    oCandidatos.extend(oRuta.parent.glob(f"*_{oRuta.stem}.xlsm"))
    oVistos = set()
    oUnicos = []
    for oArchivo in oCandidatos:
        oClave = oArchivo.resolve()
        if oClave in oVistos:
            continue
        oVistos.add(oClave)
        oUnicos.append(oArchivo)
    for oArchivo in sorted(oUnicos, key=lambda p: p.stat().st_mtime, reverse=True):
        if LibroTieneMacros(oArchivo):
            return oArchivo
    return None

# Función para comprobar si un libro tiene macros VBA embebidas

def LibroTieneMacros(pRutaArchivo):
    oRuta = Path(pRutaArchivo).resolve()
    if oRuta.suffix.lower() not in (".xlsm", ".xlam", ".xls"):
        return False
    if not oRuta.is_file():
        return False
    with zipfile.ZipFile(oRuta) as oZip:
        return any("vbaProject.bin" in oNombre for oNombre in oZip.namelist())

# Función para informar si la instalación en el libro quedó lista (OK verde o pasos en rojo)

def InformarResultadoInstalacionMacro(pRutaArchivo):
    oFaltantes = RecopilarFaltantesMacro(pRutaArchivo, pSoloVerificarLibro=True)
    if MostrarFaltantesMacro(oFaltantes):
        for oItem in oFaltantes:
            RegistrarError(oItem["titulo"], "Verificar macro")
        oBas = ExportarBasParaImportacion()
        ImprimirAmarillo(f"Módulo para importar manualmente: {oBas}")
        MostrarInstalacionManual(oBas)
        return False
    ImprimirVerde(f"OK — Macro instalada. Abre este archivo: {Path(pRutaArchivo).resolve()}")
    ImprimirVerde(
        "En Excel (NIT en A): =consultar_tercero(A2) rellena DV y razón social a la derecha; "
        "o =consultar_tercero_dv(A2) y =consultar_tercero_razon(A2) en columnas separadas"
    )
    ImprimirVerde("El .xlsx original no se modifica; usa siempre el .xlsm con fecha y hora en el nombre.")
    return True

# Función para mostrar pasos de instalación manual cuando Excel bloquea el acceso VBA

def MostrarInstalacionManual(pRutaBas):
    ImprimirAmarillo("")
    ImprimirAmarillo("--- Instalación manual del módulo .bas ---")
    oPasos = [
        f"Alt + F11 → Archivo → Importar archivo → {pRutaBas}",
        "Archivo → Guardar como → Libro habilitado para macros (.xlsm)",
        "Nombre sugerido: YYYYMMDD_HHMMSS_nombreOriginal.xlsm (fecha, hora y nombre del libro).",
        "Cierra y abre ese .xlsm; habilita contenido si Excel lo pide.",
        "Una fórmula: =consultar_tercero(A1) (DV + razón social) | "
        "O dos: =consultar_tercero_dv(A1) y =consultar_tercero_razon(A1)",
    ]
    for oPaso in oPasos:
        ImprimirAmarillo(f"  → {oPaso}")

# Función para quitar el módulo de macro previo del libro si existe

def QuitarModuloTerceros(oLibro):
    oProyecto = oLibro.VBProject
    for oIndice in range(oProyecto.VBComponents.Count, 0, -1):
        oComponente = oProyecto.VBComponents(oIndice)
        if oComponente.Name == "ModuloTercerosDIAN":
            oProyecto.VBComponents.Remove(oComponente)
            break

# Función para instalar la macro consultar_tercero en un archivo de Excel

def InstalarMacroEnArchivo(pRutaArchivo=None):
    HabilitarColorConsola()

    if not pRutaArchivo:
        pRutaArchivo = input("Ruta del archivo Excel (.xlsx o .xlsm): ").strip().strip('"')

    NotificarProgreso("Verificando requisitos y el archivo de Excel...")
    oFaltantes = RecopilarFaltantesMacro(pRutaArchivo, pSoloVerificarLibro=False)
    oCodigos = {oItem["codigo"] for oItem in oFaltantes}
    if oFaltantes:
        MostrarFaltantesMacro(oFaltantes)

    if "archivo" in oCodigos or "extension" in oCodigos:
        for oItem in oFaltantes:
            RegistrarError(oItem["titulo"], "Instalar macro")
        return False

    if "vba_trust" in oCodigos or "pywin32" in oCodigos or "script_py" in oCodigos or "bas_plantilla" in oCodigos:
        oBasListo = ExportarBasParaImportacion()
        oItemVba = next((oI for oI in oFaltantes if oI.get("codigo") == "vba_trust"), None)
        oTitulo = oItemVba["titulo"] if oItemVba else ""
        if oItemVba:
            MostrarFaltantesMacro([oItemVba])
            RegistrarLog(oTitulo, "Instalar macro", "AVISO")
        else:
            for oItem in oFaltantes:
                RegistrarError(oItem["titulo"], "Instalar macro")
        ImprimirAmarillo(TextoAyudaConfianzaVba(oBasListo))
        MostrarInstalacionManual(oBasListo)
        if "vba_trust" in oCodigos:
            return ResultadoInstalacionMacroVbaNoConfiable(oTitulo, oBasListo)
        return False

    if "python_path" in oCodigos:
        return False

    oRuta = Path(pRutaArchivo).resolve()

    try:
        import win32com.client
    except ImportError:
        return False

    oMarca = GenerarMarcaFechaHora()

    try:
        NotificarProgreso("Creando respaldo en la carpeta BK...")
        oRespaldo = CrearRespaldoExcel(oRuta)
    except OSError as oError:
        oMensaje = f"No se pudo crear el respaldo: {oError}"
        print(oMensaje)
        RegistrarError(oMensaje, "Instalar macro")
        return False

    NotificarProgreso(f"Respaldo creado: {oRespaldo}")
    print(
        "Se modificará el archivo con Excel. El riesgo de daño es bajo con respaldo, "
        "pero si se corta la luz o Excel falla, restaura desde la copia con fecha."
    )

    oExcel = None
    oLibro = None
    try:
        NotificarProgreso("Abriendo Excel (puede tardar unos segundos)...")
        oExcel = win32com.client.Dispatch("Excel.Application")
        oExcel.Visible = False
        oExcel.DisplayAlerts = False
        NotificarProgreso("Cargando el libro seleccionado...")
        oLibro = oExcel.Workbooks.Open(str(oRuta))
        NotificarProgreso("Agregando macro consultar_tercero al proyecto VBA...")
        QuitarModuloTerceros(oLibro)
        oModulo = oLibro.VBProject.VBComponents.Add(1)
        oModulo.Name = "ModuloTercerosDIAN"
        oModulo.CodeModule.AddFromString(ObtenerCodigoVbaMacro())

        oRutaSalida = RutaXlsmInstalacion(oRuta, oMarca)

        NotificarProgreso(f"Guardando {oRutaSalida.name} con macros...")
        if oRutaSalida.exists():
            oRutaSalida.unlink()
        oLibro.SaveAs(str(oRutaSalida), FileFormat=52)

        NotificarProgreso("Comprobando que la macro quedó instalada...")
        return InformarResultadoInstalacionMacro(str(oRutaSalida))
    except Exception as oError:
        oTexto = str(oError)
        oBasListo = ExportarBasParaImportacion()
        if EsErrorExcelSinConfianzaVba(oTexto):
            oTitulo = "Excel bloqueó incrustar el .bas durante el guardado."
            MostrarFaltantesMacro(
                [
                    {
                        "codigo": "vba_trust",
                        "titulo": oTitulo,
                        "pasos": list(oPasosConfianzaVba),
                    }
                ]
            )
            ImprimirAmarillo(TextoAyudaConfianzaVba(oBasListo))
            MostrarInstalacionManual(oBasListo)
            ImprimirAmarillo(f"Respaldo del libro: {oRespaldo}")
            RegistrarLog(oTitulo, "Instalar macro", "AVISO")
            return ResultadoInstalacionMacroVbaNoConfiable(oTitulo, oBasListo)
        ImprimirRojo(f"No se pudo instalar la macro: {oError}")
        ImprimirAmarillo(f"Módulo para importar manualmente: {oBasListo}")
        MostrarInstalacionManual(oBasListo)
        ImprimirAmarillo(f"Respaldo del libro: {oRespaldo}")
        RegistrarError(f"{oError}\n{traceback.format_exc()}", "Instalar macro")
        return False
    finally:
        if oLibro is not None:
            oLibro.Close(SaveChanges=False)
        if oExcel is not None:
            oExcel.Quit()

# Función para mostrar el menú principal al ejecutar el script sin argumentos

def MostrarMenu():
    HabilitarColorConsola()
    while True:
        print()
        print("=== Herramientas DIAN — Consulta terceros ===")
        print("1. Instalar macro en archivo")
        print("2. Consulta masiva")
        print("3. Consultar NIT en la base de datos")
        print("4. Eliminar NIT de la base de datos (volver a consultar)")
        print("0. Salir")
        oOpcion = input("Opción: ").strip()
        if oOpcion == "1":
            InstalarMacroEnArchivo()
        elif oOpcion == "2":
            ProcesarConsultasMasivas()
        elif oOpcion == "3":
            ConsultarNitEnBaseDatos()
        elif oOpcion == "4":
            EliminarNitDeBaseDatos()
        elif oOpcion == "0":
            break
        else:
            print("Opción no válida.")

# Función para quitar códigos de color ANSI del texto mostrado en la ventana

def LimpiarAnsi(pTexto):
    return re.sub(r"\033\[[0-9;]*m", "", pTexto)

# Función para ejecutar una acción capturando la salida de consola (modo ventana)

def EjecutarCapturandoSalida(pFuncion, *pArgs):
    oBuffer = io.StringIO()
    with contextlib.redirect_stdout(oBuffer), contextlib.redirect_stderr(oBuffer):
        oResultado = pFuncion(*pArgs)
    return oResultado, oBuffer.getvalue()

# Función para convertir un dibujo ASCII en coordenadas de píxeles (iconos GUI)

def _PixelesDesdePatron(pFilas, pCarPixel="X"):
    oPixeles = set()
    for oY, oFila in enumerate(pFilas):
        for oX, oCar in enumerate(oFila):
            if oCar == pCarPixel:
                oPixeles.add((oX, oY))
    return oPixeles

# Función para crear un PhotoImage PPM (icono pequeño para botones tkinter)

def _PpmIconoGui(pVentana, pTam, pRgbFondo, pRgbFrente, pPixeles):
    import tkinter as tk

    oDatos = bytearray()
    for oY in range(pTam):
        for oX in range(pTam):
            if (oX, oY) in pPixeles:
                oDatos.extend(pRgbFrente)
            else:
                oDatos.extend(pRgbFondo)
    oHeader = f"P6\n{pTam} {pTam}\n255\n".encode()
    return tk.PhotoImage(
        data=oHeader + bytes(oDatos),
        format="ppm",
        master=pVentana,
    )

# Función para generar iconos de la barra de botones (mantener referencias vivas en la ventana)

def CrearIconosBotonesGui(pVentana):
    import tkinter as tk

    oTam = 16
    oBlanco = (255, 255, 255)
    oPatrones = {
        "instalar": (
            (33, 115, 70),
            _PixelesDesdePatron(
                [
                    "....XXXXXXX.....",
                    "....X.......X...",
                    "....XXXXXXX.....",
                    "....X.......X...",
                    "....XXXXXXX.....",
                    "................",
                    "..XXXXXXXXXXX...",
                    "..X.........X...",
                    "..X.........X...",
                    "..XXXXXXXXXXX...",
                ]
            ),
        ),
        "masiva": (
            (0, 102, 170),
            _PixelesDesdePatron(
                [
                    "................",
                    "..XXXXXXXXXXXX..",
                    "................",
                    "..XXXXXXXXXXXX..",
                    "................",
                    "..XXXXXXXXXXXX..",
                    "................",
                    "..XXXXXXXXXXXX..",
                    "................",
                ]
            ),
        ),
        "reconsultar": (
            (200, 110, 15),
            _PixelesDesdePatron(
                [
                    ".....XXXX.......",
                    "..XXX....XXX....",
                    ".XX........XX...",
                    ".X..........X...",
                    ".....XXXX.......",
                    ".......XXXX.....",
                    "...XX........XX.",
                    "...XX........XX.",
                    "....XXX....XXX..",
                    ".......XXXX.....",
                ]
            ),
        ),
        "borrar": (
            (183, 45, 45),
            _PixelesDesdePatron(
                [
                    "....XXXXXX......",
                    "...XXXXXXXX.....",
                    "...XX....XX.....",
                    "...XX....XX.....",
                    "...XX....XX.....",
                    "...XXXXXXXX.....",
                    "....XX..XX......",
                    ".....XXXX.......",
                    "................",
                ]
            ),
        ),
        "salir": (
            (70, 70, 70),
            _PixelesDesdePatron(
                [
                    "................",
                    "..XX........XX..",
                    "...XX......XX...",
                    "....XX....XX....",
                    ".....XX..XX.....",
                    ".....XX..XX.....",
                    "....XX....XX....",
                    "...XX......XX...",
                    "..XX........XX..",
                    "................",
                ]
            ),
        ),
        "limpiar": (
            (100, 100, 100),
            _PixelesDesdePatron(
                [
                    "................",
                    ".......XX.......",
                    "......XXXX......",
                    ".....XXXXXX.....",
                    "....XXXXXXXX....",
                    "...XXXXXXXXXX...",
                    "..XXXXXXXXXXXX..",
                    "................",
                ]
            ),
        ),
        "actualizar": (
            (200, 110, 15),
            _PixelesDesdePatron(
                [
                    ".....XXXX.......",
                    "..XXX....XXX....",
                    ".XX........XX...",
                    ".X..........X...",
                    ".....XXXX.......",
                    ".......XXXX.....",
                    "...XX........XX.",
                    "...XX........XX.",
                    "....XXX....XXX..",
                    ".......XXXX.....",
                ]
            ),
        ),
        "editar": (
            (0, 102, 170),
            _PixelesDesdePatron(
                [
                    "........XXXX....",
                    "......XX....XX..",
                    "....XX........X.",
                    "...X..........X.",
                    "..X...........X.",
                    ".X............X.",
                    "X.............X.",
                    "X.............X.",
                    "..XXXXXXXXXXXX..",
                    "................",
                ]
            ),
        ),
        "detalle": (
            (92, 92, 92),
            _PixelesDesdePatron(
                [
                    "......XXXX......",
                    ".....XXXXXX.....",
                    "....XX....XX....",
                    "....XX....XX....",
                    "....XX....XX....",
                    ".....XXXXXX.....",
                    "......XXXX......",
                    "................",
                    "....XXXXXXXX....",
                    "................",
                ]
            ),
        ),
    }
    oIconos = {}
    oReferencias = []
    for oNombre, (oRgbFondo, oPixeles) in oPatrones.items():
        oFondo = (
            min(255, oRgbFondo[0] + 40),
            min(255, oRgbFondo[1] + 40),
            min(255, oRgbFondo[2] + 40),
        )
        oImg = _PpmIconoGui(pVentana, oTam, oFondo, oBlanco, oPixeles)
        oIconos[oNombre] = oImg
        oReferencias.append(oImg)
    return oIconos, oReferencias

def _AreaTrabajoPantallaTk():
    if sys.platform != "win32":
        return None
    try:
        import ctypes

        class _Rect(ctypes.Structure):
            _fields_ = [
                ("left", ctypes.c_long),
                ("top", ctypes.c_long),
                ("right", ctypes.c_long),
                ("bottom", ctypes.c_long),
            ]

        oRect = _Rect()
        if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(oRect), 0):
            return (oRect.left, oRect.top, oRect.right, oRect.bottom)
    except (AttributeError, OSError, ValueError):
        pass
    return None

def CentrarVentanaTk(pVentana, pAncho=None, pAlto=None):
    pVentana.update_idletasks()
    oAncho = (
        int(pAncho)
        if pAncho is not None
        else max(pVentana.winfo_width(), pVentana.winfo_reqwidth(), 1)
    )
    oAlto = (
        int(pAlto)
        if pAlto is not None
        else max(pVentana.winfo_height(), pVentana.winfo_reqheight(), 1)
    )
    oArea = _AreaTrabajoPantallaTk()
    if oArea:
        oIzq, oSup, oDer, oInf = oArea
        oX = oIzq + max(0, (oDer - oIzq - oAncho) // 2)
        oY = oSup + max(0, (oInf - oSup - oAlto) // 2)
        if oX + oAncho > oDer:
            oX = max(oIzq, oDer - oAncho)
        if oY + oAlto > oInf:
            oY = max(oSup, oInf - oAlto)
    else:
        oX = max(0, (pVentana.winfo_screenwidth() - oAncho) // 2)
        oY = max(0, (pVentana.winfo_screenheight() - oAlto) // 2)
    pVentana.geometry(f"{oAncho}x{oAlto}+{oX}+{oY}")

def EnfocarVentanaTk(pVentana):
    try:
        pVentana.update_idletasks()
        pVentana.deiconify()
        pVentana.lift()
        pVentana.attributes("-topmost", True)
        pVentana.after(250, lambda: pVentana.attributes("-topmost", False))
        pVentana.focus_force()
    except Exception:
        pass

def TextoVersionInstaladaGui():
    try:
        import actualizacion
    except ImportError:
        return "?"
    oVersion = actualizacion.VersionInstaladaLocal(oDirectorio, oDirectorioPs)
    return oVersion or "?"


def NombreEquipoGui():
    import os
    import socket

    oNombre = (os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "").strip()
    if oNombre:
        return oNombre
    try:
        return (socket.gethostname() or "?").strip()
    except OSError:
        return "?"


def TextoEtiquetaVersionInstaladaGui():
    return f"v{TextoVersionInstaladaGui()}"


def ActualizarCabeceraEquipoVersionGui(pEtiquetaEquipo, pEtiquetaVersion):
    pEtiquetaEquipo.configure(text=NombreEquipoGui())
    pEtiquetaVersion.configure(text=TextoEtiquetaVersionInstaladaGui())


def ReiniciarProcesoGuiTrasActualizacion():
    """Vuelve a lanzar la GUI para cargar el código recién descargado desde git."""
    import subprocess

    oScript = (oDirectorioApp / "ConsultaTerceros.py").resolve()
    oEjecutable = sys.executable
    if sys.platform == "win32":
        oPythonw = Path(oEjecutable).with_name("pythonw.exe")
        if oPythonw.is_file():
            oEjecutable = str(oPythonw)
    subprocess.Popen(
        [oEjecutable, str(oScript), "--gui"],
        cwd=str(oDirectorio),
    )
    sys.exit(0)

# Función para mostrar el menú en ventana sin consola CMD

def MostrarMenuGui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, simpledialog, ttk

    oAnchoVentana = 920
    oAltoVentana = 620
    oVentana = tk.Tk()
    try:
        from dian.reporte_errores import RegistrarVentanaIncidentes

        RegistrarVentanaIncidentes(oVentana)
    except Exception:
        pass
    oVentana.title("Herramientas DIAN — Consulta terceros")
    oVentana.minsize(560, 480)
    oVentana.geometry(f"{oAnchoVentana}x{oAltoVentana}")
    oVentana.withdraw()

    oMarcoDonacion = tk.Frame(oVentana, bg="#e8f5e9", bd=0, highlightthickness=0)
    oMarcoBannerContenido = tk.Frame(oMarcoDonacion, bg="#e8f5e9", bd=0, highlightthickness=0)
    oMarcoBannerContenido.pack(fill=tk.X, padx=14, pady=8)
    tk.Frame(oMarcoDonacion, height=1, bg="#a5d6a7", bd=0, highlightthickness=0).pack(fill=tk.X)

    oMarco = tk.Frame(oVentana, padx=12, pady=12)

    oNotebook = ttk.Notebook(oMarco)
    oNotebook.pack(fill=tk.BOTH, expand=True)
    oTabConsulta = tk.Frame(oNotebook)
    oTabBd = tk.Frame(oNotebook, padx=4, pady=4)
    oNotebook.add(oTabConsulta, text="Consulta")
    oNotebook.add(oTabBd, text="Base de datos")
    oCallbacksBd = {"refrescar": lambda: None}

    def _AnchoUtilBanner():
        oVentana.update_idletasks()
        return max(320, int(oVentana.winfo_width() or oAnchoVentana) - 28)

    oContenidoBannerActivo = {"datos": None}
    oPendienteBanner = {"datos": None, "after_id": None}

    def _VentanaPuedeMostrarBanner():
        try:
            return oVentana.state() != "withdrawn"
        except tk.TclError:
            return False

    def _BannerPareceVisible():
        try:
            if not oMarcoDonacion.winfo_ismapped():
                return False
            if oMarcoDonacion.winfo_height() <= 12:
                return False
            return bool(oMarcoBannerContenido.winfo_children())
        except tk.TclError:
            return False

    def _PintarBannerEnPantalla(pContenido):
        if not pContenido:
            return False
        if not _VentanaPuedeMostrarBanner():
            oPendienteBanner["datos"] = pContenido
            return False
        oVentana.update_idletasks()
        if not ConstruirBannerEnMarco(
            oMarcoBannerContenido, pContenido, _AnchoUtilBanner()
        ):
            return False
        oContenidoBannerActivo["datos"] = pContenido
        oPendienteBanner["datos"] = None
        oMarcoDonacion.lift()
        oVentana.update_idletasks()
        return _BannerPareceVisible()

    def _ProcesarBannerPendiente():
        oPendienteBanner["after_id"] = None
        oDatos = oPendienteBanner.get("datos") or oContenidoBannerActivo.get("datos")
        if not oDatos:
            return
        if _PintarBannerEnPantalla(oDatos):
            return
        if oPendienteBanner.get("datos"):
            oPendienteBanner["after_id"] = oVentana.after(250, _ProcesarBannerPendiente)

    def _MostrarBannerSiHayContenido(pContenido):
        if not pContenido:
            return False
        if _PintarBannerEnPantalla(pContenido):
            return True
        oPendienteBanner["datos"] = pContenido
        if not oPendienteBanner.get("after_id"):
            oPendienteBanner["after_id"] = oVentana.after(250, _ProcesarBannerPendiente)
        return False

    def _AsegurarBannerVisible():
        if _BannerPareceVisible():
            return True
        oDatos = oPendienteBanner.get("datos") or oContenidoBannerActivo.get("datos")
        if oDatos and _PintarBannerEnPantalla(oDatos):
            return True
        oRemoto = ObtenerBannerRemoto(
            oDirectorio, oDirectorioApp, pTimeout=12, pReintentos=4
        )
        if oRemoto and _PintarBannerEnPantalla(oRemoto):
            return True
        oUrl = UrlMensajeDonacion(oDirectorio, oDirectorioApp)
        if not oUrl:
            RegistrarLog(
                "Banner donación: falta DIAN_MENSAJE_DONACION_URL en .env",
                "Banner donación",
                "AVISO",
            )
        else:
            RegistrarLog(
                f"Banner donación: no se pudo cargar {oUrl}",
                "Banner donación",
                "AVISO",
            )
        ReiniciarProgramacionBanner(oVentana)
        ProgramarCargaBannerConReintentos(
            oVentana,
            _MostrarBannerSiHayContenido,
            oDirectorio,
            oDirectorioApp,
        )
        return _BannerPareceVisible()

    def _IniciarCargaBannerDonacion():
        ProgramarCargaBannerConReintentos(
            oVentana,
            _MostrarBannerSiHayContenido,
            oDirectorio,
            oDirectorioApp,
        )

    oVentana.bind("<Map>", lambda _e: _ReintentarBannerSiNoVisible(), add="+")

    def _ReintentarBannerSiNoVisible():
        if _BannerPareceVisible():
            return
        ReiniciarProgramacionBanner(oVentana)
        _ProcesarBannerPendiente()
        _IniciarCargaBannerDonacion()
        oVentana.after(400, _AsegurarBannerVisible)

    def _RevisionActualizacionAlInicioGui():
        from tkinter import messagebox

        oResultado = RevisarActualizacionAlInicio(pUsarVentana=True, pVentanaPadre=oVentana)
        if oResultado and oResultado.get("actualizado"):
            messagebox.showinfo(
                "Actualización",
                f"Versión v{oResultado.get('version', '')} instalada correctamente.\n\n"
                "Se reiniciará la ventana con la versión nueva.",
                parent=oVentana,
            )
            ReiniciarProcesoGuiTrasActualizacion()
            return
        ActualizarCabeceraEquipoVersionGui(oEtiquetaEquipo, oEtiquetaVersion)
        if oResultado and oResultado.get("motivo") == "error_git":
            oError = (oResultado.get("error") or "No se pudo descargar la actualización.").strip()
            messagebox.showwarning(
                "Actualización",
                f"No se pudo actualizar.\n\n{oError}\n\nSe continúa con la versión actual.",
                parent=oVentana,
            )
            _PreguntarContactoTrasErrorGui()
        if not oMarco.winfo_ismapped():
            oMarco.pack(fill=tk.BOTH, expand=True)
        CentrarVentanaTk(oVentana)
        oVentana.deiconify()
        EnfocarVentanaTk(oVentana)
        _ProcesarBannerPendiente()
        _AsegurarBannerVisible()
        oVentana.after(800, _AsegurarBannerVisible)
        oVentana.after(2500, _AsegurarBannerVisible)
        _ReintentarBannerSiNoVisible()

    oTitulo = tk.Label(oTabConsulta, text="Herramientas DIAN — Consulta terceros", font=("Segoe UI", 12, "bold"))
    oTitulo.pack(anchor=tk.W, pady=(0, 2))
    oMarcoCabeceraEquipo = tk.Frame(oTabConsulta)
    oMarcoCabeceraEquipo.pack(anchor=tk.W, pady=(0, 4))
    oEtiquetaEquipo = tk.Label(
        oMarcoCabeceraEquipo,
        text=NombreEquipoGui(),
        font=("Segoe UI", 9),
        fg="#555555",
    )
    oEtiquetaEquipo.pack(anchor=tk.W)
    oEtiquetaVersion = tk.Label(
        oMarcoCabeceraEquipo,
        text=TextoEtiquetaVersionInstaladaGui(),
        font=("Segoe UI", 9),
        fg="#555555",
    )
    oEtiquetaVersion.pack(anchor=tk.W)

    oEstado = tk.Label(oTabConsulta, text="", font=("Segoe UI", 10), fg="#333333")

    tk.Label(
        oTabConsulta,
        text="NIT para consulta masiva (uno por línea; se guardan en NITConsulta.txt):",
        font=("Segoe UI", 9),
    ).pack(anchor=tk.W, pady=(0, 4))

    oTextoNits = scrolledtext.ScrolledText(oTabConsulta, height=8, wrap=tk.NONE, font=("Consolas", 10))
    oTextoNits.pack(fill=tk.BOTH, expand=False, pady=(0, 8))
    oColorTextoNits = "#000000"
    oColorPlaceholderNits = "#888888"
    oMostrandoPlaceholderNits = False

    def MostrarPlaceholderNits():
        nonlocal oMostrandoPlaceholderNits
        oTextoNits.delete("1.0", tk.END)
        oTextoNits.insert(tk.END, oTextoPlaceholderNits)
        oTextoNits.configure(fg=oColorPlaceholderNits)
        oMostrandoPlaceholderNits = True

    def CargarCuadroNitsDesdeArchivo():
        nonlocal oMostrandoPlaceholderNits
        oTextoNits.delete("1.0", tk.END)
        oTexto = LeerTextoArchivoNits()
        if oTexto.strip():
            oTextoNits.insert(tk.END, oTexto)
            oTextoNits.configure(fg=oColorTextoNits)
            oMostrandoPlaceholderNits = False
        else:
            MostrarPlaceholderNits()

    def OnFocusInNits(_oEvento):
        nonlocal oMostrandoPlaceholderNits
        if oMostrandoPlaceholderNits:
            oTextoNits.delete("1.0", tk.END)
            oTextoNits.configure(fg=oColorTextoNits)
            oMostrandoPlaceholderNits = False

    def OnFocusOutNits(_oEvento):
        if not oTextoNits.get("1.0", tk.END).strip():
            MostrarPlaceholderNits()

    def ObtenerTextoNitsDelCuadro():
        if oMostrandoPlaceholderNits:
            return ""
        return oTextoNits.get("1.0", tk.END)

    oTextoNits.bind("<FocusIn>", OnFocusInNits)
    oTextoNits.bind("<FocusOut>", OnFocusOutNits)
    CargarCuadroNitsDesdeArchivo()

    from dian.fuentes_gui import (
        ConfigurarEstadoBotonGuiIcono,
        CrearBotonGuiConIcono,
        CrearFuenteIconosGui,
    )

    oFuenteIconosGui = CrearFuenteIconosGui(oVentana, oDirectorioApp)
    if oFuenteIconosGui is not None:
        oIconosGui, oRefsIconosGui = {}, []
        oVentana._fuente_iconos_gui = oFuenteIconosGui
    else:
        oIconosGui, oRefsIconosGui = CrearIconosBotonesGui(oVentana)
    oVentana._iconos_botones_gui = oRefsIconosGui

    oMarcoRegistro = tk.Frame(oTabConsulta)
    oMarcoRegistro.pack(fill=tk.X, pady=(0, 4))

    def FijarEstadoGui(pTexto=""):
        oTexto = (pTexto or "").strip()
        oEstado.configure(text=oTexto)
        if oTexto:
            try:
                oEstado.pack(anchor=tk.W, pady=(4, 4), before=oMarcoRegistro)
            except tk.TclError:
                oEstado.pack(anchor=tk.W, pady=(4, 4))
        else:
            oEstado.pack_forget()

    tk.Label(oMarcoRegistro, text="Registro del proceso:", font=("Segoe UI", 9)).pack(side=tk.LEFT)
    oBotonLimpiarLog = CrearBotonGuiConIcono(
        oMarcoRegistro,
        "Limpiar registro",
        "limpiar",
        lambda: None,
        pFuenteIconosFa=oFuenteIconosGui,
        pIconosPpm=oIconosGui if oIconosGui else None,
        pPadxInterior=(4, 6),
        pPadxVertical=1,
        pLado=tk.RIGHT,
    )

    oAltoLineasRegistroGui = 8
    oLog = scrolledtext.ScrolledText(
        oTabConsulta,
        height=oAltoLineasRegistroGui,
        wrap=tk.WORD,
        font=("Consolas", 10),
    )
    oLog.pack(fill=tk.X, expand=False, pady=(0, 6))
    oColorTextoLog = "#000000"
    oColorPlaceholderLog = "#888888"
    oMostrandoPlaceholderLog = False

    def MostrarPlaceholderLog():
        nonlocal oMostrandoPlaceholderLog
        oLog.configure(state=tk.NORMAL)
        oLog.delete("1.0", tk.END)
        oLog.insert(tk.END, oTextoPlaceholderLog)
        oLog.configure(fg=oColorPlaceholderLog, state=tk.DISABLED)
        oMostrandoPlaceholderLog = True

    def AnexarLog(pTexto):
        nonlocal oMostrandoPlaceholderLog
        oLog.configure(state=tk.NORMAL)
        if oMostrandoPlaceholderLog:
            oLog.delete("1.0", tk.END)
            oLog.configure(fg=oColorTextoLog)
            oMostrandoPlaceholderLog = False
        oLog.insert(tk.END, LimpiarAnsi(pTexto))
        if pTexto and not pTexto.endswith("\n"):
            oLog.insert(tk.END, "\n")
        oLog.see(tk.END)
        oLog.configure(state=tk.DISABLED)

    def LimpiarRegistro():
        MostrarPlaceholderLog()
        FijarEstadoGui("Registro limpiado.")

    MostrarPlaceholderLog()

    if getattr(oBotonLimpiarLog, "_dian_boton_icono", False):
        oBotonLimpiarLog._dian_comando = LimpiarRegistro
    else:
        oBotonLimpiarLog.configure(command=LimpiarRegistro)

    def EstablecerBotones(pActivo):
        for oBtn in (oBotonInstalar, oBotonMasiva, oBotonReconsultarDb, oBotonBorrar):
            ConfigurarEstadoBotonGuiIcono(oBtn, pActivo)

    def EjecutarTareaEnFondo(pTitulo, pMensajeInicial, pFuncion, pArgs, pAlFinalizar):
        oCola = queue.Queue()

        class oEscritorLog(io.TextIOBase):

            def write(self, pTexto):
                if pTexto:
                    oCola.put(("log", pTexto))
                return len(pTexto) if pTexto else 0

            def flush(self):
                pass

        def oHiloProgreso(pMensaje):
            oCola.put(("estado", pMensaje))

        def oTrabajo():
            global oProgresoInstalacion
            oProgresoInstalacion = oHiloProgreso
            try:
                with contextlib.redirect_stdout(oEscritorLog()), contextlib.redirect_stderr(oEscritorLog()):
                    oResultado = pFuncion(*pArgs)
                oCola.put(("fin", oResultado))
            except Exception as oError:
                RegistrarError(f"{oError}\n{traceback.format_exc()}", pTitulo)
                oCola.put(("error", str(oError)))
            finally:
                oProgresoInstalacion = None

        oProgreso = tk.Toplevel(oVentana)
        oProgreso.title(pTitulo)
        oProgreso.geometry("460x140")
        oProgreso.resizable(False, False)
        oProgreso.transient(oVentana)
        oProgreso.grab_set()

        tk.Label(oProgreso, text=pMensajeInicial, font=("Segoe UI", 10), wraplength=420).pack(
            padx=16, pady=(16, 8)
        )
        oEtiquetaProgreso = tk.Label(oProgreso, text="Iniciando...", font=("Segoe UI", 9), fg="#0066cc")
        oEtiquetaProgreso.pack(padx=16, pady=(0, 8))
        oBarra = ttk.Progressbar(oProgreso, mode="indeterminate", length=400)
        oBarra.pack(padx=16, pady=(0, 16))
        oBarra.start(12)

        EstablecerBotones(False)
        FijarEstadoGui(pMensajeInicial)

        threading.Thread(target=oTrabajo, daemon=True).start()

        def oRevisarCola():
            try:
                while True:
                    oTipo, oDato = oCola.get_nowait()
                    if oTipo == "estado":
                        oEtiquetaProgreso.configure(text=oDato)
                        FijarEstadoGui(oDato)
                        AnexarLog(oDato)
                    elif oTipo == "log":
                        AnexarLog(oDato)
                    elif oTipo == "fin":
                        oBarra.stop()
                        oProgreso.destroy()
                        EstablecerBotones(True)
                        FijarEstadoGui("")
                        pAlFinalizar(oDato)
                        return
                    elif oTipo == "error":
                        oBarra.stop()
                        oProgreso.destroy()
                        EstablecerBotones(True)
                        FijarEstadoGui("Error.")
                        AnexarLog(f"Error: {oDato}")
                        messagebox.showerror(pTitulo, oDato, parent=oVentana)
                        _PreguntarContactoTrasErrorGui()
                        return
            except queue.Empty:
                pass
            oVentana.after(120, oRevisarCola)

        oVentana.after(120, oRevisarCola)

    def AccionInstalar():
        oRuta = filedialog.askopenfilename(
            title="Elegir libro de Excel",
            filetypes=[("Excel", "*.xlsx;*.xlsm;*.xls"), ("Todos", "*.*")],
            initialdir=str(oDirectorio),
        )
        if not oRuta:
            return
        AnexarLog(f"--- Instalando macro en: {oRuta} ---")

        def oTerminarInstalar(pOk):
            if pOk is True:
                messagebox.showinfo(
                    "Instalación",
                    "OK — Macro instalada correctamente.",
                    parent=oVentana,
                )
                return
            if isinstance(pOk, dict) and pOk.get("codigo") == "vba_trust":
                MostrarDialogoConfianzaVba(oVentana, pOk.get("bas"))
                return
            messagebox.showerror(
                "Instalación",
                "No se completó. Revisa el registro del proceso.",
                parent=oVentana,
            )
            _PreguntarContactoTrasErrorGui()

        EjecutarTareaEnFondo(
            "Instalando macro",
            "Agregando macro al archivo Excel, por favor espere...",
            InstalarMacroEnArchivo,
            (oRuta,),
            oTerminarInstalar,
        )

    def AccionMasiva():
        oContenido = ObtenerTextoNitsDelCuadro()
        if not oContenido.strip():
            messagebox.showwarning("Consulta masiva", "Pega o escribe al menos un NIT.")
            return
        AnexarLog(
            f"--- Consulta masiva ({HilosMasivaDesdeEnv()} hilos; desde ventana) ---"
        )

        def oTerminarMasiva(_):
            oCallbacksBd["refrescar"]()
            messagebox.showinfo("Consulta masiva", "Proceso finalizado. Revisa el registro.")

        EjecutarTareaEnFondo(
            "Consulta masiva",
            "Consultando NIT en la DIAN, por favor espere...",
            ProcesarConsultasMasivas,
            (oContenido,),
            oTerminarMasiva,
        )

    def AccionReconsultarDb():
        oNits = ListarNitsEnBd()
        if not oNits:
            messagebox.showinfo(
                "Reconsultar DB",
                "No hay registros en TercerosDIAN.db.",
                parent=oVentana,
            )
            return
        if not messagebox.askyesno(
            "Reconsultar DB",
            f"Se consultará de nuevo la DIAN para los {len(oNits)} NIT guardados en la base\n"
            "y se guardará cada actualización (reemplaza razón social, DV y estado).\n\n"
            "Puede tardar varios minutos. ¿Continuar?",
            parent=oVentana,
        ):
            return
        AnexarLog(
            f"--- Reconsultar DB ({HilosReconsultaDesdeEnv()} hilos; forzar DIAN en todos) ---"
        )

        def oTerminarReconsulta(pResumen):
            oCallbacksBd["refrescar"]()
            if isinstance(pResumen, dict) and pResumen.get("total", 0) > 0:
                messagebox.showinfo(
                    "Reconsultar DB",
                    f"Proceso finalizado.\n\n"
                    f"Actualizados OK: {pResumen.get('ok', 0)}\n"
                    f"Con problemas: {pResumen.get('fallos', 0)}\n"
                    f"Total en BD: {pResumen.get('total', 0)}\n\n"
                    "Revisa el registro para el detalle.",
                    parent=oVentana,
                )
            elif isinstance(pResumen, dict):
                messagebox.showinfo(
                    "Reconsultar DB",
                    "No había registros para reconsultar.",
                    parent=oVentana,
                )
            else:
                messagebox.showinfo(
                    "Reconsultar DB",
                    "Proceso finalizado. Revisa el registro.",
                    parent=oVentana,
                )

        EjecutarTareaEnFondo(
            "Reconsultar DB",
            f"Reconsultando {len(oNits)} NIT en la DIAN y guardando en la base...",
            ProcesarReconsultaBd,
            (),
            oTerminarReconsulta,
        )

    def AccionBorrarArchivo():
        if not messagebox.askyesno(
            "Borrar NITs",
            f"¿Vaciar el cuadro de NIT y el archivo {oArchivoNits.name}?",
        ):
            return
        BorrarArchivoNits()
        CargarCuadroNitsDesdeArchivo()
        AnexarLog(f"Contenido borrado. Archivo actualizado: {oArchivoNits}")

    tk.Frame(oTabConsulta).pack(fill=tk.BOTH, expand=True)
    oMarcoBotones = tk.Frame(oTabConsulta)
    oMarcoBotones.pack(fill=tk.X, side=tk.BOTTOM)

    def _BotonAccion(pMarco, pClaveIcono, pTexto, pComando, pLado=tk.LEFT, pPadx=(0, 6)):
        return CrearBotonGuiConIcono(
            pMarco,
            pTexto,
            pClaveIcono,
            pComando,
            pFuenteIconosFa=oFuenteIconosGui,
            pIconosPpm=oIconosGui if oIconosGui else None,
            pLado=pLado,
            pPadxExterno=pPadx,
        )

    _BotonAccion(
        oMarcoBotones, "salir", "Salir", oVentana.destroy, pLado=tk.RIGHT, pPadx=(8, 0)
    )
    oBotonInstalar = _BotonAccion(
        oMarcoBotones, "instalar", "Instalar macro", AccionInstalar
    )
    oBotonMasiva = _BotonAccion(oMarcoBotones, "masiva", "Consulta masiva", AccionMasiva)
    oBotonReconsultarDb = _BotonAccion(
        oMarcoBotones, "reconsultar", "Reconsultar DB", AccionReconsultarDb
    )
    oBotonBorrar = _BotonAccion(
        oMarcoBotones, "borrar", "Borrar NITConsulta.txt", AccionBorrarArchivo, pPadx=(0, 0)
    )

    tk.Label(
        oTabBd,
        text="TercerosDIAN.db",
        font=("Segoe UI", 11, "bold"),
    ).pack(anchor=tk.W, pady=(0, 2))
    oEtiquetaConteoBd = tk.Label(oTabBd, text="", font=("Segoe UI", 9), fg="#555555")
    oEtiquetaConteoBd.pack(anchor=tk.W, pady=(0, 6))

    oMarcoFiltroBd = tk.Frame(oTabBd)
    oMarcoFiltroBd.pack(fill=tk.X, pady=(0, 6))
    tk.Label(oMarcoFiltroBd, text="Buscar:", font=("Segoe UI", 9)).pack(side=tk.LEFT)
    oVarFiltroBd = tk.StringVar()
    oEntradaFiltroBd = tk.Entry(oMarcoFiltroBd, textvariable=oVarFiltroBd, width=36, font=("Segoe UI", 9))
    oEntradaFiltroBd.pack(side=tk.LEFT, padx=(6, 0))

    oMarcoTreeBd = tk.Frame(oTabBd)
    oMarcoTreeBd.pack(fill=tk.BOTH, expand=True)

    oColsBdDatos = (
        "nit",
        "dv",
        "razon_social",
        "estado",
        "fecha_modificacion",
    )
    oColAccionesBd = "acciones"
    oColsBd = oColsBdDatos + (oColAccionesBd,)
    oEtiquetasColsBd = {
        "nit": "NIT",
        "dv": "DV",
        "razon_social": "Razón social / nombre",
        "estado": "Estado",
        "fecha_modificacion": "Fecha consulta",
        "acciones": "Acciones",
    }
    oAnchosColsBd = {
        "nit": 100,
        "dv": 40,
        "razon_social": 220,
        "estado": 88,
        "fecha_modificacion": 128,
        "acciones": 86,
    }
    oIndiceColAccionesTreeBd = f"#{len(oColsBdDatos) + 1}"
    oClavesAccionesTablaBd = ("editar", "reconsultar", "borrar")
    oEtiquetasPopoverAccionesBd = {
        "editar": "Editar NIT",
        "reconsultar": "Reconsultar en la DIAN",
        "borrar": "Eliminar de la base",
    }
    oEstadoPopoverAccionesBd = {"ventana": None, "clave": "", "after_id": None}
    oEstiloTreeBd = ttk.Style(oVentana)
    oEstiloTreeBd.configure("Bd.Treeview", rowheight=22, font=("Segoe UI", 9))
    oEstiloTreeBd.configure("Bd.Treeview.Heading", font=("Segoe UI", 9, "bold"))
    oTreeBd = ttk.Treeview(
        oMarcoTreeBd,
        columns=oColsBd,
        show="headings",
        selectmode="browse",
        style="Bd.Treeview",
    )
    oTreeBd.configure(displaycolumns=oColsBd)
    oTreeBd.column("#0", width=0, minwidth=0, stretch=tk.NO)
    for oColBd in oColsBd:
        oEsAcciones = oColBd == oColAccionesBd
        oTreeBd.heading(oColBd, text=oEtiquetasColsBd[oColBd])
        oTreeBd.column(
            oColBd,
            width=oAnchosColsBd.get(oColBd, 100),
            minwidth=86 if oEsAcciones else 56,
            stretch=(oColBd == "razon_social"),
            anchor=tk.CENTER if oEsAcciones else tk.W,
        )
    oScrollYBd = ttk.Scrollbar(oMarcoTreeBd, orient=tk.VERTICAL, command=oTreeBd.yview)
    oScrollXBd = ttk.Scrollbar(oMarcoTreeBd, orient=tk.HORIZONTAL, command=oTreeBd.xview)
    oTreeBd.configure(yscrollcommand=oScrollYBd.set, xscrollcommand=oScrollXBd.set)
    oTreeBd.grid(row=0, column=0, sticky="nsew")
    oScrollYBd.grid(row=0, column=1, sticky="ns")
    oScrollXBd.grid(row=1, column=0, sticky="ew")
    oMarcoTreeBd.rowconfigure(0, weight=1)
    oMarcoTreeBd.columnconfigure(0, weight=1)

    oMarcoPaginaBd = tk.Frame(oTabBd)
    oMarcoPaginaBd.pack(fill=tk.X, pady=(6, 2))
    oBotonPaginaAnt = tk.Button(
        oMarcoPaginaBd,
        text="◀ Anterior",
        font=("Segoe UI", 9),
        padx=8,
        pady=2,
    )
    oBotonPaginaAnt.pack(side=tk.LEFT)
    oEtiquetaPaginaBd = tk.Label(oMarcoPaginaBd, text="Página 1 de 1", font=("Segoe UI", 9))
    oEtiquetaPaginaBd.pack(side=tk.LEFT, padx=(10, 10))
    oBotonPaginaSig = tk.Button(
        oMarcoPaginaBd,
        text="Siguiente ▶",
        font=("Segoe UI", 9),
        padx=8,
        pady=2,
    )
    oBotonPaginaSig.pack(side=tk.LEFT)
    tk.Label(oMarcoPaginaBd, text="Filas por página:", font=("Segoe UI", 9)).pack(side=tk.RIGHT)
    oVarTamanoPaginaBd = tk.StringVar(value="50")
    oComboTamanoPaginaBd = ttk.Combobox(
        oMarcoPaginaBd,
        textvariable=oVarTamanoPaginaBd,
        values=("25", "50", "100", "200"),
        width=5,
        state="readonly",
        font=("Segoe UI", 9),
    )
    oComboTamanoPaginaBd.pack(side=tk.RIGHT, padx=(6, 0))

    oCacheFilasBd = []
    oOrdenTablaBd = {"columna": "nit", "desc": False}
    oEstadoPaginaBd = {"pagina": 1, "tamano": 50}

    def _NitSeleccionadoEnTablaBd():
        oSeleccion = oTreeBd.selection()
        if not oSeleccion:
            return ""
        return str(oSeleccion[0])

    def _FilasFiltradasBd():
        oFiltro = oVarFiltroBd.get().strip().lower()
        if not oFiltro:
            return list(oCacheFilasBd)
        oLista = []
        for oFila in oCacheFilasBd:
            oTextoFila = " ".join(str(oFila.get(oC, "")) for oC in oColsBdDatos).lower()
            if oFiltro in oTextoFila:
                oLista.append(oFila)
        return oLista

    def _TotalPaginasBd(pTotalFilas):
        if pTotalFilas <= 0:
            return 1
        oTamano = max(1, int(oEstadoPaginaBd["tamano"]))
        return max(1, (pTotalFilas + oTamano - 1) // oTamano)

    def _AjustarPaginaActualBd(pTotalFilas):
        oMaxPagina = _TotalPaginasBd(pTotalFilas)
        if oEstadoPaginaBd["pagina"] > oMaxPagina:
            oEstadoPaginaBd["pagina"] = oMaxPagina
        if oEstadoPaginaBd["pagina"] < 1:
            oEstadoPaginaBd["pagina"] = 1

    def _ActualizarControlesPaginaBd(pTotalFiltradas):
        oTotalCache = len(oCacheFilasBd)
        oPagina = oEstadoPaginaBd["pagina"]
        oTamano = max(1, int(oEstadoPaginaBd["tamano"]))
        oMaxPagina = _TotalPaginasBd(pTotalFiltradas)
        if pTotalFiltradas:
            oInicio = (oPagina - 1) * oTamano + 1
            oFin = min(oPagina * oTamano, pTotalFiltradas)
        else:
            oInicio = 0
            oFin = 0
        oFiltroActivo = bool(oVarFiltroBd.get().strip())
        if oFiltroActivo:
            oEtiquetaConteoBd.configure(
                text=(
                    f"Mostrando {oInicio}-{oFin} de {pTotalFiltradas} coincidentes "
                    f"({oTotalCache} en la base)"
                )
            )
        else:
            oEtiquetaConteoBd.configure(
                text=f"Mostrando {oInicio}-{oFin} de {pTotalFiltradas} registro(s)"
            )
        oEtiquetaPaginaBd.configure(text=f"Página {oPagina} de {oMaxPagina}")
        oBotonPaginaAnt.configure(state=tk.NORMAL if oPagina > 1 else tk.DISABLED)
        oBotonPaginaSig.configure(state=tk.NORMAL if oPagina < oMaxPagina else tk.DISABLED)

    def _PintarFilasTablaBd(_pFilasIgnorado=None):
        _OcultarPopoverAccionesBd()
        for oItem in oTreeBd.get_children():
            oTreeBd.delete(oItem)
        oFiltradas = _FilasFiltradasBd()
        oTotalFiltradas = len(oFiltradas)
        _AjustarPaginaActualBd(oTotalFiltradas)
        oPagina = oEstadoPaginaBd["pagina"]
        oTamano = max(1, int(oEstadoPaginaBd["tamano"]))
        oInicioIdx = (oPagina - 1) * oTamano
        oFinIdx = min(oInicioIdx + oTamano, oTotalFiltradas)
        for oFila in oFiltradas[oInicioIdx:oFinIdx]:
            oValores = tuple(oFila.get(oC, "") for oC in oColsBdDatos) + (oTextoAccionesTablaBd,)
            oTreeBd.insert("", tk.END, iid=oFila["nit"], values=oValores)
        _ActualizarControlesPaginaBd(oTotalFiltradas)
        try:
            oTreeBd.xview_moveto(0)
        except tk.TclError:
            pass

    def _IrAPaginaBd(pPagina):
        oFiltradas = _FilasFiltradasBd()
        oMaxPagina = _TotalPaginasBd(len(oFiltradas))
        oEstadoPaginaBd["pagina"] = max(1, min(int(pPagina), oMaxPagina))
        _PintarFilasTablaBd()

    def _PaginaAnteriorBd():
        _IrAPaginaBd(oEstadoPaginaBd["pagina"] - 1)

    def _PaginaSiguienteBd():
        _IrAPaginaBd(oEstadoPaginaBd["pagina"] + 1)

    def _AlCambiarTamanoPaginaBd(_oEvento=None):
        try:
            oEstadoPaginaBd["tamano"] = max(1, int(oVarTamanoPaginaBd.get()))
        except (TypeError, ValueError):
            oEstadoPaginaBd["tamano"] = 50
            oVarTamanoPaginaBd.set("50")
        oEstadoPaginaBd["pagina"] = 1
        _PintarFilasTablaBd()

    oBotonPaginaAnt.configure(command=_PaginaAnteriorBd)
    oBotonPaginaSig.configure(command=_PaginaSiguienteBd)
    oComboTamanoPaginaBd.bind("<<ComboboxSelected>>", _AlCambiarTamanoPaginaBd)

    def _OrdenarCacheFilasBd():
        oCol = oOrdenTablaBd["columna"]
        oDesc = oOrdenTablaBd["desc"]

        def oClaveOrden(oFila):
            return (oFila.get(oCol) or "").casefold()

        if oCol in oColsBdDatos:
            oCacheFilasBd.sort(key=oClaveOrden, reverse=oDesc)

    def _ActualizarEncabezadosOrdenBd():
        for oColBd in oColsBdDatos:
            oTexto = oEtiquetasColsBd[oColBd]
            if oColBd == oOrdenTablaBd["columna"]:
                oTexto += " ▼" if oOrdenTablaBd["desc"] else " ▲"
            oTreeBd.heading(oColBd, text=oTexto)
        oTreeBd.heading(oColAccionesBd, text=oEtiquetasColsBd[oColAccionesBd])

    def _AlternarOrdenColumnaBd(pColumna):
        if pColumna not in oColsBdDatos:
            return
        if oOrdenTablaBd["columna"] == pColumna:
            oOrdenTablaBd["desc"] = not oOrdenTablaBd["desc"]
        else:
            oOrdenTablaBd["columna"] = pColumna
            oOrdenTablaBd["desc"] = False
        _OrdenarCacheFilasBd()
        _ActualizarEncabezadosOrdenBd()
        oEstadoPaginaBd["pagina"] = 1
        _PintarFilasTablaBd()

    for oColBd in oColsBdDatos:
        oTreeBd.heading(
            oColBd,
            text=oEtiquetasColsBd[oColBd],
            command=lambda oC=oColBd: _AlternarOrdenColumnaBd(oC),
        )
    oTreeBd.heading(oColAccionesBd, text=oEtiquetasColsBd[oColAccionesBd])

    def _TextoAccionesTablaBd():
        oIconos = {"editar": "✎", "reconsultar": "⟳", "borrar": "✕"}
        return "{0}  {1}  {2}".format(
            oIconos["editar"].center(3),
            oIconos["reconsultar"].center(3),
            oIconos["borrar"].center(3),
        )

    oTextoAccionesTablaBd = _TextoAccionesTablaBd()

    def _BboxCeldaAccionesBd(pItem):
        for oClave in (oColAccionesBd, oIndiceColAccionesTreeBd):
            try:
                oBbox = oTreeBd.bbox(pItem, oClave)
            except tk.TclError:
                oBbox = None
            if oBbox:
                return oBbox
        return None

    def RefrescarTablaBd():
        nonlocal oCacheFilasBd
        oCacheFilasBd = ListarFilasTercerosParaTabla()
        _OrdenarCacheFilasBd()
        _ActualizarEncabezadosOrdenBd()
        oEstadoPaginaBd["pagina"] = 1
        _PintarFilasTablaBd()

    oCallbacksBd["refrescar"] = RefrescarTablaBd

    def _AlCambiarFiltroBd(*_oArgs):
        oEstadoPaginaBd["pagina"] = 1
        _PintarFilasTablaBd()

    oVarFiltroBd.trace_add("write", _AlCambiarFiltroBd)

    def AccionVerDetalleBd():
        oNit = _NitSeleccionadoEnTablaBd()
        if not oNit:
            messagebox.showwarning(
                "Base de datos",
                "Selecciona un registro en la tabla.",
                parent=oVentana,
            )
            return
        oInfo = ConsultarEstadoTerceroEnBd(oNit)
        messagebox.showinfo(
            "Registro en base de datos",
            FormatearTextoEstadoBd(oInfo),
            parent=oVentana,
        )

    def _ColumnaTreeEnEvento(pEvento):
        oRegion = oTreeBd.identify_region(pEvento.x, pEvento.y)
        if oRegion != "cell":
            return None, ""
        oColumna = oTreeBd.identify_column(pEvento.x)
        oFila = oTreeBd.identify_row(pEvento.y)
        if not oColumna or not oFila:
            return None, ""
        oIndice = int(oColumna.lstrip("#")) - 1
        if oIndice < 0 or oIndice >= len(oColsBd):
            return None, ""
        return oFila, oColsBd[oIndice]

    def _TextoCeldaTablaBd(pFila, pColId):
        if not pFila or not pColId or pColId not in oColsBd:
            return ""
        try:
            oIndice = oColsBd.index(pColId)
            oValores = oTreeBd.item(pFila, "values")
            if oIndice >= len(oValores):
                return ""
            return str(oValores[oIndice])
        except (tk.TclError, ValueError):
            return ""

    def _CopiarCeldaTablaBd(pFila, pColId):
        oTexto = _TextoCeldaTablaBd(pFila, pColId).strip()
        if not oTexto:
            return
        try:
            oVentana.clipboard_clear()
            oVentana.clipboard_append(oTexto)
            oVentana.update_idletasks()
        except tk.TclError:
            pass

    def _MenuContextualTablaBd(oEvento):
        oFila, oColId = _ColumnaTreeEnEvento(oEvento)
        if not oFila or not oColId:
            return
        oTreeBd.selection_set(oFila)
        oTreeBd.focus(oFila)
        oMenu = tk.Menu(oVentana, tearoff=0)
        oMenu.add_command(
            label="Editar NIT",
            command=lambda: AccionEditarNitBd(oFila),
        )
        oMenu.add_command(
            label="Reconsultar DIAN",
            command=lambda: AccionReconsultarSeleccionBd(oFila),
        )
        oMenu.add_command(
            label="Eliminar de la base",
            command=lambda: AccionEliminarSeleccionBd(oFila),
        )
        if oColId != oColAccionesBd:
            oTexto = _TextoCeldaTablaBd(oFila, oColId)
            oMenu.add_separator()
            if oTexto.strip():
                oMenu.add_command(
                    label="Copiar celda",
                    command=lambda: _CopiarCeldaTablaBd(oFila, oColId),
                )
            else:
                oMenu.add_command(label="Copiar celda", state=tk.DISABLED)
        try:
            oMenu.tk_popup(oEvento.x_root, oEvento.y_root)
        finally:
            oMenu.grab_release()

    def AccionEditarNitBd(pNit=None):
        oNit = (pNit or "").strip() or _NitSeleccionadoEnTablaBd()
        if not oNit:
            messagebox.showwarning(
                "Base de datos",
                "Selecciona un registro para editar el NIT.",
                parent=oVentana,
            )
            return
        oInfoNit = ConsultarEstadoTerceroEnBd(oNit)
        oDvActual = FormatearDvSalida(
            oInfoNit.get("dv") or CalcularDvNit(NitSinDv(oNit))
        )
        oNuevo = simpledialog.askstring(
            "Editar NIT",
            f"NIT actual en la BD: {oNit}\n"
            f"Dígito de verificación (columna aparte): {oDvActual}\n\n"
            "Nuevo NIT (solo el número del NIT, sin el DV al final). "
            "El DV se recalcula y se guarda en su columna.",
            parent=oVentana,
            initialvalue=oNit,
        )
        if oNuevo is None:
            return
        oNuevo = str(oNuevo).strip()
        if not oNuevo:
            return
        try:
            oResultado = CambiarNitEnBd(oNit, oNuevo)
        except ValueError as oError:
            messagebox.showerror("Editar NIT", str(oError), parent=oVentana)
            return
        if not oResultado.get("actualizado"):
            oTextoSinCambio = oResultado.get("mensaje") or MensajeEdicionNitSinCambio(
                oNit, oNuevo
            )
            messagebox.showinfo("Editar NIT", oTextoSinCambio, parent=oVentana)
            return
        messagebox.showinfo(
            "Editar NIT",
            f"NIT actualizado: {oResultado['nit_anterior']} → {oResultado['nit_nuevo']}\n"
            f"DV: {FormatearDvSalida(oResultado.get('dv'))}",
            parent=oVentana,
        )
        RefrescarTablaBd()

    def AccionEliminarSeleccionBd(pNit=None):
        oNit = (pNit or "").strip() or _NitSeleccionadoEnTablaBd()
        if not oNit:
            messagebox.showwarning(
                "Base de datos",
                "Selecciona un registro para eliminar.",
                parent=oVentana,
            )
            return
        if not messagebox.askyesno(
            "Confirmar eliminación",
            f"¿Eliminar de TercerosDIAN.db el NIT {oNit}?",
            parent=oVentana,
        ):
            return
        try:
            oResultado = EliminarTerceroDeBd(oNit)
        except ValueError as oError:
            messagebox.showerror("NIT inválido", str(oError), parent=oVentana)
            return
        if oResultado["filas_eliminadas"] == 0:
            oMensaje = f"No había registros en la BD para {oNit}."
        else:
            oMensaje = f"Eliminado: NIT {oResultado['nit_base']}."
        messagebox.showinfo("Base de datos", oMensaje, parent=oVentana)
        RefrescarTablaBd()

    def AccionReconsultarSeleccionBd(pNit=None):
        oNit = (pNit or "").strip() or _NitSeleccionadoEnTablaBd()
        if not oNit:
            messagebox.showwarning(
                "Base de datos",
                "Selecciona un NIT para reconsultar en la DIAN.",
                parent=oVentana,
            )
            return
        if not messagebox.askyesno(
            "Reconsultar DIAN",
            f"Consultar de nuevo la DIAN para el NIT {oNit} y actualizar la base?",
            parent=oVentana,
        ):
            return

        def oTerminarUnNit(_oRes):
            RefrescarTablaBd()
            messagebox.showinfo(
                "Reconsultar DIAN",
                f"Actualización en BD completada para NIT {oNit}.",
                parent=oVentana,
            )

        EjecutarTareaEnFondo(
            "Reconsultar DIAN",
            f"Consultando NIT {oNit} en la DIAN...",
            ForzarTerceroDesdeDian,
            (oNit,),
            oTerminarUnNit,
        )

    def _DobleClickTablaBd(oEvento):
        _oFila, oColId = _ColumnaTreeEnEvento(oEvento)
        if oColId == oColAccionesBd:
            return
        AccionVerDetalleBd()

    def _AccionDesdeClicColumnaAccionesBd(oEvento):
        oFila, oColId = _ColumnaTreeEnEvento(oEvento)
        if not oFila or oColId != oColAccionesBd:
            return None
        oBbox = _BboxCeldaAccionesBd(oFila)
        if not oBbox:
            return None
        oRelX = oEvento.x - oBbox[0]
        oTercio = max(1, oBbox[2]) / 3
        oIndice = min(2, max(0, int(oRelX / oTercio)))
        return oFila, oClavesAccionesTablaBd[oIndice]

    def _CancelarEsperaPopoverAccionesBd():
        oId = oEstadoPopoverAccionesBd["after_id"]
        if oId is not None:
            try:
                oVentana.after_cancel(oId)
            except (tk.TclError, ValueError):
                pass
            oEstadoPopoverAccionesBd["after_id"] = None

    def _OcultarPopoverAccionesBd():
        _CancelarEsperaPopoverAccionesBd()
        oTip = oEstadoPopoverAccionesBd["ventana"]
        if oTip is not None:
            try:
                oTip.destroy()
            except tk.TclError:
                pass
            oEstadoPopoverAccionesBd["ventana"] = None
        oEstadoPopoverAccionesBd["clave"] = ""

    def _UbicarPopoverAccionesBd(pVentanaTip, pXRoot, pYRoot):
        pVentanaTip.update_idletasks()
        oAncho = pVentanaTip.winfo_reqwidth()
        oAlto = pVentanaTip.winfo_reqheight()
        oX = pXRoot + 12
        oY = pYRoot + 18
        oMaxX = oVentana.winfo_screenwidth() - oAncho - 8
        oMaxY = oVentana.winfo_screenheight() - oAlto - 8
        if oX > oMaxX:
            oX = max(8, oMaxX)
        if oY > oMaxY:
            oY = max(8, pYRoot - oAlto - 10)
        pVentanaTip.wm_geometry(f"+{oX}+{oY}")

    def _MostrarPopoverAccionesBd(pClave, pXRoot, pYRoot):
        oTexto = oEtiquetasPopoverAccionesBd.get(pClave, "")
        if not oTexto:
            _OcultarPopoverAccionesBd()
            return
        if oEstadoPopoverAccionesBd["clave"] == pClave and oEstadoPopoverAccionesBd["ventana"]:
            _UbicarPopoverAccionesBd(oEstadoPopoverAccionesBd["ventana"], pXRoot, pYRoot)
            return
        _OcultarPopoverAccionesBd()
        oTip = tk.Toplevel(oVentana)
        oTip.wm_overrideredirect(True)
        try:
            oTip.wm_attributes("-topmost", True)
        except tk.TclError:
            pass
        oMarco = tk.Frame(
            oTip,
            bg="#fffde7",
            highlightbackground="#b0b080",
            highlightthickness=1,
            padx=10,
            pady=5,
        )
        oMarco.pack()
        tk.Label(
            oMarco,
            text=oTexto,
            font=("Segoe UI", 9),
            bg="#fffde7",
            fg="#2a2a2a",
        ).pack()
        _UbicarPopoverAccionesBd(oTip, pXRoot, pYRoot)
        oEstadoPopoverAccionesBd["ventana"] = oTip
        oEstadoPopoverAccionesBd["clave"] = pClave

    def _ProgramarPopoverAccionesBd(pClave, pXRoot, pYRoot):
        if (
            oEstadoPopoverAccionesBd["clave"] == pClave
            and oEstadoPopoverAccionesBd["ventana"] is not None
        ):
            _UbicarPopoverAccionesBd(oEstadoPopoverAccionesBd["ventana"], pXRoot, pYRoot)
            return
        _CancelarEsperaPopoverAccionesBd()
        if oEstadoPopoverAccionesBd["clave"] != pClave and oEstadoPopoverAccionesBd["ventana"]:
            try:
                oEstadoPopoverAccionesBd["ventana"].destroy()
            except tk.TclError:
                pass
            oEstadoPopoverAccionesBd["ventana"] = None
            oEstadoPopoverAccionesBd["clave"] = ""
        oClave = pClave

        def _Mostrar():
            oEstadoPopoverAccionesBd["after_id"] = None
            _MostrarPopoverAccionesBd(oClave, pXRoot, pYRoot)

        oEstadoPopoverAccionesBd["after_id"] = oVentana.after(400, _Mostrar)

    def _ClickCeldaAccionesBd(oEvento):
        _OcultarPopoverAccionesBd()
        oRes = _AccionDesdeClicColumnaAccionesBd(oEvento)
        if not oRes:
            return
        oFila, oClave = oRes
        oTreeBd.selection_set(oFila)
        oTreeBd.focus(oFila)
        if oClave == "editar":
            AccionEditarNitBd(oFila)
        elif oClave == "reconsultar":
            AccionReconsultarSeleccionBd(oFila)
        else:
            AccionEliminarSeleccionBd(oFila)

    oTreeBd.bind("<ButtonRelease-1>", _ClickCeldaAccionesBd, add="+")
    oTreeBd.bind("<Double-1>", _DobleClickTablaBd)
    oTreeBd.bind("<Button-3>", _MenuContextualTablaBd)

    def _CursorSobreAccionesBd(oEvento):
        oFila, oColId = _ColumnaTreeEnEvento(oEvento)
        if oColId != oColAccionesBd:
            oTreeBd.configure(cursor="")
            _OcultarPopoverAccionesBd()
            return
        oTreeBd.configure(cursor="hand2")
        oRes = _AccionDesdeClicColumnaAccionesBd(oEvento)
        if not oRes:
            _OcultarPopoverAccionesBd()
            return
        _ProgramarPopoverAccionesBd(oRes[1], oEvento.x_root, oEvento.y_root)

    oTreeBd.bind("<Motion>", _CursorSobreAccionesBd)
    oTreeBd.bind("<Leave>", lambda _e: _OcultarPopoverAccionesBd())

    oMarcoBotonesBd = tk.Frame(oTabBd)
    oMarcoBotonesBd.pack(fill=tk.X, pady=(8, 0))
    _BotonAccion(oMarcoBotonesBd, "actualizar", "Actualizar lista", RefrescarTablaBd)
    _BotonAccion(
        oMarcoBotonesBd,
        "detalle",
        "Ver detalle",
        AccionVerDetalleBd,
        pPadx=(0, 0),
    )

    def _AlCambiarPestanaBd(_oEvento):
        try:
            if oNotebook.index(oNotebook.select()) != 1:
                return
        except tk.TclError:
            return
        RefrescarTablaBd()

    oNotebook.bind("<<NotebookTabChanged>>", _AlCambiarPestanaBd)
    RefrescarTablaBd()

    oVentana.update_idletasks()

    oMarcoDonacion.pack(side=tk.TOP, fill=tk.X)
    oMarco.pack(fill=tk.BOTH, expand=True)

    oVentana.after(50, _IniciarCargaBannerDonacion)

    def _TrasComprobarActualizacion():
        _ProcesarBannerPendiente()
        _AsegurarBannerVisible()
        CentrarVentanaTk(oVentana)

    oVentana.after_idle(_RevisionActualizacionAlInicioGui)
    oVentana.after_idle(_TrasComprobarActualizacion)

    if os.environ.get("DIAN_PROBAR_BANNER_GUI", "").strip() in ("1", "true", "si", "sí"):

        def _CerrarPruebaBannerGui():
            import sys

            oOk = _BannerPareceVisible()
            oAlto = 0
            try:
                oAlto = int(oMarcoDonacion.winfo_height())
            except tk.TclError:
                pass
            print(
                f"DIAN_PROBAR_BANNER ok={oOk} alto_marco={oAlto}",
                flush=True,
            )
            try:
                oVentana.destroy()
            except tk.TclError:
                pass
            raise SystemExit(0 if oOk else 2)

        oVentana.after(12000, _CerrarPruebaBannerGui)

    oVentana.mainloop()

# Valor numNit del formulario DIAN (Excel suele traer NIT+DV en un solo número)

def NumNitFormularioDian(pNit):
    oDigitos = "".join(oCar for oCar in str(pNit) if oCar.isdigit())
    oNitBase = NitSinDv(oDigitos)
    oDv = CalcularDvNit(oNitBase)
    if oDigitos and oDigitos != oNitBase and oDigitos.endswith(oDv):
        return oDigitos
    return oNitBase

# Variantes de numNit (la DIAN acepta distinto formato según persona jurídica o natural)

def CandidatosNumNitDian(oDigitos, oNitBase, oDv):
    oLista = []
    for oNum in (
        NumNitFormularioDian(oDigitos),
        oNitBase + oDv,
        oNitBase,
        oDigitos,
    ):
        oTexto = str(oNum).strip()
        if oTexto and oTexto not in oLista:
            oLista.append(oTexto)
    return oLista

# Función para consultar los terceros

def ConsultaTerceros(pNit):
    oUrl = "https://muisca.dian.gov.co/WebGestionmasiva/DefSelPublicacionesExterna.faces"
    oForm = "vistaSelPublicacionesExterna:formSelPublicacionesExterna"
    oDigitos = SoloDigitosNit(pNit)
    oNitBase = NitSinDv(oDigitos)
    oDv = CalcularDvNit(oNitBase)

    oResponse = Peticion(oUrl, [], [])
    oTokenView = desde_hasta('com.sun.faces.VIEW" value="', '"', oResponse.text)
    oJsessionId = oResponse.cookies.get("JSESSIONID", "")
    if not oTokenView or not oJsessionId:
        raise RuntimeError("No se pudo obtener la sesión o el token VIEW de la DIAN")

    oUrl = (
        "https://muisca.dian.gov.co/WebGestionmasiva/DefSelPublicacionesExterna.faces;jsessionid="
        + oJsessionId
    )
    oHeaders = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": "JSESSIONID=" + oJsessionId,
    }
    oRazonSocial = ""
    for oNumNit in CandidatosNumNitDian(oDigitos, oNitBase, oDv):
        oData = {
            f"{oForm}:modoPresentacionSeleccionBO": "pantalla",
            f"{oForm}:siguienteURL": "",
            f"{oForm}:modoPresentacionFormBO": "pantalla",
            f"{oForm}:modoOperacionFormBO": "",
            f"{oForm}:mantenerCriterios": "",
            f"{oForm}:numNit": oNumNit,
            f"{oForm}:dv": oDv,
            f"{oForm}:btnBuscar.x": "26",
            f"{oForm}:btnBuscar.y": "18",
            "com.sun.faces.VIEW": oTokenView,
            oForm: oForm,
        }
        oResponse = Peticion(oUrl, oData, oHeaders)
        oRazonSocial = ExtraerRazonSocialDesdeHtml(oResponse.text)
        if oRazonSocial:
            break
    return {"nit": oNitBase, "dv": oDv, "razon_social": oRazonSocial}

_oDbInicializada = False

# Función para crear la base de datos y la tabla de terceros si no existen

def InicializarDb():
    global _oDbInicializada
    if _oDbInicializada:
        return
    oConexion = ConectarDb()
    try:
        oConexion.execute(
            """
            CREATE TABLE IF NOT EXISTS terceros (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nit TEXT NOT NULL UNIQUE,
                dv TEXT,
                razon_social TEXT,
                fecha_creacion TEXT NOT NULL,
                fecha_modificacion TEXT NOT NULL,
                estado TEXT NOT NULL
            )
            """
        )
        oConexion.commit()
        _oDbInicializada = True
    finally:
        oConexion.close()

# Función para insertar o actualizar un tercero (sin duplicar por NIT)

def GuardarTercero(pNit, pDv, pRazonSocial, pEstado, pNitReferencia=None):
    oNit = SoloDigitosNit(pNit)
    oRazon = LimpiarRazonSocial(pRazonSocial)
    oAhora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    oConexion = ConectarDb()
    try:
        oConexion.execute(
            """
            INSERT INTO terceros (nit, dv, razon_social, fecha_creacion, fecha_modificacion, estado)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(nit) DO UPDATE SET
                dv = excluded.dv,
                razon_social = excluded.razon_social,
                fecha_modificacion = excluded.fecha_modificacion,
                estado = excluded.estado
            """,
            (oNit, pDv, oRazon, oAhora, oAhora, pEstado),
        )
        oConexion.commit()
    finally:
        oConexion.close()
    EliminarClavesDuplicadasTercero(
        oNit, pNitReferencia if pNitReferencia is not None else pNit
    )

# Función para validar que el NIT contenga solo dígitos (no comprueba dígito de verificación)

def EsNitValido(pValor):
    oValor = pValor.strip()
    return bool(oValor) and oValor.isdigit()

def RegistrarNitsInvalidosEnArchivo(pInvalidos, pOrigen="Consulta masiva"):
    if not pInvalidos:
        return
    oRuta = oArchivoNitsErrores
    oMarca = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    oLineas = [
        f"# {oMarca} — {pOrigen}",
        "# Criterio: solo dígitos; no se valida dígito de verificación.",
    ]
    for oItem in pInvalidos:
        oLineas.append(
            f"Línea {oItem['linea']}: «{oItem['dato']}» — no es numérico (se omitió)"
        )
    oLineas.append("")
    try:
        oEncabezado = (
            "# NIT o líneas rechazadas al cargar consulta masiva\n"
            "# Formato: línea del texto, dato leído, motivo\n\n"
        )
        if not oRuta.is_file() or oRuta.stat().st_size == 0:
            oRuta.write_text(oEncabezado, encoding="utf-8")
        with oRuta.open("a", encoding="utf-8") as oArchivo:
            oArchivo.write("\n".join(oLineas) + "\n")
        NotificarProgreso(
            f"{len(pInvalidos)} línea(s) no numérica(s) registradas en {oArchivoNitsErrores.name}"
        )
    except OSError as oError:
        RegistrarLog(
            f"No se pudo escribir {oArchivoNitsErrores}: {oError}",
            pOrigen,
            "AVISO",
        )

# Función para validar líneas de texto con NIT, quitar duplicados y separar inválidos

def CargarNitsDesdeTexto(pTexto):
    oValidos = []
    oVistos = set()
    oInvalidos = []

    for oNumLinea, oLinea in enumerate(pTexto.splitlines(), start=1):
        oTexto = oLinea.strip()
        if not oTexto or oTexto.startswith("#"):
            continue
        if not EsNitValido(oTexto):
            oInvalidos.append({"linea": oNumLinea, "dato": oLinea.rstrip("\n")})
            continue
        oNit = oTexto.strip()
        if oNit in oVistos:
            continue
        oVistos.add(oNit)
        oValidos.append(oNit)

    return oValidos, oInvalidos

def LineaEsPlaceholderNits(pLinea):
    oTexto = pLinea.strip()
    if not oTexto:
        return False
    if oTexto == oTextoPlaceholderNits:
        return True
    if oTexto.startswith("#") and "NIT por línea" in oTexto:
        return True
    return False

# Función para guardar la lista de NIT en NITConsulta.txt (solo dígitos, sin placeholder)

def GuardarListaNitsEnArchivo(pNits, pRuta=None):
    oRuta = Path(pRuta) if pRuta else oArchivoNits
    if pNits:
        oRuta.write_text("\n".join(pNits) + "\n", encoding="utf-8")
    else:
        oRuta.write_text("", encoding="utf-8")

# Función para vaciar NITConsulta.txt

def BorrarArchivoNits(pRuta=None):
    oRuta = Path(pRuta) if pRuta else oArchivoNits
    oRuta.write_text("", encoding="utf-8")

# Función para leer NIT del archivo (sin líneas de comentario/placeholder legacy)

def LeerTextoArchivoNits(pRuta=None):
    oRuta = Path(pRuta) if pRuta else oArchivoNits
    if not oRuta.is_file():
        return ""
    oNits, _ = CargarNitsDesdeTexto(oRuta.read_text(encoding="utf-8"))
    if not oNits:
        return ""
    return "\n".join(oNits) + "\n"

# Función para leer NIT del archivo, quitar duplicados y separar inválidos

def CargarNitsDesdeArchivo(pRuta=None):
    oRuta = Path(pRuta) if pRuta else oArchivoNits
    if not oRuta.is_file():
        raise FileNotFoundError(f"No existe el archivo de consulta: {oRuta}")
    return CargarNitsDesdeTexto(oRuta.read_text(encoding="utf-8"))

def _ConsultarUnNitMasivaEnDian(pNit):
    import requests

    try:
        oResultado = ObtenerTercero(pNit)
        oNitBase = oResultado["nit"]
        oDv = oResultado["dv"]
        oRazonSocial = oResultado["razon_social"]
        if oRazonSocial:
            return {
                "ok": True,
                "mensaje": f"OK  NIT {oNitBase}-{oDv}: {oRazonSocial}",
                "log_error": None,
            }
        oMensaje = f"Fallo NIT {oNitBase}-{oDv}: la DIAN no devolvió razón social"
        return {"ok": False, "mensaje": oMensaje, "log_error": oMensaje}
    except Exception as oError:
        oNitBase = NitSinDv(pNit)
        oDv = CalcularDvNit(oNitBase)
        if isinstance(oError, requests.RequestException):
            GuardarTercero(oNitBase, oDv, "", "error_red", pNit)
            oMensaje = f"Fallo NIT {oNitBase}-{oDv}: error de conexión — {oError}"
            return {"ok": False, "mensaje": oMensaje, "log_error": oMensaje}
        GuardarTercero(oNitBase, oDv, "", "error", pNit)
        oMensaje = f"Fallo NIT {oNitBase}-{oDv}: {oError}"
        return {
            "ok": False,
            "mensaje": oMensaje,
            "log_error": f"{oMensaje}\n{traceback.format_exc()}",
        }


def _ReconsultarUnNitEnDian(pNit):
    import requests

    try:
        oResultado = ForzarTerceroDesdeDian(pNit)
        oNitBase = oResultado["nit"]
        oDv = oResultado["dv"]
        oRazonSocial = oResultado["razon_social"]
        if oRazonSocial:
            return {
                "ok": True,
                "mensaje": f"OK  NIT {oNitBase}-{oDv}: {oRazonSocial}",
                "log_error": None,
            }
        oMensaje = f"Fallo NIT {oNitBase}-{oDv}: la DIAN no devolvió razón social"
        return {"ok": False, "mensaje": oMensaje, "log_error": oMensaje}
    except Exception as oError:
        oNitBase = NitSinDv(pNit)
        oDv = CalcularDvNit(oNitBase)
        if isinstance(oError, requests.RequestException):
            GuardarTercero(oNitBase, oDv, "", "error_red", pNit)
            oMensaje = f"Fallo NIT {oNitBase}-{oDv}: error de conexión — {oError}"
            return {"ok": False, "mensaje": oMensaje, "log_error": oMensaje}
        GuardarTercero(oNitBase, oDv, "", "error", pNit)
        oMensaje = f"Fallo NIT {oNitBase}-{oDv}: {oError}"
        return {
            "ok": False,
            "mensaje": oMensaje,
            "log_error": f"{oMensaje}\n{traceback.format_exc()}",
        }

# Función para consultar en lote los NIT y persistir en la base de datos

def ProcesarConsultasMasivas(pTextoNits=None):
    InicializarDb()
    if pTextoNits is not None:
        oNits, oInvalidos = CargarNitsDesdeTexto(pTextoNits)
        if oNits:
            GuardarListaNitsEnArchivo(oNits)
            NotificarProgreso(f"NIT guardados en {oArchivoNits}")
    else:
        try:
            oNits, oInvalidos = CargarNitsDesdeArchivo()
        except FileNotFoundError as oError:
            oMensaje = f"Error: {oError}"
            print(oMensaje)
            RegistrarError(oMensaje, "Consulta masiva")
            return

    RegistrarNitsInvalidosEnArchivo(oInvalidos)
    for oItem in oInvalidos:
        oMensaje = (
            f"NIT inválido (línea {oItem['linea']}): '{oItem['dato']}' — solo se permiten números"
        )
        print(oMensaje)
        RegistrarLog(oMensaje, "Consulta masiva", "AVISO")

    if not oNits:
        oMensaje = "No hay NIT válidos para consultar."
        print(oMensaje)
        RegistrarError(oMensaje, "Consulta masiva")
        return

    oPendientes = []
    oIndice = 0
    for oNit in oNits:
        oIndice += 1
        oTerceroBd = BuscarTerceroEnDb(oNit)
        if TerceroEnBdListo(oTerceroBd):
            oNitBase = NitSinDv(oNit)
            oMensaje = (
                f"OMITIDO {oIndice}/{len(oNits)} NIT {oNitBase}-{oTerceroBd['dv']}: "
                f"ya en base — {oTerceroBd['razon_social']}"
            )
            NotificarProgreso(oMensaje)
            continue
        oPendientes.append(oNit)

    if not oPendientes:
        NotificarProgreso("Todos los NIT ya estaban en la base; no hubo consultas a la DIAN.")
        return

    oHilos = min(HilosMasivaDesdeEnv(), len(oPendientes))
    NotificarProgreso(
        f"Consultando {len(oPendientes)} NIT en la DIAN ({oHilos} hilos en paralelo)..."
    )
    oCompletados = 0
    oCandado = threading.Lock()

    with ThreadPoolExecutor(max_workers=oHilos) as oEjecutor:
        oFuturos = [
            oEjecutor.submit(_ConsultarUnNitMasivaEnDian, oNit) for oNit in oPendientes
        ]
        for oFuturo in as_completed(oFuturos):
            oItem = oFuturo.result()
            with oCandado:
                oCompletados += 1
                oNum = oCompletados
            NotificarProgreso(f"Consulta masiva {oNum}/{len(oPendientes)}...")
            print(oItem["mensaje"])
            if not oItem["ok"] and oItem.get("log_error"):
                RegistrarError(oItem["log_error"], "Consulta masiva")

# Función para volver a consultar la DIAN de cada NIT en BD y guardar los cambios

def ProcesarReconsultaBd():
    InicializarDb()
    oFusionados = UnificarDuplicadosEnBd()
    if oFusionados:
        NotificarProgreso(
            f"Se unificaron {oFusionados} registro(s) duplicado(s) en la base de datos."
        )
    oNits = ListarNitsEnBd()
    if not oNits:
        oMensaje = "No hay registros en TercerosDIAN.db para reconsultar."
        print(oMensaje)
        RegistrarLog(oMensaje, "Reconsultar DB", "AVISO")
        return {"total": 0, "ok": 0, "fallos": 0}

    oHilos = min(HilosReconsultaDesdeEnv(), len(oNits))
    NotificarProgreso(
        f"Reconsultando {len(oNits)} NIT en la DIAN ({oHilos} hilos, se actualiza la base)..."
    )
    oOk = 0
    oFallos = 0
    oCompletados = 0
    oCandado = threading.Lock()

    with ThreadPoolExecutor(max_workers=oHilos) as oEjecutor:
        oFuturos = [oEjecutor.submit(_ReconsultarUnNitEnDian, oNit) for oNit in oNits]
        for oFuturo in as_completed(oFuturos):
            oItem = oFuturo.result()
            with oCandado:
                oCompletados += 1
                oNum = oCompletados
            NotificarProgreso(f"Reconsultando {oNum}/{len(oNits)}...")
            print(oItem["mensaje"])
            if oItem["ok"]:
                with oCandado:
                    oOk += 1
            else:
                with oCandado:
                    oFallos += 1
                if oItem.get("log_error"):
                    RegistrarError(oItem["log_error"], "Reconsultar DB")

    oResumen = (
        f"Reconsulta finalizada ({oHilos} hilos): {oOk} OK, {oFallos} con problemas, "
        f"{len(oNits)} en total."
    )
    print(oResumen)
    NotificarProgreso(oResumen)
    return {"total": len(oNits), "ok": oOk, "fallos": oFallos, "hilos": oHilos}

# Función para comprobar e instalar dependencias pip del proyecto

def AsegurarDependenciasPython():
    oRequerimientos = oDirectorio / "requirements.txt"
    if not oRequerimientos.is_file():
        return
    oModulos = (("requests", "requests"), ("win32com.client", "pywin32"))
    oFaltan = []
    for oImportar, oPaquete in oModulos:
        try:
            if oImportar == "win32com.client":
                import win32com.client  # noqa: F401
            else:
                __import__(oImportar)
        except ImportError:
            oFaltan.append(oPaquete)
    if not oFaltan:
        return
    import subprocess

    oComando = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "-r",
        str(oRequerimientos),
    ]
    subprocess.run(oComando, check=False)
    if "pywin32" in oFaltan:
        subprocess.run(
            [sys.executable, "-m", "pywin32_postinstall", "-install"],
            check=False,
        )

# Función para revisar actualización remota por hash (no bloquea macros Excel)

def RevisarActualizacionAlInicio(pUsarVentana=False, pVentanaPadre=None):
    try:
        import actualizacion
    except ImportError:
        return None
    oResultado = actualizacion.VerificarYActualizarSiAplica(
        oDirectorio,
        pUsarVentana=pUsarVentana,
        pVentanaPadre=pVentanaPadre,
    )
    if oResultado and oResultado.get("motivo") == "error_git":
        oError = (oResultado.get("error") or "No se pudo descargar la actualización.").strip()
        RegistrarError(oError, "Actualización git")
        if not pUsarVentana:
            _PreguntarContactoTrasErrorGui()
    if not pUsarVentana:
        actualizacion.InformarResultadoActualizacion(oResultado)
    return oResultado

def ProbarReporteError(pUsarGui=False):
    """Simula un error: log, Telegram (PHP) y diálogo de WhatsApp (prueba manual)."""
    AsegurarDependenciasPython()
    oMensaje = (
        "Prueba de reporte de error (Herramientas DIAN).\n"
        "Si recibes este mensaje en Telegram, el envío remoto funciona."
    )
    RegistrarError(oMensaje, "prueba manual")
    if pUsarGui:
        import tkinter as tk
        from tkinter import messagebox

        oVentana = tk.Tk()
        oVentana.title("Herramientas DIAN — prueba de error")
        try:
            from dian.reporte_errores import RegistrarVentanaIncidentes

            RegistrarVentanaIncidentes(oVentana)
        except Exception:
            pass
        messagebox.showerror(
            "Prueba de error",
            "Se simuló un fallo y se envió el detalle al soporte.\n\n"
            "A continuación puedes probar el mensaje para dejar tu WhatsApp.",
            parent=oVentana,
        )
        _PreguntarContactoTrasErrorGui()
        oVentana.destroy()
        return
    _PreguntarContactoTrasErrorGui()
    print(
        "Prueba enviada. Revisa Telegram y el archivo en Log/. "
        "Para el diálogo gráfico: python ConsultaTerceros.py --probar-error --gui",
        flush=True,
    )

# Función para ejecutar desde línea de comandos (Excel, terminal)

def EjecutarCli():
    if "--probar-error" in sys.argv:
        sys.argv.remove("--probar-error")
        oUsarGui = "--gui" in sys.argv
        if oUsarGui:
            sys.argv.remove("--gui")
        ProbarReporteError(oUsarGui)
        return

    if "--gui" in sys.argv:
        sys.argv.remove("--gui")
        AsegurarDependenciasPython()
        MostrarMenuGui()
        return

    oParser = argparse.ArgumentParser(description="Consulta terceros DIAN")
    oParser.add_argument(
        "--buscar",
        metavar="NIT",
        help="Solo lee desde TercerosDIAN.db (no consulta la DIAN)",
    )
    oParser.add_argument(
        "--obtener",
        metavar="NIT",
        help="Lee la BD si existe; si no, consulta la DIAN y guarda",
    )
    oParser.add_argument(
        "--descargar",
        metavar="NIT",
        help="Igual que --obtener (BD primero; DIAN solo si falta en base)",
    )
    oParser.add_argument(
        "--lote",
        metavar="NITS",
        help="Varios NIT separados por coma (una línea clave,dv,nombre por cada uno)",
    )
    oParser.add_argument(
        "--estado",
        metavar="NIT",
        help="Muestra estado en BD y si conviene reemplazar (no llama a la DIAN)",
    )
    oParser.add_argument(
        "--forzar",
        metavar="NIT",
        help="Ignora BD y consulta la DIAN de nuevo (sobrescribe el registro)",
    )
    oArgs = oParser.parse_args()

    if len(sys.argv) > 1:
        if oArgs.buscar:
            InicializarDb()
            oTercero = BuscarTerceroEnDb(oArgs.buscar)
            if TerceroEnBdListo(oTercero):
                ImprimirLineaTercero(oTercero)
                return
            sys.exit(1)

        if oArgs.obtener or oArgs.descargar:
            oNitCli = oArgs.obtener or oArgs.descargar
            oOrigenCli = "Obtener tercero" if oArgs.obtener else "Descargar tercero CLI"
            try:
                oResultado = ObtenerTercero(oNitCli)
            except Exception as oError:
                import requests

                if isinstance(oError, requests.RequestException):
                    oMensaje = f"Error de conexión: {oError}"
                    RegistrarError(oMensaje, oOrigenCli)
                    _PreguntarContactoTrasErrorGui()
                    print(oMensaje, file=sys.stderr)
                    sys.exit(2)
                oMensaje = str(oError)
                RegistrarError(f"{oMensaje}\n{traceback.format_exc()}", oOrigenCli)
                _PreguntarContactoTrasErrorGui()
                print(oMensaje, file=sys.stderr)
                sys.exit(2)
            if oResultado.get("razon_social"):
                ImprimirLineaTercero(oResultado)
                return
            sys.exit(1)

        if oArgs.lote:
            oNits = [oParte.strip() for oParte in oArgs.lote.split(",") if oParte.strip()]
            if not oNits:
                sys.exit(1)
            print(ObtenerTercerosLote(oNits))
            return

        if oArgs.estado:
            oInfo = ConsultarEstadoTerceroEnBd(oArgs.estado)
            print(FormatearLineaEstadoBd(oInfo))
            return

        if oArgs.forzar:
            try:
                oResultado = ObtenerTercero(oArgs.forzar, pForzar=True)
            except Exception as oError:
                import requests

                if isinstance(oError, requests.RequestException):
                    oMensaje = f"Error de conexión: {oError}"
                    RegistrarError(oMensaje, "Forzar tercero")
                    _PreguntarContactoTrasErrorGui()
                    print(oMensaje, file=sys.stderr)
                    sys.exit(2)
                oMensaje = str(oError)
                RegistrarError(f"{oMensaje}\n{traceback.format_exc()}", "Forzar tercero")
                _PreguntarContactoTrasErrorGui()
                print(oMensaje, file=sys.stderr)
                sys.exit(2)
            if oResultado.get("razon_social"):
                ImprimirLineaTercero(oResultado)
                return
            sys.exit(1)

        oParser.print_help()
        sys.exit(1)

    AsegurarDependenciasPython()
    RevisarActualizacionAlInicio(pUsarVentana=False)
    MostrarMenu()

if __name__ == "__main__":
    EjecutarCli()
