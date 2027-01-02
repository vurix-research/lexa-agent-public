"""Vidrio classy semitransparente: Inter (+ Adwaita Sans, que es de la misma familia), radios y paleta.

ESCALA_FUENTE agranda tipografía, paddings y anchos mínimos (1.2 = +20 %).
Los radios de la maqueta (ventana 24, tarjetas 12) no se escalan.
CONTENIDO_MAX ~1600: el contenido usa todo el ancho con márgenes laterales.
Tema oscuro: clase window.flow-lexa.tema-oscuro (y flow-pildora.tema-oscuro).
Tema transparente: clase tema-liquido encima de tema-oscuro (tinta clara). Los cuatro vidrios salen de _VIDRIO.
"""

import re

ESCALA_FUENTE = 1.2
RADIO_VENTANA = 24
CONTENIDO_MAX = 1600
MARGEN_LATERAL = 48
SEPARACION_PAGINA = 20
RADIO_BOTON = 12
RADIO_TARJETA = 18
FUENTE = '"Inter", "Adwaita Sans", "Cantarell", sans-serif'
FUENTE_TITULO = '"Inter Display", "Inter", "Adwaita Sans", "Cantarell", sans-serif'

_PROVIDER = None
_COLOR = re.compile(r"(?<![-\w])color:\s*#([0-9a-fA-F]{6})\s*;")
_REGLA = re.compile(r"([^{}]+)\{([^{}]*)\}")


def px(n):
    """Pixeles a escala, redondeados (14 → 17 con 1.2)."""
    return int(round(float(n) * ESCALA_FUENTE))


def _css_hablantes():
    from flow_lexa.hablantes import css_hablantes
    return css_hablantes()


_SEL_SECUNDARIO = (
    "label.fecha-saludo",
    ".fecha-saludo",
    "label.sub-pagina",
    ".sub-pagina",
    "label.unidad",
    "label.etiqueta",
    "label.meta",
    ".meta",
    "label.vacio",
    ".vacio",
    "label.fila-preview",
    ".fila-preview",
    "label.fila-meta",
    ".fila-meta",
    "label.estado-anillo",
    "label.privacidad",
    ".privacidad",
    "label.hecho",
    ".hecho",
    "label.paso-pendiente",
    ".paso-pendiente",
    "label.aviso-hora",
    ".aviso-hora",
    "label.prio-p2",
    ".prio-p2",
    "expander.mas-opciones title",
    "expander.mas-opciones > title",
    "image.aviso-campana",
)


def _sel(raiz, selectores):
    """Lista de selectores CSS colgados de una raíz."""
    return ",\n".join(f"{raiz} {x}" for x in selectores)


def _css_oscuro(p=px, radio=RADIO_VENTANA):
    """Overrides de vidrio oscuro bajo window.flow-lexa.tema-oscuro."""
    o = "window.flow-lexa.tema-oscuro"
    return f"""
{o} {{
    background-color: rgba(7, 9, 11, 0.84);
}}
{o} toolbarview,
{o} toastoverlay,
{o} box.cuerpo-ventana,
{o} box.cuerpo-ventana > stack,
{o} box.cuerpo-ventana > overlay,
{o} box.cuerpo-ventana > overlay > stack,
{o} scrolledwindow.pagina {{
    background: transparent;
    background-color: transparent;
}}
{o} box.lado {{
    background-color: rgba(4, 5, 7, 0.60);
    border-right: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: inset -1px 0 0 rgba(0, 0, 0, 0.35);
}}
{o} label.marca,
{o} label.titulo-pagina,
{o} label.titulo-grande,
{o} .titulo-grande,
{o} label.titulo-seccion,
{o} .titulo-seccion,
{o} label.numero,
{o} label.cuenta-regresiva-num,
{o} label.cuerpo,
{o} .cuerpo,
{o} label.cuerpo-dictado,
{o} .cuerpo-dictado,
{o} label.fila-titulo,
{o} .fila-titulo,
{o} label.vacio-tit,
{o} .vacio-tit,
{o} label.md-h2,
{o} .md-h2,
{o} label.md-li,
{o} .md-li,
{o} label.md-p,
{o} .md-p,
{o} label.grupo-dia,
{o} .grupo-dia,
{o} label.en-min,
{o} .en-min,
{o} label.aviso-deshacer-txt,
{o} .aviso-deshacer-txt,
{o} label.uso-gasto-val,
{o} label.kbd,
{o} .kbd {{
    color: #f5f5f7;
}}
{_sel(o, _SEL_SECUNDARIO)} {{
    color: #a1a1a6;
}}
{o} label.prio-p3,
{o} .prio-p3 {{
    color: #8e8e93;
}}
{o} image.ico-bloque {{
    color: #c7c7cc;
}}
{o} list.barra-lado label.nav,
{o} list.barra-lado image {{
    color: #c7c7cc;
}}
{o} list.barra-lado row:selected label.nav,
{o} list.barra-lado row:selected image {{
    color: #f5f5f7;
}}
{o} list.barra-lado row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} box.indicador-nav {{
    background-color: rgba(22, 24, 26, 0.96);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.35);
}}
{o} box.tarjeta, {o} box.tarjeta-kpi,
{o} box.tarjeta-kpi, {o} box.tarjeta {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07),
                0 0 0 1px rgba(255, 255, 255, 0.06),
                0 2px 6px rgba(0, 0, 0, 0.45),
                0 18px 40px rgba(0, 0, 0, 0.50);
}}
{o} box.tarjeta:hover, {o} box.tarjeta-kpi:hover {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.09),
                0 0 0 1px rgba(255, 255, 255, 0.09),
                0 3px 8px rgba(0, 0, 0, 0.50),
                0 22px 46px rgba(0, 0, 0, 0.55);
}}
{o} box.tarjeta.clickable:hover {{
    background-color: rgba(22, 24, 26, 0.96);
}}
{o} box.cuenta-regresiva {{
    background-color: rgba(205, 190, 250, 0.08);
}}
{o} box.cuenta-regresiva.urgente {{
    background-color: rgba(255, 107, 120, 0.16);
}}
{o} progressbar.barra-evento trough {{
    background-color: rgba(255, 255, 255, 0.12);
}}
{o} progressbar.barra-evento progress {{
    background-color: #f2f2f4;
}}
{o} label.delta-sube {{
    color: #78bd99;
}}
{o} label.delta-baja {{
    color: #ff8f80;
}}
{o} dialog.alert floating-sheet dimming {{
    background-color: rgba(0, 0, 0, 0.50);
}}
{o} dialog.alert sheet {{
    background-color: rgba(10, 11, 13, 0.97);
    color: #f2f2f4;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.10),
                0 28px 60px rgba(0, 0, 0, 0.55);
}}
{o} dialog.alert sheet label {{
    color: #f2f2f4;
}}
{o} dialog.alert sheet label.body {{
    color: #a8abb4;
}}
{o} dialog.alert sheet entry {{
    background-color: rgba(255, 255, 255, 0.07);
    color: #f2f2f4;
    border-color: rgba(255, 255, 255, 0.12);
}}
{o} dialog.alert sheet entry:focus-within {{
    background-color: rgba(255, 255, 255, 0.11);
    border-color: rgba(205, 190, 250, 0.75);
}}
{o} dialog.alert sheet entry text {{
    color: #f2f2f4;
}}
{o} dialog.alert sheet button {{
    background-color: rgba(255, 255, 255, 0.09);
    color: #f2f2f4;
}}
{o} dialog.alert sheet button:hover {{
    background-color: rgba(255, 255, 255, 0.15);
}}
{o} dialog.alert sheet button.suggested {{
    background-color: #f2f2f4;
    color: #1d1d1f;
}}
{o} dialog.alert sheet button.suggested label {{
    color: #1d1d1f;
}}
{o} dialog.alert sheet button.suggested:hover {{
    background-color: #ffffff;
}}
{o} dialog.alert sheet button.destructive {{
    background-color: rgba(255, 107, 120, 0.16);
}}
{o} dialog.alert sheet button.destructive label {{
    color: #ff7a87;
}}
{o} box.chip-meta,
{o} box.evento-cal-celda,
{o} label.kbd,
{o} .kbd {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} label.tecla-f12, {o} .tecla-f12 {{
    background: rgba(255, 255, 255, 0.12);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 0 rgba(0, 0, 0, 0.35);
}}
{o} button.item-menu,
{o} menubutton.item-menu > button {{
    color: #f5f5f7;
}}
{o} button.item-menu:hover,
{o} menubutton.item-menu > button:hover {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} button.item-menu label,
{o} menubutton.item-menu > button label {{
    color: #f5f5f7;
}}
{o} button.item-menu image,
{o} menubutton.item-menu > button image {{
    color: #a1a1a6;
}}
{o} menubutton.combo-vidrio > button {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} menubutton.combo-vidrio > button label,
{o} menubutton.combo-vidrio > button image {{
    color: #f5f5f7;
}}
{o} box.sep {{
    background-color: rgba(255, 255, 255, 0.12);
}}
{o} label.estado-conexion {{ color: #c7c7cc; }}
{o} label.estado-mal {{ color: #ff9b93; }}
{o} label.titulo-bloque {{ color: #f5f5f7; }}
{o} label.paso-num {{ background: rgba(255, 255, 255, 0.12); color: #f5f5f7; }}
{o} button.opcion-ia.elegida {{ box-shadow: inset 0 0 0 2px #f5f5f7; }}
{o} label.titulo-grupo-ajustes {{
    color: #a1a1a6;
}}
{o} entry, {o} search, {o} spinbutton {{
    background: rgba(16, 17, 19, 0.90);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 2px rgba(0, 0, 0, 0.25);
}}
{o} entry:focus, {o} entry:focus-visible,
{o} search:focus, {o} search:focus-visible,
{o} spinbutton:focus, {o} spinbutton:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} textview, {o} textview > text {{
    color: #f5f5f7;
}}
{o} box.caja-campo {{
    background: rgba(16, 17, 19, 0.90);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12);
}}
{o} box.caja-campo:focus-within {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} checkbutton, {o} radiobutton {{
    color: #f5f5f7;
}}
{o} checkbutton check, {o} radiobutton radio {{
    border: 2px solid #8e8e93;
    background: rgba(16, 17, 19, 0.90);
}}
{o} checkbutton check:checked, {o} radiobutton radio:checked {{
    background: #f5f5f7;
    border-color: #f5f5f7;
    color: #1d1d1f;
}}
{o} checkbutton:focus-visible check, {o} radiobutton:focus-visible radio {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} button.boton-vidrio {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} button.boton-ghost {{
    color: #f5f5f7;
}}
{o} button.boton-vidrio:hover, {o} button.boton-vidrio:focus {{
    background: rgba(32, 34, 37, 0.94);
}}
{o} button.boton-ghost:hover, {o} button.boton-ghost:focus {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} button.boton-vidrio:focus-visible, {o} button.boton-ghost:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} button.boton-icono {{
    color: #a1a1a6;
}}
{o} button.boton-icono:hover, {o} button.boton-icono:focus {{
    background: rgba(255, 255, 255, 0.08);
    color: #f5f5f7;
}}
{o} button.boton-principal {{
    background: #f5f5f7;
    background-image: linear-gradient(180deg, #ffffff 0%, #e8e8ed 100%);
    color: #1d1d1f;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 4px 12px rgba(0, 0, 0, 0.35);
}}
{o} button.boton-principal:hover, {o} button.boton-principal:focus {{
    background: #ffffff;
    background-image: linear-gradient(180deg, #ffffff 0%, #f0f0f5 100%);
}}
{o} button.boton-principal:active {{
    background: #d1d1d6;
    background-image: none;
}}
{o} button.boton-principal.boton-grande:active {{
    transform: scale(0.96);
    transition: transform 90ms ease-out;
}}
button.boton-principal:focus-visible {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 2px #f5f5f7, 0 0 0 4px rgba(245, 245, 247, 0.30);
}}
{o} button.boton-principal:disabled,
{o} button.boton-principal:disabled:hover,
{o} button.boton-principal:disabled label {{
    background: #f5f5f7;
    background-image: none;
    color: #1d1d1f;
}}
{o} box.lado-llamadas {{
    background-color: rgba(4, 5, 7, 0.42);
    border-right: 1px solid rgba(255, 255, 255, 0.10);
    box-shadow: inset -1px 0 0 rgba(0, 0, 0, 0.35);
}}
{o} list.lista-llamadas row:hover {{
    background: rgba(255, 255, 255, 0.06);
}}
{o} list.lista-llamadas row:selected,
{o} list.lista-llamadas row:selected:hover,
{o} list.lista-llamadas row:selected:focus {{
    background: rgba(22, 24, 26, 0.96);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10),
                0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 8px rgba(0, 0, 0, 0.28);
}}
{o} box.ico-tipo-grab {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} box.ico-tipo-grab image {{ color: #a1a1a6; }}
{o} box.ico-grabar-mic {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} box.ico-grabar-mic image {{ color: #f5f5f7; }}
{o} label.grabar-tit, {o} .grabar-tit {{ color: #f5f5f7; }}
{o} label.grabar-sub, {o} .grabar-sub {{ color: #a1a1a6; }}
{o} label.enlace-nota-txt, {o} .enlace-nota-txt {{ color: #a1a1a6; }}
{o} button.enlace-nota image {{ color: #a1a1a6; }}
{o} label.grupo-dia, {o} .grupo-dia {{ color: #a1a1a6; }}
{o} box.bloque-md {{
    background: rgba(12, 13, 15, 0.95);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.06);
}}
{o} label.fila-ajustes-sub, {o} .fila-ajustes-sub {{ color: #a1a1a6; }}
{o} expander.mas-opciones title,
{o} expander.mas-opciones > title,
{o} expander.mas-opciones title label,
{o} expander.mas-opciones arrow {{
    color: #f5f5f7;
    opacity: 1;
}}
{o} button.boton-hora {{
    background: rgba(32, 34, 37, 0.94);
    color: #f5f5f7;
}}
{o} entry.campo-compacto {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
}}
{o} label.unidad-ctrl {{ color: #a1a1a6; }}
{o} box.detalle-notas {{
    background-color: rgba(3, 4, 5, 0.90);
    background-image: linear-gradient(180deg, rgba(12, 13, 15, 0.95) 0%,
                                      rgba(3, 4, 5, 0.90) 100%);
}}
{o} box.stat-lexa {{
    border-left: 1px solid rgba(255, 255, 255, 0.12);
}}
{o} label.barra-chip {{ background: rgba(21, 19, 31, 0.16); color: #15131f; }}
{o} entry.barra-campo {{
    background-color: rgba(255, 255, 255, 0.07);
    border: 1px solid rgba(255, 255, 255, 0.14);
    color: #f1f0f6;
}}
{o} entry.barra-campo:focus-within {{ border-color: #CDBEFA; }}
{o} box.panel-lexa {{
    background-color: rgba(24, 22, 36, 0.98);
    border: 1px solid rgba(205, 190, 250, 0.28);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}}
{o} button.boton-principal.boton-acceso {{
    background-color: #CDBEFA;
    background-image: none;
    box-shadow: none;
    color: #15131f;
}}
{o} button.boton-principal.boton-acceso label {{
    color: #15131f;
}}
{o} box.punto-orden.orden-local {{ background-color: #CDBEFA; }}
{o} box.punto-orden.orden-ia {{ background-color: #9C8FE8; }}
{o} box.punto-orden.orden-aprendido {{ background-color: #6F64D6; }}
{o} box.punto-orden.orden-fallo {{ background-color: #6f7480; }}
{o} box.heroe-lexa,
{o} box.tarjeta-hist {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.10);
}}
{o} box.nivel-audio,
{o} box.barra-gasto {{
    background: rgba(255, 255, 255, 0.12);
}}
{o} box.barra-gasto-lleno,
{o} box.punto-estado.activo {{
    background: #f5f5f7;
}}
{o} box.fila-tarea:hover {{
    background: rgba(205, 190, 250, 0.07);
}}
{o} box.chip-sync {{
    background: rgba(255, 255, 255, 0.08);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 6px 14px rgba(0, 0, 0, 0.22);
}}
{o} box.punto-sync {{
    background: #78BD99;
}}
{o} button.boton-chico {{
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.35), 0 8px 18px rgba(0, 0, 0, 0.25);
}}
{o} box.tarea-card {{
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 10px 24px rgba(0, 0, 0, 0.22);
}}
{o} box.tarea-card:hover {{
    background: rgba(255, 255, 255, 0.11);
}}
{o} label.chip-fecha {{
    color: #CDBEFA;
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.segmento {{
    background: rgba(255, 255, 255, 0.07);
}}
{o} box.segmento button.chip {{
    background: transparent;
    color: #a3aab3;
}}
{o} box.segmento button.chip.activo {{
    background: rgba(205, 190, 250, 0.18);
    color: #CDBEFA;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30);
}}
{o} box.hoy-fila.proximo {{
    background: rgba(205, 190, 250, 0.12);
}}
{o} box.tarjeta-hist {{
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 8px 22px rgba(0, 0, 0, 0.22);
}}
{o} box.chip-fecha-hist {{
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.chip-fecha-hist label {{
    color: #CDBEFA;
}}
{o} box.uso-gasto-fila:hover {{
    background: rgba(205, 190, 250, 0.12);
}}
{o} label.hoy-hora {{
    color: #CDBEFA;
}}
{o} label.hoy-badge {{
    color: #CDBEFA;
    background: rgba(205, 190, 250, 0.14);
}}
{o} box.grilla-semana {{
    background-color: rgba(6, 7, 8, 0.94);
}}
{o} box.col-dia-cal {{
    border-left: 1px solid rgba(255, 255, 255, 0.08);
}}
{o} box.evento-cal-celda {{
    background: rgba(255, 255, 255, 0.07);
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.30), 0 8px 22px rgba(0, 0, 0, 0.22);
}}
{o} box.evento-cal-celda label.hora-evento {{
    color: #CDBEFA;
}}
{o} box.col-dia-cal.col-hoy {{
    background: linear-gradient(180deg, rgba(205, 190, 250, 0.10) 0%, rgba(205, 190, 250, 0) 70%);
    border-top: 2px solid #CDBEFA;
}}
{o} entry.titulo-doc {{
    color: #f5f5f7;
}}
{o} box.caja-mis-notas {{
    background: rgba(12, 13, 15, 0.95);
}}
{o} menubutton.menu-mas > button {{
    color: #f5f5f7;
    background: rgba(255, 255, 255, 0.10);
}}
{o} menubutton.menu-mas > button:hover {{
    background: rgba(255, 255, 255, 0.16);
}}
{o} list.lista-ajustes row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} list.lista-ajustes row:selected, {o} list.lista-ajustes row:selected:hover {{
    background: rgba(255, 255, 255, 0.14);
}}
{o} box.ajustes-lado {{
    background: transparent;
    box-shadow: none;
}}
{o} list.lista-ajustes row:hover {{
    background: rgba(255, 255, 255, 0.05);
}}
{o} list.lista-ajustes row:selected {{
    background: rgba(22, 24, 26, 0.96);
    box-shadow: none;
}}
{o} list.lista-ajustes row:focus-visible {{
    outline: 2px solid rgba(255, 255, 255, 0.5);
    outline-offset: -2px;
}}
{o} list.lista-ajustes image {{
    color: #c7c7cc;
    opacity: 1;
}}
{o} list.lista-ajustes row:selected image {{
    color: #f5f5f7;
}}
{o} list.lista-ajustes label.cuerpo {{
    color: #f5f5f7;
}}
{o} box.check, {o} button.check-boton {{
    border: 2px solid #8e8e93;
    background: rgba(16, 17, 19, 0.90);
}}
{o} button.check-boton:hover, {o} button.check-boton:focus {{
    background: rgba(205, 190, 250, 0.12);
    border-color: #CDBEFA;
}}
{o} box.check.hecho, {o} button.check-boton.hecho, {o} button.check-boton.hecho:hover {{
    background: #CDBEFA;
    border: none;
}}
{o} button.check-boton.hecho:active {{
    background: #d1d1d6;
}}
{o} label.check-ok, {o} image.check-ok {{
    color: #1d1d1f;
}}
{o} dropdown.combo-vidrio > button,
{o} dropdown.combo-vidrio > button.combo,
{o} dropdown.combo-vidrio > button.toggle,
{o} dropdown.combo-vidrio > button:hover,
{o} dropdown.combo-vidrio > button:active,
{o} dropdown.combo-vidrio > button:checked,
{o} dropdown.combo-vidrio > button:focus,
{o} dropdown.combo-vidrio > button:focus-visible,
{o} dropdown.combo-vidrio > button:disabled,
{o} dropdown.combo-vidrio > button:backdrop {{
    background: rgba(22, 24, 26, 0.96);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 1px 3px rgba(0, 0, 0, 0.30);
}}
{o} dropdown.combo-vidrio > button:hover,
{o} dropdown.combo-vidrio > button:checked,
{o} dropdown.combo-vidrio > button:focus,
{o} dropdown.combo-vidrio > button:focus-visible {{
    background: rgba(32, 34, 37, 0.94);
}}
{o} dropdown.combo-vidrio > button:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
{o} dropdown.combo-vidrio > button label,
{o} dropdown.combo-vidrio > button image,
{o} dropdown.combo-vidrio > button arrow {{
    color: #f5f5f7;
}}
{o} popover, {o} popover.background, {o} popover.menu, {o} dropdown popover {{
    background-color: rgba(12, 13, 15, 0.95);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 10px 28px rgba(0, 0, 0, 0.40);
}}
{o} popover > contents, {o} popover.background > contents,
{o} popover.menu > contents, {o} dropdown popover > contents {{
    color: #f5f5f7;
}}
{o} popover listview row, {o} popover.menu listview row,
{o} dropdown popover listview row {{
    color: #f5f5f7;
}}
{o} popover listview row:selected,
{o} popover.menu listview row:selected,
{o} dropdown popover listview row:selected,
{o} popover listview row:hover,
{o} popover.menu listview row:hover,
{o} dropdown popover listview row:hover {{
    background: rgba(255, 255, 255, 0.10);
    color: #f5f5f7;
}}
{o} popover listview row image, {o} dropdown popover listview row image {{
    color: #f5f5f7;
}}
{o} box.aviso-deshacer {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 8px 22px rgba(0, 0, 0, 0.35);
}}
{o} box.buscar-fondo {{
    background: rgba(0, 0, 0, 0.45);
}}
{o} box.buscar-vidrio {{
    background-color: rgba(12, 13, 15, 0.95);
    background-image: linear-gradient(180deg, rgba(22, 24, 26, 0.96) 0%,
                                      rgba(6, 7, 8, 0.94) 100%);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.12),
                0 18px 40px rgba(0, 0, 0, 0.40);
}}
{o} list.lista-buscar row:hover,
{o} list.lista-buscar row:selected {{
    background: rgba(255, 255, 255, 0.10);
}}
{o} button.chip {{
    background: rgba(255, 255, 255, 0.10);
    color: #c7c7cc;
}}
{o} button.chip:hover {{
    background: rgba(255, 255, 255, 0.14);
}}
{o} button.chip.activo {{
    background: #f5f5f7;
    color: #1d1d1f;
}}
{o} box.fila-tarea.sel {{
    background: rgba(255, 255, 255, 0.08);
}}
{o} box.fila-tarea.vencida {{
    background: rgba(255, 69, 58, 0.16);
}}
{o} box.fila-tarea.vencida.sel {{
    background: rgba(255, 69, 58, 0.24);
}}
box.tarea-card {{
    background: rgba(255, 255, 255, 0.80);
    border-radius: 16px;
    padding: {p(22)}px {p(24)}px;
    min-height: {p(52)}px;
    box-shadow: 0 1px 2px rgba(15, 42, 30, 0.08), 0 10px 24px rgba(15, 42, 30, 0.08);
}}
box.tarea-card:hover {{
    background: rgba(255, 255, 255, 0.95);
}}
box.tarea-card.vencida {{
    background: rgba(255, 255, 255, 0.80);
    box-shadow: inset 0 0 0 1px rgba(196, 61, 75, 0.35),
                0 10px 24px rgba(15, 42, 30, 0.08);
}}
box.segmento {{
    background: rgba(15, 42, 30, 0.08);
    border-radius: 14px;
    padding: {p(4)}px;
}}
box.segmento button.chip {{
    background: transparent;
    background-image: none;
    box-shadow: none;
    color: #4a5066;
    min-height: 0;
    padding: {p(8)}px {p(26)}px;
    font-size: {p(14)}px;
    border-radius: 10px;
}}
box.segmento button.chip.activo {{
    background: #ffffff;
    color: #0F2A1E;
    font-weight: 400;
    box-shadow: 0 1px 2px rgba(15, 42, 30, 0.16), 0 6px 14px rgba(15, 42, 30, 0.12);
}}
label.titulo-tarea {{
    font-size: {p(17)}px;
    font-weight: 500;
}}
label.chip-fecha {{
    color: #0F2A1E;
    background: rgba(15, 42, 30, 0.09);
    border-radius: 999px;
    padding: 1px {p(10)}px;
    font-weight: 400;
}}
{o} button.keycap, {o} label.keycap {{
    background: rgba(22, 24, 26, 0.96);
    background-image: linear-gradient(180deg, rgba(72,72,76,0.90) 0%,
                                      rgba(44,44,48,0.80) 100%);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14),
                0 2px 0 rgba(0, 0, 0, 0.35);
}}
{o} button.keycap:hover, {o} button.keycap:focus {{
    background: rgba(70, 73, 75, 0.95);
}}
{o} label.fila-ajustes-tit, {o} .fila-ajustes-tit {{ color: #f5f5f7; }}
{o} label.fila-ajustes-sub, {o} .fila-ajustes-sub {{ color: #a1a1a6; }}
{o} box.fila-ajustes image.fila-ajustes-icono {{ color: #a1a1a6; }}
{o} label.alerta, {o} .alerta {{
    color: #ff8a9a;
}}
{o} label.cerebro-ok, {o} .cerebro-ok,
{o} label.paso-ok, {o} .paso-ok {{
    color: #6fcf97;
}}
/* Rojo de peligro con contraste >= 3.5:1 sobre fondo oscuro. */
{o} button.boton-peligro,
{o} button.boton-peligro label,
{o} label.vencida, {o} .vencida,
{o} label.prio-p1, {o} .prio-p1,
{o} label.menu-peligro, {o} .menu-peligro,
{o} button.item-menu-peligro label,
{o} button.item-menu-peligro image {{
    color: #ff8a9a;
}}
"""


