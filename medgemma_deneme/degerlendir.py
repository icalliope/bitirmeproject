"""Şikâyet denemesi. Kullanım:
  python degerlendir.py sozluk
  python degerlendir.py medgemma2:e4b-q4_K_M        (Ollama açık olmalı)
Ham cevaplar ve puanlar sonuc_<ad>.json dosyasına yazılır.
"""
import json, os, re, sys, time, urllib.request
import sozluk

BURASI = os.path.dirname(os.path.abspath(__file__))
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")

# Sabit listeyi modele de veriyoruz: iki yöntem aynı belirti kodlarını kullanıyor.
KOMUT = """Türkçe hasta şikâyetinden bilgi çıkar. Tanı koyma, tahmin yapma, yalnızca metinde yazanı kullan.

Belirti kodları: {kodlar}

Kurallar:
- Metinde geçen her belirti için bir kayıt yaz. Listede olmayan şeyleri yazma.
- durum: hasta belirtiyi şu an yaşıyorsa "var", yaşamadığını veya geçtiğini söylüyorsa "yok".
- Başka bir kişiye ait bilgileri yazma.
- sure_sayi ve sure_birim: belirtinin ne zamandır sürdüğü. Metinde yoksa null yaz.
- Belirti yoksa boş liste döndür.

Örnek: "1 aydır dişlerim çok kaşınıyor, burnum da akıyor ama kabız değilim" ->
{{"belirtiler":[{{"belirti":"kasinti","durum":"var","sure_sayi":1,"sure_birim":"ay"}},{{"belirti":"kabizlik","durum":"yok","sure_sayi":null,"sure_birim":null}}]}}

Şikâyet: "{metin}"
JSON:"""
BIRIM = {"gun": 1, "hafta": 7, "ay": 30, "yil": 365}
SEMA = {"type": "object", "required": ["belirtiler"], "properties": {"belirtiler": {
    "type": "array", "maxItems": 15, "items": {"type": "object",
    "required": ["belirti", "durum", "sure_sayi", "sure_birim"], "properties": {
        "belirti": {"type": "string", "enum": sozluk.ADLAR},
        "durum": {"type": "string", "enum": ["var", "yok"]},
        "sure_sayi": {"type": ["number", "null"]},
        "sure_birim": {"type": ["string", "null"], "enum": [*BIRIM, None]}}}}}}


# Bilgisayarda vekil sunucu ayarı olsa da yerel Ollama'ya doğrudan bağlan
ACICI = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def modele_sor(model, metin):
    govde = {"model": model, "stream": False, "format": SEMA, "think": False,
             "messages": [{"role": "user", "content": KOMUT.format(kodlar=", ".join(sozluk.ADLAR), metin=metin)}],
             "options": {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": 700}}
    istek = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(govde).encode(),
                                   {"Content-Type": "application/json"})
    with ACICI.open(istek, timeout=1800) as c:   # ilk soruda model belleğe yüklenir
        return json.load(c)["message"]["content"]


def coz(ham):
    """Model cevabını ortak biçime çevirir. Okunamıyorsa None."""
    try:
        kayitlar = json.loads(ham)["belirtiler"]
        cikti = {}
        for k in kayitlar:
            s, b = k.get("sure_sayi"), k.get("sure_birim")
            gun = s * BIRIM[b] if s is not None and b else None
            cikti.setdefault(k["belirti"], {"belirti": k["belirti"], "durum": k["durum"], "sure_gun": gun})
        return list(cikti.values())
    except (ValueError, KeyError, TypeError):
        return None


def sure_dogru(beklenen, bulunan):
    if beklenen is None or bulunan is None:
        return beklenen is bulunan
    alt, ust = beklenen if isinstance(beklenen, list) else (beklenen, beklenen)
    return alt * 0.95 <= bulunan <= ust * 1.05


def f1(dp, yp, yn):
    k = dp / (dp + yp) if dp + yp else 0
    d = dp / (dp + yn) if dp + yn else 0
    return {"kesinlik": round(k, 3), "duyarlilik": round(d, 3), "f1": round(2 * k * d / (k + d), 3) if k + d else 0,
            "dogru": dp, "fazladan": yp, "kacan": yn}


def puanla(ornekler, tahminler):
    say = {"var": [0, 0, 0], "yok": [0, 0, 0]}
    sure_d = sure_t = yazan_d = yazan_t = ters = tam = 0
    hatalar = []
    for o, t in zip(ornekler, tahminler):
        t = t or []
        v = {k["belirti"]: k["sure_gun"] for k in t if k["durum"] == "var"}
        y = {k["belirti"] for k in t if k["durum"] == "yok"}
        for ad, b, g in (("var", set(v), set(o["var"])), ("yok", y, set(o["yok"]))):
            say[ad][0] += len(b & g); say[ad][1] += len(b - g); say[ad][2] += len(g - b)
        ters += len(set(v) & set(o["yok"])) + len(y & set(o["var"]))
        ys = []
        for ad, g in o["var"].items():
            if g not in ("?", None):         # metinde süresi yazan her belirti; kaçan belirti yanlış sayılır
                yazan_t += 1
                yazan_d += ad in v and sure_dogru(g, v[ad])
            # "sure" ise yalnızca yöntemin bulduğu belirtilerde ölçülür, paydası yönteme göre değişir
            if ad in v and g != "?":
                sure_t += 1
                if sure_dogru(g, v[ad]): sure_d += 1
                else: ys.append(f"{ad}: beklenen {g}, bulunan {v[ad]}")
        h = {"id": o["id"], "metin": o["metin"], "kacan": sorted(set(o["var"]) - set(v)),
             "fazladan": sorted(set(v) - set(o["var"])), "kacan_yok": sorted(set(o["yok"]) - y),
             "fazladan_yok": sorted(y - set(o["yok"])), "yanlis_sure": ys}
        if any(h[k] for k in h if k not in ("id", "metin")): hatalar.append(h)
        else: tam += 1
    return {"var_olan": f1(*say["var"]), "olumsuz": f1(*say["yok"]), "var_yok_karisan": ters,
            "sure_metinde_yazan": {"dogru": yazan_d, "toplam": yazan_t},
            "sure": {"dogru": sure_d, "toplam": sure_t}, "tamamen_dogru_sikayet": tam,
            "sikayet": len(ornekler), "hatalar": hatalar}


if __name__ == "__main__":
    ad = sys.argv[1]
    ornekler = json.load(open(os.path.join(BURASI, "sikayetler.json"), encoding="utf-8"))
    kayit, tahminler = [], []
    for o in ornekler:
        t0 = time.time()
        if ad == "sozluk":
            ham, t = None, sozluk.cikar(o["metin"])
        else:
            ham = modele_sor(ad, o["metin"]); t = coz(ham)
        tahminler.append(t)
        kayit.append({"id": o["id"], "ham": ham, "tahmin": t, "saniye": round(time.time() - t0, 1)})
        if ad != "sozluk": print(o["id"], kayit[-1]["saniye"], "sn", flush=True)
    p = puanla(ornekler, tahminler)
    p["okunamayan_cevap"] = sum(t is None for t in tahminler)
    dosya = os.path.join(BURASI, "sonuc_" + re.sub(r"\W+", "_", ad) + ".json")
    json.dump({"yontem": ad, "puan": p, "cevaplar": kayit}, open(dosya, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in p.items() if k != "hatalar"}, ensure_ascii=False, indent=1))
