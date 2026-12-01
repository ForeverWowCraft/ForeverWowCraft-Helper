"""The guard on the Mac release build (installer/verify_mac.py), without a Mac: a sound application passes,
one flipped byte in a copied file fails and names it, a missing file fails, a file the build makes that differs
between two builds fails, and a Python that is not its pinned archive fails. The disk image's check needs
hdiutil and runs in the release alone."""
import contextlib
import hashlib
import io
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

HELPER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HELPER))
sys.path.insert(0, str(HELPER / "installer"))

import sandbox  # noqa: E402,F401 - first: the state folder of this run, before fwchelper reads its settings
import build_mac  # noqa: E402
import verify_mac  # noqa: E402

ARCHIVE = {"python/bin/python3.14": b"\xcf\xfa\xed\xfe interpreter", "python/lib/python3.14/os.py": b"import abc\n",
           "python/lib/python3.14/test/test_os.py": b"left out\n",                       # PYTHON_LEAVE_OUT: not in the bundle
           f"python/{build_mac.SITE_PACKAGES}/pip/__init__.py": b"pip\n"}                  # site-packages: check 3's


def _archive(files: dict) -> bytes:
    """A Python's archive as python-build-standalone makes one: a .tar.gz under one folder, python/."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return raw.getvalue()


def _app(where: Path, files: dict, archive: dict = ARCHIVE) -> Path:
    """An application laid out as build_mac lays one out: the helper's files, the icon, a Python for each
    processor from `archive` (what the build leaves out left out), Info.plist and a launcher."""
    app = where / build_mac.APP
    res = app / "Contents" / "Resources"
    for rel, data in files.items():
        (res / "helper" / rel).parent.mkdir(parents=True, exist_ok=True)
        (res / "helper" / rel).write_bytes(data)
    (res / "helper.icns").write_bytes(b"icns icon")
    for arch in build_mac.PYTHONS:
        for name, data in archive.items():
            rel = build_mac.archive_path(name)
            if not build_mac.left_out(rel):
                (res / f"python-{arch}" / rel).parent.mkdir(parents=True, exist_ok=True)
                (res / f"python-{arch}" / rel).write_bytes(data)
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / build_mac.NAME).write_bytes(b"\xca\xfe\xba\xbe launcher")
    with open(app / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump(build_mac.info_plist("1.0.0"), f)
    return app


FILES = {"fwch.py": b"import fwchelper\n", "fwchelper/app.py": b"def run():\n    pass\n",
         "addon/ForeverWowCraftScanner/ForeverWowCraftScanner.toc": b"## Version: 1.0.0\n"}


def _blobs(files: dict = FILES) -> dict:
    """What git's index would say of `files`, plus what is committed and does not ship (a test, the icon's source)."""
    blobs = {rel: verify_mac.blob_hash(data) for rel, data in files.items()}
    blobs["tests/test_x.py"] = verify_mac.blob_hash(b"a test: not shipped\n")
    blobs["installer/helper.icns"] = verify_mac.blob_hash(b"icns icon")
    return blobs


def _cache(where: Path, archive: dict = ARCHIVE):
    """A cache holding each Python's archive, and build_mac.PYTHONS pointed at them with their hashes; returns the undo."""
    data = _archive(archive)
    where.mkdir(parents=True, exist_ok=True)
    real = dict(build_mac.PYTHONS)
    for arch in real:
        name = f"python-{arch}.tar.gz"
        (where / name).write_bytes(data)
        build_mac.PYTHONS[arch] = (f"https://example.invalid/{name}", hashlib.sha256(data).hexdigest())
    return lambda: (build_mac.PYTHONS.clear(), build_mac.PYTHONS.update(real))


def _flip(path: Path, at: int = 3):
    data = bytearray(path.read_bytes())
    data[at] ^= 0x04
    path.write_bytes(bytes(data))


def test_a_sound_application_passes_every_check():
    tmp = Path(tempfile.mkdtemp())
    a, b = _app(tmp / "a", FILES), _app(tmp / "b", FILES)
    undo = _cache(tmp / "cache")
    try:
        assert verify_mac.check_copies(a, _blobs()) == []
        assert verify_mac.check_python(a, tmp / "cache") == []
        assert verify_mac.compare_trees(a, b) == []
    finally:
        undo()


def test_one_flipped_bit_in_a_copied_file_fails_and_names_it():
    tmp = Path(tempfile.mkdtemp())
    a = _app(tmp / "a", FILES)
    _flip(a / "Contents" / "Resources" / "helper" / "fwchelper" / "app.py")
    assert verify_mac.check_copies(a, _blobs()) == ["helper/fwchelper/app.py: not the committed file (a flipped bit?)"]
    _flip(a / "Contents" / "Resources" / "helper.icns", 0)
    assert "helper.icns: not the committed file (a flipped bit?)" in verify_mac.check_copies(a, _blobs())


