# Network Coverage

This page shows how far mobile towers reach around a village, how many calls and how much internet they carry each hour, and whether the network can support a business there.

Open it from **Network Coverage** in the side menu.

## What is real and what is estimated

| Data | Source | Type |
|---|---|---|
| People within 1 km of each Mandya village | WorldPop 2025, counted in Google Earth Engine | Estimated |
| Recorded cells near each Mandya village | OpenCelliD, 2023 copy | Real, but old and incomplete |
| Your speed now | Speed test from your browser to Cloudflare | Live |
| Internet pattern through the day | Cloudflare Radar, last 7 days for the state | Live, needs a free token |
| Tower positions | OpenCelliD (needs a free key), otherwise OpenStreetMap | Real, not live |
| Population | Census of India 2011 | Real, not live |
| Calls, connections and internet users | TRAI report for the state, quarter ending Sep 2026 | Real, not live |
| Data per user | TRAI report, same quarter | Real, national average |
| Operator shares | TRAI subscription data, end of Oct 2026 | Real, not live |
| Service quality | TRAI report, Sep 2026, Karnataka only | Real, not live |
| Measured speeds | TRAI MySpeed on data.gov.in, needs a free key | Real, up to Mar 2025 |
| Villages, towns and shops | OpenStreetMap | Real, but incomplete |
| People, calls, load and range per tower | Calculated | Estimated |

If a source is unavailable, the page uses demo data and labels it "Demo".

## Set up the live data

Add these to `backend/.env`, then restart the backend. Never commit this file or share the keys.

```
OPENCELLID_API_KEY=your_key
CLOUDFLARE_API_TOKEN=your_token
DATA_GOV_API_KEY=your_key
```

- **OpenCelliD:** free account at opencellid.org. The limit is 1,000 credits a day, and each cell returned uses one.
- **Cloudflare:** free account, then create an API token with read access to Radar. Radar data is licensed for non-commercial use only.
- **data.gov.in:** free account, then copy the API key from My Account. It unlocks the TRAI MySpeed results.

## TRAI data

The code is in `backend/app/services/network/trai.py`.

- TRAI publishes its reports as PDFs, not through an API, so the figures are stored in the code with their dates. Update them when TRAI releases a new report (subscriptions monthly, performance quarterly).
- TRAI reports by telecom service area. Telangana is part of Andhra Pradesh, for example, and Goa is part of Maharashtra.
- State figures now set each tower's load. In Karnataka there are 75.23 rural connections and 62.66 rural internet users per 100 people, and each user talks for 832 minutes a month.
- TRAI's SIM counts include SIMs inside machines such as smart meters. Airtel has 61% of those across India, so its share among people is probably lower than shown.
- Where TRAI gives no clear rural figure for a state, the page uses the all-India average and says so.
- TRAI's live map, Network Anubhav (anubhav.trai.gov.in), has no public API that we found, so the page links to it.

## People and business potential

The code is in `backend/app/services/network/people.py`.

- **People served:** people whose strongest signal comes from that tower.
- **Using it at once:** people on calls (the Erlang value) plus people online. It assumes that someone online uses 1 Mbps on average.
- **Living within 1 km:** the figure used to compare tower areas. "People served" is not used for this, because a tower with no neighbours covers more land and would look popular even in empty fields.
- **Potential:** High is at least 25% above the average tower in the search, Low is at least 25% below, and Medium is in between.

The Census gives one total for the area. The page places 70% of those people around the villages and towns on OpenStreetMap, with larger places getting more, and spreads the rest evenly. The 70% is an assumption. If the main OpenStreetMap server is busy, the page tries a backup server. If fewer than 3 places are mapped, everyone is spread evenly and the page does not rank the towers.

## Mandya villages

The code is in `backend/app/services/network/village_cells.py`, and the data is in `data/mandya_villages_people_cells.csv` beside it.

- It covers 1,391 villages and towns. For each one, Google Earth Engine counted the estimated people within 1 km and the recorded cells within 1, 3 and 5 km.
- The website reads the saved CSV, so it needs no API key or Earth Engine sign-in.
- A cell is not a tower. One tower usually has many cells.
- **No recorded cell does not mean no signal.** Phone users sent in these records up to 2023, mostly along main roads. OpenCelliD no longer includes India in its downloads.
- Circles of nearby villages overlap, so their people must not be added together.
- Credit: WorldPop R2025A (CC BY 4.0), OpenCelliD (CC BY-SA 4.0) and DataMeet (ODbL). The CSV includes OpenCelliD and DataMeet data, so share it with these credits and under their terms.

## How a result is calculated

