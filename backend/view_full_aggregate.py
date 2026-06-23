with open('app/utils/risk_aggregator.py') as f: 
    lines = f.readlines() 
for i in range(298, len(lines)): 
    print(f'{i+1}: {lines[i]}', end='') 
