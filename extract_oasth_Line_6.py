import requests
import pandas as pd
import re
import time
import sys
import gzip
import io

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
    print(f"Fetching {url}...")
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as f:
                data_str = f.read().decode('utf-8')
        except OSError:
            data_str = response.text
        
        if not data_str or data_str == "null":
            return []
            
        entries = []
        raw_items = data_str.split("),")
        for item in raw_items:
            clean_item = item.strip()
            if not clean_item:
                continue
            clean_item = clean_item.replace("(", "").replace(")", "")
            clean_item = clean_item.replace(', ', ',')
            clean_item = clean_item.replace('"', '')
            parts = clean_item.split(',')
            entries.append(parts)
        return entries
    except Exception as e:
        print(f"Error fetching {endpoint}: {e}")
        return []

def get_line_6_id():
    lines = fetch_entries("getLines")
    search_term = "6"
    print(f"Searching for Line Code: '{search_term}' or '06'")
    
    for line in lines:
        if len(line) > 2:
            # Check code (index 1)
            code = line[1].strip()
            if code == "6" or code == "06":
                return line[0], line[2]
            
            # Fallback check Name
            if "ΚΑΛΑΜΑΡΙΑ" in line[2].upper() and "ΒΕΝΙΖΕΛΟΥ" in line[2].upper():
                 return line[0], line[2]

    return None, None

def get_routes_for_line(line_id):
    routes_all = fetch_entries("getRoutes")
    target_routes = []
    
    for route in routes_all:
        if len(route) > 1:
            try:
                r_line_id = route[1]
                if r_line_id == str(line_id):
                    target_routes.append({
                        "RouteID": route[0],
                        "Name": route[2],
                        "Direction": route[3]
                    })
            except:
                continue
    return target_routes

def get_stops_for_route(route_id):
    all_route_stops = fetch_entries("getRouteStops")
    stops_on_route = []
    for entry in all_route_stops:
        if len(entry) >= 4:
            if entry[1] == str(route_id):
                stops_on_route.append({
                    "StopID": entry[2],
                    "Index": int(entry[3])
                })
    stops_on_route.sort(key=lambda x: x["Index"])
    return stops_on_route

def fetch_all_stops_details():
    entries = fetch_entries("getStopsB")
    stops_dict = {}
    for entry in entries:
        if len(entry) >= 9:
            try:
                stop_id = entry[0]
                stops_dict[stop_id] = {
                    "Name": entry[2],
                    "Lat": entry[8],
                    "Lon": entry[7]
                }
            except:
                continue
    return stops_dict

def main():
    print("Starting OASTH Data Extraction for Line 6...")
    
    line_id, line_name = get_line_6_id()
    if not line_id:
        print("Error: Line 6 not found!")
        return
    
    print(f"Found Line 6: ID={line_id}, Name={line_name}")
    
    routes = get_routes_for_line(line_id)
    print(f"Found {len(routes)} routes.")
    
    print("Fetching ALL network stops...")
    all_stops_map = fetch_all_stops_details()
    print(f"Loaded {len(all_stops_map)} stops.")
    
    final_data = []

    for route in routes:
        r_id = route["RouteID"]
        r_name = route["Name"]
        print(f"Processing Route: {r_name} (ID: {r_id})")
        
        route_stops = get_stops_for_route(r_id)
        print(f"  - Found {len(route_stops)} stops.")
        
        for item in route_stops:
            s_id = item["StopID"]
            idx = item["Index"]
            details = all_stops_map.get(s_id)
            if details:
                final_data.append({
                    "LineID": line_id,
                    "LineName": line_name,
                    "RouteID": r_id,
                    "RouteName": r_name,
                    "StopOrder": idx,
                    "StopID": s_id,
                    "StopName": details["Name"],
                    "Latitude": details["Lat"],
                    "Longitude": details["Lon"],
                    "WGS84_Coords": f"{details['Lat']}, {details['Lon']}"
                })

    if final_data:
        df = pd.DataFrame(final_data)
        outfile = "oasth_line_6_stops.csv"
        df.to_csv(outfile, index=False, encoding='utf-8-sig')
        print(f"Success! Data saved to {outfile}")
    else:
        print("No data extracted.")

if __name__ == "__main__":
    main()