def _css_movimiento():
    """Movimiento fino: levantar al pasar, hundir al apretar, fundidos suaves.

    Solo transform/transition: no cambia tamaños ni posiciones de reposo.
    Va antes de _css_oscuro (las sombras oscuras siguen ganando).
    """
    curva = "cubic-bezier(0.22, 1, 0.36, 1)"
    return f"""
@keyframes bloque-entra-b {{
    from {{ opacity: 0; transform: translateY(14px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
box.entra-bloque-b, flowbox.entra-bloque-b {{
    animation: bloque-entra-b 250ms ease-out both;
}}
box.tarjeta, box.tarjeta-kpi, box.heroe-lexa, box.tarjeta-hist,
box.tarea-card {{
    transition: transform 240ms {curva}, box-shadow 240ms ease-out,
                background-color 200ms ease-out, opacity 200ms ease-out;
}}
box.tarjeta:hover, box.tarjeta-kpi:hover, box.heroe-lexa:hover,
box.tarjeta-hist:hover, box.tarea-card:hover {{
    transform: translateY(-2px);
}}
button.boton-vidrio,
button.boton-ghost,
button.boton-icono,
button.boton-chico,
button.boton-principal {{
    transition: transform 200ms {curva}, box-shadow 200ms ease-out,
                background-color 180ms ease-out, background 180ms ease-out,
                color 180ms ease-out;
}}
button.boton-vidrio:hover, button.boton-principal:hover, button.boton-chico:hover {{
    transform: translateY(-1px);
}}
button.boton-vidrio:active,
button.boton-ghost:active,
button.boton-icono:active,
button.boton-chico:active,
button.boton-principal:active {{
    transform: scale(0.96);
    transition-duration: 90ms;
}}
list.barra-lado row box.fila-nav {{
    transition: transform 220ms {curva};
}}
list.barra-lado row:hover box.fila-nav {{
    transform: translateX(3px);
}}
list.barra-lado row:selected box.fila-nav {{
    transform: translateX(0);
}}
list.barra-lado row, list.barra-lado row image, list.barra-lado row label.nav {{
    transition: background 180ms ease-out, color 180ms ease-out;
}}
box.segmento button.chip {{
    transition: background-color 220ms ease-out, color 220ms ease-out,
                box-shadow 220ms ease-out, transform 200ms {curva};
}}
box.segmento button.chip:hover {{
    transform: translateY(-1px);
}}
box.segmento button.chip:active {{
    transform: scale(0.96);
}}
box.fila-tarea,
box.hoy-fila,
box.fila-ajustes,
list.lista-llamadas row,
button.item-menu {{
    transition: background-color 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 200ms {curva};
}}
box.fila-tarea:hover {{
    transform: translateX(2px);
}}
box.chip-meta,
label.chip-fecha,
box.chip-fecha-hist {{
    transition: background-color 200ms ease-out, color 200ms ease-out;
}}
entry, search, spinbutton, box.caja-campo {{
    transition: box-shadow 180ms ease-out, background-color 180ms ease-out;
}}
window.flow-lexa.reducir-movimiento box:hover,
window.flow-lexa.reducir-movimiento button:hover,
window.flow-lexa.reducir-movimiento button:active,
window.flow-lexa.reducir-movimiento list.barra-lado row:hover box.fila-nav {{
    transform: none;
}}
window.flow-lexa.reducir-movimiento box.entra-bloque-b,
window.flow-lexa.reducir-movimiento flowbox.entra-bloque-b {{
    animation: none;
    opacity: 1;
    transform: none;
}}
"""


