from __future__ import annotations

import json
from typing import Literal

import pytest
from pydantic_ai.exceptions import RunTimedOut
from pydantic_ai.models.function import FunctionModel
from test_model_engine_runner import QueueModel, action, config, events, final, logger, task

from reliable_agent_appworld.contracts import (
    ActionAttempt,
    ActionDecision,
    ActionRequest,
    ActionResult,
    FinalDecision,
    TaskState,
)
from reliable_agent_appworld.engine import DecisionEngine
from reliable_agent_appworld.errors import ModelRequestError
from reliable_agent_appworld.model import PydanticAIModelClient
from reliable_agent_appworld.protocol import (
    appworld_completion_call_id,
    appworld_completion_observed,
    appworld_validate_action,
)
from reliable_agent_appworld.runner import TaskRunner


def work_state() -> TaskState:
    state = TaskState(task=task())
    state.record_attempt(
        ActionAttempt(
            call_id="call-1",
            action=action().action,
            results=[ActionResult(status="ok", observation={"output": "work"})],
        )
    )
    return state


def completion_engine(model, cfg):
    return DecisionEngine(
        cfg,
        model,
        logger(cfg)[0],
        completion_check=appworld_completion_observed,
        completion_call_id=appworld_completion_call_id,
        completion_action=lambda state, decision: action(
            f"print(apis.supervisor.complete_task(answer={json.dumps(decision.answer)}))"
        ),
    )


def completion_attempt(call_id: str, answer: str, *, success: bool) -> ActionAttempt:
    return ActionAttempt(
        call_id=call_id,
        action=ActionRequest(
            name="execute_code",
            arguments={"code": f"print(apis.supervisor.complete_task(answer={json.dumps(answer)}))"},
        ),
        results=[
            ActionResult(
                status="ok" if success else "error",
                observation={"output": "Marked the active task complete." if success else "failed"},
            )
        ],
    )


async def test_generic_feedback_has_no_appworld_syntax():
    cfg = config(output_retries=1)
    event_logger, _ = logger(cfg)
    engine = DecisionEngine(cfg, QueueModel(final(), final()), event_logger)
    state = TaskState(task=task())

    result = await engine.next_decision(state, 30)

    assert result.completed is False
    assert state.validation_feedback
    assert all("AppWorld" not in item and "apis." not in item for item in state.validation_feedback)


async def test_automatic_completion_requires_prior_public_work():
    cfg = config(output_retries=1)
    event_logger, _ = logger(cfg)
    calls = []

    def completion(state, decision):
        calls.append(decision)
        return action("print(apis.supervisor.complete_task())")

    engine = DecisionEngine(
        cfg,
        QueueModel(final(), final()),
        event_logger,
        completion_check=appworld_completion_observed,
        completion_call_id=appworld_completion_call_id,
        completion_action=completion,
    )

    result = await engine.next_decision(TaskState(task=task()), 30)

    assert result.completed is False
    assert not calls


async def test_failed_completion_invalidates_deferred_final():
    cfg = config()
    engine = completion_engine(QueueModel(final()), cfg)
    state = work_state()

    completion = await engine.next_decision(state, 30)
    assert isinstance(completion, ActionDecision)
    engine.record_attempt(state, completion_attempt("call-2", "A", success=False))

    assert state.pending_final is None
    assert state.pending_completion_call_id is None
    assert engine.release_deferred_final(state) is None


async def test_failed_a_then_successful_b_never_releases_stale_a():
    cfg = config()
    manual_b = action("print(apis.supervisor.complete_task(answer='B'))")
    engine = completion_engine(QueueModel(final(), manual_b), cfg)
    state = work_state()

    automatic_a = await engine.next_decision(state, 30)
    assert isinstance(automatic_a, ActionDecision)
    engine.record_attempt(state, completion_attempt("call-2", "A", success=False))

    selected_b = await engine.next_decision(state, 30)
    assert isinstance(selected_b, ActionDecision)
    engine.record_attempt(state, completion_attempt("call-3", "B", success=True))

    assert state.completion_call_id == "call-3"
    assert engine.release_deferred_final(state) is None


