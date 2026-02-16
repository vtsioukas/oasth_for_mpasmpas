import pandas as pd
import folium
from folium.plugins import HeatMap
import webbrowser
import os
import sys
import requests
import json
import time
import threading
import argparse
import gzip
import io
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

def fetch_entries(endpoint):
    url = f"{API_URL}/{endpoint}/?a=1"
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as f:
                data_str = f.read().decode('utf-8')
        except:
            data_str = response.text
        if not data_str or data_str == "null" or data_str == "[]": return []
        entries = []
        raw_items = data_str.split("),")
        for item in raw_items:
            clean = item.strip().replace("(", "").replace(")", "").replace(', ', ',').replace('"', '')
            if clean: entries.append(clean.split(','))
        return entries
    except: return []

def normalize_code(code):
    if not code: return ""
    return str(code).strip().lower().replace('χ', 'x').lstrip('0') or "0"

def get_line_info(line_number):
    lines = fetch_entries("getLines")
    target = normalize_code(line_number)
    for l in lines:
        if len(l) > 2 and normalize_code(l[1]) == target:
            return {"ID": l[0], "Code": l[1], "Name": l[2]}
    return None

def get_routes_for_line(line_id):
    routes = fetch_entries("getRoutes")
    # Index 0: RouteID, 1: LineID, 2: Name, 4: DirectionID
    return [{"RouteID": r[0], "LineID": r[1], "Name": r[2].strip(), "Direction": r[4].strip() if len(r) > 4 else "1"} 
            for r in routes if len(r) > 1 and r[1] == str(line_id)]

def get_stops_for_route(route_id):
    stops = fetch_entries("getRouteStops")
    # Index 1: RouteID, 2: StopID, 3: StopOrder
    return sorted([{"StopID": r[2], "Idx": int(r[3])} for r in stops if len(r) >= 4 and r[1] == str(route_id)], key=lambda x: x["Idx"])

def fetch_all_stops():
    stops = fetch_entries("getStopsB")
    return {s[0]: {"Name": s[2], "Lat": s[8], "Lon": s[7]} for s in stops if len(s) >= 9}

def fetch_live(stop_id):
    # CRITICAL: Must be integer to avoid float .0 in URL which breaks OASTH API
    url = f"{API_URL}/getStopArrivals/{int(stop_id)}/?a=1"
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        if not r.text or r.text == "null" or r.text == "[]": return []
        return json.loads(r.text)
    except: return []

class OasthMapGenerator:
    def __init__(self, df, line):
        self.df = df
        self.line = line
        self.cache = {}
        self.last = None
        self.lock = threading.Lock()
        
        # Ensure correct types
        self.df['Lat'] = pd.to_numeric(self.df['Lat'], errors='coerce')
        self.df['Lon'] = pd.to_numeric(self.df['Lon'], errors='coerce')
        self.df['StopID'] = pd.to_numeric(self.df['StopID'], errors='coerce').dropna().astype(int)
        self.df = self.df.dropna(subset=['Lat', 'Lon', 'StopID'])
        self.stops = self.df['StopID'].unique().astype(int)

    def update(self):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Updating live data for {len(self.stops)} stops...")
        tmp = {}
        for s in self.stops:
            tmp[s] = fetch_live(s)
            time.sleep(0.05)
        with self.lock:
            self.cache = tmp
            self.last = datetime.now()

    def get_html(self):
        with self.lock:
            cache = self.cache.copy()
            t_str = self.last.strftime('%H:%M:%S') if self.last else "Never"
            
        center_lat = self.df['Lat'].mean()
        center_lon = self.df['Lon'].mean()
        m = folium.Map(location=[center_lat, center_lon], zoom_start=13)
        
        colors = {'ΜΕΤΑΒΑΣΗ': 'blue', 'ΕΠΙΣΤΡΟΦΗ': 'red'}
        heat, group = [], folium.FeatureGroup(name="Bus Stops")
        
        for _, row in self.df.iterrows():
            lat, lon = row['Lat'], row['Lon']
            stop_id, route_id = int(row['StopID']), str(row['RouteID'])
            dir_name = str(row['RouteName'])
            
            # Determine color like map_oasth_line_6.py
            color = 'green'
            for k, v in colors.items():
                if k in dir_name.upper():
                    color = v
                    break
            
            # Live Data Matching (Strict matching like map_oasth_line_6.py)
            arrivals = cache.get(stop_id, [])
            found, wt_str, wt_val = False, "No info", 0
            for a in arrivals:
                if str(a.get('route_code')) == route_id:
                    try:
                        wt_val = int(a.get('btime2'))
                        wt_str = f"{wt_val} min"
                        found = True
                        break
                    except: pass
            
            if found:
                heat.append([lat, lon, wt_val])
            
            # Popup HTML EXACTLY like map_oasth_line_6.py
            pop = f"""
            <div style="width: 200px;">
                <h4>{row['StopName']}</h4>
                <b>Direction:</b> {dir_name}<br>
                <hr>
                <b>Waiting Time (Line {self.line}):</b><br>
                <span style="font-size: 1.2em; color: {'red' if found else 'gray'}">
                    {wt_str}
                </span>
            </div>
            """
            folium.Marker([lat, lon], popup=folium.Popup(pop, max_width=300), 
                          icon=folium.Icon(color=color, icon='bus', prefix='fa')).add_to(group)
        
        group.add_to(m)
        if heat:
            HeatMap(heat, name="Waiting Time Heatmap", radius=50, blur=30, min_opacity=0.5).add_to(m)
        
        folium.LayerControl().add_to(m)
        m.get_root().html.add_child(folium.Element(f'<h3 align="center" style="font-size:16px"><b>Line {self.line} - Last Updated: {t_str}</b></h3>'))
        
        # Auto-Refresh Script like the old version
        m.get_root().html.add_child(folium.Element('<script>setTimeout(function(){ window.location.reload(); }, 60000);</script>'))
        
        return m.get_root().render()

