# 5.000 hastalık sentetik veri

5.014 yetişkin, uydurma hasta (2.419 erkek, 2.595 kadın), son 10 yıl. 455'i tip 2 diyabetli, 2.390'ı prediyabetli, 1.374'ü hipertansiyonlu. Hiçbiri gerçek kişi değil, isimler rastgele. Panel için üretildi; risk modelinin başarısını ölçmek için kullanılmamalı.

Hasta numaraları `B` ile başlar (B0001...). `sentetik/` klasöründeki 961 hastalık demo seti `H` ile başlar; iki set farklı hastalardır.

## Dosyalar
- `sentetik_5000.db`: SQLite. `hastalar` (5.014), `tahliller` (1.202.083), `tanilar` (194.947), `ilaclar` (50.750), `vizitler` (210.629). Hepsi `hasta_id` ile bağlanır.
- Aynı tabloların CSV halleri. `tahliller.csv` 1,2 milyon satırdır, Excel tamamını açamaz; veritabanını kullan.
- `turkce_adlar.csv`: Türkçe ad sözlüğü. Düzeltmek istediğin adı burada değiştirip betiği yeniden çalıştırabilirsin.
- `dagilim_kontrolu.png`: NHANES, uyarlanmış ve ham Synthea karşılaştırması.
- `sentetik_uret.py`, `synthea_ayar.properties`, `synthea_ham_csv.zip`: tekrar üretmek için.

## Türkçe adlar
Bütün tanı, ilaç, vizit ve neden kayıtlarının Türkçesi var: `tani_tr`, `ilac_tr`, `aciklama_tr`, `neden_tr`, `tur_tr`, `test_tr`. İngilizce özgün adlar ile LOINC, SNOMED ve RxNorm kodları yanlarında durur. Çeviriler makine çevirisidir, bir hekim kontrol etmedi.

## Hangi bilgi nereden geliyor?
- **Synthea:** hasta, vizit tarihleri, hangi testin ne zaman istendiği, ilaçlar, çoğu tanı, boy, TSH, INR, sigara.
- **NHANES 2021-2023 dağılımı:** diğer tahliller, tansiyon, BMI (`kaynak = nhanes_uyarlama`). Synthea'nın ilk değeri `synthea_ham_deger` sütunundadır.
- **Formül:** kreatinin, eGFR, total kolesterol, hematokrit, eritrosit, MCH, kilo (`hesaplandi`).
- **Yeni değerlerden:** obezite ve anemi tanısı. KBH evresinin geri gittiği kayıtlar çıkarıldı.

Yöntemin tamamı `sentetik/OKUBENI.md` içindedir. Tek fark: burada tanıdan sonra HbA1c'nin kısa sürede değişmesi sınırlandı (0,5 puan + ayda 0,6 puan).

## Sınırlar
- Zaman içindeki değişim NHANES'ten gelmez, varsayımdır. NHANES herkesi bir kez ölçer.
- İlaç başlayınca HbA1c düşmesi modellenmedi; düşüş tanı tarihine bağlıdır.
- İlaçlar ve tanı sıklıkları Synthea'nın ABD kurallarından gelir; ABD'ye özgü veya artık kullanılmayan ilaçlar ve tuhaf kombinasyonlar olabilir.
- KBH tanısı olmadığı halde son iki eGFR'si 60'ın altında olan 239 hasta var. Bilerek bırakıldı, uyarı kuralı için örnektir.
- Böbrek nakli, nakil bekleme veya son dönem yetmezlik kaydı olan 236 hasta çıkarıldı. KBH evre 4 hastası yok.
- Diyabetlilerde trigliserid NHANES'ten yüksektir (ortanca 183'e karşı 130).
- 11 hastanın hiç tahlili yok. Bir hasta 21 Aralık 2026 itibarıyla 18 yaşını birkaç gün sonra dolduruyor.
- Türkçe şikâyet metni yoktur.

## Tekrar üretme
```
python sentetik_uret.py --synthea <zipten çıkan klasör> --nhanes NHANES --cikti yeni --onek B --sozluk turkce_adlar.csv
```
Synthea ayarı: `-p 5250 -s 5000 -cs 5000 -a 18-90 -r 20261221 -e 20261221`, 18 Aralık 2026 tarihli master-branch-latest.
