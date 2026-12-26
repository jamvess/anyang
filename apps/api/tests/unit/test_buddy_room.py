"""The buddy in the tutor room on the database (specs/features/tutor/buddy-room.md · AC-1 to AC-17
· TM-05, TM-20, TM-13, AI-01).

No network. The fakes of test_stage_room.py (topics, skills, stage rows, the session's planner
decisions) through the router with a token, plus a fake buddy repository (`buddy_events` and the
seeds of the skill) and the buddy's profile on the room repository. The open problem is LIMIT's
`(x-7)(x+7)` (`factor_problem`); not local, so a wrong answer gets the solution at once and the
stage machine teaches then verifies (Step with `teach`). Every boundary comes from `cfg.buddy`.

Interfaces these tests expect (to be built by /implement-feature):
- `app.db.buddy.get_buddy_repository` (FastAPI dependency; None without a user and Supabase)
- `app.db.buddy.BuddyEventFacts(topic_id, role, seed)`
- `BuddyRepository`: `session_events(session_id)`, `used_seeds()`, `traps(skill_id)`,
  `mistakes(skill_id)`, `user_error_types(skill_id)`, `wrong_counts(topic_id)`,
  `buddy_muted(session_id)`, `add_event(**fields)` (spec §3)
- purpose `buddy_scene` → `BuddySceneResult {buddy, tutor}` (spec §2.4)
"""

import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.db import buddy as buddy_db
from app.db.buddy import BuddyEventFacts
from app.db.exam_preps import DbUnavailableError
from app.db.room import ProfileFacts
from app.domain.bkt import update_mastery
from app.domain.buddy import Mistake
from app.domain.room import BuddyFacts
from app.main import app
from app.services.photo_check import NEXT_PROBLEM
from tests.unit import test_room_sessions_api as room_api
from tests.unit import test_stage_room as stage_room
from tests.unit.test_planner_room import CFG, progress
from tests.unit.test_room_answers_db import RIGHT_ROUND, WRONG_ROUND, classify, typed
from tests.unit.test_room_problems_api import FACTOR, LIMIT, block, generated, requests
from tests.unit.test_stage_room import (
    CAP3,
    MAX_FAILS,
    NEED,
    StagePlannerRepo,
    answer_right,
    answer_wrong,
    in_topic,
    skill,
    stage,
)
from tests.unit.test_topic_progress_db import Room

client = room_api.client
fake = room_api.fake
no_retry_sleep = room_api.no_retry_sleep
repo = room_api.repo
signed_in = room_api.signed_in
store = stage_room.store
planner = stage_room.planner
room = stage_room.room

B = CFG.buddy
Q_MED = B.quota_per_topic.med
REFERENCE = "(x-7)(x+7)"  # factor_problem's reference answer
EXPLANATION = WRONG_ROUND["explain_check"][0]
TRAP = "x² + 49 แยกไม่ได้ในจำนวนจริง"
TRAP_2 = "กำลังสองสมบูรณ์ต้องมีพจน์กลาง"
BUDDY_LINE = "เดี๋ยวนะพี่ แล้ว x² + 49 ล่ะ แยกแบบนี้ได้ป่ะ"
TUTOR_LINE = "แยกไม่ได้ ผลต่างกำลังสองต้องเป็นลบเท่านั้น"
PARAMS = {
    "name": "มีน",
    "self_pronoun": "เรา",
    "call_user": "พี่",
    "formality": 1,
    "energy": 3,
    "strictness": 1,
    "humor": 1,
    "emoji": False,
    "voice_id": "th-female-1",
    "frequency": "med",
    "personality": "curious",
}


# --- fakes --------------------------------------------------------------------------------------


