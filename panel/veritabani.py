"""Panelin veritabanı işleri. Streamlit'ten bağımsızdır, testler doğrudan bunu çağırır.

Hazır sentetik kayıtlar `tahliller` tablosunda durur ve hiç değiştirilmez.
Panelden eklenenler `eklenen_tahliller` tablosuna yazılır; geri alınan satır silinmez, iptal edilir.
"""
import lzma
import os
import shutil
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd

KLASOR = Path(__file__).resolve().parent / "veri"
ARSIV = KLASOR / "sentetik_5000.db.xz"
VERITABANI = KLASOR / "panel.db"

KAYNAK_ADI = {
    "nhanes_uyarlama": "Sentetik (NHANES dağılımından)",
    "hesaplandi": "Sentetik (formülle hesaplandı)",
    "synthea": "Sentetik (Synthea)",
    "synthea_duzeltildi": "Sentetik (Synthea, düzeltildi)",
    "degerden_turetildi": "Sentetik (değerden türetildi)",
    "elle_giris": "Panelden elle eklendi",
    "panelde_hesaplandi": "Panelde hesaplandı (CKD-EPI 2021)",
}

_EK_TABLO = """
CREATE TABLE IF NOT EXISTS eklenen_tahliller (
  id INTEGER PRIMARY KEY,
  grup TEXT NOT NULL,              -- birlikte eklenen satırlar (kreatinin + eGFR)
  hasta_id TEXT NOT NULL,
  tarih TEXT NOT NULL,
  loinc TEXT NOT NULL,
  test TEXT NOT NULL,
  test_tr TEXT NOT NULL,
  deger REAL NOT NULL,
  birim TEXT NOT NULL,
  girilen_deger REAL NOT NULL,     -- birim çevrilmeden önceki hali
  girilen_birim TEXT NOT NULL,
  kaynak TEXT NOT NULL,
  eklenme_zamani TEXT NOT NULL,
  iptal_zamani TEXT
);
CREATE INDEX IF NOT EXISTS ix_eklenen ON eklenen_tahliller(hasta_id);
"""


def hazirla(hedef=VERITABANI, arsiv=ARSIV):
    """İlk açılışta arşivi açar. Yarıda kesilirse bozuk veritabanı kalmaz."""
    hedef = Path(hedef)
    if not hedef.exists():
        gecici = hedef.with_name(f"{hedef.name}.{uuid.uuid4().hex}.tmp")
        try:
            with lzma.open(arsiv, "rb") as kaynak, open(gecici, "wb") as cikti:
                shutil.copyfileobj(kaynak, cikti, 1024 * 1024)
            os.replace(gecici, hedef)
        finally:
            gecici.unlink(missing_ok=True)
    with baglan(hedef) as b:
        b.executescript(_EK_TABLO)
    return hedef


class _Baglanti(sqlite3.Connection):
    """`with` bitince kaydeder ve dosyayı kapatır (Windows'ta açık dosya kilitli kalır)."""

    def __exit__(self, *hata):
        try:
            return super().__exit__(*hata)
        finally:
            self.close()


def baglan(yol=VERITABANI):
    return sqlite3.connect(str(yol), timeout=10, factory=_Baglanti)


def _oku(yol, sql, *parametre):
    with baglan(yol) as b:
        return pd.read_sql_query(sql, b, params=parametre)


def hastalar(yol=VERITABANI):
    return _oku(yol, "SELECT hasta_id, ad_soyad, cinsiyet, dogum_tarihi FROM hastalar ORDER BY hasta_id")


def tahliller(hasta_id, yol=VERITABANI):
    """Sayısal tahliller: hazır kayıtlar ve panelden eklenip iptal edilmeyenler, eskiden yeniye."""
    d = _oku(yol, """
        SELECT tarih, loinc, test, test_tr, deger, birim, kaynak, 0 AS sira
          FROM tahliller WHERE hasta_id = ? AND deger IS NOT NULL
        UNION ALL
        SELECT tarih, loinc, test, test_tr, deger, birim, kaynak, id AS sira
          FROM eklenen_tahliller WHERE hasta_id = ? AND iptal_zamani IS NULL
        ORDER BY tarih, sira""", hasta_id, hasta_id)
    d["tarih"] = pd.to_datetime(d["tarih"])
    d["kaynak_adi"] = d["kaynak"].map(KAYNAK_ADI).fillna(d["kaynak"])
    return d


def ilaclar(hasta_id, yol=VERITABANI):
    d = _oku(yol, """SELECT ilac_tr, ilac, rxnorm, baslangic, bitis, recete_sayisi, neden_tr, kaynak
                     FROM ilaclar WHERE hasta_id = ? ORDER BY baslangic DESC, ilac_tr""", hasta_id)
    for s in ("baslangic", "bitis"):
        d[s] = pd.to_datetime(d[s])
    d["kaynak_adi"] = d["kaynak"].map(KAYNAK_ADI).fillna(d["kaynak"])
    return d


def tanilar(hasta_id, yol=VERITABANI):
    """Bitiş tarihi olmayan hastalık tanıları. Sosyal durum ve bulgu kayıtları alınmaz."""
    d = _oku(yol, """SELECT tani_tr, snomed, MIN(baslangic) AS baslangic FROM tanilar
                     WHERE hasta_id = ? AND bitis IS NULL
                       AND (tani LIKE '%(disorder)' OR snomed IN ('714628002', '44054006', '59621000',
                            '431855005', '431856006', '433144002', '431857002', '162864005', '271737000'))
                     GROUP BY tani_tr, snomed ORDER BY baslangic""", hasta_id)
    d["baslangic"] = pd.to_datetime(d["baslangic"])
    return d


def ekle(hasta_id, satirlar, yol=VERITABANI):
    """Aynı sonuçtan doğan satırları tek işlemde yazar, grup numarasını döndürür."""
    grup, simdi = uuid.uuid4().hex, datetime.now().isoformat(timespec="seconds")
    with baglan(yol) as b:
        b.executemany("""INSERT INTO eklenen_tahliller
            (grup, hasta_id, tarih, loinc, test, test_tr, deger, birim,
             girilen_deger, girilen_birim, kaynak, eklenme_zamani)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            [(grup, hasta_id, s["tarih"].isoformat(), s["loinc"], s["test"], s["test_tr"], s["deger"], s["birim"],
              s["girilen_deger"], s["girilen_birim"], s["kaynak"], simdi) for s in satirlar])
    return grup


def eklenenler(hasta_id, yol=VERITABANI):
    return _oku(yol, """SELECT grup, tarih, test_tr, deger, birim, girilen_deger, girilen_birim, kaynak, eklenme_zamani
                        FROM eklenen_tahliller WHERE hasta_id = ? AND iptal_zamani IS NULL
                        ORDER BY id DESC""", hasta_id)


def geri_al(grup, yol=VERITABANI):
    with baglan(yol) as b:
        b.execute("UPDATE eklenen_tahliller SET iptal_zamani = ? WHERE grup = ? AND iptal_zamani IS NULL",
                  (datetime.now().isoformat(timespec="seconds"), grup))
