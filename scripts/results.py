"""Build crawlable histories from exactly the aggregates served to visitors."""
from html import escape
import json
from urllib.parse import urlencode

BASE = "https://coolcode.ca/sunshineledger/"
PROVINCES = {"ON":"Ontario","BC":"British Columbia","AB":"Alberta","MB":"Manitoba"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source(e):
    caption = "CSV via " + escape(e["mirror_name"]) if "mirror" in e else escape(e.get("source_label","Source CSV"))
    return f'<a href="{escape(e["page"])}">Official disclosure</a> · <a href="{escape(e["csv"])}">{caption}</a>'


def period(e):
    if e['province']=='MB':return str(e['year'])+' edition'
    return f'Fiscal year ending March 31, {e["year"]}' if e["province"] == "BC" else f'Calendar year {e["year"]}'


def chart(rows,years):
    values=sorted((e['year'],pay) for e,_,pay in rows)
    low=min(v for _,v in values)
    high=max(v for _,v in values)
    nodes=[]
    prior=None
    for y,v in values:
        x=8+344*(y-min(years))/max(1,max(years)-min(years))
        top=41 if high==low else 74-66*(v-low)/(high-low)
        if prior and prior[0]==y-1:
            nodes.append(f'<line x1="{prior[1]}" y1="{prior[2]}" x2="{x}" y2="{top}" stroke="currentColor" stroke-width="2.5"/>')
        nodes.append(f'<circle cx="{x}" cy="{top}" r="4" fill="currentColor"><title>{y} · ${v:,}</title></circle>')
        prior=(y,x,top)
    return f'<figure class="saved-chart"><svg aria-hidden="true" viewBox="0 0 360 82">{"".join(nodes)}</svg><figcaption>Median pay · {min(years)}–{max(years)} · range ${low:,} to ${high:,} CAD. Gaps mark missing years.</figcaption></figure>'


def result_links(config, prefix=""):
    return '<ul class="histories">' + "".join(f'<li><a href="{prefix}{r["slug"]}/">{escape(r["heading"])}</a></li>' for r in config["results"]) + '</ul>'


def fill_home(page, status, config, data):
    e = next(e for e in status["editions"] if e["province"] == "ON")
    values = load(data / f'on-{e["year"]}.json')["titles"]
    matches = [r for r in values if all(w in r[0].casefold() for w in ["registered", "nurse"])]
    display = matches[:20]
    annual=[(edition,{r[0]:r[1:] for r in load(data/f'on-{edition["year"]}.json')['titles']})
            for edition in status['editions'] if edition['province']=='ON']
    years=[edition['year'] for edition,_ in annual]
    table=''
    for label,count,pay in display:
        history=[(edition,*groups[label]) for edition,groups in annual if label in groups]
        entries=''.join(f'<li><a href="{escape(edition["page"])}">{edition["year"]}</a> · ${amount:,} · {n:,} rows</li>' for edition,n,amount in history)
        table+=f'<tr><td>{escape(label)}</td><td>{count:,}</td><td>${pay:,}</td><td class="history"><details class="trend"><summary>{chart(history,years)}<small>Open years</small></summary><ol>{entries}</ol></details></td></tr>'
    examples=[]
    for r in config['results']:
        if not r.get('short'):continue
        query=escape(urlencode(dict(province=r['province'],kind=r['kind'],q=r['group'],example='1')))
        examples.append(f'<a href="?{query}">{escape(r["short"])}</a>')
    fields = {"EXAMPLES":''.join(examples),
        "OPTIONS":"".join(f'<option value="{r["year"]}">{r["year"]}</option>' for r in status["editions"] if r["province"] == "ON"),
        "TABLE":table,"CHECKED":status["checked_at"][:10],"MIN":str(status["minimum_group"]),"SOURCE":source(e),
        "STATUS":f"Showing {len(display)} of {len(matches)} matching groups, ordered by disclosed rows.",
        "CONTEXT":f'Ontario · calendar year {e["year"]} · disclosure threshold $100,000 · groups with {status["minimum_group"]} or more rows',
        "LINKS":result_links(config,"./results/")}
    for name, val in fields.items():
        page = page.replace(f"@@{name}@@",val)
    return page


def page_shell(title, description, path, body):
    prefix = "../" if path == "results/" else "../../"
    return f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{escape(title)} · Sunshine Ledger</title><meta name="description" content="{escape(description)}"><link rel="canonical" href="{BASE}{path}">
    <link rel="stylesheet" href="{prefix}style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="sunshineledger">
    <a class="skip" href="#main">Skip to content</a><header><a href="{prefix}">← Sunshine Ledger</a><a href="https://coolcode.ca/">CoolCode.ca</a></header><main id="main">
    <h1>{escape(title)}</h1>{body}<nav class="related" aria-label="Related"><a href="{prefix}results/">All salary histories</a><a href="https://coolcode.ca/wagewindow/">Wage Window</a><a href="https://coolcode.ca/ask/#disclosed-pay">Ask the Record</a></nav></main>
    <footer><a href="https://coolcode.ca/report/?tool=sunshineledger">Report an issue</a></footer></body></html>'''


def generate(stage, config, status):
    data = stage / "data"
    index = stage / "results"
    index.mkdir()
    title = "Public salary disclosure histories"
    summary = "Compare disclosure counts and median pay in selected Ontario, British Columbia, Alberta and Manitoba disclosures."
    (index / "index.html").write_text(page_shell(title,summary,"results/",f'<p>{summary}</p>{result_links(config)}'),encoding="utf-8")
    paths = ["", "results/"]
    for example in config["results"]:
        province, group, kind = (example[k] for k in ("province","group","kind"))
        rows = []
        for e in status["editions"]:
            if e["province"] == province:
                values = load(data / f'{province.lower()}-{e["year"]}.json')[kind]
                match = next((r for r in values if r[0] == group), None)
                if match:
                    rows.append((e, *match[1:]))
        if not rows:
            raise ValueError(f"No disclosure data for {example['slug']}")
        latest, count, pay = rows[0]
        coverage={
            'ON':'Ontario reports calendar-year salary paid at a $100,000 disclosure threshold. Separately reported benefits are excluded.',
            'BC':'The B.C. Consolidated Revenue Fund schedule reports fiscal-year gross salaries of at least $75,000.',
            'AB':'Alberta reports calendar-year base salary. The disclosure threshold varies by year. Severance can trigger disclosure. Reported zero base salaries are included, while benefits and severance are excluded from the median. Contains information licensed under the <a href="https://open.alberta.ca/licence">Open Government Licence – Alberta</a>.',
            'MB':'Manitoba reports total compensation. This series uses the '+('fiscal' if kind.startswith('fiscal') else 'calendar')+' reporting schedule only. Edition years can include different end dates. The threshold rose from $75,000 to $85,000 in 2023. Contains information licensed under the <a href="https://www.gov.mb.ca/legal/copyright.html">Manitoba Open Data Licence</a>.'
        }[province]
        dimension = ('ministry' if province=='AB' else 'employer') if kind.endswith('employers') else 'job title'
        measure={'AB':'base salary','MB':'total compensation'}.get(province,'salary')
        years=[e['year'] for e in status['editions'] if e['province']==province]
        display_group = escape(group)
        summary = f'{period(latest)} in {PROVINCES[province]} had {count:,} disclosed rows with the {dimension} “{group}”. Their median {measure} was ${pay:,}.'
        body = f'<p class="latest">${pay:,}</p><p>{escape(summary)}</p><section><h2>Disclosed pay by year</h2>{chart(rows,years)}<div class="ledger"><table><thead><tr><th>Edition</th><th>Disclosed rows</th><th>Median pay (CAD)</th></tr></thead><tbody>'
        for e, n, m in rows:
            body += f'<tr><td><a href="{escape(e["page"])}">{period(e)}</a></td><td>{n:,}</td><td>${m:,}</td></tr>'
        query = escape(urlencode({"province":province,"kind":kind,"q":group,"year":latest["year"],"open":1}),quote=True)
        body += f'</tbody></table></div></section><section><h2>Reading this history</h2><p>{coverage} This history uses the exact published {dimension} “{display_group}”. The median is the midpoint of pay among reported rows in that group, rounded to the nearest Canadian dollar. A change in which employees cross the threshold can change the median. The figures use dollars of each year.</p>'
        body += f'<p>Only saved editions with at least {status["minimum_group"]} matching rows appear. Missing years have no comparable result here. Latest displayed edition checked {latest.get("checked_at",status["checked_at"])[:10]}.</p><p>{source(latest)}</p><p><a href="../../?{query}">Explore related groups in the salary search</a></p></section>'
        path = 'results/' + example["slug"] + '/'
        directory = stage / path
        directory.mkdir()
        (directory / "index.html").write_text(page_shell(example["heading"],summary,path,body),encoding='utf-8')
        paths.append(path)
    (stage / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{BASE}{path}</loc></url>\n' for path in paths) + '</urlset>\n',encoding='utf-8')
