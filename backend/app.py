from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os, cv2
from ultralytics import YOLO
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import openai

app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = "static/uploads"
RESULT_FOLDER = "static/results"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(RESULT_FOLDER, exist_ok=True)

model = YOLO("runs/detect/train/weights/best.pt")  # Update path accordingly
openai.api_key = "YOUR_OPENAI_KEY"  # Replace with your OpenAI key

@app.route("/")
def home():
    return "🦴 Fracture Detection + Analysis Backend Running!"

@app.route("/predict", methods=["POST"])
def predict_fracture():
    image_file = request.files.get("image")
    if not image_file:
        return jsonify({"error": "No image uploaded"}), 400

    try:
        filename = image_file.filename
        image_path = os.path.join(UPLOAD_FOLDER, filename)
        image_file.save(image_path)

        # Run inference
        results = model.predict(image_path, conf=0.4, save=False)
        boxes = results[0].boxes
        result_img = results[0].plot()
        result_img_path = os.path.join(RESULT_FOLDER, "prediction.jpg")
        cv2.imwrite(result_img_path, result_img)

        # Prepare summary text
        summary = f"Detected {len(boxes)} region(s).\n"
        for i, box in enumerate(boxes, 1):
            cls = results[0].names[int(box.cls)]
            conf = round(float(box.conf) * 100, 2)
            summary += f"{i}. {cls} with {conf}% confidence.\n"

        # Call OpenAI for analysis
        prompt = f"""
        Patient X-ray result:\n{summary}
        Please generate a short diagnostic impression, potential clinical interpretation, and recommended follow-up steps.
        """
        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}]
        )
        analysis = response["choices"][0]["message"]["content"]

        # Generate PDF report
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pdf_path = os.path.join(RESULT_FOLDER, "fracture_report.pdf")
        pdf = canvas.Canvas(pdf_path, pagesize=A4)
        width, height = A4
        y = height - 50

        pdf.setFont("Helvetica-Bold", 14)
        pdf.drawString(40, y, "🦴 Fracture Detection Analysis Report")
        y -= 30
        pdf.setFont("Helvetica", 12)
        pdf.drawString(40, y, f"📅 Date: {timestamp}")
        y -= 20
        pdf.drawString(40, y, f"📎 Filename: {filename}")
        y -= 20
        pdf.drawString(40, y, f"🔢 Detections: {len(boxes)}")
        y -= 30
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(40, y, "📋 AI Interpretation:")
        y -= 20
        pdf.setFont("Helvetica", 11)
        for line in analysis.split('\n'):
            pdf.drawString(40, y, line.strip())
            y -= 15
            if y < 50:
                pdf.showPage()
                y = height - 40
        pdf.save()

        # Return URLs relative to Flask root for React to fetch
        return jsonify({
            "report_url": "/report",
            "image_url": "/result",
            "summary": analysis
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/report")
def download_report():
    return send_file(os.path.join(RESULT_FOLDER, "fracture_report.pdf"), as_attachment=True)

@app.route("/result")
def download_image():
    return send_file(os.path.join(RESULT_FOLDER, "prediction.jpg"), mimetype="image/jpeg")

if __name__ == "__main__":
    app.run(debug=True)
