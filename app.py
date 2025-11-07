import os
from io import TextIOWrapper
from flask import Flask, jsonify, request, render_template
from pymongo import MongoClient
from dotenv import load_dotenv
import pandas as pd

# Muat variabel dari .env
load_dotenv()

# Ambil konfigurasi dari environment (tidak hardcode)
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
DB_NAME = os.getenv("DB_NAME", "ecg_db")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "ecg_data")
FLASK_HOST = os.getenv("FLASK_HOST", "0.0.0.0")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))

# Inisialisasi Flask
app = Flask(__name__)

# Koneksi MongoDB menggunakan env vars
client = MongoClient(MONGO_URI)
db = client[DB_NAME]
collection = db[COLLECTION_NAME]

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/ecg", methods=["GET"])
def get_ecg():
    """
    Ambil data ECG.
    - Jika query ?patient_id=XXX diberikan, ambil dokumen pasien tsb.
    - Jika tidak, ambil satu dokumen pertama yang tersedia.
    """
    patient_id = request.args.get("patient_id")
    record = collection.find_one({"patient_id": patient_id}) if patient_id else collection.find_one()

    if not record:
        return jsonify({"status": "error", "message": "Data not found"}), 404

    ecg_data = record.get("ecg_data", [])
    return jsonify({"status": "success", "data": ecg_data})

@app.route("/patients", methods=["GET"])
def list_patients():
    """
    Mengembalikan daftar unik patient_id yang tersimpan.
    Opsional: ?limit=100 untuk batasi jumlah, default tanpa batas (semua).
    """
    try:
        limit = int(request.args.get("limit")) if request.args.get("limit") else None
    except ValueError:
        return jsonify({"status": "error", "message": "limit must be an integer"}), 400

    cursor = collection.find({}, {"patient_id": 1, "_id": 0})
    ids = []
    for doc in cursor:
        pid = doc.get("patient_id")
        if pid and pid not in ids:
            ids.append(pid)
            if limit and len(ids) >= limit:
                break
    return jsonify({"status": "success", "patients": ids, "count": len(ids)})

@app.route("/ecg", methods=["POST"])
def post_ecg():
    """
    Terima data ECG baru lewat:
    1) JSON:
       Content-Type: application/json
       {
         "patient_id": "P002",
         "ecg_data": [0.1, 0.2, 0.3, ...],
         "timestamp": "optional-iso8601",
         "source_file": "optional"
       }

    2) Multipart/form-data (unggah CSV):
       - Key: patient_id (text)
       - Key: file (file CSV)
       - Opsional: upsert=true/false (default true)

       CSV dibaca kolom pertamanya sebagai sinyal ECG.
    """
    upsert = request.args.get("upsert", "true").lower() != "false"

    # Jika JSON
    if request.is_json:
        payload = request.get_json(silent=True) or {}
        patient_id = payload.get("patient_id")
        ecg_data = payload.get("ecg_data")
        timestamp = payload.get("timestamp")
        source_file = payload.get("source_file")

        if not patient_id or not isinstance(ecg_data, list) or len(ecg_data) == 0:
            return jsonify({
                "status": "error",
                "message": "JSON must include non-empty patient_id and ecg_data (list)."
            }), 400

        doc = {
            "patient_id": patient_id,
            "ecg_data": ecg_data,
        }
        if timestamp:
            doc["timestamp"] = timestamp
        if source_file:
            doc["source_file"] = source_file

        if upsert:
            collection.replace_one({"patient_id": patient_id}, doc, upsert=True)
            return jsonify({"status": "success", "message": "ECG upserted (JSON)", "patient_id": patient_id})
        else:
            collection.insert_one(doc)
            return jsonify({"status": "success", "message": "ECG inserted (JSON)", "patient_id": patient_id})

    # Jika Form-Data (CSV upload)
    patient_id = request.form.get("patient_id")
    file = request.files.get("file")

    if not patient_id or file is None:
        return jsonify({
            "status": "error",
            "message": "For CSV upload, provide form-data fields: patient_id (text) and file (csv)."
        }), 400

    try:
        # Baca CSV: gunakan kolom pertama sebagai sinyal ECG
        # Pandas bisa langsung baca file stream dari Werkzeug.
        df = pd.read_csv(file)
        if df.shape[1] == 0:
            return jsonify({"status": "error", "message": "CSV has no columns"}), 400
        ecg_series = pd.to_numeric(df.iloc[:, 0], errors="coerce").fillna(0.0)
        ecg_data = ecg_series.astype(float).tolist()
    except Exception as e:
        return jsonify({"status": "error", "message": f"Failed to parse CSV: {e}"}), 400

    doc = {
        "patient_id": patient_id,
        "ecg_data": ecg_data,
        "source_file": getattr(file, "filename", None)
    }

    if upsert:
        collection.replace_one({"patient_id": patient_id}, doc, upsert=True)
        return jsonify({"status": "success", "message": "ECG upserted (CSV)", "patient_id": patient_id})
    else:
        collection.insert_one(doc)
        return jsonify({"status": "success", "message": "ECG inserted (CSV)", "patient_id": patient_id})

if __name__ == "__main__":
    app.run(host=FLASK_HOST, port=FLASK_PORT)
