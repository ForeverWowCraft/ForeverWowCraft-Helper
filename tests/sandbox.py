"""Every test file imports this first (before anything of fwchelper): a run of the tests keeps to
a folder of its own, and touches nothing of the PC it runs on.

What it does, once per process, as the file is imported:

* the helper's state folder (settings.STATE: the log, identity.json, sent.json, Plans.lua,
  watching.pid ...) is a new folder in the temp folder, named by FWC_STATE before fwchelper reads
  its settings; LOCALAPPDATA and APPDATA are pointed there too, so that nothing which asks for
  the user's application data (the Startup folder, the state's default) reaches the real ones;
* every FWC_* and FC_* setting of the PC is dropped from the environment, and the game folder
  (FWC_WOW_DIR) is a folder that does not exist: the helper finds no game, as on a PC without one,
  and a test that wants a game makes its own and names it;
* the pipe, the site and the update addresses are 127.0.0.1:9, where nobody listens;
* settings.saved() (what `setx` kept in the registry) reads the environment only;
* the registry cannot be written, a process cannot be signalled with os.kill (nor a group with
  os.killpg) unless the test itself started it with subprocess (Popen, run, check_output ...) and it has
  not ended yet, so that Popen.kill() and .terminate() of a test's own child work and the helper
  running on the PC, or the test itself, can never be signalled (os.kill(pid, 0), which only asks
  whether a process lives, is allowed on Linux and macOS); and the programs that change the PC
  (msiexec, taskkill, setx, schtasks, reg, ...) cannot be started: a test that tries gets an AssertionError saying so. A test that stands those in for itself (a fake
  registry, a replaced subprocess.Popen) is not in their way.

A test file begins with
    import sandbox  # noqa: F401 - first: the state folder of this run, before fwchelper reads its settings
"""
from __future__ import annotations
import atexit
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent
MARK = "FWC_TEST_SANDBOX"                          # in the environment: the sandbox of the process that made it, kept by its children

# what the sandbox does not allow: starting these (by file name, without .exe) changes the PC or the helper running on it
FORBIDDEN_PROGRAMS = {"msiexec", "taskkill", "setx", "schtasks", "reg", "regedit", "wscript", "cscript", "sc", "net", "powershell",
                      "pwsh", "launchctl", "osascript", "open", "pkill", "killall", "kill"}


def program_name(args) -> str:
    """The name of the program a Popen is asked to start, whatever the OS the test runs on and the style of the path:
    lower case, without the folder (split at / and at \\ alike, as POSIX does not take a backslash for a separator)
    and without a .exe, .com, .bat or .cmd ending. `args` is a list (its first item) or a command string (its first
    word, or what stands in the quotes it opens with)."""
    first = args if isinstance(args, (str, bytes, os.PathLike)) else (args[0] if args else "")
    first = os.fsdecode(first).strip()
    if isinstance(args, (str, bytes)):
        if first[:1] in ('"', "'"):
            first = first[1:].split(first[0])[0]
        else:
            first = first.split(" ")[0]
    else:
        first = first.strip("\"'")
    name = first.replace("\\", "/").rsplit("/", 1)[-1].lower()
    for ending in (".exe", ".com", ".bat", ".cmd"):
        if name.endswith(ending):
            return name[:-len(ending)]
    return name


def elsewhere(root: Path) -> dict:
    """The settings that point away from the PC's game and from the network: a game folder that does not
    exist, and addresses where nobody listens. A test that clears the FWC_* settings to start from nothing
    (test_register._fresh_pc) puts these back, so that nothing it then does reaches the real game or the real pipe."""
    return {
        "FWC_WOW_DIR": str(root / "no game" / "World of Warcraft"),
        "FWC_PIPE_URL": "http://127.0.0.1:9", "FWC_SITE_URL": "http://127.0.0.1:9",
        "FWC_UPDATE_URL": "http://127.0.0.1:9/releases/latest", "FWC_UPDATE_API": "http://127.0.0.1:9/api",
    }


def _make() -> Path:
    root = Path(tempfile.mkdtemp(prefix="fwc-test-"))
    for k in [k for k in os.environ if k.startswith(("FWC_", "FC_"))]:
        del os.environ[k]
    os.environ.update({
        MARK: str(root),
        "FWC_STATE": str(root / "state"),
        "LOCALAPPDATA": str(root / "LocalAppData"),
        "APPDATA": str(root / "AppData"),
        **elsewhere(root),
    })
    return root


def _forbid_writes() -> None:
    """The registry, other processes and the programs that change the PC: a test must not reach them."""
    def refuse(what):
        def refused(*a, **kw):
            raise AssertionError(f"a test must not {what}: stand it in for (a fake registry, a replaced subprocess.Popen)")
        return refused
    try:
        import winreg
    except ImportError:
        winreg = None
    if winreg:
        for name in ("CreateKey", "CreateKeyEx", "SetValue", "SetValueEx", "DeleteKey", "DeleteKeyEx", "DeleteValue"):
            if hasattr(winreg, name):
                setattr(winreg, name, refuse(f"write the registry (winreg.{name})"))
    real_kill = os.kill
    children: dict = {}                                # pid -> the Popen of a process this test started (subprocess.run and check_output make one too)

    def own(pid) -> bool:
        child = children.get(pid)
        return child is not None and child.returncode is None      # one that has been waited for is gone: its pid may be another's now

    def kill(pid, sig):
        if own(pid) or (os.name != "nt" and sig == 0):  # sig 0 only asks whether it lives (cli._running); on Windows even that ends it
            return real_kill(pid, sig)
        raise AssertionError("a test must not signal a process it did not start (os.kill)")
    os.kill = kill
    if hasattr(os, "killpg"):
        real_killpg = os.killpg

        def killpg(pgid, sig):                         # a group a test started (start_new_session=True: its leader is its child)
            if own(pgid):
                return real_killpg(pgid, sig)
            raise AssertionError("a test must not signal a process group it did not start (os.killpg)")
        os.killpg = killpg

    class Popen(subprocess.Popen):
        def __init__(self, args, *a, **kw):
            name = program_name(args)
            if name in FORBIDDEN_PROGRAMS:
                raise AssertionError(f"a test must not start {name}: stand subprocess.Popen in for it")
            super().__init__(args, *a, **kw)
            children[self.pid] = self
    subprocess.Popen = Popen


if not os.environ.get(MARK) or not os.environ.get("FWC_STATE", "").startswith(os.environ[MARK]):
    ROOT = _make()
    atexit.register(shutil.rmtree, ROOT, ignore_errors=True)
else:                                              # a child of a test: the folder of the test that started it
    ROOT = Path(os.environ[MARK])
if str(HELPER) not in sys.path:
    sys.path.append(str(HELPER))
from fwchelper import settings  # noqa: E402

ELSEWHERE = elsewhere(ROOT)
assert settings.STATE == ROOT / "state", f"the state folder is {settings.STATE}, not the test's own {ROOT / 'state'}"
settings.saved = lambda name: settings.env(name)
_forbid_writes()
