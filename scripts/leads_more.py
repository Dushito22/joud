"""More sources. 1) MuslimsInBritain UK mosque file. 2) Google Places (only if GOOGLE_MAPS_KEY secret is set; hard cap below the free monthly tier)."""
import csv, io, json, os, re, time, urllib.request, pathlib
OUT = pathlib.Path('leads'); OUT.mkdir(exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (JoudOutreach)'}
COLS = ['ask','type','country','city','name','email','phone','whatsapp','website','facebook','instagram','telegram','address','source','osm']
rows = []
def log(*a): print('::warning::' + ' '.join(str(x) for x in a)[:900], flush=True)
def add(**k): rows.append({c: str(k.get(c) or '').strip() for c in COLS})
def save():
    w = csv.DictWriter(open(OUT / 'joud_more_leads.csv', 'w', newline='', encoding='utf-8'), fieldnames=COLS); w.writeheader(); w.writerows(rows)

def mib():
    for url in ['https://mosques.muslimsinbritain.org/gps-csv.php?includecomment=1', 'http://mosques.muslimsinbritain.org/MosquesDec26.csv']:
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read().decode('utf-8', 'replace')
        except Exception as e: log('mib fail', url, e); continue
        lines = raw.splitlines(); log('mib', url, len(lines), 'lines; sample:', ' || '.join(lines[:3]))
        n = 0
        for r in csv.reader(lines):
            if len(r) < 3: continue
            txt = ' '.join(r[2:])
            ph = re.search(r'(\+?44[\d\s]{9,13}|0\d{2,4}[\s-]?\d{3,4}[\s-]?\d{3,4})', txt)
            web = re.search(r'(https?://\S+|www\.\S+)', txt)
            em = re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', txt)
            body = re.sub(r'^[*?]?\[[^\]]*\]', '', r[2]).strip()
            name = body.split('. ')[0].strip(' *?"')
            town = (r[3].split(',')[-2] if len(r) > 3 and r[3].count(',') >= 1 else '').strip()
            if not name: continue
            add(ask='share', type='Mosque', country='GB', city=town, name=name, phone=ph.group(1) if ph else '', website=web.group(1) if web else '', email=em.group(0) if em else '',
                address=txt[:200], source='MuslimsInBritain directory', osm=f'https://www.google.com/maps?q={r[1]},{r[0]}')
            n += 1
        log('mib rows', n)
        if n: return

def google():
    key = os.environ.get('GOOGLE_MAPS_KEY')
    if not key: log('google: no key set, skipped'); return
    CAP = int(os.environ.get('GOOGLE_CAP', '900'))
    cities = ['Dubai','Abu Dhabi','Sharjah','Ajman','Al Ain','Doha','Kuwait City','Manama','Muscat','Riyadh','Jeddah','Dammam','London','Birmingham','Manchester','Bradford','Leicester','Luton','Glasgow','Berlin','Frankfurt','Paris','Marseille','Lyon','Brussels','Antwerp','Amsterdam','Rotterdam','The Hague','Stockholm','Oslo','Copenhagen','Vienna','Zurich','Milan','Madrid','Barcelona','Dublin','New York','Chicago','Houston','Dallas','Detroit','Toronto','Mississauga','Sydney','Melbourne','Johannesburg','Cape Town','Singapore','Kuala Lumpur']
    terms = ['mosque','islamic center','hajj umrah travel agency','halal butcher','islamic school']
    fields = 'places.displayName,places.formattedAddress,places.nationalPhoneNumber,places.internationalPhoneNumber,places.websiteUri,places.types,places.addressComponents,places.googleMapsUri,nextPageToken'
    used = 0
    for city in cities:
        for term in terms:
            token = None
            for page in range(3):
                if used >= CAP: log('google cap reached', used); return
                body = {'textQuery': f'{term} in {city}', 'pageSize': 20}
                if token: body['pageToken'] = token
                req = urllib.request.Request('https://places.googleapis.com/v1/places:searchText', data=json.dumps(body).encode(),
                      headers={'Content-Type': 'application/json', 'X-Goog-Api-Key': key, 'X-Goog-FieldMask': fields})
                try: d = json.loads(urllib.request.urlopen(req, timeout=60).read())
                except Exception as e: log('google err', city, term, getattr(e, 'read', lambda: b'')()[:300]); return
                used += 1
                for p in d.get('places', []):
                    cc = next((c.get('shortText') for c in p.get('addressComponents', []) if 'country' in c.get('types', [])), '')
                    ask, typ = ('give', 'Hajj/Umrah travel agency') if 'hajj' in term else ('give', 'Halal butcher') if 'butcher' in term else ('share', 'Islamic school') if 'school' in term else ('share', 'Mosque')
                    add(ask=ask, type=typ, country=cc, city=city, name=p.get('displayName', {}).get('text', ''), phone=p.get('internationalPhoneNumber') or p.get('nationalPhoneNumber', ''),
                        website=p.get('websiteUri', ''), address=p.get('formattedAddress', ''), source='Google Maps', osm=p.get('googleMapsUri', ''))
                token = d.get('nextPageToken')
                if not token: break
                time.sleep(2)
        save()
    log('google requests used', used)

for fn in [mib, google]:
    try: fn()
    except Exception as e: log(fn.__name__, 'FAILED', repr(e))
    save()
log('TOTAL', len(rows))
