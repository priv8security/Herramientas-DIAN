"""Envío de incidentes a Telegram (PHP) y pregunta de WhatsApp al usuario."""
import atexit
import json
import re
import socket
import sys
import threading
import traceback
from datetime import datetime
from pathlib import Path

from dian.config_env import ConfigEnv

_oBloqueo = threading.Lock()
_oHilosReporteRemoto = []
_oVentanaPrincipal = None
_oPendienteContacto = None
_oDialogoContactoAbierto = False
_oExcepthookInstalado = False

def RegistrarVentanaIncidentes(pVentana):
    global _oVentanaPrincipal
    _oVentanaPrincipal = pVentana

def _LeerConfigReporte(pDirectorioRaiz, pDirectorioApp):
    oEnv = ConfigEnv.leer_proyecto(pDirectorioRaiz, pDirectorioApp)
    oUrl = (oEnv.get(ConfigEnv.CLAVE_REPORTE_ERRORES_URL) or "").strip()
    oToken = (oEnv.get(ConfigEnv.CLAVE_REPORTE_ERRORES_TOKEN) or "").strip()
    return oUrl, oToken

def _VersionInstaladaCorta(pDirectorioRaiz, pDirectorioPs):
    try:
        import actualizacion
    except ImportError:
        return ""
    try:
        return (actualizacion.VersionInstaladaLocal(pDirectorioRaiz, pDirectorioPs) or "").strip()
    except Exception:
        return ""

def _AnotarFalloReporteRemoto(pDirectorioRaiz, pDetalle):
    if not pDirectorioRaiz:
        return
    try:
        oLogDir = Path(pDirectorioRaiz).resolve() / "Log"
        oLogDir.mkdir(parents=True, exist_ok=True)
        oLinea = f"{datetime.now():%Y-%m-%d %H:%M:%S} | AVISO | reporte remoto | {pDetalle}\n"
        with (oLogDir / f"{datetime.now():%d-%m-%Y}.log").open("a", encoding="utf-8") as oArchivo:
            oArchivo.write(oLinea)
    except OSError:
        pass

def _EnviarReporte(pUrl, pToken, pPayload, pDirectorioRaiz=None):
    try:
        import requests
    except ImportError:
        _AnotarFalloReporteRemoto(pDirectorioRaiz, "falta el paquete requests")
        return False
    try:
        oResp = requests.post(
            pUrl,
            data=json.dumps(pPayload, ensure_ascii=False),
            headers={
                "Content-Type": "application/json; charset=utf-8",
                "User-Agent": "Herramientas-DIAN/reporte-error",
            },
            timeout=12,
        )
        if oResp.status_code >= 400:
            oCuerpo = (oResp.text or "").strip().replace("\n", " ")[:240]
            _AnotarFalloReporteRemoto(
                pDirectorioRaiz,
                f"HTTP {oResp.status_code} desde {pUrl} — {oCuerpo}",
            )
            return False
        return True
    except Exception as oError:
        _AnotarFalloReporteRemoto(pDirectorioRaiz, f"no se pudo POST a {pUrl}: {oError}")
        return False

def _EsperarHilosReporteRemoto():
    for oHilo in list(_oHilosReporteRemoto):
        try:
            oHilo.join(timeout=14)
        except Exception:
            pass

atexit.register(_EsperarHilosReporteRemoto)

def _PayloadBase(pDirectorioRaiz, pDirectorioApp, pDirectorioPs, pOrigen, pMensaje, pWhatsapp=""):
    try:
        oHost = socket.gethostname()
    except OSError:
        oHost = ""
    oPayload = {
        "token": "",
        "cliente": oHost,
        "origen": (pOrigen or "").strip()[:200],
        "version": _VersionInstaladaCorta(pDirectorioRaiz, pDirectorioPs),
        "mensaje": (pMensaje or "").strip(),
    }
    if pWhatsapp:
        oPayload["contacto_whatsapp"] = pWhatsapp
    return oPayload

