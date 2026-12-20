# Spotrank

A daily game: rank five European bidding zones by their day-ahead baseload price.

- `site/` is the website (published with GitHub Pages).
- `site/data/spotrank_data.json` holds daily baseload prices from January 2021 for 32 SDAC zones
  plus Switzerland (its own day-ahead auction, outside SDAC), from the
  [ENTSO-E Transparency Platform](https://transparency.entsoe.eu/).
- `.github/workflows/update-and-deploy.yml` fetches the newest prices, commits them, and republishes
  the site. `.github/workflows/daily-start.yml` starts it every day at 14:37 UTC. GitHub only runs a
  schedule for the person who last edited its cron line (edits through Claude's app connection don't
  count), so that small file is edited by hand on GitHub only. To start an update by hand: "Run
  workflow" on the Daily start page in the Actions tab, or push a change to `.github/update-now.txt`.
- `scripts/build_spotrank_data.py` is the price builder. It also runs locally:
  `python scripts/build_spotrank_data.py --update --out site/data/spotrank_data.json`

Daily baseload is the time-weighted average of all market time units in the CET delivery day,
which handles both hourly and 15-minute prices. Italy uses its North zone (IT-NORD).

After rebuilding the map (`scripts/build_map.py`), change `MAP_VERSION` in `site/index.html`:
browsers keep the map file cached, and a new version string makes them fetch the new one.

To extend the history (or after adding a zone), change `.github/history-request.txt`: the
**Backfill history** workflow fetches older prices, forecasts and generation in three parallel jobs
and redeploys the site.

## How the game picks puzzles and explains prices

- **Daily puzzle:** the day's own prices (from puzzle #5, 19 Nov 2026; known since the auction the day
  before; puzzles #1–4 used the previous day). Without them it falls back to an archive day. The
  briefing and merit order use the latest full day of actual generation (dated), since a day's own
  is only complete once it's over. The five zones are chosen to tell the day's story: a zone far
  from its usual rank (median of the previous 90 days), a pair of neighbouring zones split by
  congestion, a long-time high or low, or a negative price. The rest are filled at random, with rules
  for minimum price gaps and regional variety.
- **Market briefing:** shown before the first attempt, one card per zone with no prices: wind and
  solar against demand (vs the previous 30 days), demand vs a usual weekday or weekend day, the main
  power source and gas share (ENTSO-E actual generation), net imports or exports, hydro zones, and
  any congested border between neighbouring zones (named without saying which side was dearer).
- **Clues:** each miss unlocks a clue with numbers, weakest first: the price range of the five; then
  a record ("highest price since March 2025"), an unusual European rank, a negative price, or the two
  closest zones; then one zone's actual price.
- **Why these prices:** shown after each round. It uses the price archive (ranks, gaps between
  neighbouring zones, records) and `site/data/spotrank_drivers.json`, which holds daily averages of
  ENTSO-E's day-ahead forecasts of total load, wind and solar per zone. "Normal" means the average of
  the previous 30 days; demand is compared with the same day type (weekday or weekend). Each
  explanation that was used as a clue is marked with its clue number.
- **Map:** after the round, every zone is coloured by its price, with the five puzzle zones outlined.
  A Map | Ranking switch shows the sorted bar chart instead. Zone borders come from entsoe-py (MIT)
  and surrounding countries from Natural Earth (public domain); `scripts/build_map.py` rebuilds
  `site/data/zones-map.json`.
- **All zones** (after a round): choose what to show, **Day**, **Month** or **Year**, and how,
  **Map** or **Ranking**. Day opens on the puzzle's day (today) and has a dropdown back 10 days, never
  ahead (tomorrow's prices are tomorrow's puzzle); the merit order follows the day picked. Month and
  Year open on the current period so far (up to the puzzle's
  delivery day) and have a dropdown back to Jan 2021 / 2021 for full past months and years. The
  ranking always follows the choice. Hovering a zone shows the two previous months or years. An
  asterisk marks an average that rests on fewer than 90% of the period's days. The day, month or year
  picked resets on a new puzzle day; Day/Month/Year and Map/Ranking are remembered. The
  table view lists what's on screen.
- **Map-only zones** (All zones map and ranking, and Market data; never in the puzzle or the
  Forecast challenge): Italy's other zones (IT-CNOR, IT-CSUD, IT-SUD, IT-CALA, IT-SICI, IT-SARD),
  Ireland (IE: the SEM, Ireland and Northern Ireland, from ENTSO-E), the Western Balkans with a
  day-ahead market, all from ENTSO-E (Serbia RS: SEEPEX; Montenegro ME: BELEN, from Apr 2023; North
  Macedonia MK: MEMO, from May 2023; Albania AL and Kosovo XK: ALPEX, coupled, from Apr 2023 and Feb
  2024; Bosnia has no day-ahead market and stays grey) and Great Britain (GB). GB left
  the ENTSO-E platform in June 2021, so `scripts/build_gb_prices.py` takes the N2EX GB day-ahead
  hourly price from NESO's open data portal (dataset `day-ahead-power-exchange-prices-nordpool`, NESO
  Open Data Licence, published the day before delivery, five-year rolling window). Days before NESO's
  data starts (21 Sep 2021), and any day NESO is missing, use LCCC's Intermittent Market Reference
  Price (EPEX SPOT and N2EX day-ahead, UK Open Government Licence; published a few days late). Each GB
  delivery day (UK local time, at least 20 hours) is averaged and converted at the ECB euro reference
  rate (latest on or before the day). The ranking tags these zones "not in the puzzle"; clicking IE or
  an Italian zone on the map shows its merit order (GB has no generation data). GB and Ireland's map
  shapes come from Natural Earth 1:50m (`build_map.py --ne50`).
- **Prices page** (`#prices`): daily baseload history for up to six zones, a period picker (presets,
  dates, or drag on the overview strip) and the period average per zone, for the chart's zones and
  for all zones in a table. The average is the mean of the daily baseload prices in the period.
