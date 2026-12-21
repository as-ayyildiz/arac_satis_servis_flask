/* ============================================================================
   SIFIR ARAÇ SATIŞ VE SERVİS TAKİP SİSTEMİ
   01 - Veritabanı ve Tablo Oluşturma Scripti (Microsoft SQL Server / T-SQL)
   Mevcut 18 tablolu ER / İlişkisel Şemaya birebir uygundur.
   Ek olarak ders kriteri gereği SilinenArac ve SilinenMusteri arşiv tabloları içerir.
   ============================================================================ */

IF DB_ID(N'AracSatisServisDB') IS NULL
BEGIN
    CREATE DATABASE AracSatisServisDB;
END
GO

USE AracSatisServisDB;
GO

/* ----------------------------------------------------------------------------
   1. SEVİYE: BAĞIMSIZ ANA TABLOLAR
   ---------------------------------------------------------------------------- */

CREATE TABLE dbo.GorevRol (
    gorevId         INT IDENTITY(1,1) NOT NULL,
    gorev           NVARCHAR(50)      NOT NULL,
    -- Yetkilendirme (Okuma / Ekleme / Güncelleme / Silme izinleri)
    okumaIzni       BIT               NOT NULL CONSTRAINT DF_GorevRol_Okuma      DEFAULT (1),
    eklemeIzni      BIT               NOT NULL CONSTRAINT DF_GorevRol_Ekleme     DEFAULT (0),
    guncellemeIzni  BIT               NOT NULL CONSTRAINT DF_GorevRol_Guncelleme DEFAULT (0),
    silmeIzni       BIT               NOT NULL CONSTRAINT DF_GorevRol_Silme      DEFAULT (0),

    CONSTRAINT PK_GorevRol PRIMARY KEY (gorevId),
    CONSTRAINT UQ_GorevRol_Gorev UNIQUE (gorev)
);
GO

CREATE TABLE dbo.AracModel (
    modelId     INT IDENTITY(1,1) NOT NULL,
    marka       NVARCHAR(50)      NOT NULL,
    model       NVARCHAR(60)      NOT NULL,
    yil         SMALLINT          NOT NULL,
    motor       NVARCHAR(50)      NOT NULL,
    vites       NVARCHAR(30)      NOT NULL,
    listeFiyati DECIMAL(14,2)     NOT NULL,

    CONSTRAINT PK_AracModel PRIMARY KEY (modelId),
    CONSTRAINT CK_AracModel_Yil         CHECK (yil >= 1990 AND yil <= 2100),
    CONSTRAINT CK_AracModel_ListeFiyati CHECK (listeFiyati > 0)
);
GO

CREATE TABLE dbo.Musteri (
    tc      CHAR(11)      NOT NULL,
    ad      NVARCHAR(50)  NOT NULL,
    soyad   NVARCHAR(50)  NOT NULL,
    adres   NVARCHAR(250) NULL,

    CONSTRAINT PK_Musteri PRIMARY KEY (tc),
    CONSTRAINT CK_Musteri_TC CHECK (LEN(tc) = 11 AND tc NOT LIKE '%[^0-9]%')
);
GO

CREATE TABLE dbo.Hizmet (
    hizmetId      INT IDENTITY(1,1) NOT NULL,
    hizmetAdi     NVARCHAR(100)     NOT NULL,
    standartUcret DECIMAL(10,2)     NOT NULL,

    CONSTRAINT PK_Hizmet PRIMARY KEY (hizmetId),
    CONSTRAINT UQ_Hizmet_Adi   UNIQUE (hizmetAdi),
    CONSTRAINT CK_Hizmet_Ucret CHECK (standartUcret >= 0)
);
GO

CREATE TABLE dbo.YedekParca (
    parcaId    INT IDENTITY(1,1) NOT NULL,
    parcaKodu  VARCHAR(40)       NOT NULL,
    parcaAdi   NVARCHAR(120)     NOT NULL,
    stokAdedi  INT               NOT NULL CONSTRAINT DF_YedekParca_Stok DEFAULT (0),
    birimFiyat DECIMAL(10,2)     NOT NULL,

    CONSTRAINT PK_YedekParca PRIMARY KEY (parcaId),
    CONSTRAINT UQ_YedekParca_Kod   UNIQUE (parcaKodu),
    CONSTRAINT CK_YedekParca_Stok  CHECK (stokAdedi >= 0),
    CONSTRAINT CK_YedekParca_Fiyat CHECK (birimFiyat >= 0)
);
GO

/* ----------------------------------------------------------------------------
   2. SEVİYE: 1. SEVİYEYE BAĞLI TABLOLAR
   ---------------------------------------------------------------------------- */

