import requests
import json

API_URL = "https://old.oasth.gr/el/api"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "X-Requested-With": "XMLHttpRequest"
}

def fetch_stop_arrivals(stop_id):
    url = f"{API_URL}/getStopArrivals/{int(stop_id)}/?a=1"
    print(f"Fetching {url}...")
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        print(f"Status: {response.status_code}")
        print(f"Raw data chunk: {response.text[:100]}")
        if not response.text or response.text == "null": return []
        return json.loads(response.text)
    except Exception as e:
        print(f"Error: {e}")
        return []

stop_id = 1151
target_route_id = "2237"
target_route_id_2 = "2405"

arrivals = fetch_stop_arrivals(stop_id)
print(f"\nArrivals found: {len(arrivals)}")
for a in arrivals:
    code = str(a.get('route_code'))
    time = a.get('btime2')
    match = (code == target_route_id or code == target_route_id_2)
    print(f" - Route: {code}, Time: {time}, Match 2237/2405: {match}")