@dataclass
class FakeBuddyRepo:
    """The user's `buddy_events` (every session) and the seeds of each skill."""

    session_id: uuid.UUID | None = None
    events: list[dict[str, Any]] = field(default_factory=list)
    traps_of: dict[uuid.UUID, list[str]] = field(default_factory=dict)
    mistakes_of: dict[uuid.UUID, list[Mistake]] = field(default_factory=dict)
    errors_of: dict[uuid.UUID, frozenset[str]] = field(default_factory=dict)
    wrong_of: dict[uuid.UUID, dict[uuid.UUID, int]] = field(default_factory=dict)
    muted: bool = False
    fail_events: bool = False
    fail_traps: bool = False
    fail_add: bool = False
    event_reads: int = 0

    def session_events(self, session_id: uuid.UUID) -> list[BuddyEventFacts]:
        self.event_reads += 1
        if self.fail_events:
            raise DbUnavailableError("select buddy_events")
        return [
            BuddyEventFacts(e["topic_id"], e["role"], (e.get("seed") or {}).get("text"))
            for e in self.events
            if e["session_id"] == session_id
        ]

    def used_seeds(self) -> frozenset[str]:
        if self.fail_events:
            raise DbUnavailableError("select buddy_events")
        return frozenset(
            e["seed"]["text"]
            for e in self.events
            if e["role"] in ("ask_trap", "wrong_demo") and e.get("seed")
        )

    def traps(self, skill_id: uuid.UUID) -> list[str]:
        if self.fail_traps:
            raise DbUnavailableError("select past_exam_questions")
        return list(self.traps_of.get(skill_id, []))

    def mistakes(self, skill_id: uuid.UUID) -> list[Mistake]:
        return list(self.mistakes_of.get(skill_id, []))

    def user_error_types(self, skill_id: uuid.UUID) -> frozenset[str]:
        return self.errors_of.get(skill_id, frozenset())

    def wrong_counts(self, topic_id: uuid.UUID) -> dict[uuid.UUID, int]:
        return dict(self.wrong_of.get(topic_id, {}))

    def buddy_muted(self, session_id: uuid.UUID) -> bool:
        return self.muted

    def add_event(self, **fields: Any) -> None:
        if self.fail_add:
            raise DbUnavailableError("insert buddy_events")
        self.events.append(dict(fields))


@pytest.fixture
def buddy(signed_in: TestClient, repo, room: Room) -> FakeBuddyRepo:
    fake_repo = FakeBuddyRepo(session_id=room.session_id)
    app.dependency_overrides[buddy_db.get_buddy_repository] = lambda: fake_repo
    repo.profile = ProfileFacts(
        nickname=None, tutor_params=None, buddy=BuddyFacts(enabled=True, params=PARAMS)
    )
    return fake_repo


# --- helpers ------------------------------------------------------------------------------------


def scene(buddy_line: str = BUDDY_LINE, tutor_line: str | None = TUTOR_LINE) -> str:
    return json.dumps({"buddy": buddy_line, "tutor": tutor_line}, ensure_ascii=False)


def turns(events: list[tuple[str, Any]]) -> list[tuple[str, str]]:
    """The spoken lines in order, consecutive tokens of one speaker joined."""
    out: list[tuple[str, str]] = []
    for name, data in events:
        if name != "token":
            continue
        if out and out[-1][0] == data["speaker"]:
            out[-1] = (data["speaker"], out[-1][1] + data["text"])
        else:
            out.append((data["speaker"], data["text"]))
    return out


def speakers(events: list[tuple[str, Any]]) -> list[str]:
    return [speaker for speaker, _ in turns(events)]


def with_trap(room: Room, planner: StagePlannerRepo, buddy: FakeBuddyRepo, traps=(TRAP,)):
    """LIMIT's open problem of skill A, whose past exams have ``traps``; the next wrong answer
    gets the solution, then a Verify (Step with `teach`)."""
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3)
    buddy.traps_of[a.id] = list(traps)
    return a


def wrong_with_scene(room: Room, reply: Any = None) -> list[tuple[str, Any]]:
    room.script(buddy_scene=[scene() if reply is None else reply])
    return answer_wrong(room)


def saved(room: Room) -> list[Any]:
    return room.repo.messages[room.session_id]


def scene_request(room: Room):
    [request] = requests(room.fake, "buddy_scene")
    return request


def done_ids(events: list[tuple[str, Any]]) -> list[str]:
    return next(d for n, d in events if n == "done")["message_ids"]