def _css_ventana(p=px, radio=RADIO_VENTANA):
    return f"""
window.flow-lexa, window.flow-lexa * {{
    font-family: {FUENTE};
    letter-spacing: -0.15px;
    font-weight: 450;
}}
window.flow-lexa {{
    background-color: rgba(255, 255, 255, 0.72);
    border-radius: {radio}px;
}}
window.flow-lexa.csd {{
    border-radius: {radio}px;
}}
/* Sin Hyprland nadie desenfoca lo de atrás y se leería a través: fondo sólido, salvo en el tema transparente. */
window.flow-lexa.fondo-solido:not(.tema-liquido) {{
    background-color: rgb(247, 247, 249);
}}
window.flow-lexa.fondo-solido.tema-oscuro:not(.tema-liquido) {{
    background-color: rgb(16, 18, 21);
}}
window.flow-lexa toolbarview,
window.flow-lexa toastoverlay,
box.cuerpo-ventana {{
    background: transparent;
    border-radius: {radio}px;
}}
box.cuerpo-ventana > stack,
box.cuerpo-ventana > overlay,
box.cuerpo-ventana > overlay > stack {{
    border-top-right-radius: {radio}px;
    border-bottom-right-radius: {radio}px;
    background-color: transparent;
}}
window.flow-lexa headerbar {{
    background: transparent;
    box-shadow: none;
    border: none;
    min-height: 0;
    padding: 0;
}}
window.flow-lexa headerbar:backdrop {{
    background: transparent;
}}
window.flow-lexa headerbar windowtitle {{
    opacity: 0;
    min-height: 0;
    font-size: 0;
}}
box.lado {{
    background-color: rgba(240, 242, 246, 0.72);
    border-right: 1px solid rgba(255, 255, 255, 0.55);
    box-shadow: inset -1px 0 0 rgba(16, 18, 27, 0.08);
    padding: {p(14)}px {p(12)}px {p(12)}px;
    min-width: {p(248)}px;
    border-top-left-radius: {radio}px;
    border-bottom-left-radius: {radio}px;
}}
label.marca {{
    color: #1d1d1f;
    font-weight: 600;
    font-size: {p(16)}px;
    letter-spacing: -0.3px;
}}
list.barra-lado {{
    background: transparent;
    margin-top: {p(4)}px;
}}
list.barra-lado row {{
    border-radius: 10px;
    margin: 2px 0;
    padding: 0;
    min-height: {p(36)}px;
    background: transparent;
    box-shadow: none;
}}
list.barra-lado row:hover {{
    background: rgba(118, 118, 128, 0.07);
}}
list.barra-lado row:selected:hover {{
    background: transparent;
}}
list.barra-lado row:focus-visible {{
    outline: 2px solid rgba(42, 33, 69, 0.45);
    outline-offset: -2px;
}}
list.barra-lado row:focus,
list.barra-lado row:selected:focus {{
    outline: none;
    border: none;
    box-shadow: none;
}}
list.barra-lado row:selected,
list.barra-lado row:selected:hover,
list.barra-lado row:selected:focus,
list.barra-lado row:selected:focus-visible {{
    background: transparent;
    outline: none;
    border: none;
    box-shadow: none;
}}
box.indicador-nav {{
    background-color: rgba(255, 255, 255, 0.78);
    border-radius: 10px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 1px 3px rgba(16, 18, 27, 0.08);
}}
image.ico-bloque {{
    color: #3a3d45;
    opacity: 1;
}}
box.fila-nav {{
    padding: {p(8)}px {p(14)}px;
    min-height: {p(36)}px;
}}
list.barra-lado label.nav {{
    color: #3a3d45;
    font-size: {p(15)}px;
    font-weight: 450;
}}
list.barra-lado row:selected label.nav {{
    color: #1d1d1f;
    font-weight: 400;
}}
list.barra-lado image {{
    color: #3a3d45;
}}
list.barra-lado row:selected image {{
    color: #1d1d1f;
}}
label.uso-gasto-val {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
}}
scrolledwindow.pagina {{ background: transparent; }}
flowboxchild {{ padding: 0; }}
box.pagina {{
    padding: {p(28)}px {p(MARGEN_LATERAL)}px {p(44)}px;
    margin: 0;
}}
label.titulo-pagina {{
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(32)}px;
    margin: 0;
    padding: 0;
    letter-spacing: -0.6px;
}}
label.titulo-grande, .titulo-grande {{
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(32)}px;
    letter-spacing: -0.6px;
}}
label.fecha-saludo, .fecha-saludo {{
    color: #5f6168;
    font-size: {p(14)}px;
    font-weight: 450;
}}
label.sub-pagina, .sub-pagina {{
    color: #5f6168;
    font-size: {p(14)}px;
    font-weight: 600;
}}
label.titulo-seccion, .titulo-seccion {{
    color: #1d1d1f;
    font-size: {p(19)}px;
    font-weight: 600;
    letter-spacing: -0.35px;
}}
box.tarjeta, box.tarjeta-kpi {{
    background-color: rgba(255, 255, 255, 0.60);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.90) 0%,
                                      rgba(255, 255, 255, 0.52) 100%);
    border: none;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75),
                0 0 0 1px rgba(30, 38, 90, 0.06),
                0 2px 6px rgba(30, 38, 90, 0.08),
                0 18px 40px rgba(30, 38, 90, 0.10);
    border-radius: {RADIO_TARJETA}px;
    transition: opacity 200ms ease-out, transform 200ms ease-out,
                box-shadow 200ms ease-out;
}}
box.tarjeta.clickable:hover {{
    background-color: rgba(255, 255, 255, 0.78);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(30, 38, 90, 0.08),
                0 3px 8px rgba(30, 38, 90, 0.10),
                0 22px 46px rgba(30, 38, 90, 0.12);
}}
box.tarjeta-kpi {{
    border-radius: {RADIO_TARJETA}px;
    padding: {p(14)}px {p(18)}px {p(10)}px;
    border-bottom: none;
    background-color: rgba(255, 255, 255, 0.60);
    min-height: {p(80)}px;
}}
box.tarjeta {{
    border-radius: {RADIO_TARJETA}px;
    padding: {p(18)}px {p(18)}px;
    border-bottom: none;
    background-color: rgba(255, 255, 255, 0.60);
}}
label.numero {{
    color: #1d1d1f;
    font-weight: 500;
    font-size: {p(36)}px;
    letter-spacing: -1px;
    font-feature-settings: "tnum";
}}
box.tarjeta-kpi label.numero {{
    font-size: {p(30)}px;
}}
label.unidad {{
    color: #5f6168;
    font-size: {p(15)}px;
    font-weight: 450;
    letter-spacing: -0.2px;
}}
label.etiqueta {{
    color: #5f6168;
    font-size: {p(13)}px;
    font-weight: 500;
}}
label.meta, .meta {{ color: #5f6168; font-size: {p(13)}px; font-weight: 450; }}
label.cuerpo, .cuerpo {{ color: #1d1d1f; font-size: {p(15)}px; font-weight: 450; }}
label.cuerpo-dictado, .cuerpo-dictado {{ color: #1d1d1f; font-size: {p(15)}px; font-weight: 450; }}
label.vacio, .vacio {{ color: #5f6168; font-size: {p(15)}px; font-weight: 450; }}
box.chip-fecha-hist {{
    background: rgba(42, 33, 69, 0.09);
}}
box.chip-fecha-hist label {{
    color: #2A2145;
    font-weight: 400;
}}
box.sep {{ background-color: rgba(16, 18, 27, 0.10); min-height: 1px; }}
label.titulo-grupo-ajustes {{
    color: #6e6e73;
    font-size: {p(13)}px;
    font-weight: 600;
    margin: {p(10)}px 0 {p(-8)}px {p(4)}px;
}}
box.tarjeta.grupo-ajustes {{
    padding: {p(6)}px {p(18)}px;
}}
box.tarjeta.grupo-ajustes > box.fila-ajustes,
box.tarjeta.grupo-ajustes > box > box.fila-ajustes {{
    padding: {p(10)}px {p(2)}px;
}}
label.estado-conexion {{ color: #3a3d45; font-size: {p(13)}px; font-weight: 450; }}
label.estado-mal {{ color: #b3261e; }}
label.titulo-bloque {{ color: #1d1d1f; font-size: {p(17)}px; font-weight: 500; }}
label.paso-num {{
    min-width: {p(26)}px;
    min-height: {p(26)}px;
    border-radius: 999px;
    background: rgba(118, 118, 128, 0.16);
    color: #1d1d1f;
    font-size: {p(13)}px;
}}
button.opcion-ia {{ padding: {p(8)}px {p(12)}px; min-height: {p(48)}px; }}
button.opcion-ia label {{ font-weight: 600; }}
button.opcion-ia.elegida {{ box-shadow: inset 0 0 0 2px #1d1d1f; }}
box.tarjeta.grupo-ajustes > box.sep {{
    margin-left: {p(36)}px;
}}
entry, search, spinbutton {{
    border-radius: 12px;
    min-height: {p(44)}px;
    background: rgba(255, 255, 255, 0.72);
    border: none;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 2px rgba(16, 18, 27, 0.06);
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
    padding: 0 {p(14)}px;
}}
entry:focus, entry:focus-visible, search:focus, search:focus-visible,
spinbutton:focus, spinbutton:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
    outline: none;
}}
entry:disabled, search:disabled, spinbutton:disabled {{
    opacity: 0.45;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.10);
}}
textview, textview > text {{
    background: transparent;
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 450;
    padding: 0;
}}
box.caja-campo {{
    border-radius: 12px;
    min-height: {p(80)}px;
    background: rgba(255, 255, 255, 0.70);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.60),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 2px rgba(16, 18, 27, 0.06);
    padding: {p(8)}px {p(12)}px;
}}
box.caja-campo:focus-within {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
checkbutton, radiobutton {{
    min-height: {p(40)}px;
    font-size: {p(14)}px;
    color: #1d1d1f;
}}
checkbutton check, radiobutton radio {{
    min-width: {p(22)}px;
    min-height: {p(22)}px;
    border: 2px solid #7c818c;
    background: rgba(255, 255, 255, 0.80);
    box-shadow: none;
}}
checkbutton check:checked, radiobutton radio:checked {{
    background: #1d1d1f;
    border-color: #1d1d1f;
    color: #ffffff;
}}
checkbutton:focus-visible check, radiobutton:focus-visible radio {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
button.boton-vidrio {{
    background: rgba(255, 255, 255, 0.72);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.92) 0%,
                                      rgba(255,255,255,0.62) 100%);
    color: #1d1d1f;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(14)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.12),
                0 1px 3px rgba(16, 18, 27, 0.06);
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 180ms ease-out;
}}
button.boton-ghost {{
    background: transparent;
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(14)}px;
    box-shadow: none;
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 220ms ease-out, background 220ms ease-out;
}}
button.boton-vidrio:hover, button.boton-vidrio:focus {{
    background: rgba(255, 255, 255, 0.92);
    background-image: linear-gradient(180deg, #ffffff 0%,
                                      rgba(255,255,255,0.78) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 6px rgba(16, 18, 27, 0.08);
    transform: translateY(-1px);
}}
button.boton-ghost:hover, button.boton-ghost:focus {{
    background: rgba(16, 18, 27, 0.06);
    box-shadow: none;
}}
button.boton-vidrio:active {{
    background: rgba(236, 238, 242, 0.90);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.12);
    transform: translateY(0);
}}
button.boton-ghost:active {{
    background: rgba(16, 18, 27, 0.10);
    box-shadow: none;
    transform: none;
}}
button.boton-vidrio:focus-visible, button.boton-ghost:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
button.boton-vidrio:disabled, button.boton-ghost:disabled {{
    opacity: 0.45;
    box-shadow: none;
}}
button.boton-icono {{
    background: transparent;
    background-image: none;
    color: #6e6e73;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-width: {p(32)}px;
    min-height: {p(32)}px;
    padding: 0;
    box-shadow: none;
    outline: none;
    transition: opacity 200ms ease-out, background 200ms ease-out;
}}
button.boton-icono:hover, button.boton-icono:focus {{
    background: rgba(16, 18, 27, 0.06);
    color: #1d1d1f;
}}
button.boton-principal {{
    background: #1c1c1e;
    background-image: linear-gradient(180deg, #2c2c2e 0%, #1c1c1e 100%);
    color: #FFFFFF;
    border: none;
    border-radius: {RADIO_BOTON}px;
    min-height: {p(44)}px;
    padding: 0 {p(20)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18),
                0 4px 12px rgba(16, 18, 27, 0.22);
    outline: none;
    font-weight: 400;
    font-size: {p(15)}px;
    transition: opacity 180ms ease-out, background 180ms ease-out,
                box-shadow 180ms ease-out, transform 180ms ease-out;
}}
button.boton-principal.boton-grande {{
    min-height: {p(52)}px;
    padding: 0 {p(28)}px;
    font-size: {p(16)}px;
}}
button.boton-principal:hover, button.boton-principal:focus {{
    background: #2c2c2e;
    background-image: linear-gradient(180deg, #3a3a3c 0%, #2c2c2e 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22),
                0 6px 14px rgba(16, 18, 27, 0.26);
    transform: translateY(-1px);
}}
button.boton-principal:active {{
    background: #000000;
    background-image: linear-gradient(180deg, #1c1c1e 0%, #000000 100%);
    transform: translateY(0);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10),
                0 2px 6px rgba(16, 18, 27, 0.18);
}}
button.boton-principal:focus-visible {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18),
                0 0 0 2px #1d1d1f, 0 0 0 4px rgba(29, 29, 31, 0.25);
}}
button.boton-principal:disabled,
button.boton-principal:disabled:hover,
button.boton-principal:disabled label {{
    background: #1c1c1e;
    background-image: linear-gradient(180deg, #2c2c2e 0%, #1c1c1e 100%);
    color: #ffffff;
    opacity: 0.50;
    box-shadow: none;
    transform: none;
}}
button.boton-peligro {{
    color: #c43d4b;
}}
button.boton-peligro label {{
    color: #c43d4b;
}}
@keyframes pulso-rojo {{
    0% {{ opacity: 1.0; }}
    100% {{ opacity: 1.0; }}
    50% {{ opacity: 0.42; }}
}}
box.punto-rojo {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    background-color: #e5352b;
    border-radius: 999px;
}}
box.punto-rojo.pulso {{
    animation: pulso-rojo 1400ms ease-in-out infinite;
}}
@keyframes entra-item {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
row.item-entra, box.item-entra {{
    animation: entra-item 220ms ease-out both;
}}
@keyframes bloque-entra {{
    from {{ opacity: 0; transform: translateY(14px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}
box.entra-bloque, flowbox.entra-bloque {{
    animation: bloque-entra 250ms ease-out both;
}}
.entra-d1 {{ animation-delay: 40ms; }}
.entra-d2 {{ animation-delay: 80ms; }}
.entra-d3 {{ animation-delay: 120ms; }}
.entra-d4 {{ animation-delay: 160ms; }}
.entra-d5 {{ animation-delay: 200ms; }}
.entra-d6 {{ animation-delay: 240ms; }}
@keyframes dialogo-entra {{
    from {{ opacity: 0; transform: scale(0.97); }}
    to {{ opacity: 1; transform: scale(1); }}
}}
box.overlay-dialogo {{
    animation: dialogo-entra 180ms ease-out both;
}}
box.buscar-vidrio {{
    animation: dialogo-entra 180ms ease-out both;
}}
box.uso-gasto-fila {{
    padding: {p(10)}px {p(14)}px;
    margin: 0 {p(8)}px {p(4)}px;
    border-radius: 12px;
    background: transparent;
    transition: background 120ms ease;
}}
box.uso-gasto-fila:hover {{
    background: rgba(42, 33, 69, 0.08);
}}
label.cuenta-regresiva-num {{
    color: #1d1d1f;
    font-size: {p(19)}px;
    font-weight: 500;
    letter-spacing: -0.4px;
}}
box.cuenta-regresiva {{
    padding: {p(8)}px {p(12)}px;
    margin-bottom: {p(4)}px;
    border-radius: {p(14)}px;
    background-color: rgba(42, 33, 69, 0.07);
    transition: background-color 400ms ease-out;
}}
box.cuenta-regresiva.urgente {{
    background-color: rgba(229, 53, 43, 0.10);
}}
progressbar.barra-evento trough {{
    min-height: {p(6)}px;
    border-radius: 999px;
    background-color: rgba(16, 18, 27, 0.10);
}}
progressbar.barra-evento progress {{
    min-height: {p(6)}px;
    border-radius: 999px;
    background-color: #1d1d1f;
    background-image: none;
    transition: all 600ms ease-out;
}}
label.delta-sube {{
    color: #1f4d36;
}}
label.delta-baja {{
    color: #b3402f;
}}
dialog.alert floating-sheet dimming {{
    background-color: rgba(20, 24, 56, 0.30);
}}
dialog.alert sheet {{
    background-color: rgba(252, 252, 254, 0.97);
    background-image: none;
    color: #1d1d1f;
    border-radius: {p(22)}px;
    border: none;
    box-shadow: 0 0 0 1px rgba(30, 38, 90, 0.07),
                0 4px 10px rgba(30, 38, 90, 0.10),
                0 28px 60px rgba(30, 38, 90, 0.22);
}}
dialog.alert sheet label {{
    color: #1d1d1f;
}}
dialog.alert sheet label.heading,
dialog.alert sheet .title-2 {{
    font-weight: 600;
    font-size: {p(18)}px;
    letter-spacing: -0.2px;
}}
dialog.alert sheet label.body {{
    color: #5f6168;
}}
dialog.alert sheet entry {{
    background-color: rgba(16, 18, 27, 0.05);
    background-image: none;
    color: #1d1d1f;
    border-radius: {p(12)}px;
    border: 1px solid rgba(16, 18, 27, 0.10);
    box-shadow: none;
    min-height: {p(42)}px;
    padding: 0 {p(12)}px;
    transition: border-color 160ms ease-out, background-color 160ms ease-out;
}}
dialog.alert sheet entry:focus-within {{
    background-color: #ffffff;
    border-color: rgba(74, 91, 208, 0.65);
}}
dialog.alert sheet entry text {{
    color: #1d1d1f;
}}
dialog.alert sheet button {{
    background-color: rgba(16, 18, 27, 0.06);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: {p(12)}px;
    min-height: {p(42)}px;
    box-shadow: none;
    font-weight: 400;
    transition: background-color 160ms ease-out, transform 120ms ease-out;
}}
dialog.alert sheet button:hover {{
    background-color: rgba(16, 18, 27, 0.11);
}}
dialog.alert sheet button:active {{
    transform: scale(0.97);
}}
dialog.alert sheet button.suggested {{
    background-color: #1d1d1f;
    color: #ffffff;
}}
dialog.alert sheet button.suggested label {{
    color: #ffffff;
}}
dialog.alert sheet button.suggested:hover {{
    background-color: #2c2c2e;
}}
dialog.alert sheet button.destructive {{
    background-color: rgba(196, 61, 75, 0.12);
    color: #c43d4b;
}}
dialog.alert sheet button.destructive label {{
    color: #c43d4b;
}}
box.pila-avisos {{
    background: transparent;
}}
box.estado-anillo {{
    padding: {p(12)}px 0;
}}
label.estado-anillo {{
    color: #5f6168;
    font-size: {p(14)}px;
}}
drawingarea.interruptor, widget.interruptor {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    outline: none;
    min-width: {p(52) + 8}px;
    min-height: {p(30) + 8}px;
    padding: 0;
}}
drawingarea.interruptor:focus, drawingarea.interruptor:focus-visible,
widget.interruptor:focus, widget.interruptor:focus-visible {{
    outline: none;
    box-shadow: none;
}}
box.fila-interruptor {{
    min-height: {p(44)}px;
    padding: {p(4)}px 0;
}}
box.lado-llamadas {{
    background-color: rgba(240, 242, 246, 0.58);
    border-right: 1px solid rgba(255, 255, 255, 0.50);
    box-shadow: inset -1px 0 0 rgba(16, 18, 27, 0.08);
    padding: {p(12)}px;
    min-width: {p(300)}px;
    border-top-right-radius: 0;
}}
list.lista-llamadas {{
    background: transparent;
}}
list.lista-llamadas row {{
    border-radius: {RADIO_TARJETA}px;
    margin: 2px 0;
    padding: 0;
    background: transparent;
}}
list.lista-llamadas row:hover {{
    background: rgba(255, 255, 255, 0.45);
}}
list.lista-llamadas row:focus,
list.lista-llamadas row:focus-visible {{
    outline: none;
    box-shadow: none;
}}
list.lista-llamadas row {{
    transition: background 160ms ease-out, box-shadow 160ms ease-out,
                transform 160ms ease-out;
}}
list.lista-llamadas row:selected,
list.lista-llamadas row:selected:hover,
list.lista-llamadas row:selected:focus {{
    outline: none;
    background: rgba(255, 255, 255, 0.92);
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.14), 0 8px 20px rgba(42, 33, 69, 0.12);
}}
box.ico-tipo-grab {{
    min-width: {p(32)}px;
    min-height: {p(32)}px;
    border-radius: 999px;
    background: rgba(16, 18, 27, 0.06);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.55);
}}
box.ico-tipo-grab image {{
    color: #6e6e73;
}}
box.ico-grabar-mic {{
    min-width: {p(40)}px;
    min-height: {p(40)}px;
    border-radius: 999px;
    background: rgba(16, 18, 27, 0.06);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.55);
}}
box.ico-grabar-mic image {{
    color: #1d1d1f;
}}
box.bloque-md {{
    background: rgba(255, 255, 255, 0.60);
    border-radius: 12px;
    padding: {p(14)}px {p(16)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 20px rgba(42, 33, 69, 0.07);
}}
box.bloque-md-cuerpo {{
    padding-top: {p(4)}px;
}}
box.notas-lexa-bloques {{
    padding-top: {p(8)}px;
}}
box.seccion-lexa {{
    padding-top: {p(18)}px;
}}
box.panel-sin-voz {{
    padding: {p(24)}px {p(16)}px;
    min-height: {p(160)}px;
}}
button.enlace-nota {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: {p(2)}px 0;
    min-height: 0;
    opacity: 0.78;
}}
button.enlace-nota:hover {{
    opacity: 1;
    background: transparent;
}}
label.enlace-nota-txt, .enlace-nota-txt {{
    color: #3f4148;
    font-size: {p(13)}px;
    font-weight: 450;
}}
button.enlace-nota image {{
    color: #6e6e73;
}}
label.grabar-tit, .grabar-tit {{
    color: #1d1d1f;
    font-size: {p(16)}px;
    font-weight: 400;
    letter-spacing: -0.2px;
}}
label.grabar-sub, .grabar-sub {{
    color: #6e6e73;
    font-size: {p(13)}px;
    font-weight: 450;
}}
list.lista-llamadas row.grupo-header {{
    background: transparent;
    margin-top: {p(6)}px;
    margin-bottom: 0;
    padding: 0;
}}
list.lista-llamadas row.grupo-header:first-child {{
    margin-top: 0;
}}
list.lista-llamadas row.grupo-header:hover,
list.lista-llamadas row.grupo-header:selected {{
    background: transparent;
    box-shadow: none;
}}
list.lista-llamadas row.grupo-header box.fila-llamada {{
    min-height: 0;
    padding: {p(6)}px {p(14)}px {p(2)}px;
}}
box.fila-llamada {{
    padding: {p(10)}px {p(14)}px;
    min-height: {p(56)}px;
}}
label.fila-titulo, .fila-titulo {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 500;
    letter-spacing: -0.15px;
}}
label.fila-preview, .fila-preview {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 450;
}}
label.fila-meta, .fila-meta {{
    color: #6e6e73;
    font-size: {p(11)}px;
    font-weight: 450;
    font-feature-settings: "tnum";
}}
box.detalle-notas {{
    background-color: rgba(255, 255, 255, 0.55);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.70) 0%,
                                      rgba(255, 255, 255, 0.48) 100%);
}}
label.tecla-f12, .tecla-f12 {{
    background: rgba(16, 18, 27, 0.08);
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
    letter-spacing: 0.02em;
    border-radius: 8px;
    padding: {p(6)}px {p(10)}px;
    min-width: {p(36)}px;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 0 rgba(16, 18, 27, 0.10);
}}
box.tarjeta-grabar {{
    padding: {p(14)}px {p(16)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 10px 26px rgba(16, 18, 27, 0.09),
                0 2px 4px rgba(16, 18, 27, 0.05);
}}
box.tarjeta-inicio-heroe {{
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 12px 28px rgba(16, 18, 27, 0.09);
}}
box.tarjeta-inicio-agenda {{
    background-image: linear-gradient(165deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(248, 249, 252, 0.55) 100%);
}}
box.tarjeta-inicio-tareas {{
    background-image: linear-gradient(195deg, rgba(255, 255, 255, 0.88) 0%,
                                      rgba(252, 252, 254, 0.50) 100%);
}}
box.tarjeta-inicio-gasto {{
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%,
                                      rgba(245, 246, 248, 0.58) 100%);
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.80),
                0 0 0 1px rgba(16, 18, 27, 0.09),
                0 6px 18px rgba(16, 18, 27, 0.06);
}}
box.heroe-lexa {{
    background-color: rgba(255, 255, 255, 0.62);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.88) 0%,
                                      rgba(255, 255, 255, 0.55) 100%);
    border-radius: {RADIO_TARJETA}px;
    padding: {p(18)}px {p(24)}px;
    box-shadow: 0 0 0 1px rgba(42, 33, 69, 0.06),
                0 2px 6px rgba(42, 33, 69, 0.07),
                0 12px 28px rgba(42, 33, 69, 0.08);
}}
box.tarjeta-hist {{
    background-color: rgba(255, 255, 255, 0.72);
    border-radius: {RADIO_TARJETA}px;
    padding: {p(14)}px {p(16)}px;
    margin-bottom: {p(10)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 22px rgba(42, 33, 69, 0.07);
    min-height: {p(72)}px;
}}
box.chip-meta {{
    background: rgba(16, 18, 27, 0.06);
    border-radius: 999px;
    padding: {p(4)}px {p(10)}px;
    min-height: {p(28)}px;
}}
box.nivel-audio {{
    min-height: {p(8)}px;
    background: rgba(16, 18, 27, 0.10);
    border-radius: 999px;
}}
box.nivel-audio-lleno {{
    min-height: {p(8)}px;
    background: #e5352b;
    border-radius: 999px;
}}
box.hoy-fila {{
    padding: {p(5)}px {p(10)}px;
    border-radius: 10px;
}}
box.hoy-fila.proximo {{
    background: rgba(42, 33, 69, 0.08);
}}
box.hoy-fila.pasado {{
    opacity: 0.5;
}}
label.hoy-hora {{
    color: #2A2145;
    font-weight: 400;
}}
label.hoy-badge {{
    color: #2A2145;
    background: rgba(42, 33, 69, 0.10);
    border-radius: 999px;
    padding: 1px 10px;
    font-weight: 400;
}}
/* Modificador de tamaño: siempre junto a una variante (boton-vidrio boton-chico). */
button.boton-chico {{
    min-height: 0;
    padding: {p(6)}px {p(14)}px;
    font-size: {p(13)}px;
    border-radius: 10px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.16), 0 8px 18px rgba(42, 33, 69, 0.14);
}}
box.chip-sync {{
    background: rgba(255, 255, 255, 0.72);
    border-radius: 999px;
    padding: {p(5)}px {p(12)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.10), 0 6px 14px rgba(42, 33, 69, 0.08);
}}
box.punto-sync {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    border-radius: 999px;
    background: #1F4D36;
}}
box.grilla-semana {{
    background-color: rgba(255, 255, 255, 0.58);
}}
box.col-dia-cal {{
    border-left: 1px solid rgba(16, 18, 27, 0.08);
    border-top: 2px solid transparent;      /* como el de hoy: las celdas arrancan a la misma altura */
    padding: {p(6)}px {p(3)}px;
    min-width: {p(76)}px;      /* con esto los siete días entran en media pantalla */
}}
box.evento-cal-celda {{
    background: rgba(255, 255, 255, 0.78);
    border-radius: 10px;
    padding: {p(8)}px {p(7)}px;
    margin-bottom: {p(6)}px;
    min-height: {p(36)}px;
    box-shadow: 0 1px 2px rgba(42, 33, 69, 0.08), 0 8px 22px rgba(42, 33, 69, 0.07);
}}
box.evento-cal-celda label.hora-evento {{
    color: #2A2145;
    font-weight: 400;
}}
box.evento-cal-celda.evento-pasado {{
    opacity: 0.55;
}}
box.evento-cal-celda box.acc-evento {{
    opacity: 0;
}}
box.evento-cal-celda box.acc-evento button {{
    min-height: 0;
    min-width: 0;
    padding: {p(2)}px {p(5)}px;
}}
box.evento-cal-celda:hover box.acc-evento,
box.evento-cal-celda:focus-within box.acc-evento {{
    opacity: 1;
}}
box.evento-cal-celda label.hora-evento {{ transition: opacity 120ms ease-out; }}
box.evento-cal-celda:hover label.hora-evento,
box.evento-cal-celda:focus-within label.hora-evento {{ opacity: 0; }}
box.col-dia-cal.col-hoy {{
    background: linear-gradient(180deg, rgba(42, 33, 69, 0.07) 0%, rgba(42, 33, 69, 0) 70%);
    border-top: 2px solid #2A2145;
}}
box.doc-notas {{
    padding: {p(28)}px {p(36)}px {p(40)}px;
}}
entry.titulo-doc {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    color: #1d1d1f;
    font-weight: 400;
    font-size: {p(26)}px;
    letter-spacing: -0.45px;
    padding: 0;
    min-height: {p(40)}px;
}}
entry.titulo-doc:focus, entry.titulo-doc:focus-visible {{
    box-shadow: none;
    outline: none;
}}
box.meta-doc {{
    padding: {p(2)}px 0 {p(6)}px;
}}
box.barra-doc {{
    padding: {p(8)}px 0 {p(14)}px;
}}
box.seccion-doc {{
    padding: {p(14)}px 0 {p(8)}px;
}}
box.seccion-mis-notas {{
    padding: {p(2)}px 0 {p(4)}px;
}}
label.md-h2, .md-h2 {{
    color: #6e6e73;
    font-size: {p(12)}px;
    font-weight: 600;
    letter-spacing: 0.02em;
    text-transform: uppercase;
    margin-top: 0;
}}
label.md-li, .md-li {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
    padding-left: {p(4)}px;
}}
label.md-p, .md-p {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 450;
}}
box.vacio-amigable {{
    padding: {p(48)}px {p(24)}px;
}}
label.vacio-tit, .vacio-tit {{
    color: #1d1d1f;
    font-size: {p(16)}px;
    font-weight: 400;
    letter-spacing: -0.25px;
}}
box.caja-mis-notas {{
    min-height: {p(100)}px;
    background: rgba(248, 249, 251, 0.62);
}}
/* GTK4: MenuButton es el nodo menubutton con un button adentro. */
menubutton.menu-mas > button {{
    min-width: {p(36)}px;
    min-height: {p(36)}px;
    padding: 0;
    color: #3a3a3c;
    font-weight: 400;
    background: rgba(118, 118, 128, 0.12);
    border: none;
    box-shadow: none;
}}
menubutton.menu-mas > button:hover {{
    background: rgba(118, 118, 128, 0.22);
}}
label.menu-peligro, .menu-peligro {{
    color: #c43d4b;
}}
box.punto-orden {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    border-radius: 999px;
    background-color: #8e93a0;
}}
box.punto-orden.orden-local {{ background-color: #2A2145; }}
box.punto-orden.orden-ia {{ background-color: #6F64D6; }}
box.punto-orden.orden-aprendido {{ background-color: #A99CE8; }}
box.punto-orden.orden-fallo {{ background-color: #9a9ea9; }}
box.stat-lexa {{
    padding: {p(4)}px {p(20)}px;
    border-left: 1px solid rgba(42, 33, 69, 0.09);
}}
label.barra-chip {{
    font-size: {p(11)}px;
    font-weight: 600;
    padding: {p(1)}px {p(7)}px;
    min-height: 0;
    border-radius: {p(6)}px;
    background: rgba(255, 255, 255, 0.22);
}}
entry.barra-campo {{
    min-height: {p(32)}px;
    padding: 0 {p(12)}px;
    border-radius: {p(10)}px;
    background-color: rgba(42, 33, 69, 0.05);
    border: 1px solid rgba(42, 33, 69, 0.14);
    box-shadow: none;
}}
entry.barra-campo:focus-within {{ border-color: #6F64D6; }}
box.panel-lexa {{
    padding: {p(12)}px {p(16)}px;
    border-radius: {p(14)}px;
    background-color: #ffffff;
    border: 1px solid rgba(42, 33, 69, 0.16);
    box-shadow: 0 8px 24px rgba(42, 33, 69, 0.18);
}}
button.boton-principal.boton-acceso {{
    min-height: {p(32)}px;
    padding: 0 {p(14)}px;
    border-radius: {RADIO_BOTON}px;
    font-size: {p(14)}px;
    background-color: #2A2145;
    background-image: none;
    box-shadow: none;
}}
box.centro-lexa {{
    padding: {p(4)}px {p(8)}px {p(4)}px 0;
}}
box.fila-hover-acc button.boton-icono,
box.fila-hover-acc menubutton.menu-mas {{
    opacity: 0;
    transition: opacity 200ms ease-out;
}}
box.fila-hover-acc:hover button.boton-icono,
box.fila-hover-acc:hover menubutton.menu-mas,
box.fila-hover-acc:focus-within button.boton-icono,
box.fila-hover-acc:focus-within menubutton.menu-mas {{
    opacity: 1;
}}
box.ajustes-lado {{
    min-width: {p(180)}px;
    padding: {p(28)}px {p(8)}px {p(16)}px {p(20)}px;
    background: transparent;
    box-shadow: none;
}}
list.lista-ajustes {{
    background: transparent;
}}
list.lista-ajustes row {{
    border-radius: {RADIO_BOTON}px;
    padding: 0;
    min-height: {p(38)}px;
    background: transparent;
}}
list.lista-ajustes row:hover {{
    background: rgba(118, 118, 128, 0.07);
}}
list.lista-ajustes row:selected, list.lista-ajustes row:selected:hover {{
    background: rgba(255, 255, 255, 0.82);
    box-shadow: none;
}}
list.lista-ajustes row:focus, list.lista-ajustes row:selected:focus {{
    outline: none;
    box-shadow: none;
}}
list.lista-ajustes row:focus-visible {{
    outline: 2px solid rgba(42, 33, 69, 0.45);
    outline-offset: -2px;
}}
list.lista-ajustes row:selected label.cuerpo {{
    font-weight: 400;
}}
box.fila-ajuste-cat {{
    padding: {p(8)}px {p(14)}px;
    min-height: {p(38)}px;
}}
list.lista-ajustes image {{
    color: #3a3d45;
    -gtk-icon-style: symbolic;
    opacity: 1;
}}
list.lista-ajustes row:selected image {{
    color: #1d1d1f;
}}
list.lista-ajustes label.cuerpo {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
}}

box.check, button.check-boton {{
    min-width: {p(24)}px;
    min-height: {p(24)}px;
    padding: 0;
    border-radius: 999px;
    border: 1.5px solid rgba(42, 33, 69, 0.45);
    background: rgba(255, 255, 255, 0.80);
    background-image: none;
    box-shadow: none;
    outline: none;
}}
button.check-boton:hover, button.check-boton:focus {{
    background: rgba(42, 33, 69, 0.08);
    background-image: none;
    border-color: #2A2145;
}}
button.check-boton:active {{
    background: rgba(16, 18, 27, 0.16);
    background-image: none;
}}
button.check-boton:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
box.check.hecho, button.check-boton.hecho, button.check-boton.hecho:hover {{
    background: #2A2145;
    background-image: none;
    border: none;
}}
button.check-boton.hecho:active {{
    background: #000000;
    background-image: none;
}}
label.check-ok, image.check-ok {{
    color: #ffffff;
    font-size: {p(11)}px;
    font-weight: 400;
}}
label.hecho, .hecho {{
    color: #5f6168;
}}
dropdown, combobox {{
    background: none;
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    font-size: {p(14)}px;
    border-radius: 999px;
    outline: none;
}}
dropdown.combo-vidrio,
dropdown.combo-vidrio:hover,
dropdown.combo-vidrio:focus,
dropdown.combo-vidrio:focus-visible,
dropdown.combo-vidrio:backdrop,
dropdown.combo-vidrio:disabled {{
    background: none;
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    outline: none;
}}
dropdown.combo-vidrio > button,
dropdown.combo-vidrio > button.combo,
dropdown.combo-vidrio > button.toggle,
dropdown.combo-vidrio > button:hover,
dropdown.combo-vidrio > button:active,
dropdown.combo-vidrio > button:checked,
dropdown.combo-vidrio > button:focus,
dropdown.combo-vidrio > button:focus-visible,
dropdown.combo-vidrio > button:disabled,
dropdown.combo-vidrio > button:backdrop {{
    background: rgba(255, 255, 255, 0.72);
    background-image: none;
    color: #1d1d1f;
    opacity: 1;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: 0;
    margin: 0;
    padding: 0 {p(14)}px 0 {p(16)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 3px rgba(16, 18, 27, 0.08);
    outline: none;
    font-weight: 400;
    font-size: {p(14)}px;
}}
dropdown.combo-vidrio > button:hover,
dropdown.combo-vidrio > button:checked,
dropdown.combo-vidrio > button:focus,
dropdown.combo-vidrio > button:focus-visible {{
    background: rgba(255, 255, 255, 0.90);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 6px rgba(16, 18, 27, 0.10);
}}
dropdown.combo-vidrio > button:active {{
    background: rgba(236, 238, 242, 0.90);
}}
dropdown.combo-vidrio > button:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
dropdown.combo-vidrio > button:disabled {{
    opacity: 0.45;
}}
dropdown.combo-vidrio > button > box {{
    background: none;
    box-shadow: none;
    border: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
}}
dropdown.combo-vidrio > button label,
dropdown.combo-vidrio > button image,
dropdown.combo-vidrio > button arrow {{
    color: #1d1d1f;
    opacity: 1;
    margin: 0;
}}
dropdown.combo-vidrio > button arrow,
dropdown.combo-vidrio > button image {{
    margin-left: {p(4)}px;
}}
menubutton.combo-vidrio {{
    background: none;
    background-color: transparent;
    border: none;
    box-shadow: none;
    padding: 0;
    margin: 0;
    min-height: {p(40)}px;
    outline: none;
}}
menubutton.combo-vidrio > button {{
    background: rgba(255, 255, 255, 0.72);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: 0;
    margin: 0;
    padding: 0 {p(14)}px 0 {p(16)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.65),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 1px 3px rgba(16, 18, 27, 0.08);
    outline: none;
    font-weight: 400;
    font-size: {p(14)}px;
}}
menubutton.combo-vidrio > button:hover,
menubutton.combo-vidrio > button:checked {{
    background: rgba(255, 255, 255, 0.90);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 6px rgba(16, 18, 27, 0.10);
}}
menubutton.combo-vidrio > button label,
menubutton.combo-vidrio > button image {{
    color: #1d1d1f;
}}
button.item-menu,
menubutton.item-menu > button {{
    background: transparent;
    background-image: none;
    border: none;
    border-radius: 8px;
    box-shadow: none;
    padding: {p(8)}px {p(10)}px;
    min-height: {p(36)}px;
    min-width: {p(200)}px;
    margin: 0;
    font-weight: 400;
    font-size: {p(13)}px;
    color: #1d1d1f;
}}
button.item-menu:hover,
menubutton.item-menu > button:hover {{
    background: rgba(16, 18, 27, 0.08);
}}
button.item-menu-peligro:hover {{
    background: rgba(196, 61, 75, 0.10);
}}
button.item-menu label,
menubutton.item-menu > button label {{
    color: #1d1d1f;
}}
button.item-menu image,
menubutton.item-menu > button image {{
    color: #5f6168;
}}
button.item-menu-peligro label,
button.item-menu-peligro image {{
    color: #c43d4b;
}}
popover.menu-plano > contents {{
    padding: 6px;
    min-width: {p(220)}px;
}}
popover, popover.background, popover.menu, dropdown popover {{
    background-color: rgba(255, 255, 255, 0.88);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 14px;
    padding: 0;
    margin: 0;
    outline: none;
    min-width: 0;
    min-height: 0;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 10px 28px rgba(16, 18, 27, 0.14);
}}
popover > arrow, popover.background > arrow, popover.menu > arrow,
dropdown popover > arrow {{
    background: none;
    background-color: transparent;
    border: none;
    box-shadow: none;
    min-width: 0;
    min-height: 0;
    margin: 0;
    padding: 0;
}}
popover > contents, popover.background > contents, popover.menu > contents,
dropdown popover > contents {{
    background-color: transparent;
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 14px;
    padding: 6px;
    margin: 0;
    min-width: 0;
    min-height: 0;
    box-shadow: none;
}}
popover scrolledwindow, dropdown popover scrolledwindow,
popover overshoot, popover undershoot {{
    background: none;
    background-color: transparent;
    box-shadow: none;
    border: none;
    padding: 0;
    margin: 0;
    min-width: 0;
    min-height: 0;
}}
popover listview, popover.menu listview, dropdown popover listview {{
    background: transparent;
    padding: 0;
    margin: 0;
    min-width: 0;
}}
popover listview row, popover.menu listview row, dropdown popover listview row {{
    color: #1d1d1f;
    border-radius: 10px;
    padding: 0 {p(12)}px;
    min-height: 40px;
    background: transparent;
}}
popover listview row:selected,
popover.menu listview row:selected,
dropdown popover listview row:selected,
popover listview row:hover,
popover.menu listview row:hover,
dropdown popover listview row:hover {{
    background: rgba(16, 18, 27, 0.08);
    color: #1d1d1f;
}}
popover listview row image, dropdown popover listview row image {{
    color: #1d1d1f;
    min-width: 16px;
}}
box.intervencion.busca-fila {{
    box-shadow: 0 0 0 2px #ffc14a;
}}
label.cerebro-ok, .cerebro-ok {{
    color: #2d6a4f;
    font-size: {p(13)}px;
    font-weight: 400;
}}
box.intervencion {{
    padding: {p(8)}px {p(10)}px {p(8)}px {p(8)}px;
    border-radius: 12px;
    margin-top: {p(6)}px;
}}
box.barra-habla {{
    min-width: 3px;
    min-height: {p(28)}px;
    border-radius: 99px;
}}
label.quien-habla, .quien-habla {{
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.aviso-deshacer {{
    background-color: rgba(255, 255, 255, 0.78);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(255, 255, 255, 0.65) 100%);
    border: none;
    border-radius: 999px;
    padding: {p(8)}px {p(8)}px {p(8)}px {p(18)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 8px 22px rgba(16, 18, 27, 0.12);
}}
label.aviso-deshacer-txt, .aviso-deshacer-txt {{
    color: #1d1d1f;
    font-size: {p(14)}px;
    font-weight: 400;
}}
box.buscar-fondo {{
    background: rgba(16, 18, 27, 0.28);
}}
box.buscar-vidrio {{
    background-color: rgba(255, 255, 255, 0.78);
    background-image: linear-gradient(180deg, rgba(255, 255, 255, 0.92) 0%,
                                      rgba(255, 255, 255, 0.62) 100%);
    border-radius: 20px;
    padding: {p(14)}px {p(16)}px {p(10)}px;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.70),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 18px 40px rgba(16, 18, 27, 0.18);
}}
box.overlay-dialogo {{
    padding: {p(18)}px {p(18)}px {p(16)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.85),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 18px 40px rgba(16, 18, 27, 0.16);
}}
list.lista-buscar {{
    background: transparent;
    margin-top: {p(8)}px;
}}
list.lista-buscar row {{
    border-radius: 10px;
    padding: 0;
    min-height: 0;
    background: transparent;
}}
list.lista-buscar row:hover,
list.lista-buscar row:selected {{
    background: rgba(118, 118, 128, 0.12);
}}
box.fila-buscar {{
    padding: {p(8)}px {p(10)}px;
}}
label.kbd, .kbd {{
    font-size: {p(12)}px;
    font-weight: 400;
    color: #1d1d1f;
    background: rgba(16, 18, 27, 0.06);
    border-radius: 6px;
    padding: {p(4)}px {p(8)}px;
}}
box.estado-lexa {{
    padding: {p(2)}px 0;
}}
box.punto-estado {{
    min-width: {p(8)}px;
    min-height: {p(8)}px;
    background-color: #8d919b;
    border-radius: 999px;
}}
box.punto-estado.activo {{
    background-color: #2f9e44;
}}
box.punto-estado.ok, box.punto-estado.verde {{
    background-color: #2f9e44;
}}
box.punto-estado.aviso, box.punto-estado.amarillo {{
    background-color: #e6a700;
}}
box.punto-estado.inactivo, box.punto-estado.rojo, box.punto-estado.mal {{
    background-color: #e5352b;
}}
box.punto-estado.escuchando {{
    background-color: #6F64D6;
}}
box.switcher-vidrio {{
    margin-bottom: 0;
}}
label.privacidad, .privacidad {{
    color: #5c5f66;
    font-size: {p(12)}px;
}}
box.fila-estado-sistema {{
    padding: {p(6)}px 0;
}}
box.barra-gasto {{
    min-height: {p(8)}px;
    background: rgba(16, 18, 27, 0.10);
    border-radius: 999px;
}}
box.barra-gasto-lleno {{
    min-height: {p(8)}px;
    background: #1d1d1f;
    border-radius: 999px;
}}
box.barra-gasto.alerta box.barra-gasto-lleno {{
    background: #e5352b;
}}
box.barra-gasto.aviso box.barra-gasto-lleno {{
    background: #8d919b;
}}
label.alerta, .alerta {{
    color: #8b2942;
    font-size: {p(13)}px;
    font-weight: 400;
}}
box.fila-estado {{
    padding: {p(2)}px 0;
}}
button.chip {{
    background: rgba(16, 18, 27, 0.06);
    background-image: none;
    color: #4a4d55;
    border: none;
    border-radius: 999px;
    min-height: {p(40)}px;
    min-width: {p(88)}px;
    padding: 0 {p(16)}px;
    font-size: {p(14)}px;
    font-weight: 400;
    box-shadow: none;
}}
button.chip:hover {{
    background: rgba(16, 18, 27, 0.10);
}}
button.chip.activo {{
    background: #1d1d1f;
    color: #ffffff;
}}
expander.mas-opciones {{
    min-height: {p(40)}px;
    margin-top: {p(6)}px;
    color: #1d1d1f;
}}
expander.mas-opciones title,
expander.mas-opciones > title,
expander.mas-opciones title label {{
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    opacity: 1;
}}
expander.mas-opciones arrow {{
    color: #6e6e73;
    min-width: {p(16)}px;
    min-height: {p(16)}px;
    opacity: 1;
    -gtk-icon-size: {p(14)}px;
}}
box.cuerpo-avanzado {{
    padding: {p(8)}px 0 {p(4)}px;
}}
button.boton-hora {{
    min-height: {p(32)}px;
    min-width: {p(64)}px;
    padding: 0 {p(10)}px;
    font-feature-settings: "tnum";
    font-weight: 400;
    font-size: {p(13)}px;
}}
box.ctrl-unidad {{
    min-height: {p(32)}px;
}}
entry.campo-compacto {{
    min-height: {p(32)}px;
    min-width: {p(44)}px;
    padding: 0 {p(8)}px;
    font-feature-settings: "tnum";
    font-weight: 400;
}}
label.unidad-ctrl, .unidad-ctrl {{
    color: #6e6e73;
    font-size: {p(13)}px;
    font-weight: 400;
}}
label.aviso-hora, .aviso-hora {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
}}
image.aviso-campana {{
    color: #5f6168;
}}
dropdown.combo-aviso {{
    min-width: {p(152)}px;
}}
box.fila-tarea {{
    border-radius: 12px;
    padding: {p(8)}px {p(10)}px;
    transition: background 120ms ease;
}}
box.fila-tarea:hover {{
    background: rgba(42, 33, 69, 0.045);
}}
box.fila-tarea.sel {{
    background: rgba(16, 18, 27, 0.06);
}}
box.fila-tarea.vencida {{
    background: rgba(255, 59, 48, 0.08);
}}
box.fila-tarea.vencida.sel {{
    background: rgba(255, 59, 48, 0.14);
}}
box.fila-tarea.tarea-card.vencida {{
    background: rgba(255, 255, 255, 0.80);
}}
box.fila-tarea.tarea-card.vencida:hover {{
    background: rgba(255, 255, 255, 0.95);
}}
label.vencida, .vencida {{
    color: #c43d4b;
    font-size: {p(12)}px;
    font-weight: 400;
}}
label.grupo-dia, .grupo-dia {{
    color: #6e6e73;
    font-size: {p(11)}px;
    font-weight: 400;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    padding: {p(2)}px 0 0;
}}
box.punto-proyecto {{
    min-width: 10px;
    min-height: 10px;
    border-radius: 999px;
    background: #5B8DEF;
}}
label.prio-p1, .prio-p1 {{ color: #c43d4b; font-size: {p(12)}px; font-weight: 400; }}
label.prio-p2, .prio-p2 {{ color: #5f6168; font-size: {p(12)}px; font-weight: 400; }}
label.prio-p3, .prio-p3 {{ color: #6e6e73; font-size: {p(12)}px; font-weight: 400; }}
box.panel-detalle {{
    padding-top: {p(8)}px;
}}
box.tarjeta-hoy {{
    padding: {p(22)}px {p(24)}px;
}}
box.bloque-hoy {{
    padding: {p(4)}px 0;
}}
box.fila-hoy-acc {{
    min-height: {p(40)}px;
}}
box.fila-hoy-acc > button {{
    min-height: {p(40)}px;
}}
label.paso-ok, .paso-ok {{
    color: #2d6a4f;
    font-size: {p(12)}px;
    font-weight: 400;
}}
label.paso-pendiente, .paso-pendiente {{
    color: #5f6168;
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.paso {{
    padding: {p(4)}px 0;
}}
label.en-min, .en-min {{
    color: #1d1d1f;
    font-size: {p(12)}px;
    font-weight: 400;
}}
box.tarjeta-hoy label.etiqueta {{
    margin-top: {p(4)}px;
}}
box.top-pedido {{
    padding: {p(4)}px 0;
}}
window.flow-lexa.reducir-movimiento box.tarjeta,
window.flow-lexa.reducir-movimiento box.tarjeta-kpi,
window.flow-lexa.reducir-movimiento button.boton-vidrio,
window.flow-lexa.reducir-movimiento button.boton-principal,
window.flow-lexa.reducir-movimiento list.lista-llamadas row {{
    transition: none;
}}
window.flow-lexa.reducir-movimiento box.tarjeta:hover,
window.flow-lexa.reducir-movimiento box.tarjeta-kpi:hover {{
    transform: none;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.75),
                0 0 0 1px rgba(16, 18, 27, 0.10),
                0 8px 22px rgba(16, 18, 27, 0.07);
}}
window.flow-lexa.reducir-movimiento button.boton-vidrio:hover,
window.flow-lexa.reducir-movimiento button.boton-principal:hover,
window.flow-lexa.reducir-movimiento button.boton-vidrio:active,
window.flow-lexa.reducir-movimiento button.boton-principal:active {{
    transform: none;
}}
window.flow-lexa.reducir-movimiento box.punto-rojo.pulso,
window.flow-lexa.reducir-movimiento box.punto-estado.escuchando,
window.flow-lexa.reducir-movimiento row.item-entra,
window.flow-lexa.reducir-movimiento box.item-entra,
window.flow-lexa.reducir-movimiento box.entra-bloque,
window.flow-lexa.reducir-movimiento flowbox.entra-bloque,
window.flow-lexa.reducir-movimiento box.overlay-dialogo,
window.flow-lexa.reducir-movimiento box.buscar-vidrio {{
    animation: none;
    opacity: 1;
    transform: none;
}}
box.fila-ajustes {{
    min-height: {p(47)}px;
    padding: {p(4)}px {p(2)}px;
}}
box.fila-ajustes image.fila-ajustes-icono {{
    color: #6e6e73;
    min-width: {p(22)}px;
}}
label.fila-ajustes-tit, .fila-ajustes-tit {{
    color: #1d1d1f;
    font-size: {p(15)}px;
    font-weight: 500;
}}
label.fila-ajustes-sub, .fila-ajustes-sub {{
    color: #6e6e73;
    font-size: {p(12)}px;
    font-weight: 450;
    opacity: 1;
}}
button.keycap, label.keycap {{
    background: rgba(255, 255, 255, 0.88);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.95) 0%,
                                      rgba(236,238,242,0.85) 100%);
    color: #1d1d1f;
    font-size: {p(13)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
    border: none;
    border-radius: 8px;
    min-height: {p(32)}px;
    min-width: {p(36)}px;
    padding: {p(4)}px {p(10)}px;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.90),
                0 0 0 1px rgba(16, 18, 27, 0.14),
                0 2px 0 rgba(16, 18, 27, 0.10),
                0 1px 2px rgba(16, 18, 27, 0.06);
}}
button.keycap:hover, button.keycap:focus {{
    background: #ffffff;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.95),
                0 0 0 1px rgba(16, 18, 27, 0.20),
                0 2px 0 rgba(16, 18, 27, 0.12);
}}
button.keycap:active {{
    background: rgba(236, 238, 242, 0.95);
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14);
}}
box.fila-atajo {{
    min-height: {p(47)}px;
    padding: {p(4)}px 0;
}}
spinbutton.hora-compacta {{
    min-width: {p(56)}px;
}}

{_css_movimiento()}
{_css_oscuro(p, radio)}

/* Un solo fondo: la barra usa el mismo de la ventana; arriba, tarjetas sólidas. */
window.flow-lexa box.lado {{
    background-color: transparent;
    border-right: 1px solid rgba(16, 18, 27, 0.10);
    box-shadow: none;
}}
window.flow-lexa box.lado label.meta {{
    color: #3a3d45;
}}
window.flow-lexa box.indicador-nav {{
    background-color: rgba(255, 255, 255, 0.92);
    box-shadow: 0 1px 2px rgba(16, 18, 27, 0.10);
}}
window.flow-lexa box.tarjeta, window.flow-lexa box.tarjeta-kpi,
window.flow-lexa box.heroe-lexa, window.flow-lexa box.tarjeta-hist,
window.flow-lexa box.tarea-card {{
    background-color: rgba(255, 255, 255, 0.92);
    background-image: none;
    box-shadow: 0 1px 2px rgba(16, 18, 27, 0.10);
}}
window.flow-lexa box.tarjeta.clickable:hover {{
    background-color: rgba(255, 255, 255, 0.97);
    box-shadow: 0 1px 3px rgba(16, 18, 27, 0.14);
}}
window.flow-lexa.tema-oscuro box.lado {{
    border-right: 1px solid rgba(255, 255, 255, 0.10);
}}
window.flow-lexa.tema-oscuro box.lado label.meta {{
    color: #c7c7cc;
}}
window.flow-lexa.tema-oscuro box.indicador-nav,
window.flow-lexa.tema-oscuro box.tarjeta, window.flow-lexa.tema-oscuro box.tarjeta-kpi,
window.flow-lexa.tema-oscuro box.heroe-lexa, window.flow-lexa.tema-oscuro box.tarjeta-hist,
window.flow-lexa.tema-oscuro box.tarea-card {{
    background-color: rgba(18, 19, 22, 0.92);
    background-image: none;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.06);
}}
window.flow-lexa.tema-oscuro box.tarjeta.clickable:hover {{
    background-color: rgba(26, 27, 31, 0.96);
}}

/* Se ve dónde está el teclado. */
window.flow-lexa box.cuerpo-ventana stack button:focus-visible,
window.flow-lexa box.cuerpo-ventana stack dropdown:focus-visible,
window.flow-lexa box.cuerpo-ventana stack widget.interruptor:focus-visible,
window.flow-lexa box.cuerpo-ventana stack drawingarea.interruptor:focus-visible,
window.flow-lexa box.cuerpo-ventana stack row:focus-visible,
window.flow-lexa box.cuerpo-ventana stack flowboxchild:focus-visible {{
    outline: 2px solid #2A2145;
    outline-offset: 1px;
}}
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack button:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack dropdown:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack widget.interruptor:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack drawingarea.interruptor:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack row:focus-visible,
window.flow-lexa.tema-oscuro box.cuerpo-ventana stack flowboxchild:focus-visible {{
    outline-color: #CDBEFA;
}}
{_css_vidrios(radio)}
{_css_hablantes()}
"""


