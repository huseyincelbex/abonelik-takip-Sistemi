# Abonelik Takip Sistemi

Kullanıcıların düzenli aboneliklerini (dijital platformlar, faturalar, üyelikler) tek bir merkezden takip etmesini, aylık/yıllık maliyetlerini normalleştirmesini ve yaklaşan yenileme tarihleri ile bütçe sınırlarını kontrol etmesini sağlayan Flask tabanlı web uygulamasıdır.

## Ekip ve Görev Dağılımı

### Hüseyin Celbek (Çekirdek Mantık, Veritabanı & Birim Testleri)
* **Issue #1 [Setup]:** Proje iskeleti, sanal ortam (`venv`), `pytest.ini`, `requirements.txt` ve ilk test kurulumu.
* **Issue #2 [Backend]:** SQLite veritabanı ve `Subscription` modelinin (`app/models.py`) oluşturulması.
* **Issue #3 [Logic]:** Maliyet normalizasyonu, 7 günlük yenileme takibi ve bütçe limiti kontrol servisleri (`app/services.py`).
* **Issue #4 [Test]:** Periyot çevrimi, tarih geçişleri (31 Ocak $\rightarrow$ Şubat), pasif abonelik ve negatif tutar sınır testleri (`tests/test_services.py`).

### Burak Cem Solak (Web Arayüzü, Endpoint'ler & Entegrasyon Testleri)
* **Issue #5 [Docs]:** Fonksiyonel/fonksiyonel olmayan gereksinimler (FR/NFR), kurulum ve test dokümantasyonu (`README.md`).
* **Issue #6 [Backend]:** Abonelik CRUD ve kategori/durum filtreleme endpoint'lerinin (`app/routes.py`) geliştirilmesi.
* **Issue #7 [Frontend]:** Abonelik ekleme formu, aktif/pasif listesi, maliyet özet kartları ve bütçe uyarı ekranı (`app/templates/`).
* **Issue #8 [Test]:** Flask `test_client` ile HTTP durum kodları, form doğrulama ve CRUD akış testleri (`tests/test_routes.py`) ve %80+ test kapsamı doğrulaması.

---

## Gereksinimler

### Fonksiyonel Gereksinimler (FR)
* **FR-1 (Abonelik Yönetimi):** Kullanıcı yeni abonelik ekleyebilmeli, mevcut aboneliği güncelleyebilmeli, pasife alabilmeli veya silebilmelidir.
* **FR-2 (Maliyet Normalizasyonu):** Haftalık, aylık ve yıllık periyotlardaki aktif aboneliklerin aylık ve yıllık toplam maliyetleri otomatik hesaplanmalıdır.
* **FR-3 (Yenileme Takibi):** Yenileme tarihine 7 gün ve daha az kalan aktif abonelikler sistem tarafından tespit edilip vurgulanmalıdır.
* **FR-4 (Bütçe Kontrolü):** Toplam aylık abonelik maliyeti belirlenen bütçe limitini aştığında kullanıcıya görsel uyarı gösterilmelidir.
* **FR-5 (Filtreleme ve Listeleme):** Abonelikler kategoriye ve aktif/pasif durumuna göre filtrelenebilmelidir.

### Fonksiyonel Olmayan Gereksinimler (NFR)
* **NFR-1 (Test Kapsamı):** Çekirdek iş mantığı ve web uçları için otomatik test kapsamı (`pytest-cov`) en az **%80** olmalıdır.
* **NFR-2 (Veri Bütünlüğü):** Negatif tutar girişleri ve eksik form gönderimleri sunucu tarafında engellenmelidir.
* **NFR-3 (Taşınabilirlik):** Uygulama ek bir harici veritabanı sunucusu gerektirmeden SQLite üzerinde yerel olarak çalışabilmelidir.
* **NFR-4 (Kullanılabilirlik):** Arayüz masaüstü ve mobil tarayıcılarda okunabilir ve sade bir yapıda olmalıdır.

---

## Kurulum ve Çalıştırma

1. **Depoyu klonlayın ve proje dizinine girin:**
   ```bash
   git clone [https://github.com/Burakcems/abonelik-takip-Sistemi.git](https://github.com/Burakcems/abonelik-takip-Sistemi.git)
   cd abonelik-takip-Sistemi