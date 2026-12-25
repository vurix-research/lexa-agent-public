"""El interruptor «Avisarme sola» de Ajustes › General prende y apaga lo que sale solo."""
from flow_lexa import ajustes, textos as tx, textos_en


class _Sw:
    def __init__(self, v):
        self.v = v

    def get_active(self):
        return self.v


def test_interruptor_guarda_y_se_lee(monkeypatch, tmp_path):
    monkeypatch.delenv("FLOW_LEXA_AVISOS_AUTO", raising=False)
    from flow_lexa import ventana
    ruta = tmp_path / "ajustes.json"
    orig = ajustes.guardar
    monkeypatch.setattr(ajustes, "guardar", lambda c, v, path=None: orig(c, v, path=ruta))
    assert ajustes.avisos_automaticos(path=ruta) is False
    ventana.Ventana._al_avisos_auto(object(), _Sw(True))
    assert ajustes.avisos_automaticos(path=ruta) is True
    ventana.Ventana._al_avisos_auto(object(), _Sw(False))
    assert ajustes.avisos_automaticos(path=ruta) is False


def test_textos_en_los_dos_idiomas():
    assert tx.AVISOS_AUTO and tx.AVISOS_AUTO_DET
    assert "AVISOS_AUTO" in textos_en.EN and "AVISOS_AUTO_DET" in textos_en.EN
