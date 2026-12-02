"""Scope edit by chat, the pure part (specs/features/scope/scope-edit-chat.md §2.1 item 3, §2.2,
§2.2a, §2.3, §2.6, §2.7 · ai-orchestration.md §2.3.6).

Code decides, the LLM speaks (CLAUDE.md rule 1): A8 `scope_edit` proposes actions on short keys
(`t3`, `t3.s2`); this module maps them back, checks every one against the whitelist and the
limits of config/ai.yaml → guards, and computes the new state, the change rows and the card
patches. All or nothing (§10 item 4): the first action that fails refuses the whole message, with
a reason the room turns into a retry message. No I/O.

"importance" is the 0-3 value from past exams. The card's wire field is still `stars` (§10 item 1
(ข)); only `patches` uses that name.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal
from uuid import UUID

from app.domain.stars import TopicImportance, TopicIn
from app.settings import GuardsConfig
from app.text import count_graphemes

# The range of topics.importance outside "excluded" (SQL check of 0001: 0-3; 0 = excluded).
_MIN_IMPORTANCE = 1
_MAX_IMPORTANCE = 3
_EXCLUDED_IMPORTANCE = 0

TOPIC_OPS = ("set_importance", "exclude", "include", "rename", "reorder")
SKILL_OPS = ("exclude_skill", "include_skill")
OPS = (*TOPIC_OPS, "add_topic", *SKILL_OPS)
# ops whose scope_changes row says the importance (with_importance: no `system` row for them)
IMPORTANCE_OPS = ("set_importance", "exclude", "include", "add_topic")

RefusalReason = Literal[
    "unknown_topic",
    "unknown_skill",
    "topic_excluded",
    "duplicate_name",
    "name_too_long",
    "empty_name",
    "invalid",
    "scope_changed",
]

# §2.2a · user-facing text (Thai); the wording is May's to decide. {name} comes from the DB.
RETRY_MESSAGE = "ขอโทษนะ ยังไม่แน่ใจว่าหมายถึงหัวข้อไหนหรือให้ปรับยังไง ช่วยบอกอีกทีได้ไหม"
_RETRY_BY_REASON: dict[str, str] = {
    "unknown_topic": "หาหัวข้อที่พูดถึงไม่เจอ ช่วยบอกชื่อหัวข้ออีกทีได้ไหม",
    "unknown_skill": "หาประเภทโจทย์ที่พูดถึงไม่เจอในหัวข้อนี้ ช่วยบอกอีกทีได้ไหม",
    "topic_excluded": (
        'หัวข้อ "{name}" ถูกตัดออกอยู่ ต้องเอากลับเข้าขอบเขตก่อนถึงจะปรับความสำคัญได้ จะเอากลับมาไหม'
    ),
    "duplicate_name": 'มีหัวข้อชื่อ "{name}" อยู่แล้ว ใช้ชื่ออื่นได้ไหม',
    "name_too_long": "ชื่อหัวข้อยาวไป ขอสั้นลงหน่อยได้ไหม",
    # §2.5a: the scope changed in the database while A8 was thinking
    "scope_changed": "ขอบเขตเพิ่งเปลี่ยนระหว่างที่คิดอยู่ ช่วยพิมพ์อีกครั้งได้ไหม",
}
_USER_REASON = "คุณบอกว่า{reason}"  # §10 item 9
_USER_NO_REASON = "คุณปรับเอง"


@dataclass(frozen=True)
class EditTopic:
    id: UUID
    name: str
    order: int
    importance: int | None
    importance_source: Literal["computed", "user"]
    importance_reason: str | None
    status: Literal["draft", "confirmed", "excluded"]
    origin: Literal["doc", "user"]
    prereq_ids: tuple[UUID, ...] = ()
    signal_r: float | None = None
    source_label: str = ""


@dataclass(frozen=True)
class EditSkill:
    id: UUID
    topic_id: UUID
    name: str
    exam_freq: int
    excluded: bool


@dataclass(frozen=True)
class Action:
    """What A8 returned for one action, not checked yet."""

    op: str
    topic: str | None
    value: Any
    reason: str | None


@dataclass(frozen=True)
class Keys:
    topics: dict[str, UUID]
    skills: dict[str, UUID]


@dataclass(frozen=True)
class Change:
    """One `scope_changes` row (§2.7)."""

    topic_id: UUID
    op: str
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    reason: str | None
    actor: Literal["user", "ai", "system"]


@dataclass(frozen=True)
class EditPlan:
    topics: tuple[EditTopic, ...]  # every topic after the edit, by order
    skills: tuple[EditSkill, ...]
    changes: tuple[Change, ...]
    recompute: bool  # importance of the whole prep must be computed again (§2.3 item 8)
    # §2.5a: the state the plan was made from; apply_scope_edit refuses if the DB moved since
    read_topics: tuple[EditTopic, ...] = ()
    read_skills: tuple[EditSkill, ...] = ()


@dataclass(frozen=True)
class Refusal:
    reason: RefusalReason
    name: str | None = None


class _Refused(Exception):
    def __init__(self, reason: RefusalReason, name: str | None = None) -> None:
        self.refusal = Refusal(reason, name)


def keys_of(topics: Sequence[EditTopic], skills: Sequence[EditSkill]) -> Keys:
    """§2.1 item 3 · §10 item 6: `t1`.. by order; `t1.s1`.. by exam_freq (most first), name."""
    topic_keys: dict[str, UUID] = {}
    skill_keys: dict[str, UUID] = {}
    for n, topic in enumerate(sorted(topics, key=lambda t: t.order), start=1):
        topic_keys[f"t{n}"] = topic.id
        own = sorted(
            (s for s in skills if s.topic_id == topic.id), key=lambda s: (-s.exam_freq, s.name)
        )
        for m, skill in enumerate(own, start=1):
            skill_keys[f"t{n}.s{m}"] = skill.id
    return Keys(topic_keys, skill_keys)


def _user_reason(reason: str | None) -> str:
    return _USER_REASON.format(reason=reason) if reason else _USER_NO_REASON


def _same_name(a: str, b: str) -> bool:
    return a.strip().casefold() == b.strip().casefold()


class _Editor:
    """The state while the actions apply one by one."""

    def __init__(
        self,
        topics: Sequence[EditTopic],
        skills: Sequence[EditSkill],
        keys: Keys,
        guards: GuardsConfig,
        new_id: Callable[[], UUID],
    ) -> None:
        self.order = [t.id for t in sorted(topics, key=lambda t: t.order)]
        self.read_topics = tuple(topics)
        self.read_skills = tuple(skills)
        self.topics = {t.id: t for t in topics}
        self.skills = {s.id: s for s in skills}
        self.keys = keys
        self.guards = guards
        self.new_id = new_id
        self.changes: list[Change] = []
        self.touched: set[tuple[UUID | None, str]] = set()
        self.recompute = False

    # --- checks -------------------------------------------------------------------------------

    def _topic(self, key: Any) -> EditTopic:
        topic_id = self.keys.topics.get(key) if isinstance(key, str) else None
        if topic_id is None:
            raise _Refused("unknown_topic")
        return self.topics[topic_id]

    def _skill(self, key: Any) -> EditSkill:
        skill_id = self.keys.skills.get(key) if isinstance(key, str) else None
        if skill_id is None:
            raise _Refused("unknown_skill")
        return self.skills[skill_id]

    def _touch(self, target: UUID | None, field: str) -> None:
        """§2.2: two actions on the same field of the same topic or skill are ambiguous."""
        if (target, field) in self.touched:
            raise _Refused("invalid")
        self.touched.add((target, field))

    def _name(self, value: Any, own: UUID | None) -> str:
        if not isinstance(value, str):
            raise _Refused("invalid")
        name = value.strip()
        if not name:
            raise _Refused("empty_name")
        if count_graphemes(name) > self.guards.max_topic_name_chars:
            raise _Refused("name_too_long")
        for other in self.topics.values():
            if other.id != own and _same_name(other.name, name):
                raise _Refused("duplicate_name", other.name)
        return name

    @staticmethod
    def _importance(value: Any) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise _Refused("invalid")
        if not _MIN_IMPORTANCE <= value <= _MAX_IMPORTANCE:
            raise _Refused("invalid")
        return value

    def _log(self, topic_id: UUID, op: str, before: Any, after: Any, reason: str | None) -> None:
        self.changes.append(Change(topic_id, op, before, after, reason, "user"))

    # --- ops (§2.3 items 1-7) ------------------------------------------------------------------

    def apply(self, action: Action) -> None:
        if action.op not in OPS:
            raise _Refused("invalid")
        if action.reason is not None and (
            not isinstance(action.reason, str)
            or count_graphemes(action.reason) > self.guards.max_scope_reason_chars
        ):
            raise _Refused("invalid")
        getattr(self, f"_{action.op}")(action)

    def _set_importance(self, action: Action) -> None:
        topic = self._topic(action.topic)
        value = self._importance(action.value)
        if topic.status == "excluded":
            raise _Refused("topic_excluded", topic.name)
        self._touch(topic.id, "importance")
        if value == topic.importance:
            return
        self.topics[topic.id] = replace(
            topic,
            importance=value,
            importance_source="user",
            importance_reason=_user_reason(action.reason),
        )
        self._log(
            topic.id,
            "set_importance",
            {"importance": topic.importance},
            {"importance": value},
            action.reason,
        )
        self.recompute = True

    def _exclude(self, action: Action) -> None:
        topic = self._topic(action.topic)
        self._touch(topic.id, "status")
        self._touch(topic.id, "importance")  # it sets importance to 0 too (§2.2 · AC-40)
        if topic.status == "excluded":
            return
        self.topics[topic.id] = replace(topic, status="excluded", importance=_EXCLUDED_IMPORTANCE)
        self._log(
            topic.id,
            "exclude",
            {"importance": topic.importance},
            {"importance": _EXCLUDED_IMPORTANCE},
            action.reason,
        )
        self.recompute = True

    def _include(self, action: Action) -> None:
        topic = self._topic(action.topic)
        self._touch(topic.id, "status")
        if topic.status != "excluded":
            return
        self.topics[topic.id] = replace(topic, status="draft", importance_source="computed")
        # `after` is the computed importance, filled in by with_importance (§2.7)
        self._log(
            topic.id,
            "include",
            {"importance": topic.importance},
            {"importance": None},
            action.reason,
        )
        self.recompute = True

    def _rename(self, action: Action) -> None:
        topic = self._topic(action.topic)
        name = self._name(action.value, topic.id)
        self._touch(topic.id, "name")
        if name == topic.name:
            return
        self.topics[topic.id] = replace(topic, name=name)
        self._log(topic.id, "rename", {"name": topic.name}, {"name": name}, action.reason)

    def _reorder(self, action: Action) -> None:
        topic = self._topic(action.topic)
        value = action.value
        if isinstance(value, bool) or not isinstance(value, int):
            raise _Refused("invalid")
        if not 1 <= value <= len(self.order):
            raise _Refused("invalid")
        self._touch(topic.id, "order")
        old = self.order.index(topic.id) + 1
        if value == old:
            return
        self.order.remove(topic.id)
        self.order.insert(value - 1, topic.id)
        self._log(topic.id, "reorder", {"order": old}, {"order": value}, action.reason)
        self.recompute = True  # page terciles and the prerequisite rule follow the order

    def _add_topic(self, action: Action) -> None:
        value = action.value
        importance: int | None = None
        if isinstance(value, dict):
            if set(value) - {"name", "importance"} or "name" not in value:
                raise _Refused("invalid")
            if value.get("importance") is not None:
                importance = self._importance(value["importance"])
            value = value["name"]
        name = self._name(value, None)
        topic_id = self.new_id()
        self.topics[topic_id] = EditTopic(
            id=topic_id,
            name=name,
            order=len(self.order) + 1,
            importance=importance,
            importance_source="user" if importance is not None else "computed",
            importance_reason=_user_reason(action.reason) if importance is not None else None,
            status="draft",
            origin="user",
        )
        self.order.append(topic_id)
        self._log(
            topic_id, "add_topic", None, {"name": name, "importance": importance}, action.reason
        )
        self.recompute = True

    def _skill_op(self, action: Action, excluded: bool) -> None:
        skill = self._skill(action.topic)
        self._touch(skill.id, "excluded")
        if skill.excluded is excluded:
            return
        self.skills[skill.id] = replace(skill, excluded=excluded)
        names = {"skill_name": skill.name}
        self._log(skill.topic_id, action.op, names, dict(names), action.reason)

    def _exclude_skill(self, action: Action) -> None:
        self._skill_op(action, excluded=True)

    def _include_skill(self, action: Action) -> None:
        self._skill_op(action, excluded=False)

    def plan(self) -> EditPlan:
        topics = tuple(
            replace(self.topics[topic_id], order=n)
            for n, topic_id in enumerate(self.order, start=1)
        )
        return EditPlan(
            topics,
            tuple(self.skills.values()),
            tuple(self.changes),
            self.recompute,
            self.read_topics,
            self.read_skills,
        )


def plan_edit(
    topics: Sequence[EditTopic],
    skills: Sequence[EditSkill],
    keys: Keys,
    actions: Sequence[Action],
    guards: GuardsConfig,
    new_id: Callable[[], UUID],
) -> EditPlan | Refusal:
    """§2.2-2.3: apply ``actions`` in order, or refuse them all with the first failure."""
    editor = _Editor(topics, skills, keys, guards, new_id)
    try:
        for action in actions:
            editor.apply(action)
    except _Refused as refused:
        return refused.refusal
    return editor.plan()


# --- importance of the whole prep (§2.3 items 8-9) ---------------------------------------------


def importance_input(plan: EditPlan, page_counts: dict[UUID, int]) -> list[TopicIn]:
    """compute-importance.md "ผู้เรียก", from the edited topics in order."""
    return [
        TopicIn(
            id=str(t.id),
            name=t.name,
            prereq_ids=[str(p) for p in t.prereq_ids],
            excluded=t.status == "excluded",
            importance_source=t.importance_source,
            current_importance=t.importance,
            current_reason=t.importance_reason,
            page_count=page_counts.get(t.id, 0),
        )
        for t in plan.topics
    ]


def with_importance(
    plan: EditPlan, results: Sequence[TopicImportance], before: Sequence[EditTopic]
) -> EditPlan:
    """Write the computed importance into ``plan``. A topic keeps its reason while its importance
    stays where it was before the message (so its card does not change for nothing; §2.3 item 8:
    an excluded topic was already set to 0 by the edit, yet it gets the excluded reason); a topic
    whose importance moved with no row of this message that says its importance (not edited,
    or only renamed or reordered) gets a `system` row (§2.3 item 9 · §10 items 11, 17)."""
    by_id = {UUID(r.topic_id): r for r in results}
    old = {t.id: t.importance for t in before}
    # ops whose row carries the importance; rename and reorder rows carry only name or order
    edited = {c.topic_id for c in plan.changes if c.op in IMPORTANCE_OPS}

    topics = []
    system: list[Change] = []
    for topic in plan.topics:
        result = by_id[topic.id]
        was = old.get(topic.id)
        moved = result.importance != was
        reason = result.reason if moved or was is None else topic.importance_reason
        topics.append(
            replace(
                topic,
                importance=result.importance,
                importance_reason=reason if reason is not None else topic.importance_reason,
                signal_r=result.signal_r,
            )
        )
        if topic.id not in edited and was is not None and result.importance != was:
            system.append(
                Change(
                    topic.id,
                    "set_importance",
                    {"importance": was},
                    {"importance": result.importance},
                    None,
                    "system",
                )
            )

    now = {t.id: t.importance for t in topics}
    changes = [
        replace(c, after={**c.after, "importance": now[c.topic_id]})
        if c.op in ("include", "add_topic") and c.after is not None
        else c
        for c in plan.changes
    ]
    return replace(plan, topics=tuple(topics), changes=(*changes, *system))


# --- card patches and the retry message ---------------------------------------------------------


def _card(t: EditTopic) -> dict[str, Any]:
    return {
        "order": t.order,
        "name": t.name,
        "stars": t.importance,  # the wire name of importance (§10 item 1 (ข))
        "reason": t.importance_reason,
        "source_label": t.source_label,
        "origin": t.origin,
    }


def patches(
    before: Sequence[EditTopic], after: Sequence[EditTopic]
) -> list[tuple[UUID, dict[str, Any]]]:
    """§2.6: one patch per card that changed, in the new order; a new topic sends every field."""
    old = {t.id: _card(t) for t in before}
    result = []
    for topic in sorted(after, key=lambda t: t.order):
        card = _card(topic)
        if topic.id not in old:
            result.append((topic.id, card))
            continue
        changed = {k: v for k, v in card.items() if v != old[topic.id][k]}
        if changed:
            result.append((topic.id, changed))
    return result


def retry_message(refusal: Refusal) -> str:
    """§2.2a: specific when code knows why, otherwise RETRY_MESSAGE."""
    template = _RETRY_BY_REASON.get(refusal.reason)
    if template is None:
        return RETRY_MESSAGE
    return template.format(name=refusal.name or "")
