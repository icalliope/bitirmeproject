"""Paneli tarayıcısız çalıştırır: demo hastalarının hepsi hatasız açılmalı, yeni tahlil eklenip geri alınabilmeli."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from streamlit.testing.v1 import AppTest

import veritabani


class Ekran(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # asıl veri/panel.db dosyasına dokunulmaz
        klasor = tempfile.TemporaryDirectory()
        cls.addClassCleanup(klasor.cleanup)
        yama = mock.patch.object(veritabani, "VERITABANI", Path(klasor.name) / "test.db")
        yama.start()
        cls.addClassCleanup(yama.stop)

    def setUp(self):
        self.e = AppTest.from_file("app.py", default_timeout=60).run()
        self.assertFalse(self.e.exception)

    def test_demo_hastalari(self):
        secenekler = self.e.sidebar.radio[0].options
        self.assertEqual(len(secenekler), 7)
        for i in range(len(secenekler)):
            self.e.sidebar.radio[0].set_value(["B1408", "B1830", "B3265", "B0031", "B0358", "B0402", "B0004"][i]).run()
            self.assertFalse(self.e.exception, secenekler[i])

    def test_ekle_geri_al(self):
        self.e.sidebar.radio[0].set_value("B0402").run()
        uyari = "HbA1c tanı eşiğinde, kayıtlı diyabet tanısı yok"
        gorunen = lambda: " ".join(m.value for m in self.e.markdown)
        self.assertNotIn(uyari, gorunen())
        deger = next(t for t in self.e.text_input if t.label == "Değer")
        deger.set_value("6,8").run()
        next(b for b in self.e.button if b.label == "Kaydet").click().run()
        self.assertFalse(self.e.exception)
        self.assertIn(uyari, gorunen())
        next(b for b in self.e.button if b.label == "Geri al").click().run()
        self.assertNotIn(uyari, gorunen())


if __name__ == "__main__":
    unittest.main()
