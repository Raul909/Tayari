"""
Pydantic schemas for API request/response models.
"""

from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime, date
from enum import Enum


# ─── Enums ────────────────────────────────────────────────────────────────────

class RiskLevel(str, Enum):
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    EXTREME = "EXTREME"


class UserRole(str, Enum):
    """Who an advisory is written for: what their day contains decides the advice."""

    GENERAL = "general"
    FARMER = "farmer"
    PASTORALIST = "pastoralist"
    FISHER = "fisher"
    OUTDOOR_WORKER = "outdoor_worker"
    DRIVER = "driver"
    TRADER = "trader"
    HEALTH_WORKER = "health_worker"
    TEACHER = "teacher"
    STUDENT = "student"
    CAREGIVER = "caregiver"
    TRAVELLER = "traveller"
    COMMUNITY_LEADER = "community_leader"
    # The value predates the label: shown as "Local official", and covers any
    # district, county or municipal disaster officer.
    COUNTY_OFFICER = "county_officer"


class Language(str, Enum):
    """
    The languages Tayari writes advice in: each one passed the accuracy
    evaluation in docs/language-accuracy.md. Grouped by where they are spoken.
    """
    ENGLISH = "en"
    # East Africa and the Horn
    SOMALI = "so"
    SWAHILI = "sw"
    ARABIC = "ar"
    # South Asia
    HINDI = "hi"
    BENGALI = "bn"
    URDU = "ur"
    NEPALI = "ne"
    TAMIL = "ta"
    # East and South-East Asia
    CHINESE = "zh"       # Simplified
    JAPANESE = "ja"
    INDONESIAN = "id"
    FILIPINO = "fil"
    VIETNAMESE = "vi"
    THAI = "th"
    # West and Central Asia
    TURKISH = "tr"
    PERSIAN = "fa"
    PASHTO = "ps"
    # The Americas, Africa and beyond
    SPANISH = "es"
    PORTUGUESE = "pt"
    FRENCH = "fr"
    HAITIAN_CREOLE = "ht"

    @classmethod
    def _missing_(cls, value):
        """
        A retired language's code resolves to the language its readers are now
        served in, so saved settings, alert subscriptions, cached URLs and
        older app versions keep working instead of failing validation.
        """
        if isinstance(value, str):
            replacement = RETIRED_LANGUAGES.get(value.strip().lower())
            if replacement is not None:
                return cls(replacement)
        return None


# Languages Tayari used to offer and no longer writes, because the model could
# not write them safely (see docs/language-accuracy.md): output looped, came
# back in the wrong script or as the English source, reversed an instruction,
# or dropped the actions. Each maps to the language its readers most often also
# read, so saved settings, alert subscriptions and older app versions keep
# working. The Ethiopian languages map to English: Amharic itself failed.
RETIRED_LANGUAGES = {
    "aa": "en",    # Afar
    "am": "en",    # Amharic
    "om": "en",    # Oromo
    "dsh": "en",   # Daasanach
    "din": "ar",   # Dinka → Arabic
    "luy": "sw",   # Luhya → Swahili
    "tuv": "sw",   # Turkana → Swahili
    "ha": "en",    # Hausa (Nigeria's official language is English)
    "mg": "fr",    # Malagasy → French, Madagascar's other official language
    "my": "en",    # Burmese
    "ny": "en",    # Chichewa (Malawi's and Zambia's official language is English)
}


def canonical_language(code: str | None) -> str:
    """A stored language code as one Tayari still serves (English if unknown)."""
    try:
        return Language(code).value
    except ValueError:
        return Language.ENGLISH.value


# Advisories in these languages have human-reviewed templates in the repo. When
# the LLM is used instead (any language, but especially the others below), the
# advisory is flagged ai_generated so the UI can show an "AI can make mistakes"
# note. See Advisory.ai_generated.
VERIFIED_LANGUAGES = {Language.ENGLISH, Language.SOMALI, Language.SWAHILI}


class ReportStatus(str, Enum):
    WATER_RISING = "water_rising"
    ROAD_FLOODED = "road_flooded"
    EVACUATING = "evacuating"
    ALL_CLEAR = "all_clear"


# ─── Basin Models ─────────────────────────────────────────────────────────────

