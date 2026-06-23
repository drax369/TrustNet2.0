import os
import json
import random
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

random.seed(42)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "test_docs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ─── Realistic name/company pools for variation ──────────────────────────

FIRST_NAMES = ["Rajesh", "Priya", "Amit", "Sunita", "Vikram", "Anjali",
               "Suresh", "Kavita", "Deepak", "Meena", "Arjun", "Pooja",
               "Sanjay", "Neha", "Ravi", "Divya", "Manoj", "Shreya"]
LAST_NAMES  = ["Kumar", "Sharma", "Patel", "Singh", "Reddy", "Gupta",
               "Iyer", "Nair", "Joshi", "Mehta", "Verma", "Rao"]
REAL_COMPANIES = ["Infosys Limited", "TCS Ltd", "Wipro Technologies",
                   "HCL Tech", "Tech Mahindra", "Cognizant India",
                   "Capgemini India", "Accenture Solutions"]
FAKE_COMPANIES = ["QuickCash Solutions", "FastGrow Enterprises",
                   "MaxProfit Ventures", "GlobalTrust Corp",
                   "RapidFund Pvt Ltd", "EasyMoney Industries"]


def rand_name():
    return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"


# ─── Realistic Benford-compliant amount generator ─────────────────────────

def benford_amount(min_v=1000, max_v=99999):
    """Generate an amount that naturally follows Benford's Law
    by sampling log-uniformly."""
    log_min, log_max = np.log10(min_v), np.log10(max_v)
    val = 10 ** random.uniform(log_min, log_max)
    return round(val)


import numpy as np


def round_number_amount(min_v=10000, max_v=100000):
    """Generate suspiciously round numbers — classic fraud pattern."""
    base = random.choice([5000, 10000, 25000, 50000])
    return random.randint(1, 10) * base


# ─── CLEAN DOCUMENT GENERATORS (varied, Benford-compliant) ────────────────

