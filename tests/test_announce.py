import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import announce  # noqa: E402
import crawl  # noqa: E402
import ummalqura  # noqa: E402


class UmmAlQura(unittest.TestCase):
    def test_known_starts(self):  # checked against .NET UmAlQuraCalendar
        self.assertEqual(ummalqura.start(1447, 9), date(2026, 2, 18))
        self.assertEqual(ummalqura.start(1448, 9), date(2027, 2, 8))
        self.assertEqual(ummalqura.start(1318, 1), date(1900, 4, 30))

    def test_month_of(self):
        self.assertEqual(ummalqura.month_of(date(2026, 2, 18)), (1447, 9))
        self.assertEqual(ummalqura.month_of(date(2026, 2, 17)), (1447, 8))


class Announcements(unittest.TestCase):
    # 1448-09 by Umm al-Qura: Monday 2027-02-08.
    def test_first_day_same(self):
        t = "تعلن المحكمة العليا أن يوم الإثنين هو أول أيام شهر رمضان المبارك لهذا العام"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 8))

    def test_first_day_later(self):
        t = "وعليه فإن يوم الثلاثاء غرة شهر رمضان المعظم"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_order_b(self):
        t = "يكون فاتح شهر رمضان، أي أول شهر رمضان يوم الثلاثاء"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_completion(self):
        t = "وعليه يكون يوم الإثنين هو المتمم لشهر شعبان"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_harakat(self):
        t = "يَوْمُ الأَحَدِ أَوَّلُ أَيَّامِ شَهْرِ رَمَضَانَ"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 7))

    def test_other_month_ignored(self):
        t = "يوم الثلاثاء أول أيام شهر شوال"
        self.assertIsNone(announce.read(t, 1448, 9))

    def test_far_weekday_ignored(self):  # Thursday is not within a day of Umm al-Qura's Monday
        self.assertIsNone(announce.read("يوم الخميس أول أيام شهر رمضان", 1448, 9))

    def test_conflict(self):
        t = "يوم الإثنين أول أيام شهر رمضان. يوم الثلاثاء أول أيام شهر رمضان"
        self.assertIsNone(announce.read(t, 1448, 9))


class Window(unittest.TestCase):
    def test_turn(self):
        self.assertEqual(crawl.target(date(2027, 2, 6)), (1448, 9))   # 29 Sha'ban
        self.assertEqual(crawl.target(date(2027, 2, 10)), (1448, 9))  # 3 Ramadan
        self.assertIsNone(crawl.target(date(2027, 2, 20)))


if __name__ == "__main__":
    unittest.main()