class BasinCoordinates(BaseModel):
    """Gauge point coordinates for a river basin."""
    latitude: float
    longitude: float


class UpstreamPoint(BaseModel):
    """Upstream catchment center for rainfall monitoring."""
    latitude: float
    longitude: float


class BasinConfig(BaseModel):
    """Configuration for a monitored river basin."""
    id: str
    name: str
    river: str
    country: str
    gauge_point: BasinCoordinates
    upstream_point: UpstreamPoint
    flood_threshold_m3s: float = Field(description="Discharge threshold for flood (m³/s)")
    warning_threshold_m3s: float = Field(description="Discharge threshold for warning (m³/s)")
    historical_median_m3s: float = Field(description="Long-term median discharge (m³/s)")
    description: str = ""
    languages: list[Language] = Field(
        default_factory=lambda: [Language.ENGLISH],
        description="Locally relevant advisory languages, mother-tongue first",
    )


class BasinSummary(BaseModel):
    """Basin with current risk level for list view."""
    id: str
    name: str
    river: str
    country: str
    latitude: float
    longitude: float
    current_risk: RiskLevel = RiskLevel.LOW
    current_discharge: Optional[float] = None
    flood_probability: Optional[float] = None
    last_updated: Optional[datetime] = None
    languages: list[Language] = Field(default_factory=lambda: [Language.ENGLISH])


# ─── Forecast Models ──────────────────────────────────────────────────────────

class DailyDischarge(BaseModel):
    """Single day discharge data."""
    date: date
    discharge_mean: Optional[float] = None
    discharge_max: Optional[float] = None
    discharge_min: Optional[float] = None
    discharge_median: Optional[float] = None


class DischargeTimeSeries(BaseModel):
    """Time series of discharge data."""
    basin_id: str
    data: list[DailyDischarge]
    flood_threshold: float
    warning_threshold: float
    historical_median: float


class FloodRiskScore(BaseModel):
    """ML model output: flood risk assessment."""
    basin_id: str
    risk_level: RiskLevel
    probability: float = Field(ge=0, le=1, description="Flood probability 0-1")
    probabilities_7day: list[float] = Field(description="Daily probabilities for next 7 days")
    threshold_exceedance_days: Optional[int] = Field(
        None, description="Estimated days until flood threshold crossed"
    )
    confidence: float = Field(ge=0, le=1, default=0.5)
    model_features: Optional[dict] = Field(None, description="Key features used by model")
    generated_at: datetime


# ─── Impact Models ────────────────────────────────────────────────────────────

class InfrastructureItem(BaseModel):
    """A school, clinic, or other infrastructure at risk."""
    name: str
    type: str  # school, clinic, hospital, market
    latitude: float
    longitude: float
    distance_to_river_km: Optional[float] = None


class ImpactAssessment(BaseModel):
    """Impact-based forecast: who and what is at risk."""
    basin_id: str
    risk_level: RiskLevel
    estimated_population_at_risk: int
    schools_at_risk: int
    clinics_at_risk: int
    hospitals_at_risk: int
    markets_at_risk: int
    infrastructure_details: list[InfrastructureItem] = []
    flood_zone_km: float = Field(description="Buffer radius from river in km")


# ─── Advisory Models ──────────────────────────────────────────────────────────

class Advisory(BaseModel):
    """AI-generated multilingual advisory."""
    basin_id: str
    risk_level: RiskLevel
    role: UserRole
    language: Language
    title: str
    body: str
    actions: list[str] = Field(description="Specific actions to take")
    generated_at: datetime
    valid_until: datetime
    ai_generated: bool = Field(
        default=False,
        description="True when written by the AI model (may contain mistakes); False for human-reviewed templates",
    )
    voice_note_url: Optional[str] = Field(
        default=None,
        description="URL to the generated or uploaded audio warning"
    )
    requires_recording: bool = Field(
        default=False,
        description="True if automated TTS failed or language is low-resource, requiring human recording"
    )


# ─── Alert Models ─────────────────────────────────────────────────────────────

class AlertRequest(BaseModel):
    """Request to send an alert."""
    basin_id: str
    role: UserRole = UserRole.GENERAL
    language: Language = Language.ENGLISH
    phone_numbers: list[str] = Field(
        min_length=1, max_length=3, description="Phone numbers in international format"
    )


