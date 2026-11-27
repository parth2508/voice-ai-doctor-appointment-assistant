import unittest

from clinic import DOCTORS, Clinic, normalize_phone, parse_time

PHONE = "9876543210"


class Helpers(unittest.TestCase):
    def test_normalize_phone(self):
        self.assertEqual(normalize_phone("98765 43210"), PHONE)
        self.assertEqual(normalize_phone("+91 98765 43210"), PHONE)
        self.assertEqual(normalize_phone("098765 43210"), PHONE)
        self.assertIsNone(normalize_phone("98765"))
        self.assertIsNone(normalize_phone(""))
        self.assertIsNone(normalize_phone(None))

    def test_parse_time(self):
        self.assertEqual(parse_time("09:30"), "09:30")
        self.assertEqual(parse_time("9:30 AM"), "09:30")
        self.assertEqual(parse_time("2 pm"), "14:00")
        self.assertEqual(parse_time("1430"), "14:30")
        self.assertEqual(parse_time("12 am"), "00:00")
        self.assertIsNone(parse_time("25:00"))
        self.assertIsNone(parse_time("noon"))


class ClinicTestCase(unittest.TestCase):
    def setUp(self):
        self.clinic = Clinic()

    def first_slot(self, doctor_name):
        result = self.clinic.check_availability(doctor_name=doctor_name)
        return result["doctors"][0]["slots"][0]

    def book(self, doctor_name, phone=PHONE, **kwargs):
        slot = self.first_slot(doctor_name)
        return slot, self.clinic.book(doctor_name, slot["date"], slot["time"], phone, True, **kwargs)


class Availability(ClinicTestCase):
    def test_filter_by_speciality(self):
        result = self.clinic.check_availability(speciality="cardiologist")
        self.assertTrue(result["ok"])
        self.assertEqual([d["doctor"] for d in result["doctors"]], ["Dr. Arjun Shah"])

    def test_filter_by_name_with_title(self):
        result = self.clinic.check_availability(doctor_name="Dr. Rao")
        self.assertEqual([d["doctor"] for d in result["doctors"]], ["Dr. Meera Rao"])

    def free_times(self, doctor_id, date):
        return sorted(t for (doc, d, t), free in self.clinic.slots.items()
                      if doc == doctor_id and d == date and free)

    def test_no_filter_returns_everyone(self):
        result = self.clinic.check_availability()
        self.assertEqual(len(result["doctors"]), len(DOCTORS))
        self.assertTrue(all(d["slots"] for d in result["doctors"]))

    def test_selected_date_returns_every_time(self):
        saw_day_with_more_than_six = False
        for doc in DOCTORS:
            for date in {d for d, _ in self.clinic.free_slots(doc["id"])}:
                expected = self.free_times(doc["id"], date)
                result = self.clinic.check_availability(doctor_name=doc["name"], date=date)
                self.assertEqual([s["time"] for s in result["doctors"][0]["slots"]], expected)
                saw_day_with_more_than_six |= len(expected) > 6
        self.assertTrue(saw_day_with_more_than_six)

    def test_morning_and_afternoon_times_are_both_returned(self):
        date = self.first_slot("Shah")["date"]
        result = self.clinic.check_availability(speciality="cardiologist", date=date)
        times = [s["time"] for s in result["doctors"][0]["slots"]]
        self.assertEqual(times, self.free_times("shah", date))
        self.assertTrue(any(t < "12:00" for t in times))
        self.assertTrue(any(t >= "12:00" for t in times))

    def test_no_date_lists_three_dates_with_every_time_on_each(self):
        for doc in DOCTORS:
            result = self.clinic.check_availability(doctor_name=doc["name"])["doctors"][0]
            dates = sorted({s["date"] for s in result["slots"]})
            self.assertEqual(len(dates), 3)
            self.assertTrue(result["more_dates"])
            for date in dates:
                self.assertEqual([s["time"] for s in result["slots"] if s["date"] == date],
                                 self.free_times(doc["id"], date))

    def test_more_dates_is_false_when_every_date_is_listed(self):
        dates = sorted({d for d, _ in self.clinic.free_slots("shah")})
        for key in [k for k in self.clinic.slots if k[0] == "shah" and k[1] in dates[2:]]:
            del self.clinic.slots[key]
        result = self.clinic.check_availability(doctor_name="Shah")["doctors"][0]
        self.assertEqual(len({s["date"] for s in result["slots"]}), 2)
        self.assertFalse(result["more_dates"])

    def test_filter_by_date(self):
        date = self.first_slot("Rao")["date"]
        result = self.clinic.check_availability(doctor_name="Rao", date=date)
        self.assertTrue(all(s["date"] == date for s in result["doctors"][0]["slots"]))

    def test_unknown_doctor(self):
        result = self.clinic.check_availability(doctor_name="Nobody")
        self.assertFalse(result["ok"])
        self.assertEqual(len(result["doctors"]), len(DOCTORS))

    def test_bad_date(self):
        self.assertFalse(self.clinic.check_availability(date="tomorrow")["ok"])


