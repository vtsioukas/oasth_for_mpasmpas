import requests
import gzip
import io
import sys

# Force UTF-8 encoding for console output
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

API_URL = "https://old.oasth.gr/el/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest"
}

def fetch_entries(endpoint):
    url = f"{API_URL}/{endpoint}/?a=1"
    response = requests.get(url, headers=HEADERS, timeout=30)
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as f:
            data_str = f.read().decode('utf-8')
    except OSError:
        data_str = response.text
    
    raw_items = data_str.split("),")
    for item in raw_items:
        clean_item = item.strip().replace("(", "").replace(")", "").replace('"', '')
        parts = clean_item.split(',')
        print(parts)

fetch_entries("getRoutes")
