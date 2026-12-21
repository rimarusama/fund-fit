# Self-check for update_funds.py on a small sample in AMFI's NAVAll.txt format. Run: python3 scripts/test_update_funds.py
from datetime import date, timedelta
from update_funds import dedupe, parse_navall, returns

SAMPLE = """Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Net Asset Value;Date

Open Ended Schemes(Equity Scheme - Flexi Cap Fund)

PPFAS Mutual Fund

122639;INF879O01027;-;Parag Parikh Flexi Cap Fund - Direct Plan - Growth;95.1234;18-Dec-2026
122640;INF879O01035;INF879O01043;Parag Parikh Flexi Cap Fund - Direct Plan - IDCW;30.0000;18-Dec-2026
122641;INF879O01019;-;Parag Parikh Flexi Cap Fund - Regular Plan - Growth;88.0000;18-Dec-2026

Open Ended Schemes(Equity Scheme - Large & Mid Cap Fund)

PPFAS Mutual Fund

999001;X;-;Some Large & Mid Cap Fund - Direct Plan - Growth;50.0;18-Dec-2026

Open Ended Schemes(Other Scheme - Index Funds)

UTI Mutual Fund

120716;INF789F01XA0;-;UTI Nifty 50 Index Fund - Direct Plan - Growth Option;180.5;18-Dec-2026
120717;X;-;UTI Nifty Next 50 Index Fund - Direct Plan - Growth Option;25.5;18-Dec-2026
120718;X;-;UTI Nifty 500 Value 50 Index Fund - Direct Plan - Growth;12.5;18-Dec-2026
120719;X;-;UTI Nifty 50 Equal Weight Index Fund - Direct Plan - Growth;11.5;18-Dec-2026
120720;X;-;UTI BSE Sensex Index Fund - Direct Plan - Growth;15.5;18-Dec-2026

Open Ended Schemes(Other Scheme - FoF Domestic)

SBI Mutual Fund

119788;X;-;SBI Gold Fund - Direct Plan - Growth;40.0;18-Dec-2026
119789;X;-;SBI Silver ETF FoF - Direct Plan - Growth;20.0;18-Dec-2026

Close Ended Schemes(Equity Scheme - ELSS)

SBI Mutual Fund

555;X;-;SBI Long Term Advantage Fund Series I - Direct Plan - Growth;30.0;18-Dec-2026

Open Ended Schemes(Debt Scheme - Liquid Fund)

HDFC Mutual Fund

119091;X;-;HDFC Liquid Fund - Direct Plan - Growth Option;5000.12;18-Dec-2026
119092;X;-;HDFC Liquid Fund - Direct Plan - Growth Option - Unclaimed;10.0;18-Dec-2026
119093;X;-;HDFC Liquid Fund - Direct Plan - Daily IDCW;N.A.;18-Dec-2026
"""

f = parse_navall(SAMPLE)
got = {x['c']: (x['k'], x['n'], x['h']) for x in f}
assert got == {
    122639: ('flexi', 'Parag Parikh Flexi Cap Fund', 'PPFAS'),
    120716: ('n50', 'UTI Nifty 50 Index Fund', 'UTI'),
    120720: ('n50', 'UTI BSE Sensex Index Fund', 'UTI'),
    119788: ('gold', 'SBI Gold Fund', 'SBI'),
    119091: ('liquid', 'HDFC Liquid Fund', 'HDFC'),
}, got
assert f[0]['nav'] == 95.1234 and f[0]['d'] == date(2026, 12, 18)