async def test_final_only_rejects_ordinary_action_and_permits_automatic_completion():
    cfg = config(output_retries=1)
    event_logger, _ = logger(cfg)
    ordinary = DecisionEngine(
        cfg, QueueModel(action(), final(False, True)), event_logger
    )
    state = work_state()

    result = await ordinary.next_decision(state, 30, allow_actions=False)
    assert isinstance(result, FinalDecision)
    assert result.completed is False

    automatic = completion_engine(QueueModel(final()), cfg)
    completion = await automatic.next_decision(work_state(), 30, allow_actions=False)
    assert isinstance(completion, ActionDecision)
    assert "complete_task" in completion.action.arguments["code"]


async def test_bootstrap_is_gated_by_action_permission():
    cfg = config()
    event_logger, _ = logger(cfg)
    calls = []

    def bootstrap(state):
        calls.append(state)
        return action()

    engine = DecisionEngine(
        cfg,
        QueueModel(final(False, True)),
        event_logger,
        bootstrap_action=bootstrap,
    )
    result = await engine.next_decision(
        TaskState(task=task()), 30, allow_actions=False
    )
    assert isinstance(result, FinalDecision)
    assert not calls


async def test_uncertain_completion_invalidates_pending_final_in_runner():
    cfg = config()
    event_logger, _ = logger(cfg)
    model = QueueModel(action(), final())
    engine = completion_engine(model, cfg)

    class Executor:
        async def execute(self, call_id, actions, timeout):
            if call_id == "call-2":
                raise TimeoutError("uncertain completion")
            return [ActionResult(status="ok", observation={"output": "work"})]

    runner = TaskRunner(cfg, engine, Executor(), event_logger)
    result = await runner.run(task())

    assert result.completed is False
    assert runner.last_state.pending_final is None
    assert runner.last_state.pending_completion_call_id is None


async def test_generation_crossing_reserve_never_executes_ordinary_action():
    now = [0.0]
    cfg = config(
        episode_timeout_seconds=10,
        final_response_reserve_seconds=1,
        decision_reserve_seconds=3,
    )

    class CrossingModel:
        def __init__(self):
            self.calls = 0

        async def decide(self, state, remaining_seconds):
            self.calls += 1
            if self.calls == 1:
                now[0] += 7
                return action()
            return final(False, True)

    event_logger, _ = logger(cfg)
    engine = DecisionEngine(cfg, CrossingModel(), event_logger)

    class Executor:
        calls = 0

        async def execute(self, call_id, actions, timeout):
            self.calls += 1
            return []

    executor = Executor()
    runner = TaskRunner(cfg, engine, executor, event_logger, clock=lambda: now[0])
    result = await runner.run(task())

    assert result.completed is False
    assert executor.calls == 0


async def test_automatic_completion_can_execute_during_final_only_phase():
    now = [0.0]
    cfg = config(
        episode_timeout_seconds=10,
        final_response_reserve_seconds=1,
        decision_reserve_seconds=3,
    )
    engine = completion_engine(QueueModel(action(), final()), cfg)

    class Executor:
        calls = 0

        async def execute(self, call_id, actions, timeout):
            self.calls += 1
            if self.calls == 1:
                now[0] += 7
                return [ActionResult(status="ok", observation={"output": "work"})]
            return [
                ActionResult(
                    status="ok", observation={"output": "Marked the active task complete."}
                )
            ]

    event_logger, _ = logger(cfg)
    runner = TaskRunner(cfg, engine, Executor(), event_logger, clock=lambda: now[0])
    result = await runner.run(task())

    assert result.completed is True
    assert runner.last_state.action_attempts == 2


