"""Panel Buscar, como Spotlight: un campo grande y, debajo, las apps que más abrís (vacío) o los resultados (apps, archivos
recientes, una cuenta, la web). Todo el filtrado es en memoria (apps_indice): escribir no lanza procesos. Dos alturas fijas, así el
panel no se agranda y achica en cada tecla. Enter ejecuta la fila elegida (por defecto la primera). El texto vive en ui['texto'] y
en datos['q']."""
import os
from urllib.parse import quote_plus

from .. import apps_indice as AI, colores as C, medidas as M, piezas as P, widgets as W

NOMBRE, ANCHO = "buscar", M.MENUS["buscar"][0]
URL_WEB = "https://duckduckgo.com/?q="
FILAS = 7                                   # filas reservadas cuando hay búsqueda (6 resultados + la web)
CAMPO_H, T_CAMPO = 58, 24
FILA_ALTO, ICONO_PX = 48, 32
SUGERIDAS, CELDA_H, ICONO_SUG = 6, 104, 52

_PAPEL = ("documento", "azul")
_TIPOS = {".pdf": ("documento", "rojo"), ".xlsx": ("documento", "verde"), ".ods": ("documento", "verde"), ".csv": ("documento", "verde"),
          ".pptx": ("documento", "naranja"), ".odp": ("documento", "naranja"), ".png": ("pantalla", "celeste"), ".jpg": ("pantalla", "celeste"),
          ".jpeg": ("pantalla", "celeste"), ".webp": ("pantalla", "celeste"), ".svg": ("pantalla", "celeste"), ".mp4": ("video", "violeta"),
          ".mkv": ("video", "violeta"), ".mov": ("video", "violeta"), ".mp3": ("nota", "rojo"), ".flac": ("nota", "rojo"), ".wav": ("nota", "rojo"),
          ".zip": ("disco", "gris"), ".gz": ("disco", "gris")}      # archivo -> dibujo y color de su placa


def _app(a):
    return dict(id="app:" + a["id"], titulo=AI.nombre_corto(a["nombre"]), sub=a.get("gen", ""), tipo="Aplicación", app=a["nombre"], icono=a["icono"])


def fixture():
    return {"q": "", "apps": [dict(id=i, nombre=n, icono=i, gen="") for i, n in (
        ("librewolf", "LibreWolf"), ("claude-desktop", "Claude"), ("discord", "Discord"), ("spotify", "Spotify"), ("org.kde.dolphin", "Dolphin"),
        ("obsidian", "Obsidian"))]}


def cargar(io=None):
    return {"q": "", "apps": AI.sugeridas(SUGERIDAS)}


def _resultados(q):
    """Lista de dicts (id, titulo, sub, tipo, ícono) con tope 7, más la fila de la web al final."""
    items = []
    c = AI.calcular(q)
    if c is not None:
        items.append(dict(id="calc", titulo=c, sub=q.strip() + " =", tipo="Cálculo", placa=("igual", "naranja"), accion="Copiar", valor=c))
    items += [_app(a) for a in AI.buscar_apps(q, 7)]
    for r in AI.recientes(q, 2):
        items.append(dict(id="arch:" + r["ruta"], titulo=r["nombre"], sub=r["carpeta"], tipo="Archivo",
                          placa=_TIPOS.get(os.path.splitext(r["ruta"])[1].lower(), _PAPEL)))
    items = items[:FILAS - 1]
    items.append(dict(id="web", titulo="Buscar «" + q.strip() + "» en la web", sub="", tipo="Web", placa=("mundo", "azul")))
    return items


def _superficie(it):
    return AI.placa(*it["placa"]) if it.get("placa") else AI.icono_de_app(it["app"], it["icono"])


def _campo(L, q, items):
    """Campo: lo escrito, el cursor y, en gris, lo que falta del primer resultado (como completa Spotlight)."""
    prim = items[0] if items else None
    falta = ""
    if prim and prim["id"].startswith("app:") and AI._norm(prim["titulo"]).startswith(AI._norm(q)):
        falta = prim["titulo"][len(q):]

    def fn(cr, ui, x, y, w):
        cy = y + CAMPO_H / 2
        t = ui.get("texto", "") or q
        elegido = next((it for it in items if it["id"] == ui.get("foco")), prim)
        P.glifo(cr, "lupa", x + 11, cy, 23, C.C2)
        xt, anc = x + 38, w - 38 - (46 if elegido else 0)
        ty = cy - P.alto(cr, T_CAMPO) / 2
        a = W.medir(cr, t, T_CAMPO)[0] if t else 0
        corre = max(0, a + 4 - anc)                              # texto más largo que el campo: se ve el final, donde se escribe
        cr.save()
        cr.rectangle(xt - 1, y, anc + 2, CAMPO_H)
        cr.clip()
        if t:
            W.texto(cr, t, xt - corre, ty, T_CAMPO, C.TEXTO_C)
        else:
            W.texto(cr, "Buscar", xt + 4, ty, T_CAMPO, C.C3)
        if falta and not corre and elegido is prim:
            W.texto(cr, falta, xt + a, ty, T_CAMPO, C.C3, 400, max(1, anc - a))
        P.lleno(cr, xt - corre + a, cy - 14, 2, 28, 1, C.TEXTO_C)
        cr.restore()
        if elegido:
            P.logo(cr, _superficie(elegido), x + w - 34, cy - 17, 34)
    P.tarjeta(L, CAMPO_H, fn, gap=8)


