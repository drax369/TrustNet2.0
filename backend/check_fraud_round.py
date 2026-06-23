from app.layers.benfords import analyze_document_benfords
from app.layers.cnn_forgery import analyze_document_cnn
from app.layers.metadata_forensics import analyze_document_metadata
from app.layers.ela import analyze_document_ela

path = "app/evaluation/test_docs/fraud_round_000.pdf"

benfords = analyze_document_benfords(path)
print("=== BENFORDS ===")
print("skipped:", benfords.get("skipped"))
print("score:", benfords.get("benfords_score"))
print("numbers_analyzed:", benfords.get("numbers_analyzed"))
print("findings:", benfords.get("findings"))
print()

cnn = analyze_document_cnn(path)
print("=== CNN ===")
print("skipped:", cnn.get("skipped"))
print("score:", cnn.get("cnn_score"))
print()

metadata = analyze_document_metadata(path)
print("=== METADATA ===")
print("score:", metadata.get("metadata_score"))
print("findings:", metadata.get("findings"))