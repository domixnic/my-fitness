"""Datenquellen. Aktuell nur Beispieldaten. Die Garmin-Anbindung kommt als zweite Klasse mit
denselben Methoden dazu, der Rest der App muss dafür nicht geändert werden."""
from datetime import date, timedelta

from .planner import Athlete


class SampleSource:
    is_sample = True

    def today(self):
        return dict(recovery=72, strain=9.4, strain_target="10–14", sleep_min=425, sleep_need_min=470,
                    body_battery=64, kcal=1450, kcal_goal=2600)

    def activities(self):
        t = date.today()
        return [
            dict(sport="Joggen", day=t, km=5.2, dur="31:12", pace="6:00 /km", hr=152, strain=9.4),
            dict(sport="Padel", day=t - timedelta(days=5), km=None, dur="1:15 h", pace=None, hr=134, strain=11.2),
            dict(sport="Radfahren", day=t - timedelta(days=6), km=24.0, dur="58:00", pace="24,8 km/h", hr=131, strain=8.1),
        ]

    def athlete(self):
        return Athlete(5.2, 31 * 60 + 12, 8.0, 22.0, {"Di": "Padel"})


def get_source():
    return SampleSource()
