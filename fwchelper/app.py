"""The helper as an application: an icon in the notification area (Windows) or the menu bar
(the Mac), and behind it everything setup.cmd and send.cmd did, with no window to read and
nothing to answer.

    python fwch.py app            or the installed "ForeverWowCraft Helper" (python\\ForeverWowCraft Helper.exe fwch.py app;
                                  on the Mac, ForeverWowCraft Helper.app)

At start it finds the game (and asks for the folder, through the icon's menu, when it cannot),
installs the addon, fetches the lists (once a day at most) and the routes, and then sends
every scan the addon saves, as `send --watch` does. What it prints goes to the log in the state folder
(settings.STATE). The icon's tooltip says how things stand; a balloon comes only for what
needs the player (tray.balloon), each once a day at most. One instance runs at a time.

fwchelper/tray.py is what the icon says (tested on any OS); fwchelper/win.py is Windows and
fwchelper/mac.py the Mac, the same hands: `win` below is whichever runs."""
from __future__ import annotations
import json
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, cli, pipe as pipemod, plans as plansmod, scan, settings, tray, update

MUTEX = r"Local\ForeverWowCraftHelper"
ICON = Path(__file__).with_name("helper.ico")
TROUBLE_AGAIN = 86400         # seconds before the same trouble is a balloon again (the tooltip shows it meanwhile)
GAME_AGAIN = 60               # seconds between two looks for the game while it is not found
ADDON_AGAIN = 600             # seconds between two looks at whether the addon is still in the game


