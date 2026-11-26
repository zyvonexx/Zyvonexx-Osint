import ipaddress
import json
import os
import re
import socket
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VERI_DIR = os.path.join(BASE_DIR, "Veri") if os.path.exists(os.path.join(BASE_DIR, "Veri")) else os.path.join(BASE_DIR, "veri")
CIKTI_DIR = os.path.join(BASE_DIR, "cikti")

BANNER = r"""
_____ __  __ _    __ ____   _   __ ______ _  __ _  __
/__  / \ \/ /| |  / // __ \ / | / // ____/| |/ /| |/ /
  / /   \  / | | / // / / //  |/ // __/   |   / |   / 
 / /__  / /  | |/ // /_/ // /|  // /___  /   | /   |  
/____/ /_/   |___/ \____//_/ |_//_____/ /_/|_|/_/|_|
[ ZYVONEXX OSINT XD? Hata Ve Sorunlar İcin Whatsapp:+62 838 4706 9437 ]
"""


def json_yukle(dosya_adi):
    yol = os.path.join(VERI_DIR, dosya_adi)
    if not os.path.exists(yol):
        print(f"[!] Dosya bulunamadi: {yol}")
        return None
    with open(yol, "r", encoding="utf-8", errors="ignore") as f:
        return json.load(f)


def cikti_kaydet(modul_kodu, hedef, satirlar):
    os.makedirs(CIKTI_DIR, exist_ok=True)
    zaman = datetime.now().strftime("%Y%m%d_%H%M%S")
    temiz_hedef = re.sub(r"[^a-zA-Z0-9._-]", "_", hedef)
    dosya_adi = f"{modul_kodu}_{temiz_hedef}_{zaman}.txt"
    yol = os.path.join(CIKTI_DIR, dosya_adi)
    with open(yol, "w", encoding="utf-8") as f:
        for s in satirlar:
            f.write(str(s) + "\n")
    print(f"[+] Kaydedildi: {yol} ({len(satirlar)} satir)")


def dizeleri_topla(obj, max_adet=5000):
    bulunanlar = []

    def _gez(veri):
        if len(bulunanlar) >= max_adet:
            return
        if isinstance(veri, str):
            temiz = veri.strip()
            if temiz and len(temiz) < 300:
                bulunanlar.append(temiz)
        elif isinstance(veri, list):
            for eleman in veri:
                _gez(eleman)
        elif isinstance(veri, dict):
            for k, v in veri.items():
                if str(k).lower() in {"description", "desc", "aciklama", "name", "author"} and isinstance(v, str):
                    continue
                _gez(v)

    _gez(obj)
    return bulunanlar


def sayilari_topla(obj, max_adet=2000):
    portlar = []

    def _gez(veri):
        if len(portlar) >= max_adet:
            return
        if isinstance(veri, int) and 1 <= veri <= 65535:
            portlar.append(veri)
        elif isinstance(veri, str) and veri.strip().isdigit():
            p = int(veri.strip())
            if 1 <= p <= 65535:
                portlar.append(p)
        elif isinstance(veri, list):
            for eleman in veri:
                _gez(eleman)
        elif isinstance(veri, dict):
            for v in veri.values():
                _gez(v)

    _gez(obj)
    return list(dict.fromkeys(portlar))


def http_istek(url, timeout=4, ekstra_basliklar=None):
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    basliklar = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ZYVONEXX-OSINT/1.0"}
    if ekstra_basliklar:
        basliklar.update(ekstra_basliklar)
    req = Request(url, headers=basliklar)
    try:
        with urlopen(req, timeout=timeout) as resp:
            govde = resp.read(65536).decode("utf-8", errors="ignore")
            return resp.status, dict(resp.headers), govde, url
    except HTTPError as e:
        govde = e.read(16384).decode("utf-8", errors="ignore") if e.fp else ""
        return e.code, dict(e.headers), govde, url
    except (URLError, TimeoutError, OSError):
        return None, {}, "", url


