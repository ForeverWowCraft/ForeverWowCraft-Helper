"""Whether a newer helper is out, and getting it.

The newest release's address (settings.UPDATE_CHECK_URL, GitHub's .../releases/latest) answers
with a redirect to the release's tag, v1.5.5: that is the version, asked for with one request a
day and no API or key (when it cannot be told, `last_error` says why, and the app asks again
sooner: settings.UPDATE_RETRY). The installer of the newest release has a fixed name (settings.UPDATE_URL);
it is downloaded into the state folder and opened as Windows opens an .msi: the installer closes
the running helper, puts the new one over it, and starts it again at the end (installer/helper.wxs).
A download by the helper carries no mark of the web, so SmartScreen has nothing to say; the
installer is still unsigned (docs/signing.md in the core), so the first bytes are checked to be
an installer's before it is opened, and before one is installed by itself (fwchelper/app.py,
since 1.6.0) its SHA-256 is checked against the one GitHub publishes for the release's asset
(settings.UPDATE_API, `digest`): a download that does not match is not installed, and since 1.9.0 one
with no published SHA-256 to check it against is not opened either (the release's page opens in
the browser instead: fwchelper/app.py update_now). On the Mac the newest release is a disk image, .dmg
(installer/build_mac.py), checked by the trailer every disk image ends with; opened, it shows
the new helper to drag over the one in Applications."""
from __future__ import annotations
import hashlib
import http.client
import json
import re
import shutil
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from . import __version__, settings

MSI_MAGIC = b"\xd0\xcf\x11\xe0"           # an .msi is an OLE compound file
DMG_TRAILER = b"koly"                        # a .dmg ends with a 512-byte trailer that starts so


class UpdateError(Exception):
    """A newer helper could not be had: the download failed, or what came is not an installer."""
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _headers() -> dict:
    return {"User-Agent": f"{settings.NAME}-helper/{__version__}"}


def version_tuple(version: str) -> tuple:
    """'1.5.4' -> (1, 5, 4); what is not a number is left out."""
    return tuple(int(x) for x in re.findall(r"\d+", version)[:4]) or (0,)


def newer(a: str, b: str) -> bool:
    """Whether version a is newer than version b."""
    return version_tuple(a) > version_tuple(b)


# Why the last look could not tell (`latest` returned None): (the reason in plain words, for the
# player; what it was technically, for the log). None after a look that told. Nothing of an
# exception's own message is kept, only what is known to be harmless: the class names, the error
# numbers, an HTTP status, OpenSSL's own words for a certificate. A message can carry an address
# (a proxy's, with its name and password in it) or a path under the home folder (since 1.8.10).
last_error: tuple[str, str] | None = None
UNKNOWN = ("GitHub could not be reached", "no reason recorded")
# the kinds of failure with nothing to work out, the first that fits: (the exception's class, the player's words)
KINDS = (
    (ConnectionRefusedError, "the connection to GitHub was refused"),
    (ConnectionError, "the connection to GitHub was cut off"),           # reset, aborted, or closed with nothing answered
    (http.client.HTTPException, "what answered was not a web server's answer"),
    (OSError, "GitHub could not be reached"),
)


def _open(req: urllib.request.Request, timeout: float):
    """The request sent, a redirect not followed (a test stands this in: no network)."""
    return urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout)


def _proxied(url: str) -> bool:
    """Whether a request to `url` goes through a proxy this PC is set to use."""
    try:
        parts = urllib.parse.urlsplit(url)
        return bool(urllib.request.getproxies().get(parts.scheme)) and not urllib.request.proxy_bypass(parts.hostname or "")
    except Exception:  # noqa: BLE001 - a word more in the log, never the reason a look fails
        return False


def _technical(e: BaseException, cause: BaseException) -> str:
    """What the log says of an exception: its class (and the one inside a URLError) and its
    error numbers, never its message."""
    said = type(e).__name__ + ("" if cause is e else "/" + type(cause).__name__)
    for name in ("errno", "winerror", "verify_code"):
        number = getattr(cause, name, None)
        if isinstance(number, int) and not isinstance(number, bool):
            said += f", {name} {number}"
    reason = getattr(cause, "reason", None) if isinstance(cause, ssl.SSLError) else None
    if isinstance(reason, str) and re.fullmatch(r"[A-Z0-9_]{1,60}", reason):       # OpenSSL's name for it: CERTIFICATE_VERIFY_FAILED
        said += f", {reason}"
    return said


def _plain(cause: BaseException, host: str, timeout: float, proxied: bool) -> str:
    """The reason a look failed, in a player's words."""
    if isinstance(cause, TimeoutError):
        return f"GitHub gave no answer in {timeout:g} s (timeout)"
    if isinstance(cause, ssl.SSLCertVerificationError):
        # OpenSSL's words for what is wrong with the certificate ("certificate has expired"): plain letters, and no more than a balloon has room for
        said = re.sub(r"[^A-Za-z0-9 .,'_-]", "", str(getattr(cause, "verify_message", "") or ""))[:64].strip()
        return "the secure connection was refused (certificate)" + (f": {said}" if said else "")
    if isinstance(cause, ssl.SSLError):
        return "the secure connection to GitHub could not be made (TLS)"
    if isinstance(cause, socket.gaierror):
        return "the name of the proxy this PC uses could not be found (DNS)" if proxied else f"the name {host} could not be found (DNS)"
    tunnel = re.match(r"Tunnel connection failed: (\d{3})\b", str(cause)) if isinstance(cause, OSError) else None
    if tunnel:                                         # the proxy would not pass the request on: 407 when it wants a name and password
        return f"the proxy this PC uses answered {tunnel.group(1)}"
    for kind, said in KINDS:
        if isinstance(cause, kind):
            return said
    return "the address to ask is not a web address"   # a ValueError: only an address set by hand (FWC_UPDATE_URL)


