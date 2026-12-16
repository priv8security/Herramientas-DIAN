"""Aplica espaciado: 1 línea entre funciones; 1 línea entre # y def/class/function."""
import re
import sys
from pathlib import Path


def _es_def_o_function(p_linea):
    o_s = p_linea.lstrip()
    return o_s.startswith(("def ", "async def ", "class ", "function "))


def _es_decorador_metodo(p_linea):
    return p_linea.lstrip().startswith(("@staticmethod", "@classmethod"))


def normalizar_lineas(p_lineas):
    o_out = []
    for o_linea in p_lineas:
        o_es_def = _es_def_o_function(o_linea)
        o_es_decor = _es_decorador_metodo(o_linea)
        if o_es_def and o_out and o_out[-1].lstrip().startswith("@"):
            o_out.append(o_linea)
            continue
        if (o_es_def or o_es_decor) and o_out:
            o_ant = o_out[-1]
            if o_ant.strip() == "":
                pass
            elif o_ant.lstrip().startswith("#"):
                o_out.append("")
            else:
                o_out.append("")
        o_out.append(o_linea)
    return o_out


def normalizar_texto(p_texto):
    o_lineas = p_texto.splitlines()
    if o_lineas and o_lineas[0].startswith("\ufeff"):
        o_lineas[0] = o_lineas[0].lstrip("\ufeff")
    o_out = normalizar_lineas(o_lineas)
    o_texto = "\n".join(o_out)
    o_texto = re.sub(
        r"(?m)^(# .+)\n(?=def |class |function |@staticmethod|@classmethod)",
        r"\1\n\n",
        o_texto,
    )
    o_texto = re.sub(r"(?m)^    @staticmethod\n\n    def ", "    @staticmethod\n    def ", o_texto)
    o_texto = re.sub(r"(?m)^    @classmethod\n\n    def ", "    @classmethod\n    def ", o_texto)
    while "\n\n\n" in o_texto:
        o_texto = o_texto.replace("\n\n\n", "\n\n")
    if not o_texto.endswith("\n"):
        o_texto += "\n"
    return o_texto


def main():
    o_raiz = Path(__file__).resolve().parents[2]
    o_cambios = []
    for o_pat in ("**/*.py", "**/*.ps1"):
        for o_ruta in sorted(o_raiz.glob(o_pat)):
            o_rel = str(o_ruta.relative_to(o_raiz))
            if "__pycache__" in o_rel or "CacheInstaladores" in o_rel:
                continue
            if o_ruta.name.startswith("_normalizar_espaciado"):
                continue
            o_ant = o_ruta.read_text(encoding="utf-8")
            o_nuevo = normalizar_texto(o_ant)
            if o_nuevo != o_ant:
                o_ruta.write_text(o_nuevo, encoding="utf-8")
                o_cambios.append(o_rel)
    for o_rel in o_cambios:
        print(o_rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())