def dns_coz(host):
    try:
        bilgiler = socket.getaddrinfo(host, None)
        ipler = sorted({b[4][0] for b in bilgiler if b and b[4]})
        return host, ipler
    except OSError:
        return host, []


# 1. Secenek: Domain Lookup
def secenek_1_domain():
    domain = input("Hedef domain (ornek: example.com): ").strip()
    if not domain:
        return
    kayitlar = [f"Domain: {domain}"]
    _, ip_listesi = dns_coz(domain)
    if ip_listesi:
        for ip in ip_listesi:
            kayitlar.append(f"A/AAAA: {ip}")
            try:
                ptr = socket.gethostbyaddr(ip)[0]
                kayitlar.append(f"PTR ({ip}): {ptr}")
            except OSError:
                pass
    else:
        kayitlar.append("DNS kaydi bulunamadi veya cozumlenemedi.")

    for k in kayitlar:
        print("  ", k)
    cikti_kaydet("1_domain", domain, kayitlar)


# 2. Secenek: IP Address
def secenek_2_ip():
    hedef = input("IP adresi veya domain: ").strip()
    if not hedef:
        return
    try:
        ip_str = socket.gethostbyname(hedef)
    except socket.gaierror:
        ip_str = hedef

    sonuclar = [f"Hedef: {hedef} -> IP: {ip_str}"]
    try:
        ptr = socket.gethostbyaddr(ip_str)[0]
        sonuclar.append(f"Reverse DNS (PTR): {ptr}")
    except OSError:
        sonuclar.append("Reverse DNS (PTR): bulunamadi")

    veri = json_yukle("ip-ranges.json")
    if veri is not None:
        try:
            hedef_ip = ipaddress.ip_address(ip_str)
            aday_aglar = dizeleri_topla(veri, max_adet=20000)
            eslesen_aglar = []
            for ag in aday_aglar:
                try:
                    net = ipaddress.ip_network(ag, strict=False)
                    if hedef_ip in net:
                        eslesen_aglar.append(str(net))
                except ValueError:
                    continue
            if eslesen_aglar:
                for net in list(dict.fromkeys(eslesen_aglar))[:20]:
                    sonuclar.append(f"Eslesen Blok: {net}")
            else:
                sonuclar.append("ip-ranges.json icinde eslesen blok bulunamadi.")
        except ValueError:
            sonuclar.append("Gecersiz IP formati.")

    for s in sonuclar:
        print("  ", s)
    cikti_kaydet("2_ip", ip_str, sonuclar)


# 3. Secenek: Site / Web Recon
def secenek_3_web_recon():
    hedef = input("Hedef URL veya domain: ").strip()
    if not hedef:
        return
    durum, basliklar, govde, son_url = http_istek(hedef)
    bulgular = [f"URL: {son_url}", f"HTTP Durum: {durum}"]
    for anahtar in ("Server", "X-Powered-By", "Content-Type", "Via"):
        if anahtar in basliklar:
            bulgular.append(f"Baslik {anahtar}: {basliklar[anahtar]}")

    tech_veri = json_yukle("technologies.json")
    if tech_veri is not None:
        imzalar = [t.lower() for t in dizeleri_topla(tech_veri, max_adet=5000) if 2 <= len(t) <= 60]
        tum_metin = (str(basliklar) + "\n" + govde).lower()
        eslesen_tech = [imp for imp in imzalar if imp in tum_metin]
        for t in list(dict.fromkeys(eslesen_tech))[:30]:
            bulgular.append(f"Tespit Edilen Teknoloji/Iz: {t}")

    for b in bulgular:
        print("  ", b)
    cikti_kaydet("3_web", hedef, bulgular)


