"""Summarize official disclosure rows. Personal names never enter the output."""
import argparse
from west import collect
from collections import defaultdict
import csv
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import tempfile
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web/data"


def download(url):
    with urlopen(Request(url, headers={"User-Agent": "CoolCode-SunshineLedger/1.0 (+https://coolcode.ca/sunshineledger/)"}), timeout=100) as response:
        return response.read()


class CSVLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        url = dict(attrs).get("href") or ""
        if tag == "a" and urlsplit(url).path.lower().endswith(".csv"):
            self.links.append(url)


def ontario_file(year, source):
    if "url" in source:
        return source["url"], False
    try:
        parser = CSVLinks()
        parser.feed(download(source["page"]).decode("utf-8"))
        for href in parser.links:
            url = urljoin(source["page"], href)
            parsed = urlsplit(url)
            if parsed.scheme == "https" and parsed.hostname in ("www.ontario.ca", "files.ontario.ca", "data.ontario.ca") and "compendium" in parsed.path.lower() and str(year) in parsed.path and re.search(r'[-_]en[-_.]', parsed.path, re.I):
                return url, False
    except (HTTPError, URLError, TimeoutError):
        pass
    if "mirror" not in source:
        raise ValueError(f"Could not locate the official Ontario CSV for {year}")
    return source["mirror"], True


def canonical_header(name):
    return re.sub(r"[^a-z]", "", name.lower())


def rows_from(content):
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252")
    rows = csv.reader(io.StringIO(text, newline=""))
    for line in rows:
        header = [canonical_header(value) for value in line]
        if "positiontitle" in header or "jobtitle" in header:
            return header, rows
    raise ValueError("Could not locate the disclosure header")


def summarize(content, province, year, minimum):
    header, rows = rows_from(content)
    def column(*names):
        return next(header.index(name) for name in names if name in header)
    bc = province == "BC"
    title = column("positiontitle" if bc else "jobtitle")
    amount = column("amount") if bc else column("salarypaid", "salary")
    if not bc:
        employer = column("employer")
        yearcol = column("year", "calendaryear")
    buckets = {"titles": defaultdict(list)}
    if not bc:
        buckets["employers"] = defaultdict(list)
    all_values = []
    for line in rows:
        if not any(x.strip() for x in line):
            continue
        if len(line) != len(header):
            raise ValueError(f"{province} {year} row doesn't match header")
        if not bc and line[yearcol].strip() != str(year):
            raise ValueError(f"Unexpected calendar year in {year} file")
        raw = line[amount].replace("$", "").replace(",", "").strip()
        pay = Decimal(raw)
        if not pay.is_finite() or pay < 0:
            raise ValueError("Invalid salary in disclosure")
        cents = int((pay * 100).to_integral_exact())
        all_values.append(cents)
        for kind, pos in ([("titles", title)] if bc else [("titles", title), ("employers", employer)]):
            label = " ".join(line[pos].split())
            if label:
                buckets[kind][label].append(cents)
    if len(all_values) < 1000:
        raise ValueError(f"Insufficient rows for {province} {year}")
    def median_dollars(values):
        values.sort()
        size = len(values)
        mid = Decimal(values[(size - 1) // 2] + values[size // 2]) / 200
        return int(mid.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    groups = {}
    for kind, collection in buckets.items():
        groups[kind] = sorted(([label, len(values), median_dollars(values)] for label, values in collection.items() if len(values) >= minimum), key=lambda row: (-row[1], row[0]))
    return {"count": len(all_values), "median": median_dollars(all_values), **groups}


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def run(cache=None):
    config = json.loads((ROOT / "config.json").read_text())
    if not isinstance(config["minimum_group"], int) or config["minimum_group"] < 5:
        raise ValueError("Publish only groups containing five or more rows")
    entries = []
    for y, source in config["ontario"].items():
        url, mirrored = ontario_file(y, source)
        entries.append(("ON", int(y), source["page"], url, source["sha256"] if mirrored else None))
    package = json.loads(download(config["bc_api"]))["result"]
    for resource in package["resources"]:
        match = re.search(r"\bFYE\s+(\d{4})\b", resource["name"], re.I)
        if match and int(match[1]) >= config["bc_first_year"] and resource.get("format", "").lower() == "csv":
            entries.append(("BC", int(match[1]), config["bc_dataset"], resource["url"], None))
    prior = json.loads((DATA / "status.json").read_text()) if (DATA / "status.json").exists() else {"editions":[]}
    ids = [(p, y) for p, y, *_ in entries]
    if len(set(ids)) != len(ids) or not all(any(p == province for p, _ in ids) for province in ("ON", "BC")):
        raise ValueError("Missing province or ambiguous edition")
    if not {(e["province"], e["year"]) for e in prior["editions"] if e["province"] in ("ON","BC")} <= set(ids):
        raise ValueError("A previous edition disappeared")
    with tempfile.TemporaryDirectory(dir=DATA.parent) as temporary:
        stage = Path(temporary)
        editions = []
        for province, year, page, url, digest in sorted(entries, key=lambda e:(e[0], -e[1])):
            print(f"Checking {province} {year}", flush=True)
            path = cache / f"{province.lower()}{year}.csv" if cache else None
            content = path.read_bytes() if path and path.exists() else download(url)
            if digest and digest != sha256(content).hexdigest():
                raise ValueError("Mirror checksum does not match the recorded source edition")
            table = summarize(content, province, year, config["minimum_group"])
            entry = {"province":province, "year":year, "count":table.pop("count"), "median":table.pop("median"), "page":page, "csv":url}
            if digest:
                source = config["ontario"][str(year)]
                entry["mirror"] = source["mirror_credit"]
                entry["mirror_name"] = source["mirror_name"]
            editions.append(entry)
            write_json(stage / f"{province.lower()}-{year}.json", table)
        previous = {(e['province'],e['year']):e['count'] for e in prior['editions']}
        for entry,table in collect(config,cache):
            province,year=entry['province'],entry['year']
            if entry['count']<previous.get((province,year),0)*.75:
                raise ValueError(f'Unexpected coverage loss for {province} {year}')
            editions.append(entry)
            write_json(stage/f'{province.lower()}-{year}.json',table)
        editions.sort(key=lambda e:(e['province'],-e['year']))
        if not set(previous)<={(e['province'],e['year']) for e in editions}:
            raise ValueError('A previous edition disappeared')
        count = sum(e["count"] for e in editions)
        checked = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        write_json(stage / "status.json", {"checked_at":checked, "count":count, "minimum_group":config["minimum_group"], "editions":editions})
        DATA.mkdir(exist_ok=True)
        for path in sorted(stage.glob("*.json"), key=lambda p: p.name == "status.json"):
            path.replace(DATA / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, help="Local CSV files previously fetched from the configured sources")
    run(parser.parse_args().cache)
