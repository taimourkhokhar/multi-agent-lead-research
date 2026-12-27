import pytest
from google.genai import errors
from pydantic import BaseModel

from app import ai


class Small(BaseModel):
    next: str


@pytest.fixture(autouse=True)
def empty_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(ai, "ANSWERS", tmp_path)
    ai.over_until.clear()


def api_error(code):
    return errors.APIError(code, {"error": {"message": "x", "code": code}})


def pretend(*answers):
    left, models = list(answers), []

    def call(model, rules, question, form):
        models.append(model)
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    return call, models


def test_the_same_question_costs_one_request():
    call, models = pretend('{"next": "scout"}')
    assert ai.ask("r", "q", Small, call).next == ai.ask("r", "q", Small, call).next == "scout" and len(models) == 1


def test_it_waits_only_when_every_model_is_at_its_limit():
    call, models = pretend(*[api_error(429)] * 3, '{"next": "finish"}')
    waited = []
    assert ai.ask("r", "q", Small, call, waited.append).next == "finish" and waited == [10] and models == [*ai.MODELS, ai.MODELS[0]]


def test_it_gives_up_with_a_clear_error():
    call, _ = pretend(*[api_error(503)] * 9)
    with pytest.raises(ai.AiError, match="503"):
        ai.ask("r", "q", Small, call, lambda _: None)


def test_a_busy_model_is_replaced():
    call, models = pretend(api_error(503), '{"next": "finish"}')
    ai.ask("r", "q", Small, call)
    assert models == ai.MODELS[:2]


def test_a_wrong_form_is_asked_again_and_never_used():
    call, _ = pretend("sure, I will help you", '{"next": "scout"}')
    assert ai.ask("r", "q", Small, call).next == "scout"


def test_a_refused_key_stops_at_once():
    call, models = pretend(api_error(403))
    with pytest.raises(ai.AiError, match="free plan"):
        ai.ask("r", "q", Small, call)
    assert len(models) == 1 and not list(ai.ANSWERS.iterdir())


def test_it_stops_when_the_time_is_over(monkeypatch):
    call, models = pretend(api_error(429), '{"next": "scout"}')
    ai.meter.set(ai.Meter(until=0))
    with pytest.raises(ai.AiError, match="out of time"):
        ai.ask("r", "q", Small, call)
    ai.meter.set(ai.Meter())
    assert models == []


def test_a_slow_or_broken_connection_only_means_the_next_model():
    class ReadTimeout(Exception):
        pass
    call, models = pretend(ReadTimeout("too slow"), '{"next": "finish"}')
    assert ai.ask("r", "q", Small, call).next == "finish" and models == ai.MODELS[:2]


def test_a_day_without_free_requests_is_said_clearly_and_does_not_wait():
    used = errors.APIError(429, {"error": {"message": "quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier", "code": 429}})
    call, models = pretend(used, used, used)
    with pytest.raises(ai.UsedUp):
        ai.ask("r", "q", Small, call, lambda _: pytest.fail("it must not wait"))
    with pytest.raises(ai.UsedUp):
        ai.ask("r", "another", Small, call)  # no model is asked again
    assert models == ai.MODELS
    ai.over_until.clear()
