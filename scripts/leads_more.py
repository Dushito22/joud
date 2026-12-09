"""More sources. 1) MuslimsInBritain UK mosque file. 2) Google Places (only if GOOGLE_MAPS_KEY secret is set; hard cap below the free monthly tier)."""
import csv, io, json, os, re, time, urllib.request, urllib.parse, pathlib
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


GULF = ['Dubai','Abu Dhabi','Sharjah','Ajman','Al Ain','Doha','Kuwait City','Manama','Muscat','Riyadh','Jeddah','Dammam']
def kind(term):
    t = term.lower()
    if 'hajj' in t or 'umrah' in t: return 'give', 'Hajj/Umrah travel agency'
    if 'butcher' in t: return 'give', 'Halal butcher'
    if 'school' in t: return 'share', 'Islamic school'
    if 'charity' in t: return 'give', 'Islamic organisation'
    return 'share', 'Mosque' if 'mosque' in t else 'Islamic organisation'

LL = {'Dubai':'25.2048,55.2708','Abu Dhabi':'24.4539,54.3773','Sharjah':'25.3463,55.4209','Ajman':'25.4052,55.5136','Al Ain':'24.2075,55.7447','Doha':'25.2854,51.5310','Kuwait City':'29.3759,47.9774','Manama':'26.2235,50.5876','Muscat':'23.5880,58.3829','Riyadh':'24.7136,46.6753','Jeddah':'21.4858,39.1925','Dammam':'26.4207,50.0888','London':'51.5072,-0.1276','Birmingham':'52.4862,-1.8904','Manchester':'53.4808,-2.2426','Berlin':'52.5200,13.4050','Paris':'48.8566,2.3522','Brussels':'50.8503,4.3517','Amsterdam':'52.3676,4.9041'}
def serpapi():
    key = os.environ.get('SERPAPI_KEY')
    if not key: log('serpapi: no key, skipped'); return
    cap = int(os.environ.get('SERPAPI_CAP', '95')); used = 0
    terms = ['mosque', 'islamic center', 'hajj umrah travel agency', 'islamic charity', 'halal butcher']
    for city in GULF + ['London', 'Birmingham', 'Manchester', 'Berlin', 'Paris', 'Brussels', 'Amsterdam']:
        for term in terms:
            if used >= cap: log('serpapi cap', used); return
            url = 'https://serpapi.com/search.json?' + urllib.parse.urlencode({'engine': 'google_maps', 'type': 'search', 'q': term, 'll': f'@{LL[city]},12z', 'hl': 'en', 'api_key': key})
            try: d = json.loads(urllib.request.urlopen(url, timeout=90).read())
            except Exception as e: log('serpapi err', city, term, getattr(e, 'read', lambda: b'')()[:300]); return
            used += 1
            if d.get('error'):
                url2 = 'https://serpapi.com/search.json?' + urllib.parse.urlencode({'engine': 'google_local', 'q': f'{term} {city}', 'hl': 'en', 'api_key': key})
                try: d = json.loads(urllib.request.urlopen(url2, timeout=90).read()); used += 1
                except Exception as e: log('serpapi local err', e); return
                if d.get('error'): log('serpapi error both engines', d['error'], d.get('search_metadata', {}).get('status')); return
            for p in d.get('local_results', []):
                a, t = kind(term)
                add(ask=a, type=t, city=city, name=p.get('title', ''), phone=p.get('phone', ''), website=p.get('website', ''), address=p.get('address', ''),
                    source='Google Maps (via SerpApi)', osm=f"https://www.google.com/maps/place/?q=place_id:{p.get('place_id','')}")
            save()
    log('serpapi searches used', used)

def apify():
    tok = os.environ.get('APIFY_TOKEN')
    if not tok: log('apify: no token, skipped'); return
    if os.environ.get('APIFY_REUSE'):
        runs = json.loads(urllib.request.urlopen(f'https://api.apify.com/v2/acts/compass~crawler-google-places/runs?token={tok}&desc=1&limit=30', timeout=60).read())['data']['items']
        n = 0
        for rn in runs:
            if rn.get('status') not in ('SUCCEEDED', 'TIMED-OUT', 'ABORTED'): continue
            items = json.loads(urllib.request.urlopen(f"https://api.apify.com/v2/datasets/{rn['defaultDatasetId']}/items?token={tok}&clean=1&format=json", timeout=120).read())
            for p in items:
                st = (p.get('searchString') or '').lower(); a, t = kind(st)
                add(ask=a, type=t, country=p.get('countryCode', ''), city=p.get('city') or '', name=p.get('title', ''), phone=p.get('phone', ''),
                    website=p.get('website', ''), address=p.get('address', ''), source='Google Maps (via Apify)', osm=p.get('url', '')); n += 1
        log('apify reused places', n, 'from runs', len(runs)); save(); return
    terms = ['mosque', 'islamic center', 'hajj umrah agency', 'halal butcher', 'islamic charity']
    per = int(os.environ.get('APIFY_PER_SEARCH', '18')); total = 0
    for city in GULF:
        body = {'searchStringsArray': terms, 'locationQuery': city, 'maxCrawledPlacesPerSearch': per, 'language': 'en', 'skipClosedPlaces': True}
        url = f'https://api.apify.com/v2/acts/compass~crawler-google-places/run-sync-get-dataset-items?token={tok}&timeout=290'
        try:
            items = json.loads(urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}), timeout=320).read())
        except Exception as e:
            msg = getattr(e, 'read', lambda: b'')()[:300]; log('apify err', city, e, msg)
            if b'limit' in msg.lower() or b'credit' in msg.lower() or b'usage' in msg.lower(): return
            continue
        for p in items if isinstance(items, list) else []:
            st = (p.get('searchString') or '').lower(); a, t = kind(st)
            add(ask=a, type=t, country=p.get('countryCode', ''), city=p.get('city') or city, name=p.get('title', ''), phone=p.get('phone', ''),
                website=p.get('website', ''), email=(p.get('emails') or [''])[0] if isinstance(p.get('emails'), list) else '', address=p.get('address', ''),
                facebook=next((x for x in (p.get('facebooks') or []) if x), ''), instagram=next((x for x in (p.get('instagrams') or []) if x), ''),
                source='Google Maps (via Apify)', osm=p.get('url', ''))
        total += len(items) if isinstance(items, list) else 0; log('apify', city, len(items) if isinstance(items, list) else items); save()
    log('apify places', total)

for fn in [mib, serpapi, apify, google]:
    try: fn()
    except Exception as e: log(fn.__name__, 'FAILED', repr(e))
    save()
log('TOTAL', len(rows))
