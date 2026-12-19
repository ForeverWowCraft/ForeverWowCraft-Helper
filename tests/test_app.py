"""The app's first run and its menu, with Windows (fwchelper/win.py) stood in for, against the
test pipe of test_register.py and a game folder made for the occasion."""
import contextlib
import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import app as appmod, cli, scan, settings, tray  # noqa: E402
from test_register import _fresh_pc, _service  # noqa: E402


class FakeTray:
    def __init__(self):
        self.balloons, self.tips, self.quit_asked = [], [], False

    def call(self, fn):
        fn()

    def balloon(self, title, text):
        self.balloons.append((title, text))

    def tooltip(self, text):
        self.tips.append(text)

    def quit(self):
        self.quit_asked = True


class FakeWin:
    """fwchelper/win.py as the app sees it, with a registry of its own."""

    CLICK, WHERE_ICON, UPDATE_HOW = "Right-click the icon", "by the clock", "the installer starts it again"

    def startup_on(self):
        return tray.startup_on(self.run_value(tray.RUN_VALUE), self.approved(tray.RUN_VALUE))

    def set_startup(self, on):
        cli.autostart(on, registry=self)

    def __init__(self, folder=None):
        self.run, self.records, self.opened, self.settings, self.folder, self.game_runs = {}, {}, [], {}, folder, False

    def run_value(self, name):
        return self.run.get(name)

    def set_run_value(self, name, command):
        if command is None:
            self.run.pop(name, None)
        else:
            self.run[name] = command

    def approved(self, name):
        return self.records.get(name)

    def approve(self, name):
        self.records[name] = bytes([2]) + bytes(11)

    def browse_folder(self, title):
        return self.folder

    def set_user_setting(self, name, value):
        self.settings[name] = value
        os.environ[name] = value

    def open_path(self, what):
        self.opened.append(str(what))

    def game_running(self):
        return self.game_runs


def _game():
    """A World of Warcraft folder with the client folder, its AddOns and WTF."""
    base = Path(tempfile.mkdtemp()) / "World of Warcraft"
    (base / "_forever_" / "Interface" / "AddOns").mkdir(parents=True)
    (base / "_forever_" / "WTF" / "Account" / "ACCOUNT" / "SavedVariables").mkdir(parents=True)
    return base


def _app(win):
    settings.OLD_STATE = Path(tempfile.mkdtemp()) / "state"        # no older install's state to carry over (this checkout's stays out)
    log = tray.Log(settings.STATE / "helper.log")
    app = appmod.App(win, log)
    app.tray = FakeTray()
    return app


def _log():
    path = settings.STATE / "helper.log"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_the_first_run_finds_the_game_installs_the_addon_and_registers():
    srv, url = _service()
    back = _fresh_pc()
    game = _game()
    os.environ["FWC_PIPE_URL"], os.environ["FWC_WOW_DIR"], os.environ["FWC_SITE_URL"] = url, str(game), url
    kept = cli.startup_dir
    cli.startup_dir = lambda: Path(tempfile.mkdtemp())
    try:
        app = _app(FakeWin())
        with contextlib.redirect_stdout(app.log):                                      # as run() has it: print() goes to the log
            p = app.first_run()
        addons = game / "_forever_" / "Interface" / "AddOns"
        assert (addons / "ForeverWowCraftScanner" / "ForeverWowCraftScanner.toc").exists()
        assert (addons / "ForeverWowCraftPlans" / "Fresh.lua").exists()             # put there with the addon (no fetch at start since 1.8.4)
        assert app.status.game == game and app.status.name == "h-1" and p.name == "h-1"
        assert (settings.STATE / "identity.json").exists()                            # registered, and the token kept
        text = _log()
        assert "started; the state is in" in text and "Installed ForeverWowCraft Scanner" in text
        assert "routes not fetched:" in text                                           # the test pipe serves no site
        assert "This helper sends as h-1." in text                                    # from registering; "(public)" by GET /v1/me until 1.8.4
        titles = [t for t, _ in app.tray.balloons]
        assert titles == ["Trouble"], titles                                          # the routes; nothing else needs the player
        assert app.tray.tips[-1].startswith("ForeverWowCraft Helper") and "as h-1" in app.tray.tips[-1]
    finally:
        cli.startup_dir = kept
        back()
        srv.shutdown()