- **Market data page** (`#prices`, header button "Market data"): one period bar (presets, dates,
  drag strip) for five tabs, each section with a **Download CSV** button (semicolons and decimal
  commas when the browser uses decimal commas, so Excel opens it in columns):
  - **Prices:** price history for up to 6 zones and the period average of all zones.
  - **Generation:** generation mix; installed capacity by year with capacity factors.
  - **Merit order:** any zone and day, with "Play this day".
  - **Fuel & CO2:** TTF, EUA and coal, and gas vs coal running cost with the periods coal was cheaper
    and the lasting switches.
  - **Borders:** the price gap across any interconnected border, days split (daily averages €1 or
    more apart), and a table of all borders.
  - **Records:** the highest and lowest daily averages for one zone or all zones (zones with the same price on
    the same day share a row), filtered by year and month; top 10, or 50 with "Show top 50". Uses the whole
    history, not the chosen period.
  - **Italy on Market data:** besides the game's IT (North zone), the page shows the other Italian
    bidding zones (IT-CNOR, IT-CSUD, IT-SUD, IT-CALA, IT-SICI, IT-SARD) and Italy as a whole (IT-ALL,
    generation mix and installed capacity only: no single day-ahead price, and ENTSO-E reports
    Italy's capacity only for the whole country). They live in `site/data/spotrank_data_extra.json`,
    `site/data/spotrank_drivers_extra.json` and `site/data/gen/`, which the puzzle never loads, so they
    are never in puzzles or clues (only in the All zones map and ranking). Builder: `--zones extra`,
    which also covers Ireland; GB is added by `scripts/build_gb_prices.py`.
- **Practice:** a random day, or any day from 2021 to yesterday.
- **Generation mix (Prices page):** for one zone over the period chosen in the price chart, a
  stacked chart of generation by technology (GW or % share) with demand (day-ahead forecast) and the
  zone's price underneath on the same time axis. Daily up to 400 days, then weekly, then monthly
  averages. Technologies under 2% of the zone's output in the period are grouped as "Other". Clicking
  a day opens its merit order.
- **Merit order:** below the map, for any zone you click (default: the dearest of the five), and on
  the Prices page for any zone and any past day (date picker with ‹ › day steps). Blocks
  are what each technology produced that day (ENTSO-E actual generation per production type, daily
  average), ordered by estimated running cost, with demand (day-ahead load forecast) and the day's
  price. Running cost = fuel ÷ efficiency + CO2 × emission factor ÷ efficiency + operating cost, using
  daily TTF, EUA and coal prices from `data/ttf_prices.csv`, `data/eua_prices.csv` and `data/coal_prices.csv`. Reservoir hydro is placed at the day's
  price (water value). Nuclear, biomass and "other" use fixed costs. The assumptions are in
  `scripts/build_fuel_prices.py`. Generation lives in `site/data/gen/<zone>.json`, one file per zone.
- **Players and leaderboard:** optional. A player picks a display name (no email or password); the
  browser keeps a private player code, which also moves the player to another device. Finished daily
  rounds are saved to a Supabase database (free plan, EU region) and shown in "Today among players"
  under the game and on the Leaderboard page (`#board`: today, this week, this month, all time;
  points 4/3/2/1/0 by tries), with first-try accuracy by region against all players. The page only
  calls the functions in `supabase/setup.sql`; the tables can't be read or changed directly. To
  remove a player, delete their row in Supabase (Table Editor → players); their results go with it.
  The daily workflow makes one small call so the free project isn't paused for inactivity.
- **Skill profile** (in Stats): first-attempt accuracy and average places off per region, built from
  the daily rounds saved in the player's browser. Regions are the UN's regions of Europe (M49): North
  (Nordics and Baltics), East (PL, CZ, SK, HU, RO, BG), South (IT, ES, PT, GR, HR, SI), West (DE-LU, NL,
  BE, FR, AT, CH). The same four group the zones in the Market data picker and "You vs everyone"; the
  puzzle builder keeps its finer regions for its mix rule.

- **Forecast challenge** (preview: open the site with `?fc=1`; `?fc=0` turns it off again; `FC_LIVE`
  in `site/index.html` turns it on for everyone). After the daily puzzle, the player ranks the same five
  zones by their daily baseload price for the next delivery day, once, before 11:00 Brussels time (the
  Swiss auction closes then and publishes its price from 11:10; the SDAC auction closes at 12:00). The zones start in today's order, the naive forecast. Points: one per zone
  in the right place, where a zone counts as right when its price is within €1 of the price that belongs
  in its place (so near-ties count either way). The card shows today's price, tomorrow's demand change and
  wind + solar share as far as published, and the latest fuel and CO2 prices. It opens only after the daily
  puzzle, because today's prices for the same zones would give the puzzle away. Database:
  `supabase/forecast-challenge.sql` (run once in the Supabase SQL Editor). The deadline is checked on the
  database's clock; the first forecast of a day fixes its five zones. Scores come from the `day_prices`
  table, which the daily workflow fills with `scripts/push_day_prices.py` using the `SUPABASE_SECRET_KEY`
  GitHub secret (the page's publishable key can't write it). Leaderboard page: Daily puzzle / Forecast
  switch. Stats: the player's forecasts.
- **Forecast clues.** The card's table shows, per zone: today's price, tomorrow's demand forecast against
  today's (ENTSO-E; usually all in by 10:30 CET), a weather guide for wind and sun (Open-Meteo, free
  for non-commercial use, CC BY 4.0: mean 100 m wind speed and total solar radiation over the CET day,
  averaged over up to 8 points per zone from `scripts/weather_points.json`, made by
  `scripts/make_weather_points.py`), and ENTSO-E's wind + solar forecast as a share of demand (most
  grid operators publish it after the 11:00 cut-off; they have until 18:00). `scripts/build_clues.py`
  writes `site/data/clues.json` and adds tomorrow's ENTSO-E forecasts to the drivers file; it never
  fetches prices (morning runs never do; see Missing prices), so Switzerland's 11:10 price can't reach the page before the cut-off.
  A wind or solar value of exactly 0 where the zone usually has well above 0 (Norway publishes 0 MW
  first) counts as not published yet.
  `.github/workflows/morning-clues.yml` starts a light "clues" run of the update workflow at 07:50,
  08:45 and 09:35 UTC (like `daily-start.yml`, its schedule only runs after Nathaniel has edited a cron
  line there himself); push a change to `.github/clues-now.txt` to start one by hand. The page fetches
  the clues again every 10 minutes while a forecast is open.
