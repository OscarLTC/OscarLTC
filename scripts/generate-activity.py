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

def render(theme, metrics=None, languages=None):
    dark = theme == "dark"
    bg, fg, muted, border, track = ("#181818","#fafafa","#a3a3a3","#383838","#303030") if dark else ("#f5f5f5","#171717","#525252","#d4d4d4","#dedede")
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="326" viewBox="0 0 960 326" role="img"><title>Public GitHub activity</title><rect x=".5" y=".5" width="959" height="325" rx="12" fill="{bg}" stroke="{border}"/>']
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
    text(24,161,"Primary languages",20,fg,700)
    text(24,183,"By count of public, non-fork repositories",13,muted)
    if languages:
        total=sum(languages.values())
        for i,(name,count) in enumerate(languages.most_common(5)):
            y=212+i*19
            text(24,y,name,13)
            parts.append(f'<rect x="190" y="{y-10}" width="610" height="8" rx="4" fill="{track}"/><rect x="190" y="{y-10}" width="{610*count/total:.2f}" height="8" rx="4" fill="{muted}"/>')
            text(822,y,f"{count} repos",13,muted)
    else:
        text(24,222,"Awaiting first automated refresh" if metrics is None else "No language data available",15,muted)
    text(24,315,"Updated " + datetime.now(timezone.utc).date().isoformat() + " UTC · public data only" if metrics is not None else "Initial snapshot pending · no estimated values",11,muted)
    parts.append("</svg>")
    return "".join(parts) + "\n"

if __name__ == "__main__":
    metrics,languages=collect()
    folder=Path("assets")
    folder.mkdir(exist_ok=True)
    for theme in ("light","dark"):
        (folder / f"activity-{theme}.svg").write_text(render(theme,metrics,languages),encoding="utf-8")
