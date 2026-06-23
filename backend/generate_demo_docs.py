from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
import os

os.makedirs('demo_docs', exist_ok=True)
w, h = letter

# Salary slip showing Rs 80000
c = canvas.Canvas('demo_docs/fraud_salary_80k.pdf', pagesize=letter)
c.setFont('Helvetica-Bold', 14)
c.drawString(50, h-60, 'SALARY SLIP - TechSoft Pvt Ltd')
c.setFont('Helvetica', 11)
lines = [
    'Employee: Rajan Kumar',
    'Month: April 2026',
    '',
    'Basic Salary:  Rs. 50,000',
    'HRA:           Rs. 20,000',
    'DA:            Rs. 10,000',
    'Gross Salary:  Rs. 80,000',
    'PF Deduction:  Rs. 10,000',
    'Net Pay:       Rs. 70,000',
    '',
    'Employer: TechSoft Pvt Ltd',
    'PAN: ABCDE1234F',
    'Aadhaar: 1234 5678 9012',
]
y = h - 120
for l in lines:
    c.drawString(50, y, l)
    y -= 22
c.save()
print('Created fraud_salary_80k.pdf')

# Bank statement showing only Rs 22000 credits
c = canvas.Canvas('demo_docs/fraud_bank_22k.pdf', pagesize=letter)
c.setFont('Helvetica-Bold', 14)
c.drawString(50, h-60, 'CANARA BANK - ACCOUNT STATEMENT')
c.setFont('Helvetica', 11)
lines2 = [
    'Account Holder: Rajan Kumar',
    'Account Number: XXXX-XXXX-4521',
    'Statement Period: April 2026',
    '',
    'Date          Description        Debit    Credit   Balance',
    '01-04-2026    Opening Balance    -        -        15000',
    '05-04-2026    UPI Transfer In    -        22000    37000',
    '10-04-2026    ATM Withdrawal     5000     -        32000',
    '15-04-2026    Bill Payment       3000     -        29000',
    '20-04-2026    UPI Transfer In    -        22000    51000',
    '25-04-2026    Rent Payment       15000    -        36000',
    '',
    'Employer: TechSoft Pvt Ltd',
    'PAN: ABCDE1234F',
    'Aadhaar: 1234 5678 9012',
    '',
    'Max Monthly Credit: Rs. 22,000',
    'Average Monthly Credit: Rs. 22,000',
]
y = h - 120
for l in lines2:
    c.drawString(50, y, l)
    y -= 18
c.save()
print('Created fraud_bank_22k.pdf')
print()
print('Demo docs ready in demo_docs/ folder')