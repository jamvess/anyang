"""Typed settings: environment variables + config/learning.yaml + config/ai.yaml +
config/messages.yaml.

Every threshold of the learning model and every model-routing choice lives in the
YAML files (root CLAUDE.md rules 5 and 3). The models below mirror those files with
``extra="forbid"`` so a renamed or misspelled key fails at startup instead of being
silently ignored.
"""

import itertools
import re
import string
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# apps/api/app/settings.py -> repo root
_REPO_ROOT = Path(__file__).resolve().parents[3]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# --- config/learning.yaml (specs/system/learning-model.md) -------------------


class BktConfig(_Strict):
    p_init: float = Field(ge=0, le=1)
    p_transit: float = Field(ge=0, le=1)
    p_guess: float = Field(ge=0, le=1)
    p_slip: float = Field(ge=0, le=1)
    mastery_threshold: float = Field(ge=0, le=1)
    weak_below: float = Field(ge=0, le=1)
    count_only_independent: bool


class LevelsConfig(_Strict):
    show: list[str]


class DoneConfig(_Strict):
    require_exam_skills_covered: bool
    require_all_skills_if_no_past_exam: bool
    min_independent_correct_per_skill: int = Field(ge=1)
    three_star_final_difficulty: int
    two_star_final_difficulty: int
    one_star_final_difficulty: int
    tight_mode_two_star_difficulty: int


class ParkConfig(_Strict):
    max_problems_per_skill_per_day: int = Field(ge=1)
    max_fail_streak_per_skill: int = Field(ge=1)
    return_after_sessions: int = Field(ge=1)


class SpacingConfig(_Strict):
    first_gap_days: float = Field(gt=0)
    growth_factor: float = Field(gt=1)
    max_gap_ratio_of_days_left: float = Field(gt=0, le=1)
    min_gap_days: float = Field(gt=0)
    reset_on_wrong: bool
    review_slots_at_session_start: int = Field(ge=0)


class StarsConfig(_Strict):
    # Bounds fail at startup instead of at the topics.importance check (0-3) in an ingestion.
    three_star_min_r: float = Field(gt=0, le=1)  # 0 would give ★★★ to topics never seen
    prerequisite_of_three_star_gets: int = Field(ge=1, le=3)
    # One method only: a typo fails at startup, not in an ingestion (compute-importance AC-19).
    no_past_exam_method: Literal["page_terciles"]


class ReadinessConfig(_Strict):
    weight: str
    exclude_zero_star: bool


class PlannerConfig(_Strict):
    problems_per_skill: str
    default_minutes_per_problem: float = Field(gt=0)
    default_daily_minutes: float = Field(gt=0)
    default_session_minutes: float = Field(gt=0)
    tight_ratio: float = Field(gt=0)
    triage_ratio: float = Field(gt=0)
    triage_days_left: int = Field(ge=0)
    final_mode_days_left: int = Field(ge=0)
    interleave_every_n_practice: int = Field(ge=1)
    # self-rating-stars.md §2.6: a pending self-rating at or above this gets a check first
    self_rating_check_from_stars: int = Field(ge=1)
    self_rating_check_problems: int = Field(ge=1)


class SelfRatingConfig(_Strict):
    """Mastery stars 1..max_stars and the self-rating (specs/features/planner/self-rating-stars.md
    §2.2-2.4 · learning-model.md v1.9). Broken shapes fail at startup (AC-config)."""

    max_stars: int = Field(ge=2)
    mastery_by_star: dict[int, Annotated[float, Field(ge=0, le=1)]]
    star_band_edges: list[Annotated[float, Field(ge=0, le=1)]]

    @model_validator(mode="after")
    def _shape(self) -> Self:
        if set(self.mastery_by_star) != set(range(1, self.max_stars + 1)):
            raise ValueError(f"mastery_by_star needs stars 1..{self.max_stars}")
        edges = self.star_band_edges
        if len(edges) != self.max_stars - 1:
            raise ValueError(f"star_band_edges needs {self.max_stars - 1} values")
        if any(a >= b for a, b in itertools.pairwise(edges)):
            raise ValueError("star_band_edges must be strictly ascending")
        return self


class OcrConfig(_Strict):
    always_confirm: bool


