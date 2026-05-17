import os
import numpy as np
import rasterio
import matplotlib.pyplot as plt
import geopandas as gpd
from shapely.geometry import Point
from rasterio.transform import rowcol
from rasterio.mask import mask
from flask import Flask, request, jsonify, send_from_directory, send_file
import pyproj
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import letter

os.environ['PROJ_LIB'] = pyproj.datadir.get_data_dir()

app = Flask(
    __name__,
    static_folder="frontend",
    static_url_path=""
)

RASTER_PATH = r"D:\FloodMapApp\flood_risk_kolhapur.tif"
TALUKA_PATH = r"D:\FloodMapApp\Kolhapur_taluka\KolhapurTalukas.shp"
VILLAGE_PATH = r"D:\FloodMapApp\dashboard project (1)\kolhapur village maps.shp"

taluka_gdf = gpd.read_file(TALUKA_PATH).to_crs(epsg=4326)
village_gdf = gpd.read_file(VILLAGE_PATH).to_crs(epsg=4326)

# ================= PAGES =================
@app.route('/')
def home():
    return send_from_directory('frontend', 'index.html')

@app.route('/analysis')
def analysis():
    return send_from_directory('frontend', 'analysis.html')

@app.route('/coord')
def coord():
    return send_from_directory('frontend', 'coord.html')

@app.route('/rainfall')
def rainfall():
    return send_from_directory('frontend', 'rainfall.html')

@app.route('/flood_events')
def flood_events():
    return send_from_directory('frontend', 'flood_events.html')

@app.route('/guidelines_page')
def guidelines():
    return send_from_directory('frontend', 'guidelines.html')

@app.route('/flood_dashboard')
def flood_dashboard():
    return send_from_directory('frontend', 'flood_dashboard.html')

@app.route('/training')
def training():
    return send_from_directory('frontend', 'training.html')

@app.route('/flood_monitor')
def flood_monitor():
    return send_from_directory('frontend', 'flood_monitor.html')

# ================= ANALYZE =================
@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.json
    lat = float(data['lat'])
    lon = float(data['lon'])

    with rasterio.open(RASTER_PATH) as src:
        row, col = rowcol(src.transform, lon, lat)

        if row < 0 or col < 0 or row >= src.height or col >= src.width:
            return jsonify({"error": "Point outside raster"})

        value = src.read(1)[row, col]
        full_data = src.read(1)
        full_data = full_data[~np.isnan(full_data)]

        # ✅ PIXEL AREA IN HECTARES
        pixel_area = abs(src.res[0] * src.res[1]) / 10000

    if value < 0.3:
        risk = "Low"
    elif value < 0.6:
        risk = "Medium"
    else:
        risk = "High"

    low = np.sum(full_data < 0.3)
    medium = np.sum((full_data >= 0.3) & (full_data < 0.6))
    high = np.sum(full_data >= 0.6)
    total = len(full_data)

    # ✅ AREA CALCULATION (ha)
    low_ha = low * pixel_area
    medium_ha = medium * pixel_area
    high_ha = high * pixel_area

    point = Point(lon, lat)

    taluka = "Not Found"
    village = "Not Found"

    t = taluka_gdf[taluka_gdf.contains(point)]
    if not t.empty:
        taluka = t.iloc[0]["NAME_3"]

    v = village_gdf[village_gdf.contains(point)]
    if not v.empty:
        village = v.iloc[0]["NAME"]

    return jsonify({
        "risk": risk,
        "value": float(value),
        "taluka": taluka,
        "village": village,

        # OLD % (unchanged)
        "low": float(low/total*100),
        "medium": float(medium/total*100),
        "high": float(high/total*100),

        # ✅ NEW AREA
        "low_ha": float(low_ha),
        "medium_ha": float(medium_ha),
        "high_ha": float(high_ha),
        "total_ha": float(low_ha + medium_ha + high_ha)
    })
