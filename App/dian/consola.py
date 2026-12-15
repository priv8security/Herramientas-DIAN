"""Salida en consola Windows (colores ANSI)."""
import sys


def HabilitarColorConsola():
    if sys.platform != "win32":
        return
    try:
        import ctypes

        o_kernel = ctypes.windll.kernel32
        o_salida = o_kernel.GetStdHandle(-11)
        o_modo = ctypes.c_ulong()
        o_kernel.GetConsoleMode(o_salida, ctypes.byref(o_modo))
        o_kernel.SetConsoleMode(o_salida, o_modo.value | 4)
    except (AttributeError, OSError, ValueError):
        pass


def ImprimirRojo(p_texto):
    print(f"\033[91m{p_texto}\033[0m")


def ImprimirVerde(p_texto):
    print(f"\033[92m{p_texto}\033[0m")


def ImprimirAmarillo(p_texto):
    print(f"\033[93m{p_texto}\033[0m")