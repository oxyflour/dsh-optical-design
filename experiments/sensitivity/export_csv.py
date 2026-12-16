import csv, json
from pathlib import Path

out = Path(__file__).resolve().parent
with (out/'sensitivity.csv').open('w',encoding='utf-8-sig',newline='') as stream:
    w=csv.writer(stream)
    w.writerow(['design','grid','item','sign','worst_drop','field','direction',
                '0S','0T','0.3S','0.3T','0.5S','0.5T','0.8S','0.8T'])
    for path in sorted(out.glob('*-*.json')):
        if path.stem.split('-')[-1] not in ('32','64','96'):
            continue
        r=json.loads(path.read_text())
        nominal=[v for row in r['metrics']['mtf'] for v in (row['sagittal'],row['tangential'])]
        w.writerow([r['uid'],r['grid'],'nominal','',0,'','',*nominal])
        for case in r['cases']:
            w.writerow([r['uid'],r['grid'],case['item'],case['sign'],case['drop'],
                        case['field'],case['direction'],*sum(case['mtf'],[])])