def main():
    parser = argparse.ArgumentParser(description="Generate OASTH Map for any line (CLI).")
    parser.add_argument("line", help="Line number (e.g., 6, 1N, 01X)")
    parser.add_argument("direction", nargs="?", default=None, choices=["forward", "backward"], help="Optional filter")
    parser.add_argument("--live", action="store_true", help="Keep updating every 2 minutes")
    args = parser.parse_args()

    print(f"--- OASTH Map Tool: Line {args.line} ---")
    
    # 1. Resolve Line
    info = get_line_info(args.line)
    if not info: print(f"Error: Line {args.line} not found."); return
    
    # 2. Resolve Routes
    routes = get_routes_for_line(info["ID"])
    if not routes: print(f"Error: No routes found for Line {args.line}."); return

    if args.direction:
        target_dir = "1" if args.direction == "forward" else "2"
        routes = [r for r in routes if r["Direction"] == target_dir]
        if not routes: print(f"No {args.direction} route found."); return
    else:
        print("Showing all directions.")

    # 3. Master Data
    master_file = "all_stops_master.json"
    if os.path.exists(master_file):
        with open(master_file, "r", encoding="utf-8") as f: master = json.load(f)
    else:
        master = fetch_all_stops()
        with open(master_file, "w", encoding="utf-8") as f: json.dump(master, f, ensure_ascii=False)

    # 4. Filter Stops
    total_data = []
    for route in routes:
        print(f"Fetching stops for: {route['Name']}...")
        r_stops = get_stops_for_route(route["RouteID"])
        for s in r_stops:
            det = master.get(str(s["StopID"]))
            if det:
                total_data.append({
                    "RouteID": route["RouteID"], "RouteName": route["Name"],
                    "StopID": s["StopID"], "StopName": det["Name"],
                    "Lat": det["Lat"], "Lon": det["Lon"]
                })
    
    if not total_data: print("Error: No stop data available."); return
    
    gen = OasthMapGenerator(pd.DataFrame(total_data), args.line)
    output_basename = f"map_line_{args.line}"
    if args.direction: output_basename += f"_{args.direction}"
    output_file = output_basename + ".html"
    
    first_run = True
    try:
        while True:
            gen.update()
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(gen.get_html())
            
            if first_run:
                print(f"Success! Map saved to {output_file}")
                webbrowser.open(f"file://{os.path.abspath(output_file)}")
                first_run = False
            
            if not args.live: break
            print("Waiting 2 minutes... (Ctrl+C to stop)")
            time.sleep(120)
    except KeyboardInterrupt:
        print("\nStopped.")

if __name__ == "__main__":
    main()
