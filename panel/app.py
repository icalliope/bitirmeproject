"""Dahiliye demo paneli. Açmak için PANELI_AC.bat veya: python -m streamlit run app.py"""
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

import cevaplar as c
import giris
import veritabani as vt

MAVI, GRI, IZGARA, YAZI = "#257de0", "#8a8a8a", "#ececec", "#666666"

st.set_page_config(page_title="Dahiliye paneli (demo)", page_icon="🩺", layout="wide")
st.markdown("""<style>
.block-container {padding-top: 2.5rem; max-width: 1200px}
.kural {color: #666; font-size: .85rem}
</style>""", unsafe_allow_html=True)


@st.cache_resource(show_spinner="İlk açılış: hasta kayıtları hazırlanıyor...")
def veritabanini_hazirla():
    return vt.hazirla()


@st.cache_data
def hasta_listesi():
    d = vt.hastalar()
    d["arama"] = (d["ad_soyad"] + " " + d["hasta_id"]).map(sadelestir)
    return d.set_index("hasta_id")


def sadelestir(metin):
    """Arama için: büyük/küçük harf ve Türkçe karakter farkını kaldırır."""
    return metin.translate(str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")).lower()


def grafik(d, baslik, birim, esikler=(), taban=None):
    """Tek serili zaman grafiği. esikler: (değer, etiket)"""
    v = pd.DataFrame({"tarih": d["tarih"].dt.strftime("%Y-%m-%dT00:00:00"), "deger": d["deger"], "Tarih": d["tarih"].map(c.gun),
                      "Değer": [f"{c.sayi(x)} {birim}" for x in d["deger"]], "Kaynak": d["kaynak_adi"],
                      "yeni": d["kaynak"].isin(["elle_giris", "panelde_hesaplandi"])})
    degerler = list(v["deger"]) + [e for e, _ in esikler]
    alt_, ust = min(degerler), max(degerler)
    pay = (ust - alt_) * 0.12 or abs(ust) * 0.1 or 1
    y = alt.Y("deger:Q", title=None, scale=alt.Scale(domain=[max(0, alt_ - pay) if taban is None else taban, ust + pay],
                                                      nice=False, zero=False),
              axis=alt.Axis(tickCount=5, labelExpr="replace(datum.label, '.', ',')", grid=True))
    aralik = [d["tarih"].min() - pd.Timedelta(days=60), d["tarih"].max() + pd.Timedelta(days=60)]
    x = alt.X("tarih:T", title=None, scale=alt.Scale(domain=[t.isoformat() for t in aralik]),
              axis=alt.Axis(format="%m.%Y" if (aralik[1] - aralik[0]).days < 900 else "%Y",
                            tickCount="month" if (aralik[1] - aralik[0]).days < 300 else 8, grid=False, labelOverlap=True))
    ipucu = ["Tarih:N", "Değer:N", "Kaynak:N"]
    # veri grafiğin içine yazılır: eski Streamlit sürümleri ayrı gönderilen veriyi güncelleyemeyip boş grafik çiziyor
    taban_ = alt.Chart(alt.Data(values=v.to_dict("records"))).encode(x=x, y=y)
    katman = [taban_.mark_line(color=MAVI, strokeWidth=2),
              taban_.mark_point(size=70, filled=True, color=MAVI, stroke="white", strokeWidth=2, opacity=1)
              .transform_filter("!datum.yeni").encode(tooltip=ipucu),
              taban_.mark_point(size=110, filled=True, color="white", stroke=MAVI, strokeWidth=3, opacity=1)
              .transform_filter("datum.yeni").encode(tooltip=ipucu),
              taban_.mark_point(size=500, opacity=0).encode(tooltip=ipucu)]
    if esikler:
        e = alt.Chart(alt.Data(values=[{"deger": x, "etiket": y_} for x, y_ in esikler])).encode(y="deger:Q")
        katman = [e.mark_rule(color=GRI, strokeDash=[4, 4])] + katman + [e.mark_text(align="left", dx=4, dy=-8, fontSize=12, **stil).encode(text="etiket:N", x=alt.value(0))
                                for stil in (dict(color="white", stroke="white", strokeWidth=4), dict(color=YAZI))]
    ch = (alt.layer(*katman).properties(height=270, title=alt.Title(f"{baslik} ({birim})", anchor="start", fontSize=14))
          .configure_axis(gridColor=IZGARA, domainColor=IZGARA, tickColor=IZGARA, labelColor=YAZI, labelFontSize=12)
          .configure_view(strokeWidth=0))
    st.altair_chart(ch, theme=None)  # varsayılan: tam genişlik


def tablo(d):
    """Yeniden eskiye tarih, değer, birim, kaynak."""
    d = d.iloc[::-1]
    st.dataframe(pd.DataFrame({"Tarih": d["tarih"].map(c.gun), "Test": d["test_tr"], "Değer": d["deger"].map(c.sayi),
                               "Birim": d["birim"], "Kaynak": d["kaynak_adi"]}),
                 hide_index=True, width="stretch", height=min(38 + 35 * len(d), 320))


def yanit(cumleler):
    st.markdown("\n".join(f"- {x}" for x in cumleler))


def trend_notu():
    st.caption("Sentetik veri: değerlerin zaman içindeki değişimi simülasyondur. İçi beyaz noktalar panelden eklenen sonuçlardır.")


# ------------------------------------------------------------------ hasta seçimi
veritabanini_hazirla()
liste, bugun = hasta_listesi(), date.today()
demo = pd.read_csv(vt.KLASOR / "demo_hastalar.csv").set_index("hasta_id")["neden"]

with st.sidebar:
    st.header("Hasta seç")
    aranan = sadelestir(st.text_input("Ad veya hasta numarası", placeholder="örn. Pınar Öztürk veya B1408").strip())
    if aranan:
        uygun = liste.index[[all(p in a for p in aranan.split()) for a in liste["arama"]]]
        st.caption(f"{len(uygun)} hasta bulundu" + (", ilk 100'ü listede" if len(uygun) > 100 else ""))
        uygun = list(uygun[:100])
    else:
        uygun = list(demo.index)
        st.caption(f"Demo için seçilmiş hastalar. Toplam {c.sayi(len(liste))} hastada arama yapabilirsin.")
    if not uygun:
        st.warning("Bu aramayla eşleşen hasta yok.")
        st.stop()
    hasta_id = st.radio("Hastalar", uygun, label_visibility="collapsed",
                        format_func=lambda h: f"{liste.at[h, 'ad_soyad']} ({h})",
                        captions=[demo.get(h) or f"{c.yas(liste.at[h, 'dogum_tarihi'], bugun)} yaş, "
                                  f"{'erkek' if liste.at[h, 'cinsiyet'] == 'E' else 'kadın'}" for h in uygun])

hasta = liste.loc[hasta_id]
tahlil, tani, ilac = vt.tahliller(hasta_id), vt.tanilar(hasta_id), vt.ilaclar(hasta_id)

# ------------------------------------------------------------------ başlık ve uyarılar
st.info("**Sentetik veri.** Bu hastalar gerçek değildir. Araştırma prototipidir, tanı koymaz ve tedavi önermez; "
        "son karar hekimindir.", icon="ℹ️")
st.title(hasta["ad_soyad"])
st.markdown(f"**{c.yas(hasta['dogum_tarihi'], bugun)} yaşında, {'erkek' if hasta['cinsiyet'] == 'E' else 'kadın'}** · "
            f"Hasta no {hasta_id} · Doğum {c.gun(hasta['dogum_tarihi'])}")
st.markdown("**Kayıtlı tanılar:** " + (", ".join(tani["tani_tr"]) if len(tani) else "Kayıt yok"))

uyarilar = c.uyarilar(tahlil, tani)
for u in uyarilar:
    with st.container(border=True):
        st.markdown(f"⚠️ **{u['baslik']}**  \n{u['ayrinti']}")
        st.markdown(f"<span class='kural'>Kural: {u['kural'].replace('<', '&lt;')}. Dayanak: {u['kaynak']}.</span>",
                    unsafe_allow_html=True)
eksik = [ad for t, ad in (("a1c", "HbA1c"), ("egfr", "eGFR")) if t not in set(tahlil["test"])]
if eksik:
    st.warning(f"{' ve '.join(eksik)} kaydı yok, buna bağlı uyarı kuralları çalıştırılamadı.", icon="❔")
if not uyarilar and len(eksik) < 2:
    st.caption("Çalıştırılan kurallardan uyarı çıkmadı. Kurallar: HbA1c tanı eşiği, en az 3 aydır düşük eGFR, ani eGFR "
               "değişimi. Bu, hastanın sağlıklı olduğu anlamına gelmez.")

s_a1c, s_ilac, s_bobrek, s_diger, s_ekle = st.tabs(
    ["HbA1c nasıl değişti?", "Hangi ilaçlar kayıtlı?", "Kreatinin/eGFR ne gösteriyor?", "Diğer tahliller", "➕ Yeni tahlil ekle"])

# ------------------------------------------------------------------ üç sabit soru
with s_a1c:
    st.subheader("HbA1c zaman içinde nasıl değişti?")
    yanit(c.hba1c_yaniti(tahlil, bugun))
    d = tahlil[tahlil["test"] == "a1c"]
    if len(d):
        grafik(d, "HbA1c", "%", [(6.5, "6,5 diyabet tanı eşiği"), (5.7, "5,7 prediyabet eşiği")])
        trend_notu()
        tablo(d)
        st.caption(f"Eşikler: {c.ADA}. Tanı eşikleridir, tedavi hedefi değildir; hedefi hekim hastaya göre belirler.")

with s_ilac:
    st.subheader("Hangi ilaçlar kayıtlı?")
    yanit(c.ilac_yaniti(ilac, bugun))
    if len(ilac):
        acik = c.ilac_acik(ilac, bugun)
        for ad, d in (("Bitiş tarihi kayıtlı olmayanlar", ilac[acik]), ("Bitiş tarihi geçmiş olanlar", ilac[~acik])):
            if len(d):
                st.markdown(f"**{ad}** ({len(d)})")
                st.dataframe(pd.DataFrame({"İlaç": d["ilac_tr"], "Başlangıç": d["baslangic"].map(c.gun),
                                           "Bitiş": d["bitis"].map(lambda t: "Kayıt yok" if pd.isna(t) else c.gun(t)),
                                           "Reçete sayısı": d["recete_sayisi"], "Neden": d["neden_tr"].fillna("Kayıt yok"),
                                           "RxNorm": d["rxnorm"], "Kaynak": d["kaynak_adi"]}),
                             hide_index=True, width="stretch", height=min(38 + 35 * len(d), 320))
        st.caption("İlaç adları makine çevirisidir, hekim kontrolünden geçmedi. Kayıtlar ABD reçete kurallarına göre üretildi.")

with s_bobrek:
    st.subheader("Kreatinin/eGFR trendi ne gösteriyor?")
    yanit(c.bobrek_yaniti(tahlil, bugun))
    e, k = tahlil[tahlil["test"] == "egfr"], tahlil[tahlil["test"] == "cr"]
    sol, sag = st.columns(2)
    with sol:
        if len(e):
            grafik(e, "eGFR", "mL/dk/1,73 m²", [(60, "60 (3 aydan uzun sürerse KBH ölçütü)")])
    with sag:
        if len(k):
            grafik(k, "Kreatinin", "mg/dL")
    if len(e) or len(k):
        trend_notu()
        tablo(tahlil[tahlil["test"].isin(["egfr", "cr"])])
        st.caption(f"eGFR, kreatinin, yaş ve cinsiyetten CKD-EPI 2021 formülüyle hesaplanır. Eşikler: {c.KDIGO}. "
                   "G1 ve G2 aralığı tek başına böbrek hastalığı anlamına gelmez.")

with s_diger:
    st.subheader("Diğer tahliller")
    diger = tahlil[~tahlil["test"].isin(["a1c", "egfr", "cr"])]
    if diger.empty:
        st.markdown("Başka sayısal tahlil kaydı yok.")
    else:
        adlar = diger.drop_duplicates("test").set_index("test")["test_tr"].sort_values()
        secilen = st.selectbox("Test", adlar.index, format_func=adlar.get, key=f"diger_{hasta_id}")
        d = diger[diger["test"] == secilen]
        grafik(d, adlar[secilen], d.iloc[-1]["birim"])
        trend_notu()
        tablo(d)

# ------------------------------------------------------------------ yeni tahlil
with s_ekle:
    st.subheader("Yeni tahlil ekle")
    if mesaj := st.session_state.pop("mesaj", None):
        st.success(mesaj, icon="✅")
    kutu = st.columns([3, 2, 2, 2])
    test = kutu[0].selectbox("Test", list(giris.TESTLER), format_func=lambda t: giris.TESTLER[t]["ad"])
    birim = kutu[1].selectbox("Birim", list(giris.TESTLER[test]["birimler"]), key=f"birim_{test}")
    # hasta veya kayıt değişince alan boşalır, bir hastanın değeri diğerine taşınmaz
    tur = st.session_state.setdefault("tur", 0)
    metin = kutu[2].text_input("Değer", placeholder="örn. 7,2", key=f"deger_{hasta_id}_{test}_{tur}")
    tarih = kutu[3].date_input("Tahlil tarihi", value=bugun, format="DD.MM.YYYY",
                               min_value=date.fromisoformat(hasta["dogum_tarihi"]), max_value=bugun,
                               key=f"tarih_{hasta_id}_{tur}")
    if metin and tarih:
        s = giris.kontrol_et(hasta, test, tarih, metin, birim, tahlil, bugun)
        for h in s["hatalar"]:
            st.error(h, icon="⛔")
        if s["satirlar"]:
            st.markdown("**Kaydedilecek:** " + ", ".join(
                f"{r['test_tr']} **{c.sayi(r['deger'])} {r['birim']}**" for r in s["satirlar"])
                + f" · {c.gun(tarih)} · {hasta['ad_soyad']} ({hasta_id})")
            if len(s["satirlar"]) > 1:
                st.caption("eGFR, girdiğin kreatininden otomatik hesaplandı.")
            for o in s["onaylar"]:
                st.warning(o, icon="⚠️")
            # onay kutusu değere bağlıdır: değer değişirse yeniden sorulur
            onay = not s["onaylar"] or st.checkbox("Kontrol ettim, sonuç doğru",
                                                   key=f"onay_{hasta_id}_{test}_{metin}_{birim}_{tarih}_{tur}")
            if st.button("Kaydet", type="primary", disabled=not onay):
                vt.ekle(hasta_id, s["satirlar"])
                st.session_state["tur"] += 1
                st.session_state["mesaj"] = "Kaydedildi. Grafikler, yanıtlar ve uyarılar güncellendi."
                st.rerun()
    else:
        st.caption("Değeri yazıp Enter'a bas. Birim, olası değer aralığı, önceki sonuçla fark ve tekrar kaydı kontrol edilir.")

    ekli = vt.eklenenler(hasta_id)
    if len(ekli):
        st.markdown("**Bu hastaya panelden eklenenler**")
        for grup, d in ekli.groupby("grup", sort=False):
            sol, sag = st.columns([5, 1])
            sonuclar = ", ".join(f"{r.test_tr} {c.sayi(r.deger)} {r.birim}" for r in d.iloc[::-1].itertuples())
            ilk = d.iloc[0]
            sol.markdown(f"{c.gun(ilk.tarih)} · {sonuclar}  \n<span class='kural'>Girilen: {c.sayi(ilk.girilen_deger)} "
                         f"{ilk.girilen_birim}, eklenme {pd.Timestamp(ilk.eklenme_zamani):%d.%m.%Y %H:%M}</span>",
                         unsafe_allow_html=True)
            if sag.button("Geri al", key=f"geri_{grup}"):
                vt.geri_al(grup)
                st.session_state["mesaj"] = "Geri alındı."
                st.rerun()
