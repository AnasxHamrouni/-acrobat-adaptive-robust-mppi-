"""Scan public job sources for fresh robotics / simulation / CAD / control roles.

Usage: python3 scan_jobs.py OUT.json [MAX_AGE_DAYS]
Only public APIs, feeds and pages are read, with a plain script user agent.
Sources that refuse a request are reported in "errors" and skipped, never retried.
"""
import concurrent.futures as cf
import datetime as dt
import html
import json
import re
import sys
import urllib.parse
import urllib.request

OUT = sys.argv[1]
MAXAGE = int(sys.argv[2]) if len(sys.argv) > 2 else 5
TODAY = dt.date.today()
UA = {"User-Agent": "job-scan-script/1.0"}

KW = re.compile(r"robot|mujoco|isaac|gazebo|ros ?2|\bros\b|simulat|physics|\bcad\b|solidworks|siemens nx|"
                r"mechanical (design|engineer)|mechatron|control(s)? (engineer|system)|motion planning|kinematic|"
                r"dynamics|\bmpc\b|embedded|perception|computer vision|autonom|drone|\buav\b|jetson|actuator|"
                r"robotique|conception m[ée]canique|automati|syst[èe]mes embarqu|m[ée]catroni", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?|staff|principal|lead|head of|director|manager|vp|chef|responsable|directeur)\b", re.I)
REMOTE = re.compile(r"remote|anywhere|worldwide|distributed|t[ée]l[ée]travail", re.I)
US_ONLY = re.compile(r"us only|usa only|united states only|u\.s\. only|eligib\w* to work in the u\.?s|"
                     r"must be (based|located) in the (us|u\.s\.|united states)", re.I)

rows, errors = [], []


def get(url):
    url = urllib.parse.quote(url, safe=":/?&=%#+,;@")
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def age(value):
    if value in (None, ""):
        return None
    try:
        if isinstance(value, (int, float)):
            d = dt.datetime.fromtimestamp(value / 1000 if value > 1e11 else value, dt.timezone.utc).date()
        else:
            m = re.search(r"\d{4}-\d{2}-\d{2}", value)
            d = dt.date.fromisoformat(m.group(0)) if m else dt.datetime.strptime(value[5:16], "%d %b %Y").date()
        return (TODAY - d).days
    except Exception:
        return None


STRONG = re.compile(r"robot|mujoco|isaac sim|isaac lab|gazebo|\bros ?2\b|\bros\b|solidworks|siemens nx|urdf|"
                    r"catia|creo|motion control|robotique|m[ée]catroni", re.I)
LOC_RESTRICTED = re.compile(r"\b(us|usa|u\.s\.|uk|canada|united states)\b.*\b(only|remote)\b|united states|\b[A-Z]{2}\b,? (usa|us)$", re.I)


def add(src, company, title, loc, date, url, text="", force=False, title_only=True):
    a = age(date)
    if a is None or a > MAXAGE:
        return
    blob = f"{title} {text[:5000]}"
    # Title must name the field, or the description must name a robotics tool or term.
    if not force and not (KW.search(title) or STRONG.search(text[:5000] if title_only else blob)):
        return
    rows.append(dict(src=src, company=company or "", title=html.unescape(title).strip(),
                     location=(loc or "").strip()[:100], age_days=a, url=url,
                     senior=bool(SENIOR.search(title)), remote=bool(REMOTE.search(f"{loc} {title} {text[:3000]}")),
                     us_only=bool(US_ONLY.search(blob) or LOC_RESTRICTED.search(loc or ""))))


GREENHOUSE = ("agilityrobotics apptronik astranis auterion divergent figure helsing isaraerospace kodiak "
              "locusrobotics motional nuro ocadogroup rocketlab torcrobotics waymo").split()
ASHBY = ("1x bedrock-robotics carbon-robotics cobot dyna-robotics fourier foxglove gecko-robotics generalist genesis "
         "humanoid machina-labs mercor odyssey persona physicalintelligence reflexrobotics rerun robco saronic "
         "sereact skydio the-exploration-company worldlabs").split()
LEVER = "anybotics field-ai mimic zoox".split()


def greenhouse(c):
    for j in json.loads(get(f"https://boards-api.greenhouse.io/v1/boards/{c}/jobs")).get("jobs", []):
        add("greenhouse", c, j["title"], (j.get("location") or {}).get("name"),
            j.get("first_published") or j.get("updated_at"), j["absolute_url"])


def ashby(c):
    for j in json.loads(get(f"https://api.ashbyhq.com/posting-api/job-board/{c}")).get("jobs", []):
        add("ashby", c, j["title"], (j.get("location") or "") + (" (remote)" if j.get("isRemote") else ""),
            j.get("publishedAt"), j.get("jobUrl"), j.get("descriptionPlain") or "")


def lever(c):
    for j in json.loads(get(f"https://api.lever.co/v0/postings/{c}?mode=json")):
        add("lever", c, j["text"], f"{(j.get('categories') or {}).get('location', '')} {j.get('workplaceType', '')}",
            j.get("createdAt"), j["hostedUrl"], j.get("descriptionPlain", ""))


