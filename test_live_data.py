import requests
import json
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

def fetch_live_data(stop_id):
    endpoint = f"getStopArrivals/{stop_id}"
    url = f"{API_URL}/{endpoint}/?a=1"
    print(f"Fetching {url}...")
    
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        data = response.text
        
        # Parse JSON
        # The response is usually a JSON string directly.
        try:
            json_data = json.loads(data)
            print("Successfully parsed JSON.")
            print(json.dumps(json_data, indent=2, ensure_ascii=False))
            return json_data
        except json.JSONDecodeError:
            print("Failed to parse JSON. Raw response:")
            print(data)
            return None
            
    except Exception as e:
        print(f"Error: {e}")
        return None

if __name__ == "__main__":
    # Test with Stop ID 4507 from Line 6
    stop_id = 4507
    fetch_live_data(stop_id)
