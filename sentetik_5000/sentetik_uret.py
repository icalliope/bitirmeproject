"""Synthea hastalarının tahlil değerlerini NHANES 2021-2023 dağılımlarına göre yeniden üretir.

Synthea'dan : hasta, vizit tarihleri, hangi testin ne zaman istendiği, tanılar, ilaçlar
NHANES'ten  : tahlil, tansiyon ve BMI değerlerinin dağılımı (yaş, cinsiyet, hastalık grubuna göre)
Varsayım    : aynı kişideki zaman içi değişim (NHANES kişiyi bir kez ölçer; aşağıdaki CVI ve OU ayarları)

Kullanım: python sentetik_uret.py --synthea output/csv --nhanes NHANES --cikti sentetik
"""
import argparse, glob, os, sqlite3
import numpy as np
import pandas as pd
from scipy.stats import norm

SEED = 20261222
BUGUN = pd.Timestamp("2026-12-21")          # Synthea referans tarihi
P = np.r_[0.005, np.arange(0.01, 1, 0.01), 0.995]

# ad: (NHANES sütunu, LOINC, Türkçe ad, birim, ondalık, kişi içi CV % (Westgard/Ricos 2014; * = varsayım))
TEST = {
 "a1c":  ("LBXGH",   "4548-4",  "HbA1c", "%", 1, 1.9),
 "glu":  ("LBXSGL",  "2345-7",  "Glukoz (açlık durumu belirsiz)", "mg/dL", 0, 5.6),
 "egfr": ("EGFR",    "98979-8", "eGFR (CKD-EPI 2021)", "mL/dk/1.73m²", 0, 5.95),
 "bun":  ("LBXSBU",  "3094-0",  "BUN", "mg/dL", 0, 12.1),
 "na":   ("LBXSNASI","2951-2",  "Sodyum", "mmol/L", 0, 0.6),
 "k":    ("LBXSKSI", "2823-3",  "Potasyum", "mmol/L", 1, 4.6),
 "cl":   ("LBXSCLSI","2075-0",  "Klorür", "mmol/L", 0, 1.2),
 "hco3": ("LBXSC3SI","2028-9",  "Bikarbonat (CO2)", "mmol/L", 0, 4.8),
 "ca":   ("LBXSCA",  "17861-6", "Kalsiyum", "mg/dL", 1, 2.1),
 "alb":  ("LBXSAL",  "1751-7",  "Albumin", "g/dL", 1, 3.2),
 "tp":   ("LBXSTP",  "2885-2",  "Total protein", "g/dL", 1, 2.75),
 "alt":  ("LBXSATSI","1742-6",  "ALT", "U/L", 0, 19.4),
 "ast":  ("LBXSASSI","1920-8",  "AST", "U/L", 0, 12.3),
 "alp":  ("LBXSAPSI","6768-6",  "ALP", "U/L", 0, 6.45),
 "bil":  ("LBXSTB",  "1975-2",  "Total bilirubin", "mg/dL", 1, 21.8),
 "ldl":  ("LBDLDL",  "13457-7", "LDL kolesterol (Friedewald)", "mg/dL", 0, 7.8),
 "hdl":  ("LBDHDD",  "2085-9",  "HDL kolesterol", "mg/dL", 0, 7.3),
 "tg":   ("LBXTLG",  "2571-8",  "Trigliserid", "mg/dL", 0, 19.9),
 "hgb":  ("LBXHGB",  "718-7",   "Hemoglobin", "g/dL", 1, 2.85),
 "mcv":  ("LBXMCVSI","787-2",   "MCV", "fL", 1, 1.4),
 "mchc": ("LBXMC",   "786-4",   "MCHC", "g/dL", 1, 1.06),
 "rdw":  ("LBXRDW",  "788-0",   "RDW", "%", 1, 3.5),
 "wbc":  ("LBXWBCSI","6690-2",  "Lökosit", "10³/µL", 1, 11.4),
 "plt":  ("LBXPLTSI","777-3",   "Trombosit", "10³/µL", 0, 9.1),
 "mpv":  ("LBXMPSI", "32623-1", "MPV", "fL", 1, 4.3),
 "acr":  ("URDACT",  "14959-1", "İdrar albumin/kreatinin oranı", "mg/g", 1, 30.0),  # *
 "sbp":  ("SBP",     "8480-6",  "Sistolik tansiyon", "mmHg", 0, 5.0),               # *
 "dbp":  ("DBP",     "8462-4",  "Diyastolik tansiyon", "mmHg", 0, 5.0),             # *
 "bmi":  ("BMXBMI",  "39156-5", "BMI", "kg/m²", 1, 1.0),                            # *
}
# NHANES değerlerinden formülle türetilenler
TUREV = {
 "cr":   ("2160-0",  "Kreatinin", "mg/dL", 2),
 "tc":   ("2093-3",  "Total kolesterol", "mg/dL", 0),
 "hct":  ("4544-3",  "Hematokrit", "%", 1),
 "rbc":  ("789-8",   "Eritrosit", "10⁶/µL", 2),
 "mch":  ("785-6",   "MCH", "pg", 1),
 "kilo": ("29463-7", "Kilo", "kg", 1),
}
# Synthea'nın LOINC kodu -> bizim ad (aynı testin kan/serum kopyaları tekilleşir)
KOD = {"4548-4":"a1c","2339-0":"glu","2345-7":"glu","33914-3":"egfr","38483-4":"cr","2160-0":"cr",
 "6299-2":"bun","3094-0":"bun","2947-0":"na","2951-2":"na","6298-4":"k","2823-3":"k","2069-3":"cl","2075-0":"cl",
 "20565-8":"hco3","2028-9":"hco3","49765-1":"ca","17861-6":"ca","1751-7":"alb","2885-2":"tp","1742-6":"alt",
 "1920-8":"ast","6768-6":"alp","1975-2":"bil","18262-6":"ldl","2085-9":"hdl","2571-8":"tg","2093-3":"tc",
 "718-7":"hgb","4544-3":"hct","789-8":"rbc","787-2":"mcv","785-6":"mch","786-4":"mchc","788-0":"rdw",
 "6690-2":"wbc","777-3":"plt","32623-1":"mpv","14959-1":"acr","8480-6":"sbp","8462-4":"dbp",
 "39156-5":"bmi","29463-7":"kilo"}
