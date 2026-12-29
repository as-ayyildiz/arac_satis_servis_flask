/* ============================================================================
   SIFIR ARAÇ SATIŞ VE SERVİS TAKİP SİSTEMİ
   03 - Örnek Başlangıç Verileri (Test ve İlk Giriş İçin)
   Not: KullaniciHesap.sifre değerleri Flask Werkzeug (scrypt) hash'idir.
        - admin   şifresi: admin123
        - satis1  şifresi: 123456
        - servis1 şifresi: 123456
   ============================================================================ */

USE AracSatisServisDB;
GO

-- 1. Görev Rolleri ve CRUD İzinleri
INSERT INTO GorevRol (gorev, okumaIzni, eklemeIzni, guncellemeIzni, silmeIzni)
VALUES
    (N'Admin',           1, 1, 1, 1),
    (N'Satış Danışmanı', 1, 1, 1, 0),
    (N'Servis Danışmanı',1, 1, 1, 0),
    (N'Teknisyen',       1, 0, 1, 0);
GO

-- 2. Personeller
INSERT INTO Personel (tcno, ad, soyad, maas, adres, baslangictarihi, gorevId, yoneticiTcno)
VALUES
    ('10000000001', N'Ahmet',  N'Yılmaz', 65000.00, N'Ankara / Çankaya',  '2022-01-10', 1, NULL),
    ('10000000002', N'Elif',   N'Demir',  42000.00, N'Ankara / Yenimahalle','2023-03-15', 2, '10000000001'),
    ('10000000003', N'Murat',  N'Kaya',   40000.00, N'Ankara / Keçiören', '2023-06-01', 3, '10000000001'),
    ('10000000004', N'Can',    N'Öztürk', 38000.00, N'Ankara / Etimesgut','2024-02-01', 4, '10000000003');
GO

INSERT INTO PersonelTelefon (tcno, telno)
VALUES
    ('10000000001', '05321112233'),
    ('10000000002', '05332223344'),
    ('10000000003', '05343334455'),
    ('10000000004', '05354445566');
GO

-- 3. Kullanıcı Hesapları (Hashli Parolalar)
INSERT INTO KullaniciHesap (kullaniciadi, sifre, aktifMi, tcno)
VALUES
    (N'admin',   N'scrypt:32768:8:1$PyxnOcOxtnW7u9L8$bb6add9fcdef2c8bf61118f215a59d071766bea54d3192e47a9757890b714373e32a2eb1f65dad3a21ca9c55fa3f98505d65f5b70bda816cb7f658bb66ad0917', 1, '10000000001'),
    (N'satis1',  N'scrypt:32768:8:1$vehL6XLNDkTy9lEe$47098cc000e06d2bd683343e716f8310c83014c443aad9aab524bd26293d77072aab06bb9e4536189d8afadc96b6e2b2ee1acdb07e9f7e1ed6843e0422111acc', 1, '10000000002'),
    (N'servis1', N'scrypt:32768:8:1$vehL6XLNDkTy9lEe$47098cc000e06d2bd683343e716f8310c83014c443aad9aab524bd26293d77072aab06bb9e4536189d8afadc96b6e2b2ee1acdb07e9f7e1ed6843e0422111acc', 1, '10000000003');
GO

-- 4. Satıcı ve Teknisyen Alt Türleri
INSERT INTO SaticiDetay (tcno, kotabilgileri, primucreti)
VALUES ('10000000002', N'Aylık 5 Sıfır Araç', 7500.00);

INSERT INTO TeknisyenDetay (tcno, uzmanlikAlani)
VALUES ('10000000004', N'Motor ve Elektronik Sistemler');
GO

-- 5. Araç Modelleri ve Sıfır Araçlar
INSERT INTO AracModel (marka, model, yil, motor, vites, listeFiyati)
VALUES
    (N'Toyota',     N'Corolla 1.5 Dream',  2026, N'1.5 Benzin',       N'Otomatik', 1480000.00),
    (N'Renault',    N'Megane Sedan Touch', 2026, N'1.3 TCe',          N'Otomatik', 1390000.00),
    (N'Volkswagen', N'Golf 1.5 eTSI Life', 2026, N'1.5 Mild Hybrid',  N'Otomatik', 1760000.00),
    (N'Hyundai',    N'Tucson Prime',       2026, N'1.6 T-GDI',        N'Otomatik', 2050000.00);
