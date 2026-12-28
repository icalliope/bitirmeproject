# MedGemma ile Türkçe şikâyet denemesi

Soru: MedGemma 2, hastanın serbest Türkçe şikâyetinden belirtiyi, olumsuzluğu ("ateşim yok") ve süreyi basit bir kelime listesinden daha iyi çıkarabiliyor mu?

> 30 şikâyeti yapay zekâ (Claude) yazdı, **gerçek hasta metni değildir**. Beklenen cevapları da Claude yazdı, bir hekim kontrol etmedi. 30 örnek yön gösterir, kesin sonuç değildir.

## Sonuç

| Ölçüm | Kelime listesi | MedGemma 2 E4B (4-bit) |
|---|---|---|
| Belirti bulma, F1 | 0,74 | 0,92 |
| Kaçan belirti (43 içinde) | 14 | 2 |
| Fazladan belirti | 6 | 5 |
| "Yok" denen belirtiyi yakalama, F1 | 0,76 | 0,87 |
| Süre (bulunan belirtilerde) | 18/26 | 35/36 |
| Baştan sona doğru şikâyet | 9/30 | 23/30 |

MedGemma'nın hataları (`sonuc_medgemma2_e4b_q4_K_M.json` içinde tek tek duruyor):

- "Hep üşüyorum" ve "titreme geldi" ifadelerini **ateş** diye yazdı.
- "Ağzıma acı su geliyor" ifadesini kusma, "elim ayağım titriyor" ifadesini uyuşma saydı.
- Geçtiği söylenen çarpıntıyı hâlâ var saydı.
- "1,5 aydır" ifadesini 1 ay diye okudu.
- İki şikâyette "yok" denen belirtiyi hiç yazmadı.

## Yöntem

- Beklenen cevaplar ve kelime listesi, model çalıştırılmadan önce sabitlendi. Sonuca bakıp değiştirilmedi.
- Kelime listesi ilk sürümdür ve bilinen hataları vardır ("kusuyorum" içinde "üşüyorum" bulması gibi). Düzeltilirse puanı artabilir. Düzeltilmiş liste **yeni** şikâyetlerle ölçülmelidir.
- İki yöntem de aynı 38 belirti kodunu kullanır. Modelin cevabı bu listeyle sınırlandı.
- Model: MedGemma 2 E4B, Q4_K_M, Docker Hub `ai/medgemma2`, Ollama 0.40.26, sıcaklık 0, düşünme modu kapalı, tek çalıştırma.
- Hız: 4 çekirdekli, ekran kartsız bir makinede şikâyet başına yaklaşık 10 saniye.
- Belirsiz süreler (`"?"`) puanlanmadı.

## Çalıştırma

Windows: Ollama açıkken `DENEMEYI_BASLAT.bat` (Windows'ta henüz denenmedi). Elle:

```
ollama pull medgemma2:e4b-q4_K_M
python degerlendir.py sozluk
python degerlendir.py medgemma2:e4b-q4_K_M
```

## Sınır

Bu çıktı tanı veya tedavi kararı için kullanılmaz. Google da model çıktılarının doğrulanmadan kullanılmamasını istiyor ([model kartı](https://developers.google.com/health-ai-developer-foundations/medgemma/model-card), [kullanım koşulları](https://developers.google.com/health-ai-developer-foundations/terms)).
