from app.facts import problem_in_email
from app.writer import Email, write_email

FACTS = [{"kind": "size", "claim": "Three people", "sentence": "Three of us pack every order by hand.", "url": "u", "shop": "s"},
         {"kind": "fits", "claim": "Needs help for 20 hours", "sentence": "Please help us answer our customers, 20 hours a week.", "url": "u", "shop": "s"}]


def test_the_check_finds_what_is_wrong():
    assert problem_in_email("Hello, you need help [1]. Shall we talk?", FACTS) == ""
    assert "no proven fact" in problem_in_email("Hello, nice shop.", FACTS)
    assert "number 7" in problem_in_email("Hello [1] [7].", FACTS)
    assert "number 95" in problem_in_email("I save you 95 percent [1].", FACTS)
    assert "fact [1]" in problem_in_email("You are three people [2].", FACTS)


def test_the_reason_for_the_email_is_always_fact_one():
    assert write_email("T", FACTS, "x", ask=lambda *_: Email(subject="s", body="You need help [1]."))["facts"][0]["kind"] == "fits"


def test_a_wrong_email_is_written_again_and_then_replaced():
    answers = [Email(subject="s", body="We save you 95 percent [1]."), Email(subject="s", body="You need help [1].")]
    assert write_email("T", FACTS, "x", ask=lambda *_: answers.pop(0))["by"] == "Writer"
    bad = write_email("T", FACTS, "AI assistants", ask=lambda *_: Email(subject="s", body="We save you 95 percent [1]."))
    assert bad["by"] == "Code" and problem_in_email(bad["body"], FACTS) == ""
