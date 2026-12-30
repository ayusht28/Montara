import pytest

from smritikavach.memory import AuditLog
from smritikavach.memory.audit import GENESIS, canonical_json, entry_hash


@pytest.fixture
def audit():
    log = AuditLog()
    for number in range(6):
        log.append("test", {"number": number, "name": "ü"})
    return log


def change(audit, sql, *parameters):
    with audit.db.transaction() as connection:
        connection.execute(sql, parameters)


def test_untouched_chain(audit):
    result = audit.verify()
    assert (result.ok, result.first_bad_index, result.length) == (True, None, 6)
    assert result.head_hash == audit.head_hash == audit.entries()[0].hash
    assert audit.entries(newest_first=False)[0].prev_hash == GENESIS
    assert AuditLog().verify().ok


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE audit SET payload = '{\"number\":99}' WHERE idx = 3",
        "UPDATE audit SET payload = 'not json' WHERE idx = 3",
        "UPDATE audit SET payload = payload || ' ' WHERE idx = 3",
        "UPDATE audit SET event = 'other' WHERE idx = 3",
        "UPDATE audit SET time = '2020-01-01' WHERE idx = 3",
        "UPDATE audit SET hash = 'abc' WHERE idx = 3",
        "UPDATE audit SET prev_hash = 'abc' WHERE idx = 3",
        "DELETE FROM audit WHERE idx = 3",
    ],
)
def test_edited_or_removed_entry(audit, sql):
    change(audit, sql)
    result = audit.verify()
    assert not result.ok and result.first_bad_index == 3 and result.reason
    assert audit.entries()  # still viewable


def test_removed_entry_after_renumbering(audit):
    change(audit, "DELETE FROM audit WHERE idx = 2")
    change(audit, "UPDATE audit SET idx = idx - 1 WHERE idx > 2")
    assert audit.verify().first_bad_index == 2


def test_reordered_entries(audit):
    for old, new in ((2, 100), (4, 2), (100, 4)):
        change(audit, "UPDATE audit SET idx = ? WHERE idx = ?", new, old)
    assert audit.verify().first_bad_index == 2


def test_edit_with_its_own_hash_recomputed_breaks_the_next_entry(audit):
    old = audit.entries(newest_first=False)[3]
    payload = {"number": 99}
    digest = entry_hash(3, old.time, old.event, payload, old.prev_hash)
    change(audit, "UPDATE audit SET payload = ?, hash = ? WHERE idx = 3", canonical_json(payload), digest)
    assert audit.verify().first_bad_index == 4


def test_entries_cut_off_the_end_stay_detected_after_new_writes(audit):
    change(audit, "DELETE FROM audit WHERE idx >= 4")
    assert audit.verify().first_bad_index == 4
    audit.append("test", {})
    assert audit.verify().first_bad_index == 4


def test_all_entries_removed(audit):
    change(audit, "DELETE FROM audit")
    assert audit.verify().first_bad_index == 0


def test_a_full_rebuild_is_found_only_with_a_noted_head(audit):
    noted = audit.head_hash
    audit.append("test", {"later": True})
    assert audit.verify(noted).ok
    change(audit, "DELETE FROM audit")
    change(audit, "UPDATE audit_head SET length = 0, hash = ?", GENESIS)
    audit.append("test", {"fake": True})
    assert audit.verify().ok  # the documented limit
    assert not audit.verify(noted).ok
