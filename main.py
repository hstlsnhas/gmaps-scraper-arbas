"""
Script Scraping Multiple Subjects di Daerah Istimewa Yogyakarta
Sumber data: Google Maps (Selenium)
Output: CSV (file terpisah per subject)

Subjects:
- Bioskop -> bioskop.csv
- Restoran -> restoran.csv
- Pusat Jajanan -> pusat_jajanan.csv
- Terminal & Terminal Barang -> terminal.csv
- Stasiun -> stasiun.csv
- Rest Area -> rest_area.csv
- SPBU & SPBE -> spbu_e.csv

PENTING: Koordinat dan Alamat diambil LANGSUNG dari Google Maps
"""

import pandas as pd
from datetime import datetime
import time
import re
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, StaleElementReferenceException
from webdriver_manager.chrome import ChromeDriverManager


# ============================================================
# KONFIGURASI
# ============================================================
SCROLL_PAUSE_TIME = 2
MAX_SCROLL_ATTEMPTS = 30

# Daftar subject yang akan di-scrape
# Format: (nama_subject, query_pencarian, nama_file_csv, keywords_filter)
SUBJECTS = [
    {
        "nama": "Catering",
        "query": "Catering di Yogyakarta",
        "file": "catering.csv",
        "keywords": ["catering", "katering", "jasa boga", "nasi box", "prasmanan", "tumpeng", "aqiqah", "snack box", "wedding organizer"]
    }
]


# ============================================================
# GOOGLE MAPS SCRAPER (UTAMA)
# ============================================================
def setup_driver():
    """
    Setup Chrome WebDriver dengan opsi yang optimal
    """
    chrome_options = Options()
    chrome_options.add_argument("--start-maximized")
    chrome_options.add_argument("--disable-notifications")
    chrome_options.add_argument("--disable-popup-blocking")
    chrome_options.add_argument("--lang=id-ID")
    # chrome_options.add_argument("--headless")  # Uncomment untuk mode headless
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_experimental_option('excludeSwitches', ['enable-logging'])
    
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service, options=chrome_options)
    return driver


def scroll_results_panel(driver, panel, max_attempts=MAX_SCROLL_ATTEMPTS):
    """
    Scroll panel hasil pencarian untuk memuat lebih banyak data
    """
    print("   Scrolling untuk memuat lebih banyak hasil...")
    
    last_height = 0
    attempts = 0
    
    while attempts < max_attempts:
        # Scroll ke bawah
        driver.execute_script(
            "arguments[0].scrollTop = arguments[0].scrollHeight", 
            panel
        )
        time.sleep(SCROLL_PAUSE_TIME)
        
        # Cek apakah sudah sampai akhir
        new_height = driver.execute_script(
            "return arguments[0].scrollHeight", 
            panel
        )
        
        if new_height == last_height:
            # Coba cari tanda "end of list"
            try:
                end_marker = driver.find_element(
                    By.XPATH, 
                    "//span[contains(text(), 'Anda telah mencapai akhir daftar')]"
                )
                print("   Mencapai akhir daftar hasil.")
                break
            except NoSuchElementException:
                attempts += 1
                if attempts >= 3:
                    break
        else:
            attempts = 0
            
        last_height = new_height
        print(f"   Scroll... (loaded height: {new_height})")
    
    return True


