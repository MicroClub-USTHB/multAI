"""CPU limit parsing and thread sizing. No model or database needed."""

from app.core.cpu import (
    parse_cgroup_v1_cpu_quota,
    parse_cgroup_v2_cpu_max,
    thread_count_for_quota,
)


def test_v2_quota() -> None:
    assert parse_cgroup_v2_cpu_max("200000 100000") == 2.0
    assert parse_cgroup_v2_cpu_max("150000 100000") == 1.5


def test_v2_unlimited_or_garbage() -> None:
    assert parse_cgroup_v2_cpu_max("max 100000") is None
    assert parse_cgroup_v2_cpu_max("nonsense") is None
    assert parse_cgroup_v2_cpu_max("0 100000") is None


def test_v1_quota() -> None:
    assert parse_cgroup_v1_cpu_quota("150000", "100000") == 1.5
    assert parse_cgroup_v1_cpu_quota("-1", "100000") is None
    assert parse_cgroup_v1_cpu_quota("bad", "100000") is None


def test_thread_count_rounds_down_and_keeps_one() -> None:
    assert thread_count_for_quota(4.0, 32) == 4
    # A cpuset can allow fewer CPUs than the quota.
    assert thread_count_for_quota(8.0, 2) == 2
    assert thread_count_for_quota(1.5, 32) == 1
    assert thread_count_for_quota(0.5, 32) == 1
    assert thread_count_for_quota(None, 6) == 6
    assert thread_count_for_quota(None, 0) == 1