def event_row(topic_id, role: str, session_id, seed: str | None = None) -> dict[str, Any]:
    return {
        "session_id": session_id,
        "topic_id": topic_id,
        "role": role,
        "trigger": "x",
        "seed": {"text": seed} if seed else None,
        "message_id": None,
    }


# --- the scene ----------------------------------------------------------------------------------


def test_TM05_TM20_after_the_explanation_the_buddy_asks_about_a_trap(room: Room, planner, buddy):
    # AC-1
    with_trap(room, planner, buddy)

    events = wrong_with_scene(room)

    assert turns(events) == [
        ("tutor", EXPLANATION),
        ("buddy", BUDDY_LINE),
        ("tutor", TUTOR_LINE + NEXT_PROBLEM),
    ]
    order = [n for n, _ in events]
    last_token = max(i for i, (n, d) in enumerate(events) if n == "token")
    assert order[0] == "verdict" and order.index("problem") > last_token
    assert order[-1] == "done"
    request = scene_request(room)
    assert (block(request, "role"), block(request, "seed")) == ("ask_trap", TRAP)


def test_TM05_the_scene_is_saved_with_its_event(room: Room, planner, buddy):
    # AC-2
    with_trap(room, planner, buddy)

    events = wrong_with_scene(room)

    contents = [(m.role, m.content) for m in saved(room)]
    at = contents.index(("buddy", BUDDY_LINE))
    assert contents[at - 1] == ("tutor", EXPLANATION)
    assert contents[at + 1] == ("tutor", TUTOR_LINE)
    buddy_id, tutor_id = str(saved(room)[at].id), str(saved(room)[at + 1].id)
    ids = done_ids(events)
    assert ids.index(buddy_id) + 1 == ids.index(tutor_id)
    [row] = buddy.events
    assert {k: row[k] for k in ("session_id", "topic_id", "role", "trigger", "seed")} == {
        "session_id": room.session_id,
        "topic_id": LIMIT.id,
        "role": "ask_trap",
        "trigger": "teach_ended",
        "seed": {"text": TRAP},
    }
    assert str(row["message_id"]) == buddy_id


def test_TM05_no_buddy_while_the_problem_is_still_open(room: Room, planner, buddy):
    # AC-3: a right final answer without working asks for the working; the problem stays open
    with_trap(room, planner, buddy)
    room.script(
        typed_answer=[typed([REFERENCE])],
        check_answer=[classify("correct")],
        explain_check=["เขียนวิธีด้วยนะ"],
        buddy_scene=[scene()],
    )

    events = room.say(REFERENCE)

    assert "buddy" not in speakers(events)
    assert requests(room.fake, "buddy_scene") == []
    assert buddy.event_reads == 0


@pytest.mark.parametrize("case", ["no_profile", "disabled", "no_params", "muted"])
def test_TM05_a_disabled_or_muted_buddy_stays_quiet(room: Room, planner, buddy, repo, case: str):
    # AC-4
    with_trap(room, planner, buddy)
    if case == "no_profile":
        repo.profile = ProfileFacts(nickname=None, tutor_params=None, buddy=None)
    elif case == "disabled":
        repo.profile = ProfileFacts(None, None, BuddyFacts(enabled=False, params=PARAMS))
    elif case == "no_params":
        repo.profile = ProfileFacts(None, None, BuddyFacts(enabled=True, params=None))
    else:
        buddy.muted = True

    events = wrong_with_scene(room)

    assert "buddy" not in speakers(events)
    assert requests(room.fake, "buddy_scene") == []


@pytest.mark.parametrize(("before", "speaks"), [(Q_MED - 1, True), (Q_MED, False)])
def test_TM05_the_quota_counts_this_topic_in_this_session(
    room: Room, planner, buddy, before: int, speaks: bool
):
    # AC-5: rows of another topic or another session do not count
    assert Q_MED >= 1
    with_trap(room, planner, buddy)
    other_session = uuid.uuid4()
    buddy.events += [event_row(LIMIT.id, "encourage", room.session_id) for _ in range(before)]
    buddy.events += [event_row(FACTOR.id, "encourage", room.session_id) for _ in range(Q_MED)]
    buddy.events += [event_row(LIMIT.id, "encourage", other_session) for _ in range(Q_MED)]

    events = wrong_with_scene(room)

    assert ("buddy" in speakers(events)) is speaks


