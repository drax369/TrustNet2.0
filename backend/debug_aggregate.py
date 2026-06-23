import traceback 
from app.layers.ela import analyze_document_ela 
from app.layers.benfords import analyze_document_benfords 
from app.layers.metadata_forensics import analyze_document_metadata 
from app.layers.nlp_analysis import analyze_document_nlp 
from app.layers.cnn_forgery import analyze_document_cnn 
from app.utils.risk_aggregator import aggregate_results 
 
path = 'app/evaluation/test_docs/fraud_round_000.pdf' 
layers = { 
    'ela': analyze_document_ela(path), 
    'benfords': analyze_document_benfords(path), 
    'metadata': analyze_document_metadata(path), 
    'nlp': analyze_document_nlp(path), 
    'cnn': analyze_document_cnn(path), 
} 
try: 
    report = aggregate_results('fraud_round_000.pdf', layers) 
    print(report) 
except Exception: 
    traceback.print_exc() 
