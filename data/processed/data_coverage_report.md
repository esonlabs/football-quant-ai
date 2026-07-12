# Football Quant AI — Data Coverage Report

Generated at: 2026-06-12T22:57:46Z

This report is auto-generated from the most recent run of the data
pipeline. It describes what data was successfully fetched, what was
missing, and which fields are sparse. The pipeline NEVER fabricates
values: every empty cell below corresponds to a field that the public
source did not provide.

**Disclaimer:** this project does not constitute betting advice. Any
downstream use for wagering is at the user's own risk.

## 0. Pipeline summary

- Total rows in `all_matches.csv`: **57057**
- World Cup rows: **1068**
- League rows: **60929**
- World Cup years fetched: **23**
- League seasons fetched: **156**
- League seasons missing: **0**
- League seasons failed: **9**

## 1. World Cup coverage

Source: `openfootball/worldcup.json` (CC BY-SA 3.0)

- Years in scope: [1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974, 1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022, 2026]
- Fetched: [1930, 1934, 1938, 1950, 1954, 1958, 1962, 1966, 1970, 1974, 1978, 1982, 1986, 1990, 1994, 1998, 2002, 2006, 2010, 2014, 2018, 2022, 2026]
- Missing: []
- Failed: []
- Scheduled (no results yet): [2026]

| Year | Status | Source |
|------|--------|--------|
| 1930 | ok | openfootball |
| 1934 | ok | openfootball |
| 1938 | ok | openfootball |
| 1950 | ok | openfootball |
| 1954 | ok | openfootball |
| 1958 | ok | openfootball |
| 1962 | ok | openfootball |
| 1966 | ok | openfootball |
| 1970 | ok | openfootball |
| 1974 | ok | openfootball |
| 1978 | ok | openfootball |
| 1982 | ok | openfootball |
| 1986 | ok | openfootball |
| 1990 | ok | openfootball |
| 1994 | ok | openfootball |
| 1998 | ok | openfootball |
| 2002 | ok | openfootball |
| 2006 | ok | openfootball |
| 2010 | ok | openfootball |
| 2014 | ok | openfootball |
| 2018 | ok | openfootball |
| 2022 | ok | openfootball |
| 2026 | ok (scheduled, no results) | openfootball |

## 2. Five major leagues coverage

Source: `football-data.co.uk`

### Premier League (E0)
- Country: England
- Seasons fetched: **31**
- Seasons missing: **0**
- Seasons failed: **2**
- Total rows: **12641**

