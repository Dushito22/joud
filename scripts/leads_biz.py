"""Muslim-owned / Muslim-serving businesses with public contact details, from OpenStreetMap. Output: private workflow artifact."""
import csv, json, time, urllib.parse, urllib.request, pathlib
OUT = pathlib.Path('leads'); OUT.mkdir(exist_ok=True)
UA = {'User-Agent': 'JoudOutreach/1.0 (github.com/Dushito22/joud)'}
import os
COUNTRIES_ALL = ['GB','IE','DE','FR','BE','NL','LU','SE','NO','DK','AT','CH','IT','ES','AE','QA','BH','KW','OM','SA','MY','SG','ID','BN','US','CA','AU','ZA']
COUNTRIES = os.environ.get('CC','').split(',') if os.environ.get('CC') else COUNTRIES_ALL
EPS = ['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter','https://overpass.private.coffee/api/interpreter']
NAME = 'hajj|umrah|umra|halal|islamic|islam|muslim|masjid|quran|abaya|hijab|modest|attar|madina|medina|makkah|mecca|zamzam|حلال|حج|عمرة|إسلام'
def overpass(q):
    for i in range(4):
        ep = EPS[i % len(EPS)]
        try:
            req = urllib.request.Request(ep, data=urllib.parse.urlencode({'data': q}).encode(), headers=UA)
            with urllib.request.urlopen(req, timeout=200) as r: return json.loads(r.read())
        except Exception as e:
            print('retry', ep, e); time.sleep(10 * (i + 1))
    return {'elements': []}
def kind(t):
    n = (t.get('name') or '').lower(); s = t.get('shop',''); a = t.get('amenity',''); o = t.get('office','')
    if any(k in n for k in ['hajj','umrah','umra','حج','عمرة']) or s == 'travel_agency' or o == 'travel_agent': return 'Hajj/Umrah travel agency','give'
    if s == 'butcher': return 'Halal butcher','give'
    if s == 'books' or 'quran' in n: return 'Islamic bookshop','share'
    if s in ('clothes','fashion','boutique') or any(k in n for k in ['abaya','hijab','modest']): return 'Modest fashion shop','share'
    if a in ('restaurant','fast_food','cafe'): return 'Halal restaurant/cafe','give'
    if s in ('supermarket','convenience','greengrocer','deli','bakery','pastry'): return 'Halal grocer/bakery','give'
    if a in ('doctors','dentist','clinic','pharmacy'): return 'Clinic/pharmacy','give'
    return (s or a or o or 'business').replace('_',' ').title(),'share'
rows = []
for cc in COUNTRIES:
    subs = [f'nwr["diet:halal"~"only|yes"]["name"](area.a);',
            f'nwr["shop"="butcher"]["name"](area.a);',
            f'nwr["shop"]["name"~"{NAME}",i](area.a);',
            f'nwr["amenity"~"restaurant|fast_food|cafe"]["name"~"{NAME}",i](area.a);',
            f'nwr["office"]["name"~"hajj|umrah|umra|islamic|halal",i](area.a);nwr["shop"="travel_agency"]["name"~"hajj|umrah|umra|islam|madina|makkah",i](area.a);']
    data = {'elements': []}
    for sq in subs:
        d = overpass(f'[out:json][timeout:170];area["ISO3166-1"="{cc}"][admin_level=2]->.a;({sq});out tags center;')
        data['elements'] += d.get('elements', []); time.sleep(4)
    n0 = len(rows)
    for el in data.get('elements', []):
        t = el.get('tags', {})
        email = t.get('email') or t.get('contact:email') or ''
        phone = t.get('phone') or t.get('contact:phone') or t.get('contact:mobile') or ''
        web = t.get('website') or t.get('contact:website') or ''
        fb = t.get('contact:facebook') or t.get('facebook') or ''
        ig = t.get('contact:instagram') or t.get('instagram') or ''
        wa = t.get('contact:whatsapp') or ''
        if not (email or phone or web or fb or ig or wa): continue
        k, ask = kind(t)
        rows.append({'ask':ask,'type':k,'country':cc,'city':t.get('addr:city',''),'name':t.get('name',''),'email':email,'phone':phone,'whatsapp':wa,
                     'website':web,'facebook':fb,'instagram':ig,'address':' '.join(x for x in [t.get('addr:street',''),t.get('addr:housenumber',''),t.get('addr:postcode','')] if x),
                     'osm':f"https://www.openstreetmap.org/{el['type']}/{el['id']}"})
    print(cc, len(data.get('elements', [])), 'found,', len(rows) - n0, 'with contact', flush=True); time.sleep(8)
seen, out = set(), []
for r in rows:
    key = r['email'].lower() or r['phone'] or (r['name'].lower() + r['city'])
    if key in seen: continue
    seen.add(key); out.append(r)
with open(OUT / f"biz_{os.environ.get('CC','all').replace(',','-')}.csv", 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ['empty']); w.writeheader(); w.writerows(out)
print('TOTAL', len(out))
