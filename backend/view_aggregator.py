with open('app/utils/risk_aggregator.py') as f:
    lines = f.readlines()
for i in range(20, 55):
    print(f'{i+1}: {lines[i]}', end='')
print("---")
for i in range(285, 320):
    print(f'{i+1}: {lines[i]}', end='')