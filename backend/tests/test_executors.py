import asyncio

import pytest

from atlas.executors.approvals import ApprovalQueue
from atlas.executors.registry import default_registry


@pytest.mark.asyncio
async def test_run_python_tier1():
    reg = default_registry()
    out = await reg.execute("run_python", code="print(2 + 2)")
    assert "4" in out


@pytest.mark.asyncio
async def test_destructive_requires_approval_and_denial_blocks(tmp_path):
    reg = default_registry()
    queue = ApprovalQueue()
    victim = tmp_path / "keep.txt"
    victim.write_text("important")

    async def deny_soon():
        await asyncio.sleep(0.05)
        queue.resolve(queue.pending()[0].id, approved=False)

    asyncio.get_event_loop().create_task(deny_soon())
    out = await reg.execute("delete_path", approval_queue=queue, path=str(victim))
    assert "DENIED" in out and victim.exists()


@pytest.mark.asyncio
async def test_destructive_approved_executes(tmp_path):
    reg = default_registry()
    queue = ApprovalQueue()
    victim = tmp_path / "gone.txt"
    victim.write_text("bye")

    async def approve_soon():
        await asyncio.sleep(0.05)
        queue.resolve(queue.pending()[0].id, approved=True)

    asyncio.get_event_loop().create_task(approve_soon())
    out = await reg.execute("delete_path", approval_queue=queue, path=str(victim))
    assert "deleted" in out and not victim.exists()


@pytest.mark.asyncio
async def test_destructive_without_a_queue_is_refused(tmp_path):
    reg = default_registry()
    victim = tmp_path / "safe.txt"
    victim.write_text("still here")
    out = await reg.execute("delete_path", path=str(victim))
    assert "DENIED" in out and victim.exists()


@pytest.mark.asyncio
async def test_run_python_is_killed_at_the_timeout():
    from atlas.executors.registry import _run_python

    out = await _run_python("import time; time.sleep(30)", timeout=0.5)
    assert out == "[TIMEOUT after 0.5s]"


@pytest.mark.asyncio
async def test_approved_delete_removes_a_whole_directory(tmp_path):
    reg = default_registry()
    victim = tmp_path / "tree"
    (victim / "inner").mkdir(parents=True)
    (victim / "inner" / "a.txt").write_text("x")
    queue = ApprovalQueue()

    task = asyncio.create_task(reg.execute("delete_path", approval_queue=queue, path=str(victim)))
    await asyncio.sleep(0.05)
    queue.resolve(queue.pending()[0].id, approved=True)
    out = await task
    assert "deleted" in out and not victim.exists()


@pytest.mark.asyncio
async def test_deleting_a_missing_path_is_a_no_op(tmp_path):
    from atlas.executors.registry import _delete_path

    assert "deleted" in await _delete_path(str(tmp_path / "nope"))


def test_for_team_skips_unknown_tool_names():
    reg = default_registry()
    names = [t.name for t in reg.for_team(["run_python", "not_a_tool", "delete_path"])]
    assert names == ["run_python", "delete_path"]


@pytest.mark.asyncio
async def test_approved_delete_removes_file_and_directory(tmp_path):
    reg = default_registry()
    queue = ApprovalQueue()
    victim_file = tmp_path / "note.txt"
    victim_file.write_text("x")
    victim_dir = tmp_path / "scratch"
    (victim_dir / "inner").mkdir(parents=True)
    (victim_dir / "inner" / "a.txt").write_text("y")

    async def approve_all():
        for _ in range(2):
            while not queue.pending():
                await asyncio.sleep(0.01)
            queue.resolve(queue.pending()[0].id, approved=True)

    approver = asyncio.create_task(approve_all())
    out_file = await reg.execute("delete_path", approval_queue=queue, path=str(victim_file))
    out_dir = await reg.execute("delete_path", approval_queue=queue, path=str(victim_dir))
    await approver

    assert out_file == f"deleted {victim_file}"
    assert out_dir == f"deleted {victim_dir}"
    assert not victim_file.exists() and not victim_dir.exists()


@pytest.mark.asyncio
async def test_run_python_timeout_kills_the_process():
    from atlas.executors.registry import _run_python

    out = await _run_python("import time; time.sleep(30)", timeout=0.5)
    assert out == "[TIMEOUT after 0.5s]"


@pytest.mark.asyncio
async def test_run_python_keeps_only_the_tail_of_long_output():
    from atlas.executors.registry import _run_python

    out = await _run_python("print('a' * 9000 + 'END')")
    assert len(out) == 8000
    assert out.rstrip().endswith("END")


class _FakeProc:
    def __init__(self, output: bytes = b"", hang: bool = False) -> None:
        self._output = output
        self._hang = hang
        self.killed = False

    async def communicate(self) -> tuple[bytes, None]:
        if self._hang:
            await asyncio.sleep(30)
        return self._output, None

    def kill(self) -> None:
        self.killed = True


def _patch_subprocess(monkeypatch: pytest.MonkeyPatch, proc: _FakeProc) -> list[tuple]:
    calls: list[tuple] = []

    async def fake_exec(*args, **kwargs):
        calls.append(args)
        return proc

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_exec)
    return calls


@pytest.mark.asyncio
async def test_run_powershell_passes_the_command_without_a_profile(monkeypatch):
    from atlas.executors.registry import _run_powershell

    calls = _patch_subprocess(monkeypatch, _FakeProc(b"hello\r\n"))
    out = await _run_powershell("Write-Output hello")
    assert out == "hello\r\n"
    assert calls == [("powershell", "-NoProfile", "-Command", "Write-Output hello")]


@pytest.mark.asyncio
async def test_run_powershell_timeout_kills_the_process(monkeypatch):
    from atlas.executors.registry import _run_powershell

    proc = _FakeProc(hang=True)
    _patch_subprocess(monkeypatch, proc)
    out = await _run_powershell("Start-Sleep 30", timeout=0.05)
    assert out == "[TIMEOUT after 0.05s]"
    assert proc.killed


@pytest.mark.asyncio
async def test_run_powershell_keeps_only_the_tail_of_long_output(monkeypatch):
    from atlas.executors.registry import _run_powershell

    _patch_subprocess(monkeypatch, _FakeProc(b"a" * 9000 + b"END"))
    out = await _run_powershell("anything")
    assert len(out) == 8000
    assert out.endswith("END")