class Booking(ClinicTestCase):
    def test_requires_phone_confirmation(self):
        slot = self.first_slot("Shah")
        result = self.clinic.book("Shah", slot["date"], slot["time"], PHONE, False)
        self.assertFalse(result["ok"])
        self.assertEqual(self.clinic.list_appointments(), [])

    def test_rejects_invalid_phone(self):
        slot = self.first_slot("Shah")
        result = self.clinic.book("Shah", slot["date"], slot["time"], "12345", True)
        self.assertFalse(result["ok"])

    def test_success_stores_appointment_and_takes_slot(self):
        slot, result = self.book("Shah", patient_name="Parth")
        self.assertTrue(result["ok"])
        appt = result["appointment"]
        self.assertEqual(
            set(appt), {"id", "doctor", "speciality", "date", "time", "phone", "patient"})
        self.assertEqual(appt["doctor"], "Dr. Arjun Shah")
        self.assertEqual(appt["speciality"], "Cardiologist")
        self.assertEqual(appt["patient"], "Parth")
        self.assertEqual(self.clinic.list_appointments(), [appt])
        remaining = self.clinic.check_availability(doctor_name="Shah", date=slot["date"])
        self.assertNotIn(slot["time"], [s["time"] for s in remaining["doctors"][0]["slots"]])

    def test_patient_name_is_optional(self):
        _, result = self.book("Shah")
        self.assertIsNone(result["appointment"]["patient"])

    def test_slot_cannot_be_booked_twice(self):
        slot, _ = self.book("Shah")
        result = self.clinic.book("Shah", slot["date"], slot["time"], "9123456789", True)
        self.assertFalse(result["ok"])

    def test_one_appointment_per_phone(self):
        self.book("Shah")
        _, second = self.book("Rao")
        self.assertFalse(second["ok"])
        self.assertIn("already has an appointment", second["error"])

    def test_unknown_slot_and_unknown_doctor(self):
        slot = self.first_slot("Shah")
        self.assertFalse(self.clinic.book("Shah", slot["date"], "03:00", PHONE, True)["ok"])
        self.assertFalse(self.clinic.book("Nobody", slot["date"], slot["time"], PHONE, True)["ok"])

    def test_ambiguous_doctor_name_is_rejected(self):
        slot = self.first_slot("Shah")
        self.assertFalse(self.clinic.book("Dr.", slot["date"], slot["time"], PHONE, True)["ok"])


class Cancelling(ClinicTestCase):
    def test_requires_phone_confirmation(self):
        self.book("Shah")
        self.assertFalse(self.clinic.cancel(PHONE, False)["ok"])
        self.assertEqual(len(self.clinic.list_appointments()), 1)

    def test_rejects_invalid_phone(self):
        self.assertFalse(self.clinic.cancel("12345", True)["ok"])

    def test_no_appointment_for_number(self):
        result = self.clinic.cancel(PHONE, True)
        self.assertFalse(result["ok"])

    def test_cancel_removes_appointment_and_frees_slot(self):
        slot, booked = self.book("Shah")
        result = self.clinic.cancel("98765 43210", True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["cancelled"], booked["appointment"])
        self.assertEqual(self.clinic.list_appointments(), [])
        again = self.clinic.book("Shah", slot["date"], slot["time"], "9123456789", True)
        self.assertTrue(again["ok"])

    def test_cancel_works_for_every_doctor(self):
        for doctor in DOCTORS:
            clinic = Clinic()
            slot = clinic.check_availability(doctor_name=doctor["name"])["doctors"][0]["slots"][0]
            clinic.book(doctor["name"], slot["date"], slot["time"], PHONE, True)
            self.assertTrue(clinic.cancel(PHONE, True)["ok"], doctor["name"])


if __name__ == "__main__":
    unittest.main()