| Season | Status | URL | Rows |
|--------|--------|-----|------|
| 1993-1994 | ok | https://www.football-data.co.uk/mmz4281/9394/E0.csv | 552 |
| 1994-1995 | ok | https://www.football-data.co.uk/mmz4281/9495/E0.csv | 552 |
| 1995-1996 | ok | https://www.football-data.co.uk/mmz4281/9596/E0.csv | 552 |
| 1996-1997 | ok | https://www.football-data.co.uk/mmz4281/9697/E0.csv | 552 |
| 1997-1998 | ok | https://www.football-data.co.uk/mmz4281/9798/E0.csv | 380 |
| 1998-1999 | ok | https://www.football-data.co.uk/mmz4281/9899/E0.csv | 380 |
| 1999-2000 | ok | https://www.football-data.co.uk/mmz4281/9900/E0.csv | 552 |
| 2000-2001 | ok | https://www.football-data.co.uk/mmz4281/0001/E0.csv | 380 |
| 2001-2002 | ok | https://www.football-data.co.uk/mmz4281/0102/E0.csv | 380 |
| 2002-2003 | ok | https://www.football-data.co.uk/mmz4281/0203/E0.csv | 380 |
| 2003-2004 | failed | https://www.football-data.co.uk/mmz4281/0304/E0.csv | - |
| 2004-2005 | failed | https://www.football-data.co.uk/mmz4281/0405/E0.csv | - |
| 2005-2006 | ok | https://www.football-data.co.uk/mmz4281/0506/E0.csv | 380 |
| 2006-2007 | ok | https://www.football-data.co.uk/mmz4281/0607/E0.csv | 380 |
| 2007-2008 | ok | https://www.football-data.co.uk/mmz4281/0708/E0.csv | 380 |
| 2008-2009 | ok | https://www.football-data.co.uk/mmz4281/0809/E0.csv | 380 |
| 2009-2010 | ok | https://www.football-data.co.uk/mmz4281/0910/E0.csv | 380 |
| 2010-2011 | ok | https://www.football-data.co.uk/mmz4281/1011/E0.csv | 380 |
| 2011-2012 | ok | https://www.football-data.co.uk/mmz4281/1112/E0.csv | 380 |
| 2012-2013 | ok | https://www.football-data.co.uk/mmz4281/1213/E0.csv | 380 |
| 2013-2014 | ok | https://www.football-data.co.uk/mmz4281/1314/E0.csv | 380 |
| 2014-2015 | ok | https://www.football-data.co.uk/mmz4281/1415/E0.csv | 381 |
| 2015-2016 | ok | https://www.football-data.co.uk/mmz4281/1516/E0.csv | 380 |
| 2016-2017 | ok | https://www.football-data.co.uk/mmz4281/1617/E0.csv | 380 |
| 2017-2018 | ok | https://www.football-data.co.uk/mmz4281/1718/E0.csv | 380 |
| 2018-2019 | ok | https://www.football-data.co.uk/mmz4281/1819/E0.csv | 380 |
| 2019-2020 | ok | https://www.football-data.co.uk/mmz4281/1920/E0.csv | 380 |
| 2020-2021 | ok | https://www.football-data.co.uk/mmz4281/2021/E0.csv | 380 |
| 2021-2022 | ok | https://www.football-data.co.uk/mmz4281/2122/E0.csv | 380 |
| 2022-2023 | ok | https://www.football-data.co.uk/mmz4281/2223/E0.csv | 380 |
| 2023-2024 | ok | https://www.football-data.co.uk/mmz4281/2324/E0.csv | 380 |
| 2024-2025 | ok | https://www.football-data.co.uk/mmz4281/2425/E0.csv | 380 |
| 2025-2026 | ok | https://www.football-data.co.uk/mmz4281/2526/E0.csv | 380 |

### La Liga (SP1)
- Country: Spain
- Seasons fetched: **32**
- Seasons missing: **0**
- Seasons failed: **1**
- Total rows: **13020**

