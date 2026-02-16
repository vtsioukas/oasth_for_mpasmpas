import pandas as pd
import folium
from folium.plugins import HeatMap, FloatImage
import webbrowser
import os
import sys
import requests
import json
import time
import threading
from datetime import datetime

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

class MapGenerator:
    def __init__(self, csv_file):
        self.csv_file = csv_file
        self.live_data_cache = {}
        self.last_updated = None
        self.df = None
        self.lock = threading.Lock()
        
        # Load static data once
        print(f"Loading data from {self.csv_file}...")
        try:
            self.df = pd.read_csv(self.csv_file)
            self.unique_stop_ids = self.df['StopID'].unique()
        except FileNotFoundError:
            print(f"Error: File {self.csv_file} not found.")
            self.df = None

    def fetch_stop_arrivals(self, stop_id):
        """Fetches live arrivals for a given stop ID."""
        url = f"{API_URL}/getStopArrivals/{stop_id}/?a=1"
        try:
            response = requests.get(url, headers=HEADERS, timeout=5)
            # handle empty responses gracefully
            if not response.text or response.text == "null":
                return []
            try:
                return json.loads(response.text)
            except json.JSONDecodeError:
                return []
        except requests.RequestException:
            return []

    def update_data(self):
        """Updates the live data cache for all stops."""
        if self.df is None:
            return

        print(f"[{datetime.now().strftime('%H:%M:%S')}] Starting background data update...")
        temp_cache = {}
        
        for stop_id in self.unique_stop_ids:
            # We don't sleep here to update as fast as possible in the thread
            # (or maybe a tiny sleep to be nice to CPU/Network)
            temp_cache[stop_id] = self.fetch_stop_arrivals(stop_id)
            time.sleep(0.05) 
            
        with self.lock:
            self.live_data_cache = temp_cache
            self.last_updated = datetime.now()
            
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Data update complete.")

    def get_map_html(self):
        """Generates the Map HTML using the latest cached data."""
        if self.df is None:
            return "<h3>Error: No Data Loaded</h3>"

        # Copy cache reference safely
        with self.lock:
            current_cache = self.live_data_cache.copy()
            last_update_str = self.last_updated.strftime('%H:%M:%S') if self.last_updated else "Never"

        center_lat = self.df['Latitude'].mean()
        center_lon = self.df['Longitude'].mean()
        m = folium.Map(location=[center_lat, center_lon], zoom_start=13)

        colors = {'ΜΕΤΑΒΑΣΗ': 'blue', 'ΕΠΙΣΤΡΟΦΗ': 'red'}
        heat_data = []
        marker_group = folium.FeatureGroup(name="Bus Stops")

        for index, row in self.df.iterrows():
            lat = row['Latitude']
            lon = row['Longitude']
            name = row['StopName']
            order = row['StopOrder']
            direction = row['RouteName']
            stop_id = int(row['StopID'])
            route_id = str(row['RouteID'])

            # Determine marker color
            color = 'green'
            for key, val in colors.items():
                if key in direction:
                    color = val
                    break

            # Live Data Lookup
            waiting_time_str = "No info"
            waiting_time_val = 0
            
            arrivals = current_cache.get(stop_id, [])
            found_bus = False
            
            for arrival in arrivals:
                if str(arrival.get('route_code')) == route_id:
                    try:
                        wt = int(arrival.get('btime2'))
                        waiting_time_str = f"{wt} min"
                        waiting_time_val = wt
                        found_bus = True
                    except (ValueError, TypeError):
                        pass
                    break

            if found_bus:
                heat_data.append([lat, lon, waiting_time_val])

            popup_html = f"""
            <div style="width: 200px;">
                <h4>{name}</h4>
                <b>Direction:</b> {direction}<br>
                <hr>
                <b>Waiting Time (Line 6):</b><br>
                <span style="font-size: 1.2em; color: {'red' if found_bus else 'gray'}">
                    {waiting_time_str}
                </span>
            </div>
            """

            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=300),
                icon=folium.Icon(color=color, icon='bus', prefix='fa')
            ).add_to(marker_group)

        marker_group.add_to(m)

        # Add Heatmap
        if heat_data:
            HeatMap(
                heat_data, 
                name="Waiting Time Heatmap",
                radius=50, 
                blur=30, 
                min_opacity=0.5
            ).add_to(m)

        folium.LayerControl().add_to(m)

        # Add timestamp overlay
        title_html = f'''
             <h3 align="center" style="font-size:16px"><b>Last Updated: {last_update_str}</b></h3>
             '''
        m.get_root().html.add_child(folium.Element(title_html))

        # Auto-Refresh Script (2 minutes)
        refresh_script = """
        <script>
            console.log("Map will refresh in 2 minutes...");
            setTimeout(function(){
                window.location.reload(1);
            }, 120000);
        </script>
        """
        m.get_root().html.add_child(folium.Element(refresh_script))

        return m.get_root().render()

# For testing independently
if __name__ == "__main__":
    generator = MapGenerator("oasth_line_6_stops.csv")
    generator.update_data()
    html = generator.get_map_html()
    with open("oasth_line_6.html", "w", encoding="utf-8") as f:
        f.write(html)
    print("Map generated locally.")
