"""CPU limits of this process, from the cgroup or the scheduler.

Containers are usually limited by a cgroup CPU quota, while `docker run
--cpuset-cpus` limits CPUs by affinity alone. ONNX Runtime sizes its intra-op
pool from `os.cpu_count()` when nothing is set, which reads the host cores
inside a container and oversubscribes.
"""

from __future__ import annotations

import math
import os
from functools import lru_cache
from pathlib import Path


def parse_cgroup_v2_cpu_max(raw: str) -> float | None:
    """`"200000 100000"` -> 2.0. `"max 100000"` -> None (no quota)."""
    parts = raw.split()
    if len(parts) != 2 or parts[0] == "max":
        return None
    try:
        quota, period = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    if quota <= 0 or period <= 0:
        return None
    return quota / period


def parse_cgroup_v1_cpu_quota(quota: str, period: str) -> float | None:
    """`"-1"` quota means unlimited. `"150000"`/`"100000"` -> 1.5."""
    try:
        quota_us, period_us = int(quota.strip()), int(period.strip())
    except ValueError:
        return None
    if quota_us <= 0 or period_us <= 0:
        return None
    return quota_us / period_us


def thread_count_for_quota(quota: float | None, affinity: int) -> int:
    """Whole threads that fit in both the quota and the affinity, at least one."""
    if quota is None:
        return max(1, affinity)
    return max(1, min(math.floor(quota), affinity))


def _read(path: str) -> str | None:
    try:
        return Path(path).read_text()
    except OSError:
        return None


def cgroup_cpu_quota() -> float | None:
    raw_v2 = _read("/sys/fs/cgroup/cpu.max")
    if raw_v2 is not None:
        quota = parse_cgroup_v2_cpu_max(raw_v2)
        if quota is not None:
            return quota

    quota_v1 = _read("/sys/fs/cgroup/cpu/cpu.cfs_quota_us")
    period_v1 = _read("/sys/fs/cgroup/cpu/cpu.cfs_period_us")
    if quota_v1 is not None and period_v1 is not None:
        return parse_cgroup_v1_cpu_quota(quota_v1, period_v1)

    return None


def _affinity_count() -> int:
    try:
        return max(1, len(os.sched_getaffinity(0)))
    except AttributeError:
        return max(1, os.cpu_count() or 1)


@lru_cache(maxsize=1)
def available_cpus() -> int:
    """Threads this process should use for CPU-bound inference."""
    return thread_count_for_quota(cgroup_cpu_quota(), _affinity_count())
