import pandas as pd
from pymongo import MongoClient
import argparse
from datetime import datetime

# Argument parser untuk input dari command line
parser = argparse.ArgumentParser(description="Masukkan data ECG dari CSV ke MongoDB")
parser.add_argument("--file", required=True, help="Path file CSV ECG")
parser.add_argument("--patient_id", required=True, help="ID pasien")
parser.add_argument("--mongo_uri", default="mongodb://localhost:27017/", help="URI MongoDB (default: localhost)")
parser.add_argument("--db_name", default="ecg_db", help="Nama database MongoDB (default: ecg_db)")
parser.add_argument("--collection", default="ecg_data", help="Nama collection MongoDB (default: ecg_data)")
args = parser.parse_args()

# Baca file CSV
df = pd.read_csv(args.file)

# Ambil kolom pertama sebagai sinyal ECG
ecg_data = df.iloc[:, 0].tolist()

# Koneksi ke MongoDB
client = MongoClient(args.mongo_uri)
db = client[args.db_name]
collection = db[args.collection]

# Insert data baru
collection.insert_one({
    "patient_id": args.patient_id,
    "timestamp": datetime.now().isoformat(),
    "ecg_data": ecg_data
})

print(f"Data ECG pasien {args.patient_id} berhasil dimasukkan ke MongoDB dari file {args.file}!")
