"""Whether the installer and the helper's exe carry the signatures a release says they carry.

    python installer/signature.py --expect signed   FILE...   each file: a valid signature, timestamped
    python installer/signature.py --expect unsigned FILE...   each file: no signature at all

Windows reads each file's Authenticode signature (PowerShell's Get-AuthenticodeSignature: the
same check Explorer's Digital Signatures tab and SmartScreen start from) and this says what it
found, one line a file. "signed" holds only when Windows calls the signature Valid (the file
unchanged since it was signed, the certificate chaining to a root Windows trusts) and it carries
a timestamp, without which an Artifact Signing signature stops validating three days after it
was made (docs/signing.md in the core). "unsigned" holds only when there is no signature: a
release built without the signing settings says so of itself, and a stale or broken signature
is never shipped either way. The release workflow runs it on the signed exe and .msi before
anything is hashed or uploaded; CI runs it on its unsigned build. Windows only.
"""
from __future__ import annotations
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

# the file's path reaches PowerShell through the environment, never pasted into the script
PS = ("$s = Get-AuthenticodeSignature -LiteralPath $env:FWC_SIGNATURE_FILE; "
      "[pscustomobject]@{status = [string]$s.Status; message = [string]$s.StatusMessage; "
      "signer = $(if ($s.SignerCertificate) { $s.SignerCertificate.Subject } else { '' }); "
      "timestamper = $(if ($s.TimeStamperCertificate) { $s.TimeStamperCertificate.Subject } else { '' })} "
      "| ConvertTo-Json -Compress")


def read(path: Path) -> dict:
    """What Windows says of the file's signature: status (Valid, NotSigned, HashMismatch, ...), message,
    signer and timestamper (the certificates' subjects, "" when none)."""
    env = dict(os.environ, FWC_SIGNATURE_FILE=str(path))
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", PS], capture_output=True, text=True, env=env)
    if r.returncode:
        raise SystemExit(f"{path.name}: Get-AuthenticodeSignature failed ({r.returncode}): {r.stderr.strip()[:300]}")
    return json.loads(r.stdout)


def verdict(found: dict, expect: str) -> str | None:
    """None when the file is as expected ("signed": Valid and timestamped; "unsigned": no signature at all),
    else what is wrong."""
    status = found.get("status") or ""
    if expect == "unsigned":
        return None if status == "NotSigned" else f"expected no signature, found one ({status}: {found.get('message')})"
    if status != "Valid":
        return f"the signature is not valid ({status or 'no status'}: {found.get('message')})"
    if not found.get("signer"):
        return "Windows names no signer"
    if not found.get("timestamper"):
        return "the signature has no timestamp: it would stop validating when the certificate expires"
    return None


def main(argv=None) -> int:
    """The command line: 0 when every file is as --expect says, 1 (and why) when one is not."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--expect", choices=("signed", "unsigned"), required=True)
    ap.add_argument("files", type=Path, nargs="+")
    a = ap.parse_args(argv)
    bad = 0
    for f in a.files:
        if not f.is_file():
            print(f"  FAIL  {f}: no such file")
            bad += 1
            continue
        found = read(f)
        wrong = verdict(found, a.expect)
        signer = f"; signer {found.get('signer')}; timestamp by {found.get('timestamper')}" if found.get("signer") else ""
        print(f"  {'FAIL' if wrong else 'ok  '}  {f.name}: {found.get('status')}{signer}" + (f": {wrong}" if wrong else ""))
        bad += bool(wrong)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