def test_without_the_game_the_app_waits_for_the_folder_from_the_menu():
    srv, url = _service()
    back = _fresh_pc()
    game = _game()
    os.environ["FWC_PIPE_URL"], os.environ["FWC_SITE_URL"] = url, url
    os.environ["FWC_WOW_DIR"] = str(game.parent / "nowhere")
    kept = cli.startup_dir
    cli.startup_dir = lambda: Path(tempfile.mkdtemp())
    try:
        win = FakeWin(folder=game)
        app = _app(win)
        done = []
        with contextlib.redirect_stdout(app.log):
            worker = threading.Thread(target=lambda: done.append(app.first_run()), daemon=True)
            worker.start()
            for _ in range(100):
                if "Game not found" in _log():
                    break
                time.sleep(0.05)
            assert "Game not found" in _log() and app.status.game is None and not done
            assert app.tray.balloons[-1][0] == tray.TROUBLE and "choose the game folder" in app.tray.tips[-1]
            app.chosen(tray.FOLDER)                                                   # the user picks the folder
            worker.join(30)
        assert done and app.status.game == game and win.settings == {"FWC_WOW_DIR": str(game)}
        assert (game / "_forever_" / "Interface" / "AddOns" / "ForeverWowCraftScanner").is_dir()
    finally:
        cli.startup_dir = kept
        back()
        srv.shutdown()


def test_a_game_never_started_gets_its_addons_folder_and_the_addon_comes_back_when_it_goes():
    # the installer runs before the game's first start: there is no Interface\AddOns yet, and
    # before 1.5.2 the install failed, quietly, once, and nothing tried again
    srv, url = _service()
    back = _fresh_pc()
    game = Path(tempfile.mkdtemp()) / "World of Warcraft"
    (game / "_forever_").mkdir(parents=True)
    os.environ["FWC_PIPE_URL"], os.environ["FWC_WOW_DIR"], os.environ["FWC_SITE_URL"] = url, str(game), url
    kept = cli.startup_dir
    cli.startup_dir = lambda: Path(tempfile.mkdtemp())
    try:
        app = _app(FakeWin())
        with contextlib.redirect_stdout(app.log):
            app.first_run()
        addons = game / "_forever_" / "Interface" / "AddOns"
        assert (addons / "ForeverWowCraftScanner" / "ForeverWowCraftScanner.toc").exists()
        assert "Made the AddOns folder" in _log() and "addon not installed" not in _log()
        assert app.status.problem is None or "routes" in app.status.problem                   # the test pipe serves no site
        # the addon goes missing (the game reinstalled, the folder emptied): the next look puts it back
        import shutil
        shutil.rmtree(addons / "ForeverWowCraftScanner")
        app.looked_addon = 0.0
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert (addons / "ForeverWowCraftScanner" / "ForeverWowCraftScanner.toc").exists()
        assert "putting it back" in _log() and _log().count("Installed ForeverWowCraft Scanner") == 2
        assert [t for t, _ in app.tray.balloons] == ["Trouble"]                        # the routes, once; the install is no balloon
        # and not every round: within ADDON_AGAIN nothing is looked at
        shutil.rmtree(addons / "ForeverWowCraftScanner")
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert not (addons / "ForeverWowCraftScanner").exists()
    finally:
        cli.startup_dir = kept
        back()
        srv.shutdown()


def test_lines_move_the_status_and_trouble_is_a_balloon_once():
    back = _fresh_pc()
    try:
        app = _app(FakeWin())
        app.status.game = Path("C:/x")
        app.line("sent Stonespine (Horde): 2324 items, scanned 1 min ago, 34 kB, as h-1")
        assert app.status.last_sent and app.status.problem is None and app.tray.balloons == []      # the tooltip says it
        assert "last sent" in app.tray.tips[-1]
        app.line("not sent: the pipe is down")
        app.line("not sent: the pipe is down")
        assert app.status.problem == "not sent: the pipe is down"
        assert [t for t, _ in app.tray.balloons] == ["Trouble"]                       # the same trouble twice: one balloon
        app.line("not sent: something else")
        assert [t for t, _ in app.tray.balloons] == ["Trouble", "Trouble"]
        app.line("sent Stonespine (Horde): again")
        assert app.status.problem is None                                              # something went right
        assert "last sent" in app.tray.tips[-1]
        app.line("lists not fetched: 503")
        assert app.status.problem == "lists not fetched: 503" and app.tray.balloons[-1][0] == "Trouble"
        app.line("routes for the addon's /fwc window: Stonespine (Horde) (3 routes)")
        assert app.status.problem is None                                              # any good news clears it
    finally:
        back()