- **Missing prices.** A clues run after 13:00 Brussels time (the 20:45 Helsinki one) first runs
  `scripts/price_gap.py`: if tomorrow's prices are missing for any of the 33 zones (ENTSO-E down or late
  during the afternoon update), it fetches prices again and sends them to the leaderboard database.
  Morning clues runs are before 13:00, so they never fetch prices before the 11:00 cut-off.

The drivers history is backfilled a few months per run, newest first. A run can be given more time
with **Run workflow**, using the "Minutes to spend on wind/solar/load data" field. Generation data works the same way
(10 minutes per daily run); the **Backfill generation data** workflow runs longer catch-ups and starts
whenever `.github/backfill-request.txt` changes.

### Fuel and CO2 prices

**TTF is automatic.** Every run of **Update prices and deploy** runs `scripts/fetch_ttf.py`, which reads
the last ~45 days of the EEX TTF Natural Gas Spot end-of-day index (day-ahead and weekend contracts) from
the market-data API behind eex.com and appends them to `data/ttf_prices.csv`
(`date, price_eur_mwh, product, source, delivery, fetched_at`).

- Dates follow the Data Hub export, which matches EEX exactly: Mon–Fri rows are the **day-ahead price on
  its trade date** (Monday's row is for Tuesday's gas, Friday's for Monday's; `delivery` says which gas
  day); Saturday and Sunday carry the **weekend** contract. The merit order for day D uses the row for D.
- An uploaded value always wins. A newer EEX value may replace an earlier automatic one. Values that are
  missing, not numeric, zero or negative, or 30% away from the day before are skipped and logged.
- If EEX fails, Yahoo Finance `TTF=F` (front-month futures, a different product) fills only missing
  weekdays, marked `front-month / yahoo`; EEX replaces them when it is back. If both fail, nothing
  changes and the run summary says so.
- The site names the source wherever TTF appears ("TTF day-ahead, EEX", "…(manual upload)", …).

