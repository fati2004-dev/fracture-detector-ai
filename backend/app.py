from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import requests
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

app = Flask(__name__)
CORS(app)


API_KEY = "8jesDLc6SNXmp0kPmzpG"
MODEL_ID = "fracture-types-o6ich/1"
ROBOFLOW_URL_IMG = f"https://detect.roboflow.com/{MODEL_ID}?api_key={API_KEY}&format=image"
ROBOFLOW_URL_JSON = f"https://detect.roboflow.com/{MODEL_ID}?api_key={API_KEY}"

@app.route("/")
def home():
    return "🦴 AI Fracture Detection Backend is Running!"

@app.route("/predict", methods=["POST"])
def predict_fracture():
    image = request.files.get("image")
    if not image:
        return jsonify({"error": "No image uploaded"}), 400

    
    image_bytes = image.read()

    
    response_img = requests.post(
        ROBOFLOW_URL_IMG,
        files={"file": ("image.jpg", image_bytes, image.mimetype)},
        data={"confidence": 40, "overlap": 30}
    )

    if response_img.status_code != 200:
        return jsonify({"error": "Failed to get annotated image"}), 500

    with open("prediction_result.jpg", "wb") as f:
        f.write(response_img.content)

    
    response_json = requests.post(
        ROBOFLOW_URL_JSON,
        files={"file": ("image.jpg", image_bytes, image.mimetype)},
        data={"confidence": 40, "overlap": 30}
    )

    predictions = response_json.json().get("predictions", [])
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    
    report_path = "fracture_report.pdf"
    pdf = canvas.Canvas(report_path, pagesize=A4)
    width, height = A4
    y = height - 50

    pdf.setFont("Helvetica-Bold", 14)
    pdf.drawString(40, y, "🦴 Bone Fracture Detection Report")
    y -= 30
    pdf.setFont("Helvetica", 12)
    pdf.drawString(40, y, f"🕒 Date: {timestamp}")
    y -= 20
    pdf.drawString(40, y, f"📎 Image Filename: {image.filename}")
    y -= 20
    pdf.drawString(40, y, f"🔢 Total Detections: {len(predictions)}")
    y -= 30
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(40, y, "📋 Detection Details:")
    y -= 20
    pdf.setFont("Helvetica", 11)

    if predictions:
        for i, pred in enumerate(predictions, 1):
            label = pred.get("class", "Unknown").title()
            confidence = round(pred.get("confidence", 0) * 100, 2)
            pdf.drawString(40, y, f"{i}. Status: {label} | Confidence: {confidence}%")
            y -= 18
            if y < 50:
                pdf.showPage()
                y = height - 40
    else:
        pdf.drawString(40, y, "❌ No fractures detected with high confidence.")

    pdf.save()

    return jsonify({
        "report_url": "/report",
        "image_url": "/result"
    })

@app.route("/report")
def download_report():
    return send_file("fracture_report.pdf", as_attachment=True)

@app.route("/result")
def download_image():
    return send_file("prediction_result.jpg", mimetype="image/jpeg")

if __name__ == "__main__":
    app.run(debug=True)