def test_the_menu_does_what_it_says():
    back = _fresh_pc()
    kept = cli.startup_dir
    cli.startup_dir = lambda: Path(tempfile.mkdtemp())
    try:
        win = FakeWin()
        app = _app(win)
        assert not app.startup_on()
        with contextlib.redirect_stdout(app.log):
            app.chosen(tray.STARTUP)
        assert app.startup_on() and win.run[tray.RUN_VALUE].endswith('" app') and "starts at login" in _log()
        with contextlib.redirect_stdout(app.log):
            app.chosen(tray.STARTUP)
        assert not app.startup_on() and tray.RUN_VALUE not in win.run
        app.chosen(tray.SEND)
        app.chosen(tray.ROUTES)
        app.chosen(tray.CHECK)
        assert app.asks == {"send": True, "plans": True, "check": True} and app.wake.is_set()
        # the check asked for: GitHub asked at once; the newest already, a newer one installed quietly, or not reachable
        from fwchelper import update
        kept_latest, kept_update_now = update.latest, app.update_now
        installed = []
        app.update_now = lambda quiet=False: installed.append(quiet)
        try:
            update.latest = lambda *a, **k: appmod.__version__
            with contextlib.redirect_stdout(app.log):
                app.check_now()
            assert f"update check: this is the newest, ForeverWowCraft Helper {appmod.__version__}" in _log() and installed == []
            update.latest = lambda *a, **k: "99.0.0"
            with contextlib.redirect_stdout(app.log):
                app.check_now()
            assert installed == [True] and app.status.update == "99.0.0" and "99.0.0 is out" in _log()
            update.latest = lambda *a, **k: None
            update.last_error = None                # a stand-in that gives no reason (the real one always does): still an answer
            kept_pause, settings.UPDATE_CHECK_PAUSE = settings.UPDATE_CHECK_PAUSE, 0
            try:
                with contextlib.redirect_stdout(app.log):
                    app.check_now()
            finally:
                settings.UPDATE_CHECK_PAUSE = kept_pause
            assert "update check: GitHub could not be reached, so whether a newer helper is out cannot be told" in _log() and installed == [True]
        finally:
            update.latest, app.update_now = kept_latest, kept_update_now
        app.asks.pop("check")
        app.status.update = None                    # the pretend 99.0.0 is not at the top of the menu below
        app.chosen(tray.LOG)
        app.chosen(tray.HELP)
        assert win.opened == [str(app.log.path), tray.HELP_URL]
        app.chosen(tray.QUIT)
        assert app.stop.is_set() and app.tray.quit_asked
        rows = app.items()
        assert rows[0][0] == tray.SEND and rows[0][2] is False and {r[0] for r in rows if r} >= {tray.SEND, tray.QUIT}
        assert "Game not found" in app.tray.tips[-1] if app.tray.tips else True
    finally:
        cli.startup_dir = kept
        back()


def test_the_watch_stops_when_told_and_does_what_the_menu_asked():
    srv, url = _service()
    back = _fresh_pc()
    game = _game()
    os.environ["FWC_PIPE_URL"], os.environ["FWC_WOW_DIR"], os.environ["FWC_SITE_URL"] = url, str(game), url
    try:
        from fwchelper import pipe as pipemod
        p = pipemod.Pipe()
        stop, wake, asks = threading.Event(), threading.Event(), {"send": True}
        out = tray.Log(settings.STATE / "watch.log")
        kept_out = sys.stdout
        sys.stdout = out
        try:
            t = threading.Thread(target=lambda: cli.watch(p, None, None, None, interval=0.1, stop=stop, wake=wake, asks=asks), daemon=True)
            t.start()
            time.sleep(1)
            stop.set()
            wake.set()
            t.join(10)
        finally:
            sys.stdout = kept_out
        assert not t.is_alive()
        text = (settings.STATE / "watch.log").read_text(encoding="utf-8")
        assert "nothing to send: no scan file yet" in text and asks == {}
    finally:
        back()
        srv.shutdown()


