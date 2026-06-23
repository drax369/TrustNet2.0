from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

c = canvas.Canvas('demo_docs/rajesh_clean_salary.pdf', pagesize=letter)
w, h = letter

c.setFont('Helvetica-Bold', 16)
c.drawString(50, h-60, 'SALARY SLIP - TechSoft Pvt Ltd')
c.setFont('Helvetica', 11)
lines = [
    'Employee: Rajesh Kumar',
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
    'Aadhaar: 4587 9234 1123',
]
y = h - 120
for l in lines:
    c.drawString(50, y, l)
    y -= 22
c.save()
print('Created demo_docs/rajesh_clean_salary.pdf')