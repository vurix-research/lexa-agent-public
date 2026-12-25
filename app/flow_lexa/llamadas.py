"""Llamadas en SQLite + nota corta a la carpeta Obsidian (Inbox)."""
import datetime
import json
import os
import re
import shutil
from pathlib import Path

from flow_lexa.paths import cerebro_dir, exigir_escritura_ok
from flow_lexa.store import conectar
from flow_lexa.util import formatear_duracion, preview_plano, truncar
from flow_lexa import textos as tx


def _json_lista(v):
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except (ValueError, TypeError):
            return []
    if not isinstance(v, list):
        return []
    return v


MAX_PREGUNTAS = 50      # por grabación; al pasar el tope se van las más viejas


def _preguntas_de(v):
    """Lista de preguntas guardadas; tolera filas viejas (sin columna, vacía, texto roto, entradas sueltas)."""
    out = []
    for p in _json_lista(v):
        if not isinstance(p, dict) or not str(p.get("pregunta") or "").strip():
            continue
        try:
            t = float(p.get("t") or 0)
        except (TypeError, ValueError):
            t = 0.0
        out.append({
            "id": int(p["id"]) if str(p.get("id") or "").isdigit() else len(out) + 1,
            "pregunta": str(p.get("pregunta")).strip(),
            "estado": str(p.get("estado") or "no_dice"),
            "respuesta": str(p.get("respuesta") or ""),
            "cita": str(p.get("cita") or ""),
            "quien": str(p.get("quien") or ""),
            "t": t,
            "fecha": str(p.get("fecha") or ""),
            "recortada": bool(p.get("recortada")),
        })
    return out


def tipo_de(plantilla):
    """'nota' si es una nota rápida; 'clase' si la plantilla es Clase; si no, 'llamada'."""
    if str(plantilla or "").strip().lower() == NOTA_PLANTILLA:
        return "nota"
    from flow_lexa.resumen import clave_plantilla
    return "clase" if clave_plantilla(plantilla) == "clase" else "llamada"


NOTA_PLANTILLA = "nota"   # plantilla de las notas rápidas (solo voz/escrito, sin llamada)


def _plantilla_guardada(v):
    """Clave de plantilla para guardar; «nota» se conserva tal cual (no es una plantilla de IA)."""
    from flow_lexa.resumen import clave_plantilla
    if str(v or "").strip().lower() == NOTA_PLANTILLA:
        return NOTA_PLANTILLA
    return clave_plantilla(v)


def _marcas_de(v):
    """Marcas de momento de la grabación ([{t, nota}]); tolera filas viejas o JSON roto."""
    from flow_lexa import marcas as _m
    if isinstance(v, str):
        try:
            v = json.loads(v or "[]")
        except (ValueError, TypeError):
            return []
    return [m for m in (_m._limpia(x) for x in (v or [])) if m is not None]


def guardar_marcas(lid, lista, path=None):
    """Guarda las marcas de momento (flow-lexa marcar / Marcar en la píldora) con la grabación."""
    from flow_lexa import marcas as _m
    limpias = [m for m in (_m._limpia(x) for x in (lista or [])) if m is not None]
    with conectar(path) as conn:
        conn.execute("UPDATE llamadas SET marcas = ? WHERE id = ?",
                     (json.dumps(limpias, ensure_ascii=False), int(lid)))
        conn.commit()


def _fila(row, tareas=None):
    d = dict(row)
    d["decisiones"] = _json_lista(d.get("decisiones"))
    d["transcripcion"] = _json_lista(d.get("transcripcion"))
    d["tareas"] = tareas if tareas is not None else []
    from flow_lexa.resumen import limpiar_titulo
    # Títulos viejos con «(transcripción confusa)» al final: se muestran sin eso.
    d["titulo"], cal_t = limpiar_titulo(d.get("titulo") or "")
    d["calidad"] = d.get("calidad") or cal_t or ""
    d["plantilla"] = d.get("plantilla") or "reunion"
    d["estado"] = d.get("estado") or ""
    d["cerebro_path"] = d.get("cerebro_path") or ""
    d["cerebro_fecha"] = d.get("cerebro_fecha") or ""
    d["mis_notas"] = d.get("mis_notas") or ""
    d["preguntas"] = _preguntas_de(d.get("preguntas"))
    d["marcas"] = _marcas_de(d.get("marcas"))
    d["tipo"] = tipo_de(d["plantilla"])
    d["bytes"] = _tamano_audio(d)
    if d["estado"] == "transcribiendo":
        d["subtitulo"] = tx.TRANSCRIBIENDO
    elif d["estado"] == "resumiendo":
        d["subtitulo"] = tx.LEXA_RESUMIENDO
    elif d["estado"] == "interrumpida":
        d["subtitulo"] = tx.INTERRUMPIDA
    else:
        from flow_lexa.resumen import separar_resumen
        preview = (d.get("mis_notas") or "").strip() or separar_resumen(d.get("resumen") or "")[0]
        d["subtitulo"] = preview_plano(preview, 72) or truncar(preview, 72)
    return d


