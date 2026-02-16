import pandas as pd
import folium
import webbrowser
import os
import sys
import requests
import json
import time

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

def fetch_stop_arrivals(stop_id):
    """
    Fetches live arrivals for a given stop ID.
    Returns a list of dictionaries with 'route_code' and 'btime2'.
    """
    url = f"{API_URL}/getStopArrivals/{stop_id}/?a=1"
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        response.raise_for_status()
        data = response.text
        # Normally returns a JSON list
        if not data or data == "null":
            return []
        
        try:
            return json.loads(data)
        except json.JSONDecodeError:
            return []
            
    except requests.RequestException:
        print(f"Warning: Failed to fetch data for Stop {stop_id}")
        return []

def map_stops_dynamic(csv_file, output_html):
    # 1. Load Data
    print(f"Loading data from {csv_file}...")
    try:
        df = pd.read_csv(csv_file)
    except FileNotFoundError:
        print(f"Error: File {csv_file} not found.")
        return

    # 2. Pre-fetch Live Data
    # Identify unique stops to avoid redundant requests
    unique_stop_ids = df['StopID'].unique()
    print(f"Fetching live data for {len(unique_stop_ids)} unique stops. This may take a moment...")
    
    live_data_cache = {}
    
    # Iterate with progress indication
    total = len(unique_stop_ids)
    for i, stop_id in enumerate(unique_stop_ids):
        # Progress every 10 stops
        if i % 10 == 0:
            print(f"  Fetching stop {i+1}/{total}...")
        
        arrivals = fetch_stop_arrivals(stop_id)
        live_data_cache[stop_id] = arrivals
        
        # Be nice to the API
        time.sleep(0.1)

    # 3. Initialize Map
    center_lat = df['Latitude'].mean()
    center_lon = df['Longitude'].mean()
    m = folium.Map(location=[center_lat, center_lon], zoom_start=12)

    # 4. Add Markers
    colors = {'ΜΕΤΑΒΑΣΗ ': 'blue', 'ΕΠΙΣΤΡΟΦΗ ': 'red'}
    
    print("Adding markers to map...")
    for index, row in df.iterrows():
        lat = row['Latitude']
        lon = row['Longitude']
        name = row['StopName']
        order = row['StopOrder']
        direction = row['RouteName']
        stop_id = int(row['StopID']) # Ensure int
        route_id = str(row['RouteID']) # API route_code is string
        
        # Color
        color = 'green'
        for key, val in colors.items():
            if key in direction:
                color = val
                break
        
        # Live Data Lookup
        waiting_time = "No info / Not running"
        arrivals = live_data_cache.get(stop_id, [])
        
        # Find arrival for THIS specific route (1N)
        # We match route_code in API with RouteID from CSV
        found_bus = False
        for arrival in arrivals:
            if str(arrival.get('route_code')) == route_id:
                waiting_time = f"{arrival.get('btime2')} min"
                found_bus = True
                break
        
        # Create popup text
        popup_html = f"""
        <div style="width: 200px;">
            <h4>{name}</h4>
            <b>Order:</b> {order}<br>
            <b>Direction:</b> {direction}<br>
            <hr>
            <b>Live Waiting Time (1N):</b><br>
            <span style="font-size: 1.2em; color: {'red' if found_bus else 'gray'}">
                {waiting_time}
            </span>
        </div>
        """
        
        folium.Marker(
            location=[lat, lon],
            popup=folium.Popup(popup_html, max_width=300),
            icon=folium.Icon(color=color, icon='bus', prefix='fa')
        ).add_to(m)

    # 5. Save Map
    print(f"Saving map to {output_html}...")
    m.save(output_html)
    
    # 6. Open in Browser
    file_path = os.path.abspath(output_html)
    print(f"Opening {file_path} in browser...")
    webbrowser.open('file://' + file_path)
    print("Done!")

if __name__ == "__main__":
    map_stops_dynamic("oasth_line_1n_stops.csv", "oasth_line_1n.html")