async def test_completion_milestone_survives_history_trimming():
    cfg = config(max_history_chars=1000, max_observation_chars=200)
    event_logger, _ = logger(cfg)
    engine = DecisionEngine(
        cfg,
        QueueModel(),
        event_logger,
        completion_check=appworld_completion_observed,
        completion_call_id=appworld_completion_call_id,
    )
    state = work_state()
    engine.record_attempt(state, completion_attempt("call-2", "done", success=True))
    for index in range(3, 6):
        engine.record_attempt(
            state,
            ActionAttempt(
                call_id=f"call-{index}",
                action=action().action,
                results=[ActionResult(status="ok", observation={"output": "x" * 2000})],
            ),
        )

    client = PydanticAIModelClient(cfg, event_logger, FunctionModel(lambda *_: None))
    history = client.public_history(state)
    prompt = json.loads(client.prompt(state, 30))

    assert state.history_trimmed
    assert history[0] == "<older history trimmed for context budget>"
    assert prompt["completion_observed"] is True


async def test_model_timeout_is_not_retried_identically_by_default():
    cfg = config(model_retries=0)
    event_logger, _ = logger(cfg)
    calls = 0

    def respond(messages, info):
        nonlocal calls
        calls += 1
        raise RunTimedOut()

    client = PydanticAIModelClient(cfg, event_logger, FunctionModel(respond))
    with pytest.raises(ModelRequestError):
        await client.decide(TaskState(task=task()), 30)
    assert calls == 1


def test_docstring_and_cross_attempt_markers_are_not_completion():
    docstring_state = TaskState(task=task())
    docstring_state.record_attempt(
        ActionAttempt(
            call_id="call-1",
            action=ActionRequest(
                name="execute_code",
                arguments={"code": 'print("""apis.supervisor.complete_task()""")'},
            ),
            results=[
                ActionResult(
                    status="ok", observation={"output": "Marked the active task complete."}
                )
            ],
        )
    )
    assert not appworld_completion_observed(docstring_state)

    cross = TaskState(task=task())
    cross.record_attempt(completion_attempt("call-1", "A", success=False))
    cross.record_attempt(
        ActionAttempt(
            call_id="call-2",
            action=action().action,
            results=[
                ActionResult(
                    status="ok", observation={"output": "Marked the active task complete."}
                )
            ],
        )
    )
    assert not appworld_completion_observed(cross)


@pytest.mark.parametrize(
    "code",
    [
        "print(access_token)",
        "print(login_response)",
        "print(apis.supervisor.show_account_passwords())",
        "apis.requester.post('/auth/token')",
        "import apis\nprint(apis.spotify.show_profile())",
    ],
)
def test_action_policy_rejects_raw_requester_and_credential_printing(code):
    with pytest.raises(ValueError):
        appworld_validate_action(TaskState(task=task()), action(code))


def test_action_policy_rejects_answer_for_action_only_completion() -> None:
    state = TaskState(task=task())
    with pytest.raises(ValueError, match="without an answer"):
        appworld_validate_action(
            state,
            action("print(apis.supervisor.complete_task(answer='Done'))"),
        )


def test_action_policy_rejects_dynamic_answer_for_action_only_completion() -> None:
    state = TaskState(task=task())
    with pytest.raises(ValueError, match="without an answer"):
        appworld_validate_action(
            state,
            action("print(apis.supervisor.complete_task(answer=result))"),
        )


def test_action_policy_rejects_opaque_action_only_completion_arguments() -> None:
    state = TaskState(task=task())
    with pytest.raises(ValueError, match="without an answer"):
        appworld_validate_action(
            state,
            action(
                "options = {'answer': 'Done'}\n"
                "print(apis.supervisor.complete_task(**options))"
            ),
        )


def test_action_policy_rejects_positional_action_only_answer() -> None:
    state = TaskState(task=task())
    with pytest.raises(ValueError, match="without an answer"):
        appworld_validate_action(
            state,
            action("print(apis.supervisor.complete_task('Done'))"),
        )


def test_action_policy_rejects_starred_action_only_arguments() -> None:
    state = TaskState(task=task())
    with pytest.raises(ValueError, match="without an answer"):
        appworld_validate_action(
            state,
            action("print(apis.supervisor.complete_task(*answers))"),
        )


