"""Kelime listesi yöntemi: MedGemma'nın karşısına koyduğumuz basit, yapay zekâsız yöntem.

Metni küçük harfe çevirip Türkçe karakterleri sadeleştirir (ş->s, ı->i), sonra her
belirtiyi kelime kökleriyle arar. Olumsuzluk ve süre için de basit kurallar vardır.
"""
import re

# Belirti kodu -> aranan kalıplar (Türkçe karaktersiz, küçük harf)
BELIRTILER = {
    "halsizlik": [r"halsiz", r"yorgun", r"bitkin", r"takatsiz", r"kuvvetsiz"],
    "cok_su_icme": [r"cok su ic", r"surekli su ic", r"cok susu", r"susuyorum", r"susuzluk"],
    "agiz_kurulugu": [r"agz\w* kuru", r"agiz kuru"],
    "sik_idrara_cikma": [r"sik (sik )?(idrar|tuvalet|cis)", r"sik iser"],
    "gece_idrara_kalkma": [r"gece\w* (\w+ ){0,3}(tuvalet|idrar)"],
    "idrarda_yanma": [r"idrar\w* (\w+ ){0,2}yan"],
    "cok_acikma": [r"cok acik", r"surekli acik", r"surekli ac\b"],
    "istahsizlik": [r"istahsiz", r"istah\w* (yok|kapan|kesil|azal)"],
    "kilo_kaybi": [r"kilo (ver|kayb)", r"zayifla"],
    "kilo_alma": [r"kilo al"],
    "bas_agrisi": [r"bas\w* (cok )?agr"],
    "bas_donmesi": [r"bas\w* (cok )?don"],
    "bayilma": [r"bayil"],
    "bulanik_gorme": [r"bulanik", r"bulaniyor gor", r"gozum bulan"],
    "carpinti": [r"carpinti", r"kalb\w* (\w+ )?(carp|hizli at)"],
    "gogus_agrisi": [r"gogs\w* (\w+ )?(agr|sikis)", r"gogus agri"],
    "nefes_darligi": [r"nefes\w* (dar|al|yet|kes)", r"tikan"],
    "oksuruk": [r"oksur"],
    "balgam": [r"balgam"],
    "bogaz_agrisi": [r"bogaz\w* (\w+ )?agr"],
    "ates": [r"ates"],
    "usume": [r"usu(yor|me)", r"titre"],
    "gece_terlemesi": [r"gece\w* (\w+ ){0,2}terl"],
    "bulanti": [r"bulanti", r"mide\w* bulan"],
    "kusma": [r"kus(uyor|tum|ma)"],
    "karin_agrisi": [r"karn\w* (\w+ )?agr", r"karin agri"],
    "mide_yanmasi": [r"mide\w* (\w+ )?(yan|eksi)"],
    "siskinlik": [r"siskin", r"gaz\w* var"],
    "ishal": [r"ishal"],
    "kabizlik": [r"kabiz"],
    "bacak_sismesi": [r"(ayak|ayag|bacak|bacag|bilek|bileg)\w* (\w+ )?sis"],
    "uyusma": [r"uyus", r"karincalan"],
    "eklem_agrisi": [r"eklem\w* (\w+ )?agr", r"diz\w* (\w+ )?agr"],
    "kas_agrisi": [r"kas\w* (\w+ )?agr", r"kas agri"],
    "bel_sirt_agrisi": [r"(bel|sirt)\w* (\w+ )?agr"],
    "kasinti": [r"kasin"],
    "sac_dokulmesi": [r"sac\w* (\w+ )?dokul"],
    "uykusuzluk": [r"uykusuz", r"uyuyam"],
}
ADLAR = list(BELIRTILER)

SAYI = {"bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7,
        "sekiz": 8, "dokuz": 9, "on": 10, "on bes": 15, "yirmi": 20, "yarim": 0.5,
        "bir bucuk": 1.5, "iki bucuk": 2.5}
BIRIM = {"gun": 1, "hafta": 7, "ay": 30, "yil": 365, "sene": 365}
_S = r"(\d+|" + "|".join(sorted(SAYI, key=len, reverse=True)) + r")"
SURE = re.compile(rf"\b{_S}(?:\s*(?:-|ila)?\s*{_S})?\s*(gun|hafta|ay|yil|sene)(?:dir|dur|lardir|den beri|dan beri|tir|\b)")
OLUMSUZ = re.compile(r"\b(yok|degil|olmadi|olmuyor|yoktu)\b|\w+(miyor|muyor|madim|medim)\b")


def sadelestir(s):
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return s.translate(str.maketrans("çğıöşüâî", "cgiosuai"))


def _sayi(x):
    return float(x) if x.isdigit() else SAYI[x]


def sure_bul(parca):
    """Parçadaki ilk süreyi gün olarak verir, yoksa None."""
    if re.search(r"\bdun(den)?\b", parca):
        return 1
    m = SURE.search(parca)
    if not m:
        return None
    a = _sayi(m[1]); b = _sayi(m[2]) if m[2] else a
    return (a + b) / 2 * BIRIM[m[3]]


def cikar(metin):
    """Metinden [{'belirti','durum','sure_gun'}] listesi çıkarır."""
    sonuc = {}
    for cumle in re.split(r"[.!?;\n]+", sadelestir(metin)):
        cumle_suresi = sure_bul(cumle)
        for parca in re.split(r",|\bama\b|\bfakat\b|\bancak\b", cumle):
            sure = sure_bul(parca) or cumle_suresi
            for ad, kaliplar in BELIRTILER.items():
                bulunan = [m for k in kaliplar for m in [re.search(k, parca)] if m]
                if not bulunan or ad in sonuc:
                    continue
                kalan = parca[min(m.start() for m in bulunan):]
                yok = ad != "istahsizlik" and bool(OLUMSUZ.search(kalan))
                sonuc[ad] = {"belirti": ad, "durum": "yok" if yok else "var",
                             "sure_gun": None if yok else sure}
    return list(sonuc.values())