HAM = {"8302-2":("Boy","cm"), "3016-3":("TSH","mIU/L"), "6301-6":("INR","INR"), "72166-2":("Sigara durumu","")}
KBH = {"431855005":1,"431856006":2,"433144002":3,"431857002":4}
DISLA = ["161665007","698306007","46177005"]   # nakil, nakil bekleyen, son dönem böbrek yetmezliği
DM, PRE, HT = "44054006", "714628002", "59621000"
OBEZ, ANEMI = "162864005", "271737000"
TANI_TR = {DM:"Tip 2 diyabet",PRE:"Prediyabet",HT:"Esansiyel hipertansiyon",OBEZ:"Obezite (BMI ≥ 30)",ANEMI:"Anemi",
 "55822004":"Hiperlipidemi","302870006":"Hipertrigliseridemi","237602007":"Metabolik sendrom",
 "127013003":"Diyabete bağlı böbrek hastalığı","90781000119102":"Tip 2 diyabete bağlı mikroalbüminüri",
 "157141000119108":"Tip 2 diyabete bağlı proteinüri","80394007":"Hiperglisemi","414545008":"İskemik kalp hastalığı",
 "1551000119108":"Nonproliferatif diyabetik retinopati","368581000119106":"Diyabetik nöropati",
 "431855005":"KBH evre 1","431856006":"KBH evre 2","433144002":"KBH evre 3","431857002":"KBH evre 4",
 "195967001":"Astım","64859006":"Osteoporoz","88805009":"Kronik konjestif kalp yetmezliği","49436004":"Atriyal fibrilasyon"}

def egfr_from_cr(cr, age, male):
    k, a = np.where(male, .9, .7), np.where(male, -.302, -.241)
    r = cr / k
    return 142 * np.minimum(r, 1)**a * np.maximum(r, 1)**-1.2 * .9938**age * np.where(male, 1, 1.012)

def cr_from_egfr(e, age, male):
    k, a = np.where(male, .9, .7), np.where(male, -.302, -.241)
    r = e / (142 * .9938**age * np.where(male, 1, 1.012))
    return k * np.where(r > 1, r**(1/a), r**(1/-1.2))

# ---------------------------------------------------------------- NHANES
def nhanes_oku(yol):
    d = None
    for f in sorted(glob.glob(os.path.join(yol, "*.xpt")), key=lambda f: "DEMO" not in f):
        x = pd.read_sas(f)
        if d is not None:
            x = x.drop(columns=[c for c in x if c != "SEQN" and c in d])
        d = x if d is None else d.merge(x, on="SEQN", how="left")
    d = d[(d.RIDAGEYR >= 18) & (d.RIDEXPRG != 1)].copy()
    d["male"] = d.RIAGENDR == 1
    d["EGFR"] = egfr_from_cr(d.LBXSCR, d.RIDAGEYR, d.male)
    d["SBP"] = d[["BPXOSY1","BPXOSY2","BPXOSY3"]].mean(axis=1)
    d["DBP"] = d[["BPXODI1","BPXODI2","BPXODI3"]].mean(axis=1)
    return d

