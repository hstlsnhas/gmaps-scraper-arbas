# 🗺️ Google Maps Scraper — Daerah Istimewa Yogyakarta

A Selenium-based scraper to collect business and public facility location data across the Special Region of Yogyakarta (DIY) directly from Google Maps — including names, addresses, and high-precision GPS coordinates.

---

## 📋 Overview

This script automates Google Maps searches, scrolls results to the very end, then extracts the **actual place coordinates** (not camera view coordinates) and **full addresses** for every location found.

Coordinates are extracted using a 4-layer priority system to guarantee accuracy:
1. `!3d` / `!4d` — true place coordinates (most accurate)
2. `!8m2!3d!4d` — alternative place coordinate format
3. `@lat,lng` — view/camera coordinates (fallback)
4. `ll=lat,lng` — last-resort fallback

---

## 📦 CSV Output Schema

Each output file contains the following columns:

```
name, address, latitude, longitude, sector
```

Example row:

```csv
nama,alamat,latitude,longitude,sektor
Catering Bu Tini,"Jl. Kaliurang No. 5, Sleman, DIY",-7.7523,110.3891,Catering
```

---

## 🛠️ Installation

**Prerequisites:**
- Python 3.8+
- Google Chrome (latest version)
- ChromeDriver (managed automatically by `webdriver-manager`)

**Install dependencies:**

```bash
pip install -r requirements.txt
```

`requirements.txt`:

```
selenium
pandas
webdriver-manager
```

---

## 🚀 Usage

**1. Run all subjects at once:**

```bash
python scraper.py
```

**2. Add a new subject:**

Edit the `SUBJECTS` array in `scraper.py`:

```python
SUBJECTS = [
    {
        "nama": "Hotel",
        "query": "Hotel di Yogyakarta",
        "file": "hotel.csv",
        "keywords": ["hotel", "penginapan", "resort", "homestay"]
    }
]
```

**3. Run in headless mode** (no browser window):

Uncomment this line inside `setup_driver()`:

```python
# chrome_options.add_argument("--headless")
```

---

## ⚙️ Configuration

| Parameter | Default | Description |
|---|---|---|
| `SCROLL_PAUSE_TIME` | `2` sec | Pause between each scroll step |
| `MAX_SCROLL_ATTEMPTS` | `30` | Maximum scroll attempts before stopping |

---

## 🔍 How It Works

```
Google Maps
    │
    ▼
Type search query
    │
    ▼
Scroll results panel to end (auto-detects end of list)
    │
    ▼
Collect all unique place names
    │
    ▼
For each place:
   ├── Open detail page
   ├── Extract coordinates from URL (!3d!4d priority system)
   ├── Extract address (multi-selector with fallback chain)
   └── Extract category/sector
    │
    ▼
Save to CSV (sorted by name)
```

---

## 📁 Project Structure

```
google-maps-scraper-diy/
│
├── main.py          # Main script
├── requirements.txt    # Python dependencies
├── README.md           # This file
│
└── output/             # Scraped data output
    ├── restoran.csv
    ├── rumah_sakit.csv
    ├── sekolah.csv
    └── ...
```

---

## ⚠️ Notes

- Uses a real Chrome browser (not raw HTTP requests), making it more resilient to Google Maps UI changes and bot detection.
- Scraping speed is intentionally throttled to reduce the chance of being blocked.
- Results may vary depending on network conditions and Google Maps UI updates.
- Use for research and development purposes only. Please respect the [Google Maps Terms of Service](https://maps.google.com/help/terms_maps/).

---

## 🤝 Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you'd like to change.