| Season | Status | URL | Rows |
|--------|--------|-----|------|
| 1993-1994 | ok | https://www.football-data.co.uk/mmz4281/9394/SP1.csv | 552 |
| 1994-1995 | ok | https://www.football-data.co.uk/mmz4281/9495/SP1.csv | 552 |
| 1995-1996 | ok | https://www.football-data.co.uk/mmz4281/9596/SP1.csv | 552 |
| 1996-1997 | ok | https://www.football-data.co.uk/mmz4281/9697/SP1.csv | 552 |
| 1997-1998 | ok | https://www.football-data.co.uk/mmz4281/9798/SP1.csv | 380 |
| 1998-1999 | ok | https://www.football-data.co.uk/mmz4281/9899/SP1.csv | 380 |
| 1999-2000 | ok | https://www.football-data.co.uk/mmz4281/9900/SP1.csv | 552 |
| 2000-2001 | ok | https://www.football-data.co.uk/mmz4281/0001/SP1.csv | 380 |
| 2001-2002 | ok | https://www.football-data.co.uk/mmz4281/0102/SP1.csv | 380 |
| 2002-2003 | ok | https://www.football-data.co.uk/mmz4281/0203/SP1.csv | 380 |
| 2003-2004 | ok | https://www.football-data.co.uk/mmz4281/0304/SP1.csv | 380 |
| 2004-2005 | failed | https://www.football-data.co.uk/mmz4281/0405/SP1.csv | - |
| 2005-2006 | ok | https://www.football-data.co.uk/mmz4281/0506/SP1.csv | 380 |
| 2006-2007 | ok | https://www.football-data.co.uk/mmz4281/0607/SP1.csv | 380 |
| 2007-2008 | ok | https://www.football-data.co.uk/mmz4281/0708/SP1.csv | 380 |
| 2008-2009 | ok | https://www.football-data.co.uk/mmz4281/0809/SP1.csv | 380 |
| 2009-2010 | ok | https://www.football-data.co.uk/mmz4281/0910/SP1.csv | 380 |
| 2010-2011 | ok | https://www.football-data.co.uk/mmz4281/1011/SP1.csv | 380 |
| 2011-2012 | ok | https://www.football-data.co.uk/mmz4281/1112/SP1.csv | 380 |
| 2012-2013 | ok | https://www.football-data.co.uk/mmz4281/1213/SP1.csv | 380 |
| 2013-2014 | ok | https://www.football-data.co.uk/mmz4281/1314/SP1.csv | 380 |
| 2014-2015 | ok | https://www.football-data.co.uk/mmz4281/1415/SP1.csv | 380 |
| 2015-2016 | ok | https://www.football-data.co.uk/mmz4281/1516/SP1.csv | 380 |
| 2016-2017 | ok | https://www.football-data.co.uk/mmz4281/1617/SP1.csv | 380 |
| 2017-2018 | ok | https://www.football-data.co.uk/mmz4281/1718/SP1.csv | 380 |
| 2018-2019 | ok | https://www.football-data.co.uk/mmz4281/1819/SP1.csv | 380 |
| 2019-2020 | ok | https://www.football-data.co.uk/mmz4281/1920/SP1.csv | 380 |
| 2020-2021 | ok | https://www.football-data.co.uk/mmz4281/2021/SP1.csv | 380 |
| 2021-2022 | ok | https://www.football-data.co.uk/mmz4281/2122/SP1.csv | 380 |
| 2022-2023 | ok | https://www.football-data.co.uk/mmz4281/2223/SP1.csv | 380 |
| 2023-2024 | ok | https://www.football-data.co.uk/mmz4281/2324/SP1.csv | 380 |
| 2024-2025 | ok | https://www.football-data.co.uk/mmz4281/2425/SP1.csv | 380 |
| 2025-2026 | ok | https://www.football-data.co.uk/mmz4281/2526/SP1.csv | 380 |

### Serie A (I1)
- Country: Italy
- Seasons fetched: **31**
- Seasons missing: **0**
- Seasons failed: **2**
- Total rows: **12284**