def test_a_watch_waits_longer_each_time_the_pipe_fails_and_starts_over_when_asked():
    # 5 Nov 2026: the pipe's day of database reads ran out and every helper with a scan asked
    # again every 36 seconds until midnight. A watch waits 30 s after the first failure, then
    # twice as long each time, up to 15 min; a send asked for by hand, or one that goes through, starts over
    assert [cli.retry_wait(n) for n in (1, 2, 3, 4, 5, 6, 7, 20)] == [30, 60, 120, 240, 480, 900, 900, 900]
    assert cli.wait_text(30) == "30 s" and cli.wait_text(120) == "2 min" and cli.wait_text(900) == "15 min"
    from fwchelper import pipe as pipemod
    back = _fresh_pc()
    # a pipe and a site nobody listens on: the watch's freshness and routes fetches must fail here, not
    # register this test's helper with the real pipe (which every run of the suite did, 6 Nov 2026)
    os.environ["FWC_PIPE_URL"], os.environ["FWC_SITE_URL"] = "http://127.0.0.1:9", "http://127.0.0.1:9"
    kept = cli.send_once, cli._pause
    waits, calls = [], []
    stop, wake, asks = threading.Event(), threading.Event(), {}

    def failing(p, path, realm, faction, again=False, fresh=None):
        calls.append(again)
        if len(calls) == 5:
            stop.set()                               # the fifth goes through, and the watch is told to stop
            return True
        raise pipemod.PipeError("POST /v1/scans: 500 the service failed")

    def pause(seconds, stop_=None, wake_=None):
        if seconds > 2:
            waits.append(seconds)
        if len(calls) == 3 and "send" not in asks:
            asks["send"] = True                      # asked for by hand after three failures
    cli.send_once, cli._pause = failing, pause
    try:
        scan_file = settings.STATE / "ForeverWowCraftScanner.lua"
        settings.STATE.mkdir(parents=True, exist_ok=True)
        scan_file.write_text("FWCS_DB = {}", encoding="utf-8")
        out = tray.Log(settings.STATE / "watch.log")
        kept_out = sys.stdout
        sys.stdout = out
        try:
            cli.watch(pipemod.Pipe(), scan_file, None, None, interval=0.01, stop=stop, wake=wake, asks=asks)
        finally:
            sys.stdout = kept_out
        # three failures: 30 s, 1 min, 2 min; asked by hand, 30 s again; the fifth went through
        assert waits == [30, 60, 120, 30] and calls[3] is True and len(calls) == 5
        text = (settings.STATE / "watch.log").read_text(encoding="utf-8")
        assert "not sent: POST /v1/scans: 500 the service failed" in text and "trying again in 2 min" in text
    finally:
        cli.send_once, cli._pause = kept
        back()


def test_the_app_says_once_when_a_newer_helper_is_out_and_installs_it_when_asked():
    from fwchelper import update
    back = _fresh_pc()
    kept = update.latest, update.download, update.digest
    got = []

    def download(version, url=None, into=None, timeout=None):
        path = Path(tempfile.mkdtemp()) / f"ForeverWowCraft-Helper-{version}.msi"
        path.write_bytes(update.MSI_MAGIC)
        got.append(version)
        return path
    update.latest, update.download, update.digest = (lambda url=None, timeout=None: "9.9.9"), download, (lambda *a, **k: None)
    os.environ["FWC_UPDATE_QUIET"] = "0"                                                  # the switch off: the update waits in the menu
    try:
        app = _app(FakeWin())
        app.status.game = Path("C:/x")
        app.looked_addon = time.time()                                                  # not the addon's turn
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert app.status.update == "9.9.9" and [t for t, _ in app.tray.balloons] == ["Update available"]
        assert "(9.9.9 is out)" in app.tray.tips[-1] and app.items()[0][1] == "Update to 9.9.9..."
        assert "update available: ForeverWowCraft Helper 9.9.9 is out" in _log()
        with contextlib.redirect_stdout(app.log):
            app.tick()                                                                  # not a day later: nothing more said
        assert len(app.tray.balloons) == 1 and got == []
        app.chosen(tray.UPDATE)
        assert app.asks == {"update": True} and app.wake.is_set()
        with contextlib.redirect_stdout(app.log):
            app.tick()
        # no SHA-256 could be read for it: the download is not opened, the release's page is, and the helper goes on
        assert got == ["9.9.9"] and app.win.opened[-1] == "https://github.com/ForeverWowCraft/ForeverWowCraft-Helper/releases/tag/v9.9.9"
        assert not any(str(o).endswith(".msi") for o in app.win.opened) and not app.stop.is_set() and not app.tray.quit_asked
        assert "update not opened: the installer of 9.9.9 could not be checked" in _log() and app.status.problem is None
        # with the SHA-256 GitHub publishes, and the download matching it, the installer opens
        good = __import__("hashlib").sha256(update.MSI_MAGIC).hexdigest()
        update.digest = lambda *a, **k: good
        app.chosen(tray.UPDATE)
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert got == ["9.9.9", "9.9.9"] and app.win.opened[-1].endswith("ForeverWowCraft-Helper-9.9.9.msi")
        assert app.stop.is_set() and app.tray.quit_asked and "installing ForeverWowCraft Helper 9.9.9" in _log()
        # the download failing is trouble, said as the rest is, and the helper goes on
        update.download = lambda *a, **k: (_ for _ in ()).throw(update.UpdateError("no connection"))
        app2 = _app(FakeWin())
        app2.status.update = "9.9.9"
        app2.asks["update"] = True
        app2.looked_addon = app2.looked_update = time.time()
        with contextlib.redirect_stdout(app2.log):
            app2.tick()
        assert app2.status.problem == "update not downloaded: no connection" and not app2.stop.is_set()
    finally:
        update.latest, update.download, update.digest = kept
        del os.environ["FWC_UPDATE_QUIET"]
        back()


