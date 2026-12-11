#!/usr/bin/env python3
"""
Clockify-tiimiraportti PDF-muodossa.

Hakee jokaisen tiimiläisen käyttämän ajan (käyttäjä -> projekti) ja luo PDF-raportin.

Asennus:   pip install requests reportlab python-dotenv
Käyttö:    luo .env-tiedosto, jossa rivi CLOCKIFY_API_KEY=oma_avain
           python clockify_raportti.py                      # edellinen kuukausi
           python clockify_raportti.py --start 2026-10-01 --end 2026-10-31
           python clockify_raportti.py --workspace <ID> --out raportti.pdf
           python clockify_raportti.py --per-user  # erillinen PDF jokaiselle
           python clockify_raportti.py --list-workspaces    # listaa työtilat
           python clockify_raportti.py --workspace "Nimi" --list-projects
           python clockify_raportti.py --list-projects      # listaa projektit
           python clockify_raportti.py --project "Verkkosivut"
           python clockify_raportti.py --project "Verkkosivut" --project "Ylläpito"
           python clockify_raportti.py --project "Verkkosivut" --all-time   # koko ajalta
           python clockify_raportti.py --choose             # valitse projektit listasta
"""
import argparse
import os
import re
import sys
import time
from datetime import date, datetime, timedelta

import requests
from dotenv import load_dotenv
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

API = "https://api.clockify.me/api/v1"
REPORTS_API = "https://reports.api.clockify.me/v1"


# ---------- Datan haku ----------

def get_workspaces(headers):
    r = requests.get(f"{API}/workspaces", headers=headers, timeout=30)
    r.raise_for_status()
    workspaces = r.json()
    if not workspaces:
        sys.exit("Työtiloja ei löytynyt.")
    return workspaces


def pick_workspace(workspaces, wanted=None):
    """Valitsee työtilan ID:n tai nimen perusteella. Oletus: ensimmäinen."""
    if wanted:
        for w in workspaces:
            if wanted == w["id"] or wanted.lower() == w["name"].lower():
                return w["id"], w["name"]
        names = ", ".join(w["name"] for w in workspaces)
        sys.exit(f"Työtilaa '{wanted}' ei löytynyt. Saatavilla: {names}")
    if len(workspaces) > 1:
        print(f"Huom: {len(workspaces)} työtilaa löytyi, käytetään '{workspaces[0]['name']}'. "
              f"Valitse toinen: --workspace \"Nimi\" (lista: --list-workspaces)",
              file=sys.stderr)
    return workspaces[0]["id"], workspaces[0]["name"]


def get_projects(headers, workspace_id):
    """Hakee kaikki työtilan projektit (sivutettu haku). Palauttaa [{id, name}, ...]."""
    projects, page = [], 1
    while True:
        r = requests.get(f"{API}/workspaces/{workspace_id}/projects", headers=headers,
                         params={"page": page, "page-size": 200}, timeout=30)
        r.raise_for_status()
        batch = r.json()
        projects += [{"id": x["id"], "name": x["name"]} for x in batch]
        if len(batch) < 200:
            break
        page += 1
    return sorted(projects, key=lambda x: x["name"].lower())


def resolve_projects(all_projects, names):
    """Muuntaa projektien nimet (isot/pienet kirjaimet eivät merkitse) ID:iksi."""
    by_name = {p["name"].lower(): p for p in all_projects}
    chosen, missing = [], []
    for n in names:
        hit = by_name.get(n.strip().lower())
        (chosen if hit else missing).append(hit or n)
    if missing:
        available = "\n  ".join(p["name"] for p in all_projects)
        sys.exit(f"Projektia ei löytynyt: {', '.join(missing)}\nSaatavilla:\n  {available}")
    return chosen


def choose_projects(all_projects):
    """Interaktiivinen valinta: numerot pilkulla erotettuna."""
    print("Projektit:")
    for i, p in enumerate(all_projects, 1):
        print(f"  {i}. {p['name']}")
    raw = input("Valitse numerot pilkulla erotettuna (tyhjä = kaikki): ").strip()
    if not raw:
        return []
    try:
        return [all_projects[int(x) - 1] for x in raw.split(",")]
    except (ValueError, IndexError):
        sys.exit("Virheellinen valinta.")


def fetch_summary(headers, workspace_id, start, end, project_ids=None):
    body = {
        "dateRangeStart": f"{start.isoformat()}T00:00:00.000Z",
        "dateRangeEnd": f"{end.isoformat()}T23:59:59.999Z",
        "summaryFilter": {"groups": ["USER", "PROJECT"]},
    }
    if project_ids:
        body["projects"] = {"ids": project_ids, "contains": "CONTAINS", "status": "ALL"}
    for _ in range(5):
        r = requests.post(f"{REPORTS_API}/workspaces/{workspace_id}/reports/summary",
                          headers=headers, json=body, timeout=60)
        if r.status_code == 429:  # Clockifyn pyyntörajoitus: odotetaan ja yritetään uudelleen
            wait = int(r.headers.get("Retry-After", 30))
            print(f"Clockifyn pyyntöraja täynnä, odotetaan {wait} s…", file=sys.stderr)
            time.sleep(wait)
            continue
        break
    r.raise_for_status()
    return r.json()


