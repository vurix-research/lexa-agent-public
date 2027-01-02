"""Medidas de la barra en px lógicos (1920x1200). Regla: valor (1360) x K, redondeado. K una sola vez."""
import os

K = 1920 / 1360
if os.environ.get("LEXA_K"):
    try:
        K = float(os.environ["LEXA_K"])
    except ValueError:
        pass


def Si(v):
    """Valor del diseño v4 -> px lógicos enteros."""
    return int(round(v * K))


PANTALLA_W, PANTALLA_H = 1920, 1200
X0, Y0, X1, YB, R = Si(12), Si(8), 1920 - Si(12), Si(46), Si(18)   # 17, 11, 1903, 65, 25
BARRA_H = YB - Y0                                                    # 54
PAD = Si(12)                                                         # 17: padding interno
BB_H, BB_MIN, BB_PAD, BB_GAP = Si(32), Si(32), Si(9), Si(8)          # 45, 45, 13, 11
CAP_PAD, CAP_BOTON = Si(2), Si(30)                                   # 3, 42
GAP_IZQ, GAP_DER = Si(3), Si(6)                                      # 4, 8
WS_PUNTO, WS_VACIO, WS_ACT_W, WS_CELDA, WS_CELDA_ACT = 10, 7, 28, 22, 40   # punto, punto vacío, pastilla del activo; 12 de aire entre todos
BADGE, BADGE_BORDE, BADGE_OFF = Si(7), 2, Si(5)                      # 10, 2, 7
FILA_X, FILA_W = 660, 600                                            # fila de Lexa (Nudo, nombre, ticker, Charla) compacta; centro 960
CX = 960
PW, PW0, PH_MAX = Si(560), Si(512), Si(620)                          # 791, 723, 875
# los paneles de VOZ (escuchando ... clase) se dibujan al 78 % (ancho, tipografías y paddings a la vez, un solo
# factor). Se aplica con una transformación de Cairo alrededor del centro de pantalla (escenas_voz.Escala): la barra de
# 79 px, los menús rápidos y W/Si() no cambian. PW_V/PH_V = tope escalado de esos paneles.
F_VOZ = 1.0                                                          # los paneles de voz van a tamaño completo; la charla es angosta (PW_C)
F_CONV = 0.8                                                          # paneles de conversación al 80 %
F_CHARLA = 1.0                                                        # la charla es una tira chica con su propio ancho (escenas_voz.CHARLA_W)
PW_C = Si(560)                                                       # 790: ancho de los paneles de conversación, el del diseño v4 (560)
PW_V, PH_V = int(round(PW * F_VOZ)), int(round(PH_MAX * F_VOZ))       # 617, 683
AV_W = Si(460)                                                       # 650: ancho del aviso con botones (diseño v4: w:460)
# Panel compacto: las pestañas de Lexa (Hoy, Correo, Música, Juegos y Más) y los menús de Correo y Música miden PW_P, con los
# mismos márgenes, la misma letra y el mismo pie. Lo que se dibuja para PW (Juegos) se achica con F_P.
# F_PANEL es la única perilla de tamaño: agranda o achica todo el panel parejo (textos, filas, íconos y márgenes). Con
# 1,15 mide 714 px: a 621 se leía mal y a 791 ocupaba demasiado.
F_PANEL = 1.15


def Sp(v):
    """Como Si(), para lo que va adentro del panel compacto."""
    return Si(v * F_PANEL)


PW_P = Sp(440)                                                       # 714
F_P = PW_P / PW                                                      # 0,903
P_X, P_ARR, P_AB = Sp(15), Sp(13), Sp(13)                            # 24, 21, 21: márgenes del panel compacto
P_CHICO, P_PIE, P_TXT, P_TIT = Sp(9.5), Sp(10), Sp(11), Sp(14)       # 15, 16, 18, 23: detalle, pestañas, texto y título
# Correo y Más son una tarjeta del mismo alto (el tamaño de Correo es «el ideal»); Hoy se ajusta a lo que haya en el día.
# Música usa la misma y le suma abajo los temas recientes; Juegos va más grande porque se juega ahí.
P_TARJETA, P_RADIO, P_AIRE = Sp(167), Sp(15.5), Sp(13)               # 271, 25, 21: alto, esquinas y aire de adentro
P_TAPA, P_COL = P_TARJETA - 2 * P_AIRE, Sp(15.5)                     # 229 y 25: el cuadrado de la izquierda y su distancia al texto
R2, FILETE = Si(20), Si(16)                                          # 28, 23
SOMBRA_H = 60
SUPERFICIE_W, SUPERFICIE_H = PANTALLA_W, YB + PH_MAX + SOMBRA_H      # 1920 x 1000
ALTO_PIEZAS = YB + Si(4)                                              # filas que ocupan las piezas de la barra
ICONO_BARRA = 23
# aire parejo entre piezas, glifo-valor, tipografía y campana
GAP_PIEZA, GAP_GLIFO, R_HOVER = Si(14), Si(5), Si(8)                 # 20, 7, 11
T_FECHA, T_UNIDAD, TRACK_FECHA = Si(13), Si(12), .04                 # 18, 17, +4 % de interletrado
INSIGNIA, INSIGNIA_ARO, T_INSIGNIA = 16, 2, 11                       # px: círculo de avisos sin leer
CHIP_R = 6                                                           # radio de la tapa del chip de música

# chip de música (v4 x K: alto 28, tapa 20, radio 5, eq 3 barras de 2x12)
CHIP_H, CHIP_TAPA, CHIP_TAPA_R = Si(28), Si(20), Si(5)                # 40, 28, 7
CHIP_EQ_W, CHIP_EQ_H, CHIP_EQ_GAP = Si(2), Si(12), Si(2)              # 3, 17, 3
CHIP_PAD_IZQ, CHIP_GAP, CHIP_PAD_DER = Si(4), Si(7), Si(9)            # 6, 10, 13
CHIP_W = CHIP_PAD_IZQ + CHIP_TAPA + CHIP_GAP + 3 * CHIP_EQ_W + 2 * CHIP_EQ_GAP + CHIP_PAD_DER   # 72

# tamaños de letra (px lógicos): barra 21, etc.
T_BARRA = Si(16)   # 23 (antes Si(15) = 21)

# (ancho, alto de referencia) por menú; el layout lo reemplaza
MENUS = {
    "buscar": (640, 420), "hoy": (680, 494), "calendario": (680, 449),
    "correo": (PW_P, Sp(196)), "musica": (PW_P, Sp(191)), "red": (Si(340), Si(383)), "vpn": (Si(340), Si(383)),
    "audio": (400, 433), "bateria": (400, 352), "control": (420, 532),
    "avisos": (480, 640), "apagar": (320, 312), "lexa": (PW, Si(300)),
}
# menús que se anclan al centro de pantalla (no al botón que los abre)
MENUS_CENTRO = {"correo", "musica", "lexa", "aviso", "buscar"}   # "aviso" = aviso emergente (no es un menú de la barra)


def ancla_panel(menu, cx_boton, pw):
    """cx del panel: al centro de pantalla (menús 'centro') o al botón acotado a [X0+R+34+w/2, 1920-(...)]."""
    if menu in MENUS_CENTRO or cx_boton is None:
        return float(CX)
    m = X0 + R + 34 + pw / 2
    return float(min(max(cx_boton, m), PANTALLA_W - m))


ANIM_HASTA = [0.0]   # hasta cuándo hay una micro-animación en curso (escritorios, segmentados); app.tick la respeta
WS_FIJOS = 6         # escritorios que se ven siempre en la barra (vacíos en gris tenue)