@pytest.mark.parametrize(
    ("earlier", "speaks"),
    [(B.min_user_turns_between - 2, False), (B.min_user_turns_between - 1, True), (None, True)],
    ids=["min-1", "min", "never"],
)
def test_TM05_the_buddy_waits_user_turns_since_its_last_line(
    room: Room, planner, buddy, repo, earlier, speaks: bool
):
    # AC-6: the user message of this answer counts as one turn
    with_trap(room, planner, buddy)
    session = repo.sessions[room.session_id]
    if earlier is not None:
        if earlier < 0:
            pytest.skip("min_user_turns_between is below 2")
        repo.seed(session, [("buddy", "สู้ๆ"), *[("user", "อืม") for _ in range(earlier)]])

    events = wrong_with_scene(room)

    assert ("buddy" in speakers(events)) is speaks


@pytest.mark.parametrize(("before", "encourages"), [(0, False), (1, True)], ids=["E-1", "E"])
def test_TM05_encourage_at_the_fail_streak(
    room: Room, planner, buddy, before: int, encourages: bool
):
    # AC-7: the streak after this wrong answer is E - 1 or E (no trap, so no ask_trap)
    assert B.encourage_fail_streak < MAX_FAILS
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", B.encourage_fail_streak - 2 + before)

    events = wrong_with_scene(room)

    if encourages:
        request = scene_request(room)
        assert (block(request, "role"), block(request, "seed")) == ("encourage", "sign")
        assert "buddy" in speakers(events)
    else:
        assert requests(room.fake, "buddy_scene") == []


def done_answer(room: Room, planner, a, z) -> list[tuple[str, Any]]:
    """A right answer of skill ``a`` that covers it and passes LIMIT (stage machine: Done)."""
    mastery = CFG.bkt.mastery_threshold - 0.01
    assert update_mastery(mastery, True, CFG.bkt) >= CFG.bkt.mastery_threshold
    in_topic(room, planner, a, z, difficulty=CAP3, purpose="practice")
    room.problems.rows[LIMIT.id] = progress(
        LIMIT.id, mastery, d_max=CAP3, skill_coverage={a.id: NEED - 1}
    )
    room.script(buddy_scene=[scene(tutor_line=None)])
    return answer_right(room)


@pytest.mark.parametrize(
    ("wrong", "seed"),
    [({"A": 1, "Z": 3}, "Z"), ({"A": 1, "Z": 1}, "A")],
    ids=["most wrong", "tie: exam_freq"],
)
def test_TM05_teach_back_asks_about_the_hardest_skill(room: Room, planner, buddy, wrong, seed):
    # AC-8
    a, z = skill("A", 1), skill("Z", 0)
    ids = {"A": a.id, "Z": z.id}
    buddy.wrong_of[LIMIT.id] = {ids[name]: n for name, n in wrong.items()}

    events = done_answer(room, planner, a, z)

    request = scene_request(room)
    assert (block(request, "role"), block(request, "seed")) == ("teach_back", seed)
    assert "buddy" in speakers(events)


def test_TM05_teach_back_only_once_per_topic(room: Room, planner, buddy):
    # AC-8
    a, z = skill("A", 1), skill("Z", 0)
    buddy.wrong_of[LIMIT.id] = {a.id: 2}
    buddy.events.append(event_row(LIMIT.id, "teach_back", room.session_id, "A"))

    events = done_answer(room, planner, a, z)

    assert requests(room.fake, "buddy_scene") == []
    assert "buddy" not in speakers(events)