1. Find the village on the map (`places.py`) and its population from the Census. The search tries the name with the taluk, then without it, then the taluk itself. The user can also paste coordinates.
2. Load towers from the cache, OpenCelliD, OpenStreetMap or demo data, in that order.
3. Place about 1,000 points over the area. Points near mapped villages and towns get more people.
4. Connect each point to the tower with the strongest signal.
5. Work out calls and internet use for each tower in all 24 hours.
6. Mark each tower normal, busy (70% load, or 1% of calls blocked) or overloaded (95% load, or over 2% blocked).
7. Sign the results.

Free maps miss many towers. India has about one tower per 1,740 people, so the page compares the towers it found with the number expected. It then counts only that share of the people, so that one mapped tower does not appear to carry a whole town.

## Concepts and where to find them

All files are in `backend/app/services/network/`.

| Subject | Concept | Where | Used for |
|---|---|---|---|
| CNS | Okumura-Hata path loss | `radio.py`, `path_loss_db` | Tower range |
| CNS | Erlang B | `traffic.py`, `erlang_b` | Chance that a call is blocked |
| CNS | Bandwidth sharing | `traffic.py`, `user_speed_mbps` | Speed as the load rises |
| CNS | HMAC-SHA256 | `traffic.py`, `sign` and `verify` | Detecting changed results |
| OS | Thread pool | `oskit.py`, `run_threads` | Working on many points and towers |
| OS | Mutex | `oskit.py`, `Totals` | Preventing a race condition |
| OS | Counting semaphore | `oskit.py`, `Gate` | At most 4 OpenCelliD requests at once |
| OS | Priority and round robin | `oskit.py`, `schedule_priority_rr` | Calls before data |
| OS | LRU replacement | `oskit.py`, `LRUCache` | Reusing recent villages |

## Likely viva questions

**Is this real-time?**
Partly. The speed test is live, and the internet pattern uses the last 7 days. Calls per tower are estimated because operators keep those figures private.

**How is TRAI used?**
In three ways: its state averages set the load on each tower, its signal limits decide each tower's range, and its operator and quality figures are shown to the business owner.

**Is the TRAI data live?**
No. TRAI publishes it monthly or quarterly. The page shows the date of each report.

**Does a larger population always mean a better place for a business?**
No. It means more possible customers. Spending power, rent and competing shops also matter, so the page shows mapped shops next to the people count.

**How do you know how many people use a tower?**
It is an estimate. Operators keep the real count private. The page combines Census population, mapped villages, signal strength and TRAI usage figures.

**What is an Erlang?**
One channel busy for one hour. If 30 people each talk for 2 minutes in an hour, that is 60 minutes, or 1 Erlang.

**What does Erlang B assume?**
Calls arrive at random, and a blocked call is lost instead of waiting in a queue.

**Why does the range differ between 4G and 5G?**
Lower frequencies travel further. The model uses 850 MHz for 4G and 700 MHz for 5G coverage. Fast 5G at 3,500 MHz has a much shorter range.

**Where does the minimum signal come from?**
TRAI drive tests count a signal as poor below -110 dBm for 4G and 5G, -90 dBm for 3G and -85 dBm for 2G.

**Why use a mutex?**
Several threads add to the same total. Without a lock, two could read the same old value, and one update would be lost.

**What is the difference between the mutex and the semaphore here?**
The mutex lets one thread in at a time to protect data. The semaphore lets up to four in, to limit network requests.

**Do Python threads really run in parallel?**
Standard Python runs one thread's Python code at a time because of the GIL. Threads still help while waiting for the network, so the OpenCelliD tiles gain the most.

**Does the scheduler control real towers?**
No. It is a small simulation that shows why calls go before data. First come, first served makes calls wait, while priority scheduling does not.

**Can data users starve?**
Yes, if calls never stop. Real networks reserve some capacity for data. Aging is another solution.

**Why HMAC and not only SHA-256?**
Anyone can recalculate a plain hash after changing the data. HMAC needs the server's secret key. It detects changes but does not hide the data, so it is not encryption.

## Limits

- The Census uses 2011 names, so the page converts renamed places (Bengaluru to Bangalore, Mysuru to Mysore). The list is in `places.py`. If no match is found, the page warns that the population is a demo number.
- Population is from 2011, and where people live is estimated from mapped villages.
- Tower height (40 m), power, wall and tree loss (20 dB), cell capacity and call length (2 minutes) are assumptions. They are constants at the top of `radio.py` and `traffic.py`.
- Hills and buildings are not modelled individually.
- OpenStreetMap gives only a tower's position, so its equipment is assumed.

## Tests

From the `backend` folder:

```
python -m unittest tests.test_network -v
```

The tests need no internet or keys.