def test_a_missing_file_or_one_git_does_not_track_fails():
    tmp = Path(tempfile.mkdtemp())
    a = _app(tmp / "a", FILES)
    (a / "Contents" / "Resources" / "helper" / "fwch.py").unlink()
    (a / "Contents" / "Resources" / "helper" / "fwchelper" / "stray.py").write_bytes(b"not committed\n")
    assert verify_mac.check_copies(a, _blobs()) == ["helper/fwch.py: committed, missing from the application",
                                                    "helper/fwchelper/stray.py: in the application, not a committed file of the helper"]


def test_a_file_the_build_makes_that_differs_between_two_builds_fails():
    tmp = Path(tempfile.mkdtemp())
    a, b = _app(tmp / "a", FILES), _app(tmp / "b", FILES)
    _flip(b / "Contents" / "MacOS" / build_mac.NAME)
    with open(a / "Contents" / "Info.plist", "wb") as f:
        plistlib.dump(build_mac.info_plist("1.0.1"), f)
    (b / "Contents" / "Resources" / "python-arm64" / build_mac.SITE_PACKAGES / "objc.py").write_bytes(b"one build alone\n")
    problems = verify_mac.compare_trees(a, b)
    assert problems == [f"Contents/Resources/python-arm64/{build_mac.SITE_PACKAGES}/objc.py: in one build, not the other",
                        "Contents/Info.plist: differs between the two (a flipped bit, or a build that is not reproducible)",
                        f"Contents/MacOS/{build_mac.NAME}: differs between the two (a flipped bit, or a build that is not reproducible)"], problems


def test_a_python_that_is_not_its_pinned_archive_fails():
    tmp = Path(tempfile.mkdtemp())
    a = _app(tmp / "a", FILES)
    undo = _cache(tmp / "cache")
    try:
        _flip(a / "Contents" / "Resources" / "python-x86_64" / "lib" / "python3.14" / "os.py")
        (a / "Contents" / "Resources" / "python-arm64" / "bin" / "python3.14").unlink()
        _flip(a / "Contents" / "Resources" / "python-arm64" / build_mac.SITE_PACKAGES / "pip" / "__init__.py", 0)   # check 3's, not this one's
        assert verify_mac.check_python(a, tmp / "cache") == ["python-x86_64/lib/python3.14/os.py: not the archive's file (a flipped bit?)",
                                                             "python-arm64/bin/python3.14: in the archive, missing from the application"]
        _flip(tmp / "cache" / "python-arm64.tar.gz", 40)                  # the archive itself: its pinned hash refuses it
        try:
            verify_mac.check_python(a, tmp / "cache")
        except SystemExit as e:
            assert "python-arm64.tar.gz: sha256" in str(e)
        else:
            raise AssertionError("a damaged archive was used")
    finally:
        undo()


def test_the_command_fails_and_names_the_file_and_passes_when_sound():
    tmp = Path(tempfile.mkdtemp())
    a, b = _app(tmp / "a", FILES), _app(tmp / "b", FILES)
    undo = _cache(tmp / "cache")
    real = verify_mac.committed
    verify_mac.committed = lambda: _blobs()
    args = ["--app", str(a), "--again", str(b), "--cache", str(tmp / "cache")]
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert verify_mac.main(args) == 0
        assert out.getvalue().count("ok: ") == 3 and "FAILED" not in out.getvalue()
        _flip(b / "Contents" / "Resources" / "helper" / "fwch.py")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            assert verify_mac.main(args) == 1
        text = out.getvalue()
        assert "FAILED: the two builds are the same" in text and "Contents/Resources/helper/fwch.py: differs" in text
        assert "ok: the helper's files are the committed ones" in text and "is not uploaded" in text
        assert str(tmp) not in text                                       # paths inside the bundle alone: nothing of the machine
    finally:
        verify_mac.committed = real
        undo()


def test_the_blob_hash_is_gits_and_the_real_helper_stages_as_committed():
    """The real helper laid out (no Python) passes check 1 against git's own index, when the checkout is clean."""
    git = shutil.which("git")
    if not git or subprocess.run([git, "rev-parse", "--is-inside-work-tree"], cwd=HELPER, capture_output=True).returncode:
        return                                                           # the helper's zip: no git, nothing to check against
    data = (HELPER / "fwch.py").read_bytes()
    assert verify_mac.blob_hash(data) == subprocess.run([git, "hash-object", "--stdin"], input=data, capture_output=True, check=True).stdout.decode().strip()
    if subprocess.run([git, "status", "--porcelain", "--untracked-files=normal", "--", "."], cwd=HELPER, capture_output=True, text=True).stdout.strip():
        return                                                           # an edit not committed: check 1 would rightly refuse it
    out = Path(tempfile.mkdtemp())
    app = build_mac.stage(out, out / "cache", "1.0.0", python=False)
    assert verify_mac.check_copies(app, verify_mac.committed()) == []


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_") and callable(v):
            v()
            print("ok", k)
