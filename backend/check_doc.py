from app.utils.cross_doc_validator import extract_text, extract_aadhaar, extract_pan

text = extract_text('demo_docs/fraud_salary_80k.pdf')
print("=== FULL TEXT ===")
print(text)
print()
print("=== EXTRACTED AADHAAR ===")
print(extract_aadhaar(text))