RADIO_VIDRIO = RADIO_TARJETA
TEMAS = ("sistema", "claro", "oscuro")  # el modo transparente es un interruptor aparte

# Los cuatro vidrios salen de la misma plantilla; solo cambian estos valores.
# Acento Nudo: #2A2145 sobre claro, #CDBEFA sobre oscuro. Sin colores saturados:
# el color del modo líquido lo pone el fondo de pantalla que se ve a través.
_VIDRIO = {
    # Claro: casi opaco y limpio, para que un fondo de pantalla oscuro no lo ensucie de gris.
    "claro": {
        "raiz": "window.flow-lexa",
        "ventana": "rgba(226, 227, 232, 1)",   # opaca: con «Fondo transparente» apagado no se ve nada detrás
        "ventana_img": "none",
        "lado": "rgba(20, 22, 30, 0.045)",
        "lado_borde": "rgba(20, 22, 30, 0.10)",
        "tarjeta": "rgba(236, 238, 241, 1)",
        "tarjeta_img": "none",
        "tarjeta_hover": "rgba(241, 242, 245, 1)",
        "borde": "rgba(20, 22, 30, 0.09)",
        "sombra": "0 1px 2px rgba(20,22,30,0.05)",
        "pastilla": "#f4f5f7",
        "pastilla_img": "none",
        "pastilla_borde": "transparent",
        "pastilla_sombra": "0 1px 2px rgba(20,22,30,0.14)",
        "segmento": "rgba(20, 22, 30, 0.08)",
        "chip": "#43454d",
        "chip_activo": "#15151a",
        "separador": "rgba(20, 22, 30, 0.10)",
    },
    # Oscuro: negro ahumado, plano.
    "oscuro": {
        "raiz": "window.flow-lexa.tema-oscuro",
        "ventana": "rgba(14, 15, 18, 1)",      # opaca, igual que el claro
        "ventana_img": "none",
        "lado": "rgba(0, 0, 0, 0.22)",
        "lado_borde": "rgba(255, 255, 255, 0.07)",
        "tarjeta": "rgba(255, 255, 255, 0.055)",
        "tarjeta_img": "none",
        "tarjeta_hover": "rgba(255, 255, 255, 0.085)",
        "borde": "rgba(255, 255, 255, 0.08)",
        "sombra": "none",
        "pastilla": "rgba(255, 255, 255, 0.13)",
        "pastilla_img": "none",
        "pastilla_borde": "transparent",
        "pastilla_sombra": "inset 0 1px 0 rgba(255,255,255,0.08), 0 1px 2px rgba(0,0,0,0.22)",
        "segmento": "rgba(255, 255, 255, 0.06)",
        "chip": "#a3aab3",
        "chip_activo": "#ffffff",
        "separador": "rgba(255, 255, 255, 0.09)",
    },
    # Transparentes: la ventana es un solo vidrio, con el tinte bajo a propósito (se quiere bien
    # transparente). Lo que lleva texto encima —lateral y tarjetas— tapa un poco más: sobre un fondo de
    # pantalla claro, sin eso las letras del oscuro quedaban en 3:1. El texto suelto sobre la ventana
    # sigue dependiendo del fondo. Sin sombras en las letras.
    "transp_oscuro": {
        "raiz": "window.flow-lexa.tema-liquido",
        "ventana": "rgba(16, 16, 20, 0.37)",
        "ventana_img": "none",
        "lado": "rgba(16, 16, 20, 0.26)",
        "lado_borde": "rgba(255, 255, 255, 0.06)",
        "tarjeta": "rgba(16, 16, 20, 0.26)",
        "tarjeta_img": "none",
        "tarjeta_hover": "rgba(12, 12, 16, 0.12)",
        "borde": "rgba(255, 255, 255, 0.09)",
        "sombra": "none",
        "pastilla": "rgba(255, 255, 255, 0.13)",
        "pastilla_img": "none",
        "pastilla_borde": "transparent",
        "pastilla_sombra": "none",
        "segmento": "rgba(16, 16, 20, 0.34)",
        "chip": "#d2d2d8",
        "chip_activo": "#ffffff",
        "separador": "rgba(255, 255, 255, 0.08)",
    },
    "transp_claro": {
        "raiz": "window.flow-lexa.tema-liquido-claro",
        "ventana": "rgba(255, 255, 255, 0.24)",
        "ventana_img": "none",
        "lado": "rgba(255, 255, 255, 0.40)",
        "lado_borde": "rgba(20, 22, 30, 0.08)",
        "tarjeta": "rgba(255, 255, 255, 0.46)",
        "tarjeta_img": "none",
        "tarjeta_hover": "rgba(255, 255, 255, 0.60)",
        "borde": "rgba(20, 22, 30, 0.09)",
        "sombra": "none",
        "pastilla": "rgba(255, 255, 255, 0.46)",
        "pastilla_img": "none",
        "pastilla_borde": "transparent",
        "pastilla_sombra": "0 1px 2px rgba(20,22,30,0.10)",
        "segmento": "rgba(20, 22, 30, 0.08)",
        "chip": "#2b2c33",
        "chip_activo": "#15151a",
        "separador": "rgba(20, 22, 30, 0.10)",
    },
}

_SEL_TARJETAS = ("box.tarjeta", "box.tarjeta-kpi", "box.heroe-lexa", "box.tarjeta-hist", "box.tarea-card")


def _css_vidrio(t, radio=RADIO_VENTANA):
    """Un modo de vidrio (claro, oscuro o transparente) a partir de sus valores."""
    o = t["raiz"]
    return f"""
{o} {{
    background-color: {t["ventana"]};
    background-image: {t["ventana_img"]};
}}
{o} box.lado {{
    background-color: {t["lado"]};
    border-right: 1px solid {t["lado_borde"]};
    box-shadow: none;
}}
{_sel(o, _SEL_TARJETAS)} {{
    background-color: {t["tarjeta"]};
    background-image: {t["tarjeta_img"]};
    border: 1px solid {t["borde"]};
    border-radius: {RADIO_VIDRIO}px;
    box-shadow: {t["sombra"]};
}}
{o} box.tarjeta.clickable:hover {{
    background-color: {t["tarjeta_hover"]};
    box-shadow: {t["sombra"]};
}}
{o} box.indicador-nav {{
    background-color: {t["pastilla"]};
    background-image: {t["pastilla_img"]};
    border: 1px solid {t["pastilla_borde"]};
    border-radius: 12px;
    box-shadow: {t["pastilla_sombra"]};
}}
{o} box.segmento {{
    background: {t["segmento"]};
    box-shadow: inset 0 0 0 1px {t["separador"]};
}}
{o} box.segmento button.chip {{
    background: transparent;
    background-image: none;
    color: {t["chip"]};
}}
{o} box.segmento button.chip.activo {{
    background-color: {t["pastilla"]};
    background-image: {t["pastilla_img"]};
    color: {t["chip_activo"]};
    box-shadow: {t["pastilla_sombra"]};
}}
{o} separator {{
    background-color: {t["separador"]};
}}
"""


def _css_vidrios(radio=RADIO_VENTANA):
    """Los cuatro vidrios. El orden importa: claro (base), oscuro y transparente encima."""
    liq = _VIDRIO["transp_oscuro"]["raiz"]
    claro = _VIDRIO["transp_claro"]["raiz"]
    return f"""
/* Vidrio líquido: tres modos desde la misma plantilla (_VIDRIO). */
box.segmento.segmento-compacto button.chip {{
    min-width: 0;
    padding: {px(8)}px {px(10)}px;
}}
/* GTK 4.24+ le avisa al compositor qué zona desenfocar (ext-background-effect). Si la ventana no
   lo pide, Hyprland le apaga el blur aunque lo tenga activado. GTK más viejo ignora esta línea. */
window.flow-lexa {{
    backdrop-filter: blur(24px);
}}
{_css_vidrio(_VIDRIO["claro"], radio)}
{_css_vidrio(_VIDRIO["oscuro"], radio)}
{_css_vidrio(_VIDRIO["transp_oscuro"], radio)}
{_css_vidrio(_VIDRIO["transp_claro"], radio)}
{_css_grises_oscuro()}
{_css_fino("claro")}
{_css_fino("oscuro")}
{_css_fino("transp_oscuro")}
{_css_fino("transp_claro")}
/* Claro sobre un fondo de pantalla oscuro: vidrio gris claro con las letras del oscuro. */
window.flow-lexa.tema-liquido.vidrio-claro {{ background-color: rgba(76, 78, 90, 0.50); }}
/* Lo que hereda el color (horas de Conversaciones, plegados) salía negro sobre el vidrio oscuro. */
window.flow-lexa.tema-liquido.vidrio-claro box.pagina,
window.flow-lexa.tema-liquido.vidrio-claro list.lista-llamadas,
window.flow-lexa.tema-liquido.vidrio-claro list.lista-llamadas row,
window.flow-lexa.tema-liquido.vidrio-claro expander.ajustes-avanzado {{ color: #f5f5f7; }}
window.flow-lexa.tema-liquido.vidrio-claro box.lado {{ background-color: rgba(24, 26, 34, 0.16); }}
/* Lo que va directo sobre el vidrio, sin tarjeta debajo, en blanco pleno (en gris daba 3,4:1). */
window.flow-lexa.tema-liquido label.titulo-grupo-ajustes,
window.flow-lexa.tema-liquido box.pagina > label.meta,
window.flow-lexa.tema-liquido box.pagina > .meta,
window.flow-lexa.tema-liquido .fecha-saludo,
window.flow-lexa.tema-liquido expander.ajustes-avanzado > title,
window.flow-lexa.tema-liquido expander.ajustes-avanzado > title label {{ color: #ffffff; }}
/* Las tarjetas no aclaran más el vidrio: llevan letras blancas y debajo puede haber una zona luminosa. */
{_sel("window.flow-lexa.tema-liquido.vidrio-claro", _SEL_TARJETAS)} {{
    background-color: rgba(24, 26, 34, 0.32);
    border-color: rgba(255, 255, 255, 0.24);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.28);
}}
window.flow-lexa:not(.tema-oscuro):not(.tema-liquido-claro) label.vencida, window.flow-lexa:not(.tema-oscuro):not(.tema-liquido-claro) label.prio-p1 {{ color: #ab2636; }}
/* El rojo de «vs ayer» y «vencida», más hondo sobre el vidrio claro (daba 3,7:1). */
window.flow-lexa.tema-liquido-claro .meta.delta-baja, window.flow-lexa.tema-liquido-claro label.delta-baja {{ color: #9c1f2e; }}
window.flow-lexa.tema-liquido-claro label.vencida, window.flow-lexa.tema-liquido-claro label.prio-p1 {{ color: #8f1a29; }}
window.flow-lexa.tema-oscuro.tema-liquido label.vencida, window.flow-lexa.tema-oscuro.tema-liquido label.prio-p1 {{ color: #ffb9c2; }}
/* Claro con un fondo de pantalla oscuro o desconocido: más blanco, para que se lean las letras negras. */
window.flow-lexa.tema-liquido-claro.vidrio-denso {{ background-color: rgba(246, 246, 250, 0.84); }}
/* Letras blancas sobre un fondo de pantalla con zonas claras: el vidrio tapa más. */
window.flow-lexa.tema-liquido.vidrio-firme {{ background-color: rgba(12, 12, 16, 0.76); }}
window.flow-lexa.tema-liquido.vidrio-claro.vidrio-firme {{ background-color: rgba(40, 42, 52, 0.74); }}
{_css_premium()}
{_css_letra()}
{_css_pulido2()}
{_css_detalle_grab()}
"""


