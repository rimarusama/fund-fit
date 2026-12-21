#!/usr/bin/env python3
"""Build data/funds.json: direct-plan growth funds in Fund Fit's fund types, with 1, 3 and 5-year returns.

Categories and latest NAVs come from AMFI's daily NAV file; NAV history comes from mfapi.in.
Run by .github/workflows/update-funds.yml every night. Standard library only.
"""
import bisect, json, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

AMFI = 'https://www.amfiindia.com/spages/NAVAll.txt'
MFAPI = 'https://api.mfapi.in/mf/{}'
OUT = Path(__file__).resolve().parent.parent / 'data' / 'funds.json'

# AMFI category (inside "Open Ended Schemes(...)") -> Fund Fit key. AMFI is moving funds to new
# category names during 2026 and lists both for now; the old ones can go once they're empty.
CATS = {
    'Other Scheme - Index Funds': 'n50', 'Index Funds - Equity Funds': 'n50',
    'Equity Scheme - Flexi Cap Fund': 'flexi', 'Equity Schemes - Flexi Cap Fund': 'flexi',
    'Equity Scheme - Mid Cap Fund': 'mid', 'Equity Schemes - Mid Cap Fund': 'mid',
    'Equity Scheme - ELSS': 'elss', 'Equity Schemes - ELSS- Tax Saver Fund': 'elss',
    'Debt Scheme - Liquid Fund': 'liquid', 'Income/Debt Oriented Schemes - Liquid Fund': 'liquid',
    'Debt Scheme - Short Duration Fund': 'short', 'Income/Debt Oriented Schemes - Short Term Fund': 'short',
    'Other Scheme - FoF Domestic': 'gold', 'Fund of Funds Scheme (Domestic) - Fund of Funds Scheme (Domestic)': 'gold',
}
HEADER = re.compile(r'^Open Ended Schemes\s*\((.+)\)\s*$')
OTHER_HEADER = re.compile(r'^(Close Ended|Interval Fund)\w*.*\(.+\)\s*$', re.I)
GROWTH = re.compile(r'growth|cumulative', re.I)
NOT_GROWTH = re.compile(r'idcw|dividend|bonus|payout|reinvest|segregated portfolio\s*-?\s*\d|unclaimed|retail|institutional', re.I)
# "nifty index fund" catches SBI's Nifty 50 fund, whose name has no "50"
N50 = re.compile(r'\b(nifty\s?50|sensex|nifty index fund)\b', re.I)
N50_NOT = re.compile(r'\b(next|equal|value|momentum|quality|alpha|low vol\w*|shariah|arbitrage|dividend|bank|sdl|g-sec|gilt|bond|elss|top \d+)\b', re.I)
DIRECT_SUFFIX = re.compile(r'[\s\-–(]*\bdirect\b.*$', re.I)


def keep(key, name):
    if not ('direct' in name.lower() and GROWTH.search(name)) or NOT_GROWTH.search(name):
        return False
    if key == 'n50':
        return bool(N50.search(name)) and not N50_NOT.search(name)
    if key == 'gold':
        return 'gold' in name.lower() and 'silver' not in name.lower()
    return True


def parse_navall(text):
    """AMFI NAVAll.txt -> list of {c, n, h, k, nav, d} for the funds we show."""
    funds, key, house, seen = [], None, '', set()
    cols = ['scheme code', '', '', 'scheme name', 'net asset value', 'date']  # pre-Dec-2026 layout
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('Scheme Code'):
            # AMFI added separate Plan and Option columns in 2026; read positions from the header row
            cols = [c.strip().lower() for c in line.split(';')]
            continue
        if not line:
            continue
        if ';' not in line:
            m = HEADER.match(line)
            if m:
                key = CATS.get(' '.join(m.group(1).split()))
            elif OTHER_HEADER.match(line):
                key = None
            else:
                house = line  # AMC name line, e.g. "HDFC Mutual Fund"
            continue
        p = dict(zip(cols, (x.strip() for x in line.split(';'))))
        name = p.get('scheme name', '')
        if key is None or not keep(key, ' '.join([name, p.get('plan', ''), p.get('option', '')])):
            continue
        try:
            nav, d = float(p['net asset value']), datetime.strptime(p['date'], '%d-%b-%Y').date()
        except (KeyError, ValueError):
            continue  # NAV "N.A." or a bad date
        if nav <= 0 or int(p['scheme code']) in seen:
            continue  # some funds sit under both an old and a new category name
        seen.add(int(p['scheme code']))
        name = DIRECT_SUFFIX.sub('', name).strip() or name
        funds.append({'c': int(p['scheme code']), 'n': name, 'h': house.replace(' Mutual Fund', ''), 'k': key, 'nav': nav, 'd': d})
    # wound-up funds stay in the file with their last NAV; drop any not priced in the last 30 days
    newest = max((f['d'] for f in funds), default=None)
    return [f for f in funds if (newest - f['d']).days <= 30]