**EUA is automatic too, behind a publish switch.** Every run also runs `scripts/fetch_eua.py`, which
reads EEX's EU ETS primary auction report for the year
(`public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-<year>-data.xlsx`;
in January, before the new file exists, last year's) and builds `data/eua_prices.csv`
(`date, price_eur_t, product, source, auction_date, auction, carried_forward, fetched_at`).

- Up to the cutover (13 Nov 2026, in `data/eua_settings.json`) the file holds the manual EUA spot
  history. From the cutover: EU ETS1 EUA auctions only (contract T3PA; no aviation EUAA, no ETS2), one
  row per calendar day with the latest auction published before the run (EU common preferred if two run
  on one day; `auction` says which). Days without an auction carry the last price forward
  (`carried_forward=yes`). Results come out after 11:00 CET, so the afternoon run is the first with the
  day's own auction.
- An uploaded value always wins. Auctions with a missing, non-numeric, zero or negative price, or 30%
  away from the previous auction, are skipped and logged. If the download fails, nothing changes and
  the run summary says so.
- **`"publish_eex": false`** (the default, until EEX AG has cleared republication): the job reads and
  checks the series and shows the last 10 rows in the run summary, but saves nothing and the site keeps
  the manual EUA. Set it to `true` to save the series and show it ("EUA auction 1 Dec, EEX",
  "… (carried forward)"; manual values show as "EUA spot 12 Nov (manual upload)").

**Coal is automatic too.** Every run also runs `scripts/fetch_coal.py`, which reads ICE's API2 Rotterdam
Coal Futures (ATW, cash-settled on the Argus/McCloskey API2 CIF ARA index) from the public data behind
ice.com's product page, and writes `data/coal_prices.csv`
(`date, price_eur_t, price_usd_t, usd_per_eur, contract, trade_date, volume, flags, source, fetched_at`).

- Up to the cutover (13 Nov 2026, `data/coal_settings.json`) the file holds the manual coal history.
  From the cutover: the next-month contract (M+1, rolling on the first business day of each month), one
  row per calendar day with the latest settlement on or before it, in USD/t, the ECB EUR/USD reference
  rate used (latest on or before the trade date) and EUR/t. Days without a settlement of their own
  (weekends, holidays, today before ICE publishes) carry the last one forward (`carried_forward`); a later
  run fills in the day's own settlement.
- ICE only gives the current day's volume, so each run records it in `data/coal_volume.json` and the
  last run of the day wins; days with zero volume or a settlement equal to the day before are flagged
  (`zero_volume`, `unchanged`).
- Same rules as TTF and EUA: an uploaded value always wins, sanity checks (missing, non-numeric, zero or
  negative, 30% from the day before), and nothing changes if ICE or the ECB fails.
- The site shows e.g. "API2 Jan-27 futures, ICE, settled 1 Dec" or "… (carried forward)".

**Manual uploads** still work for all three, from the Data Hub export (the same layout every time:
blocks of Date | Value | Unit for TTF spot, Coal ARA CIF Spot EUR/tonne and CO2 EUA spot):

    python scripts/build_fuel_prices.py --merge Fuel_and_Carbon_export.xlsx

This puts the export's values in `data/ttf_prices.csv`, `data/eua_prices.csv` and `data/coal_prices.csv`
as `manual`, replacing automatic values on the same dates, lists any stored values that changed, and
rebuilds `site/data/fuel_prices.json`. Commit the changed files.

### European Spot Price Daily

A daily newsletter page built from the same data: today's map, the month and the year so far, and
rule-based findings, as a web page and a 3-page A4 PDF.

Both editions (this one and the Asia-Pacific one below) are linked from the game's header: **Daily issues**.

- Issues: https://nathanielbryann.github.io/spotrank/daily/ (archive, newest first) and `daily/<date>/`.
- Built by `scripts/build_daily_issue.py --pdf --skip-if-done` in every run of **Update prices and deploy**.
  The first run of the day that has today's prices (normally the 09:45 morning run) builds the issue; later
  runs leave it alone unless more zones have arrived. The PDF is printed with the runner's Chrome.
- Maps show every zone, with the four regions of `scripts/regions.json` (their borders are drawn into
  `site/data/zones-map.json` by `scripts/build_map.py`) and a Europe box. Regional and European averages count
  each country once; a country with several zones counts as the average of its zones.
- Comparisons: today against yesterday, the month so far against the whole previous month, and the year so far
  against the whole previous year (each map says so above it).
- Today: in Biggest moves only one Italian zone is listed, with a note for the others that moved as much.
  Month and year rankings use Italy North (IT) as the benchmark for Italian prices.
- To build an issue by hand: `python scripts/build_daily_issue.py --date 2026-11-24 --pdf`.

### Asia-Pacific Spot Price Daily

The same kind of newsletter for Japan, Australia, New Zealand and Singapore, one issue per delivery day,
built the next morning: https://nathanielbryann.github.io/spotrank/apac/ (archive) and `apac/<date>/`.

- Covers yesterday's delivery day (Helsinki date minus one), so every market's own local day is complete,
  including the real-time markets. Japan's day-ahead auction has already cleared today and tomorrow; a box shows them.
- Zones (19): Japan's JEPX system price and nine areas; the five NEM regions (QLD, NSW, VIC, SA, TAS) and Western
  Australia (WEM); New Zealand's North Island (Otahuhu OTA2201) and South Island (Benmore BEN2201); Singapore (USEP).
- Data: `scripts/fetch_apac.py` writes `site/data/apac_prices.json` (daily mean, lowest and highest interval price
  and share of negative intervals per zone, in local currency, plus ECB rates). Every run of **Update prices and
  deploy** re-reads the recent days of each market; a market that fails keeps its stored days.
  - JEPX: the fiscal-year spot CSV from jepx.jp (48 half-hours, JPY/kWh).
  - NEM: AEMO's aggregated price and demand CSV per region and month (5-minute RRP, AEST market time).
  - WEM: AEMO WA's Reference Trading Price, one CSV per year (from the Oct 2023 reform; 30 minutes).
  - New Zealand: the Electricity Authority's final energy prices (daily files; `_I` = interim, not yet final),
    from its public dataset storage, CC BY 4.0.
  - Singapore: EMC's NEMS prices. Final USEP comes six business days after the day; until then the day uses EMC's
    real-time (provisional) prices, and the issue says so.
- Built by `scripts/build_apac_issue.py --pdf --skip-if-done` in every run of **Update prices and deploy**.
- Maps (issue and Market data page): six maps in a grid, each at its own scale with one colour scale: India; southern
  China (only Guangdong priced); Japan + South Korea; Peninsular Malaysia with a zoomed Singapore inset; the
  Philippines; Australia + New Zealand. Desktop shows two rows of three, phones one map per row. Geometry:
  `site/data/apac-map.json` from `scripts/build_apac_map.py` (Natural Earth; Japan's areas and the Philippines'
  regions drawn as groups of prefectures and provinces; crowded labels get a leader line, positions in `LABEL_OFF`).
- Averages above the maps: APAC and four regions (South Asia: India; East Asia: China, Japan, South Korea; Southeast
  Asia: Malaysia, Singapore, Philippines; Oceania: Australia, New Zealand), each a simple mean of one figure per
  country: its system price where it has one (Japan, Philippines), South Korea's mainland SMP, Guangdong for China,
  and for Australia and New Zealand the mean of their zones. In the issue each shows its change against the
  comparison period (day before, last month, last year).
- Copy image: each issue map (title, averages, maps, scale) is saved as `map-today.png`, `map-month.png` and
  `map-year.png` with the PDF; the "Copy image" button puts it on the clipboard (or downloads it), as in the
  European issue.
- Euro values use the ECB rate of the day; month and year comparisons convert both periods at the issue day's rate,
  so changes show prices, not currencies.
- History: push a change to `.github/apac-backfill.txt` (`from=YYYY-MM-DD`, optional `markets=`) to run
  **APAC price history**. Stored from 2022 (WA from Oct 2023). It waits for a running daily update to finish and
  then overlays its markets onto the latest data file, so the two never conflict.
- Chips under the maps: Japan's system price, the Philippines' system price, the NEM average (mean of its five
  regions) and the NZ average (mean of the two islands), each with its change in the issue. Singapore's outline
  comes from geoBoundaries (URA Master Plan 2014, ODbL); `build_apac_map.py` documents the download.
- To build an issue by hand: `python scripts/build_apac_issue.py --date 2026-12-02 --pdf`.


### South Korea · SMP (KR, KR-JJ)

Korea Power Exchange (KPX) system marginal price, mainland (KR) and Jeju (KR-JJ), hourly (hour ending, Korea time), published in KRW/kWh and stored in KRW/MWh. History from 2022 comes from EPSIS (epsis.kpx.or.kr), using the same table call as the page's own SMP table, one year per call. The daily run reads the last week, plus tomorrow's prices, from the 7-day tables on kpx.or.kr; for days in both, kpx.or.kr wins. The daily value is the simple mean of the 24 hours. KPX's own daily figure is weighted, so it differs slightly. Jeju has had negative hours since its renewable pilot market began in 2024. Source: `fetch_kr` in scripts/fetch_apac.py.


### Malaysia · SMP (MY)

Single Buyer's system marginal price (SMP) for Peninsular Malaysia, half-hourly, published in RM/kWh and stored in RM/MWh, from 1 January 2019. It comes from the JSON feed behind Single Buyer's SMP chart (`/api/v1/smp/actual-forecast`). The actual SMP is published late, around a month at a time. Until then a day carries Single Buyer's forecast SMP and is flagged `forecast` (status `SBMY`); the actual replaces it when it is published. The page's Prices table and the daily issue note forecast days. Sabah and Sarawak are not covered (grey on the map). Source: `fetch_my` in scripts/fetch_apac.py.

### Philippines · WESM (PH-LUZ, PH-VIS, PH-MIN, PH-SYS)

IEMOP's load-weighted average price (LWAP) for Luzon, Visayas, Mindanao and the whole system, at 5-minute intervals (288 a day, Philippine time), in PHP/MWh. Each day comes from IEMOP's daily CSV: the original LWAP, posted the same day, is flagged `interim` (status `WESM`) until the final LWAP, posted about three weeks later, replaces it. IEMOP only lists the last few months, but the files go back to 17 February 2026, so that is where the history starts. Nothing earlier is online: checked in December 2026, every IEMOP data file (LWAP final and original, RTD regional summaries, market clearing prices, settlement prices) answers 404 before mid-February 2026, as IEMOP deletes them after about ten months; the Daily Pricing Conditions Reports (zips back to at least January 2025) hold only each interval's pricing-condition flags, no prices. Source: `fetch_ph` in scripts/fetch_apac.py.

### Asia-Pacific market data

**Loading.** The page doesn't fetch the full `apac_prices.json` (2.3 MB) and `apac_gen.json` (1.3 MB): the deploy run
splits them (`scripts/split_apac_data.py`, into `site/data/split/`, not committed) into one prices file per year plus
a small meta file, and one generation file per area plus an index. The page loads the last two years of prices, draws,
then loads the older years in the background (the period line says so meanwhile); the Generation tab loads only the
areas it shows. Without the split files (a local copy of the repo, say) it falls back to the full files.

The Market data tab has a **Europe | Asia-Pacific** switch (direct link: `#prices-apac`). The Asia-Pacific view
(`site/apac-md.js`, loaded only when opened) has its own period picker and tabs: Prices, Spreads, Negative prices &
spikes, Records, Generation and Fuel. €/MWh by default, with a local-currency switch.

- **Generation**: `scripts/fetch_apac_gen.py` writes `site/data/apac_gen.json` (MWh per fuel per local day).
  - NEM regions: AEMO's 5-minute unit output (Dispatch_SCADA daily archive, about 13 months back, so from
    23 Nov 2025) grouped by fuel from the NEM Registration and Exemption List, plus AEMO's rooftop solar estimate.
    Rooftop solar is archived weekly, so the newest NEM days wait for it and the page leaves them out until it comes.
  - Western Australia: AEMO WA's facility output (FacilityScada, from Oct 2023) and its rooftop solar estimate.
    AEMO WA's facility list has no fuel, so `WA_FUEL` in the script sets each facility's fuel by hand; a new facility
    falls back to a guess from its name or to Other, and the run summary lists those (add them to `WA_FUEL`).
  - New Zealand: the Electricity Authority's generation output by plant (monthly, CC BY 4.0).
  - Singapore: EMC's metered generation by facility type (about two weeks behind).
  - Japan: each grid company's area supply-demand actuals (エリア需給実績, monthly CSVs of 30-minute MW by source, from
    April 2024), nine areas plus a Japan total. Chubu's older months come in yearly ZIPs; Kyushu labels half-hours by
    their end. Hokkaido keeps only the last two days online, so its data (and its part of the total) starts when the
    daily run began collecting it. Solar and wind curtailment are stored as their own columns and shown apart.
