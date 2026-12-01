"""Build crawlable histories from exactly the aggregates served to visitors."""
from html import escape
import json
from urllib.parse import urlencode

BASE = "https://coolcode.ca/sunshineledger/"
PROVINCES = {"ON":"Ontario","BC":"British Columbia"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def source(e):
    caption = "CSV via " + escape(e["mirror_name"]) if "mirror" in e else "Source CSV"
    return f'<a href="{escape(e["page"])}">Official disclosure</a> · <a href="{escape(e["csv"])}">{caption}</a>'


def period(e):
    return f'Fiscal year ending March 31, {e["year"]}' if e["province"] == "BC" else f'Calendar year {e["year"]}'


def result_links(config, prefix=""):
    return '<ul class="histories">' + "".join(f'<li><a href="{prefix}{r["slug"]}/">{escape(r["heading"])}</a></li>' for r in config["results"]) + '</ul>'


def fill_home(page, status, config, data):
    e = next(e for e in status["editions"] if e["province"] == "ON")
    values = load(data / f'on-{e["year"]}.json')["titles"]
    matches = [r for r in values if all(w in r[0].casefold() for w in ["registered", "nurse"])]
    display = matches[:20]
    table = "".join(f'<tr><td>{escape(label)}</td><td>{count:,}</td><td>${pay:,}</td></tr>' for label,count,pay in display)
    fields = {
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
    summary = "Compare disclosure counts and median pay in selected Ontario and British Columbia public salary files."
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
        threshold = "$75,000" if province == "BC" else "$100,000"
        coverage = "B.C.’s Consolidated Revenue Fund “Other Employees” schedule" if province == "BC" else "Ontario’s all-sectors and seconded-employees compendium"
        dimension = "employer" if kind == "employers" else "job title"
        display_group = escape(group)
        summary = f'{period(latest)} in {PROVINCES[province]} had {count:,} disclosed rows with the {dimension} “{group}”. Their median salary was ${pay:,}.'
        body = f'<p class="latest">${pay:,}</p><p>{escape(summary)}</p><section><h2>Disclosed salary by year</h2><div class="ledger"><table><thead><tr><th>Edition</th><th>Disclosed rows</th><th>Median pay (CAD)</th></tr></thead><tbody>'
        for e, n, m in rows:
            body += f'<tr><td><a href="{escape(e["page"])}">{period(e)}</a></td><td>{n:,}</td><td>${m:,}</td></tr>'
        query = escape(urlencode({"province":province,"kind":kind,"q":group}),quote=True)
        body += f'</tbody></table></div></section><section><h2>Reading this history</h2><p>{coverage} includes employees meeting a {threshold} disclosure threshold. This history uses the exact published {dimension} “{display_group}”. The median is the middle salary among reported rows in that group, rounded to the nearest Canadian dollar. A change in which employees cross the threshold can change the median. The figures use dollars of each year.</p>'
        body += f'<p>Only saved editions with at least {status["minimum_group"]} matching rows appear. Missing years have no comparable result here. Salary files checked {status["checked_at"][:10]}.</p><p>{source(latest)}</p><p><a href="../../?{query}">Explore related groups in the salary search</a></p></section>'
        path = 'results/' + example["slug"] + '/'
        directory = stage / path
        directory.mkdir()
        (directory / "index.html").write_text(page_shell(example["heading"],summary,path,body),encoding='utf-8')
        paths.append(path)
    (stage / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{BASE}{path}</loc></url>\n' for path in paths) + '</urlset>\n',encoding='utf-8')