class CheckerConfig(_Strict):
    sympy_timeout_seconds: float = Field(gt=0)
    sympy_workers: int = Field(ge=1)
    numeric_rel_tolerance: float = Field(ge=0)
    max_generate_retries: int = Field(ge=0)
    min_working_lines: int = Field(ge=1)


# The planner's modes (ai-orchestration §2.5 · `app.domain.bkt.Mode` is this one).
Mode = Literal["normal", "tight", "triage", "final"]


class BuddyQuota(_Strict):
    low: int = Field(ge=0)
    med: int = Field(ge=0)
    high: int = Field(ge=0)


class BuddyConfig(_Strict):
    quota_per_topic: BuddyQuota
    min_user_turns_between: int = Field(ge=0)
    encourage_fail_streak: int = Field(ge=1)
    halve_quota_in_modes: list[Mode]  # buddy-rules.md §10 item 7: a typo fails at start


class SessionConfig(_Strict):
    idle_minutes_to_end: float = Field(gt=0)
    context_recent_turns: int = Field(ge=1)
    token_budget: int = Field(ge=1)
    grounding_chunks: int = Field(ge=0)
    avoid_recent_problems: int = Field(ge=0)


class TutoringConfig(_Strict):
    """The hint ladder (specs/features/tutor/demo-room.md §2 K)."""

    max_hints_before_solution: int = Field(ge=0)


class StagesConfig(_Strict):
    """Problem difficulty per stage (specs/features/tutor/stage-machine.md §2.2)."""

    probe_difficulty: int = Field(ge=1)
    practice_start_difficulty: int = Field(ge=1)
    verify_difficulty_drop: int = Field(ge=0)


class LearningConfig(_Strict):
    version: float
    bkt: BktConfig
    levels: LevelsConfig
    done: DoneConfig
    park: ParkConfig
    spacing: SpacingConfig
    stars: StarsConfig
    readiness: ReadinessConfig
    planner: PlannerConfig
    self_rating: SelfRatingConfig
    ocr: OcrConfig
    checker: CheckerConfig
    buddy: BuddyConfig
    session: SessionConfig
    tutoring: TutoringConfig
    stages: StagesConfig

    @model_validator(mode="after")
    def _check_from_within_stars(self) -> Self:
        # a higher value would switch the check off silently (self-review #185)
        if self.planner.self_rating_check_from_stars > self.self_rating.max_stars:
            raise ValueError("planner.self_rating_check_from_stars must not exceed max_stars")
        return self


# --- config/ai.yaml (specs/system/ai-orchestration.md §2.10) -----------------


class TierConfig(_Strict):
    primary: str
    fallback: str | None


class PurposeConfig(_Strict):
    tier: str
    temperature: float = Field(ge=0, le=2)
    max_tokens: int = Field(ge=1)
    timeout_s: float = Field(gt=0)
    prompt: str
    stream: bool = False
    # Gemini 3 thinking level. Thinking tokens count inside max_tokens, so transcription
    # purposes use "low" (PoC P3: one exam page used ~4,000 tokens by default, 396 on low).
    # "minimal" is the lowest level of Gemini 3 Flash (P4-lite: tutor_reply TTFT).
    thinking: Literal["minimal", "low", "medium", "high"] | None = None


class CircuitBreakerConfig(_Strict):
    failure_rate_threshold: float = Field(gt=0, le=1)
    minimum_calls: int = Field(ge=1)
    sliding_window_calls: int = Field(ge=1)
    open_seconds: float = Field(gt=0)

    @model_validator(mode="after")
    def _window_holds_minimum(self) -> Self:
        # The window keeps sliding_window_calls results, so a larger minimum could never be met.
        if self.minimum_calls > self.sliding_window_calls:
            raise ValueError("minimum_calls must not exceed sliding_window_calls")
        return self


class GatewayConfig(_Strict):
    retries: int = Field(ge=0)
    retry_backoff_seconds: float = Field(ge=0)
    max_retry_wait_seconds: float = Field(ge=0)
    # 429 tables (gateway-rate-limit-backoff.md §2.1): one wait per retry after a 429.
    rate_limit_waits_seconds: list[Annotated[float, Field(ge=0)]]
    rate_limit_waits_stream_seconds: list[Annotated[float, Field(ge=0)]]
    schema_retries: int = Field(ge=0)
    circuit_breaker: CircuitBreakerConfig