def _tamano_audio(d):
    n = 0
    for clave in ("audio_yo", "audio_otra"):
        p = d.get(clave)
        if not p:
            continue
        try:
            n += Path(p).stat().st_size
        except OSError:
            pass
    return n


def _tareas_de(conn, lid):
    rows = conn.execute(
        "SELECT id, texto, hecha, orden, responsable FROM tareas_llamada "
        "WHERE llamada_id = ? ORDER BY orden, id",
        (int(lid),),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["responsable"] = d.get("responsable") or ""
        out.append(d)
    return out


def listar(q="", path=None, tipo=None):
    q = (q or "").strip().lower()
    tipo = (tipo or "").strip().lower()
    if tipo in ("todas", "all", "*"):
        tipo = ""
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT * FROM llamadas ORDER BY fecha DESC, id DESC"
        ).fetchall()
        out = []
        for r in rows:
            d = _fila(r, _tareas_de(conn, r["id"]))
            if tipo in ("clase", "clases") and d.get("tipo") != "clase":
                continue
            # Llamadas = todo lo que no es Clase
            if tipo in ("llamada", "llamadas") and d.get("tipo") in ("clase", "nota"):
                continue
            if tipo in ("notas", "nota") and d.get("tipo") != "nota":
                continue
            if tipo in ("pendientes", "pendiente"):
                if not any(not t.get("hecha") for t in d["tareas"]):
                    continue
            if q:
                blob = " ".join([
                    d.get("titulo") or "",
                    d.get("resumen") or "",
                    d.get("mis_notas") or "",
                    d.get("fecha") or "",
                    json.dumps(d.get("transcripcion"), ensure_ascii=False),
                    " ".join(
                        f"{t.get('texto') or ''} {t.get('responsable') or ''}"
                        for t in d["tareas"]
                    ),
                ]).lower()
                if q not in blob:
                    continue
            out.append(d)
        return out


def obtener(lid, path=None):
    with conectar(path) as conn:
        row = conn.execute("SELECT * FROM llamadas WHERE id = ?", (int(lid),)).fetchone()
        if row is None:
            return None
        return _fila(row, _tareas_de(conn, lid))


def _parte_tarea(t):
    from flow_lexa.resumen import normalizar_responsable
    if isinstance(t, dict):
        texto = t.get("texto") or ""
        hecha = int(bool(t.get("hecha")))
        resp = normalizar_responsable(t.get("responsable") or "")
    else:
        texto, hecha, resp = str(t), 0, ""
    texto = str(texto).strip()
    return texto, hecha, resp


def guardar(titulo, fecha, duracion, resumen="", tareas=None, decisiones=None,
            transcripcion=None, audio_yo=None, audio_otra=None, plantilla=None,
            estado="", path=None, calidad=""):
    from flow_lexa.resumen import clave_plantilla
    titulo = (titulo or "").strip() or "Llamada"
    resumen = resumen if resumen is not None else ""
    plantilla = _plantilla_guardada(plantilla)
    estado = str(estado or "")
    dec = json.dumps(list(decisiones or []), ensure_ascii=False)
    trans = json.dumps(list(transcripcion or []), ensure_ascii=False)
    with conectar(path) as conn:
        cur = conn.execute(
            "INSERT INTO llamadas (titulo, fecha, duracion, resumen, decisiones, "
            "transcripcion, audio_yo, audio_otra, plantilla, estado, calidad) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titulo, fecha, int(duracion or 0), resumen, dec, trans,
             str(audio_yo) if audio_yo else None,
             str(audio_otra) if audio_otra else None,
             plantilla, estado, str(calidad or "")),
        )
        lid = cur.lastrowid
        for i, t in enumerate(tareas or []):
            texto, hecha, resp = _parte_tarea(t)
            if not texto:
                continue
            conn.execute(
                "INSERT INTO tareas_llamada "
                "(llamada_id, texto, hecha, orden, responsable) "
                "VALUES (?, ?, ?, ?, ?)",
                (lid, texto, hecha, i, resp),
            )
        conn.commit()
        return lid


def en_proceso(path=None):
    """Llamadas con estado transcribiendo/resumiendo, más reciente primero."""
    out = []
    for d in listar(path=path):
        if d.get("estado") in ("transcribiendo", "resumiendo"):
            out.append(d)
    return out


def en_proceso_ligero(path=None):
    """[(id, estado)] de llamadas transcribiendo/resumiendo, más reciente primero.

    Misma respuesta que `en_proceso` pero sin leer transcripciones ni tareas:
    la usa el tick de 400 ms de la ventana.
    """
    with conectar(path) as conn:
        rows = conn.execute(
            "SELECT id, estado FROM llamadas "
            "WHERE estado IN ('transcribiendo', 'resumiendo') "
            "ORDER BY fecha DESC, id DESC"
        ).fetchall()
    return [(r["id"], r["estado"] or "") for r in rows]


def firma_lista(path=None):
    """(cantidad, id máximo) de llamadas, sin cargar filas."""
    with conectar(path) as conn:
        r = conn.execute("SELECT COUNT(*), COALESCE(MAX(id), 0) FROM llamadas").fetchone()
    return (int(r[0]), int(r[1]))


