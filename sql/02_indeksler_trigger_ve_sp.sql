/* ============================================================================
   SIFIR ARAÇ SATIŞ VE SERVİS TAKİP SİSTEMİ
   02 - İndeksler, Basitleştirilmiş Triggerlar ve Raporlama Stored Procedure'ları
   ============================================================================ */

USE AracSatisServisDB;
GO

/* ============================================================================
   1. PERFORMANS İNDEKSLERİ
   ============================================================================ */

CREATE INDEX IX_AracModel_MarkaModel ON AracModel(marka, model);
CREATE INDEX IX_Arac_Durum           ON Arac(durum);
CREATE INDEX IX_Musteri_AdSoyad      ON Musteri(ad, soyad);
CREATE INDEX IX_Satis_SatisTarihi    ON Satis(satisTarihi);
CREATE INDEX IX_Servis_GelisTarihi   ON Servis(gelisTarihi);
GO

/* ============================================================================
   2. TRIGGERLAR (FOR / AFTER ve INSTEAD OF — Çoklu Satır Destekli)
   ============================================================================ */

-- TRIGGER 1 (AFTER INSERT): Satış yapıldığında aracın durumunu 'Satıldı' yapar.
CREATE TRIGGER trg_Satis_AracDurumGuncelle
ON Satis
AFTER INSERT
AS
BEGIN
    UPDATE Arac
    SET Arac.durum = N'Satıldı'
    FROM Arac
    INNER JOIN INSERTED ON Arac.saseno = INSERTED.saseno;
END;
GO

-- TRIGGER 2 (AFTER INSERT): Serviste parça kullanıldığında YedekParca stoğundan düşer.
-- Stok 0'ın altına düşerse tablodaki CHECK (stokAdedi >= 0) kısıtı işlemi otomatik engeller.
CREATE TRIGGER trg_ServisParca_StokKontrol
ON ServisParcaDetay
INSTEAD OF INSERT
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM YedekParca
        INNER JOIN (
            SELECT parcaId, SUM(adet) AS TalepEdilenAdet
            FROM inserted
            GROUP BY parcaId
        ) AS TalepOzeti ON YedekParca.parcaId = TalepOzeti.parcaId
        WHERE YedekParca.stokAdedi < TalepOzeti.TalepEdilenAdet
    )
    BEGIN
        -- Stok yetmiyorsa hata fırlat ve işlemi durdur (tabloya hiçbir şey eklenmez)
        RAISERROR ('Yetersiz yedek parça stoku! İşlem iptal edildi.', 16, 1);
        RETURN;
    END

    -- 2. Stok yeterliyse ServisParcaDetay tablosuna kaydı ekle
    INSERT INTO ServisParcaDetay (servisId, parcaId, birimSatisFiyati, adet)
    SELECT servisId, parcaId, birimSatisFiyati, adet
    FROM inserted;

    -- 3. Kullanılan adet kadar YedekParca stokundan düş
    UPDATE YedekParca
    SET YedekParca.stokAdedi = YedekParca.stokAdedi - TalepOzeti.TalepEdilenAdet
    FROM YedekParca
    INNER JOIN (
        SELECT parcaId, SUM(adet) AS TalepEdilenAdet
        FROM inserted
        GROUP BY parcaId
    ) AS TalepOzeti ON YedekParca.parcaId = TalepOzeti.parcaId;
END;
GO