def test_a_newer_helper_installs_by_itself_when_the_download_is_the_one_github_publishes():
    from fwchelper import update
    back = _fresh_pc()
    kept = update.latest, update.download, update.digest
    files = []

    def download(version, url=None, into=None, timeout=None):
        path = Path(tempfile.mkdtemp()) / f"ForeverWowCraft-Helper-{version}.msi"
        path.write_bytes(update.MSI_MAGIC + b"new")
        files.append(path)
        return path
    good = __import__("hashlib").sha256(update.MSI_MAGIC + b"new").hexdigest()
    __version__ = appmod.__version__
    update.latest, update.download, update.digest = (lambda url=None, timeout=None: "9.9.9"), download, (lambda *a, **k: good)

    class QuietWin(FakeWin):
        def __init__(self):
            super().__init__()
            self.quiet = []

        def quiet_update(self, installer, log):
            self.quiet.append((str(installer), str(log)))
            return True
    try:
        # the switch is on by default: the newer helper is downloaded, checked, installed with nothing shown; one line, no balloon
        app = _app(QuietWin())
        app.status.game = Path("C:/x")
        app.looked_addon = time.time()
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert app.win.quiet and app.win.quiet[0][0] == str(files[0]) and app.win.quiet[0][1].endswith("install.log")
        assert app.stop.is_set() and app.tray.quit_asked and app.tray.balloons == [] and app.win.opened == []
        assert "it installs by itself" in _log() and "updating to ForeverWowCraft Helper 9.9.9 by itself" in _log()
        mark = json.loads((settings.STATE / "updates" / "updated.json").read_text(encoding="utf-8"))
        assert mark["to"] == "9.9.9" and mark["from"] == __version__
        # the new helper starts: it says so once, as a balloon
        app2 = _app(QuietWin())
        kept_version = appmod.__version__
        appmod.__version__ = "9.9.9"
        try:
            with contextlib.redirect_stdout(app2.log):
                app2.after_update()
        finally:
            appmod.__version__ = kept_version
        assert app2.tray.balloons == [("Updated", "Updated to ForeverWowCraft Helper 9.9.9 by itself (from " + __version__ + ")")]
        assert not (settings.STATE / "updates" / "updated.json").exists()
        # a newer helper installed by hand over an update begun by itself that never finished: updated, not trouble;
        # and downloads of this version or older are cleared, a newer one kept
        updates = settings.STATE / "updates"
        updates.mkdir(parents=True, exist_ok=True)
        (updates / "updated.json").write_text(json.dumps({"from": "1.0.0", "to": "1.0.1"}), encoding="utf-8")
        (updates / "failed.json").write_text("{}", encoding="utf-8")
        (updates / "ForeverWowCraft-Helper-1.0.1.msi").write_bytes(b"old")
        (updates / f"ForeverWowCraft-Helper-{__version__}.msi").write_bytes(b"this")
        (updates / "ForeverWowCraft-Helper-99.0.0.msi").write_bytes(b"newer")
        app6 = _app(QuietWin())
        with contextlib.redirect_stdout(app6.log):
            app6.after_update()
        assert app6.tray.balloons == [("Updated", f"Updated to ForeverWowCraft Helper {__version__} (the 1.0.1 begun by itself is behind it)")]
        assert app6.status.problem is None and not (updates / "failed.json").exists() and app6.failed() is None
        assert not (updates / "ForeverWowCraft-Helper-1.0.1.msi").exists() and not (updates / f"ForeverWowCraft-Helper-{__version__}.msi").exists()
        assert (updates / "ForeverWowCraft-Helper-99.0.0.msi").exists()
        (updates / "ForeverWowCraft-Helper-99.0.0.msi").unlink()
        # the install failed (the old helper is back): trouble, and that version is not tried by itself again
        (settings.STATE / "updates" / "updated.json").write_text(json.dumps({"from": __version__, "to": "9.9.9"}), encoding="utf-8")
        app3 = _app(QuietWin())
        app3.status.game = Path("C:/x")
        app3.looked_addon = time.time()
        with contextlib.redirect_stdout(app3.log):
            app3.after_update()
            app3.tick()
        assert app3.status.problem.startswith("update not installed: the helper is still") and app3.failed() == "9.9.9"
        assert app3.win.quiet == [] and not app3.stop.is_set() and app3.items()[0][1] == "Update to 9.9.9..."       # the menu's Update stays
        assert [t for t, _ in app3.tray.balloons] == ["Trouble", "Update available"]
        # a download that is not what GitHub publishes is deleted, not installed
        update.digest = lambda *a, **k: "0" * 64
        app4 = _app(QuietWin())
        app4.status.game = Path("C:/x")
        app4.status.update = "9.9.9"
        app4.asks["update"] = True
        app4.looked_addon = app4.looked_update = time.time()
        with contextlib.redirect_stdout(app4.log):
            app4.tick()
        assert app4.status.problem.startswith("update not installed: the installer downloaded is not the one GitHub publishes")
        assert not files[-1].exists() and app4.win.quiet == [] and app4.win.opened == [] and not app4.stop.is_set()
        # the menu's switch: off, the update waits in the menu (a platform without a quiet install waits too)
        app5 = _app(QuietWin())
        app5.status.game = Path("C:/x")
        app5.chosen(tray.AUTO)
        assert settings.quiet_update() is False and app5.items()[-5] == (tray.AUTO, "Update by itself", True, False)
        update.digest = lambda *a, **k: good
        app5.looked_addon = time.time()
        with contextlib.redirect_stdout(app5.log):
            app5.tick()
        assert app5.win.quiet == [] and not app5.stop.is_set() and [t for t, _ in app5.tray.balloons] == ["Update available"]
        app5.chosen(tray.AUTO)
        assert settings.quiet_update() is True and app5.wake.is_set()
    finally:
        update.latest, update.download, update.digest = kept
        os.environ.pop("FWC_UPDATE_QUIET", None)
        back()