def remoteok():
    for j in json.loads(get("https://remoteok.com/api"))[1:]:
        add("remoteok", j.get("company"), j.get("position", ""), j.get("location") or "Remote", j.get("date"),
            j.get("url"), " ".join(j.get("tags", [])) + " " + re.sub("<[^>]+>", " ", j.get("description", "")))


def weworkremotely():
    for it in re.findall(r"<item>(.*?)</item>", get("https://weworkremotely.com/remote-jobs.rss"), re.S):
        g = lambda t: (re.search(rf"<{t}>(.*?)</{t}>", it, re.S) or [None, ""])[1]
        add("weworkremotely", "", re.sub(r"<!\[CDATA\[|\]\]>", "", g("title")), g("region"), g("pubDate"), g("link"),
            html.unescape(g("description")))


def ros_discourse():
    for page in range(3):
        for t in json.loads(get(f"https://discourse.openrobotics.org/c/jobs/15.json?page={page}"))["topic_list"]["topics"]:
            if not t.get("pinned"):
                add("ros-discourse", "", t["title"], "", t.get("created_at"),
                    f"https://discourse.openrobotics.org/t/{t['slug']}/{t['id']}", force=True)


def micro1():
    urls = re.findall(r"<loc>([^<]+/post/[^<]+)</loc>", get("https://jobs.micro1.ai/sitemap.xml"))

    def one(u):
        x = get(u)
        status = (re.search(r'\\"job_status\\":\\"([a-z]*)', x) or [0, ""])[1]
        if status != "open":
            return
        title = (re.search(r"<title>([^<|]*)", x) or [0, ""])[1]
        m = re.search(r'"description":"(.*?)","', x.replace('\\"', '"'))
        desc = re.sub(r"\\n|\s+", " ", html.unescape(re.sub(r"\\u003c.*?\\u003e|<[^>]+>", " ", m.group(1)))) if m else ""
        add("micro1", "micro1", title, "remote (check country list)", (re.search(r'datePosted\\":\\"([^\\]*)', x) or [0, ""])[1],
            u, desc)

    with cf.ThreadPoolExecutor(6) as ex:
        for f in [ex.submit(one, u) for u in urls]:
            try:
                f.result()
            except Exception as e:
                errors.append(f"micro1 post: {str(e)[:60]}")


def tanitjobs():
    # Search cards carry no date: keep cards whose title matches the field, then read
    # "datePosted" from each job page's schema.org data.
    cards = {}
    for q in ["robotique", "solidworks", "ingenieur mecanique", "conception mecanique", "simulation",
              "systemes embarques", "automatisme", "vision", "mecatronique", "catia"]:
        x = get("https://www.tanitjobs.com/jobs/?keywords%5Ball_words%5D=" + urllib.parse.quote(q))
        for card in re.split(r'<div class="sj-job-card', x)[1:]:
            link = re.search(r'href="(https://www\.tanitjobs\.com/job/(\d+)/[^"]*)"', card)
            if not link or link.group(2) in cards:
                continue
            title = html.unescape(re.sub(r"\s+", " ", (re.search(r'sj-card-title">\s*<a[^>]*>(.*?)</a>', card, re.S) or [0, ""])[1]).strip())
            company = re.sub(r"\s+", " ", re.sub("<[^>]+>|&middot;.*", " ", (re.search(r'sj-card-company">(.*?)</div>', card, re.S) or [0, ""])[1])).strip()
            if KW.search(title):
                cards[link.group(2)] = (link.group(1), title, company)

    def one(item):
        url, title, company = item
        posted = (re.search(r'"datePosted":"([^"]+)"', get(url)) or [0, None])[1]
        add("tanitjobs", company[:60], title, "Tunisia", posted, urllib.parse.unquote(url), force=True)

    with cf.ThreadPoolExecutor(4) as ex:
        for f in [ex.submit(one, v) for v in cards.values()]:
            try:
                f.result()
            except Exception as e:
                errors.append(f"tanitjobs job: {str(e)[:60]}")


TASKS = ([(greenhouse, c) for c in GREENHOUSE] + [(ashby, c) for c in ASHBY] + [(lever, c) for c in LEVER]
         + [(f, None) for f in (remoteok, weworkremotely, ros_discourse, micro1, tanitjobs)])


def run(task):
    f, c = task
    try:
        f(c) if c else f()
    except Exception as e:
        errors.append(f"{f.__name__} {c or ''}: {str(e)[:90]}")


with cf.ThreadPoolExecutor(8) as ex:
    list(ex.map(run, TASKS))

# Keep what a junior based in Tunisia could plausibly get: not senior, not US-only,
# and remote, or from a source that is relevant by itself (Tunisia, ROS jobs forum, micro1).
keep = [r for r in rows if not r["senior"] and not r["us_only"]
        and (r["remote"] or r["src"] in ("tanitjobs", "ros-discourse", "micro1"))]
keep.sort(key=lambda r: (r["age_days"], r["src"]))
json.dump(dict(date=TODAY.isoformat(), max_age_days=MAXAGE, candidates=keep, all_matches=len(rows), errors=errors),
          open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"{len(rows)} keyword matches within {MAXAGE} days, {len(keep)} candidates, {len(errors)} errors")
for r in keep:
    print(f"- [{r['src']}] {r['title'][:90]} | {r['company']} | {r['location'][:40]} | {r['age_days']}d | {r['url']}")
for e in errors:
    print("ERROR", e)