def completed_read_attempt(
    call_id: str, code: str, *, status: Literal["ok", "error"] = "ok"
) -> ActionAttempt:
    return ActionAttempt(
        call_id=call_id,
        action=ActionRequest(name="execute_code", arguments={"code": code}),
        results=[ActionResult(status=status, observation={"output": "public observation"})],
    )


def assert_repeated_read_warning(state, decision, original_code: str) -> None:
    assert decision.action.arguments["code"] == original_code
    assert any("Repeated read" in item for item in state.validation_feedback)


def test_action_policy_warns_on_third_identical_read_without_rejection() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", code))
    state.record_attempt(completed_read_attempt("call-2", code))
    decision = action(code)

    appworld_validate_action(state, decision)

    assert decision.action.arguments["code"] == code
    assert any("Repeated read" in item for item in state.validation_feedback)


async def test_engine_warns_on_repeated_read_without_validation_failure() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", code))
    state.record_attempt(completed_read_attempt("call-2", code))
    cfg = config(output_retries=1)
    event_logger, stream = logger(cfg)
    engine = DecisionEngine(
        cfg,
        QueueModel(action(code)),
        event_logger,
        action_check=appworld_validate_action,
    )

    result = await engine.next_decision(state, 30)

    assert isinstance(result, ActionDecision)
    assert result.action.arguments["code"] == code
    assert any("Repeated read" in item for item in state.validation_feedback)
    assert not [event for event in events(stream) if event["event"] == "action_validation_failed"]


def test_repeated_read_guard_handles_literal_collections_and_opaque_writes() -> None:
    collection = "print(apis.simple_note.search_notes(tags=['a']))"
    collection_state = TaskState(task=task())
    collection_state.record_attempt(completed_read_attempt("call-1", collection))
    collection_state.record_attempt(completed_read_attempt("call-2", collection))
    decision = action(collection)
    appworld_validate_action(collection_state, decision)
    assert_repeated_read_warning(collection_state, decision, collection)

    code = "print(apis.simple_note.show_note(note_id=1))"
    opaque_write = TaskState(task=task())
    opaque_write.record_attempt(completed_read_attempt("call-1", code))
    opaque_write.record_attempt(completed_read_attempt("call-2", code))
    opaque_write.record_attempt(
        completed_read_attempt(
            "call-3", "apis.venmo.like_transaction(transaction_id=transaction_id)"
        )
    )
    appworld_validate_action(opaque_write, action(code))


def test_repeated_read_guard_defers_to_compound_actions() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    compound_write = TaskState(task=task())
    compound_write.record_attempt(completed_read_attempt("call-1", code))
    compound_write.record_attempt(completed_read_attempt("call-2", code))
    compound_write.record_attempt(
        completed_read_attempt(
            "call-3", "if True:\n    apis.venmo.like_transaction(transaction_id=1)"
        )
    )
    appworld_validate_action(compound_write, action(code))
    appworld_validate_action(
        compound_write,
        action(f"{code}\nif True:\n    apis.venmo.like_transaction(transaction_id=2)"),
    )


def test_cached_read_requires_unambiguous_single_read_output() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    combined = f"{code}\nprint(apis.venmo.show_transactions(page_index=0))"
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", combined))
    state.record_attempt(completed_read_attempt("call-2", combined))
    decision = action(code)

    appworld_validate_action(state, decision)

    assert decision.action.arguments["code"] == code


def test_cached_read_never_replays_sensitive_api_output() -> None:
    code = "password_map = apis.supervisor.show_account_passwords()"
    state = TaskState(task=task())
    for index in range(2):
        attempt = completed_read_attempt(f"call-{index + 1}", code)
        attempt.results[0].observation["output"] = "SECRET-PASSWORD"
        state.record_attempt(attempt)
    decision = action(code)

    appworld_validate_action(state, decision)

    assert decision.action.arguments["code"] == code
    assert "SECRET-PASSWORD" not in decision.action.arguments["code"]


