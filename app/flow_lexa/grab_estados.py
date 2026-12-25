"""Estados de Grabaciones que no son «todo bien»: sin clave de IA, sin modelo, fallo al resumir o
al transcribir, lista vacía. Lógica pura (sin GTK) para probarla; la pantalla solo pinta el resultado."""
from flow_lexa import textos as tx

FALLO = "fallo"
# Resúmenes viejos que en realidad eran un error y se guardaron como resumen.
TEXTOS_FALLO_VIEJOS = (tx.FALTA_KEY_TRANS, 
                       "No hay proveedor de IA configurado. Elegí uno en Ajustes → Conexiones (sugerido: Google Gemini, tiene nivel gratis; también Claude, OpenAI, OpenRouter u Ollama). La transcripción quedó guardada.",
                       "No pude resumir esta llamada.")


def estado_tras_resumen(datos, segs):
    """Estado que se guarda después de resumir: «fallo» si la IA no dio resumen y la transcripción
    existe (así la pantalla ofrece Reintentar). Sin transcripción no hay nada que reintentar aparte."""
    return FALLO if (datos.get("ok") is False and bool(segs)) else ""


def es_texto_fallo(txt):
    return (txt or "").strip() in TEXTOS_FALLO_VIEJOS


def es_fallo(estado, txt, en_proceso=False):
    return (not en_proceso) and (estado == FALLO or es_texto_fallo(txt))


def lista_vacia(q, filtro, hay_alguna):
    """Qué mensaje va en la lista vacía: «primera_vez» (sin grabaciones), «busqueda» o «filtro»."""
    q = (q or "").strip()
    if q:
        return "busqueda"
    if (filtro or "todas") not in ("todas", ""):
        return "filtro"
    return "filtro" if hay_alguna else "primera_vez"
