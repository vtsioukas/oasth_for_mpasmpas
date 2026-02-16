# Use official Python runtime as a parent image
FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Install system dependencies (needed for some geo libraries if wheels aren't available, but wheels usually suffice)
# We might need gcc or others for shapely/geopandas if binary wheels fail, but let's try slim first.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first to leverage cache
COPY requirements.txt .

# Install dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy only necessary app files
COPY app.py .
COPY map_oasth_line_6.py .
COPY oasth_line_6_stops.csv .

# Expose the port
EXPOSE 4444

# Run the app
CMD ["python", "app.py"]