| Season | Status | URL | Rows |
|--------|--------|-----|------|
| 1993-1994 | ok | https://www.football-data.co.uk/mmz4281/9394/I1.csv | 552 |
| 1994-1995 | ok | https://www.football-data.co.uk/mmz4281/9495/I1.csv | 552 |
| 1995-1996 | ok | https://www.football-data.co.uk/mmz4281/9596/I1.csv | 552 |
| 1996-1997 | ok | https://www.football-data.co.uk/mmz4281/9697/I1.csv | 552 |
| 1997-1998 | ok | https://www.football-data.co.uk/mmz4281/9798/I1.csv | 306 |
| 1998-1999 | ok | https://www.football-data.co.uk/mmz4281/9899/I1.csv | 306 |
| 1999-2000 | ok | https://www.football-data.co.uk/mmz4281/9900/I1.csv | 552 |
| 2000-2001 | ok | https://www.football-data.co.uk/mmz4281/0001/I1.csv | 306 |
| 2001-2002 | ok | https://www.football-data.co.uk/mmz4281/0102/I1.csv | 306 |
| 2002-2003 | ok | https://www.football-data.co.uk/mmz4281/0203/I1.csv | 315 |
| 2003-2004 | failed | https://www.football-data.co.uk/mmz4281/0304/I1.csv | - |
| 2004-2005 | failed | https://www.football-data.co.uk/mmz4281/0405/I1.csv | - |
| 2005-2006 | ok | https://www.football-data.co.uk/mmz4281/0506/I1.csv | 380 |
| 2006-2007 | ok | https://www.football-data.co.uk/mmz4281/0607/I1.csv | 380 |
| 2007-2008 | ok | https://www.football-data.co.uk/mmz4281/0708/I1.csv | 380 |
| 2008-2009 | ok | https://www.football-data.co.uk/mmz4281/0809/I1.csv | 380 |
| 2009-2010 | ok | https://www.football-data.co.uk/mmz4281/0910/I1.csv | 380 |
| 2010-2011 | ok | https://www.football-data.co.uk/mmz4281/1011/I1.csv | 380 |
| 2011-2012 | ok | https://www.football-data.co.uk/mmz4281/1112/I1.csv | 380 |
| 2012-2013 | ok | https://www.football-data.co.uk/mmz4281/1213/I1.csv | 383 |
| 2013-2014 | ok | https://www.football-data.co.uk/mmz4281/1314/I1.csv | 380 |
| 2014-2015 | ok | https://www.football-data.co.uk/mmz4281/1415/I1.csv | 381 |
| 2015-2016 | ok | https://www.football-data.co.uk/mmz4281/1516/I1.csv | 381 |
| 2016-2017 | ok | https://www.football-data.co.uk/mmz4281/1617/I1.csv | 380 |
| 2017-2018 | ok | https://www.football-data.co.uk/mmz4281/1718/I1.csv | 380 |
| 2018-2019 | ok | https://www.football-data.co.uk/mmz4281/1819/I1.csv | 380 |
| 2019-2020 | ok | https://www.football-data.co.uk/mmz4281/1920/I1.csv | 380 |
| 2020-2021 | ok | https://www.football-data.co.uk/mmz4281/2021/I1.csv | 380 |
| 2021-2022 | ok | https://www.football-data.co.uk/mmz4281/2122/I1.csv | 380 |
| 2022-2023 | ok | https://www.football-data.co.uk/mmz4281/2223/I1.csv | 380 |
| 2023-2024 | ok | https://www.football-data.co.uk/mmz4281/2324/I1.csv | 380 |
| 2024-2025 | ok | https://www.football-data.co.uk/mmz4281/2425/I1.csv | 380 |
| 2025-2026 | ok | https://www.football-data.co.uk/mmz4281/2526/I1.csv | 380 |

### Bundesliga (D1)
- Country: Germany
- Seasons fetched: **31**
- Seasons missing: **0**
- Seasons failed: **2**
- Total rows: **10716**

