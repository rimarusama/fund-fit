# Fund Fit

A one-page site for investors in India. Answer 8 questions about your age, income, time horizon and how you handle losses. It shows your risk profile, a suggested equity–debt–gold mix, and which **types** of mutual funds fit that mix, with the reason for each. Then you can browse real funds of each type and choose for yourself.

**Live:** https://rimarusama.github.io/fund-fit/

> **Not investment advice.** Fund Fit is an educational tool. It isn't registered with SEBI as an investment adviser or research analyst, and it never tells anyone to buy a particular fund or stock. The fund list is shown A–Z, and users choose how to sort it.

## The questions

| # | Question | Used for |
| --- | --- | --- |
| 1 | Age | how much loss you can afford (capacity) |
| 2 | When you'll need the money | caps the risk level |
| 3 | How steady your income is | capacity |
| 4 | People who depend on your income | capacity |
| 5 | Emergency fund (6 months of expenses) | capacity, and a warning if missing |
| 6 | What you've invested in before | comfort with risk (tolerance) |
| 7 | What you'd do after a 20% drop | tolerance |
| 8 | Income tax regime | whether to mention ELSS |

## How the fit is worked out

Each answer scores 0–4. **Capacity** is the average of questions 1, 3, 4 and 5. **Tolerance** is the average of 6 and 7. The level is the **lower** of the two (rounded, 1–5), so someone who can afford risk but panics in a fall still gets a careful mix, and the other way round. The time horizon then caps it.

| Level | Equity | Debt | Gold | Equity split |
| --- | --- | --- | --- | --- |
| 1 Conservative | 10% | 80% | 10% | all Nifty 50 index |
| 2 Cautious | 30% | 60% | 10% | all Nifty 50 index |
| 3 Balanced | 50% | 40% | 10% | 60% index, 40% flexi cap |
| 4 Growth | 70% | 20% | 10% | 50% index, 35% flexi cap, 15% mid cap |
| 5 Aggressive | 85% | 10% | 5% | 40% index, 35% flexi cap, 25% mid cap |

| Need the money in | Cap |
| --- | --- |
| under 1 year | no equity or gold: 100% liquid fund |
| 1–3 years | level 1 |
| 3–5 years | level 3 |
| 5+ years | no cap |

- Debt goes to **liquid funds** under 3 years and **short duration funds** from 3 years.
- **ELSS** shows as an optional swap only for people on the old tax regime with room left in the ₹1.5 lakh limit (section 123 of the Income-tax Act 2025, formerly 80C), and only for 3+ year horizons because of its lock-in.
- **Direct stocks** are mentioned only at levels 4–5 with 3+ years of stock and fund experience. Fund Fit never names a stock.
- Percentages are rounded so they always add up to 100.

## Fund data

`data/funds.json` is rebuilt every night at 01:00 IST by `.github/workflows/update-funds.yml`, which runs `scripts/update_funds.py`:

1. Downloads AMFI's daily NAV file (`NAVAll.txt`) for fund categories, AMC names and the latest NAV.
2. Keeps **direct plan, growth option** funds in 7 types: Nifty 50 / Sensex index funds, flexi cap, mid cap, ELSS, liquid, short duration, and gold funds of funds.
3. Gets each fund's NAV history from [mfapi.in](https://www.mfapi.in/) and works out 1-year return and 3- and 5-year returns a year (CAGR). "Since" is the year the direct plan started.
4. If AMFI's format changes and a type comes back empty, or most histories fail, the job stops and the site keeps showing the previous day's data.

To refresh it by hand: **Actions → Update fund data → Run workflow**.

Not included yet: expense ratio and AUM (neither source has them).

## Run it locally

```sh
python3 -m http.server   # then open http://localhost:8000
python3 scripts/update_funds.py   # refresh the fund data (needs internet)
```

## Tests

```sh
node test-profile.js                 # profile logic, including all 46,080 answer combinations
python3 scripts/test_update_funds.py # AMFI parsing and return maths
```

Both also run in the nightly workflow before the data is updated.
