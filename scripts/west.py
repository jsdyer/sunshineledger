"""Additional annual sources. Only aggregate groups are published."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from http.client import HTTPException
import io
import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'CoolCode-SunshineLedger/1.0 (+https://coolcode.ca/sunshineledger/)'}),timeout=90) as response:
                return response.read()
        except (OSError,HTTPException):
            if attempt==2:raise
            time.sleep(2**attempt)


def manitoba_rows(layer,read=fetch):
    def get(path='',**params):
        data=json.loads(read(layer+path+'?'+urlencode(dict(f='json',**params))))
        if 'error' in data:raise ValueError(str(data['error']))
        return data
    meta=get()
    stamp=meta['editingInfo']['dataLastEditDate']
    key=meta['objectIdField']
    fields=[key,'Job_Title','Employer','Total_Compensation','Reporting_Year','Reporting_Schedule']
    count=get('/query',where='1=1',returnCountOnly='true')['count']
    size=min(2000,meta['maxRecordCount'])
    def page(offset):
        data=get('/query',where='1=1',outFields=','.join(fields),returnGeometry='false',
                 orderByFields=key+' ASC',resultOffset=offset,resultRecordCount=size)
        return [f['attributes'] for f in data['features']]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=[r for chunk in pool.map(page,range(0,count,size)) for r in chunk]
    if len(rows)!=count or len({r[key] for r in rows})!=count or get()['editingInfo']['dataLastEditDate']!=stamp:
        raise ValueError('Incomplete or changing Manitoba layer')
    return rows


def alberta_rows(endpoint,year,read=fetch):
    # The official OData service caps each response at 25 records.
    def page(offset):
        params={'$format':'json','$select':'Id,Year,Ministry,PositionTitle,BaseSalary',
                '$filter':f'Year eq {year}','$orderby':'Id','$inlinecount':'allpages',
                '$skip':offset,'$top':25}
        return json.loads(read(endpoint+'?'+urlencode(params,safe='$,').replace('+','%20')))['d']
    first=page(0)
    count=int(first['__count'])
    rows=list(first['results'])
    with ThreadPoolExecutor(max_workers=4) as pool:
        for batch in pool.map(page,range(25,count,25)):
            if int(batch['__count'])!=count:raise ValueError('Changing Alberta edition')
            rows.extend(batch['results'])
    if len(rows)!=count or len({r['Id'] for r in rows})!=count or any(int(r['Year'])!=year for r in rows):
        raise ValueError('Incomplete Alberta edition')
    return rows


def median(values):
    ordered=sorted(values)
    n=len(ordered)
    return int(((ordered[(n-1)//2]+ordered[n//2])/2).quantize(Decimal('1'),rounding=ROUND_HALF_UP))


def money(raw):
    value=Decimal(str(raw).strip().replace(',','').replace('$',''))
    if not value.is_finite() or value<0:
        raise ValueError('Invalid disclosed amount')
    return value


def aggregate(records,province,year,minimum):
    if minimum<5:raise ValueError('The reporting floor is five rows')
    buckets=defaultdict(lambda:defaultdict(list))
    periods=Counter()
    amounts=[]
    excluded=0
    unknown_schedule=0
    for row in records:
        if province=='MB':
            schedule=row['Reporting_Schedule'].strip().lower().removesuffix(' year')
            if schedule=='?':
                unknown_schedule+=1
                continue
            if schedule not in ('calendar','fiscal'):
                raise ValueError('Unrecognized Manitoba reporting schedule')
            period=row['Reporting_Year']
            if isinstance(period,(int,float)) and period>10**11:
                period=datetime.fromtimestamp(period/1000,timezone.utc).date().isoformat()
            period=str(period).strip()
            if str(year) not in period and str(year+1) not in period:
                raise ValueError(f'Unexpected Manitoba period in {year}: {period}')
            if str(row['Total_Compensation']).strip()=='.':
                excluded+=1
                continue
            periods[schedule]+=1
            prefix='fiscal_' if schedule=='fiscal' else ''
            title,employer=row['Job_Title'],row['Employer']
            pay=money(row['Total_Compensation'])
        else:
            if int(row['Year'])!=year:raise ValueError('Unexpected Alberta year')
            prefix=''
            title,employer=row['PositionTitle'],row['Ministry']
            pay=money(row['BaseSalary'])
        amounts.append(pay)
        for kind,label in [('titles',title),('employers',employer)]:
            clean=' '.join((label or '').split())
            if clean:buckets[prefix+kind][clean].append(pay)
    if not amounts:raise ValueError('Empty edition')
    groups={kind:sorted(([label,len(values),median(values)] for label,values in labels.items() if len(values)>=minimum),
                        key=lambda row:(-row[1],row[0])) for kind,labels in buckets.items()}
    meta=dict(province=province,year=year,count=len(amounts),median=median(amounts))
    if periods:meta.update(schedule_counts=dict(sorted(periods.items())),missing_amount_rows=excluded,unknown_schedule_rows=unknown_schedule)
    if province=='AB':meta['zero_base_rows']=amounts.count(0)
    return meta,groups


def collect(config,cache=None):
    minimum=config['minimum_group']
    for year,source in config['manitoba'].items():
        path=cache/f'mb{year}.json' if cache else None
        records=json.loads(path.read_text()) if path and path.exists() else manitoba_rows(source['layer'])
        meta,groups=aggregate(records,'MB',int(year),minimum)
        if len(records)<1000 or not all(groups.get(k) for k in ('titles','employers','fiscal_titles','fiscal_employers')):
            raise ValueError('Incomplete Manitoba disclosure')
        yield dict(meta,page=source['page'],csv=source['layer'],source_label='Official data table'),groups
    source=config['alberta']
    path=cache/'ab.csv' if cache else None
    content=path.read_bytes() if path and path.exists() else fetch(source['url'])
    by_year=defaultdict(list)
    for row in csv.DictReader(io.StringIO(content.decode('utf-8-sig'))):
        by_year[int(row['Year'])].append(row)
    for y,threshold in source['years'].items():
        year=int(y)
        if year in by_year:
            records=by_year[year]
            url,label=source['url'],'Source CSV'
        else:
            path=cache/f'ab{year}.json' if cache else None
            records=json.loads(path.read_text()) if path and path.exists() else alberta_rows(source['api'],year)
            url=source['api']+'?$filter=Year%20eq%20'+y
            label='Official data service'
        meta,groups=aggregate(records,'AB',year,minimum)
        if len(records)<1000 or not groups.get('titles') or not groups.get('employers'):
            raise ValueError('Incomplete Alberta disclosure')
        yield dict(meta,page=source['page'],csv=url,source_label=label,threshold=threshold),groups