# 4. Secenek: Port Scan
def secenek_4_port_scan():
    hedef = input("Hedef IP veya domain: ").strip()
    if not hedef:
        return
    veri = json_yukle("ports.json")
    portlar = sayilari_topla(veri, max_adet=500) if veri is not None else [21, 22, 80, 443, 8080]
    if not portlar:
        portlar = [21, 22, 80, 443, 8080]

    print(f"[*] {hedef} icin {len(portlar)} port taraniyor...")
    acik_portlar = []

    def _port_kontrol(p):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.6)
        try:
            if s.connect_ex((hedef, p)) == 0:
                try:
                    servis = socket.getservbyport(p)
                except OSError:
                    servis = "unknown"
                return f"ACIK Port {p}/tcp ({servis})"
        except OSError:
            pass
        finally:
            s.close()
        return None

    with ThreadPoolExecutor(max_workers=25) as havuz:
        for sonuc in havuz.map(_port_kontrol, portlar):
            if sonuc:
                acik_portlar.append(sonuc)
                print("  ", sonuc)

    if not acik_portlar:
        acik_portlar.append("Acik port bulunamadi veya zaman asimina ugradi.")
    cikti_kaydet("4_ports", hedef, acik_portlar)


# 5. Secenek: Username Lookup
def secenek_5_username():
    kullanici = input("Aranacak kullanici adi: ").strip()
    if not kullanici:
        return
    veri = json_yukle("wmn-data.json")
    if veri is None:
        return

    aday_url = []

    def _url_topla(obj):
        if len(aday_url) >= 200:
            return
        if isinstance(obj, str) and "http" in obj and "{account}" in obj:
            aday_url.append(obj.replace("{account}", kullanici))
        elif isinstance(obj, list):
            for x in obj:
                _url_topla(x)
        elif isinstance(obj, dict):
            for v in obj.values():
                _url_topla(v)

    _url_topla(veri)
    aday_url = list(dict.fromkeys(aday_url))
    if not aday_url:
        print("[!] wmn-data.json icinde {account} iceren URL bulunamadi.")
        return

    print(f"[*] {len(aday_url)} platform URL'si canli kontrol ediliyor...")
    bulunanlar = []

    def _kontrol(u):
        durum, _, _, _ = http_istek(u, timeout=3)
        if durum in (200, 301, 302):
            return f"[{durum}] {u}"
        return None

    with ThreadPoolExecutor(max_workers=15) as havuz:
        for kayit in havuz.map(_kontrol, aday_url):
            if kayit:
                bulunanlar.append(kayit)
                print("  ", kayit)

    if not bulunanlar:
        bulunanlar.append("Aktif profil bulunamadi.")
    cikti_kaydet("5_user", kullanici, bulunanlar)


# 6. Secenek: Exposure & Endpoint Analysis
def secenek_6_endpoints():
    hedef = input("Hedef domain veya temel URL (ornek: example.com): ").strip()
    if not hedef:
        return
    temel = hedef if hedef.startswith(("http://", "https://")) else "https://" + hedef
    temel = temel.rstrip("/")

    yollar = []
    for dosya in ("commonpaths.json", "endpoints.json"):
        v = json_yukle(dosya)
        if v is not None:
            yollar.extend(dizeleri_topla(v, max_adet=500))

    temiz_yollar = []
    for y in yollar:
        y_temiz = y.strip()
        if y_temiz.startswith("/") and len(y_temiz) < 120:
            temiz_yollar.append(y_temiz)
    temiz_yollar = list(dict.fromkeys(temiz_yollar))[:150]

    print(f"[*] {len(temiz_yollar)} yol canli kontrol ediliyor...")
    bulgular = []

    def _yol_kontrol(yol):
        durum, _, _, _ = http_istek(temel + yol, timeout=3)
        if durum in (200, 204, 301, 302, 401, 403):
            return f"[{durum}] {temel}{yol}"
        return None

    with ThreadPoolExecutor(max_workers=15) as havuz:
        for kayit in havuz.map(_yol_kontrol, temiz_yollar):
            if kayit:
                bulgular.append(kayit)
                print("  ", kayit)

    if not bulgular:
        bulgular.append("Dikkat ceken HTTP yaniti donen yol bulunamadi.")
    cikti_kaydet("6_endpoints", hedef, bulgular)


