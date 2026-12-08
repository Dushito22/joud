"""Build outreach lists from open data. Runs on GitHub Actions; output goes to a private workflow artifact, never the repo.
1) OpenStreetMap: mosques / Islamic centres with a public email, phone or website (Overpass API).
2) UK Charity Commission register (public extract): Muslim, Islamic, zakat, Palestine and Gaza charities with contact details.
"""
import csv, io, json, re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
OUT = pathlib.Path('leads'); OUT.mkdir(exist_ok=True)
UA = {'User-Agent': 'JoudOutreach/1.0 (github.com/Dushito22/joud)'}
import os
COUNTRIES_ALL = ['GB','IE','DE','FR','BE','NL','LU','SE','NO','DK','FI','AT','CH','IT','ES','PT','BA','AE','QA','BH','KW','OM','SA','JO','MY','US','CA','AU','NZ','ZA']
COUNTRIES = os.environ.get('CC','').split(',') if os.environ.get('CC') else COUNTRIES_ALL
EPS = ['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter','https://overpass.private.coffee/api/interpreter']

def overpass(q):
    for i in range(4):
        ep = EPS[i % len(EPS)]
        try:
            req = urllib.request.Request(ep, data=urllib.parse.urlencode({'data': q}).encode(), headers=UA)
            with urllib.request.urlopen(req, timeout=150) as r: return json.loads(r.read())
        except Exception as e:
            print('retry', ep, e); time.sleep(10 * (i + 1))
    return {'elements': []}

rows = []
for cc in COUNTRIES:
    q = f'''[out:json][timeout:140];area["ISO3166-1"="{cc}"][admin_level=2]->.a;
    (nwr["amenity"="place_of_worship"]["religion"="muslim"](area.a);
     nwr["amenity"~"community_centre|school|college"]["religion"="muslim"](area.a);
     nwr["office"~"association|charity|ngo"]["religion"="muslim"](area.a););out tags center;'''
    data = overpass(q); n0 = len(rows)
    for el in data.get('elements', []):
        t = el.get('tags', {})
        email = t.get('email') or t.get('contact:email') or ''
        phone = t.get('phone') or t.get('contact:phone') or ''
        web = t.get('website') or t.get('contact:website') or t.get('url') or ''
        fb = t.get('contact:facebook') or t.get('facebook') or ''
        if not (email or phone or web or fb): continue
        rows.append({'source':'OpenStreetMap','country':cc,'city':t.get('addr:city',''),'name':t.get('name') or t.get('name:en') or '',
                     'type':t.get('amenity') or t.get('office') or '', 'email':email,'phone':phone,'website':web,'facebook':fb,
                     'whatsapp':t.get('contact:whatsapp',''),'telegram':t.get('contact:telegram',''),'osm':f"https://www.openstreetmap.org/{el['type']}/{el['id']}"})
    print(cc, len(data.get('elements', [])), 'found,', len(rows) - n0, 'with contact'); time.sleep(8)

# UK Charity Commission public extract
if os.environ.get('CHARITY'):
  try:
      url = 'https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract.charity.zip'
      with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r: z = zipfile.ZipFile(io.BytesIO(r.read()))
      data = json.loads(z.read(z.namelist()[0]).decode('utf-8-sig'))
      rx = re.compile(r'\b(muslim|islam|islamic|masjid|mosque|zakat|zakaat|sadaqa|ummah|palestin|gaza|aqsa|quran|madrasa|jamia|jami)', re.I)
      n0 = len(rows)
      for c in data:
          if c.get('charity_registration_status') != 'Registered' or c.get('linked_charity_number') not in (0, None): continue
          if not rx.search(c.get('charity_name') or ''): continue
          rows.append({'source':'Charity Commission (England & Wales)','country':'GB','city':'','name':c.get('charity_name',''),'type':'charity',
                       'email':c.get('charity_contact_email') or '','phone':c.get('charity_contact_phone') or '','website':c.get('charity_contact_web') or '',
                       'facebook':'','whatsapp':'','telegram':'','osm':f"https://register-of-charities.charitycommission.gov.uk/charity-search/-/charity-details/{c.get('registered_charity_number')}"})
      print('UK charities', len(rows) - n0)
  except Exception as e:
      print('charity register failed', e)

# de-duplicate by email/phone/name
seen, out = set(), []
for r in rows:
    k = (r['email'].lower() or r['phone'] or r['name'].lower() + r['country'])
    if k in seen: continue
    seen.add(k); out.append(r)
with open(OUT / f"orgs_{os.environ.get('CC','all').replace(',','-') or 'charity'}.csv", 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()) if out else ['empty']); w.writeheader(); w.writerows(out)
print('TOTAL', len(out))