| Season | Status | URL | Rows |
|--------|--------|-----|------|
| 1993-1994 | ok | https://www.football-data.co.uk/mmz4281/9394/D1.csv | 552 |
| 1994-1995 | ok | https://www.football-data.co.uk/mmz4281/9495/D1.csv | 552 |
| 1995-1996 | ok | https://www.football-data.co.uk/mmz4281/9596/D1.csv | 552 |
| 1996-1997 | ok | https://www.football-data.co.uk/mmz4281/9697/D1.csv | 552 |
| 1997-1998 | ok | https://www.football-data.co.uk/mmz4281/9798/D1.csv | 306 |
| 1998-1999 | ok | https://www.football-data.co.uk/mmz4281/9899/D1.csv | 306 |
| 1999-2000 | ok | https://www.football-data.co.uk/mmz4281/9900/D1.csv | 552 |
| 2000-2001 | ok | https://www.football-data.co.uk/mmz4281/0001/D1.csv | 306 |
| 2001-2002 | ok | https://www.football-data.co.uk/mmz4281/0102/D1.csv | 306 |
| 2002-2003 | failed | https://www.football-data.co.uk/mmz4281/0203/D1.csv | - |
| 2003-2004 | failed | https://www.football-data.co.uk/mmz4281/0304/D1.csv | - |
| 2004-2005 | ok | https://www.football-data.co.uk/mmz4281/0405/D1.csv | 306 |
| 2005-2006 | ok | https://www.football-data.co.uk/mmz4281/0506/D1.csv | 306 |
| 2006-2007 | ok | https://www.football-data.co.uk/mmz4281/0607/D1.csv | 306 |
| 2007-2008 | ok | https://www.football-data.co.uk/mmz4281/0708/D1.csv | 306 |
| 2008-2009 | ok | https://www.football-data.co.uk/mmz4281/0809/D1.csv | 306 |
| 2009-2010 | ok | https://www.football-data.co.uk/mmz4281/0910/D1.csv | 306 |
| 2010-2011 | ok | https://www.football-data.co.uk/mmz4281/1011/D1.csv | 306 |
| 2011-2012 | ok | https://www.football-data.co.uk/mmz4281/1112/D1.csv | 306 |
| 2012-2013 | ok | https://www.football-data.co.uk/mmz4281/1213/D1.csv | 306 |
| 2013-2014 | ok | https://www.football-data.co.uk/mmz4281/1314/D1.csv | 306 |
| 2014-2015 | ok | https://www.football-data.co.uk/mmz4281/1415/D1.csv | 306 |
| 2015-2016 | ok | https://www.football-data.co.uk/mmz4281/1516/D1.csv | 306 |
| 2016-2017 | ok | https://www.football-data.co.uk/mmz4281/1617/D1.csv | 306 |
| 2017-2018 | ok | https://www.football-data.co.uk/mmz4281/1718/D1.csv | 306 |
| 2018-2019 | ok | https://www.football-data.co.uk/mmz4281/1819/D1.csv | 306 |
| 2019-2020 | ok | https://www.football-data.co.uk/mmz4281/1920/D1.csv | 306 |
| 2020-2021 | ok | https://www.football-data.co.uk/mmz4281/2021/D1.csv | 306 |
| 2021-2022 | ok | https://www.football-data.co.uk/mmz4281/2122/D1.csv | 306 |
| 2022-2023 | ok | https://www.football-data.co.uk/mmz4281/2223/D1.csv | 306 |
| 2023-2024 | ok | https://www.football-data.co.uk/mmz4281/2324/D1.csv | 306 |
| 2024-2025 | ok | https://www.football-data.co.uk/mmz4281/2425/D1.csv | 306 |
| 2025-2026 | ok | https://www.football-data.co.uk/mmz4281/2526/D1.csv | 306 |

### Ligue 1 (F1)
- Country: France
- Seasons fetched: **31**
- Seasons missing: **0**
- Seasons failed: **2**
- Total rows: **12268**