- **India** (zone `IN`, market `IEX`): the IEX day-ahead market clearing price, 96 fifteen-minute blocks, INR/MWh,
  from 1 April 2022. IEX offers no data file, so `fetch_iex` in `scripts/fetch_apac.py` reads IEX's public market
  snapshot page in a browser (Playwright, Chrome): a fresh page per month of history, the table one delivery day per
  page. IEX's terms allow personal, non-commercial use; the site credits IEX. Not on the map yet. When day-ahead
  market coupling goes live, Grid-India (the coupling operator) will publish one national price; switch to it then.
- **China · Guangdong** (zone `CN-GD`, market `GDPX`): the Guangdong spot market's generator-side day-ahead weighted
  average for the day, with the day's hourly high and low, CNY/MWh, from 30 December 2023; the real-time average is kept
  in `extra` as `GD_rt`. Chinese exchanges can't be fetched directly: the State Grid and Southern Grid disclosure
  platforms (PMOS, poweremarket.com) encrypt their requests, return price items only after a login and warn against
  automation scripts, and the exchanges' own sites time out from GitHub's runners. `fetch_gd` in
  `scripts/fetch_apac.py` reads the MEVR x Benmo Energy dashboard (mevr.com.cn/gd), one public page that carries every
  day's figures from the Guangdong Power Exchange's daily reports and website disclosure. Days MEVR still marks as draft
  (草稿, all of 2024) are flagged `draft` in `status`. The daily run re-reads the last 120 days, as drafts get confirmed
  later. MEVR's simple daily averages for 2024 and 2025 (340.3, 312.3) sit a few yuan below the exchange's
  volume-weighted yearly figures (346.8, 316.9). Not on the map yet.
