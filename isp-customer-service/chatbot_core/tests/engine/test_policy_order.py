"""The policy chain keeps today's precedence (docs/archive/refactoring/M4_decide.md §5): the
families are ported top-down, so the chain is always a prefix of the §5 order."""

from agent.decide.policy import RULES

FUNCTION = "Taisyklių tvarka"

# §5 rows, highest precedence first.
SECTION_5 = [
    (1, "dialog.greeting"),
    # Not in §5: a bare „taip" over a question the caller never heard (T53).
    (1.5, "dialog.unheard"),
    # Not in §5: a turn with nothing but „Tu robotas?" gets its reaction and our question (T50).
    (1.7, "dialog.react"),
    (2, "closing"),
    # Not in §5: born in wave 2c-4. A system that did not answer plans its manifest's
    # fallback before any family plans around a check that never ran.
    (2.5, "tools.unavailable"),
    # Not in §5: „palaukit" to a contact or identification question keeps the question (D-32).
    (2.8, "dialog.wait"),
    # Not in §5: a request for a person and our two questions about it (T50).
    (2.9, "person"),
    (3, "ticket"),
    # Row 5 moved ahead of the identify phase (T19): a yes to „another address?" reopens
    # identification and the phase asks its first step in that very turn.
    (3.4, "identification.reopen_confirm_answer"),
    # Not in §5: D-23. The identify phase owns its turns before the head guards.
    (3.5, "identify"),
    (4, "dialog.end_confirm_answer"),
    (6, "dialog.cannot_now"),
    (7, "dialog.farewell_mid_process"),
    # Not in §5: born 2026-10-14. „Ar teisingai išgirdau — jūsų vardas X?" is read before the
    # name ladder, like the address confirmation.
    (7.5, "identification.name_confirm"),
    (8, "identification.caller_intro"),
    (10, "identification.address_correction"),
    (11, "dialog.callback_goodbye_due"),
    (12, "side_topic"),
    (13, "diagnosis.hypothesis_confirm"),
    (14, "dialog.confirm_end"),
    (15, "inform"),
    (16, "procedure"),
    (17, "diagnosis"),
    (18, "dialog.stuck_backstop"),
    (19, "dialog.wait_ack"),
    (20, "dialog.free_reply"),
]


def test_rules_follow_section_5_order():
    # Rows 1-10 are rule families of their own; the last entry is the stage families
    # (rows 11-20), whose scripted words come from the narrator's reply layer.
    ported = [(row, family) for row, family, _rule in RULES]
    assert ported[-1] == (20, "stage")
    assert all(entry in SECTION_5 for entry in ported[:-1])
    rows = [row for row, _family in ported]
    assert rows == sorted(rows)
    # Every row of the head (1-10) is ported, in order, with 2c's family in its place.
    # Row 6 (the cannot-now shield) went with v1's `resolution.procedure`, which gated it;
    # row 9 (the old address ladder) went with T19 — the identify phase owns those turns.
    head = [row for row, _f in ported if row <= 10]
    assert head == [1, 1.5, 1.7, 2, 2.5, 2.8, 2.9, 3, 3.4, 3.5, 4, 7, 7.5, 8, 10]