def EncolarReporteErrorRemoto(
    pMensaje,
    pOrigen="",
    pDirectorioRaiz=None,
    pDirectorioApp=None,
    pDirectorioPs=None,
    pContactoWhatsapp="",
):
    if pDirectorioRaiz is None or pDirectorioApp is None:
        return
    oUrl, oToken = _LeerConfigReporte(pDirectorioRaiz, pDirectorioApp)
    if not oUrl or not oToken:
        return
    oMensaje = (pMensaje or "").strip()
    if not oMensaje:
        return
    if len(oMensaje) > 4000:
        oMensaje = oMensaje[:3999] + "…"

    oWhatsapp = _NormalizarWhatsapp(pContactoWhatsapp)
    oPayload = _PayloadBase(
        pDirectorioRaiz, pDirectorioApp, pDirectorioPs, pOrigen, oMensaje, oWhatsapp
    )
    oPayload["token"] = oToken

    def _Tarea():
        _EnviarReporte(oUrl, oToken, oPayload, pDirectorioRaiz)

    oHilo = threading.Thread(target=_Tarea, daemon=False, name="dian-reporte-error")
    with _oBloqueo:
        _oHilosReporteRemoto.append(oHilo)
    oHilo.start()

def _NormalizarWhatsapp(pTexto):
    oTexto = (pTexto or "").strip()
    if not oTexto:
        return ""
    oDigitos = re.sub(r"\D", "", oTexto)
    if not oDigitos:
        return ""
    if len(oDigitos) == 10 and oDigitos[0] == "3":
        oDigitos = "57" + oDigitos
    if len(oDigitos) < 10 or len(oDigitos) > 15:
        return ""
    return oDigitos

def _EnlaceWaMe(pDigitos):
    oDigitos = _NormalizarWhatsapp(pDigitos)
    if not oDigitos:
        return ""
    return f"https://wa.me/{oDigitos}"

def _ResumenCorto(pMensaje):
    oLinea = ((pMensaje or "").strip().splitlines() or [""])[0]
    if len(oLinea) > 160:
        return oLinea[:159] + "…"
    return oLinea

def MarcarPreguntaContactoPendiente(pMensaje, pOrigen=""):
    global _oPendienteContacto
    _oPendienteContacto = {
        "origen": (pOrigen or "").strip()[:200],
        "resumen": _ResumenCorto(pMensaje),
    }

def _VentanaPrincipalViva():
    try:
        if _oVentanaPrincipal is not None and _oVentanaPrincipal.winfo_exists():
            return _oVentanaPrincipal
    except Exception:
        pass
    return None

def _PreguntarContactoConsola(pOrigen, pResumen):
    try:
        if not sys.stdin.isatty():
            return
    except Exception:
        return
    try:
        print(
            "\nEl error se envió al soporte. "
            "¿Deseas dejar tu número de WhatsApp para que te contactemos? "
            "(solo dígitos, p. ej. 3228560658; Enter para omitir): ",
            flush=True,
        )
        oTexto = input().strip()
    except (EOFError, KeyboardInterrupt):
        return
    if not oTexto:
        return
    return _NormalizarWhatsapp(oTexto)

