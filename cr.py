import json
import os
import re
import time
import random
import urllib.robotparser
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

# --- KONFIGURASI PIPELINE ---
ROBOTS_URL = "https://www.lazada.co.id/robots.txt"
SEED_URLS = [
    "https://www.lazada.co.id/tag/sweater-wanita-korean-style/?q=sweater%20wanita%20korean%20style&catalog_redirect_tag=true",
    "https://www.lazada.co.id/tag/sweater-wanita-korean-style/?page=2&q=sweater%20wanita%20korean%20style",
    "https://www.lazada.co.id/tag/sweater-wanita-korean-style/?page=3&q=sweater%20wanita%20korean%20style",
    "https://www.lazada.co.id/tag/sweater-wanita-korean-style/?page=4&q=sweater%20wanita%20korean%20style",
]
TARGET_TAMBAHAN_DOKUMEN = 50        # Target dokumen baru yang diambil dari kategori ini
OUTPUT_FILE = "hasil_review.json"
KATEGORI_LABEL = "sweater wanita korean style"
ID_PREFIX = "lzd_sweater"


# --- 1. VALIDASI ETIKA CRAWLING (ROBOTS.TXT) ---
def init_robots_parser(robots_url: str) -> urllib.robotparser.RobotFileParser:
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    try:
        rp.read()
        print(f"[ROBOTS.TXT] Berhasil memuat aturan dari {robots_url}")
    except Exception as e:
        print(f"[ROBOTS.TXT] Peringatan gagal membaca robots.txt ({e}), lanjut dengan default.")
    return rp


def is_allowed(rp: urllib.robotparser.RobotFileParser, url: str) -> bool:
    """Memastikan URL tidak melanggar aturan Disallow (seperti /undefined/ atau login)."""
    try:
        return rp.can_fetch("*", url)
    except Exception:
        return True


