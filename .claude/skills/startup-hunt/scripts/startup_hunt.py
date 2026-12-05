#!/usr/bin/env python3
"""Find remote, worldwide-eligible roles at startups that fit Anas's profile.

Sources (all public, read-only, no login):
  * Y Combinator companies that are hiring (yc-oss dataset on GitHub), robotics/hardware/sim subset
  * a curated startup list (companies.txt)
  * each company's public job board API: Ashby, Greenhouse, Lever (US and EU), Workable
  * Hacker News "Who is hiring?" threads (last two months)
  * Himalayas remote-jobs search (worldwide filter)
  * Remotive and Jobicy remote-job APIs, web3.career listing pages (crypto-native companies)

Usage:  python3 startup_hunt.py OUT_DIR [--no-yc] [--no-hn] [--no-himalayas] [--no-boards] [--boards-only]
Writes OUT_DIR/hunt.json (every kept job with score and flags) and OUT_DIR/hunt.md (ranked table).
"""
import concurrent.futures as cf
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

UA = "job-scan-script/1.0"
HERE = os.path.dirname(os.path.abspath(__file__))


def get_json(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    except Exception:
        return None


def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


# ---------------------------------------------------------------- relevance ---------------
TITLE_POS = [
    (r"robot", 4), (r"simulat", 4), (r"mujoco|isaac|gazebo", 4), (r"control", 3), (r"mechatron", 4),
    (r"mechanical|\bcad\b|design engineer", 3), (r"embodied|physical ai|manipulat|humanoid|locomotion", 3),
    (r"\bros\b|autonomy|perception|computer vision|\bcv\b", 2), (r"hardware|embedded|firmware|actuator", 2),
    (r"physics|dynamics|kinematic", 3), (r"research engineer|applied scientist|ml engineer", 1),
    (r"intern|junior|graduate|entry|new grad|associate", 3), (r"contract|freelance|part[- ]time|contractor", 3),
    (r"ai trainer|expert|annotat|evaluat|data collect|teleop", 1), (r"python|c\+\+", 1),
]
TITLE_NEG = [
    (r"\b(senior|sr\.?|staff|principal|lead|head|director|manager|vp|chief|founding)\b", -12),
    (r"sales|account exec|marketing|recruit|talent|finance|legal|counsel|people|hr\b|payroll|customer success|"
     r"business development|partnership|growth|copywrit|designer \(brand|brand|office|executive assistant", -20),
]
DESC_POS = [
    (r"mujoco", 4), (r"isaac sim|isaac lab", 3), (r"gazebo", 2), (r"ros ?2", 2), (r"solidworks|siemens nx|\bnx\b", 3),
    (r"urdf|mjcf|sdf\b|usd\b", 3), (r"system identification|parameter identification|sim[- ]to[- ]real|sim2real", 4),
    (r"\bmpc\b|mppi|model predictive|optimal control|\blqr\b", 3), (r"jetson|tensorrt", 2), (r"yolo|pose estimation", 1),
    (r"3d print", 1), (r"can[- ]?bus|canopen|\bspi\b|encoder", 1), (r"reinforcement learning", 1),
]

# ---------------------------------------------------------------- location ---------------
LOC_OK = re.compile(r"worldwide|anywhere|global|international|emea|europe|\beu\b|africa|mena|middle east|tunisia|"
                    r"north africa|cet\b|cest\b|utc ?\+ ?[0-3]\b|gmt ?\+ ?[0-3]\b|remote[- ]first|timezone", re.I)
LOC_BAD = re.compile(r"\b(us|usa|u\.s\.|united states|canada|north america|americas|latam|latin america|"
                     r"india|apac|australia|brazil|mexico|philippines|japan|china|singapore|korea|taiwan|taipei|"
                     r"chengdu|shanghai|shenzhen|beijing|tokyo|seoul|bangalore|israel|herzliya|tel aviv|"
                     r"san francisco|sf|bay area|new york|ny|nyc|boston|seattle|austin|denver|pittsburgh|"
                     r"los angeles|la|san diego|mountain view|palo alto|fremont|oregon|ohio|columbus|texas|"
                     r"california|ca|massachusetts|ma|washington|wa|colorado|co|michigan|toronto|vancouver|"
                     r"montreal|waterloo|on|bc)\b"
                     r"(?![^()]*europe)", re.I)
DESC_BAD = re.compile(
    r"(must|need to|required to) (be )?(located|based|reside|live) in (the )?(us|u\.s\.|united states|usa|canada|north america)|"
    r"authori[sz]ed to work in the (us|u\.s\.|united states)|us citizen|u\.s\. citizen|security clearance|itar|"
    r"us[- ]based (only|candidates)|within the (us|united states|u\.s\.)|remote \(us\)|remote - us|remote, us\b|"
    r"pst|pacific time|est hours|eastern time", re.I)
DESC_GOOD = re.compile(r"work from anywhere|fully remote|remote[- ]first|distributed team|async|any time ?zone|"
                       r"contractor|deel|remote\.com|oyster|worldwide|global team|paid in (usdc|crypto|stablecoin)|"
                       r"usdc|stablecoin|crypto", re.I)


def classify_location(loc_text, remote_flag, desc):
    """Return (verdict, note). verdict in {'world', 'eu', 'check', 'no'}."""
    lt = (loc_text or "").strip()
    d = desc or ""
    remoteish = remote_flag or bool(re.search(r"remote|anywhere|worldwide|distributed", lt, re.I))
    if not remoteish:
        if re.search(r"tunis|tunisia|sfax|sousse", lt, re.I):
            return "world", "on-site Tunisia"
        return "no", "on-site/hybrid"
    if DESC_BAD.search(d):
        m = DESC_BAD.search(d).group(0)
        return "no", f"description restricts location ({m})"
    if re.search(r"worldwide|anywhere|global", lt, re.I):
        return "world", "remote worldwide"
    if re.search(r"emea|africa|mena|tunisia|middle east", lt, re.I):
        return "world", "remote EMEA/Africa"
    if re.search(r"europe|\beu\b|european|cet|cest|utc ?\+ ?[0-3]\b|gmt", lt, re.I):
        return "eu", "remote Europe (check: contractor or EOR possible?)"
    # a European city plus remote flag
    if re.search(r"london|paris|berlin|munich|zurich|amsterdam|stockholm|lisbon|madrid|barcelona|milan|warsaw|"
                 r"prague|vienna|dublin|copenhagen|oslo|helsinki|brussels|lausanne|geneva|lyon|toulouse|"
                 r"grenoble|montpellier|bordeaux|lille|nantes|cambridge, uk|oxford|edinburgh|tallinn|riga|"
                 r"stuttgart|hamburg|tampere|uk\b|united kingdom|germany|france|spain|switzerland|netherlands", lt, re.I):
        return "eu", f"remote, anchored in {lt}"
    items = [x.strip() for x in re.split(r"[;|/]", lt) if x.strip()]
    if any(re.fullmatch(r"(fully )?remote( \(?(global|worldwide|anywhere)\)?)?", x, re.I) for x in items):
        return "check", f"one location is plain 'Remote' ({lt[:60]})" + ("; description mentions contractor/worldwide" if DESC_GOOD.search(d) else "")
    if LOC_BAD.search(lt):
        return "no", f"remote limited to {lt}"
    if re.search(r"^remote$|^remote[ ,(-]*$", lt, re.I) or lt == "":
        return "check", "remote, country not stated" + ("; description mentions contractor/worldwide" if DESC_GOOD.search(d) else "")
    return "check", f"remote, location '{lt}'"


def score(title, desc):
    s = 0
    for pat, w in TITLE_POS:
        if re.search(pat, title, re.I):
            s += w
    for pat, w in TITLE_NEG:
        if re.search(pat, title, re.I):
            s += w
    hits = []
    for pat, w in DESC_POS:
        if re.search(pat, desc or "", re.I):
            s += w
            hits.append(re.search(pat, desc, re.I).group(0))
    yrs = re.findall(r"(\d{1,2})\+? ?(?:-|to)? ?\d{0,2}\+? years", desc or "", re.I)
    if yrs:
        mx = max(int(y) for y in yrs)
        if mx >= 5:
            s -= 8
        elif mx >= 3:
            s -= 3
    return s, sorted(set(h.lower() for h in hits)), (max(int(y) for y in yrs) if yrs else None)


# ---------------------------------------------------------------- job boards ---------------
def ashby(slug):
    d = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{slug}?includeCompensation=true")
    if not d or "jobs" not in d:
        return []
    out = []
    for j in d["jobs"]:
        locs = [j.get("location") or ""] + [x.get("location", "") for x in j.get("secondaryLocations") or []]
        out.append(dict(title=j.get("title", ""), location="; ".join(l for l in locs if l),
                        remote=bool(j.get("isRemote")) or j.get("workplaceType") == "Remote",
                        url=j.get("jobUrl") or j.get("applyUrl"), posted=(j.get("publishedAt") or "")[:10],
                        desc=j.get("descriptionPlain") or strip_html(j.get("descriptionHtml")),
                        etype=j.get("employmentType", ""), pay=(j.get("compensation") or {}).get("compensationTierSummary", ""),
                        ats="ashby"))
    return out


def greenhouse(slug):
    d = get_json(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true")
    if not d or "jobs" not in d:
        return []
    out = []
    for j in d["jobs"]:
        loc = (j.get("location") or {}).get("name", "")
        desc = strip_html(html.unescape(j.get("content") or ""))
        out.append(dict(title=j.get("title", ""), location=loc, remote=bool(re.search(r"remote", loc, re.I)),
                        url=j.get("absolute_url"), posted=(j.get("updated_at") or "")[:10], desc=desc,
                        etype="", pay="", ats="greenhouse"))
    return out


def lever(slug):
    out = []
    for host in ("api.lever.co", "api.eu.lever.co"):
        d = get_json(f"https://{host}/v0/postings/{slug}?mode=json")
        if not isinstance(d, list):
            continue
        for j in d:
            cat = j.get("categories") or {}
            loc = "; ".join([cat.get("location") or ""] + (cat.get("allLocations") or []))
            desc = (j.get("descriptionPlain") or "") + " " + " ".join(
                strip_html(x.get("content", "")) for x in j.get("lists") or []) + " " + (j.get("additionalPlain") or "")
            out.append(dict(title=j.get("text", ""), location=loc,
                            remote=j.get("workplaceType") == "remote" or bool(re.search(r"remote", loc, re.I)),
                            url=j.get("hostedUrl"),
                            posted=time.strftime("%Y-%m-%d", time.gmtime((j.get("createdAt") or 0) / 1000)),
                            desc=desc, etype=cat.get("commitment", ""), pay="", ats="lever"))
        if out:
            break
    return out


def workable(slug):
    d = get_json(f"https://apply.workable.com/api/v1/widget/accounts/{slug}?details=true")
    if not d or "jobs" not in d:
        return []
    out = []
    for j in d["jobs"]:
        loc = ", ".join(x for x in [j.get("city"), j.get("state"), j.get("country")] if x)
        out.append(dict(title=j.get("title", ""), location=loc + (" (remote)" if j.get("telecommuting") else ""),
                        remote=bool(j.get("telecommuting")), url=j.get("url") or j.get("shortlink"),
                        posted=(j.get("published_on") or j.get("created_at") or "")[:10],
                        desc=strip_html(j.get("description", "")), etype=j.get("employment_type", ""), pay="",
                        ats="workable"))
    return out


def probe_company(name, slugs, group):
    for slug in slugs:
        for fn in (ashby, greenhouse, lever, workable):
            jobs = fn(slug)
            if jobs:
                for j in jobs:
                    j.update(company=name, group=group, source=f"{fn.__name__}:{slug}")
                return name, jobs
    return name, []


# ---------------------------------------------------------------- company lists ---------------
YC_KW = re.compile(r"robot|simulat|mujoco|drone|humanoid|manipulat|actuator|mechatron|embodied|teleop|isaac|"
                   r"exoskelet|physics|\bcad\b|mechanical|hardware design|autonomous vehicle|legged", re.I)


def yc_companies():
    d = get_json("https://raw.githubusercontent.com/yc-oss/api/main/companies/hiring.json", timeout=90) or []
    out = []
    for x in d:
        if x.get("status") != "Active":
            continue
        txt = " ".join([x.get("one_liner") or "", x.get("long_description") or "", " ".join(x.get("tags") or []),
                        x.get("subindustry") or ""])
        if not YC_KW.search(txt):
            continue
        dom = urllib.parse.urlparse(x.get("website") or "").netloc.replace("www.", "").split(".")[0]
        slugs = list(dict.fromkeys(s for s in [x["slug"], re.sub(r"[^a-z0-9]", "", x["name"].lower()), dom] if s))
        out.append((x["name"], slugs, "yc:" + (x.get("batch") or "")))
    return out


def curated():
    out = []
    for line in open(os.path.join(HERE, "companies.txt")):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        out.append((parts[0], [s.strip() for s in parts[1].split(",")], parts[2] if len(parts) > 2 else ""))
    return out


# ---------------------------------------------------------------- HN + Himalayas ---------------
HN_KW = re.compile(r"robot|simulat|mujoco|isaac|gazebo|\bros\b|controls? engineer|mechatron|mechanical|\bcad\b|"
                   r"embedded|firmware|hardware|physics|drone|humanoid|embodied|manipulat|actuator", re.I)
HN_BAD = re.compile(r"us[- ]only|usa only|us[- ]based|remote \(us|remote \(usa|remote, us\b|us remote|"
                    r"north america|us/canada|us or canada|americas only|us time ?zones?|must be in the us", re.I)


def hn():
    d = get_json("https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=8")
    ids = [h["objectID"] for h in (d or {}).get("hits", []) if "Who is hiring" in h.get("title", "")][:2]
    out = []
    for sid in ids:
        t = get_json(f"https://hn.algolia.com/api/v1/items/{sid}", timeout=90) or {}
        month = t.get("title", "")
        for c in t.get("children", []):
            text = strip_html(c.get("text") or "")
            if not text or "remote" not in text.lower() or not HN_KW.search(text):
                continue
            first = text.split(" ", 60)
            head = " ".join(first[:40])
            verdict = "no" if HN_BAD.search(text) else ("world" if re.search(r"worldwide|anywhere|global|emea|europe",
                                                                           text, re.I) else "check")
            s, hits, yrs = score(head, text)
            out.append(dict(company=head.split("|")[0][:60], title=head[:160], location="(see post)",
                            remote=True, url=f"https://news.ycombinator.com/item?id={c.get('id')}",
                            posted=(c.get("created_at") or "")[:10], desc=text, etype="", pay="", ats="hn",
                            group=month, source="hn", loc_verdict=verdict,
                            loc_note="HN post" + (" (US/NA restriction found)" if verdict == "no" else ""),
                            score=s + 1, hits=hits, years=yrs))
    return out


def himalayas(queries):
    out, seen = [], set()
    for q in queries:
        d = get_json(f"https://himalayas.app/jobs/api/search?q={urllib.parse.quote(q)}&worldwide=true") or {}
        for j in d.get("jobs", []):
            if j["guid"] in seen:
                continue
            seen.add(j["guid"])
            desc = strip_html(j.get("description", ""))
            s, hits, yrs = score(j.get("title", ""), desc)
            out.append(dict(company=j.get("companyName", ""), title=j.get("title", ""),
                            location="worldwide (Himalayas filter)", remote=True,
                            url=j.get("applicationLink"), posted=time.strftime("%Y-%m-%d", time.gmtime(int(j.get("pubDate") or 0))),
                            desc=desc, etype=j.get("employmentType", ""),
                            pay=f"{j.get('minSalary') or ''}-{j.get('maxSalary') or ''} {j.get('currency') or ''}".strip("- "),
                            ats="himalayas", group="himalayas", source=f"himalayas:{q}",
                            loc_verdict="world", loc_note="Himalayas: no location restriction",
                            score=s, hits=hits, years=yrs))
    return out


# ---------------------------------------------------------------- remote boards (Remotive, Jobicy, web3.career) ----
BOARD_TERMS = ["robotics", "simulation", "mechanical engineer", "cad", "embedded", "computer vision", "controls",
               "mechatronics", "physics", "hardware"]


def get_text(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return ""


def _mk(company, title, loc, url, posted, desc, etype, pay, src):
    verdict, note = classify_location(loc, True, desc)
    s, hits, yrs = score(title, desc)
    return dict(company=company, title=title, location=loc, remote=True, url=url, posted=posted, desc=desc,
                etype=etype, pay=pay, ats=src, group=src, source=src, loc_verdict=verdict, loc_note=note,
                score=s, hits=hits, years=yrs)


def remotive():
    out, seen = [], set()
    for q in BOARD_TERMS:
        d = get_json(f"https://remotive.com/api/remote-jobs?search={urllib.parse.quote(q)}") or {}
        for j in d.get("jobs", []):
            if j["id"] in seen:
                continue
            seen.add(j["id"])
            out.append(_mk(j.get("company_name", ""), j.get("title", ""), j.get("candidate_required_location", ""),
                           j.get("url"), (j.get("publication_date") or "")[:10], strip_html(j.get("description", "")),
                           j.get("job_type", ""), j.get("salary", ""), "remotive"))
    return out


def jobicy():
    out, seen = [], set()
    for q in ["robotics", "engineering", "python", "hardware", "cad", "simulation"]:
        d = get_json(f"https://jobicy.com/api/v2/remote-jobs?count=50&tag={urllib.parse.quote(q)}") or {}
        for j in d.get("jobs", []):
            if j["id"] in seen:
                continue
            seen.add(j["id"])
            out.append(_mk(j.get("companyName", ""), html.unescape(j.get("jobTitle", "")), j.get("jobGeo", ""),
                           j.get("url"), (j.get("pubDate") or "")[:10], strip_html(j.get("jobDescription", "")),
                           ",".join(j.get("jobType") or []), "", "jobicy"))
    return out


def web3career(max_age_days=60):
    out, seen = [], set()
    cutoff = time.strftime("%Y-%m-%d", time.gmtime(time.time() - max_age_days * 86400))
    for page in ["robotics-jobs", "hardware-jobs", "embedded-jobs", "computer-vision-jobs", "research-jobs",
                 "python+remote-jobs"]:
        x = get_text(f"https://web3.career/{page}")
        for r in re.findall(r'<tr[^>]*table_row[^>]*>(.*?)</tr>', x, re.S):
            href = re.search(r'href="(/[^"]+/\d+)"', r)
            title = re.search(r'<h2[^>]*>\s*(.*?)\s*</h2>', r, re.S)
            comp = re.search(r'<h3[^>]*>\s*(.*?)\s*</h3>', r, re.S)
            when = re.search(r'datetime="([0-9-]{10})', r)
            loc = " ".join(strip_html(m) for m in re.findall(r'job-location-mobile>(.*?)</span>\s*</div>', r, re.S))
            if not (href and title) or href.group(1) in seen:
                continue
            seen.add(href.group(1))
            posted = when.group(1) if when else ""
            if posted and posted < cutoff:
                continue
            out.append(_mk(strip_html(comp.group(1)) if comp else "", strip_html(title.group(1)),
                           re.sub(r"\s+", " ", loc.replace("📍", "")).strip() or "Remote",
                           "https://web3.career" + href.group(1), posted, "", "", "", "web3.career"))
    return out


# ---------------------------------------------------------------- main ---------------
def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out_dir, exist_ok=True)
    flags = set(sys.argv[2:])
    companies = [] if "--boards-only" in flags else curated()
    if "--no-yc" not in flags and "--boards-only" not in flags:
        have = {c[0].lower() for c in companies}
        companies += [c for c in yc_companies() if c[0].lower() not in have]
    print(f"probing {len(companies)} companies", file=sys.stderr)

    jobs, boards = [], {}
    with cf.ThreadPoolExecutor(max_workers=8) as ex:
        for name, js in ex.map(lambda c: probe_company(*c), companies):
            if js:
                boards[name] = js[0]["source"]
            jobs += js
    print(f"{len(boards)} boards found, {len(jobs)} jobs", file=sys.stderr)

    kept = []
    for j in jobs:
        verdict, note = classify_location(j["location"], j["remote"], j["desc"])
        s, hits, yrs = score(j["title"], j["desc"])
        j.update(loc_verdict=verdict, loc_note=note, score=s, hits=hits, years=yrs)
        if verdict != "no" and s >= 3:
            kept.append(j)
    if "--no-hn" not in flags:
        kept += [j for j in hn() if j["loc_verdict"] != "no" and j["score"] >= 3]
    if "--no-himalayas" not in flags:
        kept += [j for j in himalayas(["robotics", "simulation", "mechanical engineer", "controls engineer",
                                       "mujoco", "ros", "cad", "embedded", "physics", "hardware engineer",
                                       "computer vision", "mechatronics"]) if j["score"] >= 3]

    if "--no-boards" not in flags:
        for fn in (remotive, jobicy, web3career):
            kept += [j for j in fn() if j["loc_verdict"] != "no" and j["score"] >= 3]

    order = {"world": 0, "eu": 1, "check": 2}
    kept.sort(key=lambda j: (order.get(j["loc_verdict"], 3), -j["score"]))
    for j in kept:
        j["desc"] = j["desc"][:6000]
    json.dump(dict(boards=boards, jobs=kept), open(os.path.join(out_dir, "hunt.json"), "w"), indent=1)
    slim = [{k: (v[:1500] if k == "desc" else v) for k, v in j.items()} for j in jobs]
    json.dump(slim, open(os.path.join(out_dir, "all_jobs.json"), "w"))
    with open(os.path.join(out_dir, "hunt.md"), "w") as f:
        f.write("| loc | score | company | title | location note | posted | yrs | hits | url |\n|---|---|---|---|---|---|---|---|---|\n")
        for j in kept:
            f.write(f"| {j['loc_verdict']} | {j['score']} | {j['company']} | {j['title'][:80]} | {j['loc_note'][:60]} | "
                    f"{j['posted']} | {j['years'] or ''} | {', '.join(j['hits'])} | {j['url']} |\n")
    print(f"kept {len(kept)} jobs -> {out_dir}/hunt.md", file=sys.stderr)


if __name__ == "__main__":
    main()