def _css_letra():
    """Letra de toda la app, al estilo Apple: pocos tamaños, títulos firmes, nada en mayúscula corrida.

    Escala: título 26, número 28, bloque 15, cuerpo 14, secundario 13. Los colores salen de cada tema.
    """
    modos = (
        ("window.flow-lexa.tema-oscuro.tema-liquido", "#f5f5f7"),
        ("window.flow-lexa.tema-oscuro:not(.tema-liquido)", "#f5f5f7"),
        ("window.flow-lexa:not(.tema-oscuro):not(.sin-uso)", "#15151a"),
    )
    partes = []
    for q, tinta in modos:
        partes.append(f"""
{q} label.titulo-pagina, {q} label.titulo-grande, {q} .titulo-grande {{
    font-family: {FUENTE_TITULO};
    font-size: {px(26)}px;
    font-weight: 600;
    letter-spacing: -0.6px;
    color: {tinta};
}}
{q} label.titulo-seccion, {q} .titulo-seccion {{
    font-size: {px(15)}px;
    font-weight: 600;
    letter-spacing: -0.2px;
    color: {tinta};
}}
{q} label.numero, {q} box.tarjeta-kpi label.numero {{
    font-family: {FUENTE_TITULO};
    font-size: {px(28)}px;
    font-weight: 600;
    letter-spacing: -0.7px;
    font-feature-settings: "tnum";
    color: {tinta};
}}
{q} label.cuenta-regresiva-num {{ font-size: {px(18)}px; font-weight: 600; letter-spacing: -0.3px; }}
{q} label.etiqueta, {q} label.grupo-dia, {q} label.titulo-grupo-ajustes {{
    font-size: {px(13)}px;
    font-weight: 500;
    letter-spacing: 0;
    text-transform: none;
}}
{q} label.unidad {{ font-size: {px(14)}px; font-weight: 400; letter-spacing: 0; }}
{q} label.cuerpo, {q} .cuerpo, {q} label.cuerpo-dictado, {q} .cuerpo-dictado, {q} label.vacio, {q} .vacio {{
    font-size: {px(14)}px;
    font-weight: 400;
}}
{q} label.meta, {q} .meta {{ font-size: {px(13)}px; font-weight: 400; font-feature-settings: "tnum"; }}
{q} label.fecha-saludo, {q} .fecha-saludo {{ font-size: {px(14)}px; font-weight: 400; letter-spacing: 0; }}
{q} list.barra-lado label.nav {{ font-size: {px(14)}px; font-weight: 500; letter-spacing: -0.1px; }}

/* Páginas que entran en una pantalla: menos aire arriba y abajo, bloques parejos. */
{q} box.pagina.pagina-justa {{ padding: {px(22)}px {px(MARGEN_LATERAL)}px {px(22)}px; }}
{q} box.bloque-parejo, {q} box.tarjeta-hoy {{ padding: {px(14)}px {px(18)}px {px(10)}px; }}
{q} box.cab-bloque {{ min-height: {px(27)}px; }}
{q} box.bloque-libre {{ padding: {px(14)}px {px(18)}px {px(10)}px; }}
{q} box.bloque-libre box.fila-hist {{ padding: {px(8)}px 0; }}
{q} box.tarjeta box.fila-tarea {{ padding: {px(8)}px 0; background: transparent; }}
{q} box.tarjeta box.fila-tarea:hover {{ background: transparent; }}
{q} box.fila-bloque {{ padding: 3px 0; }}
{q} box.fila-agenda-inicio {{ padding: {px(8)}px 0; }}
{q} box.numero-lexa {{ padding: {px(12)}px {px(18)}px; min-height: 0; }}
{q} box.heroe-lexa {{ padding: {px(12)}px {px(18)}px; }}
{q} box.centro-lexa {{ padding: 0; }}
{q} button.boton-mini {{ min-height: {px(26)}px; padding: 0 {px(10)}px; font-size: {px(13)}px; font-weight: 500; }}
""")
    return "".join(partes)


def _css_pulido2():
    """Grabaciones (pulido 2): el título de la transcripción se ve como título, con foco visible."""
    return """
button.trans-titulo { padding: 4px 8px; border-radius: 10px; }
button.trans-titulo label { font-weight: 600; }
button.trans-titulo:focus-visible, menubutton.boton-icono > button:focus-visible {
    box-shadow: 0 0 0 2px currentColor;
}
expander.ajustes-avanzado > title { padding: 6px 0; }
/* Semana de Agenda sobre el fondo de pantalla: cada evento oscurece apenas lo suyo y la hora va en blanco. */
window.flow-lexa.tema-liquido box.grilla-semana box.evento-cal-celda label.hora-evento,
window.flow-lexa.tema-liquido box.grilla-semana label.etiqueta { color: #f5f5f7; }
/* Pulido 3: subtítulo de «Grabar llamada» bajo 4,5:1 (medido: 4,48 claro, 4,41 oscuro). */
label.grabar-sub, .grabar-sub { color: #6e6e73; }
window.flow-lexa.tema-oscuro label.grabar-sub, window.flow-lexa.tema-oscuro .grabar-sub { color: #b4b4ba; }
/* Etiqueta «Audio confuso»: en claro el gris sobre su pastilla queda en ~4,4:1; más oscuro. */
box.chip-meta label.fila-meta { color: #4a4a50; }
window.flow-lexa.tema-oscuro box.chip-meta label.fila-meta { color: #c8c8ce; }
"""


def _css_detalle_grab():
    """Detalle de una grabación, en orden de lectura: título grande, una línea de datos, un renglón de
    acciones y secciones con el mismo aire. Solo tamaños y espacios: los colores salen de cada tema.
    El prefijo `window.flow-lexa box.doc-notas` le gana a `{tema} entry` (que dejaba el título en 14)."""
    d = "window.flow-lexa box.doc-notas"
    return f"""
{d} entry.titulo-doc, {d} entry.titulo-doc:focus-within {{
    font-size: {px(21)}px;
    font-weight: 600;
    letter-spacing: -0.3px;
    min-height: {px(38)}px;
    padding: 0;
}}
{d} box.meta-doc {{ padding: {px(2)}px 0 0; }}
{d} box.meta-doc box.chip-meta {{ min-height: {px(22)}px; padding: {px(1)}px {px(8)}px; }}
{d} box.acciones-doc {{ padding: {px(14)}px 0 {px(4)}px; }}
{d} box.seccion-doc {{ padding: {px(22)}px 0 {px(4)}px; }}
{d} box.seccion-mis-notas {{ padding: {px(12)}px 0 0; }}
{d} box.notas-lexa-bloques {{ padding-top: {px(4)}px; }}
/* Subtítulos del resumen (Contenido, Pendientes): texto normal, no un rótulo más en mayúscula. */
{d} label.md-h2 {{
    font-family: inherit;
    font-size: {px(14)}px;
    font-weight: 600;
    letter-spacing: 0;
    text-transform: none;
    opacity: 0.9;
}}
{d} label.md-li {{ padding-top: {px(2)}px; }}
"""




# Acabado "consola premium" de los dos oscuros (con y sin transparencia): vidrio oscuro con un borde fino y parejo. Las letras salen de _css_letra(). El color de
# acento casi no aparece: es gris, blanco y un toque lavanda solo en el foco.
_PREMIUM = {
    "window.flow-lexa.tema-oscuro.tema-liquido": {
        # Borde parejo: el canto en degradado se veía a través del relleno y dejaba la tarjeta gris.
        "tarjeta": _VIDRIO["transp_oscuro"]["tarjeta"],
        "lado": _VIDRIO["transp_oscuro"]["lado"],
        "borde": _VIDRIO["transp_oscuro"]["borde"],
        "hover": "rgba(44, 43, 50, 0.44)",
    },
    "window.flow-lexa.tema-oscuro:not(.tema-liquido)": {
        "tarjeta": "#141518",
        "lado": "rgba(0, 0, 0, 0.26)",
        "borde": "rgba(255, 255, 255, 0.08)",
        "hover": "#1b1c20",
    },
}


def _css_premium():
    partes = []
    for q, v in _PREMIUM.items():
        partes.append(f"""
/* ---- premium: {q} ---- */
{_sel(q, _SEL_TARJETAS)} {{
    background-color: {v["tarjeta"]};
    background-image: none;
    border: 1px solid {v["borde"]};
    border-radius: {RADIO_TARJETA}px;
    box-shadow: none;
}}
{q} box.tarjeta.clickable:hover {{
    background-color: {v["hover"]};
}}
{q} box.lado {{
    background-color: {v["lado"]};
    border-right: 1px solid rgba(255, 255, 255, 0.06);
}}
{q} box.indicador-nav {{
    background-color: rgba(255, 255, 255, 0.07);
    background-image: none;
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.09), inset 0 1px 0 rgba(255, 255, 255, 0.06);
}}
{q} list.barra-lado label.nav {{ font-size: {px(13)}px; font-weight: 450; letter-spacing: -0.1px; }}
{q} list.barra-lado image {{ color: #a9a9b2; -gtk-icon-size: {px(15)}px; }}
{q} separator, {q} box.sep {{ background-color: rgba(255, 255, 255, 0.06); }}

/* Puntitos de estado con un halo apenas visible, como luces de equipo. */
{q} box.punto-estado {{ min-width: {px(7)}px; min-height: {px(7)}px; }}
{q} box.punto-estado.activo {{
    background-color: #f5f5f7; box-shadow: 0 0 0 3px rgba(255,255,255,0.08), 0 0 8px rgba(255,255,255,0.40);
}}
{q} box.punto-estado.ok, {q} box.punto-estado.verde {{
    background-color: #4fbf7a; box-shadow: 0 0 0 3px rgba(79,191,122,0.12), 0 0 8px rgba(79,191,122,0.45);
}}
{q} box.punto-estado.aviso, {q} box.punto-estado.amarillo {{
    background-color: #e3b341; box-shadow: 0 0 0 3px rgba(227,179,65,0.12), 0 0 8px rgba(227,179,65,0.40);
}}
{q} box.punto-estado.inactivo, {q} box.punto-estado.rojo, {q} box.punto-estado.mal {{
    background-color: #e5655b; box-shadow: 0 0 0 3px rgba(229,101,91,0.12), 0 0 8px rgba(229,101,91,0.40);
}}
{q} box.punto-estado.escuchando {{
    background-color: #CDBEFA; box-shadow: 0 0 0 3px rgba(205,190,250,0.14), 0 0 10px rgba(205,190,250,0.50);
}}
""")
    return "".join(partes)


# Colores de los controles en cada modo. La geometría es la misma en los cuatro (ver _css_fino).
_FINO = {
    "transp_oscuro": {
        "tinta": "#f5f5f7", "tinta2": "#dcdce2",
        "control": "rgba(255,255,255,0.06)", "control_hover": "rgba(255,255,255,0.12)",
        "control_activo": "rgba(255,255,255,0.17)", "filo": "rgba(255,255,255,0.10)",
        "velo": "rgba(255,255,255,0.06)", "elegido": "rgba(255,255,255,0.13)",
        # Debajo del blanco translúcido de cada botón va una base oscura: sobre un fondo de pantalla oscuro
        # no se nota, y sobre uno claro evita que el botón quede blancuzco con letras blancas.
        "control_base": "rgba(16,16,20,0.34)",
        # Botones y campos de vidrio: un aro parejo de 1 px, igual en los cuatro lados.
        "filo_control": "inset 0 0 0 1px rgba(255,255,255,0.10)",
        "filo_campo": "inset 0 0 0 1px rgba(255,255,255,0.10)",
        "campo": "rgba(16,16,20,0.34)", "campo_foco": "rgba(16,16,20,0.56)",
        "foco": "#CDBEFA", "halo": "rgba(205,190,250,0.22)",
        "principal": "#f5f5f7", "principal_hover": "#ffffff", "principal_activo": "#dcdce2",
        "principal_tinta": "#15151a",
        "menu": "rgba(34,34,40,0.98)", "menu_sombra": "0 12px 32px rgba(0,0,0,0.40)",
        "barra": "rgba(255,255,255,0.24)", "barra_hover": "rgba(255,255,255,0.40)",
        "peligro": "#ffb8b2",
        # Donde se lee texto largo (detalle de una grabación): más denso que el resto del vidrio.
        "lectura": "rgba(10,10,14,0.46)", "lista": "rgba(16,16,20,0.34)", "enlace": "#f5f5f7",
    },
    "transp_claro": {
        "tinta": "#15151a", "tinta2": "#1f2026",
        "control": "rgba(255,255,255,0.34)", "control_hover": "rgba(255,255,255,0.50)",
        "control_activo": "rgba(255,255,255,0.64)", "filo": "rgba(20,22,30,0.10)",
        "velo": "rgba(20,22,30,0.05)", "elegido": "rgba(255,255,255,0.46)",
        "campo": "rgba(255,255,255,0.34)", "campo_foco": "rgba(255,255,255,0.86)",
        "foco": "#2A2145", "halo": "rgba(42,33,69,0.16)",
        "principal": "#2A2145", "principal_hover": "#382d5a", "principal_activo": "#1e1733",
        "principal_tinta": "#ffffff",
        "menu": "rgba(250,250,252,0.98)", "menu_sombra": "0 12px 32px rgba(20,22,30,0.20)",
        "barra": "rgba(20,22,30,0.26)", "barra_hover": "rgba(20,22,30,0.42)",
        "peligro": "#9c1f2e",
        "lectura": "rgba(255,255,255,0.50)", "lista": "rgba(255,255,255,0.30)", "enlace": "#2A2145",
    },
}

# Radios concéntricos: tarjeta 16 > control 12 > pieza dentro de un control 9. Lo chico va en cápsula. Un solo alto de control.
RADIO_T, RADIO_C, RADIO_P = RADIO_TARJETA, 12, 9
RADIO_B = 999      # botones y campos de un renglón: redondos
ALTO_C = px(34)

_SEL_BOTON_LIQ = (
    "button.boton-vidrio", "button.boton-hora", "button.chip",
    "menubutton.boton-vidrio > button", "menubutton.boton-hora > button",
    "dropdown.combo-vidrio > button", "menubutton.combo-vidrio > button",
    "banner button",
)
_SEL_BOTON_SUAVE_LIQ = ("button.boton-ghost", "button.boton-icono", "menubutton.menu-mas > button")
_SEL_CAMPO_LIQ = ("entry", "search", "spinbutton", "box.caja-campo")
_SEL_FILA_LIQ = ("list.lista-ajustes row", "list.lista-llamadas row", "list.lista-buscar row",
                 "popover listview row", "button.item-menu", "menubutton.item-menu > button")


def _est(raiz, selectores, estado):
    """Selectores con un estado (:hover, .activo…) colgados de la raíz."""
    return ",\n".join(f"{raiz} {x}{estado}" for x in selectores)


def _css_grises_oscuro():
    """Los grises del tema oscuro, aclarados: sobre el vidrio un #a1a1a6 no llega a AA."""
    de, a = "window.flow-lexa.tema-oscuro", _VIDRIO["transp_oscuro"]["raiz"]
    sels = []
    for m in _REGLA.finditer(_css_oscuro()):
        c = _COLOR.search(m.group(2))
        if not c:
            continue
        r, g, b = (int(c.group(1)[i:i + 2], 16) for i in (0, 2, 4))
        if max(r, g, b) - min(r, g, b) <= 28 and 90 <= (r + g + b) / 3 <= 200:
            sels += [a + x[len(de):] for x in (" ".join(u.split()) for u in m.group(1).split(","))
                     if x.startswith(de)]
    return ",\n".join(sels) + " {\n    color: " + _FINO["transp_oscuro"]["tinta2"] + ";\n}"


_FINO["claro"] = {
    **_FINO["transp_claro"],
    "raiz": "window.flow-lexa:not(.tema-oscuro):not(.tema-liquido-claro)",
    "tinta2": "#4b4c55",
    "control": "#f3f4f6", "control_hover": "#e9eaee", "control_activo": "#dedfe5", "filo": "rgba(20,22,30,0.13)",
    "elegido": "rgba(20,22,30,0.09)", "campo": "#f3f4f6", "campo_foco": "#f8f8fa",
    "menu": "rgba(240,241,244,0.98)",
    "lectura": "#eceef1", "lista": "rgba(20,22,30,0.04)",
}
_FINO["oscuro"] = {
    **_FINO["transp_oscuro"],
    "raiz": "window.flow-lexa.tema-oscuro:not(.tema-liquido)",
    "tinta2": "#b4b4bc", "control_base": None,
    "campo": "rgba(0,0,0,0.22)", "campo_foco": "rgba(0,0,0,0.30)",
    "lectura": "rgba(255,255,255,0.045)", "lista": "rgba(0,0,0,0.22)", "enlace": "#CDBEFA",
}


