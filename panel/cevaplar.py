"""Üç sabit sorunun yanıtları ve kural uyarıları. Hepsi kayıttan hesaplanır, yapay zekâ kullanılmaz."""
import pandas as pd

DIYABET = "44054006"
KBH = {"431855005", "431856006", "433144002", "431857002"}

ADA = "ADA Standards of Care 2026, Bölüm 2"
KDIGO = "KDIGO 2024 KBH kılavuzu"


def sayi(x, basamak=None):
    """7.25 -> '7,25'. Basamak verilmezse gereksiz sıfır yazılmaz."""
    if pd.isna(x):
        return "-"
    metin = f"{x:.{basamak}f}" if basamak is not None else f"{x:.4f}".rstrip("0").rstrip(".")
    return metin.replace(".", ",")


def gun(t):
    return "-" if pd.isna(t) else pd.Timestamp(t).strftime("%d.%m.%Y")


def yas(dogum, tarih):
    d, t = pd.Timestamp(dogum), pd.Timestamp(tarih)
    return t.year - d.year - ((t.month, t.day) < (d.month, d.day))


def gecen_sure(tarih, bugun):
    g = (pd.Timestamp(bugun) - pd.Timestamp(tarih)).days
    if g < 1:
        return "bugün"
    if g < 60:
        return f"{g} gün önce"
    return f"{g // 30} ay önce" if g < 730 else f"{g // 365} yıl önce"


def hba1c_araligi(v):
    if v >= 6.5:
        return "ADA diyabet tanı aralığında (≥ %6,5)"
    if v >= 5.7:
        return "ADA prediyabet aralığında (%5,7-6,4)"
    return "ADA prediyabet eşiğinin altında (< %5,7)"


def egfr_evresi(v):
    for alt, ad in ((90, "G1"), (60, "G2"), (45, "G3a"), (30, "G3b"), (15, "G4")):
        if v >= alt:
            return ad
    return "G5"


def _sec(tahliller, test):
    return tahliller[tahliller["test"] == test].reset_index(drop=True)


def _yon(eski, yeni, basamak, birim=""):
    fark = round(yeni - eski, 4)
    if fark == 0:
        return "değişmedi"
    return f"{sayi(abs(fark), basamak)}{birim} {'yükseldi' if fark > 0 else 'düştü'}"


def hba1c_yaniti(tahliller, bugun):
    d = _sec(tahliller, "a1c")
    if d.empty:
        return ["Bu hastada kayıtlı HbA1c sonucu yok. Bu, değerin normal olduğu anlamına gelmez."]
    son = d.iloc[-1]
    y = [f"Son HbA1c **%{sayi(son.deger)}** ({gun(son.tarih)}, {gecen_sure(son.tarih, bugun)}). {hba1c_araligi(son.deger)}."]
    if len(d) == 1:
        return y + ["Tek ölçüm var, zaman içindeki değişim söylenemez."]
    ilk, onceki, tepe = d.iloc[0], d.iloc[-2], d.loc[d["deger"].idxmax()]
    y.append(f"Bir önceki ölçüme göre ({gun(onceki.tarih)}, %{sayi(onceki.deger)}) {_yon(onceki.deger, son.deger, 1, ' puan')}.")
    y.append(f"{len(d)} ölçüm var. İlk kayıt %{sayi(ilk.deger)} ({gun(ilk.tarih)}), "
             f"en yüksek %{sayi(tepe.deger)} ({gun(tepe.tarih)}).")
    return y


def bobrek_yaniti(tahliller, bugun):
    e, k = _sec(tahliller, "egfr"), _sec(tahliller, "cr")
    y = []
    if e.empty:
        y.append("Bu hastada kayıtlı eGFR sonucu yok. Bu, böbrek fonksiyonunun normal olduğu anlamına gelmez.")
    else:
        son, ilk = e.iloc[-1], e.iloc[0]
        y.append(f"Son eGFR **{sayi(son.deger)}** mL/dk/1,73 m² ({gun(son.tarih)}, {gecen_sure(son.tarih, bugun)}), "
                 f"KDIGO {egfr_evresi(son.deger)} aralığında.")
        if len(e) > 1:
            dusuk = e.loc[e["deger"].idxmin()]
            y.append(f"İlk kayıt {sayi(ilk.deger)} ({gun(ilk.tarih)}); ilk kayda göre {_yon(ilk.deger, son.deger, 0)}. "
                     f"En düşük {sayi(dusuk.deger)} ({gun(dusuk.tarih)}). "
                     f"{len(e)} ölçümün {int((e['deger'] < 60).sum()) or 'hiçbiri'}"
                     f"{' tanesi' if (e['deger'] < 60).any() else ''} 60'ın altında{'' if (e['deger'] < 60).any() else ' değil'}.")
        else:
            y.append("Tek eGFR ölçümü var, eğilim söylenemez.")
    if k.empty:
        y.append("Kayıtlı kreatinin sonucu yok.")
    else:
        son, ilk = k.iloc[-1], k.iloc[0]
        metin = f"Son kreatinin **{sayi(son.deger)}** mg/dL ({gun(son.tarih)})"
        y.append(metin + (f", ilk kayıt {sayi(ilk.deger)} mg/dL ({gun(ilk.tarih)})." if len(k) > 1 else "."))
    return y


