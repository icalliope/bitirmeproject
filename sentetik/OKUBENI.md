# Sentetik hasta verisi

961 yetişkin, uydurma hasta. Hiçbiri gerçek kişi değil, isimler rastgele. Panel demosu için üretildi; risk modelinin başarısını ölçmek için kullanılmamalı.

## Dosyalar
- `sentetik_hastalar.db`: SQLite. Tablolar: `hastalar`, `tahliller`, `tanilar`, `ilaclar`, `vizitler`. Hepsi `hasta_id` ile bağlanır.
- Aynı tabloların CSV halleri.
- `demo_hastalar.csv`: demoda gösterilebilecek 10 diyabetli hasta ve seçilme nedeni.
- `dagilim_kontrolu.png`: NHANES, uyarlanmış ve ham Synthea değerlerinin karşılaştırması.
- `sentetik_uret.py`, `synthea_ayar.properties`, `synthea_ham_csv.zip`: tekrar üretmek için.

## Hangi bilgi nereden geliyor?
| Bilgi | Kaynak |
|---|---|
| Hasta, yaş, cinsiyet, vizit tarihleri, hangi testin ne zaman istendiği, ilaçlar, çoğu tanı | Synthea |
| HbA1c, glukoz, elektrolitler, lipidler, hemogram, karaciğer testleri, BUN, ACR, tansiyon, BMI | NHANES 2021-2023 dağılımından yeniden üretildi (`nhanes_uyarlama`) |
| Kreatinin, eGFR, total kolesterol, hematokrit, eritrosit, MCH, kilo | Uyarlanmış değerlerden formülle (`hesaplandi`) |
| Boy, TSH, INR, sigara | Synthea, değiştirilmedi (`synthea`) |
| KBH evresi | Synthea; evrenin geri gittiği kayıtlar çıkarıldı (`synthea_duzeltildi`) |
| Obezite, anemi | Yeni BMI ve hemoglobinden: iki ardışık ölçümde BMI ≥ 30; Hb erkekte < 13, kadında < 12 (`degerden_turetildi`) |

Her tahlil satırında `kaynak` ve Synthea'nın ilk değeri (`synthea_ham_deger`) durur.

## Neden ham Synthea değerleri kullanılmadı?
İnsülin kullanan diyabetlilerde HbA1c 2.5-3.9, aynı hastada birkaç hafta arayla 4.9 ve 24 kreatinin, kreatininle uyuşmayan eGFR çıktı.

## Yöntem
1. Her hastanın her test için NHANES içinde bir sırası (yüzdeliği) var. Testler arası sıra ilişkisi NHANES'ten öğrenildi (ör. HbA1c-glukoz).
2. Yüzdelik; yaş, cinsiyet ve gruba göre (diyabet, prediyabet, hipertansiyon, statin) NHANES değerine çevrilir. NHANES örneklem ağırlıkları kullanıldı.
3. HbA1c, tanıya giden 3 yılda 6.4'e tırmanır, tanı günü ≥ 6.5 olur, sonra tedavi altındaki diyabetli dağılımına yaklaşır.
4. eGFR, KBH evresi tarihlerine oturur. Kreatinin, CKD-EPI 2021 formülünün tersinden hesaplanır.

## Sınırlar
- **Zaman içindeki değişim NHANES'ten gelmiyor.** NHANES herkesi bir kez ölçer. Trendin hızı ve dalgalanması varsayımdır; ölçümler arası dalgalanma için yayımlanmış biyolojik değişkenlik değerleri kullanıldı (https://westgard.com/biodatabase1.htm), ACR, tansiyon ve BMI için tahmin.
- İlaç başlayınca HbA1c düşmesi modellenmedi; düşüş tanı tarihine bağlı. LDL ise statin başlangıcına bağlı.
- NHANES ABD verisidir, Türkiye'yi temsil etmez.
- KBH tanısı olmadığı halde son iki eGFR'si 60'ın altında olan 44 hasta var. Bilerek bırakıldı: panelin uyarı kuralı için örnek.
- Böbrek nakli, nakil bekleme veya son dönem yetmezlik kaydı olan 39 hasta çıkarıldı. KBH evre 4 hastası kalmadı.
- Diyabetlilerde trigliserid NHANES'ten yüksek (ortanca 183'e karşı 130), çünkü Synthea neredeyse hepsine hipertrigliseridemi tanısı koyuyor.
- İlaçlar Synthea'nın ABD kurallarından gelir; aynı anda iki doz simvastatin gibi tuhaflıklar olabilir. Kayıtlar son 10 yılı kapsadığı için eski ilaçların başlangıcı geç görünebilir.
- Glukozun açlık durumu belli değildir.
- Türkçe şikâyet metni yoktur.

## Tekrar üretme
```
java -Duser.language=en -Duser.country=US -jar synthea-with-dependencies.jar -p 1000 -s 20261222 -cs 20261222 -a 18-90 -r 20261221 -e 20261221 -c synthea_ayar.properties Massachusetts
pip install pandas numpy scipy
python sentetik_uret.py --synthea output/csv --nhanes NHANES --cikti sentetik
```
Synthea sürümü değişirse hastalar da değişir. Bu verinin ham hali `synthea_ham_csv.zip` içindedir; oradan ikinci adım aynı sonucu verir. Kullanılan jar: 18 Aralık 2026 tarihli master-branch-latest, SHA-256 `02c8d449dc1c0880ce9982f483952b50b544413d3dc0352da50dc1821839ec31`.
