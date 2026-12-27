from app.critic import Doubts, People, Reason, judge

FIT = [{"kind": "fits", "sentence": "x", "claim": "x", "url": "x", "shop": "x"}]
CLIENT = {"goal": "g", "we_sell": "s", "today": "2026-12-27", "customers": ["Quillmark Paper"]}


def check(shop, name, people=(), reasons=(), facts=FIT):
    return judge(shop, name, facts, ask=lambda *_: Doubts(notes="", people=[People(number=n, whole=w, sentence=s) for n, w, s in people], reasons=[Reason(**r) for r in reasons]), **CLIENT)


def test_a_customer_is_out_without_asking_the_ai():
    assert judge("quillmark.example", "Quillmark Paper", FIT, ask=None, **CLIENT).kind == "customer"


def test_a_shop_without_a_proof_is_out():
    assert judge("larkspindle.example", "Larkspindle", [], ask=None, **CLIENT).kind == "no_proof"


def test_a_doubt_without_a_proof_does_not_count():
    lie = {"kind": "closed", "why": "closed", "sentence": "This shop has closed.", "second_sentence": ""}
    assert check("tinleaf.example", "Tinleaf Tea", reasons=[lie]).verdict == "take"


def test_a_proven_reason_throws_the_shop_out():
    closed = {"kind": "closed", "why": "closed", "sentence": "We closed the shop for good at the end of November.", "second_sentence": ""}
    answer = check("saltbox-knives.example", "Saltbox Knives", reasons=[closed])
    assert answer.verdict == "drop" and answer.url == "saltbox-knives.example/news"


def test_a_part_can_not_be_bigger_than_the_whole():
    four, tenth = (4, True, "We are a team of four."), (10, False, "We are looking for our tenth colleague in customer support.")
    assert check("crumbledown.example", "Crumbledown Biscuits", people=[four, tenth]).verdict == "ask"
    two = (2, False, "We are looking for two people to answer customer emails.")
    team = (4, True, "We are a team of four. Every piece is made in our own studio.")
    assert check("mugwort-clay.example", "Mugwort & Clay", people=[two, team]).verdict == "take"


def test_code_decides_what_is_too_big():
    assert check("bigbox.example", "BigBox", people=[(11000, True, "11,000 people work at BigBox.")]).kind == "too_big"
