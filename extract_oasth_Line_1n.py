import requests
import pandas as pd
import re
import time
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

import gzip
import io

def fetch_entries(endpoint):
    """
    Fetches data from an endpoint that returns a string of tuple-like entries:
    (val1,val2,...),(val1,val2,...),...
    Returns a list of lists, where each inner list represents an entry.
    """
    url = f"{API_URL}/{endpoint}/?a=1"
    print(f"Fetching {url}...")
    try:
        response = requests.get(url, headers=HEADERS, timeout=30)
        response.raise_for_status()
        
        # OASTH API returns raw GZIP data without correct Content-Encoding header sometimes
        # OR the requests library decodes it automatically if header is present.
        # Given the binary garbage we saw, it's likely raw GZIP.
        
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(response.content)) as f:
                data_str = f.read().decode('utf-8')
        except OSError:
            # Maybe it wasn't gzipped?
            data_str = response.text
        
        # specific fix for some empty/weird responses
        if not data_str or data_str == "null":
            return []
            
        entries = []
        # Kotlin split logic: split("),")
        # Text is like: (1, "a", ...),(2, "b", ...)
        
        # We need to be careful with Split. 
        # If we just split by "),", we get items like `(1, "a", ...`
        
        raw_items = data_str.split("),")
        for item in raw_items:
            clean_item = item.strip()
            if not clean_item:
                continue
            
            # Remove opening parenthesis
            clean_item = clean_item.replace("(", "")
            # Remove closing parenthesis (if it exists - usually only on the very last item if split consumed the delimiter)
            clean_item = clean_item.replace(")", "")
            
            # Replace ", " with "," per Kotlin (though risky for text keys)
            clean_item = clean_item.replace(', ', ',')
            
            # Remove quotes? Kotlin: .replace("\"", "")
            clean_item = clean_item.replace('"', '')
            
            parts = clean_item.split(',')
            entries.append(parts)
            
        return entries
    except Exception as e:
        print(f"Error fetching {endpoint}: {e}")
        return []

def get_line_1n_id():
    """
    Finds the ID for Line 1N.
    Returns (LineID, LineName)
    """
    # Endpoint: getLines
    # Entry format: LineID, LineCode, NameEL, NameEN, ...
    # Example assumption: 1N might be the LineCode (2nd element)
    print("Fetching lines...")
    # Use fetch_entries but let's capture the raw text first for debugging
    url = f"{API_URL}/getLines/?a=1"
    response = requests.get(url, headers=HEADERS)
    with open("debug_lines.txt", "w", encoding="utf-8") as f:
        f.write(response.text)
    
    lines = fetch_entries("getLines")
    print(f"Parsed {len(lines)} lines.")
    
    # Debug: Print first 5 lines to see what we got
    print("Debug: First 5 lines from getLines:")
    for i in range(min(5, len(lines))):
        print(lines[i])
        
    # Find Line 1N
    search_term = "1N"
    print(f"Searching for Line Code: '{search_term}'")
    
    for line in lines:
        if len(line) > 2:
            # line structure: [id, code, nameEL, nameEN, ...]
            # Check code (index 1)
            if line[1].strip() == search_term:
                return line[0], line[2]
            
            # Check if it contains 1N in name
            if "1N" in line[1]:
                 print(f"Potential match in code: {line}")

            if "01N" == line[1].strip():
                return line[0], line[2]

    # Fallback: Search by name keywords
    print("Searching by Name keywords...")
    for line in lines:
         if len(line) > 2:
             name = line[2].upper()
             if "ΑΕΡΟΔΡΟΜΙΟ" in name and "ΚΤΕΛ" in name:
                 print(f"Found via name match: {line}")
                 return line[0], line[2]

    return None, None

def get_routes_for_line(line_id):
    """
    Get Routes for a specific LineID.
    Returns list of RouteIDs.
    """
    # Endpoint: getRoutes
    # Entry format: RouteID, LineID, NameEL, NameEN, ...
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
                        "Direction": route[3] # Assuming NameEN acts as direction desc or similar
                    })
            except:
                continue
    return target_routes

def get_stops_for_route(route_id):
    """
    Get Stop IDs for a RouteID.
    Returns list of (StopID, Index)
    """
    # Endpoint: getRouteStops
    # Entry format: entry_id, route_id, stop_id, stop_index
    # We need to fetch ALL route stops (big file?) or is there a filter?
    # The API fetches EVERYTHING.
    all_route_stops = fetch_entries("getRouteStops")
    
    stops_on_route = []
    for entry in all_route_stops:
        if len(entry) >= 4:
            if entry[1] == str(route_id):
                stops_on_route.append({
                    "StopID": entry[2],
                    "Index": int(entry[3])
                })
    
    # Sort by index
    stops_on_route.sort(key=lambda x: x["Index"])
    return stops_on_route

def fetch_all_stops_details():
    """
    Get details (Lat, Lon, Name) for ALL stops.
    Returns dict: StopID -> {Name, Lat, Lon}
    """
    # Endpoint: getStopsB (Seems to be the one used in Kotlin code)
    # Entry format: stop_id, public_id, nameEL, nameEN, ..., heading, lat, lon, ...
    # Verify index from Kotlin:
    # val internalId = values[0].toInt()
    # val nameEL = values[2]
    # val longitude = values[7].toDouble()
    # val latitude = values[8].toDouble()
    
    entries = fetch_entries("getStopsB")
    stops_dict = {}
    for entry in entries:
        if len(entry) >= 9:
            try:
                stop_id = entry[0]
                stops_dict[stop_id] = {
                    "Name": entry[2],
                    "Lat": entry[8],
                    "Lon": entry[7] # Kotlin says Lon is 7, Lat is 8
                }
            except:
                continue
    return stops_dict

def main():
    print("Starting OASTH Data Extraction...")
    
    # 1. Find Line 1N
    line_id, line_name = get_line_1n_id()
    if not line_id:
        print("Error: Line 1N not found!")
        return
    
    print(f"Found Line 1N: ID={line_id}, Name={line_name}")
    
    # 2. Get Routes (Directions)
    routes = get_routes_for_line(line_id)
    print(f"Found {len(routes)} routes for Line 1N.")
    
    if not routes:
        print("No routes found.")
        return

    # 3. Fetch ALL Stop Details (This fetches the whole network stops, which is heavy but necessary)
    print("Fetching ALL network stops to build coordinate map (this might take a few seconds)...")
    all_stops_map = fetch_all_stops_details()
    print(f"Loaded {len(all_stops_map)} stops.")
    
    final_data = []

    # 4. Process each route
    for route in routes:
        r_id = route["RouteID"]
        r_name = route["Name"]
        print(f"Processing Route: {r_name} (ID: {r_id})")
        
        # Get stops for this route
        route_stops = get_stops_for_route(r_id)
        print(f"  - Found {len(route_stops)} stops.")
        
        for item in route_stops:
            s_id = item["StopID"]
            idx = item["Index"]
            
            # Lookup details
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
            else:
                print(f"  - Warning: Stop ID {s_id} not found in master stops list.")

    # 5. Save to CSV
    if final_data:
        df = pd.DataFrame(final_data)
        outfile = "oasth_line_1n_stops.csv"
        df.to_csv(outfile, index=False, encoding='utf-8-sig') # utf-8-sig for Excel Greek support
        print(f"Success! Data saved to {outfile}")
        print(df[["RouteName", "StopOrder", "StopName", "WGS84_Coords"]].head(10))
    else:
        print("No data extracted.")

if __name__ == "__main__":
    main()
