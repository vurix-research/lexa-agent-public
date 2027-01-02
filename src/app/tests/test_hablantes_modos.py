"""La transcripción se tiene que leer en los cuatro modos (claro/oscuro, con y sin transparencia).

El error que cubre: los fondos suaves de cada hablante eran claros fijos y se aplicaban también en
oscuro, con letras blancas encima. Acá se arma el peor fondo posible de cada modo (fondo de pantalla
→ ventana → panel de lectura → fondo de la intervención) y se exige 4,5:1 para el nombre, el texto,
la hora y el ícono de copiar.
"""
import re

import pytest

from flow_lexa import css, fondo, hablantes

MINIMO = 4.5


def _color(txt):
    """'#rrggbb' o 'rgba(r, g, b, a)' → (r, g, b, a)."""
    txt = txt.strip()
    if txt.startswith("#"):
        return tuple(int(txt[i:i + 2], 16) for i in (1, 3, 5)) + (1.0,)
    n = [float(x) for x in re.findall(r"[\d.]+", txt)]
    return (n[0], n[1], n[2], n[3] if len(n) > 3 else 1.0)


def _sobre(arriba, abajo):
    r, g, b, a = arriba
    return tuple(c * a + d * (1 - a) for c, d in zip((r, g, b), abajo[:3]))


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(c)) for c in rgb[:3])


def _ventana_vidrio_claro():
    m = re.search(r"window\.flow-lexa\.tema-liquido\.vidrio-claro \{\s*background-color: (rgba\([^)]*\))", css.CSS)
    assert m, "falta el vidrio claro sobre fondo oscuro"
    return m.group(1)


# modo de la paleta, ventana, y el fondo de pantalla que peor le cae a ese modo.
_GRIS = (fondo.BRILLO_OSCURO,) * 3   # el fondo más oscuro con el que el claro sigue usando letras negras
CASOS = {
    "claro": ("claro", css._VIDRIO["claro"]["ventana"], (0, 0, 0)),
    "oscuro": ("oscuro", css._VIDRIO["oscuro"]["ventana"], (255, 255, 255)),
    "transp_oscuro": ("transp_oscuro", css._VIDRIO["transp_oscuro"]["ventana"], (255, 255, 255)),
    "transp_claro": ("transp_claro", css._VIDRIO["transp_claro"]["ventana"], _GRIS),
    # Claro transparente sobre un fondo de pantalla oscuro: usa las letras y la paleta del oscuro.
    "vidrio_claro": ("transp_oscuro", _ventana_vidrio_claro(), (255, 255, 255)),
}


def _fondo_intervencion(caso, i):
    modo, ventana, pantalla = CASOS[caso]
    base = _sobre(_color(ventana), pantalla)
    base = _sobre(_color(css._FINO[modo]["lectura"]), base)
    return _sobre(hablantes.paleta(modo)[i]["bg"], base)


@pytest.mark.parametrize("caso", list(CASOS))
def test_transcripcion_se_lee_en_cada_modo(caso):
    modo = CASOS[caso][0]
    tintas = {
        "texto": css._FINO[modo]["tinta"],
        "hora y copiar": css._FINO[modo]["tinta2"],
    }
    for i, d in enumerate(hablantes.paleta(modo)):
        bg = _hex(_fondo_intervencion(caso, i))
        for que, color in {"nombre": d["fg"], **tintas}.items():
            c = hablantes.contraste(color, bg)
            assert c >= MINIMO, (caso, hablantes.NOMBRES_PALETA[i], que, color, bg, round(c, 2))


def test_cada_modo_tiene_sus_colores_en_el_css():
    for modo in hablantes.MODOS:
        raiz = hablantes._RAIZ[modo]
        for i, d in enumerate(hablantes.paleta(modo)):
            r, g, b, a = d["bg"]
            assert f"{raiz} box.intervencion.habla-{i} {{\n    background: rgba({r}, {g}, {b}, {a});" in css.CSS
            assert f"{raiz} label.quien-habla.habla-{i}" in css.CSS
    # El fondo suave del oscuro no puede ser uno claro: ese era el error.
    for modo in ("oscuro", "transp_oscuro"):
        for d in hablantes.paleta(modo):
            assert max(d["bg"][:3]) < 90, (modo, d)


def test_el_nombre_del_responsable_se_lee_sin_fondo_propio():
    """En Tareas e Inicio el nombre va suelto sobre la tarjeta, sin el fondo de la intervención."""
    for caso in ("oscuro", "transp_oscuro"):
        modo, ventana, _pantalla = CASOS[caso]
        # Sobre el fondo de pantalla real de un modo oscuro (oscuro): la tarjeta apenas aclara.
        base = _sobre(_color(ventana), (20, 20, 24))
        base = _sobre(_color(css._VIDRIO[modo]["tarjeta"]), base)
        for i, d in enumerate(hablantes.paleta(modo)):
            assert hablantes.contraste(d["fg"], _hex(base)) >= MINIMO, (caso, i)
    base = _sobre(_color(css._VIDRIO["claro"]["tarjeta"]), _sobre(_color(css._VIDRIO["claro"]["ventana"]), (0, 0, 0)))
    for i, d in enumerate(hablantes.paleta("claro")):
        assert hablantes.contraste(d["fg"], _hex(base)) >= MINIMO, ("claro", i)
