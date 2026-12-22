"""Yeni tahlil girişi: sayı okuma, birim çevirme, mantık ve tekrar kontrolü.

`sinir`: bunun dışındaki değer kaydedilmez (yazım veya birim hatası sayılır).
`degisim`: önceki sonuca göre bu yüzdeden büyük fark onay ister.
İkisi de panelin veri girişi için seçtiği geniş sınırlardır, klinik referans aralığı değildir.
"""
import re

import pandas as pd

from cevaplar import gun, sayi, yas


def _t(ad, loinc, birim, ondalik, sinir, degisim, **cevir):
    """cevir: ek birimler, {birim: ana birime çeviren fonksiyon}"""
    return dict(ad=ad, loinc=loinc, birim=birim, ondalik=ondalik, sinir=sinir, degisim=degisim,
                birimler={birim: lambda x: x, **cevir.get("ek", {})})


def _k(carpan):
    return lambda x: x * carpan


TESTLER = {
    "a1c": _t("HbA1c", "4548-4", "%", 1, (3, 20), 25, ek={"mmol/mol": lambda x: 0.09148 * x + 2.152}),
    "glu": _t("Glukoz (açlık durumu belirsiz)", "2345-7", "mg/dL", 0, (10, 2000), 60, ek={"mmol/L": _k(18.016)}),
    "cr": _t("Kreatinin", "2160-0", "mg/dL", 2, (0.1, 30), 40, ek={"µmol/L": _k(1 / 88.4)}),
    "bun": _t("BUN", "3094-0", "mg/dL", 0, (1, 300), 60,
              ek={"mg/dL (üre olarak)": _k(1 / 2.14), "mmol/L (üre olarak)": _k(2.801)}),
    "na": _t("Sodyum", "2951-2", "mmol/L", 0, (90, 200), 6, ek={"mEq/L": _k(1)}),
    "k": _t("Potasyum", "2823-3", "mmol/L", 1, (1, 12), 25, ek={"mEq/L": _k(1)}),
    "cl": _t("Klorür", "2075-0", "mmol/L", 0, (50, 160), 10, ek={"mEq/L": _k(1)}),
    "hco3": _t("Bikarbonat (CO2)", "2028-9", "mmol/L", 0, (2, 60), 30, ek={"mEq/L": _k(1)}),
    "ca": _t("Kalsiyum", "17861-6", "mg/dL", 1, (4, 20), 15, ek={"mmol/L": _k(4.008)}),
    "acr": _t("İdrar albumin/kreatinin oranı", "14959-1", "mg/g", 1, (0, 30000), 200, ek={"mg/mmol": _k(8.84)}),
    "ldl": _t("LDL kolesterol (Friedewald)", "13457-7", "mg/dL", 0, (1, 1000), 60, ek={"mmol/L": _k(38.67)}),
    "hdl": _t("HDL kolesterol", "2085-9", "mg/dL", 0, (3, 250), 50, ek={"mmol/L": _k(38.67)}),
    "tc": _t("Total kolesterol", "2093-3", "mg/dL", 0, (20, 1500), 50, ek={"mmol/L": _k(38.67)}),
    "tg": _t("Trigliserid", "2571-8", "mg/dL", 0, (10, 15000), 150, ek={"mmol/L": _k(88.57)}),
    "hgb": _t("Hemoglobin", "718-7", "g/dL", 1, (2, 25), 20, ek={"g/L": _k(0.1)}),
    "hct": _t("Hematokrit", "4544-3", "%", 1, (5, 75), 20),
    "rbc": _t("Eritrosit", "789-8", "10⁶/µL", 2, (0.5, 10), 20),
    "wbc": _t("Lökosit", "6690-2", "10³/µL", 1, (0.1, 500), 100),
    "plt": _t("Trombosit", "777-3", "10³/µL", 0, (1, 3000), 50),
    "mcv": _t("MCV", "787-2", "fL", 1, (40, 160), 12),
    "mch": _t("MCH", "785-6", "pg", 1, (10, 60), 15),
    "mchc": _t("MCHC", "786-4", "g/dL", 1, (15, 50), 12),
    "rdw": _t("RDW", "788-0", "%", 1, (8, 50), 30),
    "mpv": _t("MPV", "32623-1", "fL", 1, (3, 20), 30),
    "alt": _t("ALT", "1742-6", "U/L", 0, (1, 20000), 150),
    "ast": _t("AST", "1920-8", "U/L", 0, (1, 20000), 150),
    "alp": _t("ALP", "6768-6", "U/L", 0, (5, 5000), 60),
    "bil": _t("Total bilirubin", "1975-2", "mg/dL", 1, (0.05, 80), 150, ek={"µmol/L": _k(1 / 17.1)}),
    "alb": _t("Albumin", "1751-7", "g/dL", 1, (0.5, 8), 20, ek={"g/L": _k(0.1)}),
    "tp": _t("Total protein", "2885-2", "g/dL", 1, (2, 15), 20, ek={"g/L": _k(0.1)}),
    "tsh": _t("TSH", "3016-3", "mIU/L", 2, (0.001, 500), 100),
    "inr": _t("INR", "6301-6", "INR", 1, (0.5, 20), 60),
}
EGFR = dict(ad="eGFR (CKD-EPI 2021)", loinc="98979-8", birim="mL/dk/1.73m²")