class AlertResponse(BaseModel):
    """Result of sending an alert."""
    success: bool
    message: str
    sms_count: int = 0
    advisory_preview: str = ""


class AlertRecord(BaseModel):
    """Historical alert record."""
    id: int
    basin_id: str
    risk_level: RiskLevel
    role: UserRole
    language: Language
    recipients_count: int
    sent_at: datetime
    advisory_text: str


# ─── Community Report Models ─────────────────────────────────────────────────

class ReportSubmission(BaseModel):
    """Community report from the field."""
    basin_id: str
    status: ReportStatus
    latitude: float
    longitude: float
    description: Optional[str] = None
    reporter_name: Optional[str] = None
    photo_url: Optional[str] = None


class ReportEdit(BaseModel):
    """Editable fields on a community report. All optional — only sent fields change."""
    status: Optional[ReportStatus] = None
    description: Optional[str] = None
    reporter_name: Optional[str] = None


class AdviceSubmission(BaseModel):
    """Advice or guidance to attach to a community report."""
    message: str = Field(min_length=2, max_length=1000)
    author_name: Optional[str] = None
    author_role: Optional[str] = None


class ReportAdvice(BaseModel):
    """Stored advice on a community report."""
    id: int
    message: str
    author_name: Optional[str] = None
    author_role: Optional[str] = None
    created_at: datetime


class CommunityReport(BaseModel):
    """Stored community report."""
    id: int
    basin_id: str
    status: ReportStatus
    latitude: float
    longitude: float
    description: Optional[str] = None
    reporter_name: Optional[str] = None
    photo_url: Optional[str] = None
    submitted_at: datetime
    advice: list[ReportAdvice] = Field(default_factory=list)


# ─── Full Forecast Response ───────────────────────────────────────────────────

class FullForecast(BaseModel):
    """Complete forecast for a basin — combines all data."""
    basin: BasinSummary
    discharge: DischargeTimeSeries
    risk: FloodRiskScore
    impact: ImpactAssessment
    recent_reports: list[CommunityReport] = []
    advisory: Optional[Advisory] = None

# ─── Chat Response ────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str = Field(max_length=500)
    role: UserRole = UserRole.GENERAL
    language: Language = Language.ENGLISH
    session_messages: list[dict] = Field(
        default_factory=list, max_length=20, description="Prior [{role, content}] turns"
    )
    # Ignored: the user is taken from the session token, never from the body —
    # accepting an id here let anyone read anyone's chat memory. Kept so older
    # app versions that still send it are not rejected.
    user_id: Optional[str] = None

class ChatResponse(BaseModel):
    reply: str
    messages_remaining: int


# ─── Auth and User Models ─────────────────────────────────────────────────────

class UserProfile(BaseModel):
    id: str
    email: Optional[str] = None
    display_name: Optional[str] = None
    preferred_role: str
    preferred_language: str
    created_at: datetime

class SavedBasinResponse(BaseModel):
    basin_id: str
    created_at: datetime


class SavedPlaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    country: Optional[str] = Field(default=None, max_length=80)
    country_code: Optional[str] = Field(default=None, max_length=2)


class SavedPlaceResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    name: str
    latitude: float
    longitude: float
    country: Optional[str] = None
    country_code: Optional[str] = None
    created_at: datetime

class UserPrefsResponse(BaseModel):
    phone_number: Optional[str] = None
    sms_language: str
    sms_role: str
    notify_risk_level: str

class UserPrefsUpdate(BaseModel):
    phone_number: Optional[str] = None
    sms_language: Optional[str] = None
    sms_role: Optional[str] = None
    notify_risk_level: Optional[str] = None


class UserProfileUpdate(BaseModel):
    """PUT /user/me body. Field constraints mirror the user_profiles DB columns
    (display_name String(120), preferred_role String(32), preferred_language
    String(8)) so a bad value 422s here instead of raising a DataError on commit."""
    display_name: Optional[str] = Field(default=None, max_length=120)
    preferred_role: Optional[UserRole] = None
    preferred_language: Optional[Language] = None
