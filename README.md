# AutoSystem – Araç Satış ve Servis Yönetimi

Bu klasör, Flask tabanlı projenin ilk arayüz iskeletidir.

## 1. Gereksinimler
- Python 3.10 veya üzeri
- Visual Studio Code
- İnternet bağlantısı (Bootstrap CDN ve Google Fonts için)

## 2. VS Code'da açma
1. ZIP dosyasını bir klasöre çıkarın.
2. VS Code > File > Open Folder ile `arac_satis_servis_flask` klasörünü açın.
3. Terminali açın.

## 3. Sanal ortam ve kurulum

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

PowerShell sanal ortamı etkinleştirmeyi engellerse, terminal politikasını değiştirmek yerine VS Code terminalinde CMD açıp şu komutu kullanabilirsiniz:

```cmd
.venv\Scripts\activate.bat
```

## 4. Uygulamayı çalıştırma

```powershell
python app.py
```

Tarayıcıda `http://127.0.0.1:5000` adresini açın.

Demo giriş:
- Kullanıcı adı: `admin`
- Şifre: `admin123`

## 5. Proje klasör yapısı

```text
arac_satis_servis_flask/
│   app.py
│   requirements.txt
│   README.md
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   └── placeholder.html
│
└── static/
    ├── css/
    │   └── style.css
    └── js/
        └── app.js
```

## 6. Şu an neler çalışıyor?
- Giriş ekranı ve geçici demo oturumu
- Dashboard
- Sol menü ve mobil menü aç/kapat
- Modüllere sayfa yönlendirmeleri
- Çıkış işlemi

Araç, müşteri, satış, servis ve diğer modül sayfaları şu anda taslak/placeholder durumundadır. Dashboard sayıları da örnektir; henüz SQL Server'a bağlanmamaktadır.

## 7. Güvenlik notu
Demo kullanıcı bilgileri ve `SECRET_KEY` yalnızca yerel geliştirme içindir. Gerçek projede:
- Kullanıcılar SQL Server `KullaniciHesap` tablosundan doğrulanmalı.
- Parolalar güvenli parola hash'i olarak saklanmalı.
- `SECRET_KEY` ortam değişkeninden alınmalı.
- Rol ve işlem yetkileri backend tarafında denetlenmeli.
- SQL sorguları parametreli çalıştırılmalı.
