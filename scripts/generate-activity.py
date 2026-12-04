"""Generate self-hosted, public-only GitHub statistics in two themes."""
import os
import json
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = "OscarLTC"
BASE = "https://api.github.com"
TOKEN = os.environ.get("GITHUB_TOKEN", "")

def get(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "monochrome-profile", "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = "Bearer " + TOKEN
    with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=headers), timeout=30) as response:
        return json.load(response)

def contribution_days():
    # GitHub's GraphQL calendar reflects the token's visibility. Never use a
    # personal token here; restricted/private counts are not requested.
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
      }
    }"""
    if not TOKEN:
        return None
    request = urllib.request.Request(BASE + "/graphql",
        data=json.dumps({"query": query, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json", "User-Agent": "monochrome-profile"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
        if data.get("errors"):
            return None
        return data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    except (OSError, ValueError, KeyError, TypeError):
        return None

def collect():
    profile = get("/users/" + USER)
    repos = []
    page = 1
    while True:
        batch = get(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r["private"] and r["owner"]["login"].lower() == USER.lower())
        if len(batch) < 100:
            break
        page += 1
    originals = [r for r in repos if not r["fork"]]
    languages = Counter(r["language"] for r in originals if r["language"])
    return [len(repos), sum(r["stargazers_count"] for r in repos), sum(r["forks_count"] for r in repos), profile["followers"]], languages

def render(theme, metrics=None, languages=None, weeks=None):
    dark = theme == "dark"
    bg, fg, muted, border, track = ("#181818","#fafafa","#a3a3a3","#383838","#303030") if dark else ("#f5f5f5","#171717","#525252","#d4d4d4","#dedede")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="460" viewBox="0 0 960 460" role="img"><title>Public GitHub activity</title><rect x=".5" y=".5" width="959" height="459" rx="12" fill="{bg}" stroke="{border}"/>']
    def text(x,y,value,size=16,color=fg,weight=400):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial,Helvetica,sans-serif" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')
    text(24,31,"PUBLIC GITHUB / REPOSITORY SNAPSHOT",12,muted,600)
    for i,label in enumerate(["Public repos","Stars received","Forks received","Followers"]):
        x=24+i*234
        text(x,86,format(metrics[i],",") if metrics is not None else "—",36,fg,700)
        text(x,111,label,15,muted)
        if i<3:
            parts.append(f'<path d="M{x+210} 48v66" stroke="{border}"/>')
    parts.append(f'<path d="M24 132H936" stroke="{border}"/>')
    text(24,161,"Contribution activity",20,fg,700)
    text(24,183,"Last year · GitHub calendar visibility",13,muted)
    if weeks:
        from datetime import date
        palette = ["#303030","#505050","#777777","#aaaaaa","#eeeeee"] if dark else ["#dedede","#bcbcbc","#888888","#555555","#222222"]
        for i,week in enumerate(weeks[-54:]):
            for day in week["contributionDays"]:
                n=day["contributionCount"]
                level=0 if n==0 else 1 if n<=2 else 2 if n<=5 else 3 if n<=10 else 4
                row=(date.fromisoformat(day["date"]).weekday()+1)%7
                parts.append(f'<rect x="{24+i*17}" y="{194+row*12}" width="13" height="9" rx="2" fill="{palette[level]}"><title>{day["date"]}: {n} contributions</title></rect>')
    else:
        text(24,227,"Calendar unavailable · view native GitHub activity below",15,muted)
    parts.append(f'<path d="M24 288H936" stroke="{border}"/>')
    text(24,316,"Primary languages",20,fg,700)
    text(24,337,"By count of public, non-fork repositories",13,muted)
    if languages:
        total=sum(languages.values())
        for i,(name,count) in enumerate(languages.most_common(5)):
            y=365+i*15
            text(24,y,name,13)
            parts.append(f'<rect x="190" y="{y-10}" width="610" height="8" rx="4" fill="{track}"/><rect x="190" y="{y-10}" width="{610*count/total:.2f}" height="8" rx="4" fill="{muted}"/>')
            text(822,y,f"{count} repos",13,muted)
    else:
        text(24,365,"Awaiting first automated refresh" if metrics is None else "No language data available",15,muted)
    text(24,450,"Updated " + datetime.now(timezone.utc).date().isoformat() + " UTC · repository metrics public" if metrics is not None else "Initial snapshot pending · no estimated values",11,muted)
    parts.append("</svg>")
    return "".join(parts) + "\n"

if __name__ == "__main__":
    metrics,languages=collect()
    weeks=contribution_days()
    folder=Path("assets")
    folder.mkdir(exist_ok=True)
    for theme in ("light","dark"):
        (folder / f"activity-{theme}.svg").write_text(render(theme,metrics,languages,weeks),encoding="utf-8")
