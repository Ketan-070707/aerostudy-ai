import sys
from pathlib import Path

import pytest

from aerostudy.core.diagnostics import (
    SIZE_GROUPS,
    CpuMeter,
    data_sizes,
    disk_free,
    process_memory,
    versions,
)
from aerostudy.core.paths import AppPaths


@pytest.mark.skipif(sys.platform != "win32", reason="measured through the Windows API")
def test_process_memory_is_real() -> None:
    memory = process_memory()
    assert memory is not None
    assert 10 * 1024**2 < memory.working_set_bytes < 8 * 1024**3
    assert memory.private_bytes > 0


def test_cpu_meter_uses_deltas() -> None:
    clock = iter([0.0, 1.0, 2.0, 2.01])
    cpu = iter([0.0, 2.0, 2.5, 2.5])
    meter = CpuMeter(lambda: next(clock), lambda: next(cpu), cores=8)
    assert meter.sample() == pytest.approx(25.0)  # 2 s of CPU in 1 s on 8 cores
    assert meter.sample() == pytest.approx(6.25)
    assert meter.sample() is None  # too short to measure


def test_data_sizes_by_group(tmp_path: Path) -> None:
    paths = AppPaths(tmp_path)
    paths.ensure_dirs()
    paths.database_file.write_bytes(b"x" * 100)
    (paths.data_dir / "aerostudy.db-wal").write_bytes(b"x" * 5)
    (paths.backups_dir / "b.db").write_bytes(b"x" * 40)
    (paths.logs_dir / "aerostudy.log").write_bytes(b"x" * 7)
    paths.config_file.write_bytes(b"x" * 3)
    sizes = data_sizes(paths)
    assert set(sizes) == set(SIZE_GROUPS)
    assert (sizes["database"], sizes["backups"], sizes["logs"], sizes["other"]) == (105, 40, 7, 3)
    assert sizes["documents"] == 0


def test_disk_free_and_versions(tmp_path: Path) -> None:
    free = disk_free(tmp_path)
    assert free is not None and free > 0
    assert disk_free(tmp_path / "missing" / "x") is None
    names = [name for name, _value in versions()]
    assert names[:3] == ["AeroStudy AI", "Python", "SQLite"]