-- TRIGGER 3 (INSTEAD OF DELETE): Araç silinirken önce SilinenArac tablosuna arşivler, sonra siler.
ALTER TRIGGER trg_Arac_AfterDelete_Arsivle
ON Arac
AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM DELETED
        WHERE EXISTS (SELECT 1 FROM Satis WHERE Satis.saseno = DELETED.saseno)
           OR EXISTS (SELECT 1 FROM Servis WHERE Servis.saseno = DELETED.saseno)
    )
    BEGIN
        RAISERROR(N'Satış veya servis kaydı bulunan araç silinemez.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    INSERT INTO SilinenArac (saseno, motorNo, plaka, renk, durum, modelId, silinmeTarihi, silenKullanici)
    SELECT
        saseno,
        motorNo,
        plaka,
        renk,
        durum,
        modelId,
        GETDATE(),
        SUSER_SNAME()
    FROM DELETED;
END;
GO

-- TRIGGER 4 (INSTEAD OF DELETE): Müşteri silinirken önce SilinenMusteri tablosuna arşivler,
-- ardından telefonlarını ve müşteri kaydını siler.
ALTER TRIGGER trg_Musteri_AfterDelete_Arsivle
ON Musteri
AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM DELETED
        WHERE EXISTS (SELECT 1 FROM Satis WHERE Satis.musteriTc = DELETED.tc)
           OR EXISTS (SELECT 1 FROM Servis WHERE Servis.musteriTc = DELETED.tc)
    )
    BEGIN
        RAISERROR(N'Satış veya servis kaydı bulunan müşteri silinemez.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    INSERT INTO SilinenMusteri (tc, ad, soyad, adres, silinmeTarihi, silenKullanici)
    SELECT
        tc,
        ad,
        soyad,
        adres,
        GETDATE(),
        SUSER_SNAME()
    FROM DELETED;
END;
GO

/* ============================================================================
   3. RAPORLAMA STORED PROCEDURE'LARI (5 FİLTRELİ RAPOR)
   ============================================================================ */

-- RAPOR 1: Araç marka ve modele göre arama
CREATE PROCEDURE dbo.sp_Rapor_AracMarkaModelAra
    @Marka NVARCHAR(50) = NULL,
    @Model NVARCHAR(60) = NULL,
    @Durum NVARCHAR(20) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        Arac.saseno,
        Arac.motorNo,
        Arac.plaka,
        AracModel.marka,
        AracModel.model,
        AracModel.yil,
        AracModel.motor,
        AracModel.vites,
        Arac.renk,
        AracModel.listeFiyati,
        Arac.durum
    FROM dbo.Arac
    INNER JOIN dbo.AracModel ON AracModel.modelId = Arac.modelId
    WHERE (@Marka IS NULL OR AracModel.marka LIKE N'%' + @Marka + N'%')
      AND (@Model IS NULL OR AracModel.model LIKE N'%' + @Model + N'%')
      AND (@Durum IS NULL OR @Durum = N'' OR Arac.durum = @Durum)
    ORDER BY AracModel.marka, AracModel.model, Arac.saseno;
END;
GO

-- RAPOR 2: Müşteri adına ve soyadına göre arama
CREATE PROCEDURE dbo.sp_Rapor_MusteriAra
    @Ad    NVARCHAR(50) = NULL,
    @Soyad NVARCHAR(50) = NULL,
    @Tc    CHAR(11)     = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        Musteri.tc,
        Musteri.ad,
        Musteri.soyad,
        Musteri.adres,
        STRING_AGG(MusteriTelefon.telno, ', ') AS telefonlar,
        (SELECT COUNT(*) FROM dbo.Satis WHERE Satis.musteriTc = Musteri.tc) AS satisSayisi,
        (SELECT COUNT(*) FROM dbo.Servis WHERE Servis.musteriTc = Musteri.tc) AS servisSayisi
    FROM dbo.Musteri
    LEFT JOIN dbo.MusteriTelefon ON MusteriTelefon.tc = Musteri.tc
    WHERE (@Ad    IS NULL OR Musteri.ad    LIKE N'%' + @Ad + N'%')
      AND (@Soyad IS NULL OR Musteri.soyad LIKE N'%' + @Soyad + N'%')
      AND (@Tc    IS NULL OR Musteri.tc    = @Tc)
    GROUP BY Musteri.tc, Musteri.ad, Musteri.soyad, Musteri.adres
    ORDER BY Musteri.ad, Musteri.soyad;
END;
GO

-- RAPOR 3: Tarih aralığına göre satış raporu
CREATE PROCEDURE dbo.sp_Rapor_TarihAraligiSatis
    @BaslangicTarihi DATE = NULL,
    @BitisTarihi     DATE = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        Satis.faturaNo,
        Satis.satisTarihi,
        AracModel.marka,
        AracModel.model,
        AracModel.yil,
        Arac.saseno,
        Musteri.tc AS musteriTc,
        Musteri.ad + N' ' + Musteri.soyad AS musteriAdSoyad,
        Personel.ad + N' ' + Personel.soyad AS saticiAdSoyad,
        Satis.satisFiyati,
        ISNULL(odeme.toplamOdenen, 0) AS toplamOdenen
    FROM dbo.Satis
    INNER JOIN dbo.Arac      ON Arac.saseno       = Satis.saseno
    INNER JOIN dbo.AracModel ON AracModel.modelId = Arac.modelId
    INNER JOIN dbo.Musteri   ON Musteri.tc        = Satis.musteriTc
    INNER JOIN dbo.Personel  ON Personel.tcno     = Satis.saticiTcno
    OUTER APPLY (
        SELECT SUM(SatisOdeme.tutar) AS toplamOdenen
        FROM dbo.SatisOdeme
        WHERE SatisOdeme.faturaNo = Satis.faturaNo
    ) AS odeme
    WHERE (@BaslangicTarihi IS NULL OR CAST(Satis.satisTarihi AS DATE) >= @BaslangicTarihi)
      AND (@BitisTarihi     IS NULL OR CAST(Satis.satisTarihi AS DATE) <= @BitisTarihi)
    ORDER BY Satis.satisTarihi DESC;
END;
GO

-- RAPOR 4: Servis geçmişi raporu
CREATE PROCEDURE dbo.sp_Rapor_ServisGecmisi
    @Plaka     NVARCHAR(15) = NULL,
    @Saseno    VARCHAR(20)  = NULL,
    @MusteriTc CHAR(11)     = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        Servis.servisId,
        Servis.gelisTarihi,
        Servis.teslimTarihi,
        Arac.saseno,
        Arac.plaka,
        AracModel.marka + N' ' + AracModel.model AS aracModel,
        Musteri.ad + N' ' + Musteri.soyad AS musteriAdSoyad,
        Personel.ad + N' ' + Personel.soyad AS kabulEdenPersonel,
        Servis.girisKilometresi,
        Servis.garantiKapsamindaMi,
        Servis.sikayetNotu,
        ISNULL(hizmet.hizmetToplam, 0) AS hizmetTutari,
        ISNULL(parca.parcaToplam, 0) AS parcaTutari,
        ISNULL(hizmet.hizmetToplam, 0) + ISNULL(parca.parcaToplam, 0) AS toplamServisUcreti,
        ISNULL(odeme.odenenToplam, 0) AS odenenTutar
    FROM dbo.Servis
    INNER JOIN dbo.Arac      ON Arac.saseno       = Servis.saseno
    INNER JOIN dbo.AracModel ON AracModel.modelId = Arac.modelId
    INNER JOIN dbo.Musteri   ON Musteri.tc        = Servis.musteriTc
    INNER JOIN dbo.Personel  ON Personel.tcno     = Servis.kabulEdenTcno
    OUTER APPLY (
        SELECT SUM(ServisHizmetDetay.uygulananUcret) AS hizmetToplam
        FROM dbo.ServisHizmetDetay
        WHERE ServisHizmetDetay.servisId = Servis.servisId
    ) AS hizmet
    OUTER APPLY (
        SELECT SUM(ServisParcaDetay.birimSatisFiyati * ServisParcaDetay.adet) AS parcaToplam
        FROM dbo.ServisParcaDetay
        WHERE ServisParcaDetay.servisId = Servis.servisId
    ) AS parca
    OUTER APPLY (
        SELECT SUM(ServisOdeme.tutar) AS odenenToplam
        FROM dbo.ServisOdeme
        WHERE ServisOdeme.servisId = Servis.servisId
    ) AS odeme
    WHERE (@Plaka     IS NULL OR Arac.plaka       LIKE N'%' + @Plaka + N'%')
      AND (@Saseno    IS NULL OR Servis.saseno    = @Saseno)
      AND (@MusteriTc IS NULL OR Servis.musteriTc = @MusteriTc)
    ORDER BY Servis.gelisTarihi DESC;
END;
GO

-- RAPOR 5: Araç stok raporu (model bazlı özet)
CREATE PROCEDURE dbo.sp_Rapor_AracStokDurumu
    @Marka NVARCHAR(50) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        AracModel.modelId,
        AracModel.marka,
        AracModel.model,
        AracModel.yil,
        AracModel.vites,
        AracModel.listeFiyati,
        COUNT(Arac.saseno) AS toplamArac,
        SUM(CASE WHEN Arac.durum = N'Stokta'   THEN 1 ELSE 0 END) AS stoktaAdet,
        SUM(CASE WHEN Arac.durum = N'Rezerve'  THEN 1 ELSE 0 END) AS rezerveAdet,
        SUM(CASE WHEN Arac.durum = N'Satıldı'  THEN 1 ELSE 0 END) AS satilanAdet,
        SUM(CASE WHEN Arac.durum = N'Serviste' THEN 1 ELSE 0 END) AS servisteAdet
    FROM dbo.AracModel
    LEFT JOIN dbo.Arac ON Arac.modelId = AracModel.modelId
    WHERE (@Marka IS NULL OR AracModel.marka LIKE N'%' + @Marka + N'%')
    GROUP BY AracModel.modelId, AracModel.marka, AracModel.model, AracModel.yil, AracModel.vites, AracModel.listeFiyati
    ORDER BY AracModel.marka, AracModel.model, AracModel.yil DESC;
END;
GO