- **China tariffs** (Market data, third toggle after Europe and Asia-Pacific, `#china-tariffs`; `site/cn-tariffs.js`): industrial and commercial time-of-use tariffs for
  39 Chinese regions (provinces, Guangdong's five price areas, Mengxi/Mengdong, Jibei/southern Hebei, Shaanxi with and
  without Yulin, the Shenzhen-Shanwei zone), single-part and two-part, every voltage level. Source: energydc.cn
  (智电DC), which compiles each region's tariff from the provincial price notices and the grid companies' monthly
  agency-purchase announcements. A visitor without an account sees the current month only (history is a paid
  download), so `scripts/fetch_cn_tariffs.py` collects one day at a time as a visitor does: each region's page, then
  each pricing method x voltage page for that day, keeping the tariff record the page loads (browser on China time).
  Workflow "China tariffs" (`cn-tariffs.yml`) runs daily at 02:23 UTC and commits `site/data/cn_tariffs.json`; the next
  daily deploy publishes it. Storage: `months[YYYY-MM][region][cost-voltage]` = distinct schedules with the days they
  applied (`pr` prices by period T/P/N/V/D in CNY/kWh, `q` 96 quarter-hour period codes, `dem` CNY/kW-month, `cap`
  CNY/kVA-month, `pol` the price notice). Keys are prefixed `10:` (large industrial) or `9:` (general commercial), energydc's own ids, where a
  region splits its business customers that way (Zhejiang, Shanghai, Shaanxi and Yulin). Voltage ids and URL slugs
  are energydc's too (from its page script): besides the usual levels some regions use 10 kV, 66 kV, "35 to below
  110 kV", "110 to below 220 kV" or 220 (330) kV; the tab's five voltage choices match the closest of these and say so.
  (Until 17 Dec 2026 the fetcher had 9 and 10 the wrong way round and knew none of those extra levels, so Zhejiang,
  Shanghai and the regions with them were mostly missing.) Where a day returns
  two records (Jiangsu: two peak prices), the first is kept, as the page shows it. The tab computes the all-in price
  for a constant 1 kW load in the chosen hours and days: average energy price over those hours + basic charge (demand,
  capacity x kVA per kW, or the cheaper) / operating kWh in the month. Days not collected use the tariff of a collected
  day of the same kind (weekday or weekend); the table shows how many days were collected. December 2026 starts on the
  15th. Regions show their Chinese names (from the source) and, on hover, the cities they cover. The map
  (`site/data/cn_map.json`, built once by `scripts/build_cn_map.py` from ECharts 4.9 map data) colours each region green
  (cheap) to red (dear) on the all-in price for the current choices; Guangdong, Inner Mongolia, Hebei and Shaanxi are
  drawn by city and take the first tariff area covering the city that has a tariff (Jiangmen: PRD 6, else its own
  area, else the east and west wings); Shenzhen and Zhaoqing are not covered by the source; the Shenzhen-Shanwei zone is
  a dot. Boxes on the map give the China average (simple mean of the regions with a tariff for the current
  choices, each counted once), the cheapest and the most expensive. The charts open with no region selected (the selection
  isn't stored). Euro at the ECB's monthly average CNY rate, `site/data/cn_fx.json`, written by `fetch_cn_tariffs.py --fx` in
  the daily update.
- **Japan tariffs** (Market data, fourth toggle, `#japan-tariffs`; `site/jp-tariffs.js`): TEPCO Energy Partner's
  standard menu for high-voltage (6 kV) and extra-high-voltage customers, the Basic plan (ベーシックプラン), in the nine
  areas TEPCO EP serves (all but Okinawa). One supplier's published menu, chosen because it covers every area under the
  same rules; it is not each area's former monopoly (those can be added area by area). Per month and area: energy
  charge and basic charge (rate table, changed on 1 April and 1 November 2026), fuel cost adjustment, market price
  adjustment in four time bands (morning 08-13, daytime 13-16, evening 16-22 on Mon-Sat, night otherwise; Sundays,
  holidays and a few set days are night all day), the renewable surcharge and, at high voltage only, the government's
  price support. All published with the 10% consumption tax. The tab works like China's: a constant 1 kW load in the
  chosen hours and days; basic charge at a power factor of 100% (85% of the listed charge per kW).
  "Adjustments month by month" charts the fuel cost adjustment (before support) and the market price adjustment, for
  your hours or per time band, for the areas picked (the nine areas' average when none is).
  **Updating:** tepco.co.jp answers 403 to GitHub's servers, so nothing fetches it automatically. The data lives in
  `scripts/jp_tariffs_src.json` (`rates`, `months[YYYY-MM].areas[area].hv|ehv` = [fuel adjustment before support,
  [morning, daytime, evening, night market adjustment]], `subsidy`, `renewable`, `holidays`), filled by hand from a
  browser: areas outside Kanto from `https://www.tepco.co.jp/ep/corporate/adjust2/pdf/YYYYMMtanka.pdf` (Basic plan rows,
  "計量期間等の始期が毎月1日の場合"), Kanto from the images on `.../adjust2/backnumber/YYMM.html`. A month is marked
  `provisional` while only the figures for metering periods not starting on the 1st are out (the calendar-month ones
  come at the end of the month for fuel and in the first days of the next for the market adjustment). Add the next
  rate table to `rates` when TEPCO revises it (usually April), and the renewable surcharge each May.
  `scripts/build_jp_tariffs.py` adds the ECB's JPY per EUR by month and writes `site/data/jp_tariffs.json`; the deploy
  runs it.
- **South Korea (monthly only)** in the Generation tab's area list: KPX publishes no daily mix, so the whole mix is
  drawn by month (the months the period touches; the last twelve when the period is newer than the data). Source:
  EPSIS 전력거래량(전력시장·PPA) 연료원별, the table behind that page (`selectEkmaPtdBft.ajax`, `selYear=N`,
  `selRegion=1`: every month since January 2002 in one call), GWh at the busbar. Coal = bituminous + anthracite + IGCC;
  Other RES = fuel cells, waste and ocean; Other non-RES = 기타; PPA = plants outside the market (mostly small solar,
  not split by fuel), which KPX publishes about two months after the market data: the page flags months still without
  it. Not included: plants selling straight to KEPCO and captive plants. Stored as `fuels` and `mix` on area `KR` in
  `site/data/apac_gen_monthly.json`; the daily update re-reads it (`--areas JP,KR,IN,CN`).
- **India (monthly)**: two CEA reports joined, from April 2018. Coal, lignite, gas (with naphtha), oil (diesel),
  nuclear and large hydro come from the daily generation report's subreport 17 (Category Wise- Fuel Wise Generation,
  `npp.gov.in/public-reports/cea/daily/dgr/DD-MM-YYYY/dgr17-YYYY-MM-DD.pdf`) of the month's last day, column "During
  the current month, Actual (MU)": plants of 25 MW and more that CEA monitors, captive plants not included. Wind,
  solar, biomass, bagasse, small hydro and other renewables come from CEA's Monthly Renewable Energy Generation report
  (the reports dashboard, `subSubHeadingId=10068`; PDF via `/api/dashboardReports/download-pdf/en/<token>`), its
  all-India table (the summary table from 2020, the source-wise page before); a month without its own report takes the
  "same month last year" column of the next year's. A month is stored only once both are in (the renewable report
  comes about six weeks after the month); the last few months are read again each day, as CEA revises them. Imports
  from Bhutan are left out. The PDFs are read with `pdftotext` (poppler-utils, installed by the workflows).
  Gaps: the daily reports of 20 March to 31 May 2020 are not online, so March, April and May 2020 take thermal,
  nuclear and hydro from CEA's monthly Executive Summary (table 1, `subSubHeadingId=10071`) and split thermal into
  coal, lignite, gas and oil by the fuel shares of the daily reports around the gap (the fiscal-year-to-date of the
  first report after it, less the months known; else the last report's month to date): an estimate, said so in the
  note. November 2018's renewable report doesn't parse; its figures come from a later report's fiscal-year table
  (2018-19 layout, every month so far).
- **China (monthly)**: the National Bureau of Statistics' English press release "Industrial Production Operation in
  <month>" (`stats.gov.cn/english/PressRelease/`), table Output of Major Industrial Products: thermal, hydro,
  nuclear, wind and solar power of industrial enterprises above the designated size (100 million kWh); Other = the
  total minus those. Thermal isn't split into coal and gas, so China's Gas vs coal panel only says so; distributed
  solar is mostly missing. January and February are one release, split by days. The daily update reads the last
  year of releases; history comes from a backfill run (`monthly=IN,CN`, `monthly_from=2018-01`).
- **Gas vs coal** (below the generation mix, for areas with both: Japan and its areas, the NEM and its regions, WA,
  New Zealand, South Korea, India): gas and coal by month as a share of all generation (or GWh per day), for the months the period picker
  touches (a month counts if any of its days is in the period; the year-earlier comparison still looks at all the
  history). When the monthly figures end before the period starts, the panel says so. `scripts/fetch_apac_gen_monthly.py` writes `site/data/apac_gen_monthly.json`
  (`months: {YYYY-MM: [gas, coal, all] MWh}` per area); the page uses it for its months and the daily file for the
  months after it.
  - Japan: METI's 電力調査統計 2-(1) 発電実績 (one Excel file per fiscal year, monthly sheets, the 合計 row or the
    companies added up when the row has no stored values), from April 2016, when the statistics began covering all
    licensed electricity companies. It counts the companies' generation for all of Japan at the generator (Okinawa
    included), so the page draws it next to the grid companies' area data rather than joining them: LNG shares agree
    within about a point, METI's coal share runs about 5 points higher. Checked against METI's own yearly summaries
    (FY2018, FY2019: same totals). The areas have no monthly history: METI has no area split. The daily update
    refreshes the last two fiscal years (METI revises them). METI's server sends empty files after many downloads in
    a row, so a full rerun may need a second run for the later years (`monthly_from=2022-04`).
  - New Zealand: the Electricity Authority's Generation_MD files, the daily file's fuel mapping, from 2016.
  - NEM: AEMO's MMSDM monthly archive (DISPATCH_UNIT_SCADA; fuel from GENUNITS.CO2E_ENERGY_SOURCE via DUALLOC; region
    and loads from DUDETAILSUMMARY; rooftop solar from ROOFTOP_PV_ACTUAL where the month has it), from 2016 to the
    month before the daily data.
  - WA: AEMO WA's facility-scada files (the format before the October 2023 reform) with `WA_FUEL`; the run summary
    lists facilities counted as Other. AEMO WA's rooftop solar estimate only starts with the reform, so before October
    2023 (and for the NEM before March 2018, before ROOFTOP_PV_ACTUAL) all generation leaves rooftop solar out: those
    months carry a fourth value 0 and the page says so.
  - History: `monthly=JP,NZ,NEM,WA` (and `monthly_from=2016-01`) in `.github/apac-backfill.txt`.
