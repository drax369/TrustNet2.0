with open('app/routers/analysis_router.py') as f:
    lines = f.readlines()
for i in range(1180, 1410):
    if i < len(lines):
        print(f'{i+1}: {lines[i]}', end='')