def why(e: BaseException, url: str, timeout: float) -> tuple[str, str]:
    """(the reason in plain words, the technical detail for the log) of an exception a look ended in."""
    cause = e.reason if isinstance(e, urllib.error.URLError) and isinstance(e.reason, BaseException) else e
    try:
        host = urllib.parse.urlsplit(url).hostname or "asked for"
    except ValueError:
        host = "asked for"
    proxied = _proxied(url)
    return _plain(cause, host, timeout, proxied), _technical(e, cause) + (", through a proxy" if proxied else "")


def latest(url: str | None = None, timeout: float | None = None) -> str | None:
    """The newest release's version, from where its address redirects to: '/releases/tag/v1.5.5'
    is 1.5.5. None when that cannot be told (no connection, no redirect, no tag in it):
    `last_error` then says why."""
    global last_error
    last_error = None
    url = url or settings.env("UPDATE_URL") or settings.UPDATE_CHECK_URL
    timeout = timeout or settings.PIPE_TIMEOUT
    try:
        req = urllib.request.Request(url, method="HEAD", headers=_headers())
        with _open(req, timeout) as r:
            status, location = r.status, r.headers.get("Location") or ""
    except urllib.error.HTTPError as e:
        if e.code not in (301, 302, 303, 307, 308):
            last_error = (f"GitHub answered {e.code}", f"HTTP {e.code}" + (", through a proxy" if _proxied(url) else ""))
            return None
        status, location = e.code, (e.headers.get("Location") if e.headers else None) or ""
    except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
        last_error = why(e, url, timeout)
        return None
    found = re.search(r"/tag/v?(\d+(?:\.\d+)+)", location)
    if not found:
        # where it redirected to is not written down: a network's sign-in page puts the PC's own address in it
        last_error = ("GitHub answered without saying which version is the latest",
                      f"HTTP {status}, " + ("a redirect with no version in it" if location else "no redirect") + (", through a proxy" if _proxied(url) else ""))
    return found.group(1) if found else None


def check() -> str | None:
    """The newer helper's version when one is out, else None."""
    found = latest()
    return found if found and newer(found, __version__) else None


def digest(version: str, url: str | None = None, timeout: float | None = None, file: str | None = None) -> str | None:
    """The SHA-256 GitHub publishes for the newest release's installer (settings.UPDATE_FILE:
    the platform's, or `file`), as hex. None when the release's page cannot be read, is not
    this version's, or publishes none: then nothing is installed by itself."""
    file = file or settings.UPDATE_FILE
    url = url or settings.env("UPDATE_API") or settings.UPDATE_API
    req = urllib.request.Request(url, headers=dict(_headers(), Accept="application/vnd.github+json"))
    try:
        with urllib.request.urlopen(req, timeout=timeout or settings.PIPE_TIMEOUT) as r:
            doc = json.loads(r.read(4_000_000).decode("utf-8", errors="replace"))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not isinstance(doc, dict) or version_tuple(str(doc.get("tag_name") or "")) != version_tuple(version):
        return None
    for asset in doc.get("assets") or []:
        if isinstance(asset, dict) and asset.get("name") == file:
            said = str(asset.get("digest") or "")
            if said.startswith("sha256:") and re.fullmatch(r"[0-9a-f]{64}", said[7:]):
                return said[7:]
    return None


def sha256(path: Path) -> str:
    """The file's SHA-256 in hex, read a megabyte at a time."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verified(path: Path, expected: str) -> bool:
    """Whether the file's SHA-256 is `expected` (hex, any case)."""
    try:
        return sha256(path) == expected.lower()
    except OSError:
        return False


def is_installer(path: Path, kind: str) -> bool:
    """Whether the file is what an .msi starts with, or what a .dmg ends with."""
    try:
        with open(path, "rb") as f:
            if kind == "dmg":
                f.seek(0, 2)
                size = f.tell()
                if size < 512:
                    return False
                f.seek(size - 512)
                return f.read(4) == DMG_TRAILER
            return f.read(4) == MSI_MAGIC
    except OSError:
        return False


def download(version: str, url: str | None = None, into: Path | None = None, timeout: float | None = None) -> Path:
    """The newest release's installer, into the state folder (or `into`), named by the version:
    the platform's kind (settings.UPDATE_KIND), or the kind the address given names. Raises
    UpdateError when it cannot be had or is not an installer."""
    into = into or settings.STATE / "updates"
    into.mkdir(parents=True, exist_ok=True)
    kind = (url or "").rsplit(".", 1)[-1] if (url or "").endswith((".msi", ".dmg")) else settings.UPDATE_KIND
    target = into / f"{settings.NAME}-Helper-{version}.{kind}"
    part = target.with_suffix(".part")
    req = urllib.request.Request(url or settings.UPDATE_URL, headers=_headers())
    try:
        with urllib.request.urlopen(req, timeout=timeout or settings.PIPE_TIMEOUT) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
    except (urllib.error.URLError, OSError) as e:
        part.unlink(missing_ok=True)
        raise UpdateError(f"could not download the installer: {e}") from e
    if not is_installer(part, kind):
        part.unlink(missing_ok=True)
        raise UpdateError("what was downloaded is not an installer")
    part.replace(target)
    return target
