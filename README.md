# Zyvonexx-Osint

Python tabanlı OSINT keşif ve ayak izi analiz aracı (`ana.py`).

## Özellikler
1. Domain Lookup (A/AAAA ve PTR DNS sorguları)
2. IP Address (Çözümleme, PTR ve yerel `ip-ranges.json` blok eşleştirme)
3. Site / Web Recon (HTTP başlık ve `technologies.json` iz analizi)
4. Port Scan (TCP port tarama)
5. Username Lookup (`wmn-data.json` ile profil kontrolü)
6. Exposure & Endpoint Analysis (`commonpaths.json` ve `endpoints.json` yol taraması)
7. Subdomain & DNS Intelligence (Alt alan adı DNS çözümleme)
8. Dork & Sensitive Footprint Hunter (Dork sorguları)
9. Log Collector & Footprint Extractor (Log dosyası analizi)
10. GitHub / Paste & Code Footprint (GitHub repo araması)

## Kullanım
```bash
py ana.py