def agirlik(col):
    if col in ("LBDLDL","LBXTLG"): return "WTSAF2YR"
    if col in ("SBP","DBP","BMXBMI","URDACT"): return "WTMEC2YR"
    return "WTPH2YR"

class Dagilim:
    """Yaşa (veya eGFR'ye) göre kayan pencerede, cinsiyete özel ağırlıklı kantil tablosu."""
    def __init__(s, d, col, eksen="RIDAGEYR", grid=np.arange(20, 81, 5), genis=7.5, enaz=80):
        s.grid, w = grid, agirlik(col)
        s.q = np.zeros((2, len(grid), len(P)))
        d = d[d[col].notna() & d[eksen].notna() & (d[w] > 0)]
        for m in (0, 1):
            g = d[d.male == bool(m)]
            if len(g) < 40: g = d
            uz = lambda x: np.abs(g[eksen].to_numpy() - x)
            for i, x in enumerate(grid):
                u = uz(x); h = max(genis, np.sort(u)[min(enaz, len(u)) - 1])
                sec = u <= h
                v, ww = g[col].to_numpy()[sec], g[w].to_numpy()[sec]
                o = np.argsort(v); v, ww = v[o], ww[o]
                s.q[m, i] = np.interp(P, (np.cumsum(ww) - ww/2) / ww.sum(), v)
    def __call__(s, x, male, z):
        x = np.clip(np.asarray(x, float), s.grid[0], s.grid[-1])
        u = np.clip(norm.cdf(z), P[0], P[-1]); m = np.asarray(male).astype(int)
        j = np.clip(np.searchsorted(s.grid, x, "right") - 1, 0, len(s.grid) - 2)
        t = (x - s.grid[j]) / (s.grid[j+1] - s.grid[j])
        k = np.clip(np.searchsorted(P, u, "right") - 1, 0, len(P) - 2)
        f = (u - P[k]) / (P[k+1] - P[k])
        al = lambda jj: s.q[m, jj, k] * (1-f) + s.q[m, jj, k+1] * f
        return al(j) * (1-t) + al(j+1) * t

def nskor(d, col):
    """Yaş, cinsiyet ve diyabet durumundan arındırılmış normal skor (testler arası korelasyon için)."""
    gr = [d.male, pd.cut(d.RIDAGEYR, [0, 40, 60, 99]), d.DIQ010 == 1]
    r = d.groupby(gr, observed=True)[col].rank(pct=True, method="average")
    n = d.groupby(gr, observed=True)[col].transform("count")
    return pd.Series(norm.ppf(np.clip(r - .5/n, 1e-3, 1-1e-3)), d.index).where(d[col].notna())

def ilac_donem(m, bosluk=120):
    """Yenilenen reçeteleri tek kullanım dönemine birleştirir."""
    m = m.sort_values(["PATIENT","CODE","START"]); out = []
    for (p, c), g in m.groupby(["PATIENT","CODE"], sort=False):
        cur = None
        for r in g.itertuples():
            son = r.STOP if pd.notna(r.STOP) else pd.Timestamp.max
            if cur and (cur["son"] == pd.Timestamp.max or (r.START - cur["son"]).days <= bosluk):
                cur["son"] = max(cur["son"], son); cur["n"] += 1
            else:
                cur = dict(PATIENT=p, CODE=c, ad=r.DESCRIPTION, bas=r.START, son=son, n=1, neden=r.REASONDESCRIPTION)
                out.append(cur)
    x = pd.DataFrame(out); x["son"] = x.son.where(x.son <= BUGUN)
    return x