# AMFI's 2026 layout: Plan and Option in their own columns, Windows line endings
NEW = ("Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date\r\n \r\n"
       "Open Ended Schemes(Equity Scheme - Flexi Cap Fund)\r\n \r\nPPFAS Mutual Fund\r\n \r\n"
       "122639;INF879O01027;-;Parag Parikh Flexi Cap Fund;Direct Plan;Growth Option;95.1234;18-Dec-2026\r\n"
       "122640;X;X;Parag Parikh Flexi Cap Fund;Direct Plan;IDCW Option;30.0;18-Dec-2026\r\n"
       "122641;X;-;Parag Parikh Flexi Cap Fund;Regular Plan;Growth Option;88.0;18-Dec-2026\r\n"
       # AMFI's new category names, a fund listed under both, and a wound-up fund with an old NAV
       "Open Ended Schemes(Equity Schemes - Flexi Cap Fund)\r\nPPFAS Mutual Fund\r\n"
       "122639;X;-;Parag Parikh Flexi Cap Fund;Direct Plan;Growth Option;95.1234;18-Dec-2026\r\n"
       "Open Ended Schemes(Equity Schemes - ELSS- Tax Saver Fund)\r\nDSP Mutual Fund\r\n"
       "119242;X;-;DSP ELSS Tax Saver Fund;Direct Plan;Growth;150.5;18-Dec-2026\r\n"
       "Open Ended Schemes(Income/Debt Oriented Schemes - Short Term Fund)\r\nBaroda BNP Paribas Mutual Fund\r\n"
       "1;X;-;Baroda BNP Paribas Short Term Fund (the scheme has 2 segregated portfolios);Direct Plan;Growth;30.1;18-Dec-2026\r\n"
       "2;X;-;Old Short Term Fund;Direct Plan;Growth;12.0;02-May-2025\r\n"
       "Open Ended Schemes(Index Funds - Equity Funds)\r\nSBI Mutual Fund\r\n"
       "3;X;-;SBI Nifty Index Fund;Direct Plan;Growth;220.0;18-Dec-2026\r\n"
       "4;X;-;360 ONE ELSS Tax Saver Nifty 50 Index Fund;Direct Plan;Growth;15.0;18-Dec-2026\r\n")
f2 = parse_navall(NEW)
assert [(x['c'], x['k'], x['n'], x['h']) for x in f2] == [
    (122639, 'flexi', 'Parag Parikh Flexi Cap Fund', 'PPFAS'),
    (119242, 'elss', 'DSP ELSS Tax Saver Fund', 'DSP'),
    (1, 'short', 'Baroda BNP Paribas Short Term Fund (the scheme has 2 segregated portfolios)', 'Baroda BNP Paribas'),
    (3, 'n50', 'SBI Nifty Index Fund', 'SBI')], f2

# NAV doubles every 3 years from 2019: 1y return ~26%, 3y and 5y ~26% a year
last = date(2026, 12, 18)
hist = []
for i in range(0, 8 * 365, 1):
    d = last - timedelta(days=i)
    if d.weekday() < 5:
        hist.append({'date': d.strftime('%d-%m-%Y'), 'nav': str(100 * 2 ** (-i / 365 / 3))})
r = returns(hist)
assert r['since'] == (last - timedelta(days=8 * 365 - 1)).year
for k in ('r1', 'r3', 'r5'):
    assert abs(r[k] - 26.0) < 0.3, (k, r)

# a 2-year-old fund has no 3y or 5y return
assert returns(hist[: 2 * 260])['r3'] is None and returns(hist[: 2 * 260])['r1'] is not None
assert returns([]) == {'r1': None, 'r3': None, 'r5': None, 'since': None}

# a 1:10 unit split 200 days ago: 1y return can't be measured across it, 'since' keeps the real start
split = [dict(h, nav=str(float(h['nav']) * (0.1 if i < 140 else 1))) for i, h in enumerate(hist)]
r = returns(split)
assert r['r1'] is None and r['since'] == returns(hist)['since'], r

# same-name variants: keep the oldest plan
same = [{'k': 'liquid', 'n': 'X Liquid Fund', 'since': 2019, 'nav': 1000.0, 'c': 2},
        {'k': 'liquid', 'n': 'X Liquid Fund', 'since': 2013, 'nav': 3966.0, 'c': 1},
        {'k': 'liquid', 'n': 'Y Liquid Fund', 'since': None, 'nav': 10.0, 'c': 3}]
assert [f['c'] for f in dedupe(same)] == [1, 3]
print('ok: data script checks passed')
