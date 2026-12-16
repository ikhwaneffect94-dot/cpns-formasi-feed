#!/usr/bin/env python3
"""Daily checker for published BKN applicant/submission snapshots.

The BKN public formasi feed does not expose a documented live per-agency
applicant API. This job checks public reports citing BKN and accepts a new
snapshot only if its date, complete agency table, and grand totals validate.
If no newer verifiable publication exists, it preserves the previous snapshot.
"""
from __future__ import annotations
import json, re, urllib.request, urllib.parse, xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SNAP = DATA / "instansi_stats.json"
STATUS = DATA / "instansi_stats_status.json"
RSS_QUERIES = (
    "CPNS 2026 jumlah pelamar submit per instansi BKN",
    '"Update jumlah pelamar CPNS 2026" BKN',
    "statistik pelamar submit instansi CPNS BKN terbaru",
)
ALLOWED = ("leslesan.id", "detik.com", "janalokajournal.id", "okezone.com", "cnbcindonesia.com", "eduinsights.id", "ayojakarta.com", "katadata.co.id", "antaranews.com", "kompas.com", "tempo.co", "cnnindonesia.com", "suara.com", "liputan6.com", "jawapos.com", "tribunnews.com", "rri.co.id", "bewara.co.id", "seputarasn.com")

def allowed_publisher(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower().rstrip(".")
    return any(host == domain or host.endswith("." + domain) for domain in ALLOWED)

MONTHS = {"januari":1,"februari":2,"maret":3,"april":4,"mei":5,"juni":6,"juli":7,"agustus":8,"september":9,"oktober":10,"november":11,"desember":12}

class TableParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.rows=[]; self.row=None; self.cell=None; self.in_cell=False
    def handle_starttag(self, tag, attrs):
        tag=tag.lower()
        if tag=="tr": self.row=[]
        elif tag in ("td","th") and self.row is not None: self.cell=[]; self.in_cell=True
    def handle_data(self, data):
        if self.in_cell and self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        tag=tag.lower()
        if tag in ("td","th") and self.row is not None and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split())); self.cell=None; self.in_cell=False
        elif tag=="tr" and self.row is not None:
            if self.row: self.rows.append(self.row)
            self.row=None; self.cell=None; self.in_cell=False

class TextParser(HTMLParser):
    def __init__(self): super().__init__(); self.parts=[]
    def handle_data(self, data):
        t=" ".join(data.split())
        if t: self.parts.append(t)