def resumen_mes(hoy=None, path=None):
    """Conteo y minutos de llamadas del mes de `hoy`."""
    from flow_lexa.paths import hoy as fecha_hoy
    hoy = hoy or fecha_hoy()
    pref = hoy.isoformat()[:7]
    n = 0
    segs = 0
    for c in listar(path=path):
        if str(c.get("fecha") or "").startswith(pref):
            n += 1
            try:
                segs += int(c.get("duracion") or 0)
            except (TypeError, ValueError):
                pass
    return {
        "n": n,
        "segundos": segs,
        "minutos": int(round(segs / 60.0)) if segs else 0,
    }


def tareas_pendientes(n=12, path=None):
    """Tareas sin tildar de las llamadas más recientes, con responsable."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 12
    n = max(1, min(n, 50))
    out = []
    for c in listar(path=path):
        for t in c.get("tareas") or []:
            if t.get("hecha"):
                continue
            out.append({
                "id": t["id"],
                "texto": t.get("texto") or "",
                "responsable": t.get("responsable") or "",
                "llamada_id": c["id"],
                "llamada": c.get("titulo") or "",
                "fecha": c.get("fecha") or "",
            })
            if len(out) >= n:
                return out
    return out


def marcar_tarea(tid, hecha, path=None):
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas_llamada SET hecha = ?, hecha_en = ? WHERE id = ?",
            (1 if hecha else 0,
             datetime.datetime.now().isoformat(timespec="seconds") if hecha else "",
             int(tid)),
        )
        conn.commit()
        return cur.rowcount > 0


def agregar_tarea(lid, texto, hecha=False, path=None):
    """Suma una tarea al final de la lista de esa reunión. Devuelve su id, o None si no se pudo."""
    texto = " ".join(str(texto or "").split())
    if not texto:
        return None
    with conectar(path) as conn:
        if conn.execute("SELECT 1 FROM llamadas WHERE id = ?", (int(lid),)).fetchone() is None:
            return None
        orden = conn.execute("SELECT COALESCE(MAX(orden), -1) + 1 FROM tareas_llamada WHERE llamada_id = ?",
                             (int(lid),)).fetchone()[0]
        cur = conn.execute(
            "INSERT INTO tareas_llamada (llamada_id, texto, hecha, orden, responsable, hecha_en) "
            "VALUES (?, ?, ?, ?, '', ?)",
            (int(lid), texto, 1 if hecha else 0, orden,
             datetime.datetime.now().isoformat(timespec="seconds") if hecha else ""))
        conn.commit()
        return cur.lastrowid


def actualizar_tarea(tid, texto, path=None):
    texto = " ".join(str(texto or "").split())
    if not texto:
        return False
    with conectar(path) as conn:
        cur = conn.execute(
            "UPDATE tareas_llamada SET texto = ? WHERE id = ?", (texto, int(tid)),
        )
        conn.commit()
        return cur.rowcount > 0


def guardar_mis_notas(lid, texto, path=None):
    """Guarda las notas del usuario (autosave). No toca resumen ni audio."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET mis_notas = ? WHERE id = ?",
            (str(texto if texto is not None else ""), int(lid)),
        )
        conn.commit()
    return True