def parse_summary(data):
    """Palauttaa listan: [{name, seconds, projects: [(nimi, sekunnit), ...]}, ...]"""
    users = []
    for u in data.get("groupOne", []):
        projects = [(c.get("name") or "(ei projektia)", c.get("duration", 0))
                    for c in u.get("children", [])]
        projects.sort(key=lambda p: -p[1])
        users.append({"name": u.get("name") or "(tuntematon)",
                      "seconds": u.get("duration", 0),
                      "projects": projects})
    users.sort(key=lambda u: -u["seconds"])
    return users


def merge_users(chunks):
    """Yhdistää useiden aikajaksojen käyttäjälistat (summaa ajat nimen mukaan)."""
    merged = {}
    for users in chunks:
        for u in users:
            m = merged.setdefault(u["name"], {"name": u["name"], "seconds": 0, "projects": {}})
            m["seconds"] += u["seconds"]
            for pname, secs in u["projects"]:
                m["projects"][pname] = m["projects"].get(pname, 0) + secs
    result = []
    for m in merged.values():
        m["projects"] = sorted(m["projects"].items(), key=lambda x: -x[1])
        result.append(m)
    return sorted(result, key=lambda u: -u["seconds"])


def month_windows(start, end):
    """Jakaa aikavälin kalenterikuukausiin (jokainen alle 31 päivää)."""
    cur = start
    while cur <= end:
        nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
        yield cur, min(nxt - timedelta(days=1), end)
        cur = nxt


def fetch_range(headers, workspace_id, start, end, project_ids=None, progress=None):
    """Hakee aikavälin tunnit kuukausi kerrallaan, jotta jokainen kysely pysyy
    tilauksen sallimassa aikavälissä (Free-planissa max 31 pv / kysely)."""
    chunks = []
    for w_start, w_end in month_windows(start, end):
        if progress:
            progress(w_start)
        chunks.append(parse_summary(
            fetch_summary(headers, workspace_id, w_start, w_end, project_ids)))
    return merge_users(chunks)


def fetch_all_time(headers, workspace_id, project_ids=None, empty_stop=6, progress=None):
    """Hakee koko historian kuukausi kerrallaan nykyhetkestä taaksepäin ja lopettaa,
    kun on tullut `empty_stop` tyhjää kuukautta peräkkäin.
    Palauttaa (käyttäjät, ensimmäinen kuukausi jossa on tunteja)."""
    today = date.today()
    cur = today.replace(day=1)
    chunks, empty, first_month = [], 0, None
    while cur.year >= 2013 and empty < empty_stop:
        nxt = (cur.replace(day=28) + timedelta(days=4)).replace(day=1)
        w_end = min(nxt - timedelta(days=1), today)
        if progress:
            progress(cur)
        users = parse_summary(fetch_summary(headers, workspace_id, cur, w_end, project_ids))
        if sum(u["seconds"] for u in users) > 0:
            chunks.append(users)
            empty, first_month = 0, cur
        else:
            empty += 1
        cur = (cur - timedelta(days=1)).replace(day=1)
    return merge_users(chunks), first_month


# ---------- PDF ----------

def fmt(seconds):
    h, rem = divmod(int(seconds), 3600)
    return f"{h}:{rem // 60:02d} h"


def safe_filename(value):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    if not name:
        name = "henkilo"
    if name.upper() in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(
            r"(COM|LPT)[1-9]", name, re.IGNORECASE):
        name = f"_{name}"
    return name


def build_pdf(users, workspace_name, start, end, out_path, project_names=None,
              period_label=None, per_user=False):
    styles = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=styles["Title"], fontSize=20, spaceAfter=4)
    sub = ParagraphStyle("S", parent=styles["Normal"], textColor=colors.grey, spaceAfter=14)
    h2 = ParagraphStyle("H", parent=styles["Heading3"], spaceBefore=10, spaceAfter=4)
    report_title = ("Henkilökohtainen työaikaraportti" if per_user
                    else "Tiimin työaikaraportti")

    doc = SimpleDocTemplate(out_path, pagesize=A4, leftMargin=20 * mm,
                            rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
                            title=report_title, author="Clockify-raportti")
    story = [
        Paragraph(report_title, title),
        Paragraph(f"{workspace_name} &nbsp;|&nbsp; "
                  + (period_label or f"{start.strftime('%d.%m.%Y')} – {end.strftime('%d.%m.%Y')}"),
                  sub),
    ]
    if project_names:
        story.insert(2, Paragraph("Projektit: " + ", ".join(project_names), sub))

    # Yhteenvetotaulukko
    total = sum(u["seconds"] for u in users)
    rows = [["Henkilö", "Aika"] if per_user else ["Tiimiläinen", "Aika", "Osuus"]]
    for u in users:
        share = (u["seconds"] / total * 100) if total else 0
        row = [u["name"], fmt(u["seconds"])]
        if not per_user:
            row.append(f"{share:.0f} %")
        rows.append(row)
    rows.append(["Yhteensä", fmt(total)] +
                ([] if per_user else ["100 %" if total else "–"]))

    t = Table(rows, colWidths=([110 * mm, 40 * mm] if per_user
                               else [90 * mm, 40 * mm, 30 * mm]), repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
        ("LINEABOVE", (0, -1), (-1, -1), 0.8, colors.black),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#F2F6FA")]),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [Paragraph("Yhteenveto", styles["Heading2"]), t, Spacer(1, 10)]

    # Käyttäjäkohtaiset projektierittelyt
    story.append(Paragraph("Erittely projekteittain", styles["Heading2"]))
    for u in users:
        prow = [["Projekti", "Aika"]] + [[n, fmt(s)] for n, s in u["projects"]]
        prow.append(["Yhteensä", fmt(u["seconds"])])
        pt = Table(prow, colWidths=[110 * mm, 40 * mm])
        pt.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ("LINEBELOW", (0, 0), (-1, 0), 0.5, colors.grey),
            ("LINEABOVE", (0, -1), (-1, -1), 0.5, colors.grey),
            ("ALIGN", (1, 0), (1, -1), "RIGHT"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
        ]))
        story.append(KeepTogether([Paragraph(u["name"], h2), pt]))

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(20 * mm, 10 * mm,
                          f"Luotu {datetime.now().strftime('%d.%m.%Y %H:%M')}")
        canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Sivu {d.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)


