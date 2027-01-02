"""Filas que se acomodan al ancho que hay, sin relojes ni cortes fijos.

Gtk.Box no alcanza en una ventana angosta: el texto que baja de renglón (TextoWrap) tiene mínimo 0, así que lo aplasta
hasta dejarlo en dos letras por línea antes de mover el control de al lado. Acá cada hijo dice qué le puede pasar:

    fila = Gtk.Box(); fila.set_layout_manager(Acomodo(sep=12))
    fila.append(marcar(texto, comodo=200))        # quiere 200 px para leerse bien (número o función sin argumentos)
    fila.append(marcar(estado, OPCIONAL))         # si no entra todo, no se ve
    fila.append(marcar(dibujo, OPCIONAL, comodo=36))  # se ve solo si sobran 36 px; no se los pide a la página
    fila.append(marcar(control, BAJA))            # si aun así no entra, va al renglón de abajo
    fila.append(marcar(boton, ENCIMA))            # aparece al pasar el mouse sobre los marcados con cede=True. Va
                                                  # último: si no, queda debajo y el clic no le llega
    fila.append(marcar(selector, elastico=True))  # se achica hasta su mínimo antes de que otro baje de renglón

«Parejo» reparte un selector: todas las opciones del mismo ancho si entran; si no, cada una con el suyo.
"""
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402

OPCIONAL, BAJA, ENCIMA = "opcional", "baja", "encima"
_H, _V = Gtk.Orientation.HORIZONTAL, Gtk.Orientation.VERTICAL


def marcar(hijo, modo="", comodo=None, cede=False, elastico=False):
    hijo._ac_modo, hijo._ac_comodo, hijo._ac_cede, hijo._ac_elastico = modo, comodo, cede, elastico
    return hijo


def _modo(h):
    return getattr(h, "_ac_modo", "")


def _pide(h):
    """(mínimo, con cuánto se ve bien, con cuánto le alcanza). Lo del medio decide si algo baja o se esconde: es el
    natural, el mínimo si es elástico o, en un texto que se ajusta, el que pidió como cómodo."""
    mn, nat = h.measure(_H, -1)[:2]
    comodo = getattr(h, "_ac_comodo", None)
    if comodo is not None:
        bien = max(mn, int(comodo() if callable(comodo) else comodo))
        return min(mn, nat), bien, bien
    return mn, mn if getattr(h, "_ac_elastico", False) else nat, nat


