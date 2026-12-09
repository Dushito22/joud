"""Extra outreach sources (all free, public data). One combined CSV.
1) Overture Maps places (s3, anonymous): mosques, Islamic centres, halal food, Hajj/Umrah agencies, with phones/websites/socials/emails.
2) UK DfE GIAS schools register: schools with a Muslim religious character.
3) Charity registers: New Zealand (OData), Scotland (OSCR), Australia (ACNC).
"""
import csv, datetime, io, json, os, re, sys, time, urllib.parse, urllib.request, zipfile, pathlib
OUT = pathlib.Path('leads'); OUT.mkdir(exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (JoudOutreach; github.com/Dushito22/joud)'}
COLS = ['ask','type','country','city','name','email','phone','whatsapp','website','facebook','instagram','telegram','address','source','osm']
RX = re.compile(r'\b(muslim|islam\w*|masjid|mosque|moschee|mosquée|mosquee|moskee|moské|moske|jami|jamia|jama|madrasa\w*|quran|qur.an|zakat|sadaqa\w*|ummah|aqsa|palestin\w*|gaza|halal|hajj|umrah|umra)\b|مسجد|جامع|حلال|عمرة|حج|إسلام', re.I)
TARGET = ['GB','IE','DE','FR','BE','NL','LU','SE','NO','DK','FI','AT','CH','IT','ES','PT','AE','QA','BH','KW','OM','SA','JO','MY','SG','BN','ID','TR','US','CA','AU','NZ','ZA','PK','BD','EG','MA']
rows = []
def get(url, timeout=300):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
def add(**k): rows.append({c: (str(k.get(c) or '')).strip() for c in COLS})
def log(*a): print('::warning::' + ' '.join(str(x) for x in a)[:900], flush=True)

def ask_type(name, cat):
    n = (name or '').lower(); c = (cat or '').lower()
    if 'hajj' in n or 'umrah' in n or 'umra' in n or 'travel' in c: return 'give', 'Hajj/Umrah travel agency'
    if 'mosque' in c or 'masjid' in n or 'mosque' in n or 'moschee' in n or 'mosqu' in n or 'moske' in n or 'مسجد' in n or 'جامع' in n: return 'share', 'Mosque'
    if 'school' in c or 'madras' in n or 'academy' in n: return 'share', 'Islamic school'
    if 'butcher' in c or 'meat' in c: return 'give', 'Halal butcher'
    if 'restaurant' in c or 'cafe' in c or 'fast_food' in c or 'food' in c or 'bakery' in c: return 'give', 'Halal restaurant/cafe'
    if 'grocery' in c or 'supermarket' in c or 'market' in c or 'convenience' in c: return 'give', 'Halal grocer/bakery'
    if 'book' in c: return 'share', 'Islamic bookshop'
    if 'clothing' in c or 'fashion' in c or 'abaya' in n or 'hijab' in n: return 'share', 'Modest fashion shop'
    if 'charity' in c or 'non_profit' in c or 'organization' in c or 'foundation' in n or 'trust' in n or 'relief' in n: return 'give', 'Islamic organisation'
    if 'religious' in c or 'place_of_worship' in c or 'islam' in n: return 'share', 'Islamic organisation'
    return 'give', 'Business'

# 1) Overture
def overture():
    import duckdb, boto3
    from botocore import UNSIGNED
    from botocore.config import Config
    s3 = boto3.client('s3', region_name='us-west-2', config=Config(signature_version=UNSIGNED))
    pre = s3.list_objects_v2(Bucket='overturemaps-us-west-2', Prefix='release/', Delimiter='/')['CommonPrefixes']
    rel = sorted(p['Prefix'] for p in pre)[-1]
    log('overture release', rel)
    con = duckdb.connect(); con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET threads=8;")
    cols = [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM read_parquet('s3://overturemaps-us-west-2/{rel}theme=places/type=place/*', hive_partitioning=1) LIMIT 1").fetchall()]
    log('overture cols', cols)
    cc = ",".join(f"'{c}'" for c in TARGET)
    q = f"""
    SELECT names['primary'] AS name, basic_category AS cat, confidence,
           websites, socials, emails, phones, addresses[1]['country'] AS country, addresses[1]['locality'] AS city, addresses[1]['freeform'] AS addr
    FROM read_parquet('s3://overturemaps-us-west-2/{rel}theme=places/type=place/*', hive_partitioning=1)
    WHERE addresses[1]['country'] IN ({cc})
      AND (basic_category ILIKE '%mosque%' OR basic_category ILIKE '%islam%' OR basic_category ILIKE '%halal%'
           OR regexp_matches(lower(names['primary']), '(masjid|mosque|moschee|mosqu|moskee|moské|islam|muslim|halal|hajj|umrah|umra|madrasa|quran|jamia|مسجد|جامع|حلال|عمرة)'))
      AND confidence >= 0.5
    """
    n = 0
    for r in con.execute(q).fetchall():
        name, cat, conf, webs, socs, ems, phs, country, city, addr = r
        if not (webs or socs or ems or phs): continue
        fb = next((s for s in (socs or []) if 'facebook' in s), ''); ig = next((s for s in (socs or []) if 'instagram' in s), '')
        a, t = ask_type(name, cat)
        add(ask=a, type=t, country=country, city=city, name=name, email=(ems or [''])[0], phone=(phs or [''])[0], website=(webs or [''])[0],
            facebook=fb, instagram=ig, address=addr, source='Overture Maps'); n += 1
    log('overture rows', n)

# 2) UK schools register
def gias():
    d = datetime.date.today()
    for i in range(10):
        ds = (d - datetime.timedelta(days=i)).strftime('%Y%m%d')
        try:
            raw = get(f'https://ea-edubase-api-prod.azurewebsites.net/edubase/downloads/public/edubasealldata{ds}.csv'); break
        except Exception as e: raw = None
    if not raw: log('gias not found'); return
    n = 0
    for r in csv.DictReader(io.StringIO(raw.decode('cp1252', 'replace'))):
        if 'Open' not in r.get('EstablishmentStatus (name)', ''): continue
        rc = r.get('ReligiousCharacter (name)', '') + ' ' + r.get('ReligiousEthos (name)', '')
        if not re.search(r'muslim|islam', rc, re.I): continue
        head = ' '.join(x for x in [r.get('HeadTitle (name)',''), r.get('HeadFirstName',''), r.get('HeadLastName','')] if x and x != 'Not applicable')
        add(ask='share', type='Islamic school', country='GB', city=r.get('Town',''), name=r.get('EstablishmentName',''),
            phone=r.get('TelephoneNum',''), website=r.get('SchoolWebsite',''), address=', '.join(x for x in [r.get('Street',''), r.get('Postcode','')] if x),
            source='UK schools register (DfE GIAS)', osm=f"https://get-information-schools.service.gov.uk/Establishments/Establishment/Details/{r.get('URN','')}" + (f' | Head: {head}' if head else '')); n += 1
    log('gias rows', n)

# 3a) New Zealand charities (OData)
def nz():
    n = 0
    for term in ['Muslim','Islam','Masjid','Mosque','Zakat','Palestin','Gaza','Quran','Ummah']:
        url = "https://www.odata.charities.govt.nz/Organisations?$format=json&$top=500&$filter=" + urllib.parse.quote(f"substringof('{term}',Name) and RegistrationStatus eq 'Registered'")
        try: data = json.loads(get(url))
        except Exception as e: log('nz fail', term, e); continue
        for o in data.get('d', data.get('value', [])) if isinstance(data.get('d', data.get('value', [])), list) else data.get('d', {}).get('results', []):
            add(ask='give', type='NZ charity', country='NZ', city=o.get('CharityTownCity') or o.get('PostalAddress_city') or '', name=o.get('Name',''),
                email=o.get('CharityEmailAddress') or '', phone=o.get('Telephoneday') or o.get('Telephone') or '', website=o.get('WebSiteURL') or '',
                source='NZ Charities Register', osm=f"https://register.charities.govt.nz/CharitiesRegister/ViewCharity?accountId={o.get('AccountId','')}"); n += 1
        time.sleep(1)
    log('nz rows', n)

# 3b) Scotland OSCR
def oscr():
    try: raw = get('https://www.oscr.org.uk/umbraco/Surface/FormsSurface/CharityRegDownload')
    except Exception as e: log('oscr fail', e); return
    z = zipfile.ZipFile(io.BytesIO(raw)); n = 0
    for f in z.namelist():
        if not f.lower().endswith('.csv'): continue
        for r in csv.DictReader(io.StringIO(z.read(f).decode('utf-8-sig', 'replace'))):
            name = r.get('Charity Name', '')
            if not RX.search(name) or 'Removed' in r.get('Charity Status',''): continue
            add(ask='give', type='Scottish charity', country='GB', city=r.get('Principal Office/Trustees Address','').split(',')[-2:-1][0].strip() if ',' in r.get('Principal Office/Trustees Address','') else '',
                name=name, website=r.get('Website',''), address=r.get('Principal Office/Trustees Address',''), source='OSCR Scottish Charity Register',
                osm=f"https://www.oscr.org.uk/about-charities/search-the-register/charity-details?number={r.get('Charity Number','')}"); n += 1
    log('oscr rows', n)

# 3c) Australia ACNC
def acnc():
    try: raw = get('https://data.gov.au/data/dataset/b050b242-4487-4306-abf5-07ca073e5594/resource/8fb32972-24e9-4c95-885e-7140be51be8a/download/datadotgov_main.csv')
    except Exception as e: log('acnc fail', e); return
    n = 0
    for r in csv.DictReader(io.StringIO(raw.decode('utf-8-sig', 'replace'))):
        name = r.get('Charity_Legal_Name', '') + ' ' + r.get('Other_Organisation_Names', '')
        if not RX.search(name): continue
        add(ask='give', type='Australian charity', country='AU', city=r.get('Town_City',''), name=r.get('Charity_Legal_Name',''), website=r.get('Charity_Website',''),
            address=', '.join(x for x in [r.get('Address_Line_1',''), r.get('State',''), r.get('Postcode','')] if x), source='ACNC Charity Register',
            osm=f"https://www.acnc.gov.au/charity/charities?search={r.get('ABN','')}"); n += 1
    log('acnc rows', n)

for fn in [gias, nz, oscr, acnc, overture]:
    try: fn()
    except Exception as e: log(fn.__name__, 'FAILED', repr(e))
    w = csv.DictWriter(open(OUT / 'joud_extra_leads.csv', 'w', newline='', encoding='utf-8'), fieldnames=COLS); w.writeheader(); w.writerows(rows)
log('TOTAL', len(rows))
