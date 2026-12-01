"""Prove the Mac application before it is uploaded, so that a bit flipped while it was built
fails the job and names the file. Without this, a damaged file would ship under a checksum that
matches the damage (1 Dec 2026).

    python3 installer/verify_mac.py --app A --again B --cache C [--dmg D] [--sha-out F]

A is the application built (dist/mac/ForeverWowCraft Helper.app), B the same built a second
time into another folder (installer/build_mac.py --stage-only --out <other>), C the build's
cache of the Pythons' archives, D its disk image. Four checks, each reading what it checks
afresh:

1. The helper's files in A (Contents/Resources/helper, and the icon) are the committed ones:
   each file's git blob hash is the one git's index holds (git ls-files -s). A flip on disk, in
   reading the checkout or in the copy fails. So does a file missing, or one git does not track.
2. Each Python in A is its archive: every file of python-build-standalone's archive, its pinned
   SHA-256 checked again, is in A byte for byte. Site-packages is left to check 3, since the
   build installs PyObjC there.
3. A and B are the same, path for path and byte for byte, with the same links and the same
   executable bits. This covers what the build makes rather than copies: the launcher clang
   compiles, Info.plist, the signature, PyObjC as pip installs it. A flip in either build differs.
4. The disk image (on a Mac): hdiutil verify (its own checksums), the application as mounted
   from it the same as A, and its SHA-256 read before and after and the same. --sha-out writes
   that SHA-256, for the upload to check the bytes it sends and what GitHub says it received.

It prints paths inside the bundle alone, nothing of the machine. Exit 0 when all pass, 1 with
every problem listed when any fails."""
from __future__ import annotations
import argparse
import hashlib
import io
import os
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
HELPER = HERE.parent
sys.path.insert(0, str(HERE))
import build  # noqa: E402  - which of the helper's files ship (build.ships)
import build_mac  # noqa: E402  - the Pythons, their pinned hashes and what is left out of them
import embed  # noqa: E402  - fetch(): the archive from the cache, its hash checked again

CHUNK = 1 << 20


