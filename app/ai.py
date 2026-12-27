"""The only file that knows Gemini. Everybody else just calls `ask`.

- The answer must fit a form (a pydantic class), so an agent can't answer with free text.
- Every answer is saved in data/answers. The same question costs no second request, unless a run asks for fresh answers.
- The free plan allows only a few requests a minute. If one model is at its limit or busy, the next one is asked. Only if all are, we wait.
"""
import hashlib
import json
import os
import time
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from langsmith import traceable
from pydantic import BaseModel, ValidationError

ROOT = Path(__file__).parent.parent
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
os.environ.setdefault("LANGSMITH_TRACING", "true" if os.getenv("LANGSMITH_API_KEY") else "false")
os.environ.setdefault("LANGSMITH_PROJECT", "footnote")

ANSWERS = ROOT / "data" / "answers"
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash"]
Form = TypeVar("Form", bound=BaseModel)


@dataclass
class Meter:
    """Counts the requests of one step. `fresh` means: ask the AI, even if the answer is saved."""
    requests: int = 0
    fresh: bool = False
    waits: tuple[int, ...] = (10, 25)
    until: float = float("inf")  # a clock time. After it no new request starts


meter: ContextVar[Meter] = ContextVar("meter", default=Meter())


class AiError(Exception):
    """No model gave a usable answer."""


class UsedUp(AiError):
    """The free requests of all models are used up for today."""


over_until: dict[str, float] = {}  # a model whose free day is over is left alone for a while


@traceable(run_type="llm", name="Gemini")
def _gemini(model: str, rules: str, question: str, form: type[BaseModel]) -> str:
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""), http_options=types.HttpOptions(timeout=20_000, retry_options=types.HttpRetryOptions(attempts=1)))
    config = types.GenerateContentConfig(system_instruction=rules, response_mime_type="application/json", response_schema=form, temperature=0,
                                         automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
    return client.models.generate_content(model=model, contents=question, config=config).text or ""


def ask(rules: str, question: str, form: type[Form], call=_gemini, sleep=time.sleep) -> Form:
    """Asks the AI and returns the filled form."""
    now, shape = meter.get(), json.dumps(form.model_json_schema(), sort_keys=True)
    saved = ANSWERS / f"{hashlib.sha256('|'.join([rules, question, shape]).encode()).hexdigest()[:20]}.json"
    if saved.exists() and not now.fresh:
        return form.model_validate_json(saved.read_text(encoding="utf-8"))
    problem = "no answer"
    for wait in (*now.waits, None):
        for model in MODELS:  # each model has its own limit, so if one is too busy the next one is asked at once
            if over_until.get(model, 0) > time.time():
                continue
            if time.time() > now.until:
                raise AiError(f"out of time, {problem}")
            now.requests += 1
            try:
                answer = form.model_validate_json(call(model, rules, question, form))
            except ValidationError:
                problem = f"{model} did not fill the form"
                continue
            except errors.APIError as error:
                problem = f"{model}: {error.code}"
                if error.code == 429 and "PerDay" in str(error):
                    over_until[model] = time.time() + 1200
                if error.code in (401, 403):
                    raise AiError("Google refuses the key. Is it from a project with the free plan?") from None
                continue
            except Exception as error:  # no connection, no key, or too slow: Google's library has many errors for that
                problem = f"{model}: {type(error).__name__}"
                continue
            try:
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_text(answer.model_dump_json(indent=1), encoding="utf-8")
            except OSError:
                pass  # online nothing can be saved in the folder, and that is fine
            return answer
        if all(over_until.get(m, 0) > time.time() for m in MODELS):
            raise UsedUp("the free requests for today are used up")
        if wait is None or time.time() + wait > now.until:
            break
        sleep(wait)  # all of them are at their limit for this minute
    raise AiError(problem)