- **Fuel & CO2** (`renderFuel` in `site/apac-md.js`), laid out like the European Fuel and CO2 section:
  - Running cost of a gas plant on JKM and a coal plant on Newcastle coal, with the carbon price of the country picked
    (Japan, Singapore, New Zealand, Australia), using the European tab's assumptions (`fuel_prices.json`: efficiency,
    t CO2 per MWh of fuel, operating cost, coal 6.978 MWh/t); € or, with the local-currency switch, the country's
    currency (¥/kWh for Japan). Small charts: LNG (JKM, and Japan's monthly LNG import price), Newcastle coal, carbon.
  - `site/data/apac_carbon.json` holds the carbon prices by hand, in each country's currency per tonne, with sources:
    Japan's carbon tax (¥289/t since April 2016; GX-ETS has no published allowance price), Singapore's carbon tax
    (S$5, S$25 from 2024, S$45 from 2026), New Zealand's NZU price one point a quarter (the secondary market price the
    day before each auction from the Ministry's auction monitor reports, or the auction result), Australia none. Add
    a point or step there when a new one is published (a new NZ auction report, a new Singapore rate).
  - Below it, JKM next to TTF and the gas-to-power table (the earlier Fuel tab).
- **JKM**: `scripts/fetch_jkm.py` writes `site/data/apac_fuel.json` with the JKM LNG front-month settlement from
  ICE's public product page (USD/MMBtu). ICE shows only recent days, so the series grows from its first run; older
  days are in `data/jkm_manual.csv` (`date,usd_mmbtu`), which wins over ICE. ICE's first listed contract changes
  around the 16th of each month (when the old one enters its pricing period); a stored day keeps the contract that was
  nearest on that day, and the new one only adds later days.
- JKM history: `data/jkm_manual.csv` holds Investing.com's JKMc1 history (CME JKM futures, nearest contract, including
  the month in its pricing period), 4 Jan 2021 to 3 Dec 2026, downloaded by hand. ICE's public chart skips the month
  in its pricing period, so ICE days after the manual history are one contract month further out and the line can step
  at the join; ICE-only days inside the manual history (US holidays) are dropped. To extend the history, download a
  newer CSV from Investing.com and replace the file (columns `date,usd_mmbtu`).