# ---------------------------------------------------------------- ana akış
def main(a):
    rng = np.random.default_rng(SEED)
    os.makedirs(a.cikti, exist_ok=True)
    N = nhanes_oku(a.nhanes)
    oku = lambda f: pd.read_csv(os.path.join(a.synthea, f), dtype=str)
    pat, con, med, enc, obs = map(oku, ["patients.csv","conditions.csv","medications.csv","encounters.csv","observations.csv"])
    gun = lambda s: pd.to_datetime(s.str[:10])
    for d in (con, med, enc): d["START"], d["STOP"] = gun(d.START), gun(d.STOP)
    obs["gun"] = gun(obs.DATE); pat["BIRTHDATE"] = gun(pat.BIRTHDATE)

    disla = set(con[con.CODE.isin(DISLA)].PATIENT)
    pat = pat[~pat.Id.isin(disla)].reset_index(drop=True)
    pat["male"] = pat.GENDER == "M"
    con, med, enc, obs = (d[d.PATIENT.isin(pat.Id)].copy() for d in (con, med, enc, obs))
    n = len(pat); pix = pd.Series(range(n), pat.Id)
    ilk = lambda kod: con[con.CODE == kod].groupby("PATIENT").START.min().reindex(pat.Id).to_numpy()
    ilac = ilac_donem(med)

    # Her hasta-gün bir satır
    obs["ad"] = obs.CODE.map(KOD)
    lab = obs[obs.ad.notna()].copy()
    lab["i"] = lab.PATIENT.map(pix)
    lab = lab[(lab.gun - pat.BIRTHDATE.to_numpy()[lab.i]).dt.days >= 18*365.25]
    lab.loc[lab.ad == "cr", "ad2"] = "egfr"
    V = lab[["i","gun"]].drop_duplicates().sort_values(["i","gun"]).reset_index(drop=True)
    i = V.i.to_numpy(); t = V.gun.to_numpy()
    yil = lambda d: d / np.timedelta64(1, "D") / 365.25
    yas = yil(t - pat.BIRTHDATE.to_numpy()[i]); erk = pat.male.to_numpy()[i]
    sonra = lambda kod: yil(t - ilk(kod)[i])          # tanıdan sonra geçen yıl (tanı yoksa NaN)
    dm, pre, ht = sonra(DM), sonra(PRE), sonra(HT)

    # ---- gizli skorlar: kişi düzeyi + yavaş sürüklenme + ölçüm gürültüsü
    ad = list(TEST); K = len(ad)
    Z = pd.DataFrame({k: nskor(N, TEST[k][0]) for k in ad})
    R = Z.corr(min_periods=200).fillna(0).to_numpy()
    w, Q = np.linalg.eigh(R); R = Q @ np.diag(np.clip(w, 1e-3, None)) @ Q.T
    R /= np.sqrt(np.outer(np.diag(R), np.diag(R))); L = np.linalg.cholesky(R)
    B = rng.standard_normal((n, K)) @ L.T
    # insülin kullananlarda HbA1c, NHANES'teki insülin kullananlar kadar yukarıda
    ins = set(ilac[ilac.ad.str.contains("insulin", case=False)].PATIENT)
    Nd = N[(N.DIQ010 == 1) & N.LBXGH.notna()]
    sk = pd.Series(norm.ppf((Nd.LBXGH.rank() - .5) / len(Nd)), Nd.index)
    kay = sk.groupby(Nd.DIQ050 == 1).mean()
    dmli = ~np.isnat(ilk(DM)); insli = pat.Id.isin(ins).to_numpy()
    B[:, 0] += np.where(dmli, np.where(insli, kay[True], kay[False]), 0)

    TAU = 3.0                                          # sürüklenmenin zaman sabiti (yıl), varsayım
    W = np.zeros((len(V), K)); yeni = np.r_[True, i[1:] != i[:-1]]
    dt = np.r_[0, yil(t[1:] - t[:-1])]; E = rng.standard_normal((len(V), K)) @ L.T
    for r in range(len(V)):
        if yeni[r]: W[r] = E[r]
        else:
            q = np.exp(-dt[r] / TAU); W[r] = q * W[r-1] + np.sqrt(1 - q*q) * E[r]
    eps = rng.standard_normal((len(V), K))
    def z(k, var=.15, grup=None):
        j = ad.index(k); s = (N if grup is None else N[grup])[TEST[k][0]].dropna(); s = s[s > 0]
        e = min(TEST[k][5] / 100 / np.log(s).std(), .5)
        return np.sqrt(1 - var - e*e) * B[i, j] + np.sqrt(var) * W[:, j] + e * eps[:, j]
    D = lambda k, m=None, **kw: Dagilim(N if m is None else N[m], TEST[k][0], **kw)
    gec = lambda once, tani, hedef, s, tau: np.where(s >= 0, hedef + (tani - hedef) * np.exp(-np.maximum(np.nan_to_num(s), 0) / tau), once)
    Y = pd.DataFrame(index=V.index)

    # ---- glisemi: normal -> prediyabet -> tanı anı (NHANES'te tanısız ama HbA1c>=6.5) -> tedavi altında diyabet
    nd = N.DIQ010 != 1; g = N.LBXGH
    for k in ("a1c", "glu"):
        z0, z1 = z(k, .15, nd & (g < 6.5)), z(k, .35, ~nd)
        nor, prd = D(k, nd & (g < 5.7))(yas, erk, z0), D(k, nd & (g >= 5.7) & (g < 6.5))(yas, erk, z0)
        once = np.where(pre >= 0, prd, nor)
        if k == "a1c":                                 # tanıya yaklaşırken 3 yılda 6.4'e tırmanış
            f = np.clip(1 + np.nan_to_num(dm, nan=-9) / 3, 0, 1) * (np.nan_to_num(dm, nan=-9) < 0)
            once = np.minimum(once + f * (6.4 - once), 6.4)
        Y[k] = gec(once, D(k, nd & (g >= 6.5))(yas, erk, z1), D(k, ~nd)(yas, erk, z1), dm, .5)

    # HbA1c yaklaşık 3 aylık ortalamadır: tanıdan sonra kısa sürede sıçrayamaz (0.5 + ayda 0.6 puan sınırı)
    h = Y.a1c.to_numpy().copy()
    for r in np.flatnonzero(~yeni & (dm > 0)):
        if dm[r-1] >= 0:
            sin = .5 + .6 * dt[r] * 12
            h[r] = np.clip(h[r], h[r-1] - sin, h[r-1] + sin)
    Y["a1c"] = h

    # ---- böbrek: KBH evresi tarihleri eGFR eğrisini sabitler, kreatinin formülün tersinden gelir
    kb = con[con.CODE.isin(KBH)].assign(ev=lambda d: d.CODE.map(KBH)).sort_values(["PATIENT","START","ev"])
    kb["mx"] = kb.groupby("PATIENT").ev.cummax()
    kb = kb[kb.mx == kb.ev].drop_duplicates(["PATIENT","ev"])      # evre geriye dönmez
    kb = kb[~kb.duplicated(["PATIENT","START"], keep="last")]
    ze = z("egfr"); serbest = D("egfr", N.EGFR >= 30)(yas, erk, ze)
    evre = np.zeros(len(V), int); ara = {1:(90,200), 2:(60,90), 3:(30,60), 4:(15,30)}
    havuz = {e: np.sort(N.EGFR[(N.EGFR >= lo) & (N.EGFR < hi)].to_numpy()) for e, (lo, hi) in ara.items()}
    egri = serbest.copy()
    for p, h in kb.groupby("PATIENT"):
        r = np.flatnonzero(i == pix[p])
        if not len(r): continue
        s, ev = h.START.to_numpy(), h.ev.to_numpy()
        for si, e in zip(s, ev): evre[r[t[r] >= si]] = e
        ust = {1: max(94., min(float(np.median(serbest[r])), 115.)), 2: 88., 3: 58., 4: 29.}
        x = [yil(si - np.datetime64("2000-01-01")) for si in s]; y = [ust[e] for e in ev]
        kalan = max(yil(BUGUN.to_datetime64() - s[-1]), .01); lo = ara[ev[-1]][0]
        hedef = np.quantile(havuz[ev[-1]], norm.cdf(B[pix[p], ad.index("egfr")]))
        son = max(min(hedef, y[-1]), y[-1] - 4 * kalan, lo + 1.5)  # en fazla 4 mL/dk/yıl düşüş
        X = [x[0] - 10] + x + [x[-1] + kalan]; YY = [y[0] + 10] + y + [min(son, y[-1])]
        egri[r] = np.interp([yil(q - np.datetime64("2000-01-01")) for q in t[r]], X, YY)
    cr = cr_from_egfr(egri, yas, erk)
    cr = np.where(np.isin(i, pix[kb.PATIENT.unique()]), cr * (1 + .0595 * .6 * eps[:, ad.index("egfr")]), cr)
    Y["cr"] = np.round(cr, 2); Y["egfr"] = egfr_from_cr(Y.cr, np.floor(yas), erk)
    eg = dict(eksen="EGFR", grid=np.array([20, 35, 50, 65, 80, 95, 110, 125]), genis=8, enaz=60)
    for k in ("bun", "k", "hco3"): Y[k] = D(k, **eg)(Y.egfr, erk, z(k))
    mik = np.fmax(sonra("90781000119102"), -9) >= 0; prt = np.fmax(sonra("157141000119108"), -9) >= 0
    A = N.URDACT; za = z("acr")
    Y["acr"] = np.where(prt, D("acr", A >= 300)(yas, erk, za), np.where(mik | (evre > 0), D("acr", (A >= 30) & (A < 300))(yas, erk, za), D("acr", A < 30)(yas, erk, za)))

    # ---- lipid: statin kullanımı ve tanılar
    st = ilac[ilac.ad.str.contains("statin", case=False) & ~ilac.ad.str.contains("nystatin", case=False)]
    stat = np.zeros(len(V), bool); stsure = np.full(len(V), np.nan)
    for r in st.itertuples():
        m = (i == pix[r.PATIENT]) & (t >= np.datetime64(r.bas)) & (t <= np.datetime64(r.son if pd.notna(r.son) else BUGUN))
        stat |= m; stsure[m] = np.fmax(stsure[m], yil(t[m] - np.datetime64(r.bas)))
    hl = np.nan_to_num(sonra("55822004"), nan=-9) >= 0; htg = np.nan_to_num(sonra("302870006"), nan=-9) >= 0
    zl = z("ldl"); sn = N.BPQ101D == 1
    ldl0 = np.where(hl, D("ldl", ~sn & (N.LBDLDL >= 130))(yas, erk, zl), D("ldl", ~sn)(yas, erk, zl))
    ldl1 = np.minimum(D("ldl", sn)(yas, erk, zl), ldl0 * .9)
    Y["ldl"] = gec(ldl0, ldl0, ldl1, np.where(stat, stsure, np.nan), .1)
    isdm = np.nan_to_num(dm, nan=-9) >= 0
    Y["hdl"] = np.where(isdm, D("hdl", ~nd)(yas, erk, z("hdl")), D("hdl", nd)(yas, erk, z("hdl")))
    T, zt = N.LBXTLG, z("tg")
    Y["tg"] = np.where(htg, D("tg", (T >= 150) & (T < 400))(yas, erk, zt), np.where(isdm, D("tg", ~nd & (T < 300))(yas, erk, zt), D("tg", nd & (T < 300))(yas, erk, zt)))
    Y["ldl"], Y["hdl"], Y["tg"] = Y.ldl.round(), Y.hdl.round(), Y.tg.round()
    Y["tc"] = Y.ldl + Y.hdl + Y.tg / 5

    # ---- hemogram: hemoglobin KBH'de NHANES'teki kadar düşer; hct, rbc, mch formülden
    fark = lambda lo, hi: float((lambda q: np.average(q.r, weights=q.WTPH2YR))(HB[(HB.EGFR >= lo) & (HB.EGFR < hi)]))
    HB = N[N.LBXHGB.notna() & N.EGFR.notna() & (N.WTPH2YR > 0)].copy()
    HB["r"] = HB.LBXHGB - D("hgb")(HB.RIDAGEYR, HB.male, np.zeros(len(HB)))
    dus = np.interp(Y.egfr, [22, 37, 52, 70], [fark(15,30), fark(30,45), fark(45,60), 0.])
    Y["hgb"] = (D("hgb")(yas, erk, z("hgb")) + np.minimum(dus, 0)).round(1)
    for k in ("mcv","mchc","rdw","wbc","plt","mpv","na","cl","ca","alb","tp","alt","ast","alp","bil"): Y[k] = D(k)(yas, erk, z(k))
    Y["hct"] = (Y.hgb / Y.mchc * 100).round(1); Y["mcv"] = Y.mcv.round(1)
    Y["rbc"] = (Y.hct * 10 / Y.mcv).round(2); Y["mch"] = Y.hgb / Y.rbc * 10; Y["mchc"] = Y.hgb / Y.hct * 100

    # ---- tansiyon ve BMI
    bp = N.BPQ020
    for k in ("sbp","dbp"):
        zz = z(k)
        Y[k] = gec(D(k, bp == 2)(yas, erk, zz), D(k, (bp == 2) & ((N.SBP >= 135) | (N.DBP >= 85)))(yas, erk, zz), D(k, bp == 1)(yas, erk, zz), ht, .3)
    Y["dbp"] = np.minimum(Y.dbp, Y.sbp - 20)
    Y["bmi"] = np.where(isdm | dmli[i], D("bmi", ~nd)(yas, erk, z("bmi", .05)), D("bmi", nd)(yas, erk, z("bmi", .05)))
    boy = pd.to_numeric(obs[obs.CODE == "8302-2"].drop_duplicates("PATIENT", keep="last").set_index("PATIENT").VALUE).reindex(pat.Id).to_numpy()[i]
    Y["bmi"] = Y.bmi.round(1); Y["kilo"] = Y.bmi * (boy/100)**2

    # ---- uzun tablo
    tid = [f"{a.onek}{x+1:04d}" for x in range(n)]
    ham = lab.assign(v=pd.to_numeric(lab.VALUE, errors="coerce")).drop_duplicates(["i","gun","ad"]).set_index(["i","gun","ad"]).v
    ist = lab[["i","gun","ad"]].drop_duplicates()
    ist = pd.concat([ist, ist[ist.ad == "cr"].assign(ad="egfr"), ist[ist.ad == "egfr"].assign(ad="cr")]).drop_duplicates()
    sat = pd.Series(V.index, pd.MultiIndex.from_frame(V[["i","gun"]]))
    yer = sat.reindex(pd.MultiIndex.from_frame(ist[["i","gun"]])).to_numpy()
    bil = {k: (v[1], v[2], v[3], v[4]) for k, v in TEST.items()} | TUREV
    M = Y[list(bil)].to_numpy(); kol = {k: j for j, k in enumerate(bil)}
    T1 = pd.DataFrame({"hasta_id": np.array(tid)[ist.i], "tarih": ist.gun.dt.strftime("%Y-%m-%d").to_numpy(),
        "test": ist.ad.to_numpy(), "deger": M[yer, ist.ad.map(kol).to_numpy()]})
    for j, c in enumerate(["loinc","test_tr","birim"]): T1[c] = T1.test.map({k: v[j] for k, v in bil.items()})
    T1["deger"] = [round(v, bil[k][3]) for v, k in zip(T1.deger, T1.test)]
    T1["metin_deger"] = None
    T1["kaynak"] = np.where(T1.test.isin([*TUREV, "egfr"]), "hesaplandi", "nhanes_uyarlama")
    T1["synthea_ham_deger"] = ham.reindex(pd.MultiIndex.from_frame(ist[["i","gun","ad"]])).to_numpy()
    h = obs[obs.CODE.isin(HAM) & (obs.gun >= "2016-12-21") & (obs.gun >= obs.PATIENT.map(pat.set_index("Id").BIRTHDATE) + pd.DateOffset(years=18))].drop_duplicates(["PATIENT","gun","CODE"])
    v = pd.to_numeric(h.VALUE, errors="coerce")
    T2 = pd.DataFrame({"hasta_id": np.array(tid)[h.PATIENT.map(pix)], "tarih": h.gun.dt.strftime("%Y-%m-%d"), "test": h.CODE.map({"8302-2":"boy","3016-3":"tsh","6301-6":"inr","72166-2":"sigara"}),
        "deger": v, "loinc": h.CODE, "test_tr": h.CODE.map(lambda c: HAM[c][0]), "birim": h.CODE.map(lambda c: HAM[c][1]),
        "metin_deger": h.VALUE.where(v.isna()), "kaynak": "synthea", "synthea_ham_deger": v})
    tah = pd.concat([T1, T2])[["hasta_id","tarih","loinc","test","test_tr","deger","birim","metin_deger","kaynak","synthea_ham_deger"]]
    tah = tah.sort_values(["hasta_id","tarih","test"]).reset_index(drop=True)

    # ---- tanılar: KBH evresi, obezite ve anemi yeni değerlerle tutarlı hale getirilir
    c = con[~con.CODE.isin([*KBH, OBEZ, ANEMI])].assign(kaynak="synthea")
    k2 = kb[["PATIENT","START","CODE","DESCRIPTION"]].copy()
    k2["STOP"] = k2.groupby("PATIENT").START.shift(-1); k2["kaynak"] = "synthea_duzeltildi"
    def ardisik(test, kosul, kod, acik):               # iki ardışık ölçümde eşik aşımı
        q = T1[T1.test == test].sort_values(["hasta_id","tarih"]); q["x"] = kosul(q)
        q = q[q.x & q.groupby("hasta_id").x.shift(fill_value=False)].drop_duplicates("hasta_id")
        return pd.DataFrame({"PATIENT": pat.Id.to_numpy()[[int(s[1:]) - 1 for s in q.hasta_id]], "START": pd.to_datetime(q.tarih.to_numpy()), "STOP": pd.NaT, "CODE": kod, "DESCRIPTION": acik, "kaynak": "degerden_turetildi"})
    er = dict(zip(tid, pat.male))
    ob = ardisik("bmi", lambda q: q.deger >= 30, OBEZ, "Body mass index 30+ - obesity (finding)")
    an = ardisik("hgb", lambda q: q.deger < np.where(q.hasta_id.map(er), 13, 12), ANEMI, "Anemia (disorder)")
    c = pd.concat([c, k2, ob, an])
    tan = pd.DataFrame({"hasta_id": np.array(tid)[c.PATIENT.map(pix)], "baslangic": c.START.dt.strftime("%Y-%m-%d"), "bitis": c.STOP.dt.strftime("%Y-%m-%d"),
        "snomed": c.CODE, "tani": c.DESCRIPTION, "tani_tr": c.CODE.map(TANI_TR), "kaynak": c.kaynak}).sort_values(["hasta_id","baslangic"])

    F = "Ayşe Fatma Zeynep Elif Emine Hatice Merve Sevgi Hülya Nurten Derya Gülşen Sibel Melek Esra Pınar Filiz Songül Yasemin Aylin".split()
    G = "Mehmet Mustafa Ahmet Ali Hüseyin Hasan İbrahim Murat Osman Yusuf Kemal Orhan Serkan Emre Burak Cemal Halil Tuncay Volkan Erdem".split()
    S = "Yılmaz Kaya Demir Çelik Şahin Yıldız Aydın Öztürk Arslan Doğan Kılıç Aslan Çetin Kara Koç Kurt Özdemir Şimşek Polat Korkmaz Erdoğan Güneş Aksoy Bulut Tekin".split()
    has = pd.DataFrame({"hasta_id": tid, "ad_soyad": [f"{rng.choice(G if m else F)} {rng.choice(S)}" for m in pat.male],
        "cinsiyet": np.where(pat.male, "E", "K"), "dogum_tarihi": pat.BIRTHDATE.dt.strftime("%Y-%m-%d"),
        "yas": BUGUN.year - pat.BIRTHDATE.dt.year - ((pat.BIRTHDATE.dt.month * 100 + pat.BIRTHDATE.dt.day) > BUGUN.month * 100 + BUGUN.day), "sentetik": 1, "synthea_id": pat.Id})
    ila = pd.DataFrame({"hasta_id": np.array(tid)[ilac.PATIENT.map(pix)], "baslangic": ilac.bas.dt.strftime("%Y-%m-%d"), "bitis": ilac.son.dt.strftime("%Y-%m-%d"),
        "rxnorm": ilac.CODE, "ilac": ilac.ad, "recete_sayisi": ilac.n, "neden": ilac.neden, "kaynak": "synthea"}).sort_values(["hasta_id","baslangic"])
    e = enc[enc.START >= "2016-12-21"]
    viz = pd.DataFrame({"hasta_id": np.array(tid)[e.PATIENT.map(pix)], "tarih": e.START.dt.strftime("%Y-%m-%d"), "tur": e.ENCOUNTERCLASS, "aciklama": e.DESCRIPTION, "neden": e.REASONDESCRIPTION, "kaynak": "synthea"}).sort_values(["hasta_id","tarih"])

    if a.sozluk:                                       # Türkçe adlar; İngilizce özgün adlar ve kodlar yerinde kalır
        sz = pd.read_csv(a.sozluk, dtype=str, encoding="utf-8-sig")
        kod_tr = sz[sz.tur == "tani"].drop_duplicates("kod").set_index("kod").turkce
        ad_tr = sz.drop_duplicates("orijinal").set_index("orijinal").turkce
        tan["tani_tr"] = tan.snomed.map(kod_tr)
        ila["ilac_tr"], ila["neden_tr"] = ila.ilac.map(ad_tr), ila.neden.map(ad_tr)
        for k in ("tur", "aciklama", "neden"): viz[k + "_tr"] = viz[k].map(ad_tr)

    db = os.path.join(a.gecici or a.cikti, "sentetik_hastalar.db")
    if os.path.exists(db): os.remove(db)
    with sqlite3.connect(db) as cx:
        for ad_, d in {"hastalar": has, "vizitler": viz, "tanilar": tan, "ilaclar": ila, "tahliller": tah}.items():
            d.to_csv(os.path.join(a.cikti, ad_ + ".csv"), index=False, encoding="utf-8-sig")
            d.to_sql(ad_, cx, index=False)
            cx.execute(f"create index ix_{ad_} on {ad_}(hasta_id)")
            print(ad_, len(d))
    cx.close()

if __name__ == "__main__":
    q = argparse.ArgumentParser()
    q.add_argument("--synthea", required=True); q.add_argument("--nhanes", required=True); q.add_argument("--cikti", default="sentetik")
    q.add_argument("--gecici", help="SQLite dosyası ağ klasöründe yazılamıyorsa yerel klasör")
    q.add_argument("--sozluk", help="turkce_adlar.csv: tanı, ilaç ve vizit adlarının Türkçesi")
    q.add_argument("--onek", default="H", help="hasta_id için tek harflik ön ek")
    main(q.parse_args())