class GuardsConfig(_Strict):
    max_message_chars: int = Field(ge=1)
    rate_limit_messages_per_minute: int = Field(ge=1)
    max_image_mb: int = Field(gt=0)  # api.md Room.limits sends it as an integer
    max_material_mb: int = Field(gt=0)
    max_audio_seconds: float = Field(gt=0)
    max_attachment_name_chars: int = Field(ge=1)  # grapheme clusters, data-model.md
    max_exam_prep_title_chars: int = Field(ge=1)  # grapheme clusters, api.md v1.14
    max_persona_text_chars: int = Field(ge=1)  # persona params that reach the prompt
    max_topic_name_chars: int = Field(ge=1)  # grapheme clusters, scope-edit-chat.md §2.2
    max_scope_reason_chars: int = Field(ge=1)  # grapheme clusters, scope-edit-chat.md §2.2
    answer_leak_check: bool
    # answer-leak-stream.md §2.3
    answer_leak_retries: int = Field(ge=0)
    answer_leak_retry_prompt: str = Field(min_length=1)


class TargetsConfig(_Strict):
    ttft_p95_seconds: float = Field(gt=0)
    cost_per_session_thb: float = Field(gt=0)


class RetentionConfig(_Strict):
    audio_days: int = Field(ge=0)
    full_prompt_days: int = Field(ge=0)


class EmbeddingConfig(_Strict):
    timeout_s: float = Field(gt=0)
    batch_size: int = Field(ge=1)
    # Must match chunks.embedding vector(n) in the data model; None keeps the model's own size.
    dimensions: int | None = Field(default=None, ge=1)


class IngestionConfig(_Strict):
    """Reading files into pages and chunks (specs/features/scope/ingestion.md §2.3)."""

    min_thai_share: float = Field(ge=0, le=1)
    render_dpi: int = Field(ge=1)
    classify_pages: int = Field(ge=1)
    chunk_min_tokens: int = Field(ge=1)
    chunk_max_tokens: int = Field(ge=1)
    chunk_max_pages: int = Field(ge=1)
    thai_chars_per_token: float = Field(gt=0)
    storage_read_attempts: int = Field(ge=1)
    storage_read_backoff_s: float = Field(ge=0)

    @model_validator(mode="after")
    def _min_below_max(self) -> "IngestionConfig":
        if self.chunk_min_tokens > self.chunk_max_tokens:
            raise ValueError("ingestion.chunk_min_tokens must not exceed chunk_max_tokens")
        return self


class AIConfig(_Strict):
    version: str
    tiers: dict[str, TierConfig]
    purposes: dict[str, PurposeConfig]
    ingestion: IngestionConfig
    embedding: EmbeddingConfig
    gateway: GatewayConfig
    guards: GuardsConfig
    targets: TargetsConfig
    retention: RetentionConfig

    @model_validator(mode="after")
    def _purposes_use_known_tiers(self) -> "AIConfig":
        unknown = {name: p.tier for name, p in self.purposes.items() if p.tier not in self.tiers}
        if unknown:
            raise ValueError(f"purposes reference undefined tiers: {unknown}")
        return self


# --- environment ---------------------------------------------------------------