@pytest.mark.parametrize("tutor_line", [None, TUTOR_LINE], ids=["no tutor", "tutor corrects"])
def test_TM05_wrong_demo_needs_the_tutor_to_correct_it(room: Room, planner, buddy, tutor_line):
    # AC-9
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=2, purpose="practice")
    stage(room.problems.rows, LIMIT.id, "practice")
    buddy.mistakes_of[a.id] = [Mistake("calculation", "คูณผิด")]
    buddy.errors_of[a.id] = frozenset({"sign"})
    room.script(buddy_scene=[scene("ได้ (x-7)(x-7) ป่ะ", tutor_line)])

    events = answer_right(room)

    request = scene_request(room)
    assert (block(request, "role"), block(request, "seed")) == ("wrong_demo", "คูณผิด")
    if tutor_line is None:
        assert "buddy" not in speakers(events)
        assert buddy.events == []
        assert "buddy" not in [m.role for m in saved(room)]
    else:
        lines = turns(events)
        at = lines.index(("buddy", "ได้ (x-7)(x-7) ป่ะ"))
        assert lines[at + 1][0] == "tutor" and lines[at + 1][1].startswith(TUTOR_LINE)


def test_TM05_a_trap_used_in_an_earlier_session_is_not_asked_again(room: Room, planner, buddy):
    # AC-10
    with_trap(room, planner, buddy, traps=(TRAP, TRAP_2))
    buddy.events.append(event_row(LIMIT.id, "ask_trap", uuid.uuid4(), TRAP))

    wrong_with_scene(room)

    assert block(scene_request(room), "seed") == TRAP_2


@pytest.mark.parametrize(
    "reply",
    [RuntimeError("down"), scene(buddy_line=""), scene(buddy_line="ก" * 301), "not json"],
    ids=["ai fails", "empty", "too long", "not json"],
)
def test_AI01_a_failed_scene_leaves_the_room_as_it_was(room: Room, planner, buddy, caplog, reply):
    # AC-11
    with_trap(room, planner, buddy)

    with caplog.at_level(logging.WARNING):
        events = wrong_with_scene(room, reply)

    # the scene was asked for (the gateway's retries may ask again)
    assert block(requests(room.fake, "buddy_scene")[0], "role") == "ask_trap"
    assert turns(events) == [("tutor", EXPLANATION + NEXT_PROBLEM)]
    assert [n for n, _ in events][-2:] == ["problem", "done"]
    assert buddy.events == []
    assert "buddy" not in [m.role for m in saved(room)]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_TM05_no_scene_when_the_explanation_fails(room: Room, planner, buddy):
    # AC-12
    with_trap(room, planner, buddy)
    room.script(
        typed_answer=WRONG_ROUND["typed_answer"],
        check_answer=WRONG_ROUND["check_answer"],
        explain_check=[RuntimeError("down")],
        buddy_scene=[scene()],
        generate_problem=[generated()],
    )

    room.say("x^2-49 = (x-7)(x-7)")

    assert requests(room.fake, "buddy_scene") == []


def test_TM05_an_event_that_cannot_be_saved_keeps_the_line(room: Room, planner, buddy, caplog):
    # AC-13
    with_trap(room, planner, buddy)
    buddy.fail_add = True

    with caplog.at_level(logging.WARNING):
        events = wrong_with_scene(room)

    assert ("buddy", BUDDY_LINE) in turns(events)
    assert ("buddy", BUDDY_LINE) in [(m.role, m.content) for m in saved(room)]
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


@pytest.mark.parametrize("read", ["events", "traps"])
def test_TM05_unread_events_mean_no_buddy(room: Room, planner, buddy, caplog, read: str):
    # AC-14: unread events fail closed; unread traps only rule out ask_trap
    with_trap(room, planner, buddy)
    if read == "events":
        buddy.fail_events = True
    else:
        buddy.fail_traps = True

    with caplog.at_level(logging.WARNING):
        events = wrong_with_scene(room)

    assert "buddy" not in speakers(events)
    assert requests(room.fake, "buddy_scene") == []
    assert any(r.levelno >= logging.WARNING for r in caplog.records)


def test_TM05_unread_traps_still_let_encourage_speak(room: Room, planner, buddy):
    # AC-14
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", B.encourage_fail_streak - 1)
    buddy.traps_of[a.id] = [TRAP]
    buddy.fail_traps = True

    wrong_with_scene(room)

    assert block(scene_request(room), "role") == "encourage"


def test_TM05_encourage_never_sees_the_answer(room: Room, planner, buddy):
    # AC-15: the reference is left out for encourage, given for the other roles; rules always
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", B.encourage_fail_streak - 1)

    wrong_with_scene(room)

    request = scene_request(room)
    assert block(request, "role") == "encourage"
    assert REFERENCE not in request.prompt
    assert 'name="reference_answer"' not in request.prompt
    assert 'name="solution_steps"' not in request.prompt
    assert block(request, "rules").strip()


