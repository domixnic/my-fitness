"""Prototyp: begründeter Halbmarathon-Plan. Reine Regeln, keine KI.

Quellen der Regeln (siehe 'basis' in jeder Begründung):
  [A] Frandsen et al., BJSM 2025 (5.205 Läufer, Garmin-Daten): Lauf >10 % länger als der
      längste Lauf der letzten 30 Tage -> höheres Risiko für Überlastungsverletzungen.
  [B] Meta-Analyse Tapering (PMC10171681): bis 21 Tage, Umfang -41 bis -60 %,
      Intensität und Häufigkeit beibehalten.
  [C] Konvention (nicht aus diesen Studien belegt): Entlastungswoche alle 4 Wochen,
      Höchstlänge langer Lauf ca. 18 km, überwiegend lockere Läufe.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
import math

HALF = 21.0975
SESSION_CAP = 1.10   # [A]
LONG_RUN_PEAK = 18.0 # [C]
TAPER_WEEKS = 2      # [B]


def fmt_pace(sec):
    return f"{int(sec // 60)}:{int(round(sec % 60)):02d}"


def n(x):
    return str(x).replace(".", ",")


def fmt_time(sec):
    sec = int(round(sec))
    return f"{sec // 3600}:{(sec % 3600) // 60:02d}:{sec % 60:02d}"


@dataclass
class Athlete:
    recent_dist_km: float
    recent_time_s: float
    longest_run_30d_km: float
    weekly_km: float
    fixed_days: dict = field(default_factory=dict)  # {"Di": "Padel"}


def riegel(dist_km, time_s, target_km=HALF):
    return time_s * (target_km / dist_km) ** 1.06


def feasibility(a, goal_s):
    pred = riegel(a.recent_dist_km, a.recent_time_s)
    gap = (pred - goal_s) / pred
    if gap <= 0.03:
        verdict = "realistisch"
    elif gap <= 0.08:
        verdict = "ehrgeizig, aber möglich"
    else:
        verdict = "sehr ehrgeizig"
    return pred, gap, verdict


def build_plan(a, race, goal_s, start):
    start = start + timedelta(days=(7 - start.weekday()) % 7)  # nächster Montag
    weeks = (race - start).days // 7 + 1  # Rennen liegt in der letzten Woche
    pred, gap, verdict = feasibility(a, goal_s)
    goal_pace = goal_s / HALF
    plan = []
    long_hist = [(start - timedelta(days=1), a.longest_run_30d_km)]
    cur_long = a.longest_run_30d_km

    for w in range(weeks):
        wk_start = start + timedelta(days=7 * w)
        left = weeks - w
        taper = left <= TAPER_WEEKS
        down = (not taper) and (w + 1) % 4 == 0
        rows, why = [], []

        if taper:
            kind = "Tapering"
            red = 0.55 if left == TAPER_WEEKS else 0.60
            peak = max(l for _, l in long_hist)
            long_km = round(peak * (1 - red), 1) if left == TAPER_WEEKS else 6.0
            why.append("Tapering: Umfang um etwa 40–60 % senken, Intensität und Häufigkeit "
                       "beibehalten, damit du frisch an den Start gehst. Basis [B].")
        elif down:
            kind = "Entlastung"
            long_km = round(cur_long * 0.75, 1)
            why.append("Entlastungswoche: kürzerer langer Lauf, damit sich der Körper anpassen kann. "
                       "Üblich im Training, aber nicht durch die Studien oben belegt. Basis [C].")
        else:
            kind = "Aufbau"
            window = [l for d, l in long_hist if d >= wk_start - timedelta(days=30)]
            cap = max(window) * SESSION_CAP
            target = min(cap, LONG_RUN_PEAK)
            long_km = round(math.floor(target * 2) / 2, 1)  # auf 0,5 km abrunden
            if long_km < cur_long + 0.5 and cur_long < LONG_RUN_PEAK:
                long_km = round(cur_long, 1)
            why.append(f"Langer Lauf {n(long_km)} km: höchstens 10 % über deinem längsten Lauf der "
                       "letzten 30 Tage, weil größere Sprünge in einer Studie mit über 5.000 Läufern "
                       "mit mehr Überlastungsverletzungen einhergingen. Basis [A].")
            if long_km >= LONG_RUN_PEAK:
                why.append("Länge gedeckelt: Für eine Zielzeit um 2 Stunden ist ein langer Lauf "
                           "von rund 18 km üblich. Basis [C].")
        if not taper or left == TAPER_WEEKS:
            if long_km > cur_long and not down and not taper:
                cur_long = long_km
        long_hist.append((wk_start + timedelta(days=6), long_km))

        easy = round(min(8.0, 5.0 + 0.15 * w) * (0.5 if taper and left == 1 else 0.55 if taper else 1), 1)
        tempo_min = 0 if (down) else (10 + min(w, 12)) if not taper else 10
        has_quality = not down

        for dname, d in zip(["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"], range(7)):
            day = wk_start + timedelta(days=d)
            if dname in a.fixed_days:
                rows.append((dname, day, a.fixed_days[dname], "75 min",
                             "Fester Termin. Er zählt als Belastung: am Folgetag nur lockerer Lauf oder Pause."))
            elif dname == "Mi":
                rows.append((dname, day, "Lockerer Lauf", f"{n(easy)} km, Zone 2",
                             "Grundlage aufbauen mit geringer Belastung; du solltest dich dabei unterhalten können."))
            elif dname == "Do":
                rows.append((dname, day, "Kraft / Mobility", "30 min",
                             "Stabilität für Hüfte und Beine; kein zusätzlicher Laufumfang."))
            elif dname == "So" and left == 1:
                rows.append((dname, day, "Halbmarathon", "21,1 km",
                             f"Renntag. Starte nicht schneller als {fmt_pace(goal_pace)}/km, solange es sich leicht anfühlt."))
            elif dname == "Sa" and left == 1:
                rows.append((dname, day, "Lockerer Lauf", "3 km, Zone 2",
                             "Tag vor dem Rennen: nur die Beine lockern, nichts Neues ausprobieren."))
            elif dname == "Sa":
                if has_quality:
                    rows.append((dname, day, "Tempolauf", f"{tempo_min} min um {fmt_pace(goal_pace)}/km, "
                                 "davor und danach 2 km locker",
                                 "Renntempo üben, damit sich die Zielpace vertraut anfühlt. "
                                 "Die Dauer steigt langsam. Fällt aus, wenn deine Recovery niedrig ist."))
                else:
                    rows.append((dname, day, "Lockerer Lauf", "5 km, Zone 2",
                                 "Entlastungswoche: keine harte Einheit."))
            elif dname == "So":
                rows.append((dname, day, "Langer Lauf", f"{n(long_km)} km, locker",
                             "Ausdauer für die Distanz; hier entsteht die größte Anpassung."))
            else:
                rows.append((dname, day, "Pause", "", "Erholung ist Teil des Trainings."))

        total = sum(float(r[3].split(" km")[0].replace(",", ".")) for r in rows
                    if r[2] in ("Lockerer Lauf", "Langer Lauf", "Halbmarathon") and " km" in r[3])
        total += 6 if (has_quality and left != 1) else 0  # Tempolauf inkl. Ein- und Auslaufen
        plan.append(dict(week=w + 1, start=wk_start, kind=kind, long_km=long_km, km=round(total),
                         why=why, days=rows))
    return dict(race=race, goal_s=goal_s, goal_pace=goal_pace, pred=pred, gap=gap,
                verdict=verdict, weeks=plan)


def adapt_day(day_row, recovery, hrv_low_days=0, feels_sick=False):
    """Gibt (neue Zeile, Begründung) zurück. Nur Vorschlag, der Nutzer bestätigt."""
    dname, day, title, detail, why = day_row
    if feels_sick:
        return (dname, day, "Pause", "", "Du fühlst dich nicht gut."), \
            "Training ausgesetzt. Bei Fieber oder Schmerzen: ärztlich abklären."
    hard = title in ("Tempolauf", "Langer Lauf")
    if hard and recovery < 40:
        new = (dname, day, "Lockerer Lauf", "5 km, Zone 2", "Angepasst wegen niedriger Recovery.")
        why2 = (f"Recovery {recovery} % (unter 40 %): harte Einheit gegen lockeren Lauf getauscht. "
                "Ein einzelner Wert reicht für einen Vorschlag, nicht für einen Umbau des Plans.")
        if hrv_low_days >= 3:
            why2 += " HRV war 3 Tage in Folge niedrig: zusätzlich einen Ruhetag erwägen."
        return new, why2
    return day_row, "Keine Änderung nötig."


def to_markdown(p):
    out = [f"# Halbmarathon am {p['race']:%d.%m.%Y}, Ziel {fmt_time(p['goal_s'])} "
           f"({fmt_pace(p['goal_pace'])}/km)", "",
           f"**Einschätzung:** Aus deinem letzten Lauf wird eine Halbmarathonzeit von etwa "
           f"{fmt_time(p['pred'])} hochgerechnet (Riegel-Formel). Das Ziel ist {p['gap']*100:.0f} % schneller: "
           f"**{p['verdict']}**. Dein Referenzlauf war ein lockeres Training, nicht Vollgas. Die Hochrechnung "
           "ist daher eher vorsichtig. Ein Testlauf nach etwa 6 Wochen gibt Klarheit.", ""]
    for w in p["weeks"]:
        out += [f"## Woche {w['week']} ab {w['start']:%d.%m.} · {w['kind']} · ca. {w['km']} km", ""]
        out += [f"*Warum:* {t}" for t in w["why"]]
        out += [""]
        for d in w["days"]:
            if d[2] != "Pause":
                out.append(f"- **{d[0]}** {d[2]}: {d[3]}. _{d[4]}_")
        out.append("")
    return "\n".join(out)


if __name__ == "__main__":
    a = Athlete(5.2, 31 * 60 + 12, 8.0, 22.0, {"Di": "Padel"})
    plan = build_plan(a, date(2027, 4, 11), 2 * 3600, date(2026, 12, 6))
    print(to_markdown(plan))
