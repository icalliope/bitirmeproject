# Bitirme Projesi: Dahiliye için klinik karar destek paneli

Dahiliye polikliniğinde hekime yardımcı olacak bir karar destek panelinin verileri ve veri üretim kodu. Son karar her zaman hekimindir. Demo paneli `panel/` klasöründedir; risk modeli henüz bu repoda değil.

> **Bu repodaki hastalar sentetiktir (uydurmadır).** İsimler dahil hiçbir hasta kaydı gerçek bir kişiye ait değildir. NHANES klasörü ise ABD'de CDC'nin yayımladığı, kimlik bilgisi içermeyen, herkese açık gerçek araştırma verisidir.

## Klasörler

| Klasör | İçinde ne var? |
|---|---|
| `panel/` | Türkçe demo paneli. Windows'ta `PANELI_AC.bat` ile açılır, 5.014 hastanın sıkıştırılmış veritabanı içindedir. Ayrıntılar: [OKUBENI](panel/OKUBENI.md) |
| `NHANES/` | NHANES Ağustos 2021 - Ağustos 2023 verisinden 16 ham tablo (`.xpt`). Tablolar `SEQN` ile birleşir. |
| `sentetik/` | 961 sentetik yetişkin hasta: veritabanı, CSV'ler, demo hastaları, üretim kodu ve ham Synthea çıktısı. Ayrıntılar: [OKUBENI](sentetik/OKUBENI.md) |
| `sentetik_5000/` | 5.014 sentetik hastalık setin üretim kodu, Türkçe ad sözlüğü ve ham Synthea çıktısı. Ayrıntılar: [OKUBENI](sentetik_5000/OKUBENI.md) |

5.000'lik setin veritabanı (184 MB) ve CSV'leri repoda **yoktur**, çünkü GitHub 100 MB'tan büyük dosyaları kabul etmez. Veritabanının sıkıştırılmış hali `panel/veri/` içindedir. CSV'ler aşağıdaki adımlarla yeniden üretilir.

## 5.000'lik seti yeniden üretme

Python 3 yeterlidir, Synthea kurmaya gerek yoktur. Komutlar reponun ana klasöründe çalıştırılır:

```
pip install -r requirements.txt
python -m zipfile -e sentetik_5000/synthea_ham_csv.zip ham_5000
python sentetik_5000/sentetik_uret.py --synthea ham_5000 --nhanes NHANES --cikti yeni_5000 --onek B --sozluk sentetik_5000/turkce_adlar.csv
```

Sonuç `yeni_5000/` klasörüne yazılır: beş CSV ve `sentetik_hastalar.db` (OKUBENI'de adı `sentetik_5000.db` olarak geçer). Yaklaşık 1,5 GB boş disk alanı gerekir.

## Bilinmesi gerekenler

- Sentetik veri panel içindir, risk modelinin başarısını ölçmek için kullanılmamalıdır.
- Tahlil değerlerinin zaman içindeki değişimi bir varsayımdır; NHANES herkesi bir kez ölçer.
- NHANES ABD verisidir, Türkiye'yi temsil etmez.
- Türkçe tanı ve ilaç adları makine çevirisidir, bir hekim kontrol etmemiştir.

## Kaynaklar

- NHANES: https://wwwn.cdc.gov/nchs/nhanes/
- Synthea: https://github.com/synthetichealth/synthea