def extract_coordinates_from_url(url):
    """
    Ekstrak latitude dan longitude dari URL Google Maps dengan presisi tinggi
    Prioritas: !3d!4d (koordinat tempat sebenarnya) > @lat,lng (koordinat view)
    
    Contoh URL:
    https://www.google.com/maps/place/.../@-7.7841382,110.3881943,17z/data=...!3d-7.7841382!4d110.3907692...
    
    - @-7.7841382,110.3881943 = koordinat VIEW (posisi kamera) - TIDAK AKURAT
    - !3d-7.7841382!4d110.3907692 = koordinat TEMPAT sebenarnya - AKURAT
    """
    lat, lon = None, None
    
    if not url:
        return lat, lon
    
    # PRIORITAS 1: !3d lat !4d lng (koordinat tempat yang SEBENARNYA - paling akurat)
    # Format: !3d-7.7841382!4d110.3907692
    pattern_3d4d = r'!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)'
    match_3d4d = re.search(pattern_3d4d, url)
    if match_3d4d:
        lat = float(match_3d4d.group(1))
        lon = float(match_3d4d.group(2))
        return lat, lon
    
    # PRIORITAS 2: !8m2!3d!4d (format alternatif)
    # Format: !8m2!3d-7.7841382!4d110.3907692
    pattern_8m = r'!8m2!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)'
    match_8m = re.search(pattern_8m, url)
    if match_8m:
        lat = float(match_8m.group(1))
        lon = float(match_8m.group(2))
        return lat, lon
    
    # PRIORITAS 3: @lat,lng (koordinat view - kurang akurat, hanya jika tidak ada !3d!4d)
    pattern_at = r'@(-?\d+\.\d+),(-?\d+\.\d+)'
    match_at = re.search(pattern_at, url)
    if match_at:
        lat = float(match_at.group(1))
        lon = float(match_at.group(2))
        return lat, lon
    
    # PRIORITAS 4: ll=lat,lng
    pattern_ll = r'll=(-?\d+\.\d+),(-?\d+\.\d+)'
    match_ll = re.search(pattern_ll, url)
    if match_ll:
        lat = float(match_ll.group(1))
        lon = float(match_ll.group(2))
        return lat, lon
    
    return lat, lon


def get_place_details_from_gmaps(driver, place_name):
    """
    Klik tempat dan ambil detail (koordinat & alamat) langsung dari Google Maps
    Returns: (nama, alamat, latitude, longitude)
    """
    try:
        # Tunggu panel detail muncul
        time.sleep(2)
        
        # Ambil koordinat dari URL (paling akurat)
        current_url = driver.current_url
        lat, lon = extract_coordinates_from_url(current_url)
        
        # Jika tidak dapat dari URL, coba dari share link
        if lat is None or lon is None:
            try:
                # Klik tombol share untuk mendapatkan koordinat yang lebih akurat
                share_btn = driver.find_element(By.XPATH, "//button[@data-value='Share']")
                share_btn.click()
                time.sleep(1)
                current_url = driver.current_url
                lat, lon = extract_coordinates_from_url(current_url)
                # Tutup dialog share
                driver.find_element(By.XPATH, "//button[@aria-label='Close']").click()
                time.sleep(0.5)
            except:
                pass
        
        # Ambil alamat dari halaman detail Google Maps
        alamat = ""
        
        # Coba berbagai selector untuk alamat
        address_selectors = [
            "//button[@data-item-id='address']//div[contains(@class, 'fontBodyMedium')]",
            "//div[@data-item-id='address']//div[contains(@class, 'fontBodyMedium')]",
            "//button[contains(@aria-label, 'Alamat')]",
            "//div[contains(@class, 'rogA2c')]//div[contains(@class, 'Io6YTe')]",
            "//div[contains(@class, 'AeaXub')]//div[contains(@class, 'rogA2c')]",
            "//span[contains(text(), 'Jl.') or contains(text(), 'Jalan')]/..",
        ]
        
        for selector in address_selectors:
            try:
                addr_element = driver.find_element(By.XPATH, selector)
                addr_text = addr_element.text.strip()
                if addr_text and len(addr_text) > 5:
                    # Bersihkan alamat
                    if addr_text.startswith("Alamat:"):
                        addr_text = addr_text.replace("Alamat:", "").strip()
                    alamat = addr_text
                    break
            except NoSuchElementException:
                continue
        
        # Jika masih tidak dapat alamat, coba dari aria-label
        if not alamat:
            try:
                addr_btn = driver.find_element(By.XPATH, "//button[contains(@aria-label, 'Alamat:')]")
                aria_label = addr_btn.get_attribute("aria-label")
                if aria_label:
                    alamat = aria_label.replace("Alamat:", "").strip()
            except:
                pass
        
        # Fallback: ambil dari info panel
        if not alamat:
            try:
                info_elements = driver.find_elements(By.XPATH, "//div[contains(@class, 'Io6YTe') and contains(@class, 'fontBodyMedium')]")
                for elem in info_elements:
                    text = elem.text.strip()
                    if text and ('Jl' in text or 'Yogyakarta' in text or 'Sleman' in text or 'Bantul' in text):
                        alamat = text
                        break
            except:
                pass
        
        if not alamat:
            alamat = "Yogyakarta, DIY"
            
        return alamat, lat, lon
        
    except Exception as e:
        return "Yogyakarta, DIY", None, None


