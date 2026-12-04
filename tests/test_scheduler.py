from datetime import datetime, timezone

import pytest

from data_pipeline import scheduler
from data_pipeline.pipeline import Snapshot
from data_pipeline.transform import transform_vehicles
from starter.api.dott_api import GBFSError

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def snapshot(count=1, errors=()):
    raw = [{"bike_id": f"b{i}", "lat": 48.85, "lon": 2.35} for i in range(count)]
    return Snapshot(NOW, transform_vehicles(raw, NOW).vehicles, {}, None, errors)


class FakeStore:
    def __init__(self, error=None):
        self.error, self.saved, self.runs = error, [], []

    def save(self, item):
        if self.error:
            raise self.error
        self.saved.append(item)

    def record_run(self, started_at, status, vehicles, rejected, errors):
        self.runs.append((status, vehicles, errors))


def run(postgres, cassandra, collect=snapshot):
    return scheduler.run_once(collect, postgres, cassandra, now=lambda: NOW)


def test_success_loads_both_stores():
    postgres, cassandra = FakeStore(), FakeStore()
    assert run(postgres, cassandra) == "success"
    assert len(postgres.saved) == len(cassandra.saved) == 1
    assert postgres.runs == [("success", 1, [])]


@pytest.mark.parametrize("failing", ["postgres", "cassandra"])
def test_one_store_down_does_not_block_the_other(failing):
    stores = {"postgres": FakeStore(), "cassandra": FakeStore()}
    stores[failing].error = ConnectionError("secret-host unreachable")
    assert run(stores["postgres"], stores["cassandra"]) == "partial"
    other = "cassandra" if failing == "postgres" else "postgres"
    assert len(stores[other].saved) == 1
    assert stores["postgres"].runs[0][2] == [f"{failing}: ConnectionError"]


def test_both_stores_down():
    assert run(FakeStore(OSError()), FakeStore(OSError())) == "failed"


def test_source_warning_marks_run_partial():
    assert run(FakeStore(), FakeStore(), lambda: snapshot(errors=("weather",))) == "partial"


def test_source_outage_is_journaled_and_keeps_current_data():
    def collect():
        raise GBFSError("down")

    postgres, cassandra = FakeStore(), FakeStore()
    assert run(postgres, cassandra, collect) == "failed"
    assert postgres.saved == []
    assert postgres.runs[0][:2] == ("failed", 0)


def test_empty_feed_never_erases_current_fleet():
    postgres = FakeStore()
    assert run(postgres, FakeStore(), lambda: snapshot(count=0)) == "failed"
    assert postgres.saved == []


def test_journal_failure_does_not_crash():
    postgres = FakeStore()
    postgres.record_run = lambda *args: (_ for _ in ()).throw(OSError())
    assert run(postgres, FakeStore()) == "success"


def test_loop_survives_unexpected_errors_and_waits_between_runs():
    delays, outcomes = [], [RuntimeError("bug"), "success"]

    def job():
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome

    scheduler.run_forever(job, 600, sleep=delays.append, iterations=2, clock=lambda: 0)
    assert outcomes == []
    assert delays == [600]


def test_main_wires_stores_from_environment(monkeypatch):
    calls = []
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-only")
    monkeypatch.setattr(scheduler, "load_dotenv", lambda: None)
    monkeypatch.setattr(scheduler.PostgresStore, "init_schema", lambda self: calls.append("schema"))
    monkeypatch.setattr(scheduler, "run_once", lambda *args: calls.append("run"))
    monkeypatch.setattr(scheduler, "run_forever", lambda job, interval: (job(), calls.append(interval)))
    scheduler.main()
    assert calls == ["schema", "run", 600]