CREATE TABLE dbo.Personel (
    tcno            CHAR(11)      NOT NULL,
    ad              NVARCHAR(50)  NOT NULL,
    soyad           NVARCHAR(50)  NOT NULL,
    maas            DECIMAL(12,2) NOT NULL,
    adres           NVARCHAR(250) NULL,
    baslangictarihi DATE          NOT NULL CONSTRAINT DF_Personel_Baslangic DEFAULT (CAST(GETDATE() AS DATE)),
    gorevId         INT           NOT NULL,
    yoneticiTcno    CHAR(11)      NULL,

    CONSTRAINT PK_Personel PRIMARY KEY (tcno),
    CONSTRAINT CK_Personel_TC   CHECK (LEN(tcno) = 11 AND tcno NOT LIKE '%[^0-9]%'),
    CONSTRAINT CK_Personel_Maas CHECK (maas > 0),
    CONSTRAINT FK_Personel_GorevRol FOREIGN KEY (gorevId)      REFERENCES dbo.GorevRol(gorevId),
    CONSTRAINT FK_Personel_Yonetici FOREIGN KEY (yoneticiTcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.Arac (
    saseno  VARCHAR(20)  NOT NULL,
    motorNo VARCHAR(30)  NOT NULL,
    plaka   VARCHAR(15)  NULL, -- Sıfır stoktaki araçta plaka henüz olmayabilir
    renk    NVARCHAR(30) NOT NULL,
    durum   NVARCHAR(20) NOT NULL CONSTRAINT DF_Arac_Durum DEFAULT (N'Stokta'),
    modelId INT          NOT NULL,

    CONSTRAINT PK_Arac PRIMARY KEY (saseno),
    CONSTRAINT UQ_Arac_MotorNo UNIQUE (motorNo),
    CONSTRAINT CK_Arac_Durum   CHECK (durum IN (N'Stokta', N'Satıldı', N'Serviste', N'Rezerve')),
    CONSTRAINT FK_Arac_Model   FOREIGN KEY (modelId) REFERENCES dbo.AracModel(modelId)
);
GO

-- Plakası girilen araçlarda tekillik sağlar, plakasız (NULL) stok araçlarına izin verir
CREATE UNIQUE INDEX UX_Arac_Plaka
    ON dbo.Arac(plaka)
    WHERE plaka IS NOT NULL;
GO

CREATE TABLE dbo.MusteriTelefon (
    tc    CHAR(11)    NOT NULL,
    telno VARCHAR(20) NOT NULL,

    CONSTRAINT PK_MusteriTelefon PRIMARY KEY (tc, telno),
    CONSTRAINT FK_MusteriTelefon_Musteri FOREIGN KEY (tc) REFERENCES dbo.Musteri(tc)
);
GO

/* ----------------------------------------------------------------------------
   3. SEVİYE: PERSONEL VE ARAÇ ÜZERİNE KURULAN TABLOLAR
   ---------------------------------------------------------------------------- */

CREATE TABLE dbo.PersonelTelefon (
    tcno  CHAR(11)    NOT NULL,
    telno VARCHAR(20) NOT NULL,

    CONSTRAINT PK_PersonelTelefon PRIMARY KEY (tcno, telno),
    CONSTRAINT FK_PersonelTelefon_Personel FOREIGN KEY (tcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.KullaniciHesap (
    kullaniciId  INT IDENTITY(1,1) NOT NULL,
    kullaniciadi NVARCHAR(50)      NOT NULL,
    sifre        NVARCHAR(255)     NOT NULL, -- Hashlenmiş parola saklanır
    aktifMi      BIT               NOT NULL CONSTRAINT DF_KullaniciHesap_Aktif DEFAULT (1),
    tcno         CHAR(11)          NOT NULL,

    CONSTRAINT PK_KullaniciHesap PRIMARY KEY (kullaniciId),
    CONSTRAINT UQ_KullaniciHesap_Adi  UNIQUE (kullaniciadi),
    CONSTRAINT UQ_KullaniciHesap_Tcno UNIQUE (tcno),
    CONSTRAINT FK_KullaniciHesap_Personel FOREIGN KEY (tcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.SaticiDetay (
    tcno          CHAR(11)      NOT NULL,
    kotabilgileri NVARCHAR(120) NULL,
    primucreti    DECIMAL(10,2) NOT NULL CONSTRAINT DF_SaticiDetay_Prim DEFAULT (0),

    CONSTRAINT PK_SaticiDetay PRIMARY KEY (tcno),
    CONSTRAINT CK_SaticiDetay_Prim CHECK (primucreti >= 0),
    CONSTRAINT FK_SaticiDetay_Personel FOREIGN KEY (tcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.TeknisyenDetay (
    tcno          CHAR(11)      NOT NULL,
    uzmanlikAlani NVARCHAR(100) NOT NULL,

    CONSTRAINT PK_TeknisyenDetay PRIMARY KEY (tcno),
    CONSTRAINT FK_TeknisyenDetay_Personel FOREIGN KEY (tcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.Satis (
    faturaNo    VARCHAR(30)   NOT NULL,
    satisTarihi DATETIME2     NOT NULL CONSTRAINT DF_Satis_Tarih DEFAULT (GETDATE()),
    satisFiyati DECIMAL(14,2) NOT NULL,
    saseno      VARCHAR(20)   NOT NULL,
    saticiTcno  CHAR(11)      NOT NULL,
    musteriTc   CHAR(11)      NOT NULL,

    CONSTRAINT PK_Satis PRIMARY KEY (faturaNo),
    CONSTRAINT UQ_Satis_Saseno UNIQUE (saseno), -- Her sıfır araç en fazla 1 kez satılır
    CONSTRAINT CK_Satis_Fiyat  CHECK (satisFiyati >= 0),
    CONSTRAINT FK_Satis_Arac    FOREIGN KEY (saseno)     REFERENCES dbo.Arac(saseno),
    CONSTRAINT FK_Satis_Satici  FOREIGN KEY (saticiTcno) REFERENCES dbo.SaticiDetay(tcno),
    CONSTRAINT FK_Satis_Musteri FOREIGN KEY (musteriTc)  REFERENCES dbo.Musteri(tc)
);
GO

CREATE TABLE dbo.Servis (
    servisId            INT IDENTITY(1,1) NOT NULL,
    sikayetNotu         NVARCHAR(500)     NOT NULL,
    gelisTarihi         DATETIME2         NOT NULL CONSTRAINT DF_Servis_GelisTarihi DEFAULT (GETDATE()),
    hasarEkspertizNotu  NVARCHAR(500)     NULL,
    teslimTarihi        DATETIME2         NULL,
    garantiKapsamindaMi BIT               NOT NULL CONSTRAINT DF_Servis_Garanti     DEFAULT (0),
    girisKilometresi    INT               NOT NULL CONSTRAINT DF_Servis_Km          DEFAULT (0),
    saseno              VARCHAR(20)       NOT NULL,
    musteriTc           CHAR(11)          NOT NULL,
    kabulEdenTcno       CHAR(11)          NOT NULL,

    CONSTRAINT PK_Servis PRIMARY KEY (servisId),
    CONSTRAINT CK_Servis_Km     CHECK (girisKilometresi >= 0),
    CONSTRAINT CK_Servis_Tarih  CHECK (teslimTarihi IS NULL OR teslimTarihi >= gelisTarihi),
    CONSTRAINT FK_Servis_Arac      FOREIGN KEY (saseno)        REFERENCES dbo.Arac(saseno),
    CONSTRAINT FK_Servis_Musteri   FOREIGN KEY (musteriTc)     REFERENCES dbo.Musteri(tc),
    CONSTRAINT FK_Servis_KabulEden FOREIGN KEY (kabulEdenTcno) REFERENCES dbo.Personel(tcno)
);
GO

/* ----------------------------------------------------------------------------
   4. SEVİYE: DETAY VE ÖDEME TABLOLARI
   ---------------------------------------------------------------------------- */

CREATE TABLE dbo.SatisOdeme (
    odemeId      INT IDENTITY(1,1) NOT NULL,
    odemeTarihi  DATETIME2         NOT NULL CONSTRAINT DF_SatisOdeme_Tarih DEFAULT (GETDATE()),
    tutar        DECIMAL(14,2)     NOT NULL,
    odemeTuru    NVARCHAR(30)      NOT NULL,
    faturaNo     VARCHAR(30)       NOT NULL,
    personelTcno CHAR(11)          NOT NULL,

    CONSTRAINT PK_SatisOdeme PRIMARY KEY (odemeId),
    CONSTRAINT CK_SatisOdeme_Tutar CHECK (tutar > 0),
    CONSTRAINT CK_SatisOdeme_Tur   CHECK (odemeTuru IN (N'Nakit', N'Kredi Kartı', N'Havale/EFT', N'Taşıt Kredisi')),
    CONSTRAINT FK_SatisOdeme_Satis    FOREIGN KEY (faturaNo)     REFERENCES dbo.Satis(faturaNo),
    CONSTRAINT FK_SatisOdeme_Personel FOREIGN KEY (personelTcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.ServisOdeme (
    odemeId      INT IDENTITY(1,1) NOT NULL,
    odemeTarihi  DATETIME2         NOT NULL CONSTRAINT DF_ServisOdeme_Tarih DEFAULT (GETDATE()),
    tutar        DECIMAL(14,2)     NOT NULL,
    odemeTuru    NVARCHAR(30)      NOT NULL,
    servisId     INT               NOT NULL,
    personelTcno CHAR(11)          NOT NULL,

    CONSTRAINT PK_ServisOdeme PRIMARY KEY (odemeId),
    CONSTRAINT CK_ServisOdeme_Tutar CHECK (tutar > 0),
    CONSTRAINT CK_ServisOdeme_Tur   CHECK (odemeTuru IN (N'Nakit', N'Kredi Kartı', N'Havale/EFT')),
    CONSTRAINT FK_ServisOdeme_Servis   FOREIGN KEY (servisId)     REFERENCES dbo.Servis(servisId),
    CONSTRAINT FK_ServisOdeme_Personel FOREIGN KEY (personelTcno) REFERENCES dbo.Personel(tcno)
);
GO

CREATE TABLE dbo.ServisHizmetDetay (
    servisId       INT           NOT NULL,
    hizmetId       INT           NOT NULL,
    uygulananUcret DECIMAL(10,2) NOT NULL,
    teknisyenTcno  CHAR(11)      NOT NULL,

    CONSTRAINT PK_ServisHizmetDetay PRIMARY KEY (servisId, hizmetId),
    CONSTRAINT CK_ServisHizmetDetay_Ucret CHECK (uygulananUcret >= 0),
    CONSTRAINT FK_ServisHizmetDetay_Servis    FOREIGN KEY (servisId)      REFERENCES dbo.Servis(servisId),
    CONSTRAINT FK_ServisHizmetDetay_Hizmet    FOREIGN KEY (hizmetId)      REFERENCES dbo.Hizmet(hizmetId),
    CONSTRAINT FK_ServisHizmetDetay_Teknisyen FOREIGN KEY (teknisyenTcno) REFERENCES dbo.TeknisyenDetay(tcno)
);
GO

CREATE TABLE dbo.ServisParcaDetay (
    servisId         INT           NOT NULL,
    parcaId          INT           NOT NULL,
    birimSatisFiyati DECIMAL(10,2) NOT NULL,
    adet             INT           NOT NULL,

    CONSTRAINT PK_ServisParcaDetay PRIMARY KEY (servisId, parcaId),
    CONSTRAINT CK_ServisParcaDetay_Fiyat CHECK (birimSatisFiyati >= 0),
    CONSTRAINT CK_ServisParcaDetay_Adet  CHECK (adet > 0),
    CONSTRAINT FK_ServisParcaDetay_Servis FOREIGN KEY (servisId) REFERENCES dbo.Servis(servisId),
    CONSTRAINT FK_ServisParcaDetay_Parca  FOREIGN KEY (parcaId)  REFERENCES dbo.YedekParca(parcaId)
);
GO

/* ----------------------------------------------------------------------------
   5. ARŞİV TABLOLARI (SİLİNEN KAYITLARIN TAKİBİ İÇİN)
   ---------------------------------------------------------------------------- */

CREATE TABLE dbo.SilinenArac (
    arsivId        INT IDENTITY(1,1) NOT NULL,
    saseno         VARCHAR(20)       NOT NULL,
    motorNo        VARCHAR(30)       NOT NULL,
    plaka          VARCHAR(15)       NULL,
    renk           NVARCHAR(30)      NOT NULL,
    durum          NVARCHAR(20)      NOT NULL,
    modelId        INT               NOT NULL,
    silinmeTarihi  DATETIME2         NOT NULL CONSTRAINT DF_SilinenArac_Tarih     DEFAULT (GETDATE()),
    silenKullanici NVARCHAR(100)     NOT NULL CONSTRAINT DF_SilinenArac_Kullanici DEFAULT (SUSER_SNAME()),

    CONSTRAINT PK_SilinenArac PRIMARY KEY (arsivId)
);
GO

CREATE TABLE dbo.SilinenMusteri (
    arsivId        INT IDENTITY(1,1) NOT NULL,
    tc             CHAR(11)          NOT NULL,
    ad             NVARCHAR(50)      NOT NULL,
    soyad          NVARCHAR(50)      NOT NULL,
    adres          NVARCHAR(250)     NULL,
    silinmeTarihi  DATETIME2         NOT NULL CONSTRAINT DF_SilinenMusteri_Tarih     DEFAULT (GETDATE()),
    silenKullanici NVARCHAR(100)     NOT NULL CONSTRAINT DF_SilinenMusteri_Kullanici DEFAULT (SUSER_SNAME()),

    CONSTRAINT PK_SilinenMusteri PRIMARY KEY (arsivId)
);
GO