def scrape_google_maps(search_query, keywords, subject_name):
    """
    Scraping data dari Google Maps menggunakan Selenium
    Koordinat dan Alamat diambil LANGSUNG dari Google Maps dengan mengklik setiap tempat
    """
    print("\n" + "=" * 60)
    print(f"SCRAPING: {subject_name.upper()}")
    print("=" * 60)
    print(f"Query pencarian: {search_query}")
    
    driver = None
    data_list = []
    
    try:
        # Setup driver
        print("\nMenyiapkan browser...")
        driver = setup_driver()
        
        # Buka Google Maps
        print("Membuka Google Maps...")
        driver.get("https://www.google.com/maps")
        time.sleep(3)
        
        # Cari subject di Yogyakarta
        print(f"Mencari: {search_query}")
        search_box = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "searchboxinput"))
        )
        search_box.clear()
        search_box.send_keys(search_query)
        search_box.send_keys(Keys.ENTER)
        time.sleep(5)
        
        # Tunggu hasil muncul
        print("Menunggu hasil pencarian...")
        try:
            # Cari panel hasil
            results_panel = WebDriverWait(driver, 15).until(
                EC.presence_of_element_located((
                    By.XPATH, 
                    "//div[@role='feed']"
                ))
            )
            
            # Scroll untuk memuat semua hasil
            scroll_results_panel(driver, results_panel)
            
        except TimeoutException:
            print("   Tidak menemukan panel hasil, mencoba metode alternatif...")
        
        time.sleep(2)
        
        # Kumpulkan semua nama tempat terlebih dahulu
        print("\nMengumpulkan daftar tempat...")
        place_elements = driver.find_elements(By.XPATH, "//a[contains(@href, '/maps/place/')]")
        
        place_names = []
        seen_names = set()
        
        for elem in place_elements:
            try:
                nama = elem.get_attribute("aria-label")
                if nama:
                    nama = nama.strip()
                    nama_lower = nama.lower()
                    if nama_lower not in seen_names:
                        seen_names.add(nama_lower)
                        place_names.append(nama)
            except StaleElementReferenceException:
                continue
        
        print(f"   Ditemukan {len(place_names)} tempat unik")
        
        # Klik setiap tempat untuk mendapatkan koordinat dan alamat yang TEPAT
        print("\nMengambil detail setiap tempat (koordinat & alamat dari Google Maps)...")
        
        for idx, nama in enumerate(place_names):
            try:
                # Cari ulang tempat
                search_box = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.ID, "searchboxinput"))
                )
                search_box.clear()
                search_box.send_keys(nama + " Yogyakarta")
                search_box.send_keys(Keys.ENTER)
                time.sleep(3)
                
                # Tunggu halaman detail dimuat
                try:
                    WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, "//h1[contains(@class, 'DUwDvf')]"))
                    )
                except:
                    pass
                
                time.sleep(1)
                
                # Ambil koordinat dari URL
                current_url = driver.current_url
                lat, lon = extract_coordinates_from_url(current_url)
                
                # Ambil SEKTOR/KATEGORI dari halaman detail Google Maps
                sektor = ""
                try:
                    # Selector untuk kategori/sektor di Google Maps (biasanya di bawah nama)
                    sektor_selectors = [
                        "//button[contains(@class, 'DkEaL')]",  # Kategori utama
                        "//span[contains(@class, 'DkEaL')]",
                        "//div[contains(@class, 'skqShb')]//span",  # Kategori di bawah nama
                        "//div[contains(@class, 'LBgpqf')]//button//span",
                        "//div[contains(@class, 'fontBodyMedium')]//span[contains(@class, 'DkEaL')]",
                        "//button[@jsaction]//span[contains(@class, 'DkEaL')]",
                    ]
                    
                    for selector in sektor_selectors:
                        try:
                            elem = driver.find_element(By.XPATH, selector)
                            text = elem.text.strip()
                            if text and len(text) > 2 and not text.startswith('·'):
                                # Filter out non-category text
                                if not any(x in text.lower() for x in ['buka', 'tutup', 'jam', 'ulasan', 'foto', 'km', 'menit']):
                                    sektor = text
                                    break
                        except:
                            continue
                    
                    # Coba dari subtitle area
                    if not sektor:
                        try:
                            subtitle = driver.find_element(By.XPATH, "//div[contains(@class, 'fontBodyMedium')]//span[1]")
                            text = subtitle.text.strip()
                            if text and len(text) > 2 and not any(x in text.lower() for x in ['buka', 'tutup', 'jam', 'ulasan']):
                                sektor = text
                        except:
                            pass
                            
                except Exception as e:
                    pass
                
                if not sektor:
                    sektor = "-"
                
                # Ambil alamat dari halaman detail Google Maps
                alamat = "Yogyakarta, DIY"
                
                # Selector untuk alamat di Google Maps
                try:
                    # Coba beberapa selector
                    addr_selectors = [
                        "//button[@data-item-id='address']//div[contains(@class, 'fontBodyMedium')]",
                        "//div[@data-item-id='address']",
                        "//button[contains(@aria-label, 'Alamat:')]",
                        "//div[contains(@class, 'rogA2c')]//div[1]",
                    ]
                    
                    for selector in addr_selectors:
                        try:
                            elem = driver.find_element(By.XPATH, selector)
                            text = elem.text.strip() or elem.get_attribute("aria-label") or ""
                            if text:
                                text = text.replace("Alamat:", "").strip()
                                if len(text) > 10 and ('Jl' in text or 'Yogya' in text or 'Sleman' in text or 'Bantul' in text or 'No.' in text):
                                    alamat = text
                                    break
                        except:
                            continue
                    
                    # Coba dari info rows
                    if alamat == "Yogyakarta, DIY":
                        info_rows = driver.find_elements(By.XPATH, "//div[contains(@class, 'Io6YTe')]")
                        for row in info_rows:
                            text = row.text.strip()
                            if text and len(text) > 15:
                                if 'Jl' in text or 'Jalan' in text or 'No.' in text:
                                    alamat = text
                                    break
                                elif 'Yogyakarta' in text or 'Sleman' in text or 'Bantul' in text:
                                    alamat = text
                                    break
                except Exception as e:
                    pass
                
                # Simpan data jika koordinat valid
                if lat is not None and lon is not None:
                    data_list.append({
                        "nama": nama,
                        "alamat": alamat,
                        "latitude": lat,
                        "longitude": lon,
                        "sektor": sektor
                    })
                    print(f"   [{idx+1}/{len(place_names)}] {nama}")
                    print(f"       Sektor: {sektor}")
                    print(f"       Alamat: {alamat[:50]}..." if len(alamat) > 50 else f"       Alamat: {alamat}")
                    print(f"       Koordinat: {lat}, {lon}")
                else:
                    print(f"   [{idx+1}/{len(place_names)}] {nama} - SKIP (koordinat tidak ditemukan)")
                
            except Exception as e:
                print(f"   [{idx+1}/{len(place_names)}] {nama} - ERROR: {str(e)[:50]}")
                continue
        
    except Exception as e:
        print(f"\nError saat scraping Google Maps: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        if driver:
            print("\nMenutup browser...")
            driver.quit()
    
    print(f"\nTotal {subject_name} dengan data lengkap: {len(data_list)}")
    return data_list


# ============================================================
# SIMPAN DATA
# ============================================================
def save_to_csv(data: list, filename: str, subject_name: str) -> pd.DataFrame:
    """
    Simpan data ke CSV
    """
    if not data:
        raise ValueError(f"Tidak ada data {subject_name} untuk disimpan")
    
    df = pd.DataFrame(data)
    df = df.sort_values("nama")
    
    # Pilih kolom yang diinginkan (termasuk sektor)
    columns = ["nama", "alamat", "latitude", "longitude", "sektor"]
    df = df[columns]
    
    df.to_csv(filename, index=False, encoding="utf-8-sig")
    return df


def preview_data(df: pd.DataFrame, subject_name: str, n: int = 10):
    """
    Tampilkan preview data
    """
    print(f"\nPREVIEW DATA {subject_name.upper()} ({n} dari {len(df)})")
    print("-" * 70)
    
    for i, (_, row) in enumerate(df.head(n).iterrows()):
        print(f"{i+1}. {row['nama']}")
        print(f"   Sektor    : {row['sektor']}")
        print(f"   Alamat    : {row['alamat']}")
        print(f"   Koordinat : {row['latitude']}, {row['longitude']}")
        print("-" * 70)


# ============================================================
# MAIN
# ============================================================
def scrape_subject(subject):
    """
    Scrape satu subject dan simpan ke CSV
    """
    nama = subject["nama"]
    query = subject["query"]
    filename = subject["file"]
    keywords = subject["keywords"]
    
    print("\n" + "#" * 70)
    print(f"#  MEMULAI SCRAPING: {nama.upper()}")
    print("#" * 70)
    
    try:
        # 1. Scraping dari Google Maps (koordinat & alamat langsung dari GMaps)
        data = scrape_google_maps(query, keywords, nama)
        
        # 2. Simpan ke CSV
        if data:
            df = save_to_csv(data, filename, nama)
            
            print("\n" + "=" * 70)
            print(f"HASIL SCRAPING {nama.upper()}")
            print("=" * 70)
            print(f"File CSV berhasil dibuat: {filename}")
            print(f"Total data: {len(df)}")
            
            preview_data(df, nama, n=5)
            return len(df)
        else:
            print(f"\nTidak ada data {nama} yang berhasil diambil!")
            return 0
            
    except Exception as e:
        print(f"\nTerjadi error saat scraping {nama}: {e}")
        import traceback
        traceback.print_exc()
        return 0


def main():
    print("\n" + "=" * 70)
    print("   SCRAPER MULTI-SUBJECT DAERAH ISTIMEWA YOGYAKARTA")
    print("   Sumber: Google Maps (Selenium)")
    print("=" * 70)
    print(f"Waktu mulai: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    print("\nSubject yang akan di-scrape:")
    for i, subject in enumerate(SUBJECTS, 1):
        print(f"   {i}. {subject['nama']} -> {subject['file']}")
    
    # Hasil scraping
    results = {}
    
    # Scrape setiap subject
    for subject in SUBJECTS:
        count = scrape_subject(subject)
        results[subject["nama"]] = {
            "file": subject["file"],
            "count": count
        }
        print("\n" + "~" * 70)
        print("Menunggu 5 detik sebelum subject berikutnya...")
        time.sleep(5)
    
    # Ringkasan hasil
    print("\n" + "=" * 70)
    print("   RINGKASAN HASIL SCRAPING")
    print("=" * 70)
    total_all = 0
    for nama, info in results.items():
        print(f"   {nama}: {info['count']} data -> {info['file']}")
        total_all += info['count']
    print("-" * 70)
    print(f"   TOTAL KESELURUHAN: {total_all} data")
    
    print(f"\nWaktu selesai: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)


if __name__ == "__main__":
    main()