"""HYDRA configuration: supported areas, thresholds and settings."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = Path(os.getenv("HYDRA_DB_PATH", DATA_DIR / "hydra.db"))
TIMEZONE = "Asia/Amman"


@dataclass(frozen=True)
class Point:
    lat: float
    lon: float
    label: str = ""


@dataclass(frozen=True)
class Area:
    id: str
    name_en: str
    name_ar: str
    site: Point                      # where people are exposed
    upstream: tuple[Point, ...]      # representative points of the contributing catchment
    kind: str = "wadi"               # "wadi" or "urban"
    pilot: bool = False
    note_en: str = ""
    note_ar: str = ""

    def name(self, lang: str) -> str:
        return self.name_ar if lang == "ar" else self.name_en

    @property
    def all_points(self) -> list[Point]:
        return [self.site, *self.upstream]


AREAS: dict[str, Area] = {a.id: a for a in [
    Area(
        id="zarqa_main", name_en="Wadi Zarqa Ma'in (pilot basin)", name_ar="وادي زرقاء ماعين (الحوض التجريبي)",
        site=Point(31.615, 35.585, "Zarqa Ma'in outlet / Dead Sea road"),
        upstream=(Point(31.685, 35.735, "Ma'in"), Point(31.718, 35.795, "Madaba"),
                  Point(31.640, 35.680, "Upper Zarqa Ma'in"), Point(31.790, 35.810, "Hisban")),
        pilot=True,
        note_en="Pilot basin of the HYDRA proposal (2018 school-trip incident).",
        note_ar="الحوض التجريبي لمقترح HYDRA (حادثة الرحلة المدرسية 2018).",
    ),
    Area(
        id="dead_sea", name_en="Dead Sea (Sweimeh)", name_ar="البحر الميت (السويمة)",
        site=Point(31.785, 35.590, "Sweimeh"),
        upstream=(Point(31.870, 35.820, "Na'ur"), Point(31.980, 35.750, "Wadi Shu'ayb"),
                  Point(31.760, 35.700, "Siyagha / lower Wadi Hisban")),
    ),
    Area(
        id="amman", name_en="Amman", name_ar="عمّان", kind="urban",
        site=Point(31.952, 35.934, "Downtown Amman (Ras al-Ain)"),
        upstream=(Point(31.990, 35.860, "Sweileh"), Point(31.900, 35.880, "Wadi as-Seer")),
    ),
    Area(
        id="zarqa", name_en="Zarqa", name_ar="الزرقاء", kind="urban",
        site=Point(32.072, 36.088, "Zarqa city"),
        upstream=(Point(31.985, 35.960, "Amman (Seil Amman)"), Point(32.020, 36.030, "Russeifa")),
    ),
    Area(
        id="irbid", name_en="Irbid", name_ar="إربد", kind="urban",
        site=Point(32.556, 35.850, "Irbid city"),
        upstream=(Point(32.480, 35.860, "Huwwara"), Point(32.520, 35.800, "Kufr Yuba")),
    ),
    Area(
        id="madaba", name_en="Madaba", name_ar="مادبا",
        site=Point(31.718, 35.795, "Madaba city"),
        upstream=(Point(31.770, 35.830, "Hisban plateau"), Point(31.690, 35.840, "East Madaba")),
    ),
    Area(
        id="mujib", name_en="Wadi Mujib", name_ar="وادي الموجب",
        site=Point(31.466, 35.572, "Mujib outlet"),
        upstream=(Point(31.500, 35.780, "Dhiban"), Point(31.350, 35.750, "Upper Mujib"),
                  Point(31.420, 35.900, "Wadi Wala junction")),
    ),
    Area(
        id="petra", name_en="Petra (Wadi Musa)", name_ar="البترا (وادي موسى)",
        site=Point(30.322, 35.444, "Petra Siq"),
        upstream=(Point(30.320, 35.480, "Wadi Musa town"), Point(30.300, 35.520, "Taybeh road")),
    ),
    Area(
        id="aqaba", name_en="Aqaba", name_ar="العقبة", kind="urban",
        site=Point(29.532, 35.006, "Aqaba city"),
        upstream=(Point(29.650, 35.080, "Wadi Yutm"), Point(29.800, 35.250, "Upper Wadi Yutm")),
    ),
]}

DEFAULT_AREA = "zarqa_main"


@dataclass(frozen=True)
class Thresholds:
    """Provisional thresholds (mm of effective rain). To be calibrated in the hindcast."""
    moderate: float = 5.0
    high: float = 15.0
    severe: float = 30.0
    intensity_moderate: float = 8.0   # mm/h, any upstream point
    intensity_high: float = 20.0      # mm/h
    upstream_contrast_ratio: float = 2.0  # upstream window rain vs. site rain
    min_completeness: float = 0.9     # share of non-missing hourly values required
    max_plausible_mm_h: float = 150.0


THRESHOLDS = Thresholds()


@dataclass
class Settings:
    llm_provider: str = field(default_factory=lambda: os.getenv("HYDRA_LLM_PROVIDER", "").lower())
    anthropic_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    openai_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    llm_model: str = field(default_factory=lambda: os.getenv("HYDRA_LLM_MODEL", ""))
    smtp_host: str = field(default_factory=lambda: os.getenv("HYDRA_SMTP_HOST", "smtp.gmail.com"))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("HYDRA_SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: os.getenv("HYDRA_SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("HYDRA_SMTP_PASSWORD", ""))
    test_email_to: str = field(default_factory=lambda: os.getenv("HYDRA_TEST_EMAIL_TO", ""))
    twilio_sid: str = field(default_factory=lambda: os.getenv("TWILIO_ACCOUNT_SID", ""))
    twilio_token: str = field(default_factory=lambda: os.getenv("TWILIO_AUTH_TOKEN", ""))
    twilio_from: str = field(default_factory=lambda: os.getenv("TWILIO_FROM_NUMBER", ""))
    test_sms_to: str = field(default_factory=lambda: os.getenv("HYDRA_TEST_SMS_TO", ""))
    eoc_passcode: str = field(default_factory=lambda: os.getenv("HYDRA_EOC_PASSCODE", ""))
    approval_timeout_min: int = field(default_factory=lambda: int(os.getenv("HYDRA_APPROVAL_TIMEOUT_MIN", "120")))
    http_timeout_s: float = field(default_factory=lambda: float(os.getenv("HYDRA_HTTP_TIMEOUT_S", "15")))

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_user and self.smtp_password and self.test_email_to)

    @property
    def sms_configured(self) -> bool:
        return bool(self.twilio_sid and self.twilio_token and self.twilio_from and self.test_sms_to)


def load_settings() -> Settings:
    """Read settings from environment, after loading a local .env and Streamlit secrets if present."""
    _load_dotenv(ROOT / ".env")
    _load_streamlit_secrets()
    return Settings()


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _load_streamlit_secrets() -> None:
    try:
        import streamlit as st
        secrets = dict(st.secrets)
    except Exception:
        return
    for key, value in secrets.items():
        if isinstance(value, (str, int, float)):
            os.environ.setdefault(key, str(value))