def test_a_chore_that_fails_is_said_and_the_watch_goes_on():
    """The quiet install raised NameError on 1.6.8 (win.quiet_update, settings not imported):
    the watch thread ended, the icon stayed, and the menu's Update then did nothing (6 Nov
    2026). Any failure of a tick's chore is a log line now, and the tick's other chores run."""
    from fwchelper import update
    kept = update.latest, update.download
    back = _fresh_pc()                       # a state folder of the test's own: the first run of this test wrote into the PC's helper.log (7 Nov 2026)

    class BrokenWin(FakeWin):
        def quiet_update(self, installer, log):
            raise NameError("name 'settings' is not defined")
    try:
        # the quiet install blows up: said, the helper runs on, and that version is not tried by itself again
        update.latest = lambda url=None, timeout=None: "9.9.9"
        update.download = lambda version, url=None, into=None, timeout=None: (_ for _ in ()).throw(RuntimeError("the disk is full"))
        app = _app(BrokenWin())
        app.status.game = Path("C:/x")
        app.status.update = "9.9.9"
        app.looked_addon = app.looked_update = time.time()
        with contextlib.redirect_stdout(app.log):
            app.tick()
            app.tick()
        assert "the update by itself failed: the disk is full" in _log() and "RuntimeError" in _log()
        assert not app.stop.is_set() and not app.tray.quit_asked and app.tried == {"9.9.9"}
        # the menu's Update and Check fail the same way: said, consumed, and the tick finishes its round
        app.asks["update"] = app.asks["check"] = True
        update.latest = lambda url=None, timeout=None: (_ for _ in ()).throw(RuntimeError("no network stack"))
        with contextlib.redirect_stdout(app.log):
            app.tick()
        assert "the update failed: the disk is full" in _log() and "the update check failed: no network stack" in _log()
        assert app.asks == {} and not app.stop.is_set()
    finally:
        update.latest, update.download = kept
        back()


def _answers(*answers):
    """update.latest stood in: each call takes the next of `answers`, a version or a (plain reason, technical detail)
    that it could not tell for; `asked` counts the calls. Returns (asked, what puts the real one back)."""
    from fwchelper import update
    kept, left, asked = (update.latest, update.last_error), list(answers), []

    def latest(url=None, timeout=None):
        asked.append(time.time())
        answer = left.pop(0)
        update.last_error = None if isinstance(answer, str) else answer
        return answer if isinstance(answer, str) else None

    def back():
        update.latest, update.last_error = kept
    update.latest = latest
    return asked, back