GO

INSERT INTO Arac (saseno, motorNo, plaka, renk, durum, modelId)
VALUES
    ('JTDBR32E700000001', 'MTR-TOY-001', '06ABC101', N'Beyaz',      N'Stokta', 1),
    ('JTDBR32E700000002', 'MTR-TOY-002', NULL,       N'Gri',        N'Stokta', 1),
    ('VF1RFB00070000003', 'MTR-REN-003', NULL,       N'Siyah',      N'Stokta', 2),
    ('WVWZZZCDZNW000004', 'MTR-VW-004',  '06DEF204', N'Lacivert',   N'Stokta', 3),
    ('TMAJD81BGPJ000005', 'MTR-HYU-005', NULL,       N'Kırmızı',    N'Stokta', 4);
GO

-- 6. Müşteriler
INSERT INTO Musteri (tc, ad, soyad, adres)
VALUES
    ('20000000001', N'Burak',  N'Şahin', N'Ankara / Çankaya'),
    ('20000000002', N'Zeynep', N'Aydın', N'Ankara / Gölbaşı'),
    ('20000000003', N'Emre',   N'Çelik', N'İstanbul / Kadıköy');
GO

INSERT INTO MusteriTelefon (tc, telno)
VALUES
    ('20000000001', '05051112233'),
    ('20000000002', '05062223344'),
    ('20000000003', '05073334455');
GO

-- 7. Hizmetler ve Yedek Parçalar
INSERT INTO Hizmet (hizmetAdi, standartUcret)
VALUES
    (N'Periyodik Bakım (10.000 km)', 4500.00),
    (N'Fren Sistemi Kontrolü',       1800.00),
    (N'Bilgisayarlı Arıza Tespiti',  1200.00),
    (N'Yazılım Güncelleme',           950.00);
GO

INSERT INTO YedekParca (parcaKodu, parcaAdi, stokAdedi, birimFiyat)
VALUES
    ('YP-YAG-01', N'Motor Yağ Filtresi', 25,  450.00),
    ('YP-HVA-02', N'Hava Filtresi',      20,  620.00),
    ('YP-FRN-03', N'Ön Fren Balata Seti',15, 2400.00),
    ('YP-AKÜ-04', N'12V 60Ah Akü',       10, 3850.00);
GO

-- 8. Örnek Satış (trg_Satis_AracDurumGuncelle trigger'ı aracı otomatik 'Satıldı' yapar)
INSERT INTO Satis (faturaNo, satisTarihi, satisFiyati, saseno, saticiTcno, musteriTc)
VALUES ('FTR-2026-0001', '2026-12-10 14:30:00', 1465000.00, 'JTDBR32E700000001', '10000000002', '20000000001');

INSERT INTO SatisOdeme (odemeTarihi, tutar, odemeTuru, faturaNo, personelTcno)
VALUES ('2026-12-10 14:45:00', 1465000.00, N'Havale/EFT', 'FTR-2026-0001', '10000000002');
GO

-- 9. Örnek Servis (trg_ServisParcaDetay_StokGuncelle trigger'ı parça stoğunu otomatik düşer)
INSERT INTO Servis (sikayetNotu, gelisTarihi, hasarEkspertizNotu, teslimTarihi, garantiKapsamindaMi, girisKilometresi, saseno, musteriTc, kabulEdenTcno)
VALUES (N'İlk 10.000 km periyodik bakım ve fren kontrolü', '2026-12-15 09:30:00', N'Hasar yok', '2026-12-15 16:00:00', 1, 10200, 'JTDBR32E700000001', '20000000001', '10000000003');

DECLARE @SonServisId INT = SCOPE_IDENTITY();

INSERT INTO ServisHizmetDetay (servisId, hizmetId, uygulananUcret, teknisyenTcno)
VALUES
    (@SonServisId, 1, 4500.00, '10000000004'),
    (@SonServisId, 2, 1800.00, '10000000004');

INSERT INTO ServisParcaDetay (servisId, parcaId, birimSatisFiyati, adet)
VALUES
    (@SonServisId, 1, 450.00, 1),
    (@SonServisId, 2, 620.00, 1);

INSERT INTO ServisOdeme (odemeTarihi, tutar, odemeTuru, servisId, personelTcno)
VALUES ('2026-12-15 16:10:00', 7370.00, N'Kredi Kartı', @SonServisId, '10000000003');
GO
