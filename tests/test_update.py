"""A newer helper: told from where the newest release's address redirects, and its installer downloaded."""
import http.server
import os
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
from fwchelper import __version__, update  # noqa: E402


class _Releases(http.server.BaseHTTPRequestHandler):
    """A GitHub of sorts: /releases/latest redirects to the newest tag; /nowhere does not; the installer, and a page that is not one."""

    def _answer(self, head=False):
        if self.path == "/releases/latest":
            self.send_response(302)
            self.send_header("Location", "https://github.com/ForeverWowCraft/ForeverWowCraft-Helper/releases/tag/v9.9.9")
            self.end_headers()
        elif self.path == "/nowhere":
            self.send_response(200)
            self.end_headers()
        elif self.path == "/elsewhere":
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/login?ip=10.0.0.23")
            self.end_headers()
        elif self.path == "/ForeverWowCraft-Helper.msi":
            body = update.MSI_MAGIC + b"\0" * 500
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not head:
                self.wfile.write(body)
        elif self.path in ("/releases/api", "/releases/api-old", "/releases/api-none"):
            import hashlib
            import json
            tag = "v1.0.0" if self.path.endswith("-old") else "v9.9.9"
            assets = [] if self.path.endswith("-none") else [{"name": "other.zip", "digest": "sha256:" + "0" * 64},
                                                                {"name": "ForeverWowCraft-Helper.msi", "digest": "sha256:" + hashlib.sha256(update.MSI_MAGIC + b"\0" * 500).hexdigest()}]
            body = json.dumps({"tag_name": tag, "assets": assets}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not head:
                self.wfile.write(body)
        elif self.path == "/page.msi":
            body = b"<html>not an installer</html>"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if not head:
                self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def do_HEAD(self):
        self._answer(head=True)

    def do_GET(self):
        self._answer()

    def log_message(self, *a):
        pass


def _server():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Releases)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def test_versions_compare_as_numbers():
    assert update.version_tuple("1.5.4") == (1, 5, 4) and update.version_tuple("v1.10.0") == (1, 10, 0) and update.version_tuple("x") == (0,)
    assert update.newer("1.10.0", "1.9.9") and update.newer("1.5.5", "1.5.4") and not update.newer("1.5.4", "1.5.4") and not update.newer("1.5.3", "1.5.4")


def test_the_newest_version_is_where_the_latest_release_redirects_to():
    srv, url = _server()
    try:
        assert update.latest(url + "/releases/latest", timeout=5) == "9.9.9"
        assert update.latest(url + "/nowhere", timeout=5) is None                      # no redirect: cannot tell
        assert update.latest(url + "/missing", timeout=5) is None
        assert update.latest("http://127.0.0.1:9/releases/latest", timeout=1) is None    # nothing listening: cannot tell, quietly
        os.environ["FWC_UPDATE_URL"] = url + "/releases/latest"
        try:
            assert update.check() == "9.9.9" and update.newer("9.9.9", __version__)
        finally:
            del os.environ["FWC_UPDATE_URL"]
    finally:
        srv.shutdown()


def test_a_look_that_cannot_tell_says_why_and_one_that_tells_says_nothing():
    srv, url = _server()
    kept = update._proxied
    update._proxied = lambda url: False                                  # whatever proxy the PC that runs the tests is set to use
    try:
        assert update.latest(url + "/nowhere", timeout=5) is None        # a page, and no redirect
        assert update.last_error == ("GitHub answered without saying which version is the latest", "HTTP 200, no redirect")
        assert update.latest(url + "/missing", timeout=5) is None
        assert update.last_error == ("GitHub answered 404", "HTTP 404")
        assert update.latest(url + "/elsewhere", timeout=5) is None      # a redirect to a sign-in page: where to is not kept
        assert update.last_error == ("GitHub answered without saying which version is the latest", "HTTP 302, a redirect with no version in it")
        assert update.latest("http://127.0.0.1:9/releases/latest", timeout=1) is None     # nothing listening: refused, or (a firewall) no answer
        plain, detail = update.last_error
        assert plain in ("the connection to GitHub was refused", "GitHub gave no answer in 1 s (timeout)") and detail.startswith("URLError/"), update.last_error
        assert update.latest(url + "/releases/latest", timeout=5) == "9.9.9" and update.last_error is None     # it told: the reason before is gone
        assert update.latest("no address at all") is None                # FWC_UPDATE_URL mistyped: said, not raised
        assert update.last_error == ("the address to ask is not a web address", "ValueError")
    finally:
        update._proxied = kept
        srv.shutdown()


