from pathlib import Path

oNombreArchivoFaSolid = "fa-solid-900.ttf"

oCaracteresIconoGui = {
    "instalar": "\uf019",
    "masiva": "\uf0ca",
    "reconsultar": "\uf2f1",
    "borrar": "\uf2ed",
    "salir": "\uf2f5",
    "limpiar": "\uf12d",
    "editar": "\uf044",
    "detalle": "\uf05a",
    "actualizar": "\uf2f9",
}

# Función para la ruta de fa-solid-900.ttf en App/fonts

def RutaFuenteFaSolid(pDirectorioApp):
    return Path(pDirectorioApp).resolve() / "fonts" / oNombreArchivoFaSolid

# Función para el carácter Unicode de un icono de la barra

def CaracterIconoGui(pClave):
    return oCaracteresIconoGui.get(pClave, "")

# Función para crear la fuente Font Awesome en tkinter (mantener referencia viva)

def CrearFuenteIconosGui(pVentana, pDirectorioApp, pTam=11):
    import tkinter as tk
    import tkinter.font as tkfont

    oRuta = RutaFuenteFaSolid(pDirectorioApp)
    if not oRuta.is_file():
        return None
    try:
        return tkfont.Font(root=pVentana, file=str(oRuta), size=pTam)
    except (OSError, tk.TclError):
        return None