# ---------- Pääohjelma ----------

def previous_month():
    first_this = date.today().replace(day=1)
    last_prev = first_this - timedelta(days=1)
    return last_prev.replace(day=1), last_prev


def main():
    p = argparse.ArgumentParser(description="Clockify-tiimiraportti PDF:nä")
    p.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD")
    p.add_argument("--end", type=date.fromisoformat, help="YYYY-MM-DD")
    p.add_argument("--workspace", help="Työtilan nimi tai ID (oletus: ensimmäinen)")
    p.add_argument("--list-workspaces", action="store_true", help="Listaa työtilat ja lopeta")
    p.add_argument("--out", help="PDF-tiedoston nimi (--per-user lisää nimeen henkilön)")
    p.add_argument("--per-user", action="store_true",
                   help="Luo jokaiselle henkilölle oman PDF-raportin")
    p.add_argument("--project", action="append", default=[],
                   help="Projektin nimi (voi antaa useita kertoja)")
    p.add_argument("--all-time", action="store_true", help="Koko ajalta (ei aikarajausta)")
    p.add_argument("--choose", action="store_true", help="Valitse projektit listasta")
    p.add_argument("--list-projects", action="store_true", help="Listaa projektit ja lopeta")
    a = p.parse_args()

    load_dotenv()  # lukee .env-tiedoston skriptin ajohakemistosta
    api_key = os.environ.get("CLOCKIFY_API_KEY")
    if not api_key:
        sys.exit("CLOCKIFY_API_KEY puuttuu. Lisää se .env-tiedostoon.")
    headers = {"X-Api-Key": api_key}

    start, end = a.start, a.end
    if not start or not end:
        start, end = previous_month()

    workspaces = get_workspaces(headers)
    if a.list_workspaces:
        for w in workspaces:
            print(f"{w['name']}  ({w['id']})")
        return
    ws_id, ws_name = pick_workspace(workspaces, a.workspace)

    all_projects = None
    if a.list_projects or a.choose or a.project:
        all_projects = get_projects(headers, ws_id)

    if a.list_projects:
        print("\n".join(p["name"] for p in all_projects))
        return

    selected = []
    if a.choose:
        selected = choose_projects(all_projects)
    elif a.project:
        selected = resolve_projects(all_projects, a.project)

    ids = [p["id"] for p in selected]
    names = [p["name"] for p in selected]
    prog = lambda d: print(f"Haetaan {d.strftime('%m/%Y')}…", file=sys.stderr)
    if a.all_time:
        users, first = fetch_all_time(headers, ws_id, ids, progress=prog)
        label = f"Koko ajalta ({first.strftime('%m/%Y')} alkaen)" if first else "Koko ajalta"
        default_out = "tiimiraportti_koko_aika.pdf"
    else:
        users = fetch_range(headers, ws_id, start, end, ids, progress=prog)
        label = None
        default_out = f"tiimiraportti_{start.isoformat()}_{end.isoformat()}.pdf"

    if a.per_user:
        base, extension = os.path.splitext(a.out or default_out)
        extension = extension or ".pdf"
        used_names = {}
        for user in users:
            filename = safe_filename(user["name"])
            used_names[filename] = used_names.get(filename, 0) + 1
            if used_names[filename] > 1:
                filename = f"{filename}_{used_names[filename]}"
            out = f"{base}_{filename}{extension}"
            build_pdf([user], ws_name, start, end, out, names,
                      period_label=label, per_user=True)
            print(f"Raportti luotu: {out}")
        if not users:
            print("Raporttiin ei löytynyt henkilöitä.")
    else:
        out = a.out or default_out
        build_pdf(users, ws_name, start, end, out, names, period_label=label)
        print(f"Raportti luotu: {out}")


if __name__ == "__main__":
    main()