def test_TM05_the_trap_scene_gets_the_answer_and_its_rules(room: Room, planner, buddy):
    # AC-15
    with_trap(room, planner, buddy)

    wrong_with_scene(room)

    request = scene_request(room)
    assert block(request, "reference_answer") == REFERENCE
    assert block(request, "seed") == TRAP
    assert block(request, "rules").strip()
    assert block(request, "buddy_name") == PARAMS["name"]


def test_TM05_without_the_buddy_repository_there_is_no_buddy(room: Room, planner, repo):
    # AC-16: the dependency gives None (no Supabase), as in every older test
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3)
    repo.profile = ProfileFacts(None, None, BuddyFacts(enabled=True, params=PARAMS))

    events = wrong_with_scene(room)

    assert "buddy" not in speakers(events)
    assert requests(room.fake, "buddy_scene") == []


def test_TM13_the_buddy_line_is_in_the_history(room: Room, planner, buddy):
    # AC-17
    with_trap(room, planner, buddy)
    wrong_with_scene(room)

    history = room.client.get(f"/sessions/{room.session_id}/messages").json()

    assert {"role": "buddy", "content": BUDDY_LINE}.items() <= next(
        m for m in history if m["role"] == "buddy"
    ).items()


def test_TM05_the_fixture_answers_wrong_with_a_sign_error():
    # guard: AC-7 reads the error type of WRONG_ROUND
    assert json.loads(WRONG_ROUND["check_answer"][0])["error_type"] == "sign"
    assert RIGHT_ROUND["check_answer"]


# --- added in self-review (after Jam's test review · Jam ok 2026-12-26) -------------------------


@pytest.mark.parametrize(
    ("student_notes", "tutor_notes", "speaks"),
    [(B.min_user_turns_between - 1, 0, True), (B.min_user_turns_between - 2, 5, False)],
    ids=["photo notes count", "tutor notes do not"],
)
def test_TM05_photo_and_confirm_notes_count_as_the_users_turns(
    room: Room, planner, buddy, repo, student_notes, tutor_notes, speaks
):
    # spec §2.2: a photo answer is saved as a `system` note of the student's side
    with_trap(room, planner, buddy)
    session = repo.sessions[room.session_id]
    notes = [("system", "(ยืนยันคำตอบ) x^2-49") for _ in range(student_notes)]
    notes += [("system", "(ผลตรวจ) verdict incorrect") for _ in range(tutor_notes)]
    repo.seed(session, [("buddy", "สู้ๆ"), *notes])

    events = wrong_with_scene(room)

    assert ("buddy" in speakers(events)) is speaks


def test_TM05_a_tutor_line_the_role_does_not_have_is_dropped(room: Room, planner, buddy):
    # spec §2.4 item 2: encourage has no tutor line, even if the model writes one
    a = skill("A", 2)
    in_topic(room, planner, a, difficulty=3, purpose="verify")
    stage(room.problems.rows, LIMIT.id, "verify", B.encourage_fail_streak - 1)

    events = wrong_with_scene(room)  # the scripted scene has TUTOR_LINE

    assert ("buddy", BUDDY_LINE) in turns(events)
    assert TUTOR_LINE not in "".join(text for _, text in turns(events))
    assert TUTOR_LINE not in [m.content for m in saved(room)]
    assert len(done_ids(events)) == 1


def test_TM05_the_next_problem_is_chosen_before_the_scene(room: Room, planner, buddy):
    # spec §2.1 item 3: a client that leaves while the scene is written still has its problem
    with_trap(room, planner, buddy)

    events = wrong_with_scene(room)

    order = [r.purpose for r in room.fake.requests]
    assert order.index("generate_problem") < order.index("buddy_scene")
    names = [n for n, _ in events]
    last_buddy = max(
        i for i, (n, d) in enumerate(events) if n == "token" and d["speaker"] == "buddy"
    )
    assert last_buddy < names.index("problem")
