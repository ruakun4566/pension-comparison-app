import csv, json, sys, datetime

JSONL = 'data/ibk_24th.jsonl'
CSV = 'data/ibk.csv'
TODAY = '2026-12-13'
FIELDS = ['company','product','gender','joinAgeMan','joinAgeIns','startAge','termYears','premiumWon','guarantee','status','reason','refundMin','refundStd','annualMin','annualStd','monthlyStd','queriedAt']

rows = list(csv.DictReader(open(CSV, encoding='utf-8-sig')))
have = {(r['joinAgeMan'], r['startAge'], r['termYears'], r['premiumWon']) for r in rows}
added = 0
skipped = []
for line in open(JSONL, encoding='utf-8'):
    line = line.strip()
    if not line:
        continue
    j = json.loads(line)
    key = (str(j['joinMan']), str(j['start']), str(j['term']), str(j['premium']))
    if key in have:
        skipped.append(key)
        continue
    rows.append({
        'company': 'ibk',
        'product': '무배당 IBK 하이브리드 연금저축보험_2601(GA)',
        'gender': '남',
        'joinAgeMan': key[0],
        'joinAgeIns': str(j['joinMan'] + 1),
        'startAge': key[1],
        'termYears': key[2],
        'premiumWon': key[3],
        'guarantee': '100세',
        'status': 'ok',
        'reason': '',
        'refundMin': str(j['refundMin']),
        'refundStd': str(j['refundStd']),
        'annualMin': str(j['annualMin']),
        'annualStd': str(j['annualStd']),
        'monthlyStd': str(round(j['annualStd'] / 12)),
        'queriedAt': TODAY,
    })
    have.add(key)
    added += 1

with open(CSV, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    w.writeheader()
    w.writerows(rows)

# duplicate check
keys = [(r['joinAgeMan'], r['startAge'], r['termYears'], r['premiumWon']) for r in rows]
print('added', added, 'skipped(dup)', len(skipped), 'total', len(rows), 'internal_dups', len(keys) - len(set(keys)))
