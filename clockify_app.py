#!/usr/bin/env python3
"""
Clockify-raporttisovellus: valinnat nuolinäppäimillä ja Enterillä.
Käyttää clockify_raportti.py:n funktioita. Paketoidaan .exe:ksi build_exe.bat:lla.
"""
import os
import re
import sys
import subprocess
import traceback
from datetime import date, datetime, timedelta
from pathlib import Path

import questionary
import requests
from dotenv import load_dotenv, set_key

import clockify_raportti as c


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def base_dir() -> Path:
    """Käyttäjäkohtainen asetuskansio asennetulle sovellukselle."""
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin":
            return Path.home() / "Library" / "Application Support" / "ClockifyRaportti"
        app_data = os.environ.get("LOCALAPPDATA")
        if app_data:
            return Path(app_data) / "ClockifyRaportti"
        return Path.home() / "AppData" / "Local" / "ClockifyRaportti"
    return Path(__file__).parent


def ask(question):
    """Ajaa kysymyksen; Ctrl+C / Esc lopettaa sovelluksen siististi."""
    answer = question.ask()
    if answer is None:
        sys.exit(0)
    return answer


def ensure_api_key() -> dict:
    env_path = base_dir() / ".env"
    env_path.parent.mkdir(parents=True, exist_ok=True)
    load_dotenv(env_path)
    key = os.environ.get("CLOCKIFY_API_KEY")
    if not key:
        print("API-avainta ei löytynyt. Hae se Clockifysta:")
        print("https://app.clockify.me/manage-api-keys")
        key = ask(questionary.password("Liitä Clockify API-avain:")).strip()
        if not key:
            sys.exit("API-avain puuttuu.")
        env_path.touch()
        set_key(str(env_path), "CLOCKIFY_API_KEY", key)
        os.environ["CLOCKIFY_API_KEY"] = key
        print(f"Avain tallennettu: {env_path}\n")
    return {"X-Api-Key": key}


def choose_period():
    today = date.today()
    this_start = today.replace(day=1)
    prev_end = this_start - timedelta(days=1)
    choices = [
        questionary.Choice("Edellinen kuukausi", value=(prev_end.replace(day=1), prev_end)),
        questionary.Choice("Tämä kuukausi", value=(this_start, today)),
        questionary.Choice("Viimeiset 30 päivää", value=(today - timedelta(days=30), today)),
        questionary.Choice("Koko projektin aika (haetaan kuukausi kerrallaan)", value="all"),
        questionary.Choice("Oma aikaväli…", value="custom"),
    ]
    picked = ask(questionary.select("Valitse ajanjakso:", choices=choices))
    if picked == "all":
        return "all"
    if picked != "custom":
        return picked

    def valid(txt):
        try:
            date.fromisoformat(txt.strip())
            return True
        except ValueError:
            return "Anna päivä muodossa VVVV-KK-PP, esim. 2026-10-01"

    start = date.fromisoformat(ask(questionary.text("Alkupäivä (VVVV-KK-PP):", validate=valid)).strip())
    end = date.fromisoformat(ask(questionary.text("Loppupäivä (VVVV-KK-PP):", validate=valid)).strip())
    if end < start:
        sys.exit("Loppupäivä on ennen alkupäivää.")
    return start, end


def browse_folder(initial: Path):
    """Avaa Windowsin kansionvalintaikkunan. Jos se ei onnistu, kysytään polku tekstinä."""
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="Valitse tallennuskansio",
                                         initialdir=str(initial))
        root.destroy()
    except Exception:
        chosen = ask(questionary.path("Kirjoita kansion polku:", only_directories=True))
    return Path(chosen) if chosen else None


def choose_output_dir() -> Path:
    """Kysyy, mihin kansioon PDF tallennetaan. Viimeksi käytetty kansio muistetaan."""
    env_path = base_dir() / ".env"
    home = Path.home()
    while True:
        choices = []
        last = os.environ.get("REPORT_DIR")
        if last and Path(last).is_dir():
            choices.append(questionary.Choice(f"Viimeksi käytetty: {last}", value=Path(last)))
        for label, folder in (("Työpöytä", home / "Desktop"),
                              ("Asiakirjat", home / "Documents"),
                              ("Lataukset", home / "Downloads")):
            if folder.is_dir():
                choices.append(questionary.Choice(f"{label} ({folder})", value=folder))
        choices.append(questionary.Choice(f"Sovelluksen kansio ({base_dir()})", value=base_dir()))
        choices.append(questionary.Choice("Valitse kansio…", value="browse"))

        picked = ask(questionary.select("Mihin raportti tallennetaan?", choices=choices))
        if picked == "browse":
            picked = browse_folder(Path(os.environ.get("REPORT_DIR") or home))
            if picked is None:  # ikkuna suljettiin -> palataan valikkoon
                continue
        try:
            picked.mkdir(parents=True, exist_ok=True)
            (picked / ".write_test").touch()
            (picked / ".write_test").unlink()
        except OSError:
            print(f"Kansioon '{picked}' ei voi tallentaa. Valitse toinen.\n")
            continue
        os.environ["REPORT_DIR"] = str(picked)
        env_path.touch()
        set_key(str(env_path), "REPORT_DIR", str(picked))
        return picked


