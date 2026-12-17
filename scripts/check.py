#!/usr/bin/env python3
"""Send the bundled read-only checks to a trusted SSH target. Python 3.9+, no pip."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys

ALIAS = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,252}"
ACCOUNT = r"[a-z_][a-z0-9_-]{0,31}"
PROJECT = r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}"


def checked(label, pattern):
    def parse(value):
        if not re.fullmatch(pattern, value):
            raise argparse.ArgumentTypeError("invalid " + label)
        return value
    return parse


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="lab-gpu",
                        type=checked("SSH alias or user@host", f"(?:{ACCOUNT}@)?{ALIAS}"))
    parser.add_argument("--config", type=Path, help="trusted local OpenSSH config (-F)")
    parser.add_argument("--expect-user", type=checked("account", ACCOUNT),
                        help="stop before other checks if the remote account differs")
    parser.add_argument("--project", type=checked("project name", PROJECT),
                        help="add a read-only check of your project results directory")
    args = parser.parse_args(argv)
    if args.config:
        args.config = args.config.expanduser().resolve()
        if not args.config.is_file():
            parser.error("configuration file not found")
    if "@" in args.target:
        explicit_user = args.target.split("@")[0]
        if args.expect_user and args.expect_user != explicit_user:
            parser.error("--target and --expect-user disagree")
        args.expect_user = explicit_user
    return args


def command(args, executable):
    cmd = [executable, "-T"]
    if args.config:
        cmd.extend(["-F", str(args.config)])
    for option in ("BatchMode=yes", "PreferredAuthentications=publickey",
                   "StrictHostKeyChecking=yes", "UpdateHostKeys=no",
                   "ForwardAgent=no", "ClearAllForwardings=yes",
                   "ControlMaster=no", "ControlPath=none", "PermitLocalCommand=no",
                   "ConnectTimeout=10", "ConnectionAttempts=1"):
        cmd.extend(["-o", option])
    # SSH combines the remote arguments into a shell command. All variable fields
    # were matched against strict, shell-safe patterns before reaching this point.
    cmd.extend([args.target, "bash", "--noprofile", "--norc", "-s", "--",
                args.expect_user or "-", args.project or "-"])
    return cmd


def main(argv):
    args = arguments(argv)
    ssh = shutil.which("ssh")
    if not ssh:
        print("OpenSSH client not found on PATH.", file=sys.stderr)
        return 2
    try:
        source = Path(__file__).with_name("check.sh").read_bytes().replace(b"\r\n", b"\n")
        result = subprocess.run(command(args, ssh), input=source, timeout=60)
    except subprocess.TimeoutExpired:
        print("Timed out. Check network access and SSH configuration.", file=sys.stderr)
        return 124
    except OSError as exc:
        print(f"Cannot start the check: {exc}", file=sys.stderr)
        return 2
    if result.returncode == 255:
        print("SSH failed. Verify the trusted host key, account, route and public key.", file=sys.stderr)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
