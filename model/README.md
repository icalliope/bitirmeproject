# Diyabet modeli

NHANES 2021-2023 verisinde **mevcut** diyabeti sınıflandıran model ve kontrolü. Gelecekteki diyabet riskini tahmin etmez. Sentetik hastalar burada kullanılmaz.

Çalıştırma (reponun ana klasöründe, yaklaşık 1 dakika):

```
pip install -r model/requirements.txt
python model/diyabet_modeli.py
```

| Dosya | İçinde ne var? |
|---|---|
| `diyabet_modeli.py` | Veri birleştirme, etiket, eğitim, eşik, kalibrasyon, SHAP |
| `sonuclar.json` | Bütün sayılar |
| `kalibrasyon.png`, `shap_onem.png` | HbA1c ve glukozsuz modelin grafikleri |

## Özet (test grubu, 1146 kişi)

| Model | Etiket | ROC-AUC | Duyarlılık | Kesinlik |
|---|---|---|---|---|
| XGBoost, HbA1c ve glukoz dahil | Tanılı | 0,959 | %84 | %66 |
| Yalnız HbA1c | Tanılı | 0,943 | %80 | %66 |
| XGBoost, HbA1c ve glukoz yok | Mevcut diyabet | 0,878 | %80 | %46 |

- **Tanılı:** kişi "doktor diyabet dedi" demiş. **Mevcut diyabet:** tanılı ya da HbA1c ≥ %6,5 ya da açlık glukozu ≥ 126 mg/dL. Tek ölçüme dayandığı için klinik tanı değildir.
- Bölme %60 eğitim, %20 doğrulama, %20 test. Eşik yalnızca doğrulama verisinde seçilir (hedef duyarlılık 0,80).
- Osmolalite bilerek dışarıda: NHANES onu glukozdan hesaplar, yani glukozu gizlice modele taşır.
- 50 farklı bölmede mevcut diyabet modelinin ROC-AUC ortalaması 0,870, duyarlılığı %71 ile %86 arasında.