def test_a_look_for_an_update_that_fails_is_made_again_sooner_and_says_why_in_the_log():
    """Until 1.8.10 a look that could not reach GitHub said nothing and was not made again for a day: a helper started
    at login before the network was up learnt of a newer one a day late, and a player's report had nothing to go on."""
    back = _fresh_pc()
    dns = ("the name github.com could not be found (DNS)", "URLError/gaierror, errno 11001")
    app = _app(FakeWin())
    asked, restore = _answers(*[dns] * 9, appmod.__version__, dns, "99.0.0")
    os.environ["FWC_UPDATE_QUIET"] = "0"                               # the newer one at the end waits in the menu
    try:
        assert (settings.UPDATE_EVERY, settings.UPDATE_RETRY) == (86400, 720) and app.update_wait() == 86400
        waits = []
        with contextlib.redirect_stdout(app.log):
            for n in range(1, 10):                                     # nine looks in a row that cannot tell
                app.looked_addon = time.time()                         # not the addon's turn
                app.tick()                                             # the first at once; each of the others when its wait is over
                assert len(asked) == n and app.update_failures == n
                app.tick()                                             # not yet again: the wait has only begun
                assert len(asked) == n
                waits.append(app.update_wait())
                app.looked_update = time.time() - waits[-1] + 60       # a minute short of it: not yet
                app.tick()
                assert len(asked) == n
                app.looked_update = time.time() - waits[-1]            # the wait is over
        # 12 minutes, then twice that each time, and never longer than the day between two looks that tell
        assert waits == [720, 1440, 2880, 5760, 11520, 23040, 46080, 86400, 86400]
        log = _log()
        assert log.count("the look for an update failed: ") == 9                      # a line a look, which is a line a wait: no flood
        assert "the look for an update failed: the name github.com could not be found (DNS) [URLError/gaierror, errno 11001]; looking again in 12 minutes" in log
        assert "looking again in 24 minutes" in log and "looking again in 1.6 hours" in log and log.count("looking again in 24 hours") == 2
        assert app.tray.balloons == [] and app.status.problem is None                 # nothing shown: the player did not ask
        with contextlib.redirect_stdout(app.log):
            app.tick()                                                 # the tenth tells (this is the newest): a day again
            assert len(asked) == 10 and app.update_failures == 0 and app.update_wait() == 86400 and app.status.update is None
            app.looked_update = time.time() - 86400
            app.tick()                                                 # a day later it fails: 12 minutes again, not where it left off
            assert len(asked) == 11 and app.update_wait() == 720
            app.looked_update = time.time() - 720
            app.tick()                                                 # and then a newer one is out
        assert len(asked) == 12 and app.status.update == "99.0.0" and app.update_wait() == 86400
        assert [t for t, _ in app.tray.balloons] == ["Update available"] and _log().count("the look for an update failed: ") == 10
    finally:
        del os.environ["FWC_UPDATE_QUIET"]
        restore()
        back()