def _css_fino(modo):
    """Los controles de un modo: planos, un filo de 1 px, mismos radios y mismo alto."""
    v = _FINO[modo]
    q = v.get("raiz") or _VIDRIO[modo]["raiz"]
    filo = f"inset 0 0 0 1px {v['filo']}"
    filo_control = v.get("filo_control") or filo
    filo_campo = v.get("filo_campo") or filo
    todos = _SEL_BOTON_LIQ + _SEL_BOTON_SUAVE_LIQ + ("button.boton-principal",)
    base = v.get("control_base")

    def fondo(color):
        """Relleno de un control; con base, el color va como imagen encima de la base."""
        if not base:
            return f"background: {color};"
        return f"background-color: {base};\n    background-image: linear-gradient({color}, {color});"

    combos = ("dropdown.combo-vidrio > button.combo", "dropdown.combo-vidrio > button.toggle")
    return f"""
/* ---- {modo} ---- */
/* Lo que no tiene color propio (títulos de desplegables, textos del sistema) toma la tinta del modo:
   en claro transparente sobre un fondo oscuro, el negro por defecto quedaba sobre vidrio oscuro. */
{q}, {q} expander title, {q} expander title label {{ color: {v["tinta"]}; }}
{q} label {{ text-shadow: none; }}
{_sel(q, _SEL_SECUNDARIO)},
{q} label.titulo-grupo-ajustes,
{q} .fila-ajustes-sub,
{q} label.unidad-ctrl,
{q} box.fila-ajustes image.fila-ajustes-icono,
{q} box.lado label.meta {{
    color: {v["tinta2"]};
}}
{q} list.barra-lado label.nav,
{q} list.barra-lado image,
{q} list.lista-ajustes label.cuerpo {{
    color: {v["tinta"]};
}}
{q} button.boton-peligro, {q} button.boton-peligro label {{ color: {v["peligro"]}; }}
{q} box.lado {{ border-radius: 0; }}
{_sel(q, _SEL_TARJETAS)} {{ border-radius: {RADIO_T}px; }}
{q} box.tarjeta:hover, {q} box.tarjeta-kpi:hover, {q} box.heroe-lexa:hover,
{q} box.tarjeta-hist:hover, {q} box.tarea-card:hover {{ transform: none; }}

/* Aviso de versión nueva: parte de la ventana, no una franja pegada encima. */
{q} banner > revealer > widget {{
    background-color: transparent;
    background-image: none;
    color: {v["tinta"]};
    padding: {px(6)}px {px(10)}px;
    border-bottom: 1px solid {v["filo"]};
    box-shadow: none;
}}

/* Títulos: más chicos y firmes. */
{q} label.titulo-pagina, {q} label.titulo-grande, {q} .titulo-grande {{
    font-size: {px(26)}px;
    font-weight: 500;
    letter-spacing: -0.6px;
}}
{q} box.ajustes-lado label.titulo-pagina {{ margin: 0 0 {px(12)}px {px(12) + px(6)}px; }}

/* Filas */
{q} box.fila-nav {{ padding: {px(3)}px {px(12)}px; min-height: {px(30)}px; }}
{q} list.barra-lado row {{ min-height: {px(30)}px; border-radius: {RADIO_C}px; }}
{q} list.barra-lado label.nav {{ font-size: {px(14)}px; }}
{q} box.indicador-nav {{ border: none; border-radius: {RADIO_C}px; }}
/* «Uso y gasto» es un renglón más de la barra: empieza donde los íconos y termina donde las filas. */
{q} box.uso-gasto-fila {{
    margin: 0 0 {px(4)}px;
    padding: {px(3)}px {px(12)}px;
    min-height: {px(30)}px;
    border-radius: {RADIO_C}px;
}}
{q} box.uso-gasto-fila:hover {{ background: {v["velo"]}; }}
{q} box.uso-gasto-fila label.meta {{ font-size: {px(13)}px; }}
{q} label.uso-gasto-val {{ font-size: {px(13)}px; color: {v["tinta"]}; }}
/* Categorías de Ajustes: una lista agrupada, con su propio fondo para que se lea sobre cualquier foto. */
{q} list.lista-ajustes {{ background: {v["lista"]}; border-radius: {RADIO_T}px; padding: {px(6)}px; }}
{q} list.lista-ajustes row {{ min-height: {px(30)}px; }}
{q} box.fila-ajuste-cat {{ padding: {px(3)}px {px(12)}px; min-height: {px(30)}px; }}
{q} box.tarjeta.grupo-ajustes {{ padding: {px(4)}px {px(18)}px; }}
{q} box.tarjeta.grupo-ajustes > box.fila-ajustes,
{q} box.tarjeta.grupo-ajustes > box > box.fila-ajustes {{ padding: {px(5)}px {px(2)}px; }}
{q} label.fila-ajustes-tit, {q} .fila-ajustes-tit {{ font-size: {px(14)}px; }}
{q} box.sep {{ background-color: {_VIDRIO[modo]["separador"]}; }}
/* El dibujo lleva 8 px de aire para el anillo de foco: se compensa para que la pista termine donde
   terminan los botones. */
{q} drawingarea.interruptor, {q} widget.interruptor {{ margin-right: -8px; }}
{_sel(q, _SEL_FILA_LIQ)} {{ border-radius: {RADIO_C}px; }}
{q} popover listview row, {q} button.item-menu, {q} menubutton.item-menu > button {{ border-radius: {RADIO_P}px; }}
{_est(q, _SEL_FILA_LIQ, ":hover")},
{q} list.barra-lado row:hover {{
    background: {v["velo"]};
    box-shadow: none;
}}
{_est(q, _SEL_FILA_LIQ[:4], ":selected")},
{_est(q, _SEL_FILA_LIQ[:4], ":selected:hover")} {{
    background: {v["elegido"]};
    box-shadow: none;
}}
{q} list.barra-lado row:selected:hover {{ background: transparent; box-shadow: none; }}

/* Botones */
{_sel(q, _SEL_BOTON_LIQ)},
{_sel(q, combos)} {{
    {fondo(v["control"])}
    border: none;
    border-radius: {RADIO_B}px;
    min-height: {ALTO_C - 2}px;
    padding: 2px {px(14)}px 0;
    font-size: {px(14)}px;
    font-weight: 500;
    color: {v["tinta"]};
    box-shadow: {filo_control};
    transform: none;
}}
/* El MenuButton es una caja con un botón adentro: el vidrio va solo en el botón. */
{q} menubutton.boton-vidrio, {q} menubutton.boton-hora {{
    background: none;
    box-shadow: none;
    padding: 0;
    min-height: 0;
}}
{q} button.boton-chico {{ min-height: {px(28)}px; padding: 0 {px(12)}px; font-size: {px(13)}px; }}  /* alto par: ya centra */
{q} dropdown.combo-vidrio, {q} menubutton.combo-vidrio,
{q} dropdown.combo-vidrio > button > box {{ min-height: 0; }}
{_est(q, _SEL_BOTON_LIQ, ":hover")},
{_est(q, combos, ":hover")} {{
    {fondo(v["control_hover"])}
    box-shadow: {filo_control};
    transform: none;
}}
{_est(q, _SEL_BOTON_LIQ, ":active")},
{_est(q, _SEL_BOTON_LIQ, ":checked")},
{_est(q, combos, ":active")},
{_est(q, combos, ":checked")},
{q} button.chip.activo {{
    {fondo(v["control_activo"])}
    color: {v["tinta"]};
    box-shadow: {filo_control};
}}
{_sel(q, _SEL_BOTON_SUAVE_LIQ)} {{
    background: transparent;
    border-radius: {RADIO_B}px;
    box-shadow: none;
    color: {v["tinta"]};
}}
{q} button.boton-ghost {{ min-height: {ALTO_C}px; font-size: {px(14)}px; }}
{_est(q, _SEL_BOTON_SUAVE_LIQ, ":hover")} {{ background: {v["velo"]}; }}
{_est(q, _SEL_BOTON_SUAVE_LIQ, ":active")},
{_est(q, _SEL_BOTON_SUAVE_LIQ, ":checked")} {{ background: {v["elegido"]}; }}
{q} button.boton-principal {{
    background: {v["principal"]};
    color: {v["principal_tinta"]};
    border-radius: {RADIO_B}px;
    min-height: {ALTO_C - 2}px;
    padding: 2px {px(16)}px 0;
    font-size: {px(14)}px;
    font-weight: 500;
    box-shadow: none;
}}
{q} button.boton-principal label {{ color: {v["principal_tinta"]}; }}
{q} button.boton-principal:hover {{ background: {v["principal_hover"]}; box-shadow: none; transform: none; }}
{q} button.boton-principal:active {{ background: {v["principal_activo"]}; box-shadow: none; }}
/* Dentro de una ventanita, fondo y letra van juntos: sus reglas generales pisaban uno u otro según el modo. */
{q} dialog.alert sheet button.boton-principal {{ background: {v["principal"]}; }}
{q} dialog.alert sheet button.boton-principal label {{ color: {v["principal_tinta"]}; }}
{q} dialog.alert sheet button.boton-principal:hover {{ background: {v["principal_hover"]}; }}
{q} dialog.alert sheet button.boton-principal:active {{ background: {v["principal_activo"]}; }}
{_est(q, todos, ":disabled")} {{ opacity: 0.45; }}

/* Selector de opciones: la pieza elegida calza dentro de la caja (10 − 3 ≈ 8). */
{q} box.segmento {{ border-radius: {RADIO_C + 1}px; padding: 3px; box-shadow: {filo if v.get("control_base") else "none"}; }}
{q} box.segmento button.chip {{
    background: transparent;
    border-radius: {RADIO_P}px;
    min-height: {ALTO_C - 8}px;
    min-width: 0;
    padding: 2px {px(18)}px 0;
    box-shadow: none;
    transform: none;
}}
{q} box.segmento.segmento-compacto button.chip {{ padding: 2px {px(10)}px 0; }}
{q} box.segmento button.chip:not(.activo):hover {{ background: {v["velo"]}; box-shadow: none; transform: none; }}
{q} box.segmento button.chip.activo,
{q} box.segmento button.chip.activo:hover {{
    background: {_VIDRIO[modo]["pastilla"]};
    color: {_VIDRIO[modo]["chip_activo"]};
    box-shadow: {_VIDRIO[modo]["pastilla_sombra"]};
}}

/* Campos: mismo alto y mismo radio que los botones de al lado. */
{_sel(q, _SEL_CAMPO_LIQ)} {{
    background: {v["campo"]};
    border-radius: {RADIO_C}px;
    box-shadow: {filo_campo};
    color: {v["tinta"]};
}}
{q} entry, {q} search, {q} spinbutton {{ min-height: {ALTO_C}px; font-size: {px(14)}px; padding: 0 {px(12)}px; }}
{q} entry, {q} search, {q} spinbutton {{ border-radius: {RADIO_B}px; }}
{q} entry.campo-compacto {{ padding: 0 {px(8)}px; }}
/* Mismo alto que el resto: el borde propio de estos dos sumaba 2 px. */
{q} entry.barra-campo {{ border: none; }}
{q} menubutton.menu-mas > button {{ min-width: {ALTO_C}px; min-height: {ALTO_C}px; }}
{q} entry > text > placeholder {{ color: {v["tinta2"]}; opacity: 1; }}
{_est(q, ("entry", "search", "spinbutton"), ":focus-within")},
{q} box.caja-campo:focus-within {{
    background: {v["campo_foco"]};
    box-shadow: inset 0 0 0 1px {v["foco"]}, 0 0 0 3px {v["halo"]};
}}
{q} entry.titulo-doc, {q} entry.titulo-doc:focus-within,
{q} box.caja-campo entry, {q} box.caja-campo entry:focus-within {{
    background: transparent;
    box-shadow: none;
}}

/* Bloques, casillas y teclas. */
{q} box.bloque-md, {q} box.caja-mis-notas {{
    background: {v["velo"]};
}}
{q} box.grilla-semana {{ background: transparent; }}
{q} box.col-dia-cal {{ border-left-color: {_VIDRIO[modo]["separador"]}; }}
{q} checkbutton check:not(:checked), {q} radiobutton radio:not(:checked),
{q} box.check:not(.hecho), {q} button.check-boton:not(.hecho) {{
    background: transparent;
    border: 1.5px solid {v["tinta2"]};
}}
/* La casilla acompaña al renglón (texto de 14): ni más alta que la línea ni un botón aparte. */
{q} box.check, {q} button.check-boton {{ min-width: {px(18)}px; min-height: {px(18)}px; }}
/* Marcada mide lo mismo que sin marcar (antes perdía el borde y quedaba 3 px más chica). */
{q} box.check.hecho, {q} button.check-boton.hecho, {q} button.check-boton.hecho:hover {{ border: 1.5px solid transparent; }}

/* Grabaciones: lista y detalle son un solo panel, con las esquinas de las tarjetas. */
{q} box.panel-grab {{ border-radius: {RADIO_T}px; box-shadow: {filo}; }}
{q} box.lado-llamadas {{
    background: {v["lista"]};
    background-image: none;
    border: none;
    border-right: 1px solid {v["filo"]};
    border-radius: 0;
    box-shadow: none;
    padding: {px(10)}px;
}}
{q} box.detalle-notas {{ background: {v["lectura"]}; background-image: none; }}
{q} box.doc-notas {{ padding: {px(22)}px {px(28)}px {px(28)}px; }}
/* Transcripción: nombre y hora en un renglón, texto debajo; copiar es un ícono al costado. */
{q} box.intervencion {{
    padding: {px(8)}px {px(8)}px {px(10)}px {px(10)}px;
    border-radius: {RADIO_C}px;
    margin-top: {px(4)}px;
}}
{q} box.barra-habla {{ min-width: 3px; min-height: {px(16)}px; border-radius: 2px; }}
{q} label.quien-habla, {q} .quien-habla {{ font-size: {px(13)}px; font-weight: 600; }}
{q} label.marca-habla {{
    color: {v["tinta2"]};
    font-size: {px(12)}px;
    font-weight: 400;
    font-feature-settings: "tnum";
}}
{q} box.intervencion label.cuerpo, {q} box.intervencion .cuerpo {{ color: {v["tinta"]}; }}
{q} button.copiar-habla {{
    min-width: {px(24)}px;
    min-height: {px(24)}px;
    padding: 0;
    border-radius: {RADIO_P}px;
    background: transparent;
    box-shadow: none;
    color: {v["tinta2"]};
}}
{q} button.copiar-habla image {{ color: {v["tinta2"]}; -gtk-icon-size: {px(14)}px; }}
{q} button.copiar-habla:hover {{ background: {v["velo"]}; }}
{q} button.copiar-habla:hover image {{ color: {v["tinta"]}; }}
{q} button.copiar-habla:active {{ background: {v["elegido"]}; }}
/* Enlaces: el azul del sistema no se lee sobre el vidrio. */
{q} button.link, {q} button.link > label, {q} link {{ color: {v["enlace"]}; }}
{q} button.link > label {{ text-decoration-line: underline; font-weight: 500; }}
{q} button.link:hover {{ background: {v["velo"]}; box-shadow: none; }}
{q} button.keycap, {q} label.keycap {{
    {fondo(v["control"])}
    border-radius: {RADIO_P}px;
    min-height: {px(26)}px;
    padding: 0 {px(9)}px;
    color: {v["tinta"]};
    box-shadow: {filo_control};
}}
{q} button.keycap:hover {{ {fondo(v["control_hover"])} box-shadow: {filo_control}; }}
{q} box.chip-sync {{ background: {v["velo"]}; box-shadow: none; }}

/* Desplegables «Avanzado»: alineados con el resto de la tarjeta. */
{q} expander.mas-opciones {{ margin-top: 0; min-height: {ALTO_C}px; }}
{q} expander.mas-opciones title {{ min-height: {ALTO_C}px; font-size: {px(14)}px; font-weight: 500; color: {v["tinta"]}; }}
{q} expander.mas-opciones title label {{ font-size: {px(14)}px; font-weight: 500; color: {v["tinta"]}; }}
{q} expander.mas-opciones arrow {{ color: {v["tinta2"]}; margin-right: {px(8)}px; }}

/* Lo que flota tapa texto de la app y GTK no lo desenfoca: va casi opaco. */
{q} popover > contents, {q} popover.background > contents,
{q} popover.menu > contents, {q} dropdown popover > contents,
{q} box.aviso-deshacer, {q} box.buscar-vidrio, {q} box.panel-lexa {{
    background: {v["menu"]};
    border: none;
    box-shadow: {filo}, {v["menu_sombra"]};
}}
{q} popover, {q} popover.background, {q} popover.menu, {q} dropdown popover {{
    background: transparent;
    box-shadow: none;
}}
{q} popover > contents, {q} popover.background > contents,
{q} popover.menu > contents, {q} dropdown popover > contents {{ border-radius: 14px; }}
{q} box.aviso-deshacer {{ border-radius: 14px; padding: {px(7)}px {px(16)}px; }}

/* Botones de la ventana (escritorios sin atajos para cerrar). */
{q} box.barra-ventana {{ padding: {px(7)}px {px(9)}px {px(2)}px; }}
{q} windowcontrols {{ border-spacing: {px(8)}px; }}
{q} windowcontrols button {{
    min-width: {px(42)}px;
    min-height: {px(32)}px;
    padding: 0;
    margin: 0;
    border-radius: 9px;
    background: alpha(currentColor, 0.14);
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.22);
    color: {v["tinta"]};
}}
{q} windowcontrols button image {{ background: none; box-shadow: none; padding: 0; -gtk-icon-size: {px(18)}px; }}
{q} windowcontrols button:hover {{ background: alpha(currentColor, 0.26); color: {v["tinta"]}; }}
{q} windowcontrols button:active {{ background: alpha(currentColor, 0.34); }}
{q} windowcontrols button.close {{ background: #c62f37; color: #ffffff; box-shadow: none; }}
{q} windowcontrols button.close:hover {{ background: #e0424b; color: #ffffff; }}
{q} windowcontrols button.close:active {{ background: #a9252d; color: #ffffff; }}

/* Escuchar la grabación: reproductor fijo abajo del detalle y buscador fijo arriba. */
{q} box.dock-escuchar {{
    background: {v["lectura"]};
    background-image: none;
    border-top: 1px solid {v["filo"]};
    padding: {px(8)}px {px(16)}px {px(8)}px {px(12)}px;
}}
{q} box.busca-trans {{
    background: {v["lectura"]};
    background-image: none;
    border-bottom: 1px solid {v["filo"]};
    padding: {px(8)}px {px(10)}px {px(8)}px {px(14)}px;
}}
{q} box.busca-trans image.busca-lupa {{ color: {v["tinta2"]}; margin-right: {px(2)}px; }}
{q} label.busca-cuenta {{
    color: {v["tinta2"]};
    font-size: {px(12)}px;
    font-feature-settings: "tnum";
    margin: 0 {px(4)}px;
}}
{q} button.esc-play {{
    min-width: {px(36)}px;
    min-height: {px(36)}px;
    padding: 0;
    border-radius: 999px;
    background: {v["principal"]};
    background-image: none;
    box-shadow: none;
    color: {v["principal_tinta"]};
}}
{q} button.esc-play image {{ color: {v["principal_tinta"]}; -gtk-icon-size: {px(15)}px; }}
{q} button.esc-play:hover {{ background: {v["principal_hover"]}; }}
{q} button.esc-play:active {{ background: {v["principal_activo"]}; }}
{q} button.esc-salto, {q} button.esc-vel {{
    min-height: {px(30)}px;
    padding: 0 {px(8)}px;
    border-radius: {RADIO_P}px;
    background: transparent;
    background-image: none;
    box-shadow: none;
    color: {v["tinta"]};
    font-size: {px(13)}px;
    font-weight: 500;
    font-feature-settings: "tnum";
}}
{q} button.esc-salto > label, {q} button.esc-vel > label {{ color: {v["tinta"]}; }}
{q} button.esc-salto:hover, {q} button.esc-vel:hover {{ background: {v["velo"]}; }}
{q} button.esc-salto:active, {q} button.esc-vel:active {{ background: {v["elegido"]}; }}
{q} label.esc-tiempo {{
    color: {v["tinta2"]};
    font-size: {px(12)}px;
    font-feature-settings: "tnum";
}}
{q} .esc-msj {{ color: {v["tinta2"]}; font-size: {px(13)}px; }}
{q} image.esc-msj-icono {{ color: {v["tinta2"]}; }}
{q} scale.esc-barra {{ padding: {px(9)}px {px(8)}px; min-height: {px(12)}px; background: none; }}
{q} scale.esc-barra > trough {{
    min-height: 4px;
    border-radius: 999px;
    background: alpha({v["tinta"]}, 0.18);
    border: none;
    box-shadow: none;
    outline: none;
}}
{q} scale.esc-barra > trough > highlight {{
    min-height: 4px;
    border-radius: 999px;
    background: {v["principal"]};
    border: none;
    box-shadow: none;
}}
{q} scale.esc-barra > trough > slider {{
    min-width: {px(12)}px;
    min-height: {px(12)}px;
    margin: -{px(4)}px;
    border-radius: 999px;
    background: {v["principal"]};
    border: none;
    box-shadow: none;
    outline: none;
}}
{q} scale.esc-barra:hover > trough > slider, {q} scale.esc-barra > trough > slider:active {{
    min-width: {px(14)}px;
    min-height: {px(14)}px;
    margin: -{px(5)}px;
}}
{q} scale.esc-barra:focus-visible > trough {{ outline: 2px solid {v["foco"]}; outline-offset: 4px; }}
/* La hora de cada tramo, cuando hay audio, lleva a ese momento. */
{q} button.marca-habla {{
    min-height: 0;
    min-width: 0;
    padding: 0 {px(5)}px;
    margin: 0 -{px(5)}px;
    border-radius: 6px;
    background: transparent;
    background-image: none;
    box-shadow: none;
    font-size: {px(12)}px;
    font-weight: 500;
    font-feature-settings: "tnum";
}}
{q} button.marca-habla > label {{ color: {v["enlace"]}; }}
{q} button.marca-habla:hover {{ background: {v["velo"]}; }}
{q} button.marca-habla:hover > label {{ text-decoration-line: underline; }}
{q} button.marca-habla:active {{ background: {v["elegido"]}; }}
/* Semana: columnas angostas, letra un punto menor y botones que no agrandan la celda. */
{q} box.evento-cal-celda label.cuerpo, {q} box.evento-cal-celda .cuerpo {{ font-size: {px(13)}px; }}
{q} box.evento-cal-celda box.acc-evento button {{ min-height: {px(20)}px; min-width: {px(20)}px; padding: 0 {px(1)}px; }}
/* El nombre de quien habla es un botón: se toca para cambiarlo o unirlo con otra voz. */
{q} button.nombre-voz {{
    min-height: {px(24)}px;      /* alcanza para acertarle; el margen negativo lo compensa y el texto no se mueve */
    min-width: 0;
    padding: 0 {px(6)}px;
    margin: -{px(2)}px -{px(6)}px;
    border-radius: 6px;
    background: transparent;
    background-image: none;
    box-shadow: none;
}}
{q} button.nombre-voz > label {{ font-size: {px(13)}px; font-weight: 600; }}
{q} button.nombre-voz:hover {{ background: {v["velo"]}; }}
{q} button.nombre-voz:hover > label {{ text-decoration-line: underline; }}
{q} button.nombre-voz:active {{ background: {v["elegido"]}; }}
{q} button.nombre-voz:focus-visible {{ outline: 2px solid {v["foco"]}; outline-offset: 1px; }}
{q} popover.voz-pop > contents {{ padding: {px(12)}px; }}
{q} popover.voz-pop entry.campo.error {{ box-shadow: inset 0 0 0 1.5px {v["peligro"]}; }}
{q} button.voz-unir {{ padding: {px(6)}px {px(8)}px; min-height: {px(30)}px; }}
{q} box.punto-voz {{ min-width: {px(8)}px; min-height: {px(8)}px; border-radius: 99px; }}
{q} box.parte-habla {{ border-radius: {RADIO_P}px; padding: {px(1)}px {px(6)}px {px(2)}px; margin: 0 -{px(6)}px; }}
/* Lo que se está diciendo: el tramo se tiñe y la intervención lleva un filo. */
{q} box.parte-habla.sonando {{ background: alpha({v["tinta"]}, 0.09); }}
{q} box.intervencion.sonando {{ box-shadow: inset 0 0 0 1.5px alpha({v["foco"]}, 0.75); }}
{q} box.intervencion.busca-fila {{ box-shadow: 0 0 0 2px #ffc14a; }}
/* Preguntas a la grabación: cada respuesta es una ficha plana con el filo de los controles; la cita va
   adentro como una intervención de la transcripción. */
{q} box.preg-tarjeta {{
    {fondo(v["velo"])}
    border-radius: {RADIO_T}px;
    box-shadow: {filo};
    padding: {px(14)}px {px(14)}px {px(14)}px {px(16)}px;
}}
{q} .preg-q {{ color: {v["tinta"]}; font-size: {px(15)}px; font-weight: 600; }}
{q} .preg-sin {{ color: {v["tinta2"]}; font-size: {px(15)}px; font-weight: 450; }}
{q} .preg-nota {{ color: {v["tinta"] if modo.startswith("transp") else v["tinta2"]}; font-size: {px(12)}px; font-weight: 400; }}
{q} box.preg-error {{ padding: {px(2)}px 0; }}
{q} box.preg-error image, {q} .preg-error-txt {{ color: {v["peligro"]}; }}
{q} .preg-error-txt {{ font-size: {px(13)}px; font-weight: 500; }}
{q} box.intervencion.preg-cita {{ margin-top: 0; background: alpha({v["tinta"]}, 0.03); }}
/* Dentro de una ficha los botones son más bajos que los de la página. */
{q} button.boton-vidrio.preg-ir {{
    min-height: {px(26)}px;
    padding: 0 {px(10)}px;
    border-radius: {RADIO_P}px;
    font-size: {px(13)}px;
    font-weight: 500;
}}
{q} button.boton-ghost.preg-todas {{
    min-height: {px(24)}px;
    padding: 0 {px(8)}px;
    border-radius: {RADIO_P}px;
    font-size: {px(13)}px;
}}
{q} button.boton-ghost.preg-todas > label {{ color: {v["tinta2"]}; }}

{q} scrollbar, {q} scrollbar trough {{ background: transparent; border: none; box-shadow: none; }}
{q} scrollbar slider {{ background: {v["barra"]}; border-radius: 999px; box-shadow: none; }}
/* Fina siempre: al pasar el mouse no engorda ni saca un carril de fondo. */
{q} scrollbar, {q} scrollbar.hovering, {q} scrollbar.dragging, {q} scrollbar.overlay-indicator {{ padding: 0; min-width: 0; min-height: 0; }}
{q} scrollbar trough, {q} scrollbar.hovering trough, {q} scrollbar.dragging trough {{ margin: 0; padding: 0; min-width: 0; min-height: 0; outline: none; }}
{q} scrollbar.vertical slider, {q} scrollbar.vertical.hovering slider, {q} scrollbar.vertical.dragging slider {{
    min-width: 4px; min-height: 36px; margin: 3px 3px; border: none;
}}
{q} scrollbar.horizontal slider, {q} scrollbar.horizontal.hovering slider, {q} scrollbar.horizontal.dragging slider {{
    min-height: 4px; min-width: 36px; margin: 3px 3px; border: none;
}}
{q} scrollbar slider:hover {{ background: {v["barra_hover"]}; }}

/* El foco del teclado se sigue viendo, sin pelear con el filo. */
{q} button:focus-visible, {q} dropdown:focus-visible, {q} row:focus-visible,
{q} flowboxchild:focus-visible {{
    outline: 2px solid {v["foco"]};
    outline-offset: 1px;
    box-shadow: none;
}}
{q} box.segmento button.chip:focus-visible, {q} list row:focus-visible {{ outline-offset: -2px; }}
/* La sección abierta ya se ve por su pastilla: el foco le suma un filo fino, no un recuadro. */
{q} list.barra-lado row:selected:focus-visible {{ outline: 1px solid alpha({v["foco"]}, 0.45); outline-offset: -1px; }}
/* Frases de «Probá decirle»: pastillas del mismo vidrio que los demás controles. */
{q} button.boton-ghost.ejemplo {{ background: {v["velo"]}; box-shadow: {filo_control}; }}
/* Proveedor elegido al conectar: se tiene que notar de un vistazo cuál es. */
{q} button.opcion-ia {{ min-height: {px(40)}px; }}
{q} button.opcion-ia.elegida, {q} button.opcion-ia.elegida:hover {{
    {fondo(v["control_activo"])}
    box-shadow: inset 0 0 0 2px {v["foco"]};
}}
{q} button.boton-ghost.ejemplo:hover {{ background: {v["elegido"]}; }}
/* Lo chico va en cápsula y con cuerpo: «Ver agenda» se lee como botón, no como texto suelto. */
{q} button.boton-mini, {q} button.boton-chico {{ border-radius: 999px; padding: 0 {px(12)}px; }}
{q} button.boton-ghost.boton-mini {{ background: {v["velo"]}; }}
{q} button.boton-ghost.boton-mini:hover {{ background: {v["elegido"]}; }}
{q} box.segmento {{ border-radius: 999px; }}
{q} box.segmento button.chip {{ border-radius: 999px; }}
{q} windowcontrols button {{ border-radius: 999px; min-width: {px(32)}px; }}
/* Inicio: lo que casi nunca se usa aparece al pasar el mouse o al llegar con el teclado. */
{q} box.con-al-pasar button.al-pasar {{ opacity: 0; }}
{q} box.con-al-pasar:hover button.al-pasar, {q} box.con-al-pasar:focus-within button.al-pasar {{ opacity: 1; }}
{q} box.con-al-pasar .cede-al-pasar {{ transition: opacity 120ms ease-out; }}
{q} box.con-al-pasar:hover .cede-al-pasar, {q} box.con-al-pasar:focus-within .cede-al-pasar {{ opacity: 0; }}
{q} box.salud-inicio {{ min-height: {px(28)}px; padding: 0 {px(4)}px; }}
{q} box.salud-inicio label.meta {{ color: {v["tinta"]}; }}
{q} box.punto-estado.aviso {{ background-color: #e3b341; }}
{q} box.urgente-inicio {{
    padding: {px(6)}px {px(6)}px {px(6)}px {px(12)}px;
    border-radius: {RADIO_C}px;
    background: {v["velo"]};
}}
{q} entry.tarea-rapida {{ min-height: {px(30)}px; font-size: {px(13)}px; border-radius: 999px; }}
{q} box.primeros-pasos box.check {{ min-width: {px(18)}px; min-height: {px(18)}px; border-radius: 999px; }}
/* Grabar conversación: el mismo relleno y filo que los demás botones del modo (antes era un gris
   propio encima del gris de la tarjeta). */
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada,
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada:focus {{
    {fondo(v["control"])}
    box-shadow: {filo};
    border-radius: {RADIO_C + 2}px;
}}
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada:hover {{ {fondo(v["control_hover"])} }}
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada:active {{ {fondo(v["control_activo"])} }}
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.activa,
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.activa:focus {{ box-shadow: inset 0 0 0 2px #e5352b; }}
/* Grabar conversación sin bloque gris: el texto va suelto sobre la tarjeta y la acción es una cápsula
   igual al botón principal de la app. Toda la fila sigue siendo el botón. */
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.accion-pastilla,
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.accion-pastilla:focus,
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.accion-pastilla:hover,
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-grab.accion-llamada.accion-pastilla:active {{
    background: transparent;
    background-image: none;
    box-shadow: none;
    padding: {px(6)}px {px(6)}px {px(6)}px {px(4)}px;
}}
{q} box.pagina-grab{".pagina-grab" * 6} button.accion-pastilla:focus-visible {{
    outline: 2px solid {v["foco"]};
    outline-offset: 2px;
}}
{q} button.accion-pastilla box.pastilla-grabar {{
    background: {v["principal"]};
    border-radius: 999px;
    min-height: {px(36)}px;
    padding: 0 {px(18)}px 0 {px(14)}px;
    transition: background 140ms ease;
}}
{q} button.accion-pastilla:hover box.pastilla-grabar {{ background: {v["principal_hover"]}; }}
{q} button.accion-pastilla:active box.pastilla-grabar {{ background: {v["principal_activo"]}; }}
{q} button.accion-pastilla label.pastilla-grabar-txt {{
    color: {v["principal_tinta"]};
    font-size: {px(14)}px;
    font-weight: 600;
}}
{q} button.accion-pastilla box.pastilla-grabar box.punto-rojo {{ min-width: {px(10)}px; min-height: {px(10)}px; }}
/* Lo principal de Conversaciones, igual que en el resto de la app (gana a _css_grab_simple). */
{q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal, {q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal:focus, {q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal:disabled,
{q} box.pagina-grab{".pagina-grab" * 6} box.pie-grab button.copiar-resumen, {q} box.pagina-grab{".pagina-grab" * 6} box.pie-grab button.copiar-resumen:focus {{
    background: {v["principal"]};
    box-shadow: none;
}}
{q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal:hover, {q} box.pagina-grab{".pagina-grab" * 6} box.pie-grab button.copiar-resumen:hover {{ background: {v["principal_hover"]}; }}
{q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal:active {{ background: {v["principal_activo"]}; }}
{q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal label, {q} box.pagina-grab{".pagina-grab" * 6} button.boton-principal image,
{q} box.pagina-grab{".pagina-grab" * 6} box.pie-grab button.copiar-resumen label, {q} box.pagina-grab{".pagina-grab" * 6} box.pie-grab button.copiar-resumen image {{
    color: {v["principal_tinta"]};
}}
"""