def generate_clean_salary_slip(index: int) -> str:
    path = os.path.join(OUTPUT_DIR, f"clean_salary_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name    = rand_name()
    company = random.choice(REAL_COMPANIES)

    salary = benford_amount(8000, 95000)
    hra    = round(salary * random.uniform(0.35, 0.45))
    da     = round(salary * random.uniform(0.10, 0.18))
    gross  = salary + hra + da
    pf     = round(gross * random.uniform(0.10, 0.14))
    tds    = round(gross * random.uniform(0.0, 0.08))
    net    = gross - pf - tds

    month = random.choice(["January", "February", "March", "April",
                            "May", "June", "July", "August"])

    c.setFont("Helvetica-Bold", 16)
    c.drawString(1*inch, h-1*inch, f"SALARY SLIP — {company}")
    c.setFont("Helvetica", 11)
    lines = [
        f"Employee Name: {name}",
        f"Employee ID:   EMP{1000+index}",
        f"Month:         {month} 2026",
        "",
        "EARNINGS",
        f"Basic Salary:  Rs. {salary:,}",
        f"HRA:           Rs. {hra:,}",
        f"DA:            Rs. {da:,}",
        f"Gross:         Rs. {gross:,}",
        "",
        "DEDUCTIONS",
        f"Provident Fund: Rs. {pf:,}",
        f"TDS:            Rs. {tds:,}",
        f"Net Pay:        Rs. {net:,}",
    ]
    y = h - 1.8*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.25*inch
    c.save()
    return path


def generate_clean_bank_statement(index: int) -> str:
    path = os.path.join(OUTPUT_DIR, f"clean_bank_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name = rand_name()

    c.setFont("Helvetica-Bold", 14)
    c.drawString(1*inch, h-1*inch, "CANARA BANK — ACCOUNT STATEMENT")
    c.setFont("Helvetica", 10)

    balance = benford_amount(5000, 80000)
    n_tx = random.randint(8, 15)
    lines = [f"Account Holder: {name}", ""]
    day = 1
    for i in range(n_tx):
        amt    = benford_amount(200, 15000)
        is_credit = random.random() > 0.6
        desc   = random.choice(["UPI Transfer", "ATM Withdrawal",
                                 "Bill Payment", "Salary Credit",
                                 "Grocery Store", "Interest Credit"])
        if is_credit:
            balance += amt
            lines.append(f"{day:02d}/05/2026  {desc:<16} +{amt:,}   {balance:,}")
        else:
            balance = max(500, balance - amt)
            lines.append(f"{day:02d}/05/2026  {desc:<16} -{amt:,}   {balance:,}")
        day += random.randint(1, 4)

    y = h - 1.5*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.22*inch
    c.save()
    return path


# ─── FRAUD DOCUMENT GENERATORS (diverse fraud signal types) ───────────────

def generate_fraud_round_numbers(index: int) -> str:
    """Fraud type 1: round-number salary (Benford violation)."""
    path = os.path.join(OUTPUT_DIR, f"fraud_round_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name    = rand_name()
    company = random.choice(FAKE_COMPANIES)

    salary = round_number_amount(40000, 100000)
    hra    = round_number_amount(10000, 30000)
    da     = round_number_amount(5000, 20000)
    gross  = salary + hra + da
    pf     = round_number_amount(5000, 15000)
    net    = gross - pf

    c.setFont("Helvetica-Bold", 16)
    c.drawString(1*inch, h-1*inch, f"SALARY SLIP — {company}")
    c.setFont("Helvetica", 11)
    lines = [
        f"Employee Name: {name}",
        f"Employee ID:   FAKE{index}",
        f"Month: January 2019",
        "",
        f"Basic Salary:  Rs. {salary:,}",
        f"HRA:           Rs. {hra:,}",
        f"DA:            Rs. {da:,}",
        f"Gross:         Rs. {gross:,}",
        f"Provident Fund: Rs. {pf:,}",
        f"Net Pay:        Rs. {net:,}",
    ]
    y = h - 1.8*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.25*inch
    c.save()
    return path


def generate_fraud_future_tense(index: int) -> str:
    """Fraud type 2: semantic anomaly — future tense in historical doc."""
    path = os.path.join(OUTPUT_DIR, f"fraud_tense_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name    = rand_name()
    company = random.choice(FAKE_COMPANIES)
    salary  = benford_amount(20000, 70000)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(1*inch, h-1*inch, f"SALARY SLIP — {company}")
    c.setFont("Helvetica", 11)
    lines = [
        f"Employee Name: {name}",
        f"Month: March 2020",
        "",
        f"Net Pay: Rs. {salary:,}",
        "",
        "This salary will be increased next month.",
        "Employee shall receive bonus in upcoming quarter.",
        "Future appraisal is expected to raise this amount.",
    ]
    y = h - 1.8*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.25*inch
    c.save()
    return path


def generate_fraud_impossible_dates(index: int) -> str:
    """Fraud type 3: calendar-impossible transaction dates."""
    path = os.path.join(OUTPUT_DIR, f"fraud_dates_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name = rand_name()

    c.setFont("Helvetica-Bold", 14)
    c.drawString(1*inch, h-1*inch, "BANK STATEMENT")
    c.setFont("Helvetica", 10)
    lines = [f"Account Holder: {name}", "Statement Period: Feb 2026", ""]
    bad_days = random.sample(range(29, 40), k=random.randint(4, 8))
    balance  = benford_amount(20000, 60000)
    for d in bad_days:
        amt = benford_amount(500, 8000)
        balance += amt
        lines.append(f"{d}-02-2026  Transaction  +{amt:,}   {balance:,}")
    y = h - 1.5*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.22*inch
    c.save()
    return path


def generate_fraud_metadata_anomaly(index: int) -> str:
    """Fraud type 4: pure metadata red flags, normal-looking numbers."""
    path = os.path.join(OUTPUT_DIR, f"fraud_meta_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name = rand_name()
    salary = benford_amount(15000, 60000)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(1*inch, h-1*inch, "SALARY SLIP — Old Reliable Corp")
    c.setFont("Helvetica", 11)
    lines = [
        f"Employee Name: {name}",
        f"Month: January 2015",   # very old claimed date
        "",
        f"Net Pay: Rs. {salary:,}",
    ]
    y = h - 1.8*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.25*inch
    # No author set, recent creation — metadata will flag this automatically
    c.save()
    return path


def generate_fraud_employer_mismatch(index: int) -> str:
    """Fraud type 5: amounts look fine, but uses suspicious shell company name."""
    path = os.path.join(OUTPUT_DIR, f"fraud_employer_{index:03d}.pdf")
    c    = canvas.Canvas(path, pagesize=letter)
    w, h = letter
    name    = rand_name()
    company = random.choice(FAKE_COMPANIES)
    salary  = benford_amount(25000, 60000)

    c.setFont("Helvetica-Bold", 16)
    c.drawString(1*inch, h-1*inch, f"SALARY SLIP — {company}")
    c.setFont("Helvetica", 11)
    lines = [
        f"Employee Name: {name}",
        f"Employer: {company}",
        f"Month: April 2026",
        "",
        f"Net Pay: Rs. {salary:,}",
        "",
        "Bonus: Rs. 50000",
        "Special Allowance: Rs. 30000",
    ]
    y = h - 1.8*inch
    for l in lines:
        c.drawString(1*inch, y, l)
        y -= 0.25*inch
    c.save()
    return path


# ─── Dataset builder ──────────────────────────────────────────────────────

def build_test_dataset(n_clean: int = 100, n_fraud: int = 100) -> list:
    dataset = []

    print(f"[TrustNet] Generating {n_clean} clean documents...")
    for i in range(n_clean // 2):
        dataset.append({"path": generate_clean_salary_slip(i),
                         "label": 0, "doc_type": "salary_slip"})
    for i in range(n_clean // 2):
        dataset.append({"path": generate_clean_bank_statement(i),
                         "label": 0, "doc_type": "bank_statement"})

    print(f"[TrustNet] Generating {n_fraud} fraud documents (5 distinct patterns)...")
    per_pattern = n_fraud // 5
    generators = [
        generate_fraud_round_numbers,
        generate_fraud_future_tense,
        generate_fraud_impossible_dates,
        generate_fraud_metadata_anomaly,
        generate_fraud_employer_mismatch,
    ]
    for gen in generators:
        for i in range(per_pattern):
            dataset.append({"path": gen(i), "label": 1,
                             "doc_type": f"fraud_{gen.__name__.split('_')[-1]}"})

    random.shuffle(dataset)

    manifest_path = os.path.join(OUTPUT_DIR, "manifest.json")
    with open(manifest_path, "w") as f:
        json.dump(dataset, f, indent=2)

    print(f"[TrustNet] Dataset built: {len(dataset)} documents → {manifest_path}")
    return dataset


if __name__ == "__main__":
    build_test_dataset()