def test_the_check_from_the_menu_asks_twice_and_then_says_why():
    from fwchelper import update
    back = _fresh_pc()
    kept_pause, kept_update_now = settings.UPDATE_CHECK_PAUSE, appmod.App.update_now
    assert kept_pause == 5
    settings.UPDATE_CHECK_PAUSE = 0.2
    timeout = ("GitHub gave no answer in 60 s (timeout)", "URLError/TimeoutError")
    cert = ("the secure connection was refused (certificate): unable to get local issuer certificate",
            "URLError/SSLCertVerificationError, errno 1, verify_code 20, CERTIFICATE_VERIFY_FAILED")
    try:
        # twice no answer: the balloon says why and what to do, and the log the kind of error
        app = _app(FakeWin())
        app.looked_update = 1234.5
        asked, restore = _answers(timeout, cert)
        try:
            with contextlib.redirect_stdout(app.log):
                app.check_now()
        finally:
            restore()
        assert len(asked) == 2 and 0.15 <= asked[1] - asked[0] < 5                 # the second a moment after the first
        said = ("the secure connection was refused (certificate): unable to get local issuer certificate, so whether a newer helper is out "
                "cannot be told. Try again later; if it keeps happening, install the newest from foreverwowcraft.com/helper")
        assert app.tray.balloons == [("Update check", said)]
        assert "update check: " + said in _log()
        assert ("the update check could not tell, asked twice: the secure connection was refused (certificate): unable to get local issuer "
                "certificate [URLError/SSLCertVerificationError, errno 1, verify_code 20, CERTIFICATE_VERIFY_FAILED]") in _log()
        assert "no answer in 60 s" not in _log()                                    # the reason said is the last one's
        # the helper looks again by itself 12 minutes from now, as after a look of its own that failed
        assert app.status.problem is None and app.update_failures == 1 and app.update_wait() == 720 and time.time() - app.looked_update < 60
        # asked again and again from the menu while its own looks fail: their waits stay where they were
        app.update_failures, app.looked_update = 3, 1234.5
        asked, restore = _answers(timeout, timeout)
        try:
            with contextlib.redirect_stdout(app.log):
                app.check_now()
        finally:
            restore()
        assert len(asked) == 2 and app.update_failures == 3 and app.looked_update == 1234.5 and len(app.tray.balloons) == 2
        # the first fails and the second tells: nothing of the failure is said, and a day runs from now
        installed = []
        appmod.App.update_now = lambda self, quiet=False: installed.append(quiet)
        for answer, text in ((appmod.__version__, "this is the newest"), ("99.0.0", "99.0.0 is out")):
            app = _app(FakeWin())
            app.update_failures, app.looked_update = 3, 1234.5
            asked, restore = _answers(timeout, answer)
            try:
                with contextlib.redirect_stdout(app.log):
                    app.check_now()
            finally:
                restore()
            assert len(asked) == 2 and len(app.tray.balloons) == 1 and text in app.tray.balloons[0][1] and "cannot be told" not in app.tray.balloons[0][1]
            assert app.update_failures == 0 and time.time() - app.looked_update < 60
        assert installed == [True]
        # the first tells: asked once, as before
        app = _app(FakeWin())
        asked, restore = _answers(appmod.__version__)
        try:
            with contextlib.redirect_stdout(app.log):
                app.check_now()
        finally:
            restore()
        assert len(asked) == 1 and app.tray.balloons == [("Update check", f"this is the newest, ForeverWowCraft Helper {appmod.__version__}")]
        # Quit while it waits to ask again: it does not ask, and says nothing
        app = _app(FakeWin())
        asked, restore = _answers(timeout)
        app.stop.set()
        try:
            with contextlib.redirect_stdout(app.log):
                app.check_now()
        finally:
            restore()
        assert len(asked) == 1 and app.tray.balloons == []
        # every reason a look can give fits a balloon whole, what to do about it included
        settings.UPDATE_CHECK_PAUSE = 0
        import socket
        import ssl
        long_cert = ssl.SSLCertVerificationError(1, "x")
        long_cert.verify_message = "Hostname mismatch, certificate is not valid for 'github.com'. " + "x" * 200
        for e in (long_cert, TimeoutError(), OSError(5, "x"), ValueError("x"), ConnectionResetError(), ConnectionRefusedError(), socket.gaierror(1, "x")):
            asked, restore = _answers(*[update.why(e, settings.UPDATE_CHECK_URL, 60)] * 2)
            app = _app(FakeWin())
            try:
                with contextlib.redirect_stdout(app.log):
                    app.check_now()
            finally:
                restore()
            (title, text), = app.tray.balloons
            assert len(text) <= 255 and text.endswith("install the newest from foreverwowcraft.com/helper"), (len(text), text)   # 255: what Windows shows of a balloon
    finally:
        settings.UPDATE_CHECK_PAUSE, appmod.App.update_now = kept_pause, kept_update_now
        back()


def test_the_game_folder_is_found_from_the_folder_the_player_picks():
    """Players picked _forever_ itself, or a folder in it, and the helper saw no scans: every shape maps to the game's
    folder (the one that holds _forever_); a folder with no Forever game in it is told so."""
    game = _game()
    client = game / "_forever_"
    shapes = [game, client, client / "WTF", client / "WTF" / "Account", client / "Interface", client / "Interface" / "AddOns",
              game.parent]
    kept = os.environ.pop("FWC_WOW_FLAVOR", None)
    try:
        for shape in shapes:
            assert scan.game_root(shape) == game, shape
        elsewhere = Path(tempfile.mkdtemp()) / "Games"
        elsewhere.mkdir()
        assert scan.game_root(elsewhere) is None and scan.game_root(elsewhere / "missing") is None
        # through the menu, which Windows and the Mac both use: the stored folder is the game's
        for picked, stored in [(client, game), (client / "Interface" / "AddOns", game), (game, game), (elsewhere, elsewhere)]:
            win = FakeWin(folder=picked)
            app = _app(win)
            with contextlib.redirect_stdout(app.log):
                app.chosen(tray.FOLDER)
            assert win.settings == {"FWC_WOW_DIR": str(stored)}, (picked, win.settings)
            if stored == elsewhere:
                assert "No Forever game found in" in _log() and "no _forever_ folder" in _log()
    finally:
        if kept is not None:
            os.environ["FWC_WOW_FLAVOR"] = kept


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