def actualizar_titulo(lid, titulo, path=None):
    """Renombra la nota. Conserva el resto."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    titulo = (titulo or "").strip() or "Llamada"
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET titulo = ? WHERE id = ?",
            (titulo, int(lid)),
        )
        conn.commit()
    return True


def actualizar_resumen(lid, titulo=None, resumen=None, tareas=None,
                       decisiones=None, plantilla=None, transcripcion=None,
                       estado=None, path=None, calidad=None):
    """Reemplaza resumen/tareas/decisiones. Conserva audio y transcripción."""
    from flow_lexa.resumen import clave_plantilla
    d = obtener(lid, path=path)
    if d is None:
        return False
    titulo = (titulo if titulo is not None else d.get("titulo") or "").strip() or "Llamada"
    resumen = d.get("resumen") or "" if resumen is None else resumen
    plantilla = _plantilla_guardada(plantilla if plantilla is not None else d.get("plantilla"))
    dec = json.dumps(list(decisiones if decisiones is not None else d.get("decisiones") or []),
                     ensure_ascii=False)
    estado_v = d.get("estado") or "" if estado is None else str(estado or "")
    campos = "titulo = ?, resumen = ?, decisiones = ?, plantilla = ?, estado = ?"
    vals = [titulo, resumen, dec, plantilla, estado_v]
    if transcripcion is not None:
        campos += ", transcripcion = ?"
        vals.append(json.dumps(list(transcripcion), ensure_ascii=False))
    if calidad is not None:
        campos += ", calidad = ?"
        vals.append(str(calidad or ""))
    vals.append(int(lid))
    with conectar(path) as conn:
        conn.execute(
            f"UPDATE llamadas SET {campos} WHERE id = ?",
            tuple(vals),
        )
        if tareas is not None:
            conn.execute("DELETE FROM tareas_llamada WHERE llamada_id = ?", (int(lid),))
            for i, t in enumerate(tareas or []):
                texto, hecha, resp = _parte_tarea(t)
                if not texto:
                    continue
                conn.execute(
                    "INSERT INTO tareas_llamada "
                    "(llamada_id, texto, hecha, orden, responsable) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (int(lid), texto, hecha, i, resp),
                )
        conn.commit()
    return True


def re_resumir(lid, plantilla=None, path=None, confirmar_usd=None, **_ignorar):
    """Vuelve a mandar SOLO el texto. No pisa el resumen si Anthropic falla.

    Lexa clasifica clase/llamada en el mismo llamado (plantilla se ignora).
    """
    from flow_lexa import calendario, resumen, transcribir
    d = obtener(lid, path=path)
    if d is None:
        return {"ok": False, "motivo": tx.NO_ENCONTRE_LLAMADA, "llamada": None}
    _ = plantilla  # compat; el tipo lo detecta resumen.resumir
    from flow_lexa import diccionario
    # Diccionario personal también en grabaciones viejas: se corrige la transcripción guardada.
    pares = diccionario.pares_activos()
    segs = diccionario.aplicar_segmentos(d.get("transcripcion") or [], pares)
    texto = transcribir.como_texto(segs)
    datos = resumen.resumir(
        texto,
        marcas=d.get("marcas") or [],
        confirmar_usd=confirmar_usd,
        mis_notas=d.get("mis_notas") or "",
        vocabulario=diccionario.vocabulario(pares),
    )
    if not datos.get("ok"):
        return {"ok": False, "motivo": datos.get("resumen") or "", "llamada": d}
    cal = calendario.titulo_para(d.get("fecha"))
    titulo = cal or datos.get("titulo") or d.get("titulo") or "Llamada"
    plantilla_ok = datos.get("plantilla") or resumen.plantilla_de_tipo(
        datos.get("tipo")
    )
    actualizar_resumen(
        lid,
        titulo=titulo,
        resumen=datos.get("resumen") or "",
        tareas=datos.get("tareas") or [],
        decisiones=datos.get("decisiones") or [],
        plantilla=plantilla_ok,
        transcripcion=segs,
        calidad=datos.get("calidad") or "",
        estado="",
        path=path,
    )
    return {"ok": True, "motivo": "", "llamada": obtener(lid, path=path)}


def _escribir_preguntas(lid, lista, path=None):
    with conectar(path) as conn:
        conn.execute("UPDATE llamadas SET preguntas = ? WHERE id = ?",
                     (json.dumps(lista, ensure_ascii=False), int(lid)))
        conn.commit()


def agregar_pregunta(lid, r, path=None):
    """Guarda una respuesta de preguntas.preguntar() con la grabación. Devuelve la entrada o None."""
    d = obtener(lid, path=path)
    if d is None or not (r or {}).get("ok"):
        return None
    lista = d["preguntas"]
    e = {
        "id": max([p["id"] for p in lista] or [0]) + 1,
        "pregunta": r.get("pregunta") or "", "estado": r.get("estado") or "no_dice",
        "respuesta": r.get("respuesta") or "", "cita": r.get("cita") or "",
        "quien": r.get("quien") or "", "t": float(r.get("t") or 0),
        "fecha": datetime.datetime.now().isoformat(timespec="seconds"),
        "recortada": bool(r.get("recortada")),
    }
    _escribir_preguntas(lid, (lista + [e])[-MAX_PREGUNTAS:], path=path)
    return e


def borrar_pregunta(lid, pid, path=None):
    """Borra una pregunta con su respuesta. True si estaba."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    resto = [p for p in d["preguntas"] if p["id"] != int(pid)]
    if len(resto) == len(d["preguntas"]):
        return False
    _escribir_preguntas(lid, resto, path=path)
    return True


def borrar_preguntas(lid, path=None):
    d = obtener(lid, path=path)
    if d is None:
        return False
    _escribir_preguntas(lid, [], path=path)
    return True


def reponer_preguntas(lid, antes, path=None):
    """Deshace un borrado: vuelve a poner las de `antes` que falten, sin pisar las que se hayan
    sumado después. True si la grabación sigue estando."""
    d = obtener(lid, path=path)
    if d is None:
        return False
    lista = list(d["preguntas"])
    marca = lambda p: (p.get("fecha") or "", p.get("pregunta") or "", p.get("cita") or "")
    hay = {marca(p) for p in lista}
    usados = {p["id"] for p in lista}
    for p in _preguntas_de(antes):
        if marca(p) in hay:
            continue
        if p["id"] in usados:
            p["id"] = max(usados) + 1
        usados.add(p["id"])
        hay.add(marca(p))
        lista.append(p)
    lista.sort(key=lambda p: (p.get("fecha") or "", p["id"]))
    _escribir_preguntas(lid, lista[-MAX_PREGUNTAS:], path=path)
    return True


# --- Quién habla: poner nombre, unir y volver a separar las voces -----------------------------------