# 7. Secenek: Subdomain & DNS Intelligence
def secenek_7_subdomain():
    hedef = input("Hedef domain (ornek: example.com): ").strip()
    if not hedef:
        return
    mod = input("Liste boyutu [1: 500 (hizli), 2: 50000 (genis)]: ").strip()
    dosya = "subdomains_50000.json" if mod == "2" else "subdomains_500.json"
    veri = json_yukle(dosya)
    if veri is None:
        return

    kelimeler = dizeleri_topla(veri, max_adet=60000)
    adaylar = [f"{k.lstrip('*.')}.{hedef}" for k in kelimeler if k and "." not in k]
    adaylar = list(dict.fromkeys(adaylar))

    if len(adaylar) > 2000:
        print(f"[!] {len(adaylar)} aday var; hiz icin ilk 2000 aday canli DNS cozumlenecek.")
        adaylar = adaylar[:2000]
    else:
        print(f"[*] {len(adaylar)} aday alt alan adi canli DNS ile kontrol ediliyor...")

    aktif_kayitlar = []
    with ThreadPoolExecutor(max_workers=30) as havuz:
        for host, ipler in havuz.map(dns_coz, adaylar):
            if ipler:
                kayit = f"{host} -> {', '.join(ipler)}"
                aktif_kayitlar.append(kayit)
                print("  ", kayit)

    if not aktif_kayitlar:
        aktif_kayitlar.append("Cozumlenen aktif alt alan adi bulunamadi.")
    cikti_kaydet("7_subdomain", hedef, aktif_kayitlar)


# 8. Secenek: Dork & Sensitive Footprint Hunter
def secenek_8_dork():
    hedef = input("Hedef domain (ornek: example.com): ").strip()
    if not hedef:
        return
    kaynak = input("Kaynak [1: all_google_dorks.json, 2: ghdb.json, 3: dorks.json]: ").strip()
    secim_map = {"2": "ghdb.json", "3": "dorks.json"}
    dosya = secim_map.get(kaynak, "all_google_dorks.json")
    veri = json_yukle(dosya)
    if veri is None:
        return

    ham_dorklar = dizeleri_topla(veri, max_adet=5000)
    sorgular = []
    for d in ham_dorklar:
        if any(op in d for op in ["inurl:", "intitle:", "ext:", "filetype:", "site:", "intext:"]):
            sorgular.append(f"site:{hedef} {d}")
    sorgular = list(dict.fromkeys(sorgular))[:15]

    print(f"[*] {len(sorgular)} dork sorgusu canli araniyor...")
    bulgular = []
    for q in sorgular:
        encoded = urllib.parse.quote_plus(q)
        arama_url = f"https://html.duckduckgo.com/html/?q={encoded}"
        durum, _, govde, _ = http_istek(arama_url, timeout=5)
        if durum == 200 and govde:
            linkler = re.findall(r'class="result__url"[^>]*>([^<]+)<', govde)
            temiz_linkler = [l.strip() for l in linkler if l.strip()]
            if temiz_linkler:
                for tl in temiz_linkler[:5]:
                    kayit = f"[{q}] -> {tl}"
                    bulgular.append(kayit)
                    print("  ", kayit)
            else:
                bulgular.append(f"[Sonuc yok] {q}")
        else:
            bulgular.append(f"[Sorgu atlanmis/durum:{durum}] {q}")
        time.sleep(0.5)

    if not bulgular:
        bulgular.append("Canli dork sonucu bulunamadi.")
    cikti_kaydet("8_dork", hedef, bulgular)


