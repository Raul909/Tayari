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
    FARMER = "farmer"
    PASTORALIST = "pastoralist"
    COUNTY_OFFICER = "county_officer"
    COMMUNITY_LEADER = "community_leader"
    TEACHER = "teacher"
    STUDENT = "student"
    GENERAL = "general"


class Language(str, Enum):
    ENGLISH = "en"
    SOMALI = "so"
    SWAHILI = "sw"
    AMHARIC = "am"
    OROMO = "om"
    ARABIC = "ar"        # Sudanese / Juba Arabic (Blue Nile, White Nile)
    AFAR = "aa"          # Afar lowlands (Awash / Dubti)
    DINKA = "din"        # Jonglei / Bor (White Nile)
    DAASANACH = "dsh"    # Lower Omo / Omorate
    LUHYA = "luy"        # Budalangi / Lake Victoria basin (Nzoia)
    TURKANA = "tuv"      # Lake Turkana shore


# Advisories in these languages have human-reviewed templates in the repo. When
# the LLM is used instead (any language, but especially the others below), the
# advisory is flagged ai_generated so the UI can show an "AI can make mistakes"
# note. See Advisory.ai_generated.
VERIFIED_LANGUAGES = {Language.ENGLISH, Language.SOMALI, Language.SWAHILI}

# Languages that do not have reliable automated text-to-speech support
# and therefore strictly require human-in-the-loop manual voice recording.
LOW_RESOURCE_LANGUAGES = {Language.DAASANACH, Language.DINKA, Language.AFAR, Language.LUHYA, Language.TURKANA}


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
