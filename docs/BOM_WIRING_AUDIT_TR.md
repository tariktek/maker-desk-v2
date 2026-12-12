# Maker Desk parça ve bağlantı incelemesi

12 Aralık 2026 · `maker-desk-v2` · `e140a92`

[Üç sayfalık PDF raporunu aç](Wirewise-V2-Inceleme-TR.pdf)

## Düzeltmeler sonrası ölçüm

Aynı 100 tasarımı, yeni model çağrısı yapmadan tekrar puanladım. Yeni kontroller daha önce geçen 11 kaydı reddetti. 10 kayıtta önemli bir düzeltme talebi açıktı. Kalan kayıtta (`h01_farm_weather_lora`) inceleyici, parça listesinde yer almayan bir kimliği dayanak göstermişti.

| Kayıt dizini | Proje | Doğrulamada hata yok | Açık önemli bulguyla hatasız | Senaryo testini geçen | Önemli bulguyla geçen |
|---|---:|---:|---:|---:|---:|
| hobby_responses_after | 50 | 41 | 0 | 41 | 0 |
| hobby2_responses | 50 | 34 | 0 | 33 | 0 |
| Toplam | 100 | 75 | 0 | 74 | 0 |

Yeni sonuçlar kontrol kurallarının etkisini gösterir. Tasarım kalitesindeki değişimi ölçmek için yeni üretimler ve bağımsız değerlendirme gerekir.

- Kablolama inceleyicisi önemli bir sorunu `fix_in=bom` ile işaretlerse parça seçimine bir kez dönülebilir. Kullanıcı düzenlemeleri korunur. Onay açıksa güncel liste tekrar sunulur.
- Açık önemli inceleme talepleri ve geçersiz parça referansları doğrulama hatası üretir. Rapor tamamlanmamış projeyi taslak olarak gösterir.
- Boş kartsız devreler ve bağlantı tablosuyla uyuşmayan yazılım pinleri kontrol edilir. Uçuş denetleyicilerindeki SERIAL yapılandırma ifadeleri fiziksel pin kapsamının dışındadır.
- Kullanıcı yanıtları kablolama ve incelemeye iletilir. Açık bağlantı, güç ve süre seçimleri proje tanımına işlenir. Form önceliklidir. Süre kontrolü tipik akım üzerinden kaba bir tahmindir.
- [Regresyon testleri](../tests/test_plan_integrity.py) çevrimdışı çalışır.

## İlk inceleme · e140a92

673 mevcut test geçti. Kayıtlı iki hobi setindeki 100 yanıtı, repodaki öğrenilmiş parçalar dahil güncel katalogla yeniden doğruladım. Tasarımlar ve inceleyici kararları eski kayıtlardan geliyor. Yeni model çağrısı veya fiziksel deneme yapılmadı.

| Kayıt dizini | Proje | Doğrulayıcıda hata yok | Bunlardan önemli düzeltme bekleyen | Senaryo testini geçen | Geçip önemli düzeltme bekleyen |
|---|---:|---:|---:|---:|---:|
| hobby_responses_after | 50 | 47 | 5 | 47 | 5 |
| hobby2_responses | 50 | 40 | 6 | 38 | 5 |
| Toplam | 100 | 87 | 11 | 85 | 10 |

Önemli düzeltme ölçütü, uygulamanın kendi `Review.wants_changes` koşulu. İnceleyici `revise` demiş ve en az bir `major` sorun bildirmiş. Bu sayılar otomatik kontroller ile inceleme arasındaki uyuşmazlığı ölçer. Her inceleyici kararının isabeti ayrıca değerlendirilmeli.

## Değişiklik öncesindeki bulgular