- **Newcastle coal and the World Bank**: `scripts/fetch_newc.py` adds two keys to `site/data/apac_fuel.json`: `wb`,
  the World Bank Pink Sheet monthly averages from 2015 (Coal, Australian = Newcastle 6,000 kcal/kg FOB, USD/t;
  Liquefied natural gas, Japan = Japan's average LNG import price, USD/MMBtu), found through the commodity-markets
  page; and `newc`, ICE's globalCOAL Newcastle Coal Futures (chart data productId 1459, hubId 1296), daily settlement
  of the next-month contract, rolling on the first business day of each month as for API2. The page uses ICE's daily
  price where there is one and the World Bank month before that. `fetch_jkm.py` keeps these keys when it rewrites the file.
- These run in every **Update prices and deploy** (recent days only; failures keep the stored data). History: add
  `gen=YYYY-MM-DD` (and optionally `gen_areas=NZ,SG,NEM,WA,JP`) to `.github/apac-backfill.txt`; `markets=none` skips prices.

## One-time setup

1. **Create the repository.** On GitHub, click **New repository**, name it `spotrank`, set it to
   **Public** (GitHub Pages on a free account needs a public repository), and create it
   without a README.
2. **Upload the files.** On the new repository page, click **uploading an existing file**.
   In Finder, open the unzipped `spotrank` folder and press **Cmd+Shift+.** so the hidden
   `.github` folder shows. Select everything inside the folder (including `.github` and
   `.gitignore`), drag it onto the upload page, and click **Commit changes**.
   Check that the repository now shows a `.github` folder. If it doesn't, see "If .github is
   missing" below.
3. **Add your ENTSO-E key as a secret.** Go to **Settings, then Secrets and variables, then Actions**,
   click **New repository secret**, name it `ENTSOE_API_KEY`, paste your key, and save.
   The key is encrypted and is never shown in the code, the logs, or the website.
4. **Turn on Pages.** Go to **Settings, then Pages**. Under **Build and deployment**, set
   **Source** to **GitHub Actions**.
5. **Run it once.** Go to the **Actions** tab, pick **Update prices and deploy**, and click
   **Run workflow**. A green tick appears after about 2 minutes. The site address is shown
   in the run summary and under Settings, then Pages. It looks like
   `https://<your-username>.github.io/spotrank/`.

The run started by your first upload may fail with a red cross, because the secret and Pages
weren't set up yet. That's expected; step 5 is the one that counts.

### If .github is missing

On the repository page, click **Add file, then Create new file**. Type the name
`.github/workflows/update-and-deploy.yml` (the slashes create the folders), paste the contents of
that file from the zip, and click **Commit changes**.

### LNG imports (Asia-Pacific, Fuel & CO2 tab)

`scripts/fetch_lng_imports.py` (daily, in the Asia-Pacific generation step) writes `site/data/apac_lng.json`:
monthly LNG imports from January 2016 and Japan's power companies' weekly LNG stocks. All official and free, no key:

- **Japan**: Ministry of Finance, Trade Statistics of Japan, the monthly release PDF
  (`customs.go.jp/toukei/shinbun/trade-st_e/YYYY/YYYYMM{7,6,5,4}e.pdf`: 7 confirmed, about a year later; 6 detailed;
  5 and 4 provisional), the first LNG line (thousand tonnes, million yen). Out about two weeks after the month; the
  10- and 20-day releases have totals only. The last three months, and any month not yet confirmed within 15 months,
  are read again.
- **South Korea**: Korea Customs Service, `tradedata.go.kr`, 수출입 실적 (품목별), HS 271111, monthly imports in
  tonnes and thousand US dollars: the POST the site's own page sends (`/cts/hmpg/retrieveTrade.do`, `priodKind=MON`,
  `hsSgnGrpCol=HS6_SGN`). No key (data.go.kr's API needs one). Korea has no pipeline gas.
- **China**: LNG from the JODI Gas World Database (`jodi-publisher/gas/31/GAS_world_NewFormat.zip`, `IMPLNG`,
  `KTONS`), China's customs figures about three months late; all gas imports (pipeline and LNG) from the customs
  English site, table (6) Major Imports by Quantity and Value, "Natural gases" (10,000 tonnes), for later months. The
  customs site lists only the latest month's tables and its Chinese site blocks automated access, so that series
  builds up from November 2026; NBS's English energy releases stopped quoting gas imports in 2025.
- **Japan's LNG stocks**: METI's weekly PDF 発電用LNGの在庫状況 (10,000 tonnes, end of week); it shows only recent
  weeks, so the series builds up from October 2026.

The panel follows the period picker (months it touches; the last 12 months when the period is shorter than three).
China's all-gas figures (pipeline and LNG) are kept in the data file but not shown.

### Correcting a past Asia-Pacific issue

Edit `site/apac/<date>/index.html` (and the headline in `issue.json` if it changed), add the date to
`.github/apac-repdf.txt`, and push: the next daily run renders that issue's PDF again from the page
(`build_apac_issue.py --date <date> --pdf-only`, done once, tracked by the page's hash in `issue.json`). To rebuild an
issue from the data instead, delete its `issue.json`; the run builds yesterday's issue again when it's missing.

## Checking a new source

To see whether a GitHub runner can reach a source, put `urls` on the first line of `.github/apac-check.txt`, a
`# something` line (change it to run again), then one URL per line (optionally followed by a Referer), and push.
Workflow "APAC source check" fetches each and commits `diagnostics/apac/source_check.md` with the status, size and a
look at the content (HTML text, CSV lines, a PDF's first page, a zip's file list); the files themselves are a run
artifact for 14 days (`gh run download <run id> -n apac-source-check`), not committed.

## Day to day

Nothing to do. The workflow runs every day and keeps the repository active, so GitHub
doesn't pause the schedule. To update right away, use **Run workflow** in the Actions tab.
To change the page, edit `site/index.html` on GitHub; every commit redeploys the site.
