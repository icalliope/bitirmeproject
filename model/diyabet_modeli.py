"""NHANES 2021-2023 ile MEVCUT diyabeti sınıflandıran modelin kurulumu ve kontrolü.

Model gelecekteki diyabet riskini tahmin etmez: NHANES herkesi bir kez ölçer.
Sentetik hastalar burada hiç kullanılmaz.

Çalıştırma (reponun ana klasöründe):
    pip install -r model/requirements.txt
    python model/diyabet_modeli.py
Çıktılar: model/sonuclar.json ve model/*.png
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from joblib import Parallel, delayed
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss,
                             roc_auc_score)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

TOHUM = 2026
HEDEF_DUYARLILIK = 0.80
TEKRAR = 50

# Kan şekerini doğrudan ölçen tahliller (etiketin tanımında da geçerler).
SEKER = {
    "LBXGH": "HbA1c",
    "LBXSGL": "Serum glukozu",
    "LBXGLU": "Açlık glukozu",
    "LBXIN": "İnsülin",
}
# Osmolalite NHANES'te ölçülmez; sodyum, glukoz ve üreden hesaplanır.
# Yani glukozu gizlice taşır ve "şekersiz" modele girmemelidir.
GIZLI_SEKER = {"LBXSOSSI": "Osmolalite (hesaplanmış)"}

DIGER = {
    "RIDAGEYR": "Yaş", "RIAGENDR": "Cinsiyet",
    "BMXBMI": "BMI", "BMXWAIST": "Bel çevresi",
    "SISTOLIK": "Sistolik tansiyon", "DIYASTOLIK": "Diyastolik tansiyon",
    "NABIZ": "Nabız",
    "LBXTC": "Toplam kolesterol", "LBDHDD": "HDL", "LBXSTR": "Trigliserit",
    "LBXSATSI": "ALT", "LBXSASSI": "AST", "LBXSGTSI": "GGT", "LBXSAPSI": "ALP",
    "LBXSTB": "Bilirubin", "LBXSAL": "Albümin", "LBXSGB": "Globulin",
    "LBXSBU": "Üre azotu (BUN)", "LBXSCR": "Kreatinin", "LBXSUA": "Ürik asit",
    "LBXSNASI": "Sodyum", "LBXSKSI": "Potasyum", "LBXSCLSI": "Klorür",
    "LBXSC3SI": "Bikarbonat", "LBXSCA": "Kalsiyum", "LBXSPH": "Fosfor",
    "LBXMAGN": "Magnezyum", "LBXSIR": "Demir", "LBXSCK": "CK",
    "LBXWBCSI": "Lökosit", "LBXNEPCT": "Nötrofil %", "LBXHGB": "Hemoglobin",
    "LBXMCVSI": "MCV", "LBXRDW": "RDW", "LBXPLTSI": "Trombosit",
    "URDACT": "İdrar albümin/kreatinin",
}
ADLAR = {**DIGER, **SEKER, **GIZLI_SEKER}
TABLOLAR = ["DIQ_L", "BMX_L", "BPXO_L", "GHB_L", "GLU_L", "INS_L", "BIOPRO_L",
            "CBC_L", "TCHOL_L", "HDL_L", "ALB_CR_L (1)"]


def veriyi_yukle(klasor):
    oku = lambda ad: pd.read_sas(klasor / f"{ad}.xpt", format="xport",
                                 encoding="ISO-8859-1").set_index("SEQN")
    df = oku("DEMO_L")
    for ad in TABLOLAR:
        t = oku(ad)
        assert t.index.is_unique, ad
        df = df.join(t.drop(columns=[c for c in t if c in df]))
    df = df.copy()
    df["SISTOLIK"] = df[["BPXOSY1", "BPXOSY2", "BPXOSY3"]].mean(axis=1)
    df["DIYASTOLIK"] = df[["BPXODI1", "BPXODI2", "BPXODI3"]].mean(axis=1)
    df["NABIZ"] = df[["BPXOPLS1", "BPXOPLS2", "BPXOPLS3"]].mean(axis=1)
    return df


def etiketle(df):
    """tanili: kişi 'doktor diyabet dedi' demiş. mevcut: tanılı VEYA tahlili diyabet eşiğinde."""
    df["tanili"] = (df.DIQ010 == 1).astype(int)
    df["tahlil_esik"] = ((df.LBXGH >= 6.5) | (df.LBXGLU >= 126)).astype(int)
    df["mevcut"] = ((df.tanili == 1) | (df.tahlil_esik == 1)).astype(int)
    df["tanisiz"] = ((df.tanili == 0) & (df.tahlil_esik == 1)).astype(int)
    return df


def xgb_model(is_parcacigi=4):
    # Ayarlar baştan sabitlendi, test sonucuna bakılarak seçilmedi. Sınıf ağırlığı
    # kullanılmıyor: olasılıkları şişirir; duyarlılık eşikle ayarlanıyor.
    return xgb.XGBClassifier(n_estimators=300, max_depth=3, learning_rate=0.05,
                             subsample=0.8, colsample_bytree=0.8,
                             min_child_weight=5, random_state=TOHUM, n_jobs=is_parcacigi)


def lr_model():
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(max_iter=2000))


def esik_sec(y, p, hedef=HEDEF_DUYARLILIK):
    """Duyarlılığı hedefe ulaştıran en yüksek eşik (yalnızca doğrulama verisinde)."""
    poz = np.sort(p[y == 1])[::-1]
    return float(poz[int(np.ceil(hedef * len(poz))) - 1])


def esik_olcutleri(y, p, esik):
    t = p >= esik
    dp, yp = int((t & (y == 1)).sum()), int((t & (y == 0)).sum())
    yn, dn = int((~t & (y == 1)).sum()), int((~t & (y == 0)).sum())
    return {"esik": esik, "duyarlilik": dp / (dp + yn), "kesinlik": dp / max(dp + yp, 1),
            "ozgulluk": dn / (dn + yp), "DP": dp, "YP": yp, "YN": yn, "DN": dn}


def kalibrasyon(y, p):
    lojit = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    egim = LogisticRegression(alpha=1e-9, max_iter=2000).fit(lojit.reshape(-1, 1), y).coef_[0, 0]
    return {"brier": brier_score_loss(y, p), "brier_sabit": float(y.mean() * (1 - y.mean())),
            "egim": float(egim), "ortalama_tahmin": float(p.mean()), "gercek_oran": float(y.mean())}


def bootstrap(y, p, esik, n=1000):
    rng, s = np.random.default_rng(TOHUM), {"auc": [], "pr": [], "duy": [], "kes": []}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        m = esik_olcutleri(y[i], p[i], esik)
        s["auc"].append(roc_auc_score(y[i], p[i]))
        s["pr"].append(average_precision_score(y[i], p[i]))
        s["duy"].append(m["duyarlilik"])
        s["kes"].append(m["kesinlik"])
    return {k: [float(x) for x in np.percentile(v, [2.5, 97.5])] for k, v in s.items()}


def bol(df, tohum):
    """%60 eğitim, %20 doğrulama, %20 test. Her satır ayrı bir kişi."""
    grup = df.tanili * 2 + df.tanisiz
    egt, kalan = train_test_split(df.index, test_size=0.4, stratify=grup, random_state=tohum)
    dog, tst = train_test_split(kalan, test_size=0.5, stratify=grup[kalan], random_state=tohum)
    return egt, dog, tst


def dene(df, ozellik, etiket, parca, kur=xgb_model):
    egt, dog, tst = parca
    m = kur().fit(df.loc[egt, ozellik], df.loc[egt, etiket])
    p = lambda i: m.predict_proba(df.loc[i, ozellik])[:, 1].astype(float)
    pd_, pt = p(dog), p(tst)
    y = df.loc[tst, etiket].to_numpy()
    esik = esik_sec(df.loc[dog, etiket].to_numpy(), pd_)
    return m, pt, {"auc": roc_auc_score(y, pt), "pr_auc": average_precision_score(y, pt),
                   **esik_olcutleri(y, pt, esik)}


def main():
    ap = argparse.ArgumentParser()
    kok = Path(__file__).resolve().parent
    ap.add_argument("--nhanes", type=Path, default=kok.parent / "NHANES")
    ap.add_argument("--cikti", type=Path, default=kok)
    a = ap.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    son = {}

    ham = etiketle(veriyi_yukle(a.nhanes))
    plan = ham[(ham.RIDAGEYR >= 20) & (ham.RIDSTATR == 2)]
    son["plan_grubu"] = {"kisi": len(plan), "tanili": int(plan.tanili.sum())}

    # Çalışma grubu: 20+ yaş, HbA1c'si ölçülmüş, gebe değil, diyabet sorusunu yanıtlamış.
    df = plan[plan.LBXGH.notna() & (plan.RIDEXPRG != 1) & plan.DIQ010.isin([1, 2, 3])].copy()
    son["calisma_grubu"] = {
        "kisi": len(df), "tanili": int(df.tanili.sum()), "tanisiz_esikte": int(df.tanisiz.sum()),
        "mevcut": int(df.mevcut.sum()), "sinirda_diyen": int((df.DIQ010 == 3).sum()),
        "aclik_glukozu_olan": int(df.LBXGLU.notna().sum()),
        "tanilida_hba1c_65_alti": int(((df.tanili == 1) & (df.LBXGH < 6.5)).sum())}

    # Osmolalite gerçekten glukozdan mı hesaplanıyor?
    o = df[["LBXSOSSI", "LBXSNASI", "LBXSGL", "LBXSBU"]].dropna()
    X = np.c_[o.LBXSNASI, o.LBXSGL, o.LBXSBU, np.ones(len(o))]
    k, *_ = np.linalg.lstsq(X, o.LBXSOSSI, rcond=None)
    art = o.LBXSOSSI - X @ k
    son["osmolalite"] = {"katsayi_Na_glukoz_BUN_sabit": k.tolist(),
                         "R2": float(1 - art.var() / o.LBXSOSSI.var())}

    sekersiz, sekerli = list(DIGER), list(DIGER) + list(SEKER)
    deneyler = {
        "tanili_sekerli": (sekerli, "tanili", xgb_model),
        "tanili_sekersiz": (sekersiz, "tanili", xgb_model),
        "mevcut_sekerli": (sekerli, "mevcut", xgb_model),
        "mevcut_sekersiz": (sekersiz, "mevcut", xgb_model),
        "mevcut_sekersiz_osmolalite": (sekersiz + list(GIZLI_SEKER), "mevcut", xgb_model),
        "mevcut_sekersiz_lojistik": (sekersiz, "mevcut", lr_model),
        "mevcut_yas_bmi_bel": (["RIDAGEYR", "BMXBMI", "BMXWAIST"], "mevcut", lr_model),
        "tanili_yalniz_hba1c": (["LBXGH"], "tanili", lr_model),
    }

    # 1) Planın yöntemine en yakın kurulum: aynı 6064 kişi, tanı beyanı, %80/%20, eşik 0,5.
    e, t = train_test_split(plan.index, test_size=0.2, stratify=plan.tanili, random_state=TOHUM)
    p = xgb_model().fit(plan.loc[e, sekerli], plan.loc[e, "tanili"]).predict_proba(plan.loc[t, sekerli])[:, 1]
    y = plan.loc[t, "tanili"].to_numpy()
    son["plan_benzeri"] = {"auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p),
                           **esik_olcutleri(y, p, 0.5)}

    # 2) Ana ayrım: tek, baştan sabitlenmiş bölme.
    parca = bol(df, TOHUM)
    son["bolme"] = {n: {"kisi": len(i), "mevcut": int(df.loc[i, "mevcut"].sum())}
                    for n, i in zip(["egitim", "dogrulama", "test"], parca)}
    tahmin, modeller = {}, {}
    son["test"] = {}
    for ad, (oz, et, kur) in deneyler.items():
        modeller[ad], tahmin[ad], r = dene(df, oz, et, parca, kur)
        y = df.loc[parca[2], et].to_numpy()
        r["ga95"] = bootstrap(y, tahmin[ad], r["esik"])
        r["kalibrasyon"] = kalibrasyon(y, tahmin[ad])
        son["test"][ad] = r
    # "Yanlış alarm" sayılanların kaçı aslında tahlili diyabet eşiğinde olan tanısız kişi?
    yp = (tahmin["tanili_sekerli"] >= son["test"]["tanili_sekerli"]["esik"]) & (df.loc[parca[2], "tanili"] == 0)
    son["yanlis_alarm"] = {"toplam": int(yp.sum()), "tahlili_esikte": int(df.loc[parca[2], "tanisiz"][yp].sum())}
    w = df.loc[parca[2], "WTPH2YR"]
    son["agirlikli_test_auc"] = {ad: roc_auc_score(df.loc[parca[2], deneyler[ad][1]], tahmin[ad], sample_weight=w)
                                 for ad in ("tanili_sekerli", "mevcut_sekersiz")}

    # 3) Sonuç bölmeye ne kadar bağlı? Farklı rastgele bölmelerle tekrar.
    def tekrar(s):
        b = bol(df, s)
        return {ad: dene(df, oz, et, b, (lambda: xgb_model(1)) if kur is xgb_model else kur)[2]
                for ad, (oz, et, kur) in deneyler.items()}

    sonuclar = Parallel(n_jobs=4)(delayed(tekrar)(s) for s in range(TEKRAR))
    tek = {ad: [r[ad] for r in sonuclar] for ad in deneyler}
    son["tekrar"] = {"sayi": TEKRAR}
    for ad, l in tek.items():
        d = pd.DataFrame(l)
        son["tekrar"][ad] = {m: {"ort": d[m].mean(), "p2_5": d[m].quantile(.025), "p97_5": d[m].quantile(.975)}
                             for m in ("auc", "pr_auc", "duyarlilik", "kesinlik", "ozgulluk")}
        son["tekrar"][ad]["duyarlilik_080_tutan_oran"] = float((d.duyarlilik >= 0.80).mean())

    # 4) Tanısı olmayanlarda (asıl işe yarayacağı yer) ayırt etme. Az vaka olduğu için
    #    5 katlı çapraz doğrulama: herkes, kendisini görmemiş modelden puan alır.
    oof = {}
    for ad in ("tanili_sekersiz", "mevcut_sekersiz"):
        oz, et, _ = deneyler[ad]
        s = pd.Series(0.0, index=df.index)
        for e, t in StratifiedKFold(5, shuffle=True, random_state=TOHUM).split(df, df.tanili * 2 + df.tanisiz):
            m = xgb_model().fit(df.iloc[e][oz], df.iloc[e][et])
            s.iloc[t] = m.predict_proba(df.iloc[t][oz])[:, 1]
        oof[ad] = s
    ts = df.tanili == 0
    s = oof["mevcut_sekersiz"]
    esik = son["test"]["mevcut_sekersiz"]["esik"]
    son["tanisizlarda"] = {
        "kisi": int(ts.sum()), "esikte": int(df[ts].tanisiz.sum()),
        **{f"auc_{ad}": roc_auc_score(df.tanisiz[ts], v[ts]) for ad, v in oof.items()},
        "auc_yas": roc_auc_score(df.tanisiz[ts], df.RIDAGEYR[ts]),
        "duyarlilik_tanisiz": float((s[df.tanisiz == 1] >= esik).mean()),
        "duyarlilik_tanili": float((s[df.tanili == 1] >= esik).mean())}
    son["alt_gruplar_auc"] = {ad: {"kisi": int(m.sum()), "auc": roc_auc_score(df.mevcut[m], s[m])}
                              for ad, m in {"kadin": df.RIAGENDR == 2, "erkek": df.RIAGENDR == 1,
                                            "20-44": df.RIDAGEYR < 45, "45-64": df.RIDAGEYR.between(45, 64),
                                            "65+": df.RIDAGEYR >= 65}.items()}
    # Tahlilin eksik olması tek başına ipucu veriyor mu?
    eks = df[sekerli].isna().astype(int)
    e, _, t = parca
    son["yalniz_eksiklik_auc"] = roc_auc_score(
        df.loc[t, "tanili"], xgb_model().fit(eks.loc[e], df.loc[e, "tanili"]).predict_proba(eks.loc[t])[:, 1])

    # SHAP (XGBoost'un kendi TreeSHAP hesabı), test kişilerinde.
    son["shap"] = {}
    for ad in ("tanili_sekerli", "mevcut_sekersiz"):
        oz = deneyler[ad][0]
        sh = modeller[ad].get_booster().predict(xgb.DMatrix(df.loc[parca[2], oz]), pred_contribs=True)[:, :-1]
        X = df.loc[parca[2], oz]
        son["shap"][ad] = sorted(
            ({"ad": ADLAR[c], "onem": float(np.abs(sh[:, j]).mean()),
              "yon": float(pd.Series(sh[:, j], index=X.index).corr(X[c], method="spearman"))
              if np.ptp(sh[:, j]) > 0 else None}
             for j, c in enumerate(oz)), key=lambda r: -r["onem"])

    (a.cikti / "sonuclar.json").write_text(json.dumps(son, ensure_ascii=False, indent=1, default=float) + "\n",
                                          encoding="utf-8")
    grafikler(df, parca[2], tahmin, son, a.cikti)
    print(json.dumps(son, ensure_ascii=False, indent=1, default=float))


def grafikler(df, tst, tahmin, son, cikti):
    MAVI, KOYU, GRI = "#257de0", "#191919", "#666666"
    plt.rcParams.update({"font.size": 11, "text.color": KOYU, "axes.edgecolor": "#cccccc",
                         "axes.labelcolor": GRI, "xtick.color": GRI, "ytick.color": GRI,
                         "axes.spines.top": False, "axes.spines.right": False})

    # Kalibrasyon: tahmine göre 10 eşit kalabalıklıkta grup
    y, p = df.loc[tst, "mevcut"].to_numpy(), tahmin["mevcut_sekersiz"]
    g = pd.DataFrame({"y": y, "p": p}).groupby(pd.qcut(p, 10, labels=False)).mean()
    ust = float(np.ceil(max(g.y.max(), g.p.max()) * 10) / 10)
    fig, ax = plt.subplots(figsize=(6, 5.2))
    ax.plot([0, ust], [0, ust], color="#bbbbbb", lw=1)
    ax.annotate("kusursuz uyum", (ust * .82, ust * .82), (ust * .74, ust * .92), color=GRI, ha="right",
                va="center", fontsize=10, arrowprops={"arrowstyle": "-", "color": "#bbbbbb"})
    ax.plot(g.p, g.y, color=MAVI, lw=2, marker="o", ms=8, mec="white", mew=1.5)
    ax.set(xlabel="Modelin verdiği ortalama olasılık", ylabel="Gerçekte diyabeti olanların oranı",
           xlim=(0, ust), ylim=(0, ust))
    bicim = matplotlib.ticker.PercentFormatter(1, decimals=0)
    ax.xaxis.set_major_formatter(bicim)
    ax.yaxis.set_major_formatter(bicim)
    ax.grid(color="#eeeeee", lw=.8)
    ax.set_axisbelow(True)
    ax.set_title("Olasılıklar gerçeğe ne kadar yakın?\nHbA1c ve glukozsuz model, test grubu", loc="left", fontsize=12)
    fig.tight_layout()
    fig.savefig(cikti / "kalibrasyon.png", dpi=180)
    plt.close(fig)

    ilk = son["shap"]["mevcut_sekersiz"][:12][::-1]
    fig, ax = plt.subplots(figsize=(6.6, 5))
    ax.barh([r["ad"] for r in ilk], [r["onem"] for r in ilk], color=MAVI, height=.62)
    for i, r in enumerate(ilk):
        ax.text(r["onem"], i, f"  {r['onem']:.2f}".replace(".", ","), va="center", color=GRI, fontsize=10)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="y", length=0, labelcolor=KOYU)
    ax.set_title("Model en çok neye bakıyor?\nOrtalama SHAP etkisi, HbA1c ve glukozsuz model", loc="left", fontsize=12)
    fig.tight_layout()
    fig.savefig(cikti / "shap_onem.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
