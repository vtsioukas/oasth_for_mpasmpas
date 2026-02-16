import pandas as pd
import geopandas as gpd
import matplotlib.pyplot as plt
import contextily as ctx
from shapely.geometry import Point

def map_stops(csv_file, output_image):
    # 1. Load Data
    print(f"Loading data from {csv_file}...")
    try:
        df = pd.read_csv(csv_file)
    except FileNotFoundError:
        print(f"Error: File {csv_file} not found.")
        return

    # 2. Create Geometry Column
    # GeoPandas needs a geometry column. WGS84 = EPSG:4326
    geometry = [Point(xy) for xy in zip(df['Longitude'], df['Latitude'])]
    gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")

    # 3. Convert to Web Mercator for Contextily
    # Contextily background maps usually require EPSG:3857 (Web Mercator)
    gdf_web = gdf.to_crs(epsg=3857)

    # 4. Plot
    print("Plotting map...")
    fig, ax = plt.subplots(figsize=(15, 10))
    
    # Plot stops, colored by RouteName (Direction)
    # We use a categorical plot
    # Get unique routes
    routes = gdf_web['RouteName'].unique()
    colors = ['blue', 'red', 'green', 'orange'] # simple color cycle
    
    for i, route in enumerate(routes):
        subset = gdf_web[gdf_web['RouteName'] == route]
        color = colors[i % len(colors)]
        subset.plot(ax=ax, markersize=50, color=color, label=route, edgecolor='white', alpha=0.8)

    # Add Basemap
    print("Adding basemap...")
    try:
        # Provider: OpenStreetMap.Mapnik is standard.
        # crs=gdf_web.crs ensure it matches
        ctx.add_basemap(ax, source=ctx.providers.OpenStreetMap.Mapnik)
    except Exception as e:
        print(f"Warning: Could not fetch basemap. Check internet connection. Error: {e}")

    # Titles and Labels
    ax.set_title('OASTH Line 1N Bus Stops', fontsize=20)
    ax.set_axis_off() # Turn off axis numbers/box for a cleaner map look
    plt.legend(title="Direction", loc='upper left')

    # 5. Save
    print(f"Saving map to {output_image}...")
    plt.tight_layout()
    plt.savefig(output_image, dpi=300)
    print("Done!")

if __name__ == "__main__":
    map_stops("oasth_line_1n_stops.csv", "oasth_line_1n_map.png")