TINTA_LIQUIDA = "#141418"
TINTA_LIQUIDA_2 = "#1f2026"


def _css_tinta_liquida(texto):
    """Colores de texto del transparente claro: los del tema claro, con los grises medios pasados a tinta.

    Sobre vidrio casi transparente un gris #5f6168 no llega a AA. Se recorre el CSS ya armado y
    se repite cada regla de color bajo window.flow-lexa.tema-liquido-claro, en el mismo orden (así la
    cascada queda igual que en claro); solo cambian los grises. Lo que el transparente ya define, se respeta.
    """
    liq = _VIDRIO["transp_claro"]["raiz"]
    reglas = [(m.group(1), _COLOR.search(m.group(2))) for m in _REGLA.finditer(texto)]
    propias = {" ".join(u.split()) for sel, c in reglas if c and "tema-liquido" in sel
               for u in sel.split(",")}
    out = []
    for sel, c in reglas:
        if not c or "tema-oscuro" in sel or "tema-liquido" in sel or "@" in sel:
            continue
        r, g, b = (int(c.group(1)[i:i + 2], 16) for i in (0, 2, 4))
        gris = max(r, g, b) - min(r, g, b) <= 28 and 45 <= (r + g + b) / 3 <= 175
        sels = []
        for uno in sel.split(","):
            uno = " ".join(uno.split())
            if not uno or "flow-pildora" in uno:
                continue
            if uno.startswith("window.flow-lexa"):
                uno = liq + uno[len("window.flow-lexa"):]
            else:
                uno = f"{liq} {uno}"
            if uno not in propias:
                sels.append(uno)
        if sels:
            color = TINTA_LIQUIDA_2 if gris else "#" + c.group(1)
            out.append(",\n".join(sels) + " {\n    color: " + color + ";\n}")
    return "\n/* Transparente claro: tinta (generado) */\n" + "\n".join(out) + "\n"


def _css_pildora(p=px):
    return f"""
window.flow-pildora, window.flow-pildora * {{
    font-family: {FUENTE};
    letter-spacing: -0.15px;
    font-weight: 450;
}}
window.flow-pildora {{
    background-color: transparent;
    background-image: none;
    box-shadow: none;
}}
box.pildora {{
    background-color: rgba(244, 245, 248, 0.72);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.70) 0%,
                                      rgba(255,255,255,0.25) 100%);
    border: 1px solid rgba(255, 255, 255, 0.90);
    border-radius: 999px;
    padding: {p(12)}px {p(14)}px {p(12)}px {p(22)}px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.90),
                0 0 0 1px rgba(16,18,27,0.08),
                0 16px 40px rgba(0,0,0,0.34);
    transition: opacity 220ms ease;
}}
@keyframes pulso-rojo {{
    0% {{ opacity: 1.0; }}
    100% {{ opacity: 1.0; }}
    50% {{ opacity: 0.42; }}
}}
box.punto-rojo {{
    min-width: {p(10)}px; min-height: {p(10)}px;
    background-color: #e5352b;
    border-radius: 999px;
    animation: pulso-rojo 1400ms ease-in-out infinite;
}}
window.flow-pildora.reducir-movimiento box.punto-rojo {{
    animation: none;
    opacity: 1;
}}
window.flow-pildora.reducir-movimiento box.pildora {{
    transition: none;
}}
label.titulo-pildora {{ color: #1d1d1f; font-size: {p(14)}px; font-weight: 400; }}
label.aviso-pildora {{ color: #4a4d55; font-size: {p(12)}px; }}
button.boton-detener {{
    background: #1d1d1f;
    background-image: none;
    color: #FFFFFF;
    border: none;
    border-radius: 999px;
    min-height: {max(36, p(40))}px;
    min-width: 36px;
    padding: 0 {p(18)}px;
    box-shadow: none;
    outline: none;
    font-weight: 400;
    font-size: {p(13.5)}px;
}}
button.boton-detener:hover, button.boton-detener:focus {{
    background: #2c2c2e;
}}
button.boton-detener:active {{
    background: #000000;
}}
button.boton-detener:focus-visible {{
    box-shadow: 0 0 0 2px #ffffff, 0 0 0 4px #1d1d1f;
}}
button.boton-esconder {{
    background: rgba(255, 255, 255, 0.78);
    background-image: none;
    color: #1d1d1f;
    border: none;
    border-radius: 999px;
    min-width: {max(36, p(32))}px;
    min-height: {max(36, p(32))}px;
    padding: 0 {p(10)}px;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.14);
    outline: none;
    font-weight: 400;
    font-size: {p(16)}px;
}}
button.boton-esconder:hover, button.boton-esconder:focus {{
    background: #ffffff;
    box-shadow: 0 0 0 1px rgba(16, 18, 27, 0.22);
}}
button.boton-esconder:active {{
    background: rgba(236, 238, 242, 0.96);
}}
button.boton-esconder:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f;
}}
window.flow-pildora.tema-oscuro box.pildora {{
    background-color: rgba(36, 36, 40, 0.78);
    background-image: linear-gradient(180deg, rgba(58,58,62,0.75) 0%,
                                      rgba(28,28,30,0.55) 100%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.12),
                0 0 0 1px rgba(0,0,0,0.35),
                0 16px 40px rgba(0,0,0,0.45);
}}
window.flow-pildora.tema-oscuro label.titulo-pildora {{
    color: #f5f5f7;
}}
window.flow-pildora.tema-oscuro label.aviso-pildora {{
    color: #a1a1a6;
}}
window.flow-pildora.tema-oscuro button.boton-detener {{
    background: #f5f5f7;
    color: #1d1d1f;
}}
window.flow-pildora.tema-oscuro button.boton-detener:hover,
window.flow-pildora.tema-oscuro button.boton-detener:focus {{
    background: #ffffff;
}}
window.flow-pildora.tema-oscuro button.boton-detener:active {{
    background: #d1d1d6;
}}
window.flow-pildora.tema-oscuro button.boton-detener:focus-visible {{
    box-shadow: 0 0 0 2px #1d1d1f, 0 0 0 4px #f5f5f7;
}}
window.flow-pildora.tema-oscuro button.boton-esconder {{
    background: rgba(58, 58, 62, 0.85);
    color: #f5f5f7;
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.14);
}}
window.flow-pildora.tema-oscuro button.boton-esconder:hover,
window.flow-pildora.tema-oscuro button.boton-esconder:focus {{
    background: rgba(72, 72, 76, 0.95);
}}
window.flow-pildora.tema-oscuro button.boton-esconder:focus-visible {{
    box-shadow: 0 0 0 2px #f5f5f7;
}}
window.flow-pildora.tema-liquido box.pildora {{
    background-color: rgba(14, 14, 18, 0.62);
    background-image: linear-gradient(180deg, rgba(255,255,255,0.08) 0%, rgba(255,255,255,0) 60%);
    border: 1px solid rgba(255, 255, 255, 0.14);
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.16), 0 16px 40px rgba(0,0,0,0.40);
}}
window.flow-pildora.tema-liquido label.aviso-pildora {{
    color: #d6d7de;
}}
window.flow-pildora.tema-liquido button.boton-esconder {{
    background: rgba(255, 255, 255, 0.10);
    box-shadow: inset 0 0 0 1px rgba(255,255,255,0.14);
}}
window.flow-pildora.tema-liquido button.boton-esconder:hover,
window.flow-pildora.tema-liquido button.boton-esconder:focus {{
    background: rgba(255, 255, 255, 0.18);
}}
window.flow-pildora.tema-liquido-claro box.pildora {{
    background-color: rgba(255, 255, 255, 0.52);
    background-image: linear-gradient(135deg, rgba(255,255,255,0.55) 0%,
                                      rgba(255,255,255,0.05) 55%,
                                      rgba(255,255,255,0.20) 100%);
    border: 1px solid rgba(255, 255, 255, 0.90);
    box-shadow: inset 1px 1px 0 rgba(255,255,255,1),
                inset -1px -1px 0 rgba(255,255,255,0.45),
                0 0 0 1px rgba(16,18,27,0.06),
                0 16px 40px rgba(0,0,0,0.28);
}}
window.flow-pildora.tema-liquido-claro label.titulo-pildora {{
    color: #141418;
}}
window.flow-pildora.tema-liquido-claro label.aviso-pildora {{
    color: #25262c;
}}
window.flow-pildora.tema-liquido-claro button.boton-detener {{
    background: rgba(42, 33, 69, 0.80);
    background-image: linear-gradient(170deg, rgba(255,255,255,0.34) 0%, rgba(255,255,255,0) 55%);
    color: #ffffff;
    box-shadow: inset 0 0 0 1px rgba(255,255,255,0.40), inset 1px 1px 0 rgba(255,255,255,0.70),
                0 4px 12px rgba(42,33,69,0.28);
}}
window.flow-pildora.tema-liquido-claro button.boton-detener:hover,
window.flow-pildora.tema-liquido-claro button.boton-detener:focus {{
    background-color: rgba(42, 33, 69, 0.90);
}}
window.flow-pildora.tema-liquido-claro button.boton-detener:focus-visible {{
    box-shadow: 0 0 0 2px #ffffff, 0 0 0 4px #2A2145;
}}
window.flow-pildora.tema-liquido-claro button.boton-esconder {{
    background: rgba(255, 255, 255, 0.34);
    background-image: linear-gradient(170deg, rgba(255,255,255,0.60) 0%, rgba(255,255,255,0.08) 100%);
    color: #141418;
    box-shadow: inset 0 0 0 1px rgba(255,255,255,0.85), inset 1px 1px 0 rgba(255,255,255,1),
                0 2px 8px rgba(20,24,40,0.12);
}}
window.flow-pildora.tema-liquido-claro button.boton-esconder:hover,
window.flow-pildora.tema-liquido-claro button.boton-esconder:focus {{
    background-color: rgba(255, 255, 255, 0.55);
}}
window.flow-pildora.tema-liquido-claro button.boton-esconder:focus-visible {{
    box-shadow: 0 0 0 2px #2A2145;
}}
/* Píldora de grabar y su panel: negra y plana en todos los temas, se lee sobre cualquier fondo. */
window.flow-pildora box.grab-chica, window.flow-pildora box.panel-grab {{
    background: #111113;
    border: 1px solid rgba(255, 255, 255, 0.12);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.28);
}}
window.flow-pildora box.grab-chica {{ border-radius: 999px; padding: 0 1px 0 {p(12)}px; }}
window.flow-pildora box.panel-grab {{ border-radius: {p(16)}px; padding: {p(14)}px; }}
box.grab-chica box.punto-rojo {{ min-width: 8px; min-height: 8px; background-color: #ff453a; }}
window.flow-pildora label.tiempo-grab {{
    color: #f5f5f7; font-size: {p(12)}px; font-weight: 500; font-feature-settings: "tnum";
}}
window.flow-pildora label.aviso-grab {{ color: #b4b4ba; font-size: {p(12)}px; }}
box.ondas-grab > box {{ background: #f5f5f7; border-radius: 2px; }}
window.flow-pildora button.parar-grab {{
    background: none; border: none; box-shadow: none; outline: none;
    min-width: 36px; min-height: 36px; padding: 0; border-radius: 999px;
}}
window.flow-pildora button.cancelar-grab {{
    background: none; border: none; box-shadow: none; outline: none; color: #b4b4ba;
    min-width: 36px; min-height: 36px; padding: 0; margin-left: -{p(8)}px; border-radius: 999px;
}}
window.flow-pildora button.cancelar-grab:hover {{ color: #ffffff; background: rgba(255, 255, 255, 0.14); }}
window.flow-pildora button.cancelar-grab:focus-visible {{ box-shadow: inset 0 0 0 2px #ffffff; }}
.circulo-parar {{ background: #f5f5f7; border-radius: 999px; min-width: 26px; min-height: 26px; }}
box.cuadrado-parar {{ background: #111113; border-radius: 2px; min-width: 9px; min-height: 9px; }}
button.parar-grab:hover .circulo-parar {{ background: #ff453a; }}
button.parar-grab:hover box.cuadrado-parar {{ background: #ffffff; }}
button.parar-grab:active .circulo-parar {{ background: #d93329; }}
button.parar-grab:focus-visible .circulo-parar {{ box-shadow: 0 0 0 2px #111113, 0 0 0 4px #f5f5f7; }}
window.flow-pildora label.texto-grab, window.flow-pildora label.resp-grab {{
    color: #f5f5f7; font-size: {p(13)}px;
}}
window.flow-pildora label.nota-grab {{ color: #a1a1a6; font-size: {p(11)}px; }}
window.flow-pildora entry.preg-grab {{
    background: rgba(255, 255, 255, 0.08); color: #f5f5f7; caret-color: #f5f5f7;
    border: none; box-shadow: none; outline: none; border-radius: {p(10)}px;
    min-height: 36px; padding: 0 {p(10)}px; font-size: {p(13)}px;
}}
window.flow-pildora entry.preg-grab:focus-within {{ box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.45); }}
window.flow-pildora entry.preg-grab placeholder {{ color: #a1a1a6; }}
window.flow-pildora button.accion-grab {{
    background: rgba(255, 255, 255, 0.08); color: #f5f5f7;
    border: none; box-shadow: none; outline: none; border-radius: 999px;
    min-height: 32px; padding: 0 {p(10)}px; font-size: {p(12)}px; font-weight: 400;
}}
window.flow-pildora button.accion-grab:hover {{ background: rgba(255, 255, 255, 0.16); }}
window.flow-pildora button.accion-grab:focus-visible {{ box-shadow: 0 0 0 2px #f5f5f7; }}
window.flow-pildora button.accion-grab:disabled {{ opacity: 0.45; }}
"""



def _css_bloques_resumen(g):
    """Cada cosa del resumen en su bloque, en gris: el color queda solo para quién habla en lo que se dijo."""
    return f"""
{g} box.bloque-md.bloque-resumen, {g} box.doc-notas box.lista-tareas-grab.bloque-resumen {{
    padding: {px(16)}px {px(18)}px {px(18)}px;
    border-radius: {px(14)}px;
    background: alpha(currentColor, 0.055);
}}
{g} box.doc-notas box.lista-tareas-grab.bloque-resumen {{ padding-bottom: {px(8)}px; }}
{g} box.bloque-resumen label.md-h2, {g} box.bloque-resumen label.titulo-seccion {{
    font-size: {px(15)}px;
    font-weight: 700;
    opacity: 1;
    margin-bottom: {px(8)}px;
}}
{g} box.bloque-resumen label.md-li {{ padding: 0; }}
{g} label.md-punto {{ font-size: {px(16)}px; font-weight: 700; opacity: 0.55; }}
{g} box.lista-tareas-grab.bloque-resumen box.fila-tarea-grab:last-child {{ border-bottom: none; }}
"""


def _css_grab_simple():
    """Grabaciones, versión simple (estilo Apple): todo plano, sin degradés, sin relieve ni sombras.
    Los grises salen del color del texto (alpha(currentColor, …)), así sirve igual en claro, oscuro y
    transparente. El botón Grabar es negro en todos los temas. La clase va repetida a propósito: le
    gana a las reglas de cada tema (window.flow-lexa.tema-oscuro.tema-liquido button.boton-vidrio…)."""
    g = "window.flow-lexa box.pagina-grab" + ".pagina-grab" * 5
    o = "window.flow-lexa.tema-oscuro box.pagina-grab" + ".pagina-grab" * 5
    btn = ("button.boton-vidrio", "menubutton.boton-vidrio > button", "button.chip",
           "button.boton-recordar", "menubutton.boton-recordar > button")
    sel = lambda xs, est="": ",\n".join(f"{g} {x}{est}" for x in xs)
    return f"""
/* ---- Grabaciones simple ---- */
{sel(btn)} {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.14);
    border-radius: {RADIO_BOTON}px;
    min-height: {px(32)}px;
    padding: 0 {px(12)}px;
    transform: none;
    font-weight: 500;
    font-size: {px(13)}px;
}}
{sel(btn, ":hover")}, {sel(btn, ":focus")} {{
    background: alpha(currentColor, 0.06);
    background-image: none;
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.16);
    transform: none;
}}
{sel(btn, ":active")} {{ background: alpha(currentColor, 0.10); transform: none; }}
{sel(btn, ":focus-visible")} {{ box-shadow: inset 0 0 0 2px alpha(currentColor, 0.55); }}
{g} menubutton.boton-icono > button:not(:hover):not(:checked) {{ background: transparent; }}
{g} button.boton-ghost, {g} button.boton-icono, {g} menubutton.boton-icono > button {{
    background-image: none;
    box-shadow: none;
    transform: none;
}}
/* Grabar (y las acciones principales de la página): negro, plano, letra blanca. */
{g} button.boton-principal,
{g} button.boton-principal:hover,
{g} button.boton-principal:focus,
{g} button.boton-principal:active,
{g} button.boton-principal:disabled {{
    background: #1d1d1f;
    background-image: none;
    color: #ffffff;
    border: none;
    box-shadow: none;
    transform: none;
    min-height: {px(32)}px;
    padding: 0 {px(14)}px;
    font-weight: 500;
    font-size: {px(13)}px;
}}
{g} button.boton-principal label {{ color: #ffffff; }}
{g} button.boton-principal:hover {{ background: #2c2c2e; }}
{g} button.boton-principal:active {{ background: #000000; }}
{g} button.boton-principal:focus-visible {{ box-shadow: 0 0 0 2px alpha(#8e8e93, 0.8); }}
{o} button.boton-principal, {o} button.boton-principal:focus {{
    background: #000000;
    box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.16);
}}
{o} button.boton-principal:hover {{ background: #1c1c1e; }}
{g} button.boton-principal.boton-grande {{ min-height: {px(34)}px; padding: 0 {px(16)}px; }}

/* Arriba: una fila simple, no una tarjeta. */
{g} box.tarjeta-grabar {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    padding: 0 0 {px(4)}px;
    min-height: 0;
}}
{g} label.grabar-tit {{ font-size: {px(15)}px; font-weight: 600; }}
{g} label.grabar-sub {{ font-size: {px(13)}px; opacity: 0.75; }}
/* El botón de la página: Grabar reunión o Grabar una nota de voz. */
{g} button.accion-grab, {g} button.accion-grab:hover, {g} button.accion-grab:focus {{
    background: transparent;
    background-image: none;
    border: none;
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.16);
    border-radius: {px(14)}px;
    padding: {px(12)}px {px(16)}px;
    min-height: {px(44)}px;
    transform: none;
    font-weight: 400;
}}
{g} button.accion-grab:hover {{ background: alpha(currentColor, 0.05); }}
{g} button.accion-grab:active {{ background: alpha(currentColor, 0.09); }}
{g} button.accion-grab:focus-visible {{ box-shadow: inset 0 0 0 2px alpha(currentColor, 0.55); }}
/* Grabar: vidrio como el resto; el punto rojo es lo único que llama la atención. */
{g} button.accion-grab.accion-llamada, {g} button.accion-grab.accion-llamada:focus {{
    background: alpha(currentColor, 0.07);
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.14), inset 0 1px 0 alpha(#ffffff, 0.10);
}}
{g} button.accion-grab.accion-llamada:hover {{ background: alpha(currentColor, 0.11); }}
{g} button.accion-grab.accion-llamada:active {{ background: alpha(currentColor, 0.15); }}
{g} button.accion-grab.accion-llamada:focus-visible {{ box-shadow: 0 0 0 2px alpha(#8e8e93, 0.8); }}
{g} button.accion-grab.accion-llamada .grabar-tit {{ color: inherit; }}
{g} button.accion-grab.accion-llamada .grabar-sub {{ color: inherit; opacity: 1; }}
{g} box.franja-grabando .grabar-sub, {g} box.pasos-grab .grabar-sub {{ color: inherit; opacity: 0.85; }}
{g} button.accion-grab.accion-llamada box.punto-rojo {{ min-width: {px(12)}px; min-height: {px(12)}px; }}
{g} button.accion-grab.accion-llamada image {{ color: inherit; }}
{g} button.accion-grab.accion-llamada.activa, {o} button.accion-grab.accion-llamada.activa,
{o} button.accion-grab.accion-llamada.activa:focus {{ box-shadow: inset 0 0 0 2px #e5352b; }}
{g} box.franja-grabando {{
    padding: {px(12)}px {px(16)}px;
    min-height: {px(44)}px;
    border-radius: {px(14)}px;
    box-shadow: inset 0 0 0 2px #e5352b;
}}

/* La lista, o la reunión abierta: un panel con un filo fino, sin sombra. */
{g} box.panel-grab {{ box-shadow: inset 0 0 0 1px alpha(currentColor, 0.10); background-image: none; border-radius: {px(16)}px; }}
{g} list.lista-llamadas {{ padding: 0; }}
{g} box.fila-llamada {{ padding: {px(8)}px {px(8)}px; min-height: {px(40)}px; }}
{g} row.grupo-header box.fila-llamada {{ min-height: 0; padding: {px(8)}px {px(8)}px {px(2)}px; }}
{g} label.fila-titulo, {g} .fila-titulo {{ font-size: {px(15)}px; font-weight: 500; }}
{g} list.lista-llamadas .fila-meta {{ font-size: {px(13)}px; color: inherit; opacity: 0.8; }}
{g} box.dock-preguntar .preg-nota {{ color: inherit; opacity: 0.8; font-size: {px(13)}px; }}
{g} image.fila-flecha {{ opacity: 0.45; }}
{g} box.detalle-notas {{ background-image: none; }}
{g} list.lista-llamadas row,
{g} list.lista-llamadas row:hover {{ box-shadow: none; transform: none; }}
{g} list.lista-llamadas row:hover {{ background: alpha(currentColor, 0.04); }}
{g} list.lista-llamadas row:active {{ background: alpha(currentColor, 0.08); }}
{g} list.lista-llamadas row:focus-visible {{ box-shadow: inset 0 0 0 2px alpha(currentColor, 0.45); }}
/* Detalle: título, una línea de datos, contenido. */
{g} box.doc-notas {{ padding: {px(26)}px {px(34)}px {px(34)}px; }}
{g} box.doc-notas entry.titulo-doc, {g} box.doc-notas entry.titulo-doc:focus-within {{ font-size: {px(25)}px; min-height: {px(40)}px; }}
{g} box.meta-doc {{ padding: 0; }}
{g} box.ver-original {{ padding: {px(16)}px 0 {px(6)}px; }}
{g} box.doc-notas .md-li, {g} box.doc-notas .md-p, {g} box.doc-notas .cuerpo {{ font-size: {px(15)}px; }}
{g} box.chip-meta {{ background: transparent; box-shadow: none; padding: 0; min-height: 0; opacity: 0.8; }}
/* El resumen se lee como un texto, no como tarjetas. */
{g} box.bloque-md {{
    background: transparent;
    background-image: none;
    box-shadow: none;
    border: none;
    padding: 0;
}}
{g} box.notas-lexa-bloques {{ padding-top: 0; }}
{g} box.seccion-lexa {{ padding-top: {px(14)}px; }}
{g} label.md-li {{ padding-top: {px(3)}px; }}
{g} button.volver-lista {{ margin: 0; padding: 0 {px(10)}px; min-height: {px(34)}px; font-size: {px(15)}px; font-weight: 500; }}
{g} label.ayuda-pestana {{ font-size: {px(13)}px; opacity: 0.75; padding-bottom: {px(4)}px; }}
{g} .aviso-calidad {{ font-size: {px(13)}px; opacity: 0.75; }}
{g} box.doc-notas box.seccion-doc {{ margin-top: {px(18)}px; }}
{g} box.doc-notas box.seccion-lexa {{ margin-top: 0; }}
{g} label.paso-num {{
    border-radius: 999px;
    background: alpha(currentColor, 0.09);
    font-size: {px(14)}px;
    font-weight: 600;
}}
{g} box.caja-mis-notas {{
    background: alpha(currentColor, 0.03);
    background-image: none;
    box-shadow: inset 0 0 0 1px alpha(currentColor, 0.10);
}}
/* Tareas: renglones con una línea fina entre ellos. */
{g} box.fila-tarea-grab {{
    padding: {px(10)}px 0;
    border-bottom: 1px solid alpha(currentColor, 0.07);
}}
{g} label.quien-habla {{ font-size: {px(12)}px; font-weight: 500; }}
{g} label.subtitulo-tareas {{ margin-top: {px(18)}px; margin-bottom: {px(4)}px; }}
{g} label.pend-resumen {{ padding: {px(6)}px 0 {px(6)}px {px(2)}px; }}
{g} button.boton-recordar, {g} menubutton.boton-recordar > button {{
    min-height: {px(28)}px;
    padding: 0 {px(10)}px;
    font-size: {px(12)}px;
    opacity: 0.8;
}}
{g} box.intervencion, {g} box.intervencion:hover {{ background: transparent; background-image: none; box-shadow: none; }}
{g} box.intervencion.sonando {{ background: alpha(currentColor, 0.06); }}
{g} box.intervencion.busca-fila {{ box-shadow: inset 0 0 0 2px #ffc14a; }}
{g} box.correccion-palabra {{
    margin-top: {px(18)}px;
    padding-top: {px(16)}px;
    border-top: 1px solid alpha(currentColor, 0.08);
}}
/* Dos lados: el resumen y, un escalón más claro, lo que se dijo. */
{g} box.lado-dicho {{ background: alpha(currentColor, 0.045); }}
{g} box.lado-resumen box.doc-notas {{ padding: {px(26)}px {px(30)}px {px(20)}px; }}
{g} box.lado-resumen .md-p, {g} box.lado-resumen .md-li {{ font-size: {px(16)}px; }}
{g} box.dicho-cab {{ padding: {px(18)}px {px(24)}px {px(10)}px {px(30)}px; }}
{g} box.dicho-texto {{ padding: {px(4)}px {px(24)}px {px(28)}px {px(30)}px; }}
{g} box.lado-dicho box.busca-trans {{ margin: 0 {px(20)}px {px(8)}px; }}
{g} box.lado-dicho box.intervencion {{ padding: 0; margin: 0; }}
{g} box.pie-grab {{ padding: {px(14)}px {px(30)}px {px(22)}px; }}
{g} box.pie-grab button.boton-vidrio {{ min-height: {px(40)}px; padding: 0 {px(16)}px; font-size: {px(14)}px; font-weight: 600; }}
/* Lo principal del lado del resumen: invertido, el único así en la pantalla. */
{g} box.pie-grab button.copiar-resumen, {g} box.pie-grab button.copiar-resumen:focus {{ background: #1d1d1f; color: #ffffff; box-shadow: none; }}
{g} box.pie-grab button.copiar-resumen label, {g} box.pie-grab button.copiar-resumen image {{ color: #ffffff; }}
{g} box.pie-grab button.copiar-resumen:hover {{ background: #2c2c2e; }}
{o} box.pie-grab button.copiar-resumen, {o} box.pie-grab button.copiar-resumen:focus {{ background: #f5f5f7; }}
{o} box.pie-grab button.copiar-resumen:hover {{ background: #ffffff; }}
{o} box.pie-grab button.copiar-resumen label, {o} box.pie-grab button.copiar-resumen image {{ color: #15151a; }}
{g} box.pie-grab button.copiar-resumen:focus-visible {{ box-shadow: 0 0 0 2px alpha(#8e8e93, 0.8); }}
{g} button.boton-borrar-grab {{ min-height: {px(34)}px; font-size: {px(14)}px; opacity: 0.8; }}
{_css_bloques_resumen(g)}
/* Lo que casi nunca se usa aparece al pasar el mouse o al llegar con el teclado. */
{g} box.intervencion .marca-habla, {g} box.intervencion button.copiar-habla,
{g} box.fila-tarea-grab menubutton.boton-recordar, {g} box.dock-escuchar button.esc-vel {{ opacity: 0; }}
{g} box.intervencion:hover .marca-habla, {g} box.intervencion:hover button.copiar-habla,
{g} box.fila-tarea-grab:hover menubutton.boton-recordar, {g} box.dock-escuchar:hover button.esc-vel,
{g} box.intervencion .marca-habla:focus, {g} box.intervencion button.copiar-habla:focus,
{g} box.fila-tarea-grab menubutton.boton-recordar:focus-within, {g} box.dock-escuchar button.esc-vel:focus {{ opacity: 1; }}
/* Abajo, fijo: escuchar y preguntar. */
{g} box.dock-escuchar {{ background: transparent; background-image: none; border-top: 1px solid alpha(currentColor, 0.10); padding: {px(8)}px {px(22)}px; }}
{g} box.dock-preguntar {{ border-top: 1px solid alpha(currentColor, 0.10); padding: {px(14)}px {px(22)}px; }}
{g} box.dock-preguntar entry {{ min-height: {px(42)}px; font-size: {px(15)}px; }}
{g} box.dock-preguntar button.boton-principal {{ min-height: {px(42)}px; padding: 0 {px(18)}px; font-size: {px(14)}px; }}
/* Rótulos en letra normal (no mayúscula monoespaciada): se leen como en Notas o Mail. */
{g} label.titulo-seccion, {g} label.grupo-dia, {g} label.etiqueta,
{g} box.meta-doc label.fecha-saludo, {g} label.fila-meta {{
    font-family: inherit;
    text-transform: none;
    letter-spacing: 0;
}}
{g} label.titulo-seccion, {g} label.subtitulo-tareas {{ font-size: {px(14)}px; font-weight: 600; }}
{g} row.grupo-header, {g} row.grupo-header:disabled {{ filter: none; opacity: 1; }}
{g} label.grupo-dia, {g} label.grupo-dia:disabled {{ font-size: {px(12)}px; font-weight: 600; color: inherit; filter: none; opacity: 0.75; }}
{g} box.meta-doc label.fecha-saludo {{ font-size: {px(13)}px; font-weight: 400; opacity: 0.75; }}
{g} box.chip-meta label.fila-meta {{ font-size: {px(13)}px; }}
"""