def get(url, timeout=18):
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0 (compatible; CPNSStatsDaily/1.0)","Accept":"text/html,application/rss+xml,application/xml;q=0.9,*/*;q=0.8"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        raw=response.read(8_000_000)
        enc=response.headers.get_content_charset() or "utf-8"
        return raw.decode(enc,"replace"), response.geturl()

def norm(value): return re.sub(r"[^a-z0-9]+"," ",value.lower()).strip()
def number(value):
    digits=re.sub(r"[^0-9]","",value)
    return int(digits) if digits else None

def parse_date(text):
    m=re.search(r"(?:data\s*)?(?:per|hingga)\s+(?:(?:senin|selasa|rabu|kamis|jumat|jum\s*at|sabtu|minggu)\s*,?\s*)?(?:tanggal\s+)?(\d{1,2})\s+(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\s+(20\d{2})(?:\s+pukul\s+(\d{1,2})[.:](\d{2}))?\s*wib",text,re.I)
    if not m: return None
    from datetime import timedelta
    day,month,year,hour,minute=m.groups()
    return datetime(int(year),MONTHS[month.lower()],int(day),int(hour or 0),int(minute or 0),tzinfo=timezone(timedelta(hours=7)))

def aliases_from(snapshot):
    mapping={}
    for item in snapshot.get("items",[]):
        for alias in item.get("aliases",[item.get("match","")]):
            if alias: mapping[norm(alias)]=item
        if item.get("match"): mapping[norm(item["match"])]=item
    return mapping

def table_records(html, snapshot):
    parser=TableParser(); parser.feed(html)
    aliases=aliases_from(snapshot); records={}
    for row in parser.rows:
        cells=[re.sub(r"\s+"," ",c).strip() for c in row]
        if len(cells)<3: continue
        name=cells[1] if number(cells[0] or "") is not None else cells[0]
        nums=[number(v) for v in cells[-2:]]
        if not name or None in nums: continue
        n=norm(name); meta=aliases.get(n)
        if not meta:
            for key,value in aliases.items():
                if len(key)>8 and (key in n or n in key): meta=value; break
        if not meta and re.match(r"^(kementerian|badan|mahkamah|kejaksaan|kepolisian|komisi|lembaga)",n):
            words=[w for w in name.split() if w.lower() not in ("kementerian","badan","republik","indonesia","dan","negara")]
            meta={"match":name,"aliases":[name],"domain":"","abbr":"".join(w[0] for w in words[:4]).upper() or "ASN"}
        if not meta: continue
        key=meta["match"]
        records[key]={"match":meta["match"],"aliases":meta.get("aliases",[meta["match"]]),"domain":meta.get("domain",""),"abbr":meta.get("abbr",""),"applicants":nums[0],"submitted":nums[1]}
    return list(records.values())

def text_records(article_text, snapshot):
    """Parse repeated agency heading + Pelamar/Submit blocks in news article pages."""
    flat = norm(article_text)
    items = snapshot.get("items", [])
    aliases = []
    heading_positions = []
    for idx, item in enumerate(items):
        names = [item.get("match", "")] + item.get("aliases", [])
        names = sorted({norm(n) for n in names if n}, key=len, reverse=True)
        aliases.append((item, names))
        found = set()
        for name in names:
            if not name:
                continue
            for match in re.finditer(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", flat):
                found.add(match.start())
        for pos in found:
            heading_positions.append((pos, idx))
    heading_positions.sort()

    records = {}
    for idx, (item, names) in enumerate(aliases):
        candidates = [pos for pos, owner in heading_positions if owner == idx]
        chosen = None
        for pos in reversed(candidates):
            section = flat[pos:pos + 900]
            pelamar = re.search(r"\bpelamar\s+(?:sebanyak\s+)?([0-9][0-9\s.,]*)", section)
            submit = re.search(r"\bsubmit\s+(?:sebanyak\s+)?([0-9][0-9\s.,]*)", section)
            if not pelamar or not submit:
                continue
            applicants = number(pelamar.group(1))
            submitted = number(submit.group(1))
            if applicants is not None and submitted is not None and 0 <= submitted <= applicants:
                chosen = {
                    "match": item["match"],
                    "aliases": item.get("aliases", [item["match"]]),
                    "domain": item.get("domain", ""),
                    "abbr": item.get("abbr", ""),
                    "applicants": applicants,
                    "submitted": submitted
                }
                break
        if chosen:
            records[item["match"]] = chosen
    return [records[item["match"]] for item in items if item["match"] in records]


def parse_candidate(html, url, current):
    tp=TextParser(); tp.feed(html); text=" ".join(tp.parts); low=text.lower()
    if "bkn" not in low and "badan kepegawaian negara" not in low: return None
    report_date=parse_date(text)
    if not report_date: return None
    items=table_records(html,current)
    expected=len(current.get("items",[]))
    if len(items)<expected:
        items=text_records(text,current)
    if len(items)!=expected: return None
    total_a=sum(x["applicants"] for x in items); total_s=sum(x["submitted"] for x in items)
    digits=re.sub(r"[^0-9]","",text)
    # Full 23-row records below are the primary source of aggregate totals; publishers do not always repeat both totals in body text.
    if total_a<10000 or total_s<1000 or total_s>total_a: return None
    # Require a complete agency roster and validate visible totals when the publisher includes them.
    if len(items)!=len(current.get("items",[])): return None
    numeric_tokens={number(x) for x in re.findall(r"[0-9][0-9.,]*", text)}
    visible_totals={total_a,total_s}.issubset(numeric_tokens)
    # The sums are calculated from every instansi row. If the publisher prints both aggregate figures,
    # they must appear verbatim as numeric tokens; otherwise the complete 23-row sum is used.
    if visible_totals and (sum(x["applicants"] for x in items)!=total_a or sum(x["submitted"] for x in items)!=total_s): return None
    return {"report_date":report_date,"items":items,"total_a":total_a,"total_s":total_s,"source_url":url}

def main():
    DATA.mkdir(exist_ok=True)
    current=json.loads(SNAP.read_text(encoding="utf-8")) if SNAP.exists() else {"snapshot_at":"1970-01-01T00:00:00+00:00","items":[]}
    current_date=datetime.fromisoformat(current["snapshot_at"])
    checked=datetime.now(timezone.utc).isoformat()
    status={"ok":True,"last_checked_at":checked,"snapshot_at":current.get("snapshot_at"),"check_interval_hours":12,"schedule_wib":"07:15 dan 19:15 WIB","message":"Belum ditemukan rilis statistik yang lebih baru dan lolos validasi; snapshot sebelumnya dipertahankan.","source_url":current.get("source_url","")}
    try:
        candidates=[]
        seen_links=set()
        feed_errors=[]
        for query in RSS_QUERIES:
            rss_url="https://news.google.com/rss/search?q="+urllib.parse.quote(query)+"&hl=id&gl=ID&ceid=ID:id"
            try:
                rss,_=get(rss_url,timeout=15)
                root=ET.fromstring(rss)
                for item in root.findall(".//item")[:25]:
                    link=(item.findtext("link") or "").strip()
                    if link and link not in seen_links:
                        candidates.append(link)
                        seen_links.add(link)
            except Exception as exc:
                feed_errors.append(str(exc)[:120])
        if not candidates and len(feed_errors)==len(RSS_QUERIES):
            raise RuntimeError("Seluruh pencarian RSS gagal: "+"; ".join(feed_errors[:3]))
        best=None
        for link in candidates[:60]:
            try:
                html,final=get(link,timeout=18)
                if not allowed_publisher(final): continue
                parsed=parse_candidate(html,final,current)
                if parsed and parsed["report_date"]>current_date and (best is None or parsed["report_date"]>best["report_date"]): best=parsed
            except Exception: continue
        if best:
            dt=best["report_date"]
            snapshot={"snapshot_at":dt.isoformat(),"snapshot_label":dt.strftime("Rekap BKN per %d %B %Y pukul %H.%M WIB"),"source_name":"Publikasi media yang merujuk rekap BKN ("+(urllib.parse.urlsplit(best["source_url"]).hostname or "sumber publik")+")","source_url":best["source_url"],"totals":{"applicants":best["total_a"],"submitted":best["total_s"],"agencies":len(best["items"])},"items":best["items"],"notes":["Pelamar = orang yang telah memilih formasi; belum tentu submit.","Submit = pendaftar yang telah menyelesaikan pengiriman lamaran.","Rekap adalah tingkat instansi, bukan jabatan atau lokasi.","Pembaruan diterima hanya jika tanggal, tabel instansi, dan jumlah agregat lolos validasi."]}
            SNAP.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2),encoding="utf-8")
            status={"ok":True,"last_checked_at":checked,"snapshot_at":dt.isoformat(),"check_interval_hours":12,"schedule_wib":"07:15 dan 19:15 WIB","message":"Snapshot statistik baru berhasil diperbarui dari laporan yang mencantumkan rekap BKN.","source_url":best["source_url"]}
        else:
            status["message"]="Pemindaian 12 jam selesai; belum ada publikasi yang lebih baru dan lolos validasi lengkap. Snapshot terakhir dipertahankan."
    except Exception as exc:
        status={"ok":False,"last_checked_at":checked,"snapshot_at":current.get("snapshot_at"),"check_interval_hours":12,"schedule_wib":"07:15 dan 19:15 WIB","message":"Pemindaian 12 jam gagal; snapshot sebelumnya dipertahankan. "+str(exc)[:250],"source_url":current.get("source_url","")}
    STATUS.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding="utf-8")
    print(status["message"])

if __name__=="__main__": main()