class App:
    """The app: the icon on one thread (win.Tray.run), the work on another (work)."""

    def __init__(self, win, log: tray.Log):
        self.win, self.log = win, log
        log.hook = self.line
        self.status = tray.Status()
        self.stop, self.wake, self.folder_chosen = threading.Event(), threading.Event(), threading.Event()
        self.asks: dict = {}                         # what the menu asked for: "send", "plans"
        self.tried: set = set()                      # the versions tried by themselves this run (once each)
        self.told: dict[str, float] = {}             # trouble balloons: when each text was last shown
        self.tray = None

    # ---- what the icon shows ----------------------------------------------------------------
    def line(self, line: str) -> None:
        """Every line printed, as the log sees it: the status follows, and some are balloons."""
        if line.startswith(tray.GOOD_STARTS):
            self.status.problem = None                   # something went right: the status says so, not the last trouble
        if line.startswith("sent "):
            self.status.last_sent = int(time.time())
        elif line.startswith("This helper sends as "):
            self.status.name = line.split("as ", 1)[1].split(" ", 1)[0].rstrip(".")      # "h-abc (public)." until 1.8.4, "h-abc." since
        said = tray.balloon(line)
        if said:
            title, text = said
            if title == tray.TROUBLE:
                self.status.problem = text
                if self.told.get(text, 0) > time.time() - TROUBLE_AGAIN:
                    said = None
                self.told[text] = time.time()
            elif title == tray.UPDATE_OUT:                   # once a version: the tooltip and the menu say it meanwhile
                if text in self.told:
                    said = None
                self.told[text] = time.time()
            if said and self.tray:
                self.tray.call(lambda: self.tray.balloon(title, text))
        self.refresh()

    def refresh(self) -> None:
        """Bring the status up to date (the houses whose routes the addon has) and put its text in the icon's tooltip."""
        self.status.houses = sorted(plansmod.stamps())
        if self.tray:
            text = tray.tooltip(self.status)
            self.tray.call(lambda: self.tray.tooltip(text))

    def items(self) -> list:
        """The icon's menu rows as things stand now (win.Tray asks for them each time it opens the menu)."""
        return tray.menu(self.status, self.startup_on(), settings.quiet_update())

    def startup_on(self) -> bool:
        """Whether the helper starts at login."""
        return self.win.startup_on()

    def set_game_folder(self, folder: Path) -> None:
        """Keep the folder the player picked, as the game's folder (the one that holds _forever_), wherever in it they
        pointed; a folder with no Forever game is kept as picked, and said so."""
        root = scan.game_root(folder)
        if root is None:                                # none of them: the first run says "Game not found" next
            print(f"No Forever game found in {folder}: it has no {scan.flavor()} folder, and is not inside one.")
            root = folder
        self.win.set_user_setting("FWC_WOW_DIR", str(root))
        print(f"game folder set to {root}")
        self.folder_chosen.set()
        self.wake.set()

    def chosen(self, ident: int) -> None:  # noqa: C901 - menu dispatch: one branch per tray menu row
        """A menu row was picked (on the icon's thread)."""
        if ident == tray.SEND:
            self.asks["send"] = True
            self.wake.set()
        elif ident == tray.ROUTES:
            self.asks["plans"] = True
            self.wake.set()
        elif ident == tray.FOLDER:
            folder = self.win.browse_folder("The World of Warcraft folder: the one that holds the client folder (_forever_)")
            if folder:
                self.set_game_folder(Path(folder))
        elif ident == tray.LOG:
            self.win.open_path(self.log.path)
        elif ident == tray.STARTUP:
            on = not self.startup_on()
            self.win.set_startup(on)
            print("starts at login from now on" if on else "no longer starts at login")
        elif ident == tray.HELP:
            self.win.open_path(tray.HELP_URL)
        elif ident == tray.UPDATE:
            self.asks["update"] = True
            self.wake.set()
        elif ident == tray.CHECK:
            self.asks["check"] = True
            self.wake.set()
        elif ident == tray.AUTO:
            on = not settings.quiet_update()
            settings.store("UPDATE_QUIET", "1" if on else "0")
            print("a newer helper installs by itself from now on" if on else "a newer helper waits in the menu from now on")
            if on and self.status.update:
                self.wake.set()
        elif ident == tray.QUIT:
            self.closing()
            self.tray.quit()

    def closing(self) -> None:
        """Tell the work thread to stop, waking it from any wait (when the icon closes or Quit is picked)."""
        self.stop.set()
        self.wake.set()
        self.folder_chosen.set()

    # ---- the work -----------------------------------------------------------------------------
    def work(self) -> None:
        """The work thread: the first run (game, addon, lists, routes), then the watch that sends every scan
        the addon saves, until stopped. An error ends it in the log, never silently."""
        try:
            p = self.first_run()
            if not self.stop.is_set():
                cli.watch(p, None, None, None, stop=self.stop, wake=self.wake, asks=self.asks, tick=self.tick)
        except Exception as e:  # noqa: BLE001 - the icon stays, and says
            print(f"the helper stopped: {e}")
            print(traceback.format_exc())
        finally:
            cli.release_watch()

    def first_run(self) -> pipemod.Pipe:  # noqa: C901 - baseline 9 Nov 2026, to be split
        """What setup.cmd did, with nothing asked: the game, the addon, the lists, the routes."""
        print(f"{settings.NAME} Helper {__version__} started; the state is in {settings.STATE}")
        self.after_update()
        for carried in settings.carry_state():
            print(f"carried {carried.name} over from the old state folder")
        if cli.retire_startup_entry():
            print("removed the old Startup entry (send.cmd); the app starts with Windows instead")
        said = 0.0
        while not self.stop.is_set():
            base, flavour = scan.wow_dir(), scan.flavor()
            if (base / flavour).is_dir():
                self.status.game = base
                break
            self.status.game = None
            if time.time() - said >= TROUBLE_AGAIN:          # said once an hour; looked for every minute, in case it is installed meanwhile
                said = time.time()
                print(f"Game not found: {base / flavour}. {self.win.CLICK} and choose the game folder.")
            self.folder_chosen.clear()
            if self.folder_chosen.wait(GAME_AGAIN):
                said = 0.0                                   # the folder was chosen: say at once whether it is the one
        print(f"game: {self.status.game}")
        self.install()
        p = pipemod.Pipe()                               # the one pipe for the run: it registers once, at its first word
        # the name this helper sends as, from identity.json (Pipe() read it); no request to the pipe (GET /v1/me until 1.8.4)
        named = p.name
        if named:
            print(f"This helper sends as {named}.")
        # the lists once a day at most (cli.daily_lists); no look at when each house was last scanned: the watch learns that
        # from the answers to the scans it sends (until 1.8.4 a start asked GET /v1/fresh, and the watch at once again)
        for what, step in (("lists", lambda: cli.daily_lists(p)), ("routes", lambda: cli.plans(quiet=True))):
            if self.stop.is_set():
                break
            try:
                step()
            except (SystemExit, pipemod.PipeError, plansmod.PlansError) as e:
                print(f"{what} not fetched: {e}")
            except Exception as e:  # noqa: BLE001 - a document nobody foresaw: said, and the watch tries again at its interval
                cli.failed(what, e)
        if p.name and p.name != named:                   # registered just now, at the lists' first word
            print(f"This helper sends as {p.name}.")
        self.refresh()
        return p

    def install(self) -> bool:
        """The addon into the game; False, and the trouble said, when it could not be."""
        was = (scan.addons_dir() / scan.ADDON_NAME / f"{scan.ADDON_NAME}.toc").exists()      # there already: a reload is enough
        try:
            cli.install_addon()
            if self.win.game_running():
                print("The game is running: type /reload in the chat, so that it loads the new addon." if was
                      else "The game is running: log out to the character screen and back in (or restart it), so that it finds the new addon.")
            self.looked_addon = time.time()
            return True
        except (SystemExit, OSError) as e:             # OSError: a file the game holds, a folder not ours to write
            print(f"addon not installed: {e}")
            self.looked_addon = time.time()
            return False

    looked_addon = 0.0
    looked_update = 0.0
    update_failures = 0           # the automatic looks for a newer helper that could not tell, in a row

    def update_wait(self) -> float:
        """Seconds from one automatic look for a newer helper to the next: a day; after a look that
        could not tell (GitHub not reached) UPDATE_RETRY, 12 minutes, then twice that each time it
        fails again (24 min, 48 min, 1.6 h, 3.2 h, 6.4 h, 12.8 h), up to a day. Until 1.8.10 a look
        that failed was not made again for a day: a helper started at login, before the network
        was up, did not know of a newer one until the day after."""
        if not self.update_failures:
            return float(settings.UPDATE_EVERY)
        return float(min(settings.UPDATE_RETRY * 2 ** (self.update_failures - 1), settings.UPDATE_EVERY))

    def tick(self) -> None:
        """Every round of the watch: now and then, is the addon still in the game? A game
        reinstalled, a folder emptied by hand, or an install that failed the first time (the
        game not there yet) is put right without a restart of the helper. Once a day (sooner after
        a look that could not tell: update_wait), is a newer helper out? And the update: by itself when the switch is on and it has not
        failed on this version, or when the menu asked for it."""
        if self.asks.pop("update", False):
            self.safely("the update", self.update_now)
        if self.asks.pop("check", False):
            self.safely("the update check", self.check_now)
        if time.time() - self.looked_update >= self.update_wait():
            self.looked_update = time.time()
            self.safely("the look for an update", self.look_for_update)
        if self.status.update and settings.quiet_update() and self.status.update not in self.tried and self.status.update != self.failed():
            self.tried.add(self.status.update)
            self.safely("the update by itself", lambda: self.update_now(quiet=True))
        if time.time() - self.looked_addon < ADDON_AGAIN:
            return
        self.looked_addon = time.time()
        toc = scan.addons_dir() / scan.ADDON_NAME / f"{scan.ADDON_NAME}.toc"
        if not toc.exists():
            print("the addon is not in the game any more: putting it back")
            self.install()

    def look_for_update(self) -> None:
        """Whether a newer helper is out (fwchelper/update.py): the tooltip and the menu say so,
        and a balloon once, unless it installs by itself (then the balloon is the one after).
        When it cannot be told, nothing is shown: one line in the log says why (the reason in
        plain words, and in brackets the kind of error, with nothing of the PC in it) and when
        the next look is. A line for each look that fails: seven on the first day, one a day
        after (update_wait)."""
        found = update.latest()
        if not found:
            self.update_failures += 1
            plain, detail = update.last_error or update.UNKNOWN
            print(f"the look for an update failed: {plain} [{detail}]; looking again in {_span(self.update_wait())}")
            return
        self.update_failures = 0
        if update.newer(found, __version__) and found != self.status.update:
            self.status.update = found
            if settings.quiet_update() and found != self.failed():
                print(f"a newer helper is out: {settings.NAME} Helper {found} (this one is {__version__}); it installs by itself")
            else:
                print(f"update available: {settings.NAME} Helper {found} is out (this one is {__version__}). {self.win.CLICK} and choose Update.")
            self.refresh()

    def check_now(self) -> None:
        """Check for an update now, from the menu: GitHub asked at once, the answer a balloon
        whatever it is, and a newer helper installed quietly right away, whether or not it
        installs by itself as a rule, and even if that version failed once before. Where a quiet install cannot be (the Mac, no
        published checksum), update_now says so and the update waits at the top of the menu.
        When GitHub cannot be asked, it is asked once more after a short pause (on the work
        thread: the icon and its menu go on answering), and then the balloon says why, and the
        log the kind of error as well (since 1.8.10; "GitHub could not be reached" whatever it
        was, before). After a check that could not tell, the helper looks again by itself in 12
        minutes, as after a look of its own that failed (update_wait); when its own looks are
        failing already, their waits stay as they are, however often the menu is asked."""
        found = update.latest()
        if not found:
            if self.stop.wait(settings.UPDATE_CHECK_PAUSE):          # Quit meanwhile: nothing more to say
                return
            found = update.latest()
        if not found:
            plain, detail = update.last_error or update.UNKNOWN
            if not self.update_failures:
                self.looked_update, self.update_failures = time.time(), 1
            print(f"the update check could not tell, asked twice: {plain} [{detail}]")
            print(f"update check: {plain}, so whether a newer helper is out cannot be told. Try again later; "
                  f"if it keeps happening, install the newest from {tray.HELP_URL.split('://', 1)[-1]}")
            return
        self.looked_update, self.update_failures = time.time(), 0
        if not update.newer(found, __version__):
            print(f"update check: this is the newest, {settings.NAME} Helper {__version__}")
            return
        self.status.update = found
        self.tried.add(found)
        self.refresh()
        print(f"update check: {settings.NAME} Helper {found} is out (this one is {__version__}); installing it now")
        self.update_now(quiet=True)

    # ---- the update itself ----------------------------------------------------------------------
    # By itself (since 1.6.0): the installer downloaded, its SHA-256 checked against the one
    # GitHub publishes for the release, then installed with nothing shown (win.quiet_update:
    # msiexec /qn, which closes this helper, and with LAUNCHAPP=1 starts the new one when it is
    # done); the new one says "updated to" once. A note of what was begun (updates/updated.json)
    # tells the new helper to say so, or the old one, when the install failed and the helper is
    # started again (at the next logon, or from the Start Menu), to say that and not try that
    # version by itself again (updates/failed.json): the menu's Update stays. Without a published digest, or on a
    # platform without a quiet install (the Mac's disk image), the update waits in the menu.
    def updates_dir(self) -> Path:
        """The state folder's updates/: the downloaded installers and the notes of an update begun or failed."""
        return settings.STATE / "updates"

    def failed(self) -> str | None:
        """The version a quiet install failed on, not to be tried by itself again."""
        try:
            return str(json.loads((self.updates_dir() / "failed.json").read_text(encoding="utf-8")).get("to") or "") or None
        except (OSError, ValueError, AttributeError):
            return None

    def safely(self, what: str, do) -> None:
        """A chore of the tick that fails for a reason of its own: said in the log, and the
        watch goes on. Without this a NameError in the quiet install (1.6.0 to 1.6.9) ended the
        watch thread: the icon stayed, and every menu click after it did nothing (6 Nov 2026)."""
        try:
            do()
        except Exception as e:  # noqa: BLE001 - whatever it was, the sending and the routes must go on
            print(f"{what} failed: {e}")
            print(traceback.format_exc())

    def after_update(self) -> None:
        """At the start: what a quiet install begun by the helper before came to."""
        current = update.version_tuple(__version__)
        for old in self.updates_dir().glob(f"{settings.NAME}-Helper-*.*"):     # downloads of this version or older: no use now
            if old.suffix in (".msi", ".dmg") and update.version_tuple(old.stem.rsplit("-", 1)[-1]) <= current:
                old.unlink(missing_ok=True)
        mark = self.updates_dir() / "updated.json"
        if not mark.exists():
            return
        try:
            begun = json.loads(mark.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            begun = {}
        mark.unlink(missing_ok=True)
        to = str(begun.get("to") or "") if isinstance(begun, dict) else ""
        if to and update.version_tuple(to) == current:
            print(f"updated to {settings.NAME} Helper {__version__} by itself" + (f" (from {begun.get('from')})" if begun.get("from") else ""))
            (self.updates_dir() / "failed.json").unlink(missing_ok=True)
        elif to and update.version_tuple(to) < current:
            # a newer helper installed by hand over an update begun by itself that never finished:
            # not trouble (1.6.10 over the 1.6.9 whose quiet install crashed, 6 Nov 2026)
            print(f"updated to {settings.NAME} Helper {__version__} (the {to} begun by itself is behind it)")
            (self.updates_dir() / "failed.json").unlink(missing_ok=True)
        else:
            (self.updates_dir() / "failed.json").write_text(json.dumps({"to": to, "at": int(time.time())}), encoding="utf-8")
            print(f"update not installed: the helper is still {__version__} after installing {to or 'a newer one'} by itself "
                  f"(the installer's log is {self.updates_dir() / 'install.log'}). {self.win.CLICK} and choose Update.")

    def update_now(self, quiet: bool = False) -> None:
        """The newer helper, downloaded and installed: by itself when `quiet` and the download is
        the one GitHub publishes, else opened when it is that one, so that its installer closes this
        one, puts the new one in its place and starts it again (installer/helper.wxs); with no
        published SHA-256 to check it against, the release's page in the browser instead."""
        version = self.status.update
        if not version:
            print("no update to install")
            return
        print(f"downloading {settings.NAME} Helper {version} ...")
        try:
            path = update.download(version)
        except update.UpdateError as e:
            print(f"update not downloaded: {e}")
            return
        expected = update.digest(version)
        if expected and not update.verified(path, expected):
            path.unlink(missing_ok=True)
            print(f"update not installed: the installer downloaded is not the one GitHub publishes for {version} (its SHA-256 differs); "
                  "it was deleted. Try again later from the menu.")
            return
        quietly = getattr(self.win, "quiet_update", None)
        if not expected and not quiet:
            # no SHA-256 to check the download against (GitHub's page for the release could not be
            # read, or names none): the download is not opened, and the release's page opens in the
            # browser instead, where the installer can be had by hand (13 Dec 2026)
            path.unlink(missing_ok=True)
            print(f"update not opened: the installer of {version} could not be checked against the one GitHub publishes; "
                  "its release page opens in the browser instead")
            self.win.open_path(f"{settings.HELPER_REPO}/releases/tag/v{version}")
            return
        if quiet:
            if not expected or not quietly:
                print(f"update available: {settings.NAME} Helper {version} is out (this one is {__version__}); "
                      + ("GitHub publishes no checksum for it, so it is not installed by itself" if quietly is not None else "it is not installed by itself here")
                      + f". {self.win.CLICK} and choose Update.")
                return
            self.updates_dir().mkdir(parents=True, exist_ok=True)
            (self.updates_dir() / "updated.json").write_text(json.dumps({"from": __version__, "to": version, "at": int(time.time())}), encoding="utf-8")
            print(f"updating to {settings.NAME} Helper {version} by itself: the helper closes now and is back in a moment")
            if quietly(path, self.updates_dir() / "install.log"):
                self.closing()
                if self.tray:
                    self.tray.call(self.tray.quit)
                return
            (self.updates_dir() / "updated.json").unlink(missing_ok=True)
            print("the quiet install could not be started; the installer opens instead")
        print(f"installing {settings.NAME} Helper {version}: {self.win.UPDATE_HOW}")
        self.win.open_path(path)
        self.closing()
        if self.tray:
            self.tray.call(self.tray.quit)


def _span(seconds: float) -> str:
    """'12 minutes', '1.6 hours', '24 hours': a wait as the log says it."""
    return f"{seconds / 60:g} minutes" if seconds < 3600 else f"{seconds / 3600:g} hours"


def hands():
    """The platform's module: fwchelper/win.py on Windows, fwchelper/mac.py on the Mac."""
    if sys.platform == "win32":
        from . import win
        return win
    if sys.platform == "darwin":
        from . import mac
        return mac
    raise SystemExit("the app is for Windows and the Mac: elsewhere, `python fwch.py send --watch` does the sending")


def run() -> None:
    """Start the app: one instance only (a second tells the first, or the player, and leaves), the log in
    the state folder, the work on its own thread and the icon on this one until Quit."""
    win = hands()
    if not win.one_instance(MUTEX):
        # on a Mac the running helper is told to show its menu at the mouse: its icon may be out of sight
        # (behind the notch, or in a crowded bar), and this is then the way to it
        if getattr(win, "poke", None) and win.poke():
            return
        win.message(f"{settings.NAME} Helper", f"The helper is running already: its icon is {win.WHERE_ICON}.")
        return
    log = tray.Log(settings.STATE / "helper.log")
    sys.stdout = sys.stderr = log
    app = App(win, log)
    other = cli.other_watcher()
    if other:
        win.message(f"{settings.NAME} Helper", f"A helper window (send.cmd, process {other}) is sending already. Close it, then start the app again.")
        return
    app.tray = win.Tray(f"{settings.NAME} Helper", ICON, app.items, app.chosen, app.closing)
    worker = threading.Thread(target=app.work, name="helper", daemon=True)
    worker.start()
    try:
        app.tray.run()
    finally:
        app.closing()
        worker.join(10)
        cli.release_watch()
        print("stopped")
