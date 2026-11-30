"""A run of the tests leaves no trace on the PC it runs on: not in the folder where the installed helper keeps
its state (its log, identity.json, sent.json, Plans.lua, watching.pid), not in the game's folder, not in the
registry, and no process is signalled or started that is not the test's own (sandbox.py).

On a PC where the helper is installed, a run of the suite wrote lines into its log, and a few
tests wrote the addon's Plans.lua and Fresh.lua into the real game's folder. The tests below fail when a test file
is added that does not import sandbox first, or when the tests that left those traces leave them again."""
import ast
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import scan, settings  # noqa: E402

HERE = Path(__file__).resolve().parent
HELPER = HERE.parent
REPOSITORY = HELPER.parent                     # the core's tests are in tests/ beside helper/, where this is the whole repository
NEEDS = {"fwchelper", "foreverwowcraft", "fwc", "fc", "fwch"}          # what reads the helper's settings, in the core's tests
SIBLINGS = NEEDS | {"build", "embed", "build_mac"}                       # ... and what a test of the helper's imports


def _imports(tree):
    """(line, top-level module) of every import in a file, in order, with whether it stands at the top of the file."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, a.name.split(".")[0], node in tree.body) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.append((node.lineno, node.module.split(".")[0], node in tree.body))
    return sorted(found)


def _imports_sandbox_first(path: Path, needs: set, sibling_tests: bool) -> str | None:
    """None when the file imports sandbox at its top before anything that reads the helper's settings, else why not."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = _imports(tree)
    mine = [line for line, mod, top in found if mod == "sandbox" and top]
    if not mine:
        return "does not import sandbox at its top"
    before = [(line, mod) for line, mod, top in found if top and line < mine[0] and (mod in needs or (sibling_tests and mod.startswith("test_")))]
    return f"imports {before[0][1]} (line {before[0][0]}) before sandbox" if before else None


def test_every_test_of_the_helper_imports_the_sandbox_before_anything_of_the_helper():
    files = sorted(HERE.glob("test_*.py"))
    assert len(files) > 30, files
    bad = {f.name: why for f in files if (why := _imports_sandbox_first(f, SIBLINGS, True))}
    assert not bad, bad


def test_every_test_of_the_core_that_reaches_the_helper_imports_the_sandbox_first():
    tests = REPOSITORY / "tests"
    if not (tests.is_dir() and (REPOSITORY / "foreverwowcraft").is_dir()):
        return                                                   # the helper's own repository holds no core
    files = sorted(tests.glob("test_*.py"))
    assert len(files) > 30, files
    import re
    reaching = []
    for f in files:
        text = f.read_text(encoding="utf-8")
        mods = {mod for _, mod, _ in _imports(ast.parse(text))}
        if mods & NEEDS or re.search(r"\b(fwc|fc|fwch)\.py", text):        # the core's package imports the helper's settings; its scripts run it
            reaching.append(f)
    assert len(reaching) > 30, reaching
    bad = {f.name: why for f in reaching if (why := _imports_sandbox_first(f, NEEDS, False))}
    assert not bad, bad


def test_the_sandbox_points_the_helper_at_folders_of_its_own_and_none_of_the_pcs():
    root = Path(os.environ[sandbox.MARK])
    assert settings.STATE == root / "state" and Path(tempfile.gettempdir()) in root.parents
    assert os.environ["LOCALAPPDATA"].startswith(str(root)) and os.environ["APPDATA"].startswith(str(root))     # the Startup folder, the state's default
    assert not scan.wow_dir().exists() and root in scan.wow_dir().parents                                     # no game: the PC's is not found
    assert settings.saved("WOW_DIR") == str(scan.wow_dir())                                                     # and the registry is not asked
    assert all(settings.env(name).startswith("http://127.0.0.1:9") for name in ("PIPE_URL", "SITE_URL", "UPDATE_URL", "UPDATE_API"))
    from test_register import _fresh_pc                                                                        # a test that starts from nothing
    back = _fresh_pc()
    try:
        assert not scan.wow_dir().exists() and root in scan.wow_dir().parents
        assert settings.env("PIPE_URL").startswith("http://127.0.0.1:9")
    finally:
        back()


def test_a_test_cannot_write_the_registry_signal_a_process_or_start_a_program_that_changes_the_pc():
    try:
        import winreg
    except ImportError:
        winreg = None
    if winreg:
        for call in (lambda: winreg.CreateKey(winreg.HKEY_CURRENT_USER, "Environment"), lambda: winreg.SetValueEx(0, "x", 0, 1, "y"),
                     lambda: winreg.DeleteValue(0, "x")):
            try:
                call()
            except AssertionError as e:
                assert "registry" in str(e)
            else:
                raise AssertionError("the registry can be written")
    for call in (lambda: os.kill(os.getpid(), 15), lambda: subprocess.Popen(["msiexec", "/x", "nothing"]),
                 lambda: subprocess.run([r"C:\Windows\System32\taskkill.exe", "/im", "nothing.exe"]), lambda: subprocess.Popen("setx FWC_X 1")):
        try:
            call()
        except AssertionError:
            pass
        else:
            raise AssertionError("a process can be signalled or a program that changes the PC started")