def run():
    headers = ensure_api_key()

    workspaces = c.get_workspaces(headers)
    if len(workspaces) == 1:
        ws = workspaces[0]
    else:
        ws = ask(questionary.select(
            "Valitse työtila:",
            choices=[questionary.Choice(w["name"], value=w) for w in workspaces]))

    projects = c.get_projects(headers, ws["id"])
    ALL = "__kaikki__"  # Choice(value=None) muuttuisi otsikkotekstiksi
    choices = [questionary.Choice("Kaikki projektit", value=ALL)]
    choices += [questionary.Choice(p["name"], value=p) for p in projects]
    project = ask(questionary.select(
        "Valitse projekti (nuolet + Enter, kirjoittamalla voit suodattaa):",
        choices=choices, use_search_filter=True, use_jk_keys=False))
    if project == ALL:
        project = None

    period = choose_period()
    per_user = ask(questionary.select(
        "Miten raportti luodaan?",
        choices=[
            questionary.Choice("Yksi yhteinen PDF koko ryhmälle", value=False),
            questionary.Choice("Oma PDF jokaiselle henkilölle", value=True),
        ]))
    out_dir = choose_output_dir()
    ids = [project["id"]] if project else None
    names = [project["name"]] if project else None

    print("\nHaetaan tietoja Clockifysta…")
    slug = re.sub(r"[^\w-]+", "_", project["name"]) if project else "kaikki"
    prog = lambda d: print(f"  {d.strftime('%m/%Y')}…")
    if period == "all":
        users, first = c.fetch_all_time(headers, ws["id"], ids, progress=prog)
        start = end = date.today()
        label = f"Koko ajalta ({first.strftime('%m/%Y')} alkaen)" if first else "Koko ajalta"
        report_base = f"tiimiraportti_{slug}_koko_aika"
    else:
        start, end = period
        users = c.fetch_range(headers, ws["id"], start, end, ids, progress=prog)
        label = None
        report_base = f"tiimiraportti_{slug}_{start.isoformat()}_{end.isoformat()}"

    if not users:
        print("Valitulla ajanjaksolla ei löytynyt kirjattuja tunteja.")
        return

    if per_user:
        used_names = {}
        for user in users:
            filename = c.safe_filename(user["name"])
            used_names[filename] = used_names.get(filename, 0) + 1
            if used_names[filename] > 1:
                filename = f"{filename}_{used_names[filename]}"
            out = out_dir / f"{report_base}_{filename}.pdf"
            c.build_pdf([user], ws["name"], start, end, str(out), names,
                        period_label=label, per_user=True)
            print(f"Raportti luotu: {out}")
        if sys.platform == "win32" and ask(questionary.confirm(
                "Avataanko raporttikansio?", default=True)):
            os.startfile(out_dir)  # noqa: S606
        elif sys.platform == "darwin" and ask(questionary.confirm(
                "Avataanko raporttikansio?", default=True)):
            subprocess.run(["open", str(out_dir)], check=False)
    else:
        out = out_dir / f"{report_base}.pdf"
        c.build_pdf(users, ws["name"], start, end, str(out), names, period_label=label)
        print(f"\nRaportti luotu: {out}")

        if sys.platform == "win32" and ask(questionary.confirm("Avataanko PDF?", default=True)):
            os.startfile(out)  # noqa: S606
        elif sys.platform == "darwin" and ask(questionary.confirm("Avataanko PDF?", default=True)):
            subprocess.run(["open", str(out)], check=False)


def pause():
    try:
        input("\nPaina Enter sulkeaksesi…")
    except (EOFError, KeyboardInterrupt):
        pass


def main():
    try:
        run()
    except SystemExit as e:
        if e.code in (None, 0):  # käyttäjä keskeytti valinnan (Ctrl+C / Esc)
            return
        print(f"\n{e.code}")
    except requests.HTTPError as e:
        resp = e.response
        code = resp.status_code if resp is not None else "?"
        hint = {401: "API-avain on virheellinen. Poista .env-tiedosto ja yritä uudelleen.",
                403: "Ei oikeuksia. Koko tiimin raportti vaatii Admin-oikeudet.",
                400: "Tilauksesi ei välttämättä salli valittua raporttia (ks. vastaus alla).",
                }.get(code, "")
        print(f"\nClockify palautti virheen ({code}). {hint}")
        if resp is not None and resp.text:
            print(f"Vastaus: {resp.text[:300]}")
    except requests.RequestException as e:
        print(f"\nYhteysvirhe: {e}")
    except Exception:
        tb = traceback.format_exc()
        print("\nOdottamaton virhe:\n")
        print(tb)
        log = base_dir() / "virhe.log"
        try:
            log.write_text(f"{datetime.now()}\n{tb}", encoding="utf-8")
            print(f"Virhe on tallennettu tiedostoon: {log}")
        except OSError:
            pass
    pause()


if __name__ == "__main__":
    main()
