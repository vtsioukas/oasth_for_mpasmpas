import requests
import pandas as pd
import json
import time
import sys
import gzip
import io
import os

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
    """
    Fetches data from an endpoint that returns a string of tuple-like entries:
    (val1,val2,...),(val1,val2,...),...
    Returns a list of lists, where each inner list represents an entry.
    """
    url = f"{API_URL}/{endpoint}/?a=1"
    # print(f"Fetching {url}...")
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
            
            clean_item = clean_item.replace("(", "").replace(")", "").replace(', ', ',').replace('"', '')
            parts = clean_item.split(',')
            entries.append(parts)
            
        return entries
    except Exception as e:
        print(f"Error fetching {endpoint}: {e}")
        return []

def get_all_lines():
    """
    Fetches all available lines.
    Returns a list of dictionaries: [{'LineID': '...', 'LineCode': '...', 'NameEL': '...'}]
    """
    lines_raw = fetch_entries("getLines")
    lines = []
    for line in lines_raw:
        if len(line) > 2:
            lines.append({
                "LineID": line[0],
                "LineCode": line[1],
                "NameEL": line[2],
                "NameEN": line[3] if len(line) > 3 else ""
            })
    return lines

def get_routes_for_line(line_id):
    """
    Get Routes for a specific LineID.
    Returns list of Route dictionaries.
    """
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
    """
    Get Stop IDs for a RouteID.
    Returns list of dictionaries: [{'StopID': '...', 'Index': ...}]
    """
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
    """
    Get details (Lat, Lon, Name) for ALL stops.
    Returns dict: StopID -> {Name, Lat, Lon}
    """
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

def get_line_data(line_id):
    """
    Orchestrates fetching all data for a specific line.
    Returns a DataFrame with columns similar to the CSV structure.
    """
    # 1. Get Line Details (we might need to fetch all lines to find the name if not provided, 
    # but for now let's assume we proceed with ID)
    lines = get_all_lines()
    line_info = next((l for l in lines if l["LineID"] == str(line_id)), None)
    if not line_info:
        return None
    
    line_name = line_info["NameEL"]

    # 2. Get Routes
    routes = get_routes_for_line(line_id)
    if not routes:
        return None

    # 3. Fetch Master Stop List (Cache this if possible in a real app, 
    # but here we fetch if file doesn't exist or just fetch it)
    # Optimization: Check if we have a local cache file for ALL stops?
    # For now, we fetch it every time we generate a NEW line's data.
    # To avoid 5-10s delay, we could cache it.
    
    stops_cache_file = "all_stops_master.json"
    all_stops_map = {}
    
    if os.path.exists(stops_cache_file):
        # check age?
        try:
            with open(stops_cache_file, "r", encoding="utf-8") as f:
                all_stops_map = json.load(f)
        except:
             pass
    
    if not all_stops_map:
        # print("Fetching ALL network stops...")
        all_stops_map = fetch_all_stops_details()
        with open(stops_cache_file, "w", encoding="utf-8") as f:
            json.dump(all_stops_map, f, ensure_ascii=False)

    final_data = []
    for route in routes:
        r_id = route["RouteID"]
        r_name = route["Name"]
        route_stops = get_stops_for_route(r_id)
        
        for item in route_stops:
            s_id = item["StopID"]
            idx = item["Index"]
            details = all_stops_map.get(str(s_id)) # json keys are strings
            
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
                    "Longitude": details["Lon"]
                })
    
    if not final_data:
        return None
        
    return pd.DataFrame(final_data)

def fetch_stop_arrivals(stop_id):
    """
    Fetches live arrivals for a given stop ID.
    """
    url = f"{API_URL}/getStopArrivals/{stop_id}/?a=1"
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        if not response.text or response.text == "null":
            return []
        try:
            return json.loads(response.text)
        except json.JSONDecodeError:
            return []
    except requests.RequestException:
        return []