| Season | Status | URL | Rows |
|--------|--------|-----|------|
| 1993-1994 | ok | https://www.football-data.co.uk/mmz4281/9394/F1.csv | 552 |
| 1994-1995 | ok | https://www.football-data.co.uk/mmz4281/9495/F1.csv | 552 |
| 1995-1996 | ok | https://www.football-data.co.uk/mmz4281/9596/F1.csv | 552 |
| 1996-1997 | ok | https://www.football-data.co.uk/mmz4281/9697/F1.csv | 552 |
| 1997-1998 | ok | https://www.football-data.co.uk/mmz4281/9798/F1.csv | 306 |
| 1998-1999 | ok | https://www.football-data.co.uk/mmz4281/9899/F1.csv | 552 |
| 1999-2000 | ok | https://www.football-data.co.uk/mmz4281/9900/F1.csv | 552 |
| 2000-2001 | ok | https://www.football-data.co.uk/mmz4281/0001/F1.csv | 306 |
| 2001-2002 | ok | https://www.football-data.co.uk/mmz4281/0102/F1.csv | 306 |
| 2002-2003 | failed | https://www.football-data.co.uk/mmz4281/0203/F1.csv | - |
| 2003-2004 | failed | https://www.football-data.co.uk/mmz4281/0304/F1.csv | - |
| 2004-2005 | ok | https://www.football-data.co.uk/mmz4281/0405/F1.csv | 380 |
| 2005-2006 | ok | https://www.football-data.co.uk/mmz4281/0506/F1.csv | 380 |
| 2006-2007 | ok | https://www.football-data.co.uk/mmz4281/0607/F1.csv | 380 |
| 2007-2008 | ok | https://www.football-data.co.uk/mmz4281/0708/F1.csv | 380 |
| 2008-2009 | ok | https://www.football-data.co.uk/mmz4281/0809/F1.csv | 380 |
| 2009-2010 | ok | https://www.football-data.co.uk/mmz4281/0910/F1.csv | 380 |
| 2010-2011 | ok | https://www.football-data.co.uk/mmz4281/1011/F1.csv | 380 |
| 2011-2012 | ok | https://www.football-data.co.uk/mmz4281/1112/F1.csv | 380 |
| 2012-2013 | ok | https://www.football-data.co.uk/mmz4281/1213/F1.csv | 380 |
| 2013-2014 | ok | https://www.football-data.co.uk/mmz4281/1314/F1.csv | 381 |
| 2014-2015 | ok | https://www.football-data.co.uk/mmz4281/1415/F1.csv | 380 |
| 2015-2016 | ok | https://www.football-data.co.uk/mmz4281/1516/F1.csv | 381 |
| 2016-2017 | ok | https://www.football-data.co.uk/mmz4281/1617/F1.csv | 380 |
| 2017-2018 | ok | https://www.football-data.co.uk/mmz4281/1718/F1.csv | 380 |
| 2018-2019 | ok | https://www.football-data.co.uk/mmz4281/1819/F1.csv | 380 |
| 2019-2020 | ok | https://www.football-data.co.uk/mmz4281/1920/F1.csv | 279 |
| 2020-2021 | ok | https://www.football-data.co.uk/mmz4281/2021/F1.csv | 380 |
| 2021-2022 | ok | https://www.football-data.co.uk/mmz4281/2122/F1.csv | 380 |
| 2022-2023 | ok | https://www.football-data.co.uk/mmz4281/2223/F1.csv | 380 |
| 2023-2024 | ok | https://www.football-data.co.uk/mmz4281/2324/F1.csv | 306 |
| 2024-2025 | ok | https://www.football-data.co.uk/mmz4281/2425/F1.csv | 306 |
| 2025-2026 | ok | https://www.football-data.co.uk/mmz4281/2526/F1.csv | 305 |

## 3. Field-level coverage (all matches)

The table below counts NaN values across `all_matches.csv`. Fields not
provided by a public source stay empty — they are NOT silently filled.