def test_cached_read_rejects_additional_stdout() -> None:
    code = (
        "print(apis.simple_note.show_note(note_id=1))\n"
        "print(data)"
    )
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", code))
    state.record_attempt(completed_read_attempt("call-2", code))
    decision = action(code)

    appworld_validate_action(state, decision)

    assert decision.action.arguments["code"] == code


def test_cached_read_rejects_print_keyword_output() -> None:
    direct = "print(apis.simple_note.show_note(note_id=1), end=access_token)"
    direct_state = TaskState(task=task())
    direct_state.record_attempt(completed_read_attempt("call-1", direct))
    direct_state.record_attempt(completed_read_attempt("call-2", direct))
    direct_decision = action(direct)
    appworld_validate_action(direct_state, direct_decision)
    assert direct_decision.action.arguments["code"] == direct

    assigned = "note = apis.simple_note.show_note(note_id=1)\nprint(note, end=access_token)"
    assigned_state = TaskState(task=task())
    assigned_state.record_attempt(completed_read_attempt("call-1", assigned))
    assigned_state.record_attempt(completed_read_attempt("call-2", assigned))
    assigned_decision = action(assigned)
    appworld_validate_action(assigned_state, assigned_decision)
    assert assigned_decision.action.arguments["code"] == assigned


def test_cached_read_allows_assignment_followed_by_print_of_same_variable() -> None:
    code = "note = apis.simple_note.show_note(note_id=1)\nprint(note)"
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", code))
    state.record_attempt(completed_read_attempt("call-2", code))
    decision = action(code)

    appworld_validate_action(state, decision)

    assert_repeated_read_warning(state, decision, code)


def test_repeated_read_guard_ignores_dynamic_and_expanded_arguments() -> None:
    dynamic = "print(apis.venmo.show_transactions(page_index=page_index))"
    dynamic_state = TaskState(task=task())
    dynamic_state.record_attempt(completed_read_attempt("call-1", dynamic))
    dynamic_state.record_attempt(completed_read_attempt("call-2", dynamic))
    decision = action(dynamic)
    appworld_validate_action(dynamic_state, decision)
    assert decision.action.arguments["code"] == dynamic

    expanded_one = "print(apis.simple_note.show_note(**{'note_id': 1}))"
    expanded_two = "print(apis.simple_note.show_note(**{'note_id': 2}))"
    expanded_state = TaskState(task=task())
    expanded_state.record_attempt(completed_read_attempt("call-1", expanded_one))
    expanded_state.record_attempt(completed_read_attempt("call-2", expanded_one))
    appworld_validate_action(expanded_state, action(expanded_two))


def test_repeated_read_warning_survives_control_flow_and_unrelated_calls() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    state = TaskState(task=task())
    state.record_attempt(completed_read_attempt("call-1", code))
    state.record_attempt(completed_read_attempt("call-2", code))
    state.record_attempt(
        completed_read_attempt(
            "call-3",
            "from datetime import datetime\ncurrent_date = DateTime.now()\nfor item in []:\n    print(item)",
        )
    )
    decision = action(code)
    appworld_validate_action(state, decision)
    assert_repeated_read_warning(state, decision, code)

    compound_state = TaskState(task=task())
    compound_state.record_attempt(completed_read_attempt("call-1", code))
    compound_state.record_attempt(completed_read_attempt("call-2", code))
    compound = "note = apis.simple_note.show_note(note_id=1)\nfor key in note:\n    print(key)"
    compound_decision = action(compound)
    appworld_validate_action(compound_state, compound_decision)
    assert_repeated_read_warning(compound_state, compound_decision, compound)


def test_repeated_read_guard_ignores_unexecuted_reads_and_login() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    dead_code = f"if False:\n    {code}"
    dead_state = TaskState(task=task())
    dead_state.record_attempt(completed_read_attempt("call-1", dead_code))
    dead_state.record_attempt(completed_read_attempt("call-2", dead_code))
    appworld_validate_action(dead_state, action(code))

    login_state = TaskState(task=task())
    login_state.record_attempt(completed_read_attempt("call-1", code))
    login_state.record_attempt(completed_read_attempt("call-2", code))
    login_state.record_attempt(
        completed_read_attempt(
            "call-3", "session = apis.spotify.login(username='u', password='p')"
        )
    )
    decision = action(code)
    appworld_validate_action(login_state, decision)
    assert_repeated_read_warning(login_state, decision, code)


