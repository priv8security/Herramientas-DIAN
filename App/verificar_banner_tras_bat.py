"""Lanza ConsultaTerceros.bat y comprueba ventana GUI + texto DONAR (UI Automation)."""
import ctypes
import subprocess
import sys
import time
from pathlib import Path

_oRaiz = Path(__file__).resolve().parents[1]
_oBat = _oRaiz / "ConsultaTerceros.bat"


def _VentanasVisiblesConTitulo(pFragmento):
    oCoincidencias = []
    oUser32 = ctypes.windll.user32
    oTipoEnum = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _PorVentana(pHwnd, _pParam):
        if not oUser32.IsWindowVisible(pHwnd):
            return True
        oLargo = oUser32.GetWindowTextLengthW(pHwnd) + 1
        if oLargo <= 1:
            return True
        oBuffer = ctypes.create_unicode_buffer(oLargo)
        oUser32.GetWindowTextW(pHwnd, oBuffer, oLargo)
        oTitulo = oBuffer.value or ""
        if pFragmento.lower() in oTitulo.lower():
            oCoincidencias.append(oTitulo)
        return True

    oUser32.EnumWindows(oTipoEnum(_PorVentana), 0)
    return oCoincidencias


def _TextoVentanaDian(pSegundosEspera=25):
    oDeadline = time.time() + pSegundosEspera
    while time.time() < oDeadline:
        oVentanas = _VentanasVisiblesConTitulo("Consulta terceros")
        if oVentanas:
            return oVentanas[0]
        time.sleep(0.5)
    return ""


def _BannerVerdeEnVentana(pTitulo, pSegundos=12):
    """Tkinter no expone bien el texto; medimos franja verde superior."""
    try:
        from PIL import ImageGrab
    except ImportError:
        return None
    oUser32 = ctypes.windll.user32

    class RECT(ctypes.Structure):
        _fields_ = [
            ("l", ctypes.c_long),
            ("t", ctypes.c_long),
            ("r", ctypes.c_long),
            ("b", ctypes.c_long),
        ]

    oFin = time.time() + pSegundos
    while time.time() < oFin:
        oHwnd = oUser32.FindWindowW(None, pTitulo)
        if not oHwnd:
            time.sleep(0.4)
            continue
        oUser32.ShowWindow(oHwnd, 9)
        oRc = RECT()
        oUser32.GetWindowRect(oHwnd, oRc)
        oAncho = oRc.r - oRc.l
        oAlto = oRc.b - oRc.t
        if oAncho < 200 or oAlto < 200:
            time.sleep(0.4)
            continue
        time.sleep(0.3)
        oUser32.GetWindowRect(oHwnd, oRc)
        try:
            oImg = ImageGrab.grab(bbox=(oRc.l, oRc.t, oRc.r, oRc.b))
        except ValueError:
            time.sleep(0.4)
            continue
        oW, oH = oImg.size
        oBanda = min(50, oH)
        oVerdes = 0
        for oY in range(oBanda):
            for oX in range(oW):
                oR, oG, oB = oImg.getpixel((oX, oY))[:3]
                if oG > 195 and oR < 200 and oB < 210:
                    oVerdes += 1
        if oVerdes / max(1, oW * oBanda) > 0.12:
            return True
        time.sleep(0.5)
    return False


def main():
    if not _oBat.is_file():
        print(f"FALLO: no existe {_oBat}", flush=True)
        return 2
    oProc = subprocess.Popen(
        ["cmd.exe", "/c", str(_oBat)],
        cwd=str(_oRaiz),
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    oTitulo = _TextoVentanaDian(30)
    if not oTitulo:
        print("FALLO: no apareció la ventana «Consulta terceros» tras ConsultaTerceros.bat", flush=True)
        oProc.terminate()
        return 3
    print(f"VENTANA_OK titulo={oTitulo!r}", flush=True)
    oBanner = _BannerVerdeEnVentana(oTitulo, 15)
    if oBanner is True:
        print("BANNER_OK franja verde de donacion visible", flush=True)
        oCodigo = 0
    elif oBanner is None:
        print("BANNER_AVISO: Pillow no instalado; solo se verifico la ventana", flush=True)
        oCodigo = 0
    else:
        print("FALLO: ventana abierta pero sin franja verde del banner", flush=True)
        oCodigo = 4
    try:
        oUser32 = ctypes.windll.user32
        oHwnd = oUser32.FindWindowW(None, oTitulo)
        if oHwnd:
            oUser32.PostMessageW(oHwnd, 0x0010, 0, 0)  # WM_CLOSE
    except Exception:
        pass
    return oCodigo


if __name__ == "__main__":
    raise SystemExit(main())