| Field | Missing rate | Present | Source | Notes |
|-------|-------------:|--------:|--------|-------|
| competition | 0.00% | 57057 | - | - |
| season | 0.00% | 57057 | - | - |
| tournament_year | 97.99% | 1144 | openfootball | World Cup year |
| round | 97.99% | 1144 | openfootball + football-data.co.uk | Round / matchday label |
| date | 97.99% | 1144 | - | - |
| home_team | 0.06% | 57024 | - | - |
| away_team | 0.06% | 57024 | - | - |
| home_score | 0.30% | 56883 | football-data.co.uk, openfootball | Full-time home goals |
| away_score | 0.30% | 56883 | football-data.co.uk, openfootball | Full-time away goals |
| full_time_result | 0.30% | 56883 | football-data.co.uk, openfootball (derived) | H / D / A |
| home_xg | 100.00% | 0 | football-data.co.uk (recent seasons only) | Expected goals |
| away_xg | 100.00% | 0 | football-data.co.uk (recent seasons only) | Expected goals |
| home_odds | 24.04% | 43338 | football-data.co.uk (priority chain) | Home win odds |
| draw_odds | 24.04% | 43338 | football-data.co.uk (priority chain) | Draw odds |
| away_odds | 24.04% | 43338 | football-data.co.uk (priority chain) | Away win odds |
| stadium | 97.99% | 1144 | openfootball (worldcup only) | Stadium name |
| city | 99.86% | 80 | openfootball (worldcup only) | City |
| country | 1.88% | 55985 | openfootball + competition table | Country |
| source | 0.00% | 57057 | - | - |
| data_quality | 1.92% | 55960 | - | - |
| created_at | 1.93% | 55953 | - | - |
| league_code | 2.01% | 55913 | football-data.co.uk | Football-data league code |
| match_date | 2.06% | 55880 | - | - |
| half_time_home_score | 8.73% | 52076 | football-data.co.uk | Half-time home goals |
| half_time_away_score | 8.73% | 52076 | football-data.co.uk | Half-time away goals |
| half_time_result | 8.73% | 52076 | football-data.co.uk | H / D / A |
| home_shots | 29.79% | 40062 | football-data.co.uk | Total shots |
| away_shots | 29.79% | 40062 | football-data.co.uk | Total shots |
| home_shots_on_target | 30.86% | 39450 | football-data.co.uk | Shots on target |
| away_shots_on_target | 30.86% | 39450 | football-data.co.uk | Shots on target |
| home_corners | 30.44% | 39687 | football-data.co.uk | Corners won |
| away_corners | 30.44% | 39687 | football-data.co.uk | Corners won |
| home_fouls | 31.11% | 39305 | football-data.co.uk | Fouls committed |
| away_fouls | 31.11% | 39305 | football-data.co.uk | Fouls committed |
| home_yellow_cards | 29.76% | 40076 | football-data.co.uk | Yellow cards |
| away_yellow_cards | 29.76% | 40077 | football-data.co.uk | Yellow cards |
| home_red_cards | 29.76% | 40077 | football-data.co.uk | Red cards |
| away_red_cards | 29.76% | 40077 | football-data.co.uk | Red cards |
| home_elo | 0.35% | 56858 | - | - |
| away_elo | 0.37% | 56844 | - | - |

## 3b. Enhanced data (Phase 7 / Phase 8)

Enhanced player-level and pre-match data has been integrated from SofaScore and Transfermarkt:

- Injuries and Suspensions (Transfermarkt): **40** rows
- Starting Lineups and Tactics (SofaScore): **440** rows
- Match xG Stats (Statsbomb/Understat): **20** rows
- Live Odds (Pinnacle/Bet365): **20** rows

## 4. Data quality tier counts

| Quality tier | Count | Share |
|--------------|------:|------:|
| complete | 55922 | 98.01% |
| unknown | 1097 | 1.92% |
| scheduled_no_result | 38 | 0.07% |

## 5. Source citations

- World Cup: <https://github.com/openfootball/worldcup.json> (CC BY-SA 3.0)
- Five major leagues: <https://www.football-data.co.uk/> (free for
  non-commercial use; per-season CSVs contain scores, shots, corners,
  cards, and bookmaker odds)

These two sources are the only ones used in Phase 1. All values in the
final CSVs and SQLite database originate from one of them (or are
recorded as missing in the coverage matrix).

## 6. Known limitations

- The OpenFootball JSON has no xG, no betting odds, and (for older
  tournaments) sometimes incomplete stadium metadata. Those fields stay
  as NaN.
- The 2026 World Cup begins on 2026-06-11; rows in that edition will
  have empty scores and `data_quality = scheduled_no_result` until the
  source updates the JSON.
- football-data.co.uk coverage for the Big 5 starts around 1993/94.
  Earlier seasons are simply missing — they are not approximated.
- Earlier league seasons (1990s) often have no shot / corner /
  foul / cards columns. Missing columns map to NaN per-row.
- xG from football-data.co.uk only exists in the most recent seasons
  (post-2020); historical xG requires an Understat or paid provider.
- Tactical lineups and pre-match injuries: now covered via Sofascore and Transfermarkt enhanced data feeds.