def years_back(d, y):
    try:
        return d.replace(year=d.year - y)
    except ValueError:  # 29 Feb
        return d.replace(year=d.year - y, day=28)


def returns(hist):
    """mfapi 'data' (newest first, dd-mm-yyyy) -> {r1, r3, r5 (% a year, 1 dp, or None), since (year)}."""
    pts = []
    for row in hist:
        try:
            v = float(row['nav'])
            if v > 0:
                pts.append((datetime.strptime(row['date'], '%d-%m-%Y').date(), v))
        except (KeyError, ValueError):
            pass
    if not pts:
        return {'r1': None, 'r3': None, 'r5': None, 'since': None}
    pts.sort()
    out = {'since': pts[0][0].year}
    # a face-value change (e.g. a 1:10 unit split) is a one-day jump, not a return; measure only after the last one
    for i in range(len(pts) - 1, 0, -1):
        if not 0.5 < pts[i][1] / pts[i - 1][1] < 2:
            pts = pts[i:]
            break
    dates = [p[0] for p in pts]
    last_d, last_v = pts[-1]
    for y in (1, 3, 5):
        target = years_back(last_d, y)
        i = bisect.bisect_right(dates, target) - 1
        # need a NAV within 10 days before the target date, or the fund is too young / the gap too big
        if i < 0 or target - dates[i] > timedelta(days=10):
            out[f'r{y}'] = None
        else:
            out[f'r{y}'] = round(((last_v / pts[i][1]) ** (1 / y) - 1) * 100, 1)
    return out


def dedupe(funds):
    """Some AMCs list extra growth variants under the same name; keep the oldest (the main plan)."""
    out, seen = [], set()
    for f in sorted(funds, key=lambda f: (f['k'], f['n'], f['since'] or 9999, -f['nav'])):
        if (f['k'], f['n']) not in seen:
            seen.add((f['k'], f['n']))
            out.append(f)
    return out


def get(url, tries=3):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'fund-fit (github.com/rimarusama/fund-fit)'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception:
            if t == tries - 1:
                raise


def history(code):
    try:
        return returns(json.loads(get(MFAPI.format(code))).get('data', []))
    except Exception as e:
        print(f'  no history for {code}: {e}', file=sys.stderr)
        return {'r1': None, 'r3': None, 'r5': None, 'since': None}


def main():
    text = get(AMFI)
    funds = parse_navall(text)
    counts = {k: sum(f['k'] == k for f in funds) for k in CATS.values()}
    print('funds per type:', counts)
    # a format change at AMFI would empty a type; keep yesterday's file rather than publish a broken one
    if min(counts.values()) == 0:
        heads = sorted({l.strip() for l in text.splitlines() if 'Schemes' in l and ';' not in l})
        print('got', len(text), 'chars; starts:', repr(text[:300]), '\nnon-row lines:', *heads, sep='\n')
        sys.exit(f'stopping: a fund type has no funds {counts}')
    with ThreadPoolExecutor(8) as ex:
        for f, r in zip(funds, ex.map(history, [f['c'] for f in funds])):
            f.update(r)
    with_r1 = sum(f['r1'] is not None for f in funds)
    print(f'{len(funds)} funds, {with_r1} with a 1-year return')
    if with_r1 < len(funds) / 2:
        sys.exit('stopping: most NAV histories failed')
    updated = max(f['d'] for f in funds)
    funds = dedupe(funds)
    for f in funds:
        del f['d']
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({'updated': updated.isoformat(), 'funds': funds}, ensure_ascii=False, separators=(',', ':')))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
