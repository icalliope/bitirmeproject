"""Çalıştırma: python -m unittest test_panel test_ekran   (panel klasöründe)"""
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path

import pandas as pd

import cevaplar as c
import giris
import veritabani as vt

BUGUN = date(2026, 12, 22)
HASTA = {"dogum_tarihi": "1970-06-15", "cinsiyet": "E"}


def gecmis(*satirlar):
    d = pd.DataFrame(satirlar, columns=["test", "tarih", "deger"])
    d["tarih"] = pd.to_datetime(d["tarih"])
    return d


def tani(*kodlar):
    return pd.DataFrame({"snomed": list(kodlar)}, dtype=object)


def dene(test, metin, birim, mevcut=None, tarih=BUGUN):
    return giris.kontrol_et(HASTA, test, tarih, metin, birim, gecmis() if mevcut is None else mevcut, BUGUN)


class Giris(unittest.TestCase):
    def test_sayi_okuma(self):
        self.assertEqual(giris.sayi_oku("7,2"), 7.2)
        self.assertEqual(giris.sayi_oku(" 7.2 "), 7.2)
        for kotu in ("", "abc", "1.234,5", "-3", "<0,5", "nan", "7,"):
            self.assertIsNone(giris.sayi_oku(kotu), kotu)

    def test_birim_cevirme(self):
        for test, metin, birim, beklenen in (("a1c", "53", "mmol/mol", 7.0), ("glu", "7", "mmol/L", 126),
                                             ("cr", "88,4", "µmol/L", 1.0), ("bun", "42,8", "mg/dL (üre olarak)", 20)):
            self.assertEqual(dene(test, metin, birim)["satirlar"][0]["deger"], beklenen, test)

    def test_yanlis_birim_engellenir_ve_oneri_verir(self):
        for test, metin, birim, oneri in (("cr", "88", "mg/dL", "µmol/L"), ("a1c", "53", "%", "mmol/mol"),
                                          ("glu", "7", "mg/dL", "mmol/L"), ("hgb", "140", "g/dL", "g/L")):
            s = dene(test, metin, birim)
            self.assertIn(oneri, s["hatalar"][0])
            self.assertEqual(s["satirlar"], [])

    def test_tarih(self):
        self.assertTrue(dene("a1c", "7", "%", tarih=date(2026, 12, 23))["hatalar"])
        self.assertTrue(dene("a1c", "7", "%", tarih=date(1970, 6, 14))["hatalar"])

    def test_tekrar_ve_ayni_gun(self):
        m = gecmis(("a1c", "2026-12-22", 7.2))
        self.assertIn("zaten kayıtlı", dene("a1c", "7,2", "%", m)["hatalar"][0])
        farkli = dene("a1c", "7,5", "%", m)
        self.assertEqual((len(farkli["hatalar"]), len(farkli["onaylar"])), (0, 1))

    def test_buyuk_fark_onay_ister(self):
        m = gecmis(("k", "2026-01-01", 4.0))
        self.assertTrue(dene("k", "6,5", "mmol/L", m)["onaylar"])
        self.assertFalse(dene("k", "4,3", "mmol/L", m)["onaylar"])

    def test_kreatinin_egfr_uretir(self):
        s = dene("cr", "1", "mg/dL")["satirlar"]
        self.assertEqual([x["test"] for x in s], ["cr", "egfr"])
        self.assertEqual(s[1]["deger"], 88)  # 56 yaş, erkek: 142 * (1/0,9)^-1,2 * 0,9938^56 = 88,3
        self.assertEqual(len(dene("cr", "0,6", "mg/dL", tarih=date(1985, 1, 1))["satirlar"]), 1)


class Kurallar(unittest.TestCase):
    def test_hba1c(self):
        m = gecmis(("a1c", "2026-01-01", 6.5))
        self.assertIn("ikinci bir sonuçla", c.uyarilar(m, tani())[0]["ayrinti"])
        self.assertEqual(c.uyarilar(m, tani(c.DIYABET)), [])
        self.assertEqual(c.uyarilar(gecmis(("a1c", "2026-01-01", 6.4)), tani()), [])

    def test_egfr_uc_ay(self):
        self.assertEqual(c.uyarilar(gecmis(("egfr", "2026-01-01", 55), ("egfr", "2026-03-31", 55)), tani()), [])
        uzun = c.uyarilar(gecmis(("egfr", "2026-01-01", 55), ("egfr", "2026-04-01", 55)), tani())
        self.assertIn("Kayıtlı KBH tanısı yok", uzun[0]["ayrinti"])
        arada = gecmis(("egfr", "2025-01-01", 55), ("egfr", "2026-01-01", 60), ("egfr", "2026-04-01", 55))
        self.assertEqual(c.uyarilar(arada, tani()), [])

    def test_egfr_yuzde_yirmi(self):
        self.assertEqual(c.uyarilar(gecmis(("egfr", "2026-01-01", 100), ("egfr", "2026-02-01", 80)), tani()), [])
        self.assertEqual(len(c.uyarilar(gecmis(("egfr", "2026-01-01", 100), ("egfr", "2026-02-01", 79)), tani())), 1)

    def test_eksik_veri_normal_sayilmaz(self):
        self.assertIn("normal olduğu anlamına gelmez", c.hba1c_yaniti(gecmis(), BUGUN)[0])
        self.assertIn("normal olduğu anlamına gelmez", c.bobrek_yaniti(gecmis(), BUGUN)[0])


class Veritabani(unittest.TestCase):
    def test_ekle_geri_al(self):
        with tempfile.TemporaryDirectory() as k:
            yol = Path(k) / "t.db"
            with vt.baglan(yol) as b:
                b.execute("CREATE TABLE tahliller (hasta_id, tarih, loinc, test, test_tr, deger REAL, birim, kaynak)")
            vt.hazirla(yol)
            grup = vt.ekle("X", dene("cr", "88,4", "µmol/L")["satirlar"], yol)
            d = vt.tahliller("X", yol)
            self.assertEqual(list(d["test"]), ["cr", "egfr"])
            self.assertEqual(vt.eklenenler("X", yol)["girilen_birim"][0], "µmol/L")
            vt.geri_al(grup, yol)
            self.assertTrue(vt.tahliller("X", yol).empty)
            with vt.baglan(yol) as b:  # iptal edilen satır silinmez
                self.assertEqual(b.execute("SELECT COUNT(*) FROM eklenen_tahliller").fetchone()[0], 2)
            with self.assertRaises(sqlite3.ProgrammingError):
                b.execute("SELECT 1")


if __name__ == "__main__":
    unittest.main()