def _repartir(cuanto, topes):
    """Reparte «cuanto» en proporción a los topes, sin pasarse de ninguno. Devuelve la lista y lo que sobró."""
    hay = sum(topes)
    if cuanto >= hay:
        return list(topes), cuanto - hay
    partes = [cuanto * t // hay for t in topes]
    for i in range(cuanto - sum(partes)):
        k = max(range(len(topes)), key=lambda j: (topes[j] - partes[j], -j))
        partes[k] += 1
    return partes, 0


class Acomodo(Gtk.LayoutManager):
    __gtype_name__ = "FlowLexaAcomodo"

    def __init__(self, sep=12, sep_v=8, fin=False):
        super().__init__()
        self.sep, self.sep_v, self.fin = int(sep), int(sep_v), fin      # fin: lo que sobra queda a la izquierda

    @staticmethod
    def _hijos(caja):
        h = caja.get_first_child()
        while h is not None:
            if h.should_layout():
                yield h
            h = h.get_next_sibling()

    def _plan(self, caja, ancho):
        """(renglón, abajo, encima, afuera, reserva): dónde va cada hijo con ese ancho; anchos ya repartidos."""
        hijos = list(self._hijos(caja))
        med = {h: _pide(h) for h in hijos}
        encima = [h for h in hijos if _modo(h) == ENCIMA]
        fila = [h for h in hijos if _modo(h) != ENCIMA]

        def total(hs):
            return sum(med[h][1] for h in hs) + self.sep * max(0, len(hs) - 1)

        def reserva(hs):
            """Lo que aparece encima usa el lugar de lo que cede; solo se guarda lo que falte."""
            if not encima:
                return 0
            quiere, libre = total(encima) + self.sep, 0
            for h in reversed(hs):
                if not getattr(h, "_ac_cede", False):
                    break
                libre += med[h][1] + self.sep
            return max(0, quiere - libre)
        afuera, abajo = [], []
        if ancho >= 0:
            for h in [h for h in reversed(fila) if _modo(h) == OPCIONAL]:
                if total(fila) + reserva(fila) <= ancho:
                    break
                fila.remove(h)
                afuera.append(h)
            if total(fila) + reserva(fila) > ancho:
                abajo = [h for h in fila if _modo(h) == BAJA]
                fila = [h for h in fila if _modo(h) != BAJA]
        res = reserva(fila)
        anchos = [med[h][1] for h in fila]
        if ancho < 0:
            anchos = [med[h][2] for h in fila]
        else:
            sobra = ancho - res - total(fila)
            if sobra > 0:                     # primero hasta el natural de cada uno; el resto, a los que se estiran
                mas, sobra = _repartir(sobra, [med[h][2] - med[h][1] for h in fila])
                anchos = [a + m for a, m in zip(anchos, mas)]
                crecen = [i for i, h in enumerate(fila) if h.compute_expand(_H)]
                for k, i in enumerate(crecen):
                    anchos[i] += sobra // len(crecen) + (1 if k < sobra % len(crecen) else 0)
            elif sobra < 0:                   # ni así entra: ceden los que pueden achicarse, en proporción
                menos, _r = _repartir(-sobra, [med[h][1] - med[h][0] for h in fila])
                anchos = [a - m for a, m in zip(anchos, menos)]
        bajan = [(h, med[h][2] if ancho < 0 else max(med[h][0], min(med[h][2], ancho))) for h in abajo]
        return list(zip(fila, anchos)), bajan, [(h, med[h][2]) for h in encima], afuera, res

    def do_get_request_mode(self, _caja):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, caja, orientacion, para):
        if orientacion == _H:
            hijos = [h for h in self._hijos(caja) if _modo(h) != ENCIMA]
            med = {h: _pide(h) for h in hijos}
            fijos = [h for h in hijos if _modo(h) not in (OPCIONAL, BAJA)]
            minimo = sum(med[h][0] for h in fijos) + self.sep * max(0, len(fijos) - 1)
            minimo = max([minimo] + [med[h][0] for h in hijos if _modo(h) == BAJA])
            fila, _ab, _en, _af, res = self._plan(caja, -1)
            # Un opcional con «comodo» aparece si sobra ese lugar, pero no lo pide: no cambia cuántas tarjetas entran por fila.
            natural = sum(h.measure(_H, -1)[1] if _modo(h) == OPCIONAL and getattr(h, "_ac_comodo", None) is not None else a
                          for h, a in fila) + self.sep * max(0, len(fila) - 1) + res
            return minimo, max(minimo, natural), -1, -1
        fila, abajo, encima, _af, _res = self._plan(caja, para)
        alto = [max([h.measure(_V, a)[k] for h, a in fila + encima] or [0]) for k in (0, 1)]
        if abajo:
            bajo = [max(h.measure(_V, a)[k] for h, a in abajo) for k in (0, 1)]
            alto = [a + self.sep_v + b for a, b in zip(alto, bajo)]
        return alto[0], max(alto), -1, -1

    def do_allocate(self, caja, ancho, alto, _base):
        fila, abajo, encima, afuera, res = self._plan(caja, ancho)
        bajo = max([h.measure(_V, a)[1] for h, a in abajo] or [0])
        arriba = max(0, alto - (bajo + self.sep_v if abajo else 0))
        largo = sum(a for _h, a in fila) + self.sep * max(0, len(fila) - 1) + res
        x, texto_x = max(0, ancho - largo) if self.fin else 0, 0
        cola = len(fila)                      # desde acá, lo que cede: va contra el borde y la reserva queda antes
        while cola and getattr(fila[cola - 1][0], "_ac_cede", False):
            cola -= 1
        for i, (h, a) in enumerate(fila):
            if i == cola and i:               # si no hay nada antes, queda alineado con lo de abajo
                x += res
            h.set_child_visible(True)
            self._poner(h, x, 0, a, arriba)
            if getattr(h, "_ac_comodo", None) is not None and not texto_x:
                texto_x = x                   # lo que baja se alinea con el texto, no con el ícono
            x += a + self.sep
        largo = sum(a for _h, a in abajo) + self.sep * max(0, len(abajo) - 1)
        x = texto_x if texto_x + largo <= ancho else max(0, ancho - largo)
        for h, a in abajo:
            h.set_child_visible(True)
            self._poner(h, x, arriba + self.sep_v, a, bajo)
            x += a + self.sep
        x = ancho
        for h, a in reversed(encima):
            h.set_child_visible(True)
            self._poner(h, x - a, 0, a, arriba)
            x -= a + self.sep
        for h in afuera:
            h.set_child_visible(False)

    @staticmethod
    def _poner(h, x, y, ancho, alto):
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = int(x), int(y), max(0, int(ancho)), max(0, int(alto))
        h.size_allocate(r, -1)


class Parejo(Gtk.LayoutManager):
    __gtype_name__ = "FlowLexaParejo"

    def __init__(self, sep=2):
        super().__init__()
        self.sep = int(sep)

    def _anchos(self, caja, ancho):
        hijos = list(Acomodo._hijos(caja))
        nat = [h.measure(_H, -1)[1] for h in hijos]
        libre = ancho - self.sep * max(0, len(hijos) - 1)
        if nat and libre >= max(nat) * len(nat):
            base, sobra = [0] * len(nat), libre
        else:
            base, sobra = nat, max(0, libre - sum(nat))
        n = max(1, len(nat))
        return [(h, b + sobra // n + (1 if i < sobra % n else 0)) for i, (h, b) in enumerate(zip(hijos, base))]

    def do_get_request_mode(self, _caja):
        return Gtk.SizeRequestMode.HEIGHT_FOR_WIDTH

    def do_measure(self, caja, orientacion, para):
        hijos = list(Acomodo._hijos(caja))
        if not hijos:
            return 0, 0, -1, -1
        if orientacion == _H:
            nat, aire = [h.measure(_H, -1)[1] for h in hijos], self.sep * (len(hijos) - 1)
            return sum(nat) + aire, max(nat) * len(nat) + aire, -1, -1
        pares = self._anchos(caja, para) if para >= 0 else [(h, -1) for h in hijos]
        med = [h.measure(_V, a) for h, a in pares]
        return max(m[0] for m in med), max(m[1] for m in med), -1, -1

    def do_allocate(self, caja, ancho, alto, _base):
        x = 0
        for h, a in self._anchos(caja, ancho):
            Acomodo._poner(h, x, 0, a, alto)
            x += a + self.sep


def fila(sep=12, sep_v=8, fin=False):
    """Gtk.Box horizontal que se acomoda. No usar set_spacing sobre ella: el espacio lo da «sep»."""
    caja = Gtk.Box(orientation=_H)
    caja.set_layout_manager(Acomodo(sep, sep_v, fin))
    return caja