def test_repeated_read_guard_requires_successful_ordered_mutation() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    write = "apis.venmo.like_transaction(transaction_id=1)"
    failed_write = TaskState(task=task())
    failed_write.record_attempt(completed_read_attempt("call-1", code))
    failed_write.record_attempt(completed_read_attempt("call-2", code))
    failed_write.record_attempt(completed_read_attempt("call-3", write, status="error"))
    decision = action(code)
    appworld_validate_action(failed_write, decision)
    assert_repeated_read_warning(failed_write, decision, code)

    read_then_write = TaskState(task=task())
    for index in range(2):
        read_then_write.record_attempt(
            completed_read_attempt(f"call-{index + 1}", f"{code}\n{write}")
        )
    appworld_validate_action(read_then_write, action(code))


def test_repeated_read_guard_allows_second_new_and_paginated_reads() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    second = TaskState(task=task())
    second.record_attempt(completed_read_attempt("call-1", code))
    appworld_validate_action(second, action(code))

    different = TaskState(task=task())
    different.record_attempt(completed_read_attempt("call-1", code))
    different.record_attempt(completed_read_attempt("call-2", code))
    appworld_validate_action(different, action("print(apis.simple_note.show_note(note_id=2))"))
    appworld_validate_action(
        different,
        action(
            "print(apis.simple_note.show_note(note_id=1))\n"
            "print(apis.venmo.show_transactions(page_index=0))"
        ),
    )

    paginated = TaskState(task=task())
    page_zero = "print(apis.venmo.show_transactions(page_index=0))"
    paginated.record_attempt(completed_read_attempt("call-1", page_zero))
    paginated.record_attempt(completed_read_attempt("call-2", page_zero))
    appworld_validate_action(
        paginated, action("print(apis.venmo.show_transactions(page_index=1))")
    )


def test_repeated_read_guard_resets_after_write_and_ignores_failed_reads() -> None:
    code = "print(apis.simple_note.show_note(note_id=1))"
    after_write = TaskState(task=task())
    after_write.record_attempt(completed_read_attempt("call-1", code))
    after_write.record_attempt(completed_read_attempt("call-2", code))
    after_write.record_attempt(
        completed_read_attempt("call-3", "print(apis.venmo.like_transaction(transaction_id=1))")
    )
    appworld_validate_action(after_write, action(code))

    failed = TaskState(task=task())
    failed.record_attempt(completed_read_attempt("call-1", code, status="error"))
    failed.record_attempt(completed_read_attempt("call-2", code, status="error"))
    appworld_validate_action(failed, action(code))


def test_action_policy_allows_none_or_direct_answer_as_required() -> None:
    action_only = TaskState(task=task())
    appworld_validate_action(action_only, action("print(apis.supervisor.complete_task())"))
    appworld_validate_action(
        action_only, action("print(apis.supervisor.complete_task(answer=None))")
    )
    appworld_validate_action(action_only, action("print(apis.supervisor.complete_task(None))"))
    appworld_validate_action(
        action_only, action("print(apis.supervisor.complete_task(status='success'))")
    )

    answer_task = task().model_copy(
        update={"input": json.dumps({"instruction": "How many songs are in my library?"})}
    )
    answer_state = TaskState(task=answer_task)
    appworld_validate_action(
        answer_state, action("print(apis.supervisor.complete_task(answer='4'))")
    )
    appworld_validate_action(answer_state, action("print(apis.supervisor.complete_task('4'))"))
    appworld_validate_action(
        answer_state, action("print(apis.supervisor.complete_task(**{'answer': '4'}))")
    )


def test_action_policy_allows_fixed_status_and_domain_output():
    state = TaskState(task=task())
    appworld_validate_action(state, action("print('Token saved for Spotify')"))
    appworld_validate_action(state, action("print(apis.spotify.show_profile())"))