# 9. Secenek: Log Collector & Footprint Extractor
def secenek_9_log():
    log_yolu = input("Analiz edilecek log/metin dosyasi yolu: ").strip().strip('"')
    if not os.path.exists(log_yolu):
        print("[!] Log dosyasi bulunamadi.")
        return

    cip_veri = json_yukle("cip_c2_detect_query.json")
    filtre_kelimeler = [k.lower() for k in dizeleri_topla(cip_veri, max_adet=500) if len(k) >= 3] if cip_veri else []

    with open(log_yolu, "r", encoding="utf-8", errors="ignore") as f:
        satirlar = f.readlines()

    eslesenler = []
    for idx, satir in enumerate(satirlar, 1):
        s_kucuk = satir.lower()
        if any(f in s_kucuk for f in filtre_kelimeler):
            eslesenler.append(f"[Satir {idx}] {satir.strip()}")

    print(f"[*] Toplam {len(satirlar)} satir tarandi, {len(eslesenler)} eslesme bulundu.")
    for ornek in eslesenler[:10]:
        print("   ->", ornek)
    cikti_kaydet("9_log", os.path.basename(log_yolu), eslesenler)


# 10. Secenek: GitHub / Paste & Code Footprint
def secenek_10_code():
    hedef = input("Aranacak hedef (marka, domain veya kullanici adi): ").strip()
    if not hedef:
        return
    veri = json_yukle("patterns.json")
    if veri is None:
        return

    desenler = [p for p in dizeleri_topla(veri, max_adet=2000) if len(p) >= 4]
    secili_desenler = desenler[:10] if desenler else [""]

    print(f"[*] GitHub uzerinde '{hedef}' icin canli arama yapiliyor...")
    bulgular = []
    for p in secili_desenler:
        sorgu_metni = f"{hedef} {p}".strip()
        encoded = urllib.parse.quote_plus(sorgu_metni)
        api_url = f"https://api.github.com/search/repositories?q={encoded}&per_page=3"
        durum, _, govde, _ = http_istek(
            api_url,
            timeout=5,
            ekstra_basliklar={"Accept": "application/vnd.github+json"},
        )
        if durum == 200 and govde:
            try:
                veri_json = json.loads(govde)
                ogeler = veri_json.get("items", [])
                for oge in ogeler:
                    tam_ad = oge.get("full_name", "")
                    html_url = oge.get("html_url", "")
                    kayit = f"[{sorgu_metni}] -> {tam_ad} ({html_url})"
                    bulgular.append(kayit)
                    print("  ", kayit)
            except json.JSONDecodeError:
                pass
        elif durum in (403, 429):
            bulgular.append(f"[GitHub Rate Limit / {durum}] {sorgu_metni}")
            print(f"  [!] GitHub istek limiti ({durum}), bekleme gerekiyor.")
            break
        else:
            bulgular.append(f"[Durum:{durum}] {sorgu_metni}")
        time.sleep(1.0)

    if not bulgular:
        bulgular.append("Eslesen GitHub kaydi bulunamadi.")
    cikti_kaydet("10_code", hedef, bulgular)


def menu():
    while True:
        print(BANNER)
        print("1. Domain Lookup")
        print("2. IP Address")
        print("3. Site / Web Recon")
        print("4. Port Scan")
        print("5. Username Lookup")
        print("6. Exposure & Endpoint Analysis")
        print("7. Subdomain & DNS Intelligence")
        print("8. Dork & Sensitive Footprint Hunter")
        print("9. Log Collector & Footprint Extractor")
        print("10. GitHub / Paste & Code Footprint")
        print("0. Cikis")

        secim = input("\nSecim yapin: ").strip()
        if secim == "1":
            secenek_1_domain()
        elif secim == "2":
            secenek_2_ip()
        elif secim == "3":
            secenek_3_web_recon()
        elif secim == "4":
            secenek_4_port_scan()
        elif secim == "5":
            secenek_5_username()
        elif secim == "6":
            secenek_6_endpoints()
        elif secim == "7":
            secenek_7_subdomain()
        elif secim == "8":
            secenek_8_dork()
        elif secim == "9":
            secenek_9_log()
        elif secim == "10":
            secenek_10_code()
        elif secim == "0":
            print("Cikiliyor...")
            break
        else:
            print("[!] Gecersiz secim.")
        input("\nDevam etmek icin Enter'a bas...")


if __name__ == "__main__":
    menu()