def test_a_forbidden_program_is_known_by_its_name_in_any_style_of_path_on_any_os():
    """On POSIX, where a backslash is no separator, C:\\Windows\\System32\\taskkill.exe once slipped past the sandbox
    to the real Popen: the name is taken from the text itself, so this checks the same on every OS."""
    for args in ([r"C:\Windows\System32\taskkill.exe", "/im", "x.exe"], ["/usr/bin/pkill", "-f", "x"], ["TASKKILL.EXE"], ["msiexec"],
                 [Path("setx.cmd")], r'"C:\Program Files\x\Reg.exe" add', "'/usr/bin/killall' x", r"C:\Windows\system32\schtasks.exe /query",
                 "setx FWC_X 1", ["C:/Windows/System32/net.exe", "stop", "x"], [b"/bin/kill", b"1"]):
        assert sandbox.program_name(args) in sandbox.FORBIDDEN_PROGRAMS, args
    for args in ([sys.executable, "-c", "pass"], ["git", "show"], "bash run.sh", [r"C:\Program Files\Git\bin\bash.exe"], "/usr/bin/node -e 1", [], ""):
        assert sandbox.program_name(args) not in sandbox.FORBIDDEN_PROGRAMS, args
    assert sandbox.program_name([r"C:\Windows\System32\taskkill.exe"]) == "taskkill"
    for call in (lambda: subprocess.Popen([r"C:\Windows\System32\taskkill.exe", "/im", "nothing.exe"]),
                 lambda: subprocess.Popen("/usr/bin/pkill nothing"), lambda: subprocess.run(["/bin/kill", "-9", "1"])):
        try:
            call()
        except AssertionError as e:
            assert "must not start" in str(e)
        else:
            raise AssertionError("a program that changes the PC can be started")


def test_a_test_can_signal_a_process_it_started_and_no_other():
    """os.kill (which Popen.kill() and .terminate() use on Linux and macOS) ends a child the test started, called
    directly (SIGTERM ends a process on Windows too); for any pid the test did not start it raises, and the real os.kill is not reached."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        os.kill(child.pid, signal.SIGTERM)
        assert child.wait(timeout=30) != 0, "the child was not ended"
    finally:
        if child.poll() is None:
            child.kill()
            child.wait()
    ran = subprocess.run([sys.executable, "-c", "pass"])                  # one started by run is its own too, while it lives
    assert ran.returncode == 0
    reached = []
    stand_in = lambda pid, sig: reached.append((pid, sig))              # noqa: E731
    cells = dict(zip(os.kill.__code__.co_freevars, os.kill.__closure__))   # the sandbox's wrapper keeps the real os.kill here
    real = cells["real_kill"].cell_contents
    cells["real_kill"].cell_contents = stand_in
    try:
        for pid in (os.getppid(), os.getpid(), 999999, child.pid):       # the parent, ourselves, nobody's, and a child that has ended
            try:
                os.kill(pid, signal.SIGTERM)
            except AssertionError as e:
                assert "did not start" in str(e)
            else:
                raise AssertionError(f"os.kill reached pid {pid}, which this test did not start")
    finally:
        cells["real_kill"].cell_contents = real
    assert not reached, reached


def test_the_helper_keeps_its_state_where_it_is_told_to():
    """The helper, told by FWC_STATE (or by FC_STATE, as before) where to keep its state, keeps nothing where it would otherwise."""
    pretend = Path(tempfile.mkdtemp()) / "pretend"
    mine = Path(tempfile.mkdtemp()) / "mine"
    for name in ("FWC_STATE", "FC_STATE"):
        env = _env_of_another_pc(pretend)
        env[name] = str(mine)
        code = f"import sys; sys.path.insert(0, {str(HELPER)!r}); from fwchelper import settings; print(settings.STATE)"
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True).stdout.strip()
        assert Path(out) == mine, (name, out)
    assert not pretend.exists()


def _env_of_another_pc(pretend: Path) -> dict:
    """The environment of a PC where the helper is installed: where it keeps its state by default is `pretend`
    (LOCALAPPDATA on Windows, the home folder elsewhere), no setting of its own, nothing of this sandbox."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("FWC_", "FC_"))}
    env.update(LOCALAPPDATA=str(pretend), APPDATA=str(pretend / "Roaming"), HOME=str(pretend), USERPROFILE=str(pretend))
    return env


# The tests that wrote into the real state folder (test_app: its last test) and into the real game's folder (the
# watch in test_app, test_factions, test_no_realm, test_realm_ids, test_register: Plans.lua and Fresh.lua of the addon),
# run alone as the suite runs them, on a PC where the helper keeps its state in `pretend` and the game is found at `game`.
LEAKED = ("test_factions.py", "test_no_realm.py", "test_realm_ids.py", "test_register.py", "test_app.py")


def test_the_tests_that_once_left_traces_leave_none():
    pretend = Path(tempfile.mkdtemp()) / "pretend"
    pretend.mkdir()
    old_state = HELPER / "state"                       # where it is on a system that has neither: beside the helper
    before = sorted(p.relative_to(old_state).as_posix() for p in old_state.rglob("*")) if old_state.is_dir() else None
    for name in LEAKED:
        env = _env_of_another_pc(pretend)
        r = subprocess.run([sys.executable, str(HERE / name)], env=env, capture_output=True, text=True, cwd=tempfile.gettempdir(), timeout=900)
        assert r.returncode == 0, (name, r.stdout[-800:], r.stderr[-1500:])
        left = sorted(p.relative_to(pretend).as_posix() for p in pretend.rglob("*"))
        assert not left, f"{name} left {left} in the folder where the installed helper keeps its state"
    if before is not None:
        assert before == sorted(p.relative_to(old_state).as_posix() for p in old_state.rglob("*")), "a test changed state/ beside the helper"


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