# ================= TALUKA STATS =================
@app.route('/taluka_stats')
def taluka_stats():
    results = []

    with rasterio.open(RASTER_PATH) as src:

        pixel_area = abs(src.res[0] * src.res[1]) / 10000

        for _, row in taluka_gdf.iterrows():
            try:
                out_image, _ = mask(src, [row.geometry], crop=True)
                data = out_image[0]
                data = data[~np.isnan(data)]

                if len(data) == 0:
                    continue

                low = np.sum(data < 0.3)
                medium = np.sum((data >= 0.3) & (data < 0.6))
                high = np.sum(data >= 0.6)

                # ✅ AREA IN HECTARES
                low_ha = low * pixel_area
                medium_ha = medium * pixel_area
                high_ha = high * pixel_area

                results.append({
                    "taluka": row["NAME_3"],
                    "low": float(low_ha),
                    "medium": float(medium_ha),
                    "high": float(high_ha)
                })
            except:
                continue

    return jsonify(results)

# ================= RASTER =================
@app.route('/raster')
def raster():
    with rasterio.open(RASTER_PATH) as src:
        data = src.read(1)
        bounds = src.bounds

    data = np.nan_to_num(data)
    norm = (data - np.min(data)) / (np.max(data) - np.min(data) + 1e-9)

    plt.imshow(norm, cmap='jet')
    plt.axis('off')
    plt.savefig("temp.png", dpi=300, bbox_inches='tight', pad_inches=0)
    plt.close()

    return jsonify({
        "image": "/raster_image",
        "bounds": [[bounds.bottom, bounds.left],[bounds.top, bounds.right]]
    })

@app.route('/raster_image')
def raster_image():
    return send_file("temp.png", mimetype='image/png')

# ================= GEOJSON =================
@app.route('/taluka')
def taluka():
    return taluka_gdf.to_json()

@app.route('/village')
def village():
    return village_gdf.to_json()

if __name__ == "__main__":
    app.run(debug=True)

@app.route('/report', methods=['POST'])
def report():
    data = request.json

    risk = data.get("risk")
    taluka = data.get("taluka")
    village = data.get("village")

    # 🔥 RISK-BASED MESSAGE
    if risk == "High":
        warning = "⚠️ HIGH FLOOD RISK AREA"
        guidelines = [
            "Move to higher ground immediately",
            "Avoid river banks",
            "Follow evacuation orders",
            "Keep emergency kit ready"
        ]
    elif risk == "Medium":
        warning = "⚠️ MODERATE FLOOD RISK"
        guidelines = [
            "Stay alert for warnings",
            "Prepare emergency kit",
            "Avoid low-lying areas"
        ]
    else:
        warning = "✅ LOW FLOOD RISK"
        guidelines = [
            "No immediate danger",
            "Stay informed about weather updates"
        ]

    # 📄 CREATE PDF
    file_path = "flood_report.pdf"

    doc = SimpleDocTemplate(file_path, pagesize=letter)
    styles = getSampleStyleSheet()

    content = []

    content.append(Paragraph("Flood Risk Report", styles['Title']))
    content.append(Spacer(1, 12))

    content.append(Paragraph(f"Village: {village}", styles['Normal']))
    content.append(Paragraph(f"Taluka: {taluka}", styles['Normal']))
    content.append(Paragraph(f"Risk Level: {risk}", styles['Normal']))
    content.append(Spacer(1, 12))

    content.append(Paragraph(warning, styles['Heading2']))
    content.append(Spacer(1, 12))

    content.append(Paragraph("Guidelines:", styles['Heading3']))

    for g in guidelines:
        content.append(Paragraph(f"• {g}", styles['Normal']))

    doc.build(content)

    return send_file(file_path, as_attachment=True)

@app.route('/total_area')
def total_area():
    try:
        with rasterio.open(RASTER_PATH) as src:
            data = src.read(1)
            data = data[~np.isnan(data)]

            pixel_area = abs(src.res[0] * src.res[1]) / 10000

            low = np.sum(data < 0.3) * pixel_area
            medium = np.sum((data >= 0.3) & (data < 0.6)) * pixel_area
            high = np.sum(data >= 0.6) * pixel_area

        return jsonify({
            "low": float(low),
            "medium": float(medium),
            "high": float(high),
            "total": float(low + medium + high)
        })

    except Exception as e:
        print("ERROR IN TOTAL AREA:", e)
        return jsonify({"error": str(e)})


# ✅ KEEP THIS ALWAYS LAST
if __name__ == "__main__":
    app.run(debug=True)