1. **Eksik parça kablolama sırasında fark edilince düzeltme yanlış aşamaya gidiyor.** [Posta kutusu](../evals/results/hobby2_responses/m23_mailbox_notifier.json) kaydında manyetik anahtar eksik parçalar arasında. Yazılım GPIO33 kullanıyor, bağlantı tablosunda bu pin yok. Kartın beslemesi de eksik. İnceleyici iki tur sonra hâlâ düzeltme istiyor. [Akış](../app/graph.py#L776) kablolamadan yalnızca kablolamaya geri dönebiliyor. Bu örneği senaryo testi yakalıyor ama iki doğrulayıcı da sıfır hata bildiriyor. [PDF](../frontend/src/pdf/paginate.ts#L63) bu durumda kontrol damgası basıyor. [Mama dağıtıcı](../evals/results/hobby2_responses/e34_mama_dagitici_tr.json) ise senaryo testini de geçiyor. İnceleyici parça listesindeki standart servo ile notlarda gereken sürekli dönüşlü servo arasındaki çelişkiyi belirtiyor.
2. **Boş şema başarılı sayılabiliyor.** [Bağlantı kuralları](../app/wiring_validator.py#L1161) kart veya bağlantı varsa çalışıyor. Hızlı akışta sahte modelle pil, direnç ve LED içeren kartsız tasarıma boş bağlantı listesi verdim. İki doğrulayıcı da sıfır hata ve sıfır uyarı üretti. Sadece soru soran bir taslak ile bağlantı beklenen devre ayrılmalı.
3. **Kullanıcı yanıtları kısıtlara tam yansımıyor.** [Arayüz](../frontend/src/state/useRunStore.ts#L115) cevapları ekliyor. [Kısıtlar](../app/models.py#L337) eski bağlantı ve güç alanlarından türetiliyor. İlk tanım Wi-Fi iken cevapla Bluetooth istendiğinde kısıt Wi-Fi kaldı. Parça seçici yanıtı gördü. [Kablolama](../app/graph.py#L342) ve [kablolama incelemesi](../app/graph.py#L552) için üretilen iletilerde yanıt yoktu. Yanıt, parça listesine taşınırsa dolaylı olarak görülebiliyor.
4. **Parça, pin ve hedefler arasındaki ilişkiler denetlenmiyor.** ESP32 ve BME280 örneğinde sahte modelin yazılım haritasına eklediğim GPIO999 ve başka bir denemede mevcut olmayan parçayı kaynak gösteren `covered` kararı hatasız geçti. [Çalışma süresi](../app/validator.py#L330) de bilgi olarak hesaplanıyor, kullanıcının süre hedefiyle karşılaştırılmıyor. Yerel örnek PDF'de s. 14'te tek uçuş için 30 dakika istenmiş, s. 12'de 12–18 dakika tahmin edilmiş. S. 16'da batarya özelliği karşılanmış görünüyor. Parçanın varlığı ile performans hedefinin karşılanması ayrı izlenmeli.

## İlk incelemedeki öneriler

- PDF, ekran ve [senaryo testi](../evals/run_evals.py#L51) için ortak karar üret. Çözülmemiş önemli bulguları ve eksik bağlantıları özetin başında göster. Kapsamı sınırlı bir kontrolün neyi doğruladığını yaz.
- Eksik parça bulgusunu parça seçimine geri gönder. Kullanıcının onayladığı liste değişiyorsa farkı göster. Yenilenen bağlantı tablosundan yazılım pinlerini üret, harici sinyallerin gerçek bağlantılarını doğrula.
- Ek cevapları ilk tanımla uzlaştır. Sayısal hedefleri, tahminleri ve belirsizlikleri ayrı tut. Verisi eksik hedefi açıkça işaretle.

## Ölçümü tekrarlama

Repo kökünde sanal ortamın Python yorumlayıcısıyla aşağıdaki kodu çalıştır. İlk incelemenin sayılarını almak için aynı kodu e140a92 üzerinde çalıştır. Kaydedilmiş yanıtlardaki eski doğrulama sonuçları yerine bugünkü kurallar uygulanır.

```python
import json
import time
from pathlib import Path

from app.catalog import load_catalog
from app.models import Bom, Constraints, ProductSpec, Review, Wiring
from app.pipeline import build_response
from evals.run_evals import check_case

catalog = load_catalog()
for folder, cases in [('hobby_responses_after', 'hobby_cases.json'),
                      ('hobby2_responses', 'hobby_cases_2.json')]:
    scenarios = json.loads(Path('evals', cases).read_text(encoding='utf8'))
    clean, passed, conflicts, passed_conflicts = [], [], [], []
    for case in scenarios:
        key = case['id']
        path = Path('evals/results', folder, key + '.json')
        data = json.loads(path.read_text(encoding='utf8'))
        resp = build_response(
            Bom.model_validate(data['bom']), Wiring.model_validate(data['wiring']),
            {}, Constraints(**(case.get('constraints') or {})), catalog, time.perf_counter(),
            ProductSpec.model_validate(data['spec']),
            reviews={k: Review.model_validate(v) for k, v in data['reviews'].items()})
        needs_changes = any(r.wants_changes for r in resp.reviews.values())
        if not any(v.errors for v in resp.validation.values()):
            clean.append(key)
            if needs_changes:
                conflicts.append(key)
        if not check_case(case, resp, catalog):
            passed.append(key)
            if needs_changes:
                passed_conflicts.append(key)
    print(folder, len(scenarios), len(clean), len(conflicts), len(passed), len(passed_conflicts))
    print(conflicts, passed_conflicts)
```