def _tecla_enter(cr, xr, cy):
    """La tecla Enter, dibujada. Devuelve su ancho."""
    w, h = 28, 22
    P.lleno(cr, xr - w, cy - h / 2, w, h, 6, P.ELEGIDO)
    cx = xr - w / 2
    cr.new_path()
    cr.move_to(cx + 5, cy - 4)
    cr.line_to(cx + 5, cy + 1.5)
    cr.line_to(cx - 5, cy + 1.5)
    cr.move_to(cx - 2, cy - 1.5)
    cr.line_to(cx - 5, cy + 1.5)
    cr.line_to(cx - 2, cy + 4.5)
    cr.set_source_rgba(*C.TEXTO_C)
    cr.set_line_width(1.5)
    cr.set_line_cap(1)
    cr.set_line_join(1)
    cr.stroke()
    return w


def _fila(L, it):
    x0, w0 = L.xi, L.wi
    L.zona(it["id"], "fila", (x0, L.y, w0, FILA_ALTO), valor=it.get("valor"))

    def fn(cr, m, ui, y):
        sel = (ui.get("foco") or L.extra["enter_id"]) == it["id"]
        cy = y + FILA_ALTO / 2
        if sel:
            P.lleno(cr, x0, y, w0, FILA_ALTO, 14, P.CONTROL)
        P.realce(cr, x0, y, w0, FILA_ALTO, 14, ui.get("hover") == it["id"] and not sel)
        P.logo(cr, _superficie(it), x0 + 12, cy - ICONO_PX / 2, ICONO_PX)
        xt, xr = x0 + 12 + ICONO_PX + 14, x0 + w0 - 14
        yc = cy - P.alto(cr, P.T_CHICO) / 2
        if sel:
            xr -= _tecla_enter(cr, xr, cy) + 8
            xr -= P.letra(cr, it.get("accion", "Abrir"), xr, yc, P.T_CHICO, C.C2, der=True) + 14
        else:
            xr -= P.letra(cr, it["tipo"], xr, yc, P.T_CHICO, C.C3, der=True) + 14
        px, peso = (P.T_SUB, 600) if it["id"] == "calc" else (P.T_TXT, 500)
        base = cy - P.alto(cr, px, peso) / 2 + W.linea_base(cr, px, peso)
        a = P.letra(cr, it["titulo"], xt, base, px, C.TEXTO_C, peso, xr - xt, base=True)
        xs = xt + a + 10
        if it["sub"] and xs + 50 < xr:
            P.letra(cr, it["sub"], xs, base, P.T_CHICO, C.C3, 400, xr - xs, base=True)
    L.bloque(FILA_ALTO, fn, gap=0)


def _sugerencias(L, apps):
    """Las apps de siempre, a un toque: ícono grande y nombre."""
    items = [_app(a) for a in apps[:SUGERIDAS]]
    x0, y0, cw = L.xi, L.y, L.wi / SUGERIDAS
    for k, it in enumerate(items):
        L.zona(it["id"], "fila", (x0 + k * cw + 3, y0, cw - 6, CELDA_H))

    def fn(cr, m, ui, y):
        for k, it in enumerate(items):
            x, w = x0 + k * cw + 3, cw - 6
            foco = ui.get("foco") == it["id"]
            if foco:
                P.lleno(cr, x, y, w, CELDA_H, 16, P.CONTROL)
            P.realce(cr, x, y, w, CELDA_H, 16, ui.get("hover") == it["id"] and not foco, .10)
            P.logo(cr, _superficie(it), x + (w - ICONO_SUG) / 2, y + 12, ICONO_SUG)
            tw = min(w - 8, W.medir(cr, it["titulo"], P.T_CHICO, 500)[0])
            W.texto(cr, it["titulo"], x + (w - tw) / 2, y + 12 + ICONO_SUG + 9, P.T_CHICO, C.TEXTO_C if foco or ui.get("hover") == it["id"] else C.C2, 500, tw + 1)
    L.bloque(CELDA_H, fn)


def construir(datos, ahora=None, cr=None):
    datos = datos or {}
    q = datos.get("q", "")
    L = P.abrir(NOMBRE, cr)
    L.extra["campo"] = "campo"
    if not q.strip():
        _campo(L, q, [])
        if datos.get("apps"):
            _sugerencias(L, datos["apps"])
        return L.fin()
    items = _resultados(q)
    L.extra["enter_id"] = items[0]["id"]
    _campo(L, q, items)
    for it in items:
        _fila(L, it)
    L.y += (FILAS - len(items)) * FILA_ALTO                      # altura fija: se reservan las filas que no se usaron
    return L.fin()


def reducir(datos, accion, io):
    d = dict(datos or {})
    i = accion.get("id", "")
    if accion.get("tipo") == "texto":
        d["q"] = accion.get("valor") or ""
    elif i.startswith("app:"):
        io.lanzar(["gtk-launch", i[4:]])
        d["cerrar"] = True
    elif i.startswith("arch:"):
        io.lanzar(["xdg-open", i[5:]])
        d["cerrar"] = True
    elif i == "calc":
        v = AI.calcular(d.get("q", "")) or ""
        if v:
            io.lanzar(["wl-copy", v])
        d["cerrar"] = True
    elif i == "web":
        t = (accion.get("texto") or d.get("q") or "").strip()
        if t:
            io.abrir(URL_WEB + quote_plus(t))
            d["cerrar"] = True
    return d
