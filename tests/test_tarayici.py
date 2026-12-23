from playwright.sync_api import expect, sync_playwright

ADRES = "http://127.0.0.1:5000"


def test_ana_sayfa():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES)
        expect(sayfa).to_have_title("Özet Paneli — Abonelik Takip")
        expect(sayfa.get_by_role("heading", name="Özet Paneli")).to_be_visible()
        tarayici.close()


def test_yeni_abonelik_baglantisi():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES)
        sayfa.get_by_role("link", name="+ Yeni Abonelik").click()
        expect(sayfa).to_have_url(ADRES + "/subscriptions/add")
        expect(sayfa.get_by_role("heading", name="Yeni Abonelik Ekle")).to_be_visible()
        tarayici.close()


def test_formla_abonelik_ekle():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES + "/subscriptions/add")
        sayfa.get_by_label("Platform / Paket Adı").fill("MUBI Aylık")
        sayfa.get_by_label("Tutar").fill("149.90")
        sayfa.get_by_label("Kategori").fill("Eğlence")
        sayfa.get_by_role("button", name="Aboneliği Kaydet").click()
        expect(sayfa).to_have_url(ADRES + "/subscriptions")
        expect(sayfa.get_by_text("MUBI Aylık aboneliği eklendi.")).to_be_visible()
        expect(sayfa.get_by_role("link", name="MUBI Aylık").first).to_be_visible()
        tarayici.close()


def test_katalogdan_hizli_doldurma():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES + "/subscriptions/add")
        sayfa.get_by_label("Katalogdan Hızlı Doldur").select_option(
            label="Spotify Bireysel (59.99 TRY)"
        )
        expect(sayfa.get_by_label("Platform / Paket Adı")).to_have_value(
            "Spotify Bireysel"
        )
        expect(sayfa.get_by_label("Tutar")).to_have_value("59.99")
        expect(sayfa.get_by_label("Kategori")).to_have_value("Müzik")
        tarayici.close()


def test_menuden_butce_analiz_sayfasina_git():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES)
        sayfa.get_by_role("link", name="Bütçe & Analiz").click()
        expect(sayfa).to_have_url(ADRES + "/analytics")
        expect(
            sayfa.get_by_role("heading", name="Bütçe & Kategori Analizi")
        ).to_be_visible()
        tarayici.close()


def test_butce_limiti_guncelle():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES + "/analytics")
        sayfa.get_by_label("Yeni Bütçe Limiti (TL)").fill("2000")
        sayfa.get_by_role("button", name="Kaydet").click()
        expect(sayfa.get_by_text("Aylık bütçe limiti güncellendi.")).to_be_visible()
        expect(sayfa.get_by_label("Yeni Bütçe Limiti (TL)")).to_have_value("2000.0")
        tarayici.close()


def test_menuden_ana_sayfaya_donmek():
    with sync_playwright() as p:
        tarayici = p.chromium.launch()
        sayfa = tarayici.new_page()
        sayfa.goto(ADRES + "/subscriptions/add")
        sayfa.get_by_role("link", name="Özet", exact=True).click()
        expect(sayfa).to_have_url(ADRES + "/")
        expect(sayfa.get_by_role("heading", name="Özet Paneli")).to_be_visible()
        tarayici.close()
