with open('app/routers/analysis_router.py') as f:
    lines = f.readlines()
for i in range(1083, 1150):
    print(f'{i+1}: {lines[i]}', end='')