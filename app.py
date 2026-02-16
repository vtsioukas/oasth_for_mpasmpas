from flask import Flask
from map_oasth_line_6 import MapGenerator
import threading
import sys
import time

app = Flask(__name__)

# Initialize Generator
csv_file = "oasth_line_6_stops.csv"
generator = MapGenerator(csv_file)

def background_update_loop():
    """Runs forever, updating data every 2 minutes."""
    while True:
        try:
            generator.update_data()
        except Exception as e:
            print(f"Error in background update: {e}")
        time.sleep(120)

# Start background thread immediately
update_thread = threading.Thread(target=background_update_loop, daemon=True)
update_thread.start()

# Route for the home page (Line 6 map)
@app.route('/')
def home():
    if not generator.df is None:
        return generator.get_map_html()
    else:
        return "<h3>Error: Data not loaded. Check server logs.</h3>"

if __name__ == "__main__":
    # Run on 0.0.0.0 to be accessible from outside Docker
    app.run(host='0.0.0.0', port=4444)