def sha256_file(path: Path) -> str:
    """A file's SHA-256, read in pieces."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while piece := f.read(CHUNK):
            h.update(piece)
    return h.hexdigest()


def blob_hash(data: bytes, sha256: bool = False) -> str:
    """The hash git gives `data` as a blob: SHA-1 of "blob <size>\\0" and the bytes (SHA-256 in a SHA-256 repository)."""
    return (hashlib.sha256 if sha256 else hashlib.sha1)(b"blob %d\0" % len(data) + data).hexdigest()


def committed(helper: Path = HELPER) -> dict[str, str]:
    """The helper's tracked files as git's index has them: path (relative to the helper's folder) to blob hash.
    The index holds the hash checkout took from the commit, not one read back from the disk."""
    out = subprocess.run(["git", "ls-files", "-s", "-z"], cwd=helper, capture_output=True, check=True).stdout
    blobs = {}
    for entry in out.split(b"\0"):
        if not entry:
            continue
        meta, path = entry.split(b"\t", 1)
        mode, sha, _stage = meta.split()
        if mode in (b"100644", b"100755"):
            blobs[path.decode("utf-8")] = sha.decode("ascii")
    return blobs


def check_copies(app: Path, blobs: dict[str, str]) -> list[str]:
    """Check 1: the helper's files in the bundle against the committed blobs."""
    resources = app / "Contents" / "Resources"
    want = {rel: sha for rel, sha in blobs.items() if build.ships(PurePosixPath(rel))}
    inside = resources / "helper"
    have = {p.relative_to(inside).as_posix() for p in inside.rglob("*") if p.is_file() or p.is_symlink()} if inside.is_dir() else set()
    problems = [f"helper/{rel}: committed, missing from the application" for rel in sorted(want.keys() - have)]
    problems += [f"helper/{rel}: in the application, not a committed file of the helper" for rel in sorted(have - want.keys())]
    pairs = [(f"helper/{rel}", inside / rel, want[rel]) for rel in sorted(want.keys() & have)]
    icon = blobs.get("installer/helper.icns")
    if icon is None:
        problems.append("installer/helper.icns: not a committed file")
    else:
        pairs.append(("helper.icns", resources / "helper.icns", icon))
    for label, path, sha in pairs:
        if path.is_symlink() or not path.is_file():
            problems.append(f"{label}: missing from the application, or not a plain file")
        elif blob_hash(path.read_bytes(), len(sha) == 64) != sha:
            problems.append(f"{label}: not the committed file (a flipped bit?)")
    return problems


def from_archive(rel: str) -> bool:
    """Whether the Python archive's member at `rel` is in the bundle as it is in the archive: not left out, not
    bytecode or debug symbols (the build removes those), not site-packages (PyObjC's install changes it)."""
    parts = PurePosixPath(rel).parts
    return bool(rel) and not build_mac.left_out(rel) and not rel.startswith(build_mac.SITE_PACKAGES) \
        and "__pycache__" not in parts and not any(p.endswith(".dSYM") for p in parts)


def check_archive(tree: Path, data: bytes, label: str) -> list[str]:
    """The members of one Python's archive (`data`, its hash checked) against the tree unpacked in the bundle."""
    problems = []
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for m in tar:
            rel = build_mac.archive_path(m.name).rstrip("/")
            if not from_archive(rel):
                continue
            where = tree / rel
            if m.issym():
                if not where.is_symlink() or os.readlink(where) != m.linkname:
                    problems.append(f"{label}/{rel}: not the archive's link")
            elif m.isfile() or m.islnk():
                if where.is_symlink() or not where.is_file():
                    problems.append(f"{label}/{rel}: in the archive, missing from the application")
                elif sha256_file(where) != hashlib.sha256(tar.extractfile(m).read()).hexdigest():
                    problems.append(f"{label}/{rel}: not the archive's file (a flipped bit?)")
    return problems


def check_python(app: Path, cache: Path) -> list[str]:
    """Check 2: each Python in the bundle against its archive, the archive's pinned SHA-256 checked again."""
    problems = []
    for arch, (url, sha) in build_mac.PYTHONS.items():
        problems += check_archive(app / "Contents" / "Resources" / f"python-{arch}", embed.fetch(url, sha, cache), f"python-{arch}")
    return problems


def entries(root: Path) -> dict[str, tuple]:
    """Every path under `root`: a link and its target, a folder, or a file and whether it is executable."""
    found = {}
    for folder, dirs, files in os.walk(root):
        for name in dirs + files:
            p = Path(folder) / name
            st = os.lstat(p)
            rel = p.relative_to(root).as_posix()
            if stat.S_ISLNK(st.st_mode):
                found[rel] = ("link", os.readlink(p))
            elif stat.S_ISDIR(st.st_mode):
                found[rel] = ("folder",)
            else:
                found[rel] = ("file", bool(st.st_mode & 0o111))
    return found


def compare_trees(a: Path, b: Path, label: str = "") -> list[str]:
    """Check 3 (and 4's comparison): the two trees the same, path for path and byte for byte."""
    ea, eb = entries(a), entries(b)
    problems = [f"{label}{rel}: in one build, not the other" for rel in sorted(ea.keys() ^ eb.keys())]
    for rel in sorted(ea.keys() & eb.keys()):
        if ea[rel] != eb[rel]:
            problems.append(f"{label}{rel}: differs between the two ({ea[rel][0]} {ea[rel][1:]} and {eb[rel][0]} {eb[rel][1:]})")
        elif ea[rel][0] == "file" and sha256_file(a / rel) != sha256_file(b / rel):
            problems.append(f"{label}{rel}: differs between the two (a flipped bit, or a build that is not reproducible)")
    return problems


def run(cmd: list[str]) -> int:
    """A Mac tool, its output passed on; its exit code."""
    return subprocess.run(cmd).returncode


def check_dmg(dmg: Path, app: Path) -> tuple[list[str], str]:
    """Check 4, on a Mac: the disk image's own checksums, the application in it the same as `app`, and its SHA-256
    the same before and after. Returns the problems and that SHA-256."""
    first = sha256_file(dmg)
    if run(["hdiutil", "verify", "-quiet", str(dmg)]):
        return [f"{dmg.name}: hdiutil verify failed"], first
    problems = []
    with tempfile.TemporaryDirectory() as mnt:
        if run(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen", "-quiet", "-mountpoint", mnt, str(dmg)]):
            return [f"{dmg.name}: hdiutil attach failed"], first
        try:
            problems += compare_trees(app, Path(mnt) / app.name, f"{dmg.name}: ")
        finally:
            if run(["hdiutil", "detach", "-quiet", mnt]):
                run(["hdiutil", "detach", "-force", "-quiet", mnt])
    if sha256_file(dmg) != first:
        problems.append(f"{dmg.name}: its SHA-256 changed between two reads")
    return problems, first


def main(argv=None) -> int:
    """The command line: every check, every problem printed; 0 when all pass."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--app", type=Path, required=True, help="the application built")
    ap.add_argument("--again", type=Path, required=True, help="the same application built a second time, elsewhere")
    ap.add_argument("--cache", type=Path, required=True, help="the build's cache of the Pythons' archives")
    ap.add_argument("--dmg", type=Path, help="the disk image made from --app (checked on a Mac)")
    ap.add_argument("--sha-out", type=Path, help="where to write the disk image's SHA-256 once it is proved")
    a = ap.parse_args(argv)
    checks = [("the helper's files are the committed ones", lambda: check_copies(a.app, committed())),
              ("each Python is its pinned archive", lambda: check_python(a.app, a.cache)),
              ("the two builds are the same", lambda: compare_trees(a.app, a.again))]
    sha = None
    if a.dmg:
        def dmg_check():
            nonlocal sha
            problems, sha = check_dmg(a.dmg, a.app)
            return problems
        checks.append(("the disk image is sound and holds the application", dmg_check))
    failed = False
    for what, check in checks:
        problems = check()
        print(f"{'FAILED' if problems else 'ok'}: {what}")
        for p in problems[:50]:
            print(f"  {p}")
        if len(problems) > 50:
            print(f"  ... and {len(problems) - 50} more")
        failed = failed or bool(problems)
    if failed:
        print("The application is not uploaded: build it again (a bit flipped, or the build is not what it was).")
        return 1
    if sha:
        print(f"{a.dmg.name} {sha}")
        if a.sha_out:
            a.sha_out.write_text(sha + "\n", encoding="ascii")
    return 0


if __name__ == "__main__":
    sys.exit(main())