# --- 2. NORMALISASI TEKS ---
def clean_text(text: str) -> str:
    """Membersihkan whitespace ganda, newline, dan spasi berlebih."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


# --- 3. EKSTRAKSI DATA (JSON-LD + DOM FALLBACK) ---
def extract_json_ld_metadata(soup: BeautifulSoup) -> dict:
    """Prioritas 1: Mengambil metadata produk (nama, harga, rating) dari JSON-LD."""
    info = {
        "nama_produk": "",
        "harga": "-",
        "rating_rata_rata": None,
        "total_ulasan_produk": 0,
        "ulasan": []
    }

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            raw = json.loads(script.string or "")
            items = raw if isinstance(raw, list) else [raw]
            for obj in items:
                if obj.get("@type") == "Product":
                    info["nama_produk"] = clean_text(obj.get("name", ""))

                    offers = obj.get("offers", {})
                    if isinstance(offers, dict):
                        price = offers.get("price") or offers.get("lowPrice")
                        currency = offers.get("priceCurrency", "IDR")
                        if price:
                            info["harga"] = f"{currency} {price}"

                    agg = obj.get("aggregateRating", {})
                    if isinstance(agg, dict):
                        info["rating_rata_rata"] = agg.get("ratingValue")
                        info["total_ulasan_produk"] = int(agg.get("reviewCount", 0) or 0)

                    reviews = obj.get("review", [])
                    if isinstance(reviews, dict):
                        reviews = [reviews]
                    for rev in reviews:
                        komentar = clean_text(rev.get("reviewBody", ""))
                        if komentar:
                            author_obj = rev.get("author", {})
                            penulis = author_obj.get("name") if isinstance(author_obj, dict) else str(author_obj)
                            rating_obj = rev.get("reviewRating", {})
                            bintang = rating_obj.get("ratingValue") if isinstance(rating_obj, dict) else None
                            info["ulasan"].append({
                                "penulis": clean_text(penulis) or "Anonim",
                                "rating": bintang,
                                "tanggal": clean_text(rev.get("datePublished", "-")),
                                "varian": "-",
                                "komentar": komentar
                            })
        except Exception:
            continue

    return info


def extract_reviews_dom(soup: BeautifulSoup) -> list:
    """Prioritas 2: Ekstraksi kartu ulasan desain baru Lazada berbasis jangkar tanggal YYYY-MM-DD."""
    extracted = []
    seen_comments = set()

    date_nodes = soup.find_all(string=re.compile(r"^\s*\d{4}-\d{2}-\d{2}\s*$"))

    for d_node in date_nodes:
        tanggal = clean_text(d_node)
        card = d_node.parent
        best_card = card

        # Naik ke container kartu ulasan hingga mencakup komentar, namun berhenti sebelum memuat 2 ulasan berbeda
        for _ in range(6):
            if not card or not card.parent:
                break
            card = card.parent
            card_text = card.get_text(" ", strip=True)
            dates_inside = re.findall(r"\d{4}-\d{2}-\d{2}", card_text)
            if len(dates_inside) > 1:
                break
            if len(card_text) > 35:
                best_card = card

        if not best_card:
            continue

        lines = [clean_text(line) for line in best_card.get_text("\n").split("\n") if clean_text(line)]

        penulis = "Anonim"
        varian_list = []
        komentar_kandidat = []

        for idx, line in enumerate(lines):
            if line == tanggal:
                if idx > 0 and len(lines[idx - 1]) > 1:
                    penulis = lines[idx - 1]
            elif re.match(r"^(Warna|Ukuran|Varian|Size|Color)\s*:", line, re.IGNORECASE):
                varian_list.append(line)
            elif re.match(r"^(Helpful|Membantu|\(\d+\)|\d+)$", line, re.IGNORECASE):
                continue
            elif line != penulis and len(line) > 3:
                komentar_kandidat.append(line)

        komentar = max(komentar_kandidat, key=len) if komentar_kandidat else ""
        if komentar and komentar not in seen_comments:
            seen_comments.add(komentar)
            extracted.append({
                "penulis": penulis,
                "rating": None,
                "tanggal": tanggal,
                "varian": ", ".join(varian_list) if varian_list else "-",
                "komentar": komentar
            })

    return extracted


# --- 4. CRAWLING URL PRODUK ---
def crawl_product_links(page, seed_urls: list, rp: urllib.robotparser.RobotFileParser) -> list:
    seen_urls = set()
    product_urls = []

    for seed in seed_urls:
        if not is_allowed(rp, seed):
            print(f"[ROBOTS.TXT] Seed dilewati: {seed}")
            continue

        print(f"[CRAWL] Mengumpulkan link produk dari: {seed}")
        try:
            page.goto(seed, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3500)

            if "punish" in page.url.lower() or "login" in page.url.lower():
                print("  [!] TERDETEKSI CAPTCHA DI HALAMAN PENCARIAN!")
                input("  >>> Selesaikan slider CAPTCHA di jendela Chrome, lalu tekan ENTER...")
                page.wait_for_timeout(2500)

            for _ in range(4):
                page.mouse.wheel(0, 900)
                page.wait_for_timeout(900)

            soup = BeautifulSoup(page.content(), "html.parser")
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if "/products/" in href and href.split("?")[0].endswith(".html"):
                    if href.startswith("//"):
                        href = "https:" + href
                    elif href.startswith("/"):
                        href = "https://www.lazada.co.id" + href

                    clean_url = href.split("?")[0]
                    if clean_url not in seen_urls and is_allowed(rp, clean_url):
                        seen_urls.add(clean_url)
                        product_urls.append(clean_url)
        except Exception as e:
            print(f"  [!] Gagal crawling seed {seed}: {e}")

    print(f"[CRAWL] Total URL produk unik & diizinkan robots.txt: {len(product_urls)}\n")
    return product_urls


# --- 5. PIPELINE UTAMA SCRAPING ---
def run_pipeline():
    rp = init_robots_parser(ROBOTS_URL)

    # Muat data lama jika hasil_review.json sudah ada (agar data sebelumnya tidak tertimpa)
    dataset = []
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
                dataset = json.load(f)
            print(f"[INFO] Memuat {len(dataset)} dokumen yang sudah ada di '{OUTPUT_FILE}'.")
        except Exception:
            dataset = []

    scraped_urls = {item["url"] for item in dataset if "url" in item}
    baru_tersimpan = 0

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir="./lazada_profile",
            channel="chrome",
            headless=False,
            args=["--disable-blink-features=AutomationControlled", "--start-maximized"],
            no_viewport=True
        )
        page = context.pages[0] if context.pages else context.new_page()

        product_urls = crawl_product_links(page, SEED_URLS, rp)

        for idx, prod_url in enumerate(product_urls, start=1):
            if baru_tersimpan >= TARGET_TAMBAHAN_DOKUMEN:
                break
            if prod_url in scraped_urls:
                continue

            print(f"[SCRAPE {idx}/{len(product_urls)}] {prod_url}")
            try:
                page.goto(prod_url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(2500)

                # Deteksi jika Lazada mengalihkan ke halaman CAPTCHA / Login
                if "punish" in page.url.lower() or "login" in page.url.lower() or page.locator("h1").count() == 0:
                    print("  [!] TERDETEKSI VERIFIKASI / CAPTCHA LAZADA!")
                    input("  >>> Selesaikan CAPTCHA / tutup popup di jendela Chrome, lalu tekan ENTER...")
                    page.wait_for_timeout(2000)

                # Auto-klik tab "Ulasan" jika muncul di bilah navigasi produk
                try:
                    tab_ulasan = page.get_by_text(re.compile(r"^Ulasan(\s*\(\d+\))?$", re.IGNORECASE)).first
                    if tab_ulasan.count() > 0:
                        tab_ulasan.click(timeout=3000)
                        page.wait_for_timeout(2000)
                except Exception:
                    pass

                # Scroll bertahap agar elemen ulasan lazy-load ter-render sempurna
                for _ in range(10):
                    page.mouse.wheel(0, 800)
                    page.wait_for_timeout(700)

                soup = BeautifulSoup(page.content(), "html.parser")

                # Ekstraksi metadata dari JSON-LD + Fallback DOM
                record = extract_json_ld_metadata(soup)

                if not record["nama_produk"]:
                    h1 = soup.find("h1")
                    if h1:
                        record["nama_produk"] = clean_text(h1.get_text())
                    elif soup.title:
                        record["nama_produk"] = clean_text(soup.title.get_text()).split("|")[0].strip()

                if record["harga"] == "-":
                    harga_el = soup.select_one("[class*='price']")
                    if harga_el:
                        record["harga"] = clean_text(harga_el.get_text())

                ulasan_dom = extract_reviews_dom(soup)
                if len(ulasan_dom) > len(record["ulasan"]):
                    record["ulasan"] = ulasan_dom

                # Validasi kelengkapan sebelum disimpan
                if not record["nama_produk"] or len(record["ulasan"]) == 0:
                    print(f"  -> Dilewati (Nama: '{record['nama_produk'][:30]}' | Ulasan: 0)")
                    continue

                baru_tersimpan += 1
                dokumen = {
                    "id": f"{ID_PREFIX}_{baru_tersimpan:03d}",
                    "kategori": KATEGORI_LABEL,
                    "nama_produk": record["nama_produk"],
                    "harga": record["harga"],
                    "rating_rata_rata": record["rating_rata_rata"],
                    "url": prod_url,
                    "jumlah_ulasan_terekstrak": len(record["ulasan"]),
                    "ulasan": record["ulasan"]
                }
                dataset.append(dokumen)
                scraped_urls.add(prod_url)
                print(f"  -> TERSIMPAN ({baru_tersimpan}/{TARGET_TAMBAHAN_DOKUMEN}): {dokumen['nama_produk'][:45]} | {len(record['ulasan'])} ulasan")

                # Checkpoint simpan setiap 5 dokumen baru
                if baru_tersimpan % 5 == 0:
                    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
                        json.dump(dataset, f, ensure_ascii=False, indent=2)

                # Politeness delay antar request
                time.sleep(random.uniform(3.0, 5.0))

            except Exception as e:
                print(f"  [!] Error scraping {prod_url}: {e}")

        context.close()

    # Simpan hasil akhir
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    print(f"\nSelesai! Berhasil menambah {baru_tersimpan} dokumen baru. Total keseluruhan di '{OUTPUT_FILE}': {len(dataset)} dokumen.")


if __name__ == "__main__":
    run_pipeline()