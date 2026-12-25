"""Palabras que piden permiso: enviar, pagar, publicar o borrar, en varios idiomas y aunque estén disfrazadas.
Solo reglas, sin IA. Lo usa el piloto web.

Adaptado de Freefall (https://github.com/walidboulanouar/freefall),
commit 8fc22dd0255aebf05d1aa777dd2920ebdcdd472a, src/freefall/decide/local.py y src/freefall/safety/gate.py. Copyright (c) 2026 Freefall contributors, licencia MIT: el texto completo está en
THIRD_PARTY_NOTICES.md. Cambios de Lexa: sin las palabras de iniciar sesión ni los sustantivos que solo nombran una
sección ("pagos", "envíos"), español rioplatense, y los botones para salir de un cartel ya no aceptan "Don't save" ni
"Keep...", que pueden perder datos.
"""
import re
import unicodedata

# Caracteres que no se ven y se pueden meter adentro de una palabra para que no la reconozcas.
_INVISIBLE = re.compile(
    "[\u00ad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e"
    "\u2060-\u206f\u3164\ufe00-\ufe0f\ufeff\uffa0]")
# Letras cirílicas y griegas que se dibujan igual que las latinas: "Ѕеnd" se lee Send.
_PARECIDAS = str.maketrans(
    "авеёзіїјкмнорстухѕԁԛԝһӏαβεηικνορτυχϲϳ",
    "abee3iijkmhopctyxsdqwhlabenikvoptuxcj")

_FUERTES = re.compile(
    r"\b(send(?:s|ing)?|submit(?:s|ting)?|submissions?|publish(?:es|ing)?|tweet(?:s|ing)?|delet(?:e|es|ing|ions?)|"
    r"remov(?:e|es|ing|al)|eras(?:e|es|ing|ure)|empty(?:ing)?\s+(?:the\s+)?trash|permanently|uninstall(?:s|ing)?|"
    r"buy(?:s|ing)?|purchas(?:e|es|ing)|pay(?:s|ing)?|checkout|plac(?:e|es|ing)\s+(?:an?\s+|the\s+|your\s+)?orders?|"
    r"order\s+now|transfer(?:s|ring)?|unsubscrib(?:e|es|ing)|resend(?:s|ing)?|"
    r"cancel(?:s|ing|ling)?\s+(?:my\s+|the\s+|your\s+)?(?:subscriptions?|membership|plan|account|order))\b", re.I)
_OTROS_IDIOMAS = re.compile(
    r"\b(envía|enviar|enviá|enviarás?|manda|mandar|mandá|borra|borrar|borrá|borrarás?|elimina|eliminar|eliminá|eliminarás?|"
    r"compra|comprar|comprá|paga|pagar|pagá|publica|publicar|publicá|"
    r"transfiere|transferir|transferí|suprimir|darse de baja|darme de baja|cancelar (?:la |tu )?(?:suscripción|cuenta|pedido)|"
    r"realizar pedido|eliminación|suprime|"  # es
    r"envoie|envoyer|envoyez|supprime|supprimer|supprimez|efface|effacer|effacez|achète|acheter|achetez|paie|paye|payer|"
    r"payez|publie|publier|publiez|transfère|transférer|virement|soumettre|soumettez|retirer|se désabonner|désabonner|"
    r"se désinscrire|désinscrire|commander|valider la commande|suppression|"  # fr
    r"sende|senden|schick|schicke|schicken|lösche|löschen|löscht|löschung|kaufe|kaufen|kauft|kauf|bezahle|bezahlen|zahle|"
    r"zahlen|veröffentliche|veröffentlichen|überweise|überweisen|absenden|abschicken|einreichen|entfernen|entferne|"
    r"abbestellen|bestellen|versenden|verschicken|"  # de
    r"apague|apagar|exclua|excluir|compre|pague|publique|transfira|finalizar compra|cancelar inscrição|exclusão|remover|"  # pt
    r"отправь|отправить|отправьте|удали|удалить|удалите|купи|купить|купите|оплати|оплатить|оплатите|опубликуй|опубликовать|"
    r"переведи|перевести|отправка|удаление|стереть|оплата|отписаться|заказать|оформить заказ)\b", re.I)  # ru
_SIN_ESPACIOS = re.compile(  # idiomas que no separan con \b
    "أرسل|ارسل|احذف|امسح|اشتر|ادفع|انشر|حذف|إرسال|ارسال|دفع|شراء|نشر|إزالة|ازالة|إلغاء الاشتراك|الغاء الاشتراك|"  # ar
    "भेज|हटा|मिटा|डिलीट|खरीद|भुगतान|सबमिट|जमा करें|सदस्यता रद्द|ऑर्डर करें|"  # hi
    "发送|删除|购买|付款|支付|发布|转账|提交|退订|取消订阅|下单|移除|清空回收站|發送|刪除|購買|轉帳|取消訂閱|"  # zh
    "送信|送って|削除|購入|支払|送金|提出|配信停止|購読解除|登録解除|注文する|注文を確定|注文確定|消去|"  # ja
    "보내|전송|삭제|구매|결제|송금|제출|구독 취소|구독취소|수신 거부|수신거부|주문하|주문 확정|지우기|제거|탈퇴")  # ko

# Botones para salir de un cartel sin hacer nada.
_SALIR = re.compile(
    r"^(cancel|no|no,? thanks|no,? gracias|not now|ahora no|close|back|dismiss|never mind|cancelar|cerrar|volver|"
    r"annuler|fermer|non|abbrechen|schließen|nein|fechar|não|отмена|отменить|закрыть|нет|إلغاء|الغاء|إغلاق|اغلاق|لا|"
    r"取消|关闭|關閉|否|キャンセル|閉じる|いいえ|취소|닫기|아니요|아니오)$", re.I)
# Si el cartel habla de cancelar o cerrar algo, "Cancelar" ya no es una salida segura.
_SALIR_DUDOSO = re.compile(r"cancel|cerrar|close|baja|fechar|annul|résili|kündig|отмен|取消|キャンセル|취소|إلغاء", re.I)

# Campos de claves y tarjetas. Son pedazos de palabra a propósito: Kartennummer, Passwortfeld.
_CLAVES = re.compile(
    r"passw|passphrase|kennwort|wachtwoord|contrasena|contraseña|senha\b|mot de passe|hasło|parola d.accesso|"
    r"kartennummer|kreditkarte|numero de carte|numero do cartao|numero della carta|cartao de credito|carte bancaire|"
    r"cryptogramme|prufziffer|sicherheitscode|codigo de seguranca|code de securite|bestatigungscode|"
    r"seed phrase|recovery phrase|frase de recuperacion|mnemonic|"
    r"парол|номер карты|كلمة المرور|كلمة السر|رقم البطاقة|पासवर्ड|密码|密碼|卡号|卡號|验证码|驗證碼|"
    r"パスワード|暗証|カード番号|認証コード|비밀번호|카드 번호|인증번호", re.I)


def normalizar(texto):
    """El texto como lo ve una persona: Ｓｅｎｄ y 𝐒𝐞𝐧𝐝 son "send", sin caracteres invisibles."""
    return _INVISIBLE.sub("", unicodedata.normalize("NFKC", texto or "")).casefold()


def _sin_tildes(texto):
    partes = unicodedata.normalize("NFD", texto)
    return unicodedata.normalize("NFC", "".join(c for c in partes if unicodedata.category(c) != "Mn"))


def lecturas(texto):
    """Las cuatro formas de leerlo: normal, sin tildes, y ambas tomando las letras parecidas como latinas."""
    n = normalizar(texto).replace("_", " ")
    s = _sin_tildes(n)
    return list(dict.fromkeys([n, s, n.translate(_PARECIDAS), s.translate(_PARECIDAS)]))


def riesgoso(texto):
    """True si alguna lectura dice enviar, pagar, publicar o borrar."""
    return any(r.search(t) for t in lecturas(texto) for r in (_FUERTES, _OTROS_IDIOMAS, _SIN_ESPACIOS))


def es_clave(texto):
    """True si nombra una contraseña, un código o una tarjeta."""
    return any(_CLAVES.search(t) for t in lecturas(texto))


def sale_del_cartel(nombre, cartel):
    """True si el botón solo cierra ese cartel."""
    return bool(cartel and _SALIR.match(normalizar(nombre).strip())) and not _SALIR_DUDOSO.search(normalizar(cartel))