class EnvSettings(BaseSettings):
    """Backend variables from .env.example (local: repo-root .env; cloud: Secret Manager).

    Keep in sync with .env.example; NEXT_PUBLIC_* belong to apps/web and are ignored here.
    """

    model_config = SettingsConfigDict(
        env_file=_REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Paths to repo-root folders; the Docker image overrides them (commented out in .env.example).
    config_dir: Path = _REPO_ROOT / "config"
    prompts_dir: Path = _REPO_ROOT / "prompts"

    # --- App ---
    app_env: Literal["local", "test", "staging", "production"] = "local"
    # CORS (room-http.md OQ6): exact origins, comma-separated, plus one regex for Vercel previews.
    cors_allow_origins: Annotated[list[str], NoDecode] = ["http://localhost:3000"]
    cors_allow_origin_regex: str = ""

    @field_validator("cors_allow_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("cors_allow_origins")
    @classmethod
    def _check_origins(cls, origins: list[str]) -> list[str]:
        # CORS compares origins exactly, so "*" or a trailing "/" is always a mistake here.
        if not origins:
            raise ValueError("CORS_ALLOW_ORIGINS must list at least one origin")
        for origin in origins:
            if "*" in origin or origin.endswith("/"):
                raise ValueError(f"CORS origin must be exact, no '*' or trailing '/': {origin!r}")
        return origins

    @field_validator("cors_allow_origin_regex")
    @classmethod
    def _check_origin_regex(cls, pattern: str) -> str:
        if pattern:
            re.compile(pattern)
        return pattern

    # --- Supabase ---
    supabase_url: str = ""
    supabase_anon_key: SecretStr = SecretStr("")
    supabase_service_role_key: SecretStr = SecretStr("")
    database_url: SecretStr = SecretStr("")
    # Every request outside app.auth.PUBLIC_PATHS needs a Supabase JWT (api-auth.md §2.3).
    # False only until the web sends tokens: then a request without one gets no tenant.
    auth_required: bool = True

    @model_validator(mode="after")
    def _auth_needs_supabase(self) -> "EnvSettings":
        # Fail at boot, not on the first request (api-auth.md AC-8).
        if self.auth_required and not (
            self.supabase_url and self.supabase_anon_key.get_secret_value()
        ):
            raise ValueError(
                "AUTH_REQUIRED=true needs SUPABASE_URL and SUPABASE_ANON_KEY to check tokens"
            )
        return self

    # --- AI providers ---
    ai_provider: Literal["fake", "live"] = "fake"
    ai_model_override: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    google_cloud_project: str = ""
    google_cloud_location: str = ""
    anthropic_api_key: SecretStr = SecretStr("")
    mathpix_app_id: str = ""
    mathpix_app_key: SecretStr = SecretStr("")

    # --- Observability ---
    sentry_dsn: SecretStr = SecretStr("")
    log_level: Literal["debug", "info", "warning", "error", "critical"] = "info"


# --- config/messages.yaml (room-sessions-db.md §2.8) --------------------------------------

# The placeholders each greeting template may use (spec §2.8 table).
_GREETING_PLACEHOLDERS: dict[str, frozenset[str]] = {
    "hello_named": frozenset({"user_name"}),
    "hello_anonymous": frozenset(),
    "days_left_many": frozenset({"days_left", "prep_name"}),
    "exam_today": frozenset({"prep_name"}),
    "exam_passed": frozenset({"prep_name"}),
    "invite": frozenset(),
}


def _placeholders(template: str) -> set[str]:
    """Field names of a str.format template; a conversion, a format spec or a positional or
    dotted field is refused, so a template can only take plain named values."""
    names: set[str] = set()
    for _, name, spec, conversion in string.Formatter().parse(template):
        if name is None:
            continue
        if spec or conversion or not name.isidentifier():
            raise ValueError(f"placeholder {{{name}}} must be a plain name")
        names.add(name)
    return names


class RoomGreetingConfig(_Strict):
    hello_named: str
    hello_anonymous: str
    days_left_many: str
    exam_today: str
    exam_passed: str
    invite: str

    @model_validator(mode="after")
    def _known_placeholders(self) -> "RoomGreetingConfig":
        for key, allowed in _GREETING_PLACEHOLDERS.items():
            unknown = _placeholders(getattr(self, key)) - allowed
            if unknown:
                raise ValueError(f"room_greeting.{key}: unknown placeholders {sorted(unknown)}")
        return self


_END_OFFERS = ("end_offer_ready", "end_offer_time", "end_offer_goal")
_END_BUTTON = "จบการติว"  # apps/web/components/chat/strings.ts `endSession`
_GENDERED_ENDINGS = ("ครับ", "ค่ะ", "คะ")
_OFF_SCOPE_LINES = ("off_scope_problem", "off_scope_chat")
# What SM-10 asks each of them to say: outside the scope, it can be added, back to the old one.
_OFF_SCOPE_PARTS = ("นอกขอบเขต", "เพิ่ม", "กลับมา")


class RoomTextsConfig(_Strict):
    """Room lines that code sends (room-problems-db.md §2.3 item 7 · session-end-db.md §2.3)."""

    no_problem: str = Field(min_length=1)
    session_summary_answered: str = Field(min_length=1)
    session_summary_empty: str = Field(min_length=1)
    session_summary_unknown: str = Field(min_length=1)
    # progress-mid-session.md §2.1, §2.3
    progress_phrases: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    progress_summary: str = Field(min_length=1)
    progress_summary_exam_day: str = Field(min_length=1)
    progress_back_to_problem: str = Field(min_length=1)
    progress_unavailable: str = Field(min_length=1)
    answer_leak_fallback: str = Field(min_length=1)  # answer-leak-stream.md §2.3 item 3
    # intent-router.md §2.2 item 1, §2.3 item 2 (SA-09)
    distress_phrases: list[Annotated[str, Field(min_length=1)]] = Field(min_length=1)
    distress_reply: str = Field(min_length=1)
    # session-end-offer.md §2.5 (TM-12)
    end_offer_ready: str = Field(min_length=1)
    end_offer_time: str = Field(min_length=1)
    end_offer_goal: str = Field(min_length=1)
    # off-scope-question.md §2.4 (SM-10)
    off_scope_problem: str = Field(min_length=1)
    off_scope_chat: str = Field(min_length=1)

    @model_validator(mode="after")
    def _known_placeholders(self) -> "RoomTextsConfig":
        summary = {"passed", "total", "readiness"}
        allowed = {
            "no_problem": set(),
            "session_summary_answered": {"answers", "right"},
            "session_summary_empty": set(),
            "session_summary_unknown": set(),
            "progress_summary": summary | {"days"},
            "progress_summary_exam_day": summary,
            "progress_back_to_problem": set(),
            "progress_unavailable": set(),
            "answer_leak_fallback": set(),
            "distress_reply": set(),
            **{key: set() for key in (*_END_OFFERS, *_OFF_SCOPE_LINES)},
        }
        for key, names in allowed.items():
            unknown = _placeholders(getattr(self, key)) - names
            if unknown:
                raise ValueError(f"room.{key}: unknown placeholders {sorted(unknown)}")
        return self

    @model_validator(mode="after")
    def _end_offers(self) -> "RoomTextsConfig":
        """session-end-offer.md §2.4 item 2, §2.5: each offer names the button, suits every
        persona, and has its own text, which is how a saved offer is known."""
        texts = {key: getattr(self, key) for key in _END_OFFERS}
        for key, text in texts.items():
            if _END_BUTTON not in text:
                raise ValueError(f"room.{key}: must name the button {_END_BUTTON!r}")
            if any(ending in text for ending in _GENDERED_ENDINGS):
                raise ValueError(f"room.{key}: no gendered ending (every persona says it)")
        if len(set(texts.values())) < len(texts):
            raise ValueError("room.end_offer_*: every reason needs its own text")
        return self

    @model_validator(mode="after")
    def _off_scope_lines(self) -> "RoomTextsConfig":
        """off-scope-question.md §2.4: every part of SM-10 is said, for every persona."""
        for key in _OFF_SCOPE_LINES:
            text = getattr(self, key)
            if missing := [part for part in _OFF_SCOPE_PARTS if part not in text]:
                raise ValueError(f"room.{key}: must say {missing}")
            if any(ending in text for ending in _GENDERED_ENDINGS):
                raise ValueError(f"room.{key}: no gendered ending (every persona says it)")
        return self


class MessagesConfig(_Strict):
    version: str
    room_greeting: RoomGreetingConfig
    room: RoomTextsConfig


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

    env: EnvSettings
    learning: LearningConfig
    ai: AIConfig
    messages: MessagesConfig


def _load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a YAML mapping")
    return data


def load_settings() -> Settings:
    env = EnvSettings()
    return Settings(
        env=env,
        learning=LearningConfig.model_validate(_load_yaml(env.config_dir / "learning.yaml")),
        ai=AIConfig.model_validate(_load_yaml(env.config_dir / "ai.yaml")),
        messages=MessagesConfig.model_validate(_load_yaml(env.config_dir / "messages.yaml")),
    )


@lru_cache
def get_settings() -> Settings:
    return load_settings()
