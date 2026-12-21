/* ============================================================================
   SIFIR ARAÇ SATIŞ VE SERVİS TAKİP SİSTEMİ
   02 - İndeksler, Triggerlar (FOR + INSTEAD OF, Çoklu Satır Destekli) ve
        Raporlama Stored Procedure'ları
   ============================================================================ */

USE AracSatisServisDB;
GO

/* ============================================================================
   1. PERFORMANS İNDEKSLERİ
   ============================================================================ */

CREATE INDEX IX_AracModel_MarkaModel ON dbo.AracModel(marka, model);
CREATE INDEX IX_Arac_Durum           ON dbo.Arac(durum);
CREATE INDEX IX_Musteri_AdSoyad      ON dbo.Musteri(ad, soyad);
CREATE INDEX IX_Satis_SatisTarihi    ON dbo.Satis(satisTarihi);
CREATE INDEX IX_Servis_GelisTarihi   ON dbo.Servis(gelisTarihi);
GO

/* ============================================================================
   2. TRIGGERLAR
   Tüm triggerlar INSERTED / DELETED sanal tablolarıyla set-tabanlı yazılmıştır;
   tek seferde birden fazla satır eklense/güncellense/silinse de hatasız çalışır.
   ============================================================================ */

-- TRIGGER 1 (FOR / AFTER INSERT): Satış yapıldığında aracın durumunu 'Satıldı' yapar.
CREATE TRIGGER dbo.trg_Satis_AracDurumGuncelle
ON dbo.Satis
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM INSERTED i
        INNER JOIN dbo.Arac a ON a.saseno = i.saseno
        WHERE a.durum = N'Satıldı'
    )
    BEGIN
        RAISERROR(N'Satılmak istenen araçlardan en az biri zaten satılmış durumda.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    UPDATE a
    SET a.durum = N'Satıldı'
    FROM dbo.Arac a
    INNER JOIN INSERTED i ON a.saseno = i.saseno;
END;
GO

-- TRIGGER 2 (FOR / AFTER INSERT, UPDATE, DELETE):
-- Servis parça detayına göre YedekParca stok adedini otomatik günceller.
CREATE TRIGGER dbo.trg_ServisParcaDetay_StokGuncelle
ON dbo.ServisParcaDetay
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Degisim TABLE (
        parcaId   INT PRIMARY KEY,
        netDusum  INT NOT NULL
    );

    INSERT INTO @Degisim (parcaId, netDusum)
    SELECT parcaId, SUM(degisim)
    FROM (
        SELECT parcaId,  adet AS degisim FROM INSERTED
        UNION ALL
        SELECT parcaId, -adet AS degisim FROM DELETED
    ) AS fark
    GROUP BY parcaId
    HAVING SUM(degisim) <> 0;

    IF EXISTS (
        SELECT 1
        FROM @Degisim d
        INNER JOIN dbo.YedekParca yp ON yp.parcaId = d.parcaId
        WHERE yp.stokAdedi - d.netDusum < 0
    )
    BEGIN
        RAISERROR(N'Yedek parça stok adedi yetersiz olduğu için işlem gerçekleştirilemedi.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    UPDATE yp
    SET yp.stokAdedi = yp.stokAdedi - d.netDusum
    FROM dbo.YedekParca yp
    INNER JOIN @Degisim d ON yp.parcaId = d.parcaId;
END;
GO

-- TRIGGER 3 (INSTEAD OF DELETE):
-- Araç silinirken önce SilinenArac tablosuna arşivler, ardından siler.
CREATE TRIGGER dbo.trg_Arac_InsteadOfDelete_Arsivle
ON dbo.Arac
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1 FROM DELETED d
        WHERE EXISTS (SELECT 1 FROM dbo.Satis s  WHERE s.saseno  = d.saseno)
           OR EXISTS (SELECT 1 FROM dbo.Servis sv WHERE sv.saseno = d.saseno)
    )
    BEGIN
        RAISERROR(N'Satış veya servis kaydı bulunan araç silinemez.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    INSERT INTO dbo.SilinenArac (saseno, motorNo, plaka, renk, durum, modelId, silinmeTarihi, silenKullanici)
    SELECT
        d.saseno,
        d.motorNo,
        d.plaka,
        d.renk,
        d.durum,
        d.modelId,
        GETDATE(),
        COALESCE(TRY_CAST(SESSION_CONTEXT(N'kullaniciadi') AS NVARCHAR(100)), SUSER_SNAME())
    FROM DELETED d;

    DELETE a
    FROM dbo.Arac a
    INNER JOIN DELETED d ON a.saseno = d.saseno;
END;
GO

-- TRIGGER 4 (INSTEAD OF DELETE):
-- Müşteri silinirken önce SilinenMusteri tablosuna arşivler, telefonlarını temizler ve siler.
CREATE TRIGGER dbo.trg_Musteri_InsteadOfDelete_Arsivle
ON dbo.Musteri
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1 FROM DELETED d
        WHERE EXISTS (SELECT 1 FROM dbo.Satis s  WHERE s.musteriTc  = d.tc)
           OR EXISTS (SELECT 1 FROM dbo.Servis sv WHERE sv.musteriTc = d.tc)
    )
    BEGIN
        RAISERROR(N'Satış veya servis kaydı bulunan müşteri silinemez.', 16, 1);
        ROLLBACK TRANSACTION;
        RETURN;
    END

    INSERT INTO dbo.SilinenMusteri (tc, ad, soyad, adres, silinmeTarihi, silenKullanici)
    SELECT
        d.tc,
        d.ad,
        d.soyad,
        d.adres,
        GETDATE(),
        COALESCE(TRY_CAST(SESSION_CONTEXT(N'kullaniciadi') AS NVARCHAR(100)), SUSER_SNAME())
    FROM DELETED d;

    DELETE mt
    FROM dbo.MusteriTelefon mt
    INNER JOIN DELETED d ON mt.tc = d.tc;

    DELETE m
    FROM dbo.Musteri m
    INNER JOIN DELETED d ON m.tc = d.tc;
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
        a.saseno,
        a.motorNo,
        a.plaka,
        m.marka,
        m.model,
        m.yil,
        m.motor,
        m.vites,
        a.renk,
        m.listeFiyati,
        a.durum
    FROM dbo.Arac a
    INNER JOIN dbo.AracModel m ON m.modelId = a.modelId
    WHERE (@Marka IS NULL OR m.marka LIKE N'%' + @Marka + N'%')
      AND (@Model IS NULL OR m.model LIKE N'%' + @Model + N'%')
      AND (@Durum IS NULL OR a.durum = @Durum)
    ORDER BY m.marka, m.model, a.saseno;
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
        mu.tc,
        mu.ad,
        mu.soyad,
        mu.adres,
        STRING_AGG(mt.telno, ', ') AS telefonlar,
        (SELECT COUNT(*) FROM dbo.Satis s  WHERE s.musteriTc  = mu.tc) AS satisSayisi,
        (SELECT COUNT(*) FROM dbo.Servis sv WHERE sv.musteriTc = mu.tc) AS servisSayisi
    FROM dbo.Musteri mu
    LEFT JOIN dbo.MusteriTelefon mt ON mt.tc = mu.tc
    WHERE (@Ad    IS NULL OR mu.ad    LIKE N'%' + @Ad + N'%')
      AND (@Soyad IS NULL OR mu.soyad LIKE N'%' + @Soyad + N'%')
      AND (@Tc    IS NULL OR mu.tc    = @Tc)
    GROUP BY mu.tc, mu.ad, mu.soyad, mu.adres
    ORDER BY mu.ad, mu.soyad;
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
        s.faturaNo,
        s.satisTarihi,
        am.marka,
        am.model,
        am.yil,
        a.saseno,
        mu.tc AS musteriTc,
        mu.ad + N' ' + mu.soyad AS musteriAdSoyad,
        p.ad  + N' ' + p.soyad  AS saticiAdSoyad,
        s.satisFiyati,
        ISNULL(odeme.toplamOdenen, 0) AS toplamOdenen
    FROM dbo.Satis s
    INNER JOIN dbo.Arac a       ON a.saseno   = s.saseno
    INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
    INNER JOIN dbo.Musteri mu   ON mu.tc      = s.musteriTc
    INNER JOIN dbo.Personel p   ON p.tcno     = s.saticiTcno
    OUTER APPLY (
        SELECT SUM(so.tutar) AS toplamOdenen
        FROM dbo.SatisOdeme so
        WHERE so.faturaNo = s.faturaNo
    ) odeme
    WHERE (@BaslangicTarihi IS NULL OR CAST(s.satisTarihi AS DATE) >= @BaslangicTarihi)
      AND (@BitisTarihi     IS NULL OR CAST(s.satisTarihi AS DATE) <= @BitisTarihi)
    ORDER BY s.satisTarihi DESC;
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
        sv.servisId,
        sv.gelisTarihi,
        sv.teslimTarihi,
        a.saseno,
        a.plaka,
        am.marka + N' ' + am.model AS aracModel,
        mu.ad + N' ' + mu.soyad AS musteriAdSoyad,
        p.ad  + N' ' + p.soyad  AS kabulEdenPersonel,
        sv.girisKilometresi,
        sv.garantiKapsamindaMi,
        sv.sikayetNotu,
        ISNULL(hz.hizmetToplam, 0) AS hizmetTutari,
        ISNULL(pr.parcaToplam, 0)  AS parcaTutari,
        ISNULL(hz.hizmetToplam, 0) + ISNULL(pr.parcaToplam, 0) AS toplamServisUcreti,
        ISNULL(od.odenenToplam, 0) AS odenenTutar
    FROM dbo.Servis sv
    INNER JOIN dbo.Arac a       ON a.saseno   = sv.saseno
    INNER JOIN dbo.AracModel am ON am.modelId = a.modelId
    INNER JOIN dbo.Musteri mu   ON mu.tc      = sv.musteriTc
    INNER JOIN dbo.Personel p   ON p.tcno     = sv.kabulEdenTcno
    OUTER APPLY (
        SELECT SUM(uygulananUcret) AS hizmetToplam
        FROM dbo.ServisHizmetDetay sh
        WHERE sh.servisId = sv.servisId
    ) hz
    OUTER APPLY (
        SELECT SUM(birimSatisFiyati * adet) AS parcaToplam
        FROM dbo.ServisParcaDetay sp
        WHERE sp.servisId = sv.servisId
    ) pr
    OUTER APPLY (
        SELECT SUM(tutar) AS odenenToplam
        FROM dbo.ServisOdeme so
        WHERE so.servisId = sv.servisId
    ) od
    WHERE (@Plaka     IS NULL OR a.plaka      LIKE N'%' + @Plaka + N'%')
      AND (@Saseno    IS NULL OR sv.saseno    = @Saseno)
      AND (@MusteriTc IS NULL OR sv.musteriTc = @MusteriTc)
    ORDER BY sv.gelisTarihi DESC;
END;
GO

-- RAPOR 5: Araç stok raporu (model bazlı özet)
CREATE PROCEDURE dbo.sp_Rapor_AracStokDurumu
    @Marka NVARCHAR(50) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        am.modelId,
        am.marka,
        am.model,
        am.yil,
        am.vites,
        am.listeFiyati,
        COUNT(a.saseno) AS toplamArac,
        SUM(CASE WHEN a.durum = N'Stokta'   THEN 1 ELSE 0 END) AS stoktaAdet,
        SUM(CASE WHEN a.durum = N'Rezerve'  THEN 1 ELSE 0 END) AS rezerveAdet,
        SUM(CASE WHEN a.durum = N'Satıldı'  THEN 1 ELSE 0 END) AS satilanAdet,
        SUM(CASE WHEN a.durum = N'Serviste' THEN 1 ELSE 0 END) AS servisteAdet
    FROM dbo.AracModel am
    LEFT JOIN dbo.Arac a ON a.modelId = am.modelId
    WHERE (@Marka IS NULL OR am.marka LIKE N'%' + @Marka + N'%')
    GROUP BY am.modelId, am.marka, am.model, am.yil, am.vites, am.listeFiyati
    ORDER BY am.marka, am.model, am.yil DESC;
END;
GO