def _fails(e, url="https://github.com/ForeverWowCraft/ForeverWowCraft-Helper/releases/latest", proxied=False):
    """update.last_error after a look that ended in `e`, with nothing sent anywhere."""
    kept = update._open, update._proxied

    def refuse(req, timeout):
        raise e
    update._open, update._proxied = refuse, (lambda url: proxied)
    try:
        assert update.latest(url, timeout=60) is None
        return update.last_error
    finally:
        update._open, update._proxied = kept


def test_each_kind_of_failure_has_its_reason_in_plain_words_and_its_kind_for_the_log():
    import email.message
    import http.client
    import socket
    import ssl
    import urllib.error
    wrapped = urllib.error.URLError
    assert _fails(wrapped(TimeoutError("timed out"))) == ("GitHub gave no answer in 60 s (timeout)", "URLError/TimeoutError")
    assert _fails(TimeoutError("The read operation timed out")) == ("GitHub gave no answer in 60 s (timeout)", "TimeoutError")       # while the answer was read: not wrapped
    assert _fails(wrapped(socket.gaierror(11001, "getaddrinfo failed"))) == ("the name github.com could not be found (DNS)", "URLError/gaierror, errno 11001")
    assert _fails(wrapped(socket.gaierror(-2, "Name or service not known")), proxied=True) == \
        ("the name of the proxy this PC uses could not be found (DNS)", "URLError/gaierror, errno -2, through a proxy")
    cert = ssl.SSLCertVerificationError(1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate (_ssl.c:1007)")
    cert.reason, cert.verify_code, cert.verify_message = "CERTIFICATE_VERIFY_FAILED", 20, "unable to get local issuer certificate"
    assert _fails(wrapped(cert)) == ("the secure connection was refused (certificate): unable to get local issuer certificate",
                                     "URLError/SSLCertVerificationError, errno 1, verify_code 20, CERTIFICATE_VERIFY_FAILED")
    tls = ssl.SSLError(1, "[SSL: WRONG_VERSION_NUMBER] wrong version number (_ssl.c:1007)")
    tls.reason = "WRONG_VERSION_NUMBER"
    assert _fails(wrapped(tls)) == ("the secure connection to GitHub could not be made (TLS)", "URLError/SSLError, errno 1, WRONG_VERSION_NUMBER")
    assert _fails(wrapped(ConnectionRefusedError(10061, "refused"))) == ("the connection to GitHub was refused", "URLError/ConnectionRefusedError, errno 10061")
    assert _fails(ConnectionResetError(10054, "reset")) == ("the connection to GitHub was cut off", "ConnectionResetError, errno 10054")
    assert _fails(http.client.RemoteDisconnected("Remote end closed connection without response")) == ("the connection to GitHub was cut off", "RemoteDisconnected")
    assert _fails(http.client.BadStatusLine("<html>")) == ("what answered was not a web server's answer", "BadStatusLine")   # raised to the tick until 1.8.10
    assert _fails(wrapped(OSError(10051, "A socket operation was attempted to an unreachable network"))) == ("GitHub could not be reached", "URLError/OSError, errno 10051")
    assert _fails(wrapped("no host given")) == ("GitHub could not be reached", "URLError")
    assert _fails(wrapped(OSError("Tunnel connection failed: 407 Proxy Authentication Required")), proxied=True) == \
        ("the proxy this PC uses answered 407", "URLError/OSError, through a proxy")
    for code in (403, 404, 429, 500, 503):
        refused = urllib.error.HTTPError("https://github.com/x", code, "whatever it says", email.message.Message(), None)
        assert _fails(refused) == (f"GitHub answered {code}", f"HTTP {code}")
    moved = email.message.Message()
    moved["Location"] = "http://10.0.0.1/login?mac=AA:BB:CC:DD:EE:FF&ip=10.0.0.23"
    for headers, how in ((moved, "a redirect with no version in it"), (email.message.Message(), "no redirect")):
        assert _fails(urllib.error.HTTPError("https://github.com/x", 302, "Found", headers, None)) == \
            ("GitHub answered without saying which version is the latest", f"HTTP 302, {how}")


def test_nothing_of_the_pc_or_of_a_proxy_reaches_the_reason():
    """An exception's message can name the proxy with its name and password, a file under the home folder, or the address
    a network's sign-in page redirects to: none of it is in what is said or logged, only the kind of error and its numbers."""
    import ssl
    import urllib.error
    secrets = ("ann", "hunter2", "proxy.corp.example", "C:\\Users\\Ann", "/Users/ann", "10.0.0.23", "AA:BB")
    cert = ssl.SSLCertVerificationError(1, "certificate verify failed: C:\\Users\\Ann\\cacert.pem (_ssl.c:1007)")
    cert.reason, cert.verify_message = "see C:\\Users\\Ann\\cacert.pem", "self-signed <b>certificate</b> \"in\" chain; " + "x" * 200
    for e in (urllib.error.URLError("unknown url type: http://ann:hunter2@proxy.corp.example:8080/"),
              urllib.error.URLError(OSError(2, "No such file or directory", "C:\\Users\\Ann\\AppData\\cacert.pem")),
              urllib.error.URLError(OSError("Tunnel connection failed: 407 Proxy Authentication Required for ann at proxy.corp.example")),
              FileNotFoundError(2, "No such file or directory", "/Users/ann/cert.pem"),
              ValueError("unknown url type: 'htp://ann:hunter2@proxy.corp.example/'"),
              urllib.error.URLError(cert)):
        plain, detail = _fails(e, proxied=True)
        for secret in secrets:
            assert secret not in plain and secret not in detail, (plain, detail)
        assert detail.endswith(", through a proxy") and not any(c in plain + detail for c in "\\@<>\"\n")
    # of a certificate, OpenSSL's own words: letters only, and no more than a balloon has room for
    assert _fails(urllib.error.URLError(cert))[0] == "the secure connection was refused (certificate): self-signed bcertificateb in chain " + "x" * 29
    assert "see C:" not in _fails(urllib.error.URLError(cert))[1]
    # an address given by hand with a name and password in it: the name asked for is said, they are not
    assert _fails(urllib.error.URLError(OSError(11001, "getaddrinfo failed")), url="https://ann:hunter2@mirror.example/releases/latest") == \
        ("GitHub could not be reached", "URLError/OSError, errno 11001")
    import socket
    assert _fails(urllib.error.URLError(socket.gaierror(11001, "x")), url="https://ann:hunter2@mirror.example/releases/latest")[0] == \
        "the name mirror.example could not be found (DNS)"


def test_the_installer_is_downloaded_and_checked_to_be_one():
    srv, url = _server()
    into = Path(tempfile.mkdtemp())
    try:
        path = update.download("9.9.9", url + "/ForeverWowCraft-Helper.msi", into, timeout=5)
        assert path == into / "ForeverWowCraft-Helper-9.9.9.msi" and path.read_bytes()[:4] == update.MSI_MAGIC and path.stat().st_size == 504
        for bad in ("/page.msi", "/missing"):
            try:
                update.download("9.9.9", url + bad, into, timeout=5)
                assert False, bad
            except update.UpdateError:
                pass
        assert sorted(p.name for p in into.iterdir()) == ["ForeverWowCraft-Helper-9.9.9.msi"]     # nothing half-downloaded left behind
    finally:
        srv.shutdown()


def test_the_digest_github_publishes_is_read_and_the_download_checked_against_it():
    srv, url = _server()
    into = Path(tempfile.mkdtemp())
    try:
        expected = update.digest("9.9.9", url + "/releases/api", timeout=5, file="ForeverWowCraft-Helper.msi")   # the test release is Windows' (on a Mac the platform's file is the .dmg)
        assert expected and len(expected) == 64
        assert update.digest("9.9.9", url + "/releases/api-old", timeout=5) is None          # another version's page
        assert update.digest("9.9.9", url + "/releases/api-none", timeout=5) is None         # no installer among the assets
        assert update.digest("9.9.9", url + "/nowhere", timeout=5) is None                   # not JSON
        assert update.digest("9.9.9", "http://127.0.0.1:9/", timeout=1) is None               # nothing listening
        path = update.download("9.9.9", url + "/ForeverWowCraft-Helper.msi", into, timeout=5)
        assert update.verified(path, expected) and update.verified(path, expected.upper()) and not update.verified(path, "0" * 64)
        assert not update.verified(into / "missing.msi", expected)
    finally:
        srv.shutdown()


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