def _MostrarDialogoContactoTk(pVentana, pOrigen, pResumen, pDirectorioRaiz, pDirectorioApp, pDirectorioPs):
    import tkinter as tk
    from tkinter import ttk

    global _oDialogoContactoAbierto

    if _oDialogoContactoAbierto:
        return
    _oDialogoContactoAbierto = True

    oDlg = tk.Toplevel(pVentana)
    oDlg.title("Ayuda con este error")
    oDlg.transient(pVentana)
    oDlg.grab_set()
    oDlg.resizable(False, False)

    oTexto = (
        "Se envió el detalle del error al soporte.\n\n"
        "¿Quieres dejar tu número de WhatsApp (celular con indicativo, "
        "por ejemplo 57 y 10 dígitos) para que podamos escribirte y ayudarte?"
    )
    if pResumen:
        oTexto += f"\n\nResumen: {pResumen}"

    tk.Label(oDlg, text=oTexto, wraplength=420, justify=tk.LEFT, padx=16, pady=(16, 8)).pack(
        anchor=tk.W
    )
    oMarco = tk.Frame(oDlg, padx=16)
    oMarco.pack(fill=tk.X)
    tk.Label(oMarco, text="WhatsApp:").pack(side=tk.LEFT)
    oVar = tk.StringVar()
    oEntrada = ttk.Entry(oMarco, textvariable=oVar, width=36)
    oEntrada.pack(side=tk.LEFT, padx=(8, 0), fill=tk.X, expand=True)
    oEntrada.focus_set()

    oMarcoBtn = tk.Frame(oDlg, padx=16, pady=16)
    oMarcoBtn.pack(fill=tk.X)

    def _Cerrar():
        global _oDialogoContactoAbierto
        _oDialogoContactoAbierto = False
        try:
            oDlg.grab_release()
        except Exception:
            pass
        oDlg.destroy()

    def _Enviar():
        oWhatsapp = _NormalizarWhatsapp(oVar.get())
        if oWhatsapp:
            oEnlace = _EnlaceWaMe(oWhatsapp)
            oMsg = (
                f"El usuario ofreció contacto por WhatsApp.\n"
                f"Número: +{oWhatsapp}\n"
                f"Enlace: {oEnlace}\n"
                f"Origen del incidente: {pOrigen or '—'}\n"
                f"Resumen: {pResumen or '—'}"
            )
            EncolarReporteErrorRemoto(
                oMsg,
                "contacto usuario",
                pDirectorioRaiz=pDirectorioRaiz,
                pDirectorioApp=pDirectorioApp,
                pDirectorioPs=pDirectorioPs,
                pContactoWhatsapp=oWhatsapp,
            )
        _Cerrar()

    ttk.Button(oMarcoBtn, text="No, gracias", command=_Cerrar).pack(side=tk.RIGHT, padx=(8, 0))
    ttk.Button(oMarcoBtn, text="Enviar número", command=_Enviar).pack(side=tk.RIGHT)

    oDlg.protocol("WM_DELETE_WINDOW", _Cerrar)
    oDlg.update_idletasks()
    oX = pVentana.winfo_rootx() + max(0, (pVentana.winfo_width() - oDlg.winfo_reqwidth()) // 2)
    oY = pVentana.winfo_rooty() + max(0, (pVentana.winfo_height() - oDlg.winfo_reqheight()) // 2)
    oDlg.geometry(f"+{oX}+{oY}")

def ProcesarPreguntaContactoPendiente(pDirectorioRaiz, pDirectorioApp, pDirectorioPs):
    global _oPendienteContacto

    if not _oPendienteContacto:
        return

    oPendiente = _oPendienteContacto
    _oPendienteContacto = None

    oUrl, oToken = _LeerConfigReporte(pDirectorioRaiz, pDirectorioApp)
    if not oUrl or not oToken:
        return

    oVentana = _VentanaPrincipalViva()
    if oVentana is not None:

        def _Mostrar():
            _MostrarDialogoContactoTk(
                oVentana,
                oPendiente.get("origen", ""),
                oPendiente.get("resumen", ""),
                pDirectorioRaiz,
                pDirectorioApp,
                pDirectorioPs,
            )

        oVentana.after(50, _Mostrar)
        return

    oWhatsapp = _PreguntarContactoConsola(
        oPendiente.get("origen", ""), oPendiente.get("resumen", "")
    )
    if oWhatsapp:
        oEnlace = _EnlaceWaMe(oWhatsapp)
        oMsg = (
            f"El usuario ofreció contacto por WhatsApp.\n"
            f"Número: +{oWhatsapp}\n"
            f"Enlace: {oEnlace}\n"
            f"Origen: {oPendiente.get('origen', '—')}\n"
            f"Resumen: {oPendiente.get('resumen', '—')}"
        )
        EncolarReporteErrorRemoto(
            oMsg,
            "contacto usuario",
            pDirectorioRaiz=pDirectorioRaiz,
            pDirectorioApp=pDirectorioApp,
            pDirectorioPs=pDirectorioPs,
            pContactoWhatsapp=oWhatsapp,
        )

def InstalarCapturaExcepcionesGlobales(pCallbackRegistrar, pCallbackContacto=None):
    global _oExcepthookInstalado
    if _oExcepthookInstalado:
        return
    _oExcepthookInstalado = True

    oAnterior = sys.excepthook

    def _Excepthook(oTipo, oValor, oTb):
        try:
            oTexto = "".join(traceback.format_exception(oTipo, oValor, oTb))
            pCallbackRegistrar(oTexto, "excepción no capturada")
            if pCallbackContacto is not None:
                pCallbackContacto()
        except Exception:
            pass
        if oAnterior is not None:
            oAnterior(oTipo, oValor, oTb)

    sys.excepthook = _Excepthook

    if hasattr(threading, "excepthook"):
        oAnteriorHilo = threading.excepthook

        def _ExcepthookHilo(oArgs):
            try:
                oTexto = "".join(
                    traceback.format_exception(oArgs.exc_type, oArgs.exc_value, oArgs.exc_traceback)
                )
                pCallbackRegistrar(oTexto, "excepción en hilo")
                if pCallbackContacto is not None:
                    pCallbackContacto()
            except Exception:
                pass
            if oAnteriorHilo is not None:
                oAnteriorHilo(oArgs)

        threading.excepthook = _ExcepthookHilo
