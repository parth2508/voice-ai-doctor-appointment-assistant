"""Mock clinic data (in memory) and the three actions the voice agent can take."""
import datetime as dt
import random
import re

DOCTORS = [
    {"id": "rao",   "name": "Dr. Meera Rao",    "speciality": "General physician"},
    {"id": "shah",  "name": "Dr. Arjun Shah",   "speciality": "Cardiologist"},
    {"id": "iyer",  "name": "Dr. Kavya Iyer",   "speciality": "Dermatologist"},
    {"id": "khan",  "name": "Dr. Imran Khan",   "speciality": "Orthopedic surgeon"},
    {"id": "nair",  "name": "Dr. Sana Nair",    "speciality": "Pediatrician"},
]

MAX_DATES = 3  # dates listed per doctor when no date is given; every time on those dates is kept

TIMES = ["09:30", "10:00", "10:30", "11:00", "11:30", "12:00",
         "14:00", "14:30", "15:00", "15:30", "16:00", "16:30"]


def normalize_phone(raw: str) -> str | None:
    """Keep digits only. Accept 10 digits, with an optional 91 or 0 in front."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits if len(digits) == 10 else None


def validate_caller_phone(phone_number, phone_confirmed):
    """Return (phone, None) if usable, otherwise (None, error result for the tool)."""
    if not phone_confirmed:
        return None, {"ok": False, "error": "Read the phone number back to the caller and get a yes first."}
    phone = normalize_phone(phone_number)
    if not phone:
        return None, {"ok": False, "error": "That is not a valid 10-digit phone number. Ask the caller to repeat it."}
    return phone, None


def parse_time(raw: str) -> str | None:
    """'10:30', '10:30 AM', '2 pm', '1430' -> 'HH:MM' (24h)."""
    s = (raw or "").strip().lower().replace(".", "")
    m = re.fullmatch(r"(\d{1,2})(?::?(\d{2}))?\s*(am|pm)?", s)
    if not m:
        return None
    h, mins, ap = int(m.group(1)), int(m.group(2) or 0), m.group(3)
    if ap == "pm" and h < 12:
        h += 12
    if ap == "am" and h == 12:
        h = 0
    if h > 23 or mins > 59:
        return None
    return f"{h:02d}:{mins:02d}"


def spoken_date(date: str) -> str:
    d = dt.date.fromisoformat(date)
    return d.strftime("%A, %d %B")


class Clinic:
    def __init__(self, seed: int = 7):
        self.rng = random.Random(seed)
        self.appointments: dict[str, dict] = {}
        self._next_id = 1
        # slots[(doctor_id, date, time)] = True when free
        self.slots: dict[tuple[str, str, str], bool] = {}
        self._seed_slots()

    # ---------- setup ----------
    def _seed_slots(self):
        today = dt.date.today()
        day = today
        working_days = []
        while len(working_days) < 6:
            day += dt.timedelta(days=1)
            if day.weekday() != 6:  # closed on Sunday
                working_days.append(day)
        for doc in DOCTORS:
            for d in working_days:
                for t in self.rng.sample(TIMES, k=self.rng.randint(5, 8)):
                    self.slots[(doc["id"], d.isoformat(), t)] = True

    # ---------- helpers ----------
    def find_doctors(self, name: str | None = None, speciality: str | None = None):
        out = DOCTORS
        if name:
            n = re.sub(r"^dr\.?\s*", "", name.strip().lower())
            out = [d for d in out if n in d["name"].lower()]
        if speciality:
            sp = speciality.strip().lower()
            out = [d for d in out if sp in d["speciality"].lower() or d["speciality"].lower() in sp]
        return out

    def free_slots(self, doctor_id: str, date: str | None = None):
        today = dt.date.today().isoformat()
        rows = sorted(
            (d, t) for (doc, d, t), free in self.slots.items()
            if doc == doctor_id and free and d >= today and (date is None or d == date)
        )
        return rows

    def board(self):
        """Everything the dashboard needs: each doctor with free slots grouped by date."""
        result = []
        for doc in DOCTORS:
            by_date: dict[str, list[str]] = {}
            for d, t in self.free_slots(doc["id"]):
                by_date.setdefault(d, []).append(t)
            result.append({**doc, "slots": by_date})
        return result

    def list_appointments(self):
        return sorted(self.appointments.values(), key=lambda a: (a["date"], a["time"]))

    def _by_phone(self, phone: str):
        return next((a for a in self.appointments.values() if a["phone"] == phone), None)

    # ---------- the three tools ----------
    def check_availability(self, doctor_name=None, speciality=None, date=None):
        docs = self.find_doctors(doctor_name, speciality)
        if not docs:
            return {"ok": False, "error": "No matching doctor.",
                    "doctors": [f'{d["name"]} ({d["speciality"]})' for d in DOCTORS]}
        if date:
            try:
                dt.date.fromisoformat(date)
            except ValueError:
                return {"ok": False, "error": "date must be YYYY-MM-DD"}
        out = []
        for d in docs:
            rows = self.free_slots(d["id"], date)
            dates = sorted({r[0] for r in rows})
            if not date:
                rows = [r for r in rows if r[0] in dates[:MAX_DATES]]
            out.append({
                "doctor": d["name"], "speciality": d["speciality"],
                "slots": [{"date": r[0], "day": spoken_date(r[0]), "time": r[1]} for r in rows],
                "more_dates": len(dates) > MAX_DATES,
            })
        return {"ok": True, "today": dt.date.today().isoformat(), "doctors": out}

    def book(self, doctor_name, date, time, phone_number, phone_confirmed, patient_name=None):
        phone, error = validate_caller_phone(phone_number, phone_confirmed)
        if error:
            return error
        docs = self.find_doctors(doctor_name)
        if len(docs) != 1:
            return {"ok": False, "error": "Doctor name is missing or unclear."}
        doc = docs[0]
        t = parse_time(time)
        if not t or (doc["id"], date, t) not in self.slots:
            return {"ok": False, "error": "That slot does not exist. Check availability again."}
        if not self.slots[(doc["id"], date, t)]:
            return {"ok": False, "error": "That slot was just taken. Offer another."}
        existing = self._by_phone(phone)
        if existing:
            return {"ok": False, "error": (
                f'This number already has an appointment with {existing["doctor"]} on '
                f'{spoken_date(existing["date"])} at {existing["time"]}. Cancel it first to book another.')}
        appt = {
            "id": f"A{self._next_id:03d}", "doctor": doc["name"], "speciality": doc["speciality"],
            "date": date, "time": t, "phone": phone, "patient": (patient_name or "").strip() or None,
        }
        self._next_id += 1
        self.slots[(doc["id"], date, t)] = False
        self.appointments[appt["id"]] = appt
        return {"ok": True, "appointment": appt, "day": spoken_date(date)}

    def cancel(self, phone_number, phone_confirmed):
        phone, error = validate_caller_phone(phone_number, phone_confirmed)
        if error:
            return error
        appt = self._by_phone(phone)
        if not appt:
            return {"ok": False, "error": "No appointment found for this number."}
        doc = next(d for d in DOCTORS if d["name"] == appt["doctor"])
        self.slots[(doc["id"], appt["date"], appt["time"])] = True
        del self.appointments[appt["id"]]
        return {"ok": True, "cancelled": appt, "day": spoken_date(appt["date"])}


clinic = Clinic()