def ilac_yaniti(ilaclar, bugun):
    if ilaclar.empty:
        return ["Bu hastada ilaç kaydı yok. Bu, hastanın ilaç kullanmadığı anlamına gelmez."]
    acik = ilac_acik(ilaclar, bugun)
    return [f"**{int(acik.sum())}** ilacın bitiş tarihi kayıtlı değil, kullanımı sürüyor olabilir. "
            f"{int((~acik).sum())} kaydın bitiş tarihi geçmiş.",
            "Hastanın ilacı gerçekten kullanıp kullanmadığı bu kayıttan anlaşılmaz, hastaya sorulmalıdır."]


def ilac_acik(ilaclar, bugun):
    return ilaclar["bitis"].isna() | (ilaclar["bitis"] > pd.Timestamp(bugun))


def uyarilar(tahliller, tanilar):
    """Eşiği ve dayanağı belli üç kural. Her uyarı: baslik, ayrinti, kural, kaynak."""
    u, kodlar = [], set(tanilar["snomed"])

    a = _sec(tahliller, "a1c")
    if len(a) and a.iloc[-1].deger >= 6.5 and DIYABET not in kodlar:
        son, iki = a.iloc[-1], len(a) > 1 and a.iloc[-2].deger >= 6.5
        ayrinti = f"Son HbA1c %{sayi(son.deger)} ({gun(son.tarih)}). "
        ayrinti += (f"Bir önceki de %{sayi(a.iloc[-2].deger)} ({gun(a.iloc[-2].tarih)})." if iki
                    else "Tek yüksek sonuç; belirgin hiperglisemi yoksa ikinci bir sonuçla doğrulanmalı.")
        u.append(dict(baslik="HbA1c tanı eşiğinde, kayıtlı diyabet tanısı yok", ayrinti=ayrinti,
                      kural="Son HbA1c ≥ %6,5 ve tip 2 diyabet tanısı kayıtlı değil", kaynak=ADA))

    e = _sec(tahliller, "egfr")
    if len(e) and e.iloc[-1].deger < 60:
        yuksek = e.index[e["deger"] >= 60]
        seri = e.loc[(yuksek[-1] + 1 if len(yuksek) else 0):]
        sure = (seri.iloc[-1].tarih - seri.iloc[0].tarih).days
        if sure >= 90:
            tani = "KBH tanısı kayıtlı." if kodlar & KBH else "Kayıtlı KBH tanısı yok."
            u.append(dict(baslik="eGFR en az 3 aydır 60'ın altında",
                          ayrinti=f"{gun(seri.iloc[0].tarih)} ile {gun(seri.iloc[-1].tarih)} arasındaki {len(seri)} ölçümün "
                                  f"hepsi 60'ın altında, son değer {sayi(seri.iloc[-1].deger)}. {tani}",
                          kural="Ardışık eGFR < 60 ölçümleri en az 90 güne yayılıyor", kaynak=KDIGO))
    if len(e) > 1:
        onceki, son = e.iloc[-2], e.iloc[-1]
        oran = (son.deger - onceki.deger) / onceki.deger * 100
        if abs(oran) > 20:
            u.append(dict(baslik=f"eGFR son iki ölçüm arasında %{sayi(abs(oran), 0)} {'arttı' if oran > 0 else 'azaldı'}",
                          ayrinti=f"{sayi(onceki.deger)} ({gun(onceki.tarih)}) değerinden {sayi(son.deger)} ({gun(son.tarih)}) "
                                  "değerine. Beklenen oynamadan büyük, değerlendirilmeli.",
                          kural="Ardışık iki eGFR arasında %20'den fazla değişim", kaynak=f"{KDIGO}, 2.1.3"))
    return u
