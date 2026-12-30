"""Stebėsena — the review list: every call a colleague has to pick up, and nothing else."""

from pathlib import Path

import pytest

FUNCTION = "Peržiūros sąrašas"

STATIC = Path(__file__).resolve().parents[2] / "src" / "app" / "static"


@pytest.fixture
def listed():
    def _of(c):
        from app.archive import list_calls

        c.session.end_session("hangup")
        sid = c.tracer.session_id
        return next((r for r in list_calls(200, needs_review=True) if r["session_id"] == sid), None)

    return _of


def test_a_review_ticket_has_what_the_colleague_needs(diagnosing, listed):
    """Peržiūros tiketas: kodėl, adresas, numeris, vieta, ko paklausti"""
    c = diagnosing("healthy_to_router")
    for text in ["Gerai", "Visuose įrenginiuose", "Taip, perkroviau"]:
        c.say(text)
    row = listed(c)
    v = row["review"]
    assert v["kind"] == "ticket" and row["ticket_id"]
    assert v["why"] == "linija veikia, klientas sako ne"
    assert "Žeimių" in v["address"] and v["phone"] == "+37060020109"
    assert v["place"] and v["ask"] and v["words"]


def test_an_unidentified_call_shows_the_address_as_heard(call, listed):
    """Neatpažintas: išgirstas adresas ir numeris"""
    c = call("+37060099999")
    for text in ["Neveikia internetas", "Tilžės gatvė 60"]:
        c.say(text)
    v = listed(c)["review"]
    assert v["kind"] == "unidentified" and "Tilžės" in v["address"]
    assert v["phone"] == "+37060099999"


def test_a_technicians_ticket_is_not_listed(diagnosing, listed):
    """Meistro tiketo sąraše nėra"""
    c = diagnosing("no_mac_observed")
    for text in [
        "Gerai",
        "Taip, galiu.",
        "Taip, galiu.",
        "Nedega nė viena",
        "Maitinimo laidas įkištas tvirtai.",
        "Ne, ir kitoje rozetėje nedega.",
        "Neturiu kompiuterio.",
    ]:
        c.say(text)
    assert listed(c) is None


def test_an_old_record_leaves_the_new_columns_empty():
    """Seni įrašai be naujų laukų nesugriauna sąrašo"""
    from app.archive import _review_row

    row = {"customer_id": "CUST009", "ticket_id": "T", "review_reason": "unfinished"}
    v = _review_row(row, {"address": "Vilniaus g. 29"})
    assert v["address"] == "Vilniaus g. 29" and v["why"] == "nebaigtas — perskambinti"
    assert v["place"] is None and v["ask"] is None and v["missing"] == [] and v["words"] == []


def test_the_tab_is_wired():
    """Skirtukas „Peržiūra“ yra, Archyvo varnelės nebėra"""
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'data-tab="review"' in html and 'id="pane-review"' in html and "js/review.js" in html
    assert "needs_review=1" in (STATIC / "js" / "review.js").read_text(encoding="utf-8")
    assert "archReview" not in html + (STATIC / "js" / "archive.js").read_text(encoding="utf-8")


def test_every_review_reason_has_a_name_in_the_list():
    """Kiekviena peržiūros priežastis sąraše vadinama lietuviškai"""
    from agent.contract.registration import REVIEW, group, reasons
    from app.monitoring import FLAG_LT

    named = {why for why in reasons() if group(why) == REVIEW}
    assert named and named <= set(FLAG_LT)
    assert {"callback_requested", "not_a_customer", "address_not_found", "stuck"} <= set(FLAG_LT)
