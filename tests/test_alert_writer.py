"""The model may word the alert, but code decides whether its draft can be used."""
import alert_writer as aw
from risk_engine.assessment import assess

mk = lambda label, mm, el: {"label": label, "precip_mm": mm, "elevation_m": el}
ELEVATED = assess({"name": "Irbid", "lat": 32.556, "lon": 35.85}, mk("Irbid", [0.2] * 6 + [0] * 18, 600),
                  [mk("Huwwara", [4, 5, 4, 3, 2, 1] + [0] * 18, 760)], ["test"])


class FakeModel:
    def __init__(self, text):
        self.text = text

    def invoke(self, prompt):
        return type("Answer", (), {"content": self.text})()


def test_good_draft_from_the_model_is_used():
    good = '{"ar": "متوقع 19 ملم مطر أعلى الوادي خلال 6 ساعات. ابتعد عن الأودية واتبع الدفاع المدني 911.", ' \
           '"en": "19 mm of rain expected upstream in 6 hours. Stay away from wadis; follow the Civil Defence (911)."}'
    out = aw.write_alert(FakeModel(good), ELEVATED)
    assert out["by"] == "ai" and out["problems"] == []


def test_invented_number_is_rejected():
    bad = '{"ar": "متوقع 80 ملم! ابتعد واتصل 911", "en": "80 mm expected! Call 911"}'
    out = aw.write_alert(FakeModel(bad), ELEVATED)
    assert out["by"] == "template"
    assert any("80" in p for p in out["problems"])


def test_arabic_digits_are_checked_too():
    bad = '{"ar": "متوقع ٨٠ ملم، اتبع الدفاع المدني ٩١١", "en": "Follow the Civil Defence (911)."}'
    assert aw.write_alert(FakeModel(bad), ELEVATED)["by"] == "template"


def test_no_model_uses_the_template():
    out = aw.write_alert(None, ELEVATED)
    assert out["by"] == "template" and "911" in out["ar"] and "19" in out["en"]


def test_broken_answer_never_crashes():
    assert aw.write_alert(FakeModel("not json at all"), ELEVATED)["by"] == "template"