def _foto_voces(d, conn):
    """Lo que cambia al renombrar o separar voces, para poder deshacer."""
    return {
        "transcripcion": d.get("transcripcion") or [],
        "resumen": d.get("resumen") or "",
        "decisiones": list(d.get("decisiones") or []),
        "preguntas": list(d.get("preguntas") or []),
        "tareas": [(r["id"], r["texto"], r["responsable"] or "") for r in conn.execute(
            "SELECT id, texto, responsable FROM tareas_llamada WHERE llamada_id = ?", (int(d["id"]),))],
    }


def renombrar_hablante(lid, viejo, nuevo, path=None):
    """Le pone nombre a una voz de la grabación. Si `nuevo` ya es otra voz, las une (son la misma persona).

    El cambio llega a todo lo que nombra a esa persona: transcripción, responsables de tareas, citas
    de las preguntas y, como palabra entera, el texto del resumen, las decisiones y las tareas. Así el
    seguimiento, las preguntas y lo que se exporte salen con el nombre nuevo. No llama a la IA.
    Devuelve {"ok", "motivo", "nombre", "unidas", "antes"}; `antes` es para reponer_hablantes().
    """
    from flow_lexa import hablantes
    from flow_lexa.resumen import normalizar_responsable
    d = obtener(lid, path=path)
    if d is None:
        return {"ok": False, "motivo": "no_esta"}
    viejo = " ".join(str(viejo or "").split())
    nuevo = hablantes.limpiar_nombre(nuevo)
    if not nuevo:
        return {"ok": False, "motivo": "vacio"}
    nombres = hablantes.nombres_de(d["transcripcion"])
    norm = hablantes._norm
    if norm(viejo) not in [norm(n) for n in nombres]:
        return {"ok": False, "motivo": "no_esta"}
    viejo = next(n for n in nombres if norm(n) == norm(viejo))
    otra = next((n for n in nombres if norm(n) == norm(nuevo) and norm(n) != norm(viejo)), None)
    if otra is not None:
        nuevo = otra                      # unir: se usa el nombre tal como ya está escrito
    if nuevo == viejo:
        return {"ok": False, "motivo": "igual"}
    segs, _n = hablantes.renombrar_en_segs(d["transcripcion"], viejo, nuevo)
    en_texto = lambda t: hablantes.renombrar_en_texto(t, viejo, nuevo)
    with conectar(path) as conn:
        antes = _foto_voces(d, conn)
        preguntas = [dict(p, quien=nuevo) if norm(p.get("quien")) == norm(viejo) else p for p in d["preguntas"]]
        conn.execute(
            "UPDATE llamadas SET transcripcion = ?, resumen = ?, decisiones = ?, preguntas = ? WHERE id = ?",
            (json.dumps(segs, ensure_ascii=False), en_texto(d.get("resumen") or ""),
             json.dumps([en_texto(x) for x in d.get("decisiones") or []], ensure_ascii=False),
             json.dumps(preguntas, ensure_ascii=False), int(lid)))
        for tid, texto, resp in antes["tareas"]:
            resp2 = nuevo if norm(normalizar_responsable(resp)) == norm(viejo) else en_texto(resp)
            texto2 = en_texto(texto)
            if (texto2, resp2) != (texto, resp):
                conn.execute("UPDATE tareas_llamada SET texto = ?, responsable = ? WHERE id = ?",
                             (texto2, resp2[:hablantes.NOMBRE_MAX], tid))
        conn.commit()
    _nota_local_callada(lid, path)
    return {"ok": True, "motivo": "", "nombre": nuevo, "viejo": viejo, "unidas": otra is not None, "antes": antes}


def reponer_hablantes(lid, antes, path=None):
    """Deshace renombrar_hablante() o separar_voces(): vuelve a dejar lo de `antes`. Las tareas se
    reponen por id (las que se hayan borrado mientras tanto no vuelven; lo tildado no se toca)."""
    if not isinstance(antes, dict) or obtener(lid, path=path) is None:
        return False
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET transcripcion = ?, resumen = ?, decisiones = ?, preguntas = ? WHERE id = ?",
            (json.dumps(antes.get("transcripcion") or [], ensure_ascii=False), antes.get("resumen") or "",
             json.dumps(antes.get("decisiones") or [], ensure_ascii=False),
             json.dumps(antes.get("preguntas") or [], ensure_ascii=False), int(lid)))
        for tid, texto, resp in antes.get("tareas") or []:
            conn.execute("UPDATE tareas_llamada SET texto = ?, responsable = ? WHERE id = ? AND llamada_id = ?",
                         (texto, resp, int(tid), int(lid)))
        conn.commit()
    _nota_local_callada(lid, path)
    return True


def _nota_local_callada(lid, path=None):
    """nota.md (al lado del audio) con los nombres de ahora, si ya existía. Nunca rompe."""
    try:
        d = obtener(lid, path=path)
        carpeta = _dir_audio(d) if d else None
        if carpeta is not None and (carpeta / "nota.md").is_file():
            guardar_nota_local(lid, path=path)
    except Exception:
        pass


def _tramo_seg(s):
    """(inicio, fin) de un segmento. Los de antes no guardan el fin: eran tramos de 30 s por pista."""
    t = float(s.get("t") or 0)
    try:
        if s.get("fin") is not None and float(s["fin"]) > t:
            return t, float(s["fin"])
    except (TypeError, ValueError):
        pass
    return t, t + 30.0


def heredar_nombres(viejos, nuevos):
    """Al volver a separar las voces, la voz nueva que dice lo que decía una voz con nombre propio se
    queda con ese nombre. Se compara por lo dicho en el mismo momento (las mismas palabras), porque en
    las grabaciones de antes los tiempos son gruesos. Devuelve una copia; no modifica lo que recibe."""
    from flow_lexa import hablantes
    nuevos = list(nuevos or [])
    viejos = [s for s in viejos or [] if isinstance(s, dict) and str(s.get("texto") or "").strip()]
    if not any(not hablantes.es_generico(n) for n in hablantes.nombres_de(viejos)):
        return nuevos
    palabras = lambda s: hablantes.plegar(str(s.get("texto") or "")).split()
    tramos_v = [(*_tramo_seg(s), str(s.get("quien") or ""), set(palabras(s))) for s in viejos]
    comun = {}
    for s in nuevos:
        a, b = _tramo_seg(s)
        q, pal = str(s.get("quien") or ""), palabras(s)
        for va, vb, vq, vpal in tramos_v:
            if vb <= a or va >= b:
                continue
            n = sum(1 for w in pal if w in vpal)
            if n:
                comun[(q, vq)] = comun.get((q, vq), 0) + n
    total_n = {}
    for (q, _vq), x in comun.items():
        total_n[q] = total_n.get(q, 0) + x
    cambio, dados, usados = {}, set(), set()
    for (q, vq), x in sorted(comun.items(), key=lambda kv: -kv[1]):
        if q in dados or vq in usados:
            continue
        dados.add(q)
        usados.add(vq)
        if not hablantes.es_generico(vq) and vq != q and 2 * x >= total_n.get(q, 0):
            cambio[q] = vq
    return [dict(s, quien=cambio[s["quien"]]) if s.get("quien") in cambio else s for s in nuevos]


def se_puede_separar(d):
    """'' si a esta grabación se le pueden separar las voces ahora; si no, el motivo:
    'sin_audio' | 'en_proceso' | 'sin_motor' | 'sin_modelo' (este último se arregla bajándolo)."""
    from flow_lexa import voces
    if not d or (d.get("estado") or "") in ("transcribiendo", "resumiendo", "interrumpida"):
        return "en_proceso"
    if not any(d.get(k) and Path(d[k]).is_file() for k in ("audio_yo", "audio_otra")):
        return "sin_audio"
    est = voces.modelo_estado()
    return "" if est == "ok" else est


def separar_voces(lid, path=None, transcribir_fn=None):
    """Vuelve a escuchar el audio EN LOCAL y separa las voces de cada pista. A pedido, nunca sola.

    No llama a la IA: el resumen, las tareas y las preguntas quedan como están (las citas se vuelven
    a verificar solas al mostrarlas). Los nombres propios que ya había se conservan. Si no sale nada
    mejor (falla, no hay voz) no cambia nada. Devuelve {"ok", "motivo", "voces": n, "antes"}.
    """
    from flow_lexa import hablantes, transcribir
    d = obtener(lid, path=path)
    if d is None:
        return {"ok": False, "motivo": "no_esta"}
    motivo = se_puede_separar(d) if transcribir_fn is None else ""
    if motivo:
        return {"ok": False, "motivo": motivo}
    yo, otra = d.get("audio_yo"), d.get("audio_otra")
    habia = [a for a in (yo, otra) if a and Path(a).is_file()]
    try:
        if transcribir_fn is not None:
            segs = transcribir_fn(yo, otra)
        elif yo and otra and Path(yo).is_file() and Path(otra).is_file() and str(yo) != str(otra):
            from flow_lexa.grabador import pistas_identicas
            if pistas_identicas(yo, otra):
                segs = transcribir.intercalar(transcribir.transcribir_pista(yo, transcribir.YO, lid=lid))
            else:
                segs = transcribir.transcribir_llamada(yo, otra, lid=lid)
        else:
            unica = yo if yo and Path(yo).is_file() else otra
            segs = transcribir.intercalar(transcribir.transcribir_pista(
                unica, transcribir.YO if unica == yo else transcribir.OTRA, lid=lid))
    except Exception as e:
        return {"ok": False, "motivo": "falla", "error": str(e)}
    finally:
        transcribir.borrar_progreso()
    if not segs:
        return {"ok": False, "motivo": "sin_voz"}
    # Separar tarda minutos: releer lo guardado ahora, para no pisar un nombre puesto mientras tanto
    # ni guardar una transcripción a medias si el audio se borró en el camino.
    d2 = obtener(lid, path=path)
    if d2 is None:
        return {"ok": False, "motivo": "no_esta"}
    if any(not Path(a).is_file() for a in habia):
        return {"ok": False, "motivo": "sin_audio"}
    if (d2.get("audio_yo") or None) != (yo or None) or (d2.get("audio_otra") or None) != (otra or None):
        return {"ok": False, "motivo": "sin_audio"}
    segs = heredar_nombres(d2["transcripcion"], segs)
    with conectar(path) as conn:
        antes = _foto_voces(d2, conn)
        conn.execute("UPDATE llamadas SET transcripcion = ? WHERE id = ?",
                     (json.dumps(segs, ensure_ascii=False), int(lid)))
        conn.commit()
    _nota_local_callada(lid, path)
    return {"ok": True, "motivo": "", "voces": len(hablantes.nombres_de(segs)), "antes": antes}


def borrar(lid, path=None):
    """Borrado suave: mueve audio a la papelera y saca la fila. True si existía."""
    from flow_lexa.papelera import tirar_llamada
    return tirar_llamada(lid, path=path) is not None


def _slug(titulo):
    s = re.sub(r"[^\w\s-]", "", (titulo or "").lower(), flags=re.UNICODE)
    s = re.sub(r"[-\s]+", "-", s).strip("-")
    return (s[:60] or "llamada")


def _linea_tarea(t):
    marca = "x" if t.get("hecha") else " "
    texto = t.get("texto") or ""
    resp = (t.get("responsable") or "").strip()
    if resp:
        return f"- [{marca}] {texto} · {resp}"
    return f"- [{marca}] {texto}"


def _nota(d, con_transcripcion=False):
    lineas = [f"# {d['titulo']}", ""]
    meta = d.get("fecha") or ""
    if d.get("duracion"):
        meta = f"{meta} · {formatear_duracion(d['duracion'])}".strip(" ·")
    plantilla = d.get("plantilla") or ""
    if plantilla:
        from flow_lexa.resumen import etiqueta_plantilla
        meta = f"{meta} · {etiqueta_plantilla(plantilla)}".strip(" ·")
    if meta:
        lineas += [meta, ""]
    mis = (d.get("mis_notas") or "").strip()
    if mis:
        lineas += ["## Mis notas", mis, ""]
    lineas += ["## Resumen", d.get("resumen") or "(sin resumen)", ""]
    lineas.append("## Tareas")
    if d["tareas"]:
        for t in d["tareas"]:
            lineas.append(_linea_tarea(t))
    else:
        lineas.append("- (ninguna)")
    lineas.append("")
    if d.get("decisiones"):
        lineas.append("## Decisiones")
        for x in d["decisiones"]:
            lineas.append(f"- {x}")
        lineas.append("")
    if con_transcripcion:
        from flow_lexa.hablantes import transcripcion_md
        lineas.append("## Transcripción")
        segs = d.get("transcripcion") or []
        md = transcripcion_md(segs).rstrip()
        lineas.append(md)
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


_RESP_GENERICO = re.compile(r"^(otra persona|other person|speaker|hablante)\b", re.I)


def _resumen_plano(md):
    """Primer párrafo del resumen, sin títulos ni marcas de formato."""
    parrafo = []
    for linea in str(md or "").splitlines():
        l = linea.strip()
        if l.startswith("#"):
            if parrafo:
                break
            continue
        if not l:
            if parrafo:
                break
            continue
        if l.startswith(("- ", "* ")) and not parrafo:
            continue
        parrafo.append(l)
    return re.sub(r"[*_`]+", "", " ".join(parrafo)).strip()


def mensaje_seguimiento(lid, path=None):
    """Mensaje para mandar después de la llamada: lo acordado y las tareas pendientes.

    Se arma acá, con lo que ya está guardado: no llama a la IA ni manda nada. Devuelve
    {asunto, cuerpo} o None si la llamada no tiene resumen, decisiones ni tareas.
    """
    from flow_lexa import textos as tx
    from flow_lexa.resumen import AVISO_SIN_VOZ
    d = obtener(lid, path=path)
    if d is None:
        return None
    titulo = (d.get("titulo") or "").strip() or tx.SEGUIMIENTO_BTN
    acordado = [str(x).strip() for x in d.get("decisiones") or [] if str(x).strip()]
    tareas = [t for t in d.get("tareas") or [] if (t.get("texto") or "").strip() and not t.get("hecha")]
    res = (d.get("resumen") or "").strip()
    # Sin transcripción, lo guardado como «resumen» es un aviso («no se oyó voz», «falta el modelo»), no un resumen.
    plano = "" if res == AVISO_SIN_VOZ or not d.get("transcripcion") else _resumen_plano(res)
    if not (acordado or tareas or plano):
        return None
    lineas = [tx.SEGUIMIENTO_SALUDO, "", tx.SEGUIMIENTO_INTRO.format(titulo=titulo)]
    if plano:
        lineas += ["", plano]
    if acordado:
        lineas += ["", tx.SEGUIMIENTO_ACORDADO] + [f"- {x}" for x in acordado]
    if tareas:
        lineas += ["", tx.SEGUIMIENTO_TAREAS]
        for t in tareas:
            resp = (t.get("responsable") or "").strip()
            if resp and not _RESP_GENERICO.match(resp):
                lineas.append(f"- {t['texto'].strip()} ({resp})")
            else:
                lineas.append(f"- {t['texto'].strip()}")
    lineas += ["", tx.SEGUIMIENTO_CIERRE, "", tx.SEGUIMIENTO_FIRMA]
    return {"asunto": tx.SEGUIMIENTO_ASUNTO.format(titulo=titulo), "cuerpo": "\n".join(lineas)}


def enlace_mail(asunto, cuerpo):
    """mailto: sin destinatario: abre un mensaje nuevo en el programa de mail. No envía nada."""
    from urllib.parse import quote
    return f"mailto:?subject={quote(asunto or '')}&body={quote((cuerpo or '').replace(chr(10), chr(13) + chr(10)))}"


def nota_cerebro(lid, path=None):
    """Markdown corto: título, resumen, tareas, decisiones. SIN transcripción."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    return _nota(d, con_transcripcion=False)


def nota_completa(lid, path=None):
    """Resumen arriba, transcripción abajo. Para nota.md junto al audio."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    return _nota(d, con_transcripcion=True)


def _dir_audio(d):
    for clave in ("audio_yo", "audio_otra"):
        p = d.get(clave)
        if p:
            return Path(p).parent
    return None


def _escribir_md(destino, texto):
    exigir_escritura_ok(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, destino)
    try:
        os.chmod(destino, 0o600)
    except OSError:
        pass
    return destino


def guardar_nota_local(lid, path=None):
    """Escribe nota.md al lado de los WAV. None si no hay carpeta de audio."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    carpeta = _dir_audio(d)
    if carpeta is None:
        return None
    texto = nota_completa(lid, path=path)
    return _escribir_md(carpeta / "nota.md", texto)


def _en_inbox(p, inbox=None):
    try:
        dest = Path(p).resolve()
        raiz = Path(inbox) if inbox else cerebro_dir()
        if raiz is None:
            return False
        raiz = raiz.resolve()
    except OSError:
        return False
    try:
        dest.relative_to(raiz)
    except ValueError:
        return False
    return dest.suffix.lower() == ".md" and dest.parent == raiz


def marcar_cerebro(lid, archivo, fecha=None, path=None):
    with conectar(path) as conn:
        conn.execute(
            "UPDATE llamadas SET cerebro_path = ?, cerebro_fecha = ? WHERE id = ?",
            (
                str(archivo) if archivo else None,
                str(fecha) if fecha else None,
                int(lid),
            ),
        )
        conn.commit()
    return True


def estado_cerebro(lid, path=None):
    """Si el .md sigue en Inbox: enviado. Si el archivo ya no existe: estado limpio."""
    d = obtener(lid, path=path)
    if d is None:
        return {"enviado": False, "path": None, "fecha": "", "llamada": None}
    bruto = (d.get("cerebro_path") or "").strip()
    if not bruto:
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    p = Path(bruto)
    inbox = cerebro_dir()
    if inbox is None:
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    if (not p.is_file()) or p.is_symlink() or (not _en_inbox(p, inbox)):
        marcar_cerebro(lid, None, None, path=path)
        d = obtener(lid, path=path)
        return {"enviado": False, "path": None, "fecha": "", "llamada": d}
    return {
        "enviado": True,
        "path": p,
        "fecha": d.get("cerebro_fecha") or "",
        "llamada": d,
    }


def enviar_cerebro(lid, dest=None, path=None, actualizar=False):
    """Escribe .md SOLO en Inbox (sin transcripción). Reusa el mismo archivo."""
    d = obtener(lid, path=path)
    if d is None:
        return None
    texto = nota_cerebro(lid, path=path)
    carpeta = Path(dest) if dest else cerebro_dir()
    if carpeta is None:
        return None
    if carpeta.name != "Inbox":
        carpeta = cerebro_dir()
    exigir_escritura_ok(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(carpeta, 0o700)
    except OSError:
        pass
    est = estado_cerebro(lid, path=path)
    destino = est.get("path") if (actualizar or est.get("enviado")) else None
    if destino is not None:
        destino = Path(destino)
        if not _en_inbox(destino, carpeta):
            destino = None
    if destino is None:
        fecha = str(d.get("fecha") or "")[:10] or "llamada"
        nombre = f"{fecha}-{_slug(d['titulo'])}.md"
        destino = carpeta / nombre
        n = 2
        while destino.exists():
            destino = carpeta / f"{fecha}-{_slug(d['titulo'])}-{n}.md"
            n += 1
    _escribir_md(destino, texto)
    from flow_lexa.cerebro import ahora as cerebro_ahora
    marcar_cerebro(lid, destino, cerebro_ahora().strftime("%Y-%m-%d %H:%M"), path=path)
    try:
        guardar_nota_local(lid, path=path)
    except (OSError, RuntimeError):
        pass
    return destino


def quitar_cerebro(lid, path=None, ahora=None):
    """Mueve la nota a la papelera de flow-lexa. No borra definitivo."""
    est = estado_cerebro(lid, path=path)
    if not est.get("enviado") or est.get("path") is None:
        return None
    from flow_lexa.papelera import tirar_nota
    pid = tirar_nota(est["path"], ahora=ahora, db_path=path)
    marcar_cerebro(lid, None, None, path=path)
    return pid


