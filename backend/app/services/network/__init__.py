"""Network Coverage module: tower range, call load and internet load for a village.

radio.py    CNS - signal path loss and tower range (Okumura-Hata)
traffic.py  CNS - Erlang B call blocking, bandwidth sharing, HMAC-SHA256
oskit.py    OS  - LRU cache, semaphore, mutex, thread pool, CPU-style scheduling
sources.py  Real data - OpenCelliD, OpenStreetMap, Cloudflare Radar (+ demo fallback)
trai.py     Real data - TRAI usage, operators, service quality and MySpeed
places.py   Real data - finds the village on the map
people.py   Real data - settlements and shops; people near each tower
village_cells.py  Real data - people and recorded cells for each Mandya village
service.py  Joins everything into one result for the API
"""