# Un botón es un relleno, un borde de 1 px igual en los cuatro lados y una sombra corta que lo despega del
# fondo. La misma receta para todos los botones de la app, en cada modo.
_BOTON = {
    "transp_oscuro": {"hora": "#f0f0f4", "base": "rgba(16,16,20,0.34)", "relleno": "rgba(255,255,255,0.075)", "hover": "rgba(255,255,255,0.13)",
                      "activo": "rgba(255,255,255,0.19)", "borde": "rgba(255,255,255,0.13)", "borde_activo": "rgba(255,255,255,0.20)",
                      "sombra": "0 1px 2px rgba(0,0,0,0.24)", "pista": "rgba(18,18,23,0.46)", "pieza": "rgba(255,255,255,0.17)",
                      "filo_color": "rgba(255,255,255,0.28)", "evento": "rgba(16,16,20,0.24)", "evento_borde": "inset 0 0 0 1px rgba(255,255,255,0.08)"},
    "oscuro": {"hora": "#c9cad2", "base": "transparent", "relleno": "rgba(255,255,255,0.08)", "hover": "rgba(255,255,255,0.13)",
               "activo": "rgba(255,255,255,0.19)", "borde": "rgba(255,255,255,0.11)", "borde_activo": "rgba(255,255,255,0.18)",
               "sombra": "0 1px 2px rgba(0,0,0,0.24)", "pista": "rgba(255,255,255,0.045)", "pieza": "rgba(255,255,255,0.17)",
               "filo_color": "rgba(255,255,255,0.28)", "evento": "rgba(255,255,255,0.065)"},
    "claro": {"hora": "#4a4b55", "base": "transparent", "relleno": "#f8f8fa", "hover": "#ffffff", "activo": "#dedfe5",
              "borde": "rgba(20,22,30,0.12)", "borde_activo": "rgba(20,22,30,0.18)", "sombra": "0 1px 2px rgba(20,22,30,0.07)",
              "pista": "rgba(20,22,30,0.06)", "pieza": "#fbfbfd", "filo_color": "rgba(0,0,0,0.16)", "evento": "rgba(20,22,30,0.045)",
              "suelto": "rgba(20,22,30,0.05)", "elegido": "#ffffff"},
    "transp_claro": {"hora": "#33343d", "base": "transparent", "relleno": "rgba(255,255,255,0.58)", "hover": "rgba(255,255,255,0.80)", "activo": "rgba(20,22,30,0.12)",
                     "borde": "rgba(20,22,30,0.12)", "borde_activo": "rgba(20,22,30,0.18)", "sombra": "0 1px 2px rgba(20,22,30,0.07)",
                     "pista": "rgba(20,22,30,0.06)", "pieza": "rgba(255,255,255,0.86)", "filo_color": "rgba(0,0,0,0.16)", "evento": "rgba(20,22,30,0.045)",
              "suelto": "rgba(20,22,30,0.05)", "elegido": "#ffffff"},
}


def _css_botones(modo):
    """Botones, selectores y campos de un modo. Va al final: también le gana a los de Conversaciones."""
    b, v = _BOTON[modo], _FINO[modo]
    q = v.get("raiz") or _VIDRIO[modo]["raiz"]
    g = f"{q} box.pagina-grab" + ".pagina-grab" * 6
    lisos = _SEL_BOTON_LIQ + ("button.boton-ghost.boton-mini", "button.boton-ghost.ejemplo", "menubutton.boton-ayuda > button",
                              "dropdown.combo-vidrio > button.combo", "dropdown.combo-vidrio > button.toggle")
    # Los chips de un selector no son botones sueltos: tienen su propia regla más abajo.
    lisos = tuple(x for x in lisos if x != "button.chip")
    sueltos = "box.switcher-vidrio button.chip"

    def en(estado="", selectores=lisos + (sueltos,)):
        return ",\n".join(f"{r} {x}{estado}" for r in (q, g) for x in selectores)

    def piel(relleno, borde):
        return (f"background-color: {b['base']};\n    background-image: linear-gradient({relleno}, {relleno});\n"
                f"    box-shadow: inset 0 0 0 1px {borde}, {b['sombra']};")

    return f"""
/* ---- botones: {modo} ---- */
{en()} {{
    {piel(b["relleno"], b["borde"])}
    border: none;
    border-radius: {RADIO_B}px;
    transition: background 120ms ease-out, box-shadow 120ms ease-out;
}}
{en(":hover")} {{ {piel(b["hover"], b["borde"])} }}
{en(":active")},
{en(":checked")},
{en(":focus:active")} {{ {piel(b["activo"], b["borde_activo"])} }}
{en("", (sueltos,))} {{ {piel(b.get("suelto", b["relleno"]), b["borde"])} }}
{en(":hover", (sueltos,))} {{ {piel(b["hover"], b["borde"])} }}
{en(".activo", (sueltos,))},
{en(".activo:hover", (sueltos,))} {{ {piel(b.get("elegido", b["activo"]), b["borde_activo"])} }}
{q} menubutton.boton-ayuda > button {{ min-width: {ALTO_C - 8}px; min-height: {ALTO_C - 8}px; padding: 0; }}
{q} button.boton-principal, {g} button.boton-principal, {q} button.accion-pastilla box.pastilla-grabar {{
    box-shadow: inset 0 0 0 1px {b["filo_color"]}, {b["sombra"]};
}}
{q} box.segmento, {g} box.segmento {{
    background: {b["pista"]};
    border-radius: {RADIO_B}px;
    padding: 3px;
    box-shadow: inset 0 0 0 1px {b["borde"]};
}}
{q} box.segmento button.chip, {g} box.segmento button.chip,
{q} box.segmento button.chip:active, {g} box.segmento button.chip:active {{
    background: transparent;
    border-radius: {RADIO_B}px;
    min-height: {ALTO_C - 8}px;
    box-shadow: none;
}}
{q} box.segmento button.chip:not(.activo):hover, {g} box.segmento button.chip:not(.activo):hover {{ background: {v["velo"]}; box-shadow: none; }}
{q} box.segmento button.chip.activo, {g} box.segmento button.chip.activo,
{q} box.segmento button.chip.activo:hover, {g} box.segmento button.chip.activo:hover {{
    background: {b["pieza"]};
    box-shadow: {b["sombra"]};
}}
{_sel(q, _SEL_CAMPO_LIQ)} {{ box-shadow: inset 0 0 0 1px {b["borde"]}; }}
{_est(q, ("entry", "search", "spinbutton"), ":focus-within")},
{q} box.caja-campo:focus-within {{ box-shadow: inset 0 0 0 1px {v["foco"]}, 0 0 0 3px {v["halo"]}; }}
{q} entry.titulo-doc, {q} entry.titulo-doc:focus-within,
{q} box.caja-campo entry, {q} box.caja-campo entry:focus-within {{ box-shadow: none; }}
{q} box.evento-cal-celda {{ background: {b["evento"]}; box-shadow: {b.get("evento_borde", "none")}; }}
{q} box.grilla-semana box.evento-cal-celda label.hora-evento {{ color: {b["hora"]}; }}
/* Ventanitas: los mismos botones y campos que el resto. */
{q} dialog.alert sheet button:not(.boton-principal):not(.suggested):not(.destructive):not(.boton-icono):not(.elegida) {{
    {piel(b["relleno"], b["borde"])}
    border: none;
    border-radius: {RADIO_B}px;
}}
{q} dialog.alert sheet button:not(.boton-principal):not(.suggested):not(.destructive):not(.boton-icono):not(.elegida):hover {{ {piel(b["hover"], b["borde"])} }}
/* El proveedor elegido se tiene que notar de un vistazo. */
{q} button.opcion-ia.elegida, {q} button.opcion-ia.elegida:hover, {q} dialog.alert sheet button.opcion-ia.elegida {{
    background-color: {b["base"]};
    background-image: linear-gradient({b.get("elegido", b["activo"])}, {b.get("elegido", b["activo"])});
    border: none;
    border-radius: {RADIO_B}px;
    box-shadow: inset 0 0 0 2px {v["foco"]};
}}
{q} dialog.alert sheet .response-area button {{ min-height: {ALTO_C}px; padding: 0 {px(16)}px; border-radius: {RADIO_B}px; }}
{q} dialog.alert sheet .response-area button.suggested, {q} dialog.alert sheet .response-area button.destructive {{
    box-shadow: inset 0 0 0 1px {b["filo_color"]}, {b["sombra"]};
}}
{q} dialog.alert sheet entry {{ border: none; border-radius: {RADIO_B}px; box-shadow: inset 0 0 0 1px {b["borde"]}; }}
{q} dialog.alert sheet entry:focus-within, {q} box.buscar-vidrio entry:focus-within, {q} box.buscar-vidrio search:focus-within {{
    outline: none;
    box-shadow: inset 0 0 0 1px {v["foco"]}, 0 0 0 3px {v["halo"]};
}}
{q} button:focus-visible, {g} button:focus-visible {{ outline: 2px solid {v["foco"]}; outline-offset: 1px; }}
{q} box.segmento button.chip:focus-visible, {g} box.segmento button.chip:focus-visible {{ outline-offset: -2px; }}
"""


def _css_angosta():
    """Ventana de un tercio de pantalla: el margen y los controles ceden para que nada se corte a la derecha."""
    a = "window.flow-lexa" + ".angosta" * 4
    return f"""
{a} box.pagina, {a} box.pagina.pagina-justa {{ padding-left: {px(12)}px; padding-right: {px(12)}px; }}
{a} box.heroe-lexa {{ padding-left: {px(14)}px; padding-right: {px(14)}px; }}
{a} box.numero-lexa {{ padding-left: {px(14)}px; padding-right: {px(14)}px; }}
{a} label.numero, {a} box.tarjeta-kpi label.numero {{ font-size: {px(25)}px; }}
{a} box.switcher-vidrio button.chip {{ min-width: 0; padding-left: {px(10)}px; padding-right: {px(10)}px; font-size: {px(13)}px; }}
{a} box.segmento button.chip {{ padding-left: {px(10)}px; padding-right: {px(10)}px; }}
{a} box.ajustes-lado {{ min-width: 0; padding-left: {px(8)}px; padding-right: 0; }}
{a} box.fila-ajustes box.segmento button.chip {{ padding-left: {px(7)}px; padding-right: {px(7)}px; font-size: {px(13)}px; }}
"""


CSS = _css_ventana()
CSS += _css_tinta_liquida(CSS)
CSS += _css_grab_simple()
CSS += "".join(_css_botones(m) for m in ("claro", "oscuro", "transp_oscuro", "transp_claro"))
CSS += _css_angosta()
CSS_PILDORA = _css_pildora()


def _css_aviso_llamada(p=px):
    """Tarjeta «¿La grabo?»: mismo material y botones que la píldora, en forma de tarjeta."""
    w = "window.flow-pildora"
    return f"""
box.pildora.aviso-llamada {{
    border-radius: {p(24)}px;
    padding: {p(18)}px {p(18)}px {p(12)}px {p(20)}px;
}}
box.aviso-llamada label.titulo-pildora {{ font-size: {p(15)}px; font-weight: 500; }}
box.aviso-llamada label.aviso-pildora {{ font-size: {p(13)}px; }}
box.aviso-llamada button.boton-detener,
box.aviso-llamada button.boton-esconder {{
    min-height: {max(36, p(38))}px;
    padding: 0 {p(18)}px;
    font-size: {p(13.5)}px;
}}
button.enlace-aviso {{
    background: none;
    background-image: none;
    border: none;
    box-shadow: none;
    outline: none;
    min-height: 36px;
    padding: 0 {p(4)}px;
    color: #4a4d55;
    font-size: {p(12.5)}px;
    font-weight: 400;
    border-radius: {p(8)}px;
}}
button.enlace-aviso:hover, button.enlace-aviso:focus {{ color: #1d1d1f; text-decoration: underline; }}
button.enlace-aviso:focus-visible {{ box-shadow: 0 0 0 2px #1d1d1f; }}
{w}.tema-oscuro button.enlace-aviso {{ color: #c7c7cc; }}
{w}.tema-oscuro button.enlace-aviso:hover, {w}.tema-oscuro button.enlace-aviso:focus {{ color: #f5f5f7; }}
{w}.tema-oscuro button.enlace-aviso:focus-visible {{ box-shadow: 0 0 0 2px #f5f5f7; }}
{w}.tema-liquido button.enlace-aviso {{ color: #d6d7de; }}
{w}.tema-liquido box.aviso-llamada label.aviso-pildora {{ color: #d6d7de; }}
{w}.tema-liquido-claro button.enlace-aviso {{ color: #25262c; }}
{w}.tema-liquido-claro button.enlace-aviso:hover {{ color: #141418; }}
/* Esta capa no tiene desenfoque del escritorio detrás: el vidrio va denso para que no se lea lo de atrás. */
box.pildora.aviso-llamada {{ background-color: rgba(246, 247, 250, 1); }}
{w}.tema-oscuro box.pildora.aviso-llamada {{ background-color: rgba(34, 34, 38, 1); }}
{w}.tema-liquido box.pildora.aviso-llamada {{ background-color: rgba(20, 20, 25, 0.96); }}
{w}.tema-liquido-claro box.pildora.aviso-llamada {{ background-color: rgba(250, 250, 252, 0.96); }}
"""


CSS_AVISO_LLAMADA = CSS_PILDORA + _css_aviso_llamada()


def oscuro_activo(Adw):
    """True si StyleManager está en modo oscuro (forzado o sistema)."""
    try:
        return bool(Adw.StyleManager.get_default().get_dark())
    except Exception:
        return False


def normalizar_tema(clave):
    """Clave de tema válida: sistema | claro | oscuro."""
    clave = str(clave or "").strip().lower()
    return clave if clave in TEMAS else "sistema"


def aplicar_esquema(Adw, clave):
    """Aplica ColorScheme según tema: claro | oscuro | sistema. Devuelve si está oscuro."""
    clave = normalizar_tema(clave)
    try:
        sm = Adw.StyleManager.get_default()
        if clave == "oscuro":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        elif clave == "claro":
            sm.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)
        else:
            sm.set_color_scheme(Adw.ColorScheme.DEFAULT)
        return bool(sm.get_dark())
    except Exception:
        return clave == "oscuro"


def _repintar(widget):
    """Los dibujos (interruptores, gráficos, logo) leen el tema al pintar: sin esto, al cambiar de tema
    quedaban con los colores del anterior."""
    try:
        widget.queue_draw()
        hijo = widget.get_first_child()
        while hijo is not None:
            _repintar(hijo)
            hijo = hijo.get_next_sibling()
    except Exception:
        pass


def cambio_parejo(widget):
    """Mientras cambia el tema no hay transiciones: si no, unas letras cambian de golpe y otras de a poco,
    y por un instante se ven los dos temas mezclados."""
    from gi.repository import GLib
    try:
        widget.add_css_class("cambiando-tema")
        vez = widget._cambio_tema = getattr(widget, "_cambio_tema", 0) + 1

        def soltar():
            if widget._cambio_tema == vez:
                widget.remove_css_class("cambiando-tema")
            return False
        GLib.timeout_add(150, soltar)
    except Exception:
        pass


# En un proveedor aparte con más prioridad: dentro de CSS perdería contra reglas más específicas.
CSS_CAMBIO_TEMA = """
window.flow-lexa.cambiando-tema, window.flow-lexa.cambiando-tema * { transition: none; }
"""


def sync_clase_oscuro(widget, oscuro, transparente=False):
    """Clases de tema en la ventana: tema-oscuro y, si el modo transparente está prendido,
    tema-liquido (sobre oscuro) o tema-liquido-claro (sobre claro). Con un fondo de pantalla oscuro, el
    claro usa tema-liquido + vidrio-claro."""
    if widget is None:
        return
    # Claro sobre un fondo de pantalla oscuro: el vidrio casi no tapa, así que las letras van blancas.
    # Si no se sabe qué fondo hay, el claro queda más denso para que se lea sobre cualquiera.
    claro = transparente and not oscuro
    fondo_oscuro = None
    if claro:
        from flow_lexa import fondo
        fondo_oscuro = fondo.es_oscuro()
    # En la app el claro es claro siempre: con un fondo oscuro el vidrio va más blanco. La píldora sigue
    # cambiando a letras blancas.
    app = getattr(widget, "has_css_class", lambda _c: False)("flow-lexa")
    denso = claro and (fondo_oscuro is None or (app and fondo_oscuro))
    if not app:
        oscuro = oscuro or bool(fondo_oscuro)
    firme = False
    if transparente:
        from flow_lexa import fondo
        firme = fondo.pide_firme(oscuro)
    try:
        from flow_lexa import dibujo
        dibujo.set_oscuro(oscuro)
        dibujo.set_liquido(transparente and oscuro)
    except Exception:
        pass
    for clase, activa in (("tema-oscuro", oscuro), ("tema-liquido", transparente and oscuro),
                          ("tema-liquido-claro", transparente and not oscuro),
                          ("vidrio-claro", claro and oscuro),
                          ("vidrio-denso", claro and not oscuro and (denso or firme)),
                          ("vidrio-firme", oscuro and firme)):
        try:
            if activa:
                widget.add_css_class(clase)
            else:
                widget.remove_css_class(clase)
        except Exception:
            pass
    _repintar(widget)


def aplicar(Gtk, Gdk):
    global _PROVIDER
    display = Gdk.Display.get_default()
    if display is None:
        raise RuntimeError("sin display")
    provider = Gtk.CssProvider()
    try:
        provider.load_from_string(CSS)
    except AttributeError:
        provider.load_from_data(CSS.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _PROVIDER = provider
    parejo = Gtk.CssProvider()
    try:
        parejo.load_from_string(CSS_CAMBIO_TEMA)
    except AttributeError:
        parejo.load_from_data(CSS_CAMBIO_TEMA.encode())
    Gtk.StyleContext.add_provider_for_display(
        display, parejo, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
