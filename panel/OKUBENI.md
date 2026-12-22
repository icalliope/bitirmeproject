# Dahiliye demo paneli

Sentetik 5.014 hastanın kayıtlarından üç sabit soruyu yanıtlayan ve yeni tahlil eklenebilen Türkçe panel. Yanıtlar doğrudan veritabanından hesaplanır; yapay zekâ ve risk skoru yoktur.

## Windows'ta açma
1. Zip'e sağ tıkla, "Tümünü ayıkla" de. (GitHub'dan indirdiysen `panel` klasörünü aç.)
2. `PANELI_AC.bat` dosyasına çift tıkla. Windows uyarı verirse "Ek bilgi", sonra "Yine de çalıştır".
3. İlk açılışta gerekli paketler kurulur: internet gerekir, birkaç dakika sürebilir. Sonraki açılışlar internetsiz çalışır.
4. Panel tarayıcıda açılır. Kapatmak için siyah pencereyi kapat.

Bilgisayarda 64 bit Python 3.9 veya üstü ya da Anaconda olmalı. Yaklaşık 1 GB boş alan gerekir.

Elle açmak (Windows, macOS, Linux):
```
cd panel
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

## Hocaya gösterirken örnek akış
1. **Pınar Öztürk:** HbA1c sekmesi, ilaçlar, sonra Kreatinin/eGFR.
2. **Hasan Aksoy:** eGFR uzun süredir 60'ın altında, KBH tanısı kayıtlı değil. Uyarının kuralı ve dayanağı ekranda.
3. **Kemal Polat:** "Yeni tahlil ekle", HbA1c için önce `53` yaz (yanlış birim yakalanır), sonra `6,8` yazıp kaydet. Uyarı ve grafik anında güncellenir. Bitince "Geri al".
4. **Derya Kara:** HbA1c ve eGFR kaydı yok; panel bunu "normal" saymaz.

## Uyarı kuralları
| Kural | Dayanak |
|---|---|
| Son HbA1c ≥ %6,5 ve tip 2 diyabet tanısı kayıtlı değil | [ADA Standards of Care 2026, Bölüm 2](https://pmc.ncbi.nlm.nih.gov/articles/PMC12690183) |
| Ardışık eGFR < 60 ölçümleri en az 90 güne yayılıyor | [KDIGO 2024](https://kdigo.org/wp-content/uploads/2024/03/KDIGO-2024-CKD-Guideline.pdf) |
| Son iki eGFR arasında %20'den fazla değişim | [KDIGO 2024, 2.1.3](https://kdigo.org/wp-content/uploads/2026/05/KDIGO-2024-CKD-Guideline-Summary-Recommendations-and-Practice-Points.pdf) |

## Yeni tahlilde yapılan kontroller
- **Birim:** test başına izin verilen birimler, otomatik çevirme (ör. µmol/L kreatinin), yanlış birim şüphesinde öneri.
- **Mantık:** olası olmayan değer ve gelecek tarih kaydedilmez; önceki sonuçtan çok farklıysa onay istenir. Bu sınırlar veri girişi için seçilmiş geniş sınırlardır, klinik referans aralığı değildir ve bir hekim kontrol etmemiştir.
- **Tekrar:** aynı hasta, test, tarih ve değer ikinci kez kaydedilmez. Aynı güne farklı değer onay ister.
- Kreatinin eklenince eGFR, CKD-EPI 2021 ile otomatik hesaplanır.

Eklenenler `veri/panel.db` içinde ayrı bir tabloda (`eklenen_tahliller`) durur, hazır kayıtlar değişmez. Her şeyi sıfırlamak için panel kapalıyken `veri/panel.db` dosyasını sil; ilk açılışta yeniden oluşur.

## Sınırlar
- Hastalar uydurma, değerlerin zaman içindeki değişimi simülasyondur. Gerçek hasta verisi girme: giriş ekranı, yetkilendirme ve şifreleme yok.
- Tanı ve ilaç adları makine çevirisidir.
- Hastane sistemi (HBYS, FHIR) bağlantısı yok. LOINC kodları ileride bağlanabilmesi için saklanıyor.

## Dosyalar
`app.py` ekran, `cevaplar.py` sorular ve kurallar, `giris.py` giriş kontrolleri, `veritabani.py` kayıt, `test_panel.py` ve `test_ekran.py` testler (`python -m unittest test_panel test_ekran`).