def sayi_oku(metin):
    """'7,2' ve '7.2' kabul edilir. Belirsiz yazımlar (1.234,5 gibi) reddedilir."""
    m = re.fullmatch(r"\s*(\d+(?:[.,]\d+)?)\s*", metin or "")
    return float(m.group(1).replace(",", ".")) if m else None


def egfr(kreatinin, yas_, cinsiyet):
    """CKD-EPI 2021, ırk katsayısı yok. Sadece 18 yaş ve üstü için."""
    erkek = cinsiyet == "E"
    r = kreatinin / (0.9 if erkek else 0.7)
    return (142 * min(r, 1) ** (-0.302 if erkek else -0.241) * max(r, 1) ** -1.2
            * 0.9938 ** yas_ * (1 if erkek else 1.012))


def _birim_onerisi(test, girilen, secilen):
    t = TESTLER[test]
    alt, ust = t["sinir"]
    uygun = [b for b, f in t["birimler"].items() if b != secilen and alt <= f(girilen) <= ust]
    return f" Birim {' veya '.join(uygun)} olabilir mi?" if uygun else ""


def kontrol_et(hasta, test, tarih, metin, birim, mevcut, bugun):
    """Girişi denetler. hatalar varsa kaydedilemez, onaylar varsa kullanıcı onaylamalıdır."""
    t, hatalar, onaylar = TESTLER[test], [], []
    sonuc = dict(hatalar=hatalar, onaylar=onaylar, satirlar=[])

    girilen = sayi_oku(metin)
    if girilen is None:
        hatalar.append("Değer sayı olmalı, örneğin 7,2. Binlik ayırıcı veya < > işareti kullanma.")
    if birim not in t["birimler"]:
        hatalar.append(f"{t['ad']} için {birim} birimi tanımlı değil.")
    if tarih > bugun:
        hatalar.append("Tahlil tarihi gelecekte olamaz.")
    if pd.Timestamp(tarih) < pd.Timestamp(hasta["dogum_tarihi"]):
        hatalar.append("Tahlil tarihi hastanın doğum tarihinden önce.")
    if hatalar:
        return sonuc

    deger = t["birimler"][birim](girilen)
    alt, ust = t["sinir"]
    if not alt <= deger <= ust:
        hatalar.append(f"{sayi(girilen)} {birim} bu test için olası değil (kabul edilen {sayi(alt)}-{sayi(ust)} {t['birim']})."
                       + _birim_onerisi(test, girilen, birim))
        return sonuc
    if birim != t["birim"]:
        deger = round(deger, t["ondalik"])

    gecmis = mevcut[mevcut["test"] == test]
    ayni_gun = gecmis[gecmis["tarih"] == pd.Timestamp(tarih)]
    if (abs(ayni_gun["deger"] - deger) < 1e-9).any():
        hatalar.append(f"Bu sonuç zaten kayıtlı: {t['ad']} {sayi(deger)} {t['birim']}, {gun(tarih)}.")
        return sonuc
    if len(ayni_gun):
        onaylar.append(f"Aynı gün için başka bir {t['ad']} sonucu var: {sayi(ayni_gun.iloc[-1].deger)} {t['birim']}.")
    once = gecmis[gecmis["tarih"] < pd.Timestamp(tarih)]
    if len(once) and once.iloc[-1].deger > 0:
        o = once.iloc[-1]
        oran = (deger - o.deger) / o.deger * 100
        if abs(oran) > t["degisim"]:
            onaylar.append(f"Önceki sonuçtan çok farklı: {sayi(o.deger)} {t['birim']} ({gun(o.tarih)}) iken şimdi "
                           f"{sayi(deger)} {t['birim']}. Değeri ve birimi kontrol et." + _birim_onerisi(test, girilen, birim))

    ortak = dict(tarih=tarih, girilen_deger=girilen, girilen_birim=birim)
    sonuc["satirlar"].append(dict(ortak, loinc=t["loinc"], test=test, test_tr=t["ad"], deger=deger,
                                  birim=t["birim"], kaynak="elle_giris"))
    if test == "cr":
        y = yas(hasta["dogum_tarihi"], tarih)
        if y >= 18:
            sonuc["satirlar"].append(dict(ortak, loinc=EGFR["loinc"], test="egfr", test_tr=EGFR["ad"],
                                          deger=float(round(egfr(deger, y, hasta["cinsiyet"]))),
                                          birim=EGFR["birim"], kaynak="panelde_hesaplandi"))
    return sonuc
