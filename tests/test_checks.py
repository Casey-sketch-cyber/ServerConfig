"""Offline checks for the SSH client and training example. No account required."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lab_check", ROOT / "scripts" / "check.py")
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)


class ClientTests(unittest.TestCase):
    def setUp(self):
        # Never resolve or invoke a real SSH executable, even for invalid input.
        which = patch.object(check.shutil, "which", return_value="fake-ssh")
        run = patch.object(check.subprocess, "run", autospec=True)
        self.which = which.start()
        self.addCleanup(which.stop)
        self.run = run.start()
        self.addCleanup(run.stop)
        self.run.return_value.returncode = 0
        self.errors = io.StringIO()
        capture = contextlib.redirect_stderr(self.errors)
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)

    def test_default_command_and_bundled_input(self):
        source = (ROOT / "scripts" / "check.sh").read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(check.main([]), 0)
        self.which.assert_called_once_with("ssh")
        self.run.assert_called_once()
        argv = self.run.call_args.args[0]
        self.assertEqual(argv[:2], ["fake-ssh", "-T"])
        self.assertEqual(argv[-8:], ["lab-gpu", "bash", "--noprofile", "--norc",
                                     "-s", "--", "-", "-"])
        options = {argv[i + 1] for i, arg in enumerate(argv) if arg == "-o"}
        self.assertTrue({
            "BatchMode=yes", "PreferredAuthentications=publickey",
            "StrictHostKeyChecking=yes", "UpdateHostKeys=no", "ForwardAgent=no",
            "ClearAllForwardings=yes", "ControlMaster=no", "ControlPath=none",
            "PermitLocalCommand=no", "ConnectTimeout=10", "ConnectionAttempts=1",
        }.issubset(options))
        self.assertEqual(self.run.call_args.kwargs, {"input": source, "timeout": 60})

    def test_explicit_target_config_and_crlf(self):
        config = Path(__file__).resolve()  # Only file existence matters for the mock.
        with patch.object(Path, "read_bytes", return_value=b"first\r\nsecond\r\n"):
            rc = check.main(["--target", "demo@gpu.example", "--config", str(config),
                             "--project", "storm-2.4"])
        self.assertEqual(rc, 0)
        argv = self.run.call_args.args[0]
        self.assertEqual(argv[2:4], ["-F", str(config)])
        self.assertEqual(argv[-8], "demo@gpu.example")
        self.assertEqual(argv[-2:], ["demo", "storm-2.4"])
        self.assertEqual(self.run.call_args.kwargs["input"], b"first\nsecond\n")

    def test_expect_user_with_alias(self):
        self.assertEqual(check.main(["--target", "gpu", "--expect-user", "demo"]), 0)
        self.assertEqual(self.run.call_args.args[0][-2:], ["demo", "-"])

    def test_reject_untrusted_arguments_before_connecting(self):
        cases = [
            ["--target=-oProxyCommand=bad"], ["--target", "demo@host@other"],
            ["--target", "gpu;echo bad"], ["--target", "gpu\nanother"],
            ["--target", "demo@gpu", "--expect-user", "other"],
            ["--expect-user", "$(whoami)"], ["--expect-user", "a" * 33],
            ["--project", "../other"], ["--project", "a b"],
            ["--project", "a|echo"], ["--project", "a" * 65],
            ["--config", str(ROOT)], ["--config", str(ROOT / "missing.invalid")],
        ]
        for args in cases:
            with self.subTest(args=args), self.assertRaises(SystemExit) as exc:
                check.main(args)
            self.assertEqual(exc.exception.code, 2)
        self.which.assert_not_called()
        self.run.assert_not_called()

    def test_missing_client(self):
        self.which.return_value = None
        self.assertEqual(check.main([]), 2)
        self.assertIn("OpenSSH", self.errors.getvalue())
        self.run.assert_not_called()

    def test_subprocess_errors(self):
        self.run.side_effect = subprocess.TimeoutExpired("fake-ssh", 60)
        self.assertEqual(check.main([]), 124)
        self.assertIn("Timed out", self.errors.getvalue())
        self.run.side_effect = OSError("offline test")
        self.assertEqual(check.main([]), 2)
        self.assertIn("offline test", self.errors.getvalue())

    def test_status_propagation(self):
        for status in (10, 11, 12, 13, 14, 255):
            with self.subTest(status=status):
                self.run.return_value.returncode = status
                self.assertEqual(check.main([]), status)
        self.assertIn("SSH failed", self.errors.getvalue())


def find_bash():
    if os.name == "nt":
        for base in ("ProgramW6432", "ProgramFiles", "LOCALAPPDATA"):
            if base in os.environ:
                prefix = Path(os.environ[base])
                if base == "LOCALAPPDATA":
                    prefix = prefix / "Programs"
                candidate = prefix / "Git" / "bin" / "bash.exe"
                if candidate.is_file():
                    return str(candidate)
        return None
    return shutil.which("bash")


BASH = find_bash()


@unittest.skipUnless(BASH, "requires Bash or Git for Windows")
class ShellTests(unittest.TestCase):
    sample = ["1", "storm", "weather", "v2", "my-env", "src/train.py"]

    def bash(self, *args, source=""):
        clean = {k: v for k, v in os.environ.items()
                 if k not in {"BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS"}
                 and not k.startswith("BASH_FUNC_")}
        return subprocess.run([BASH, "--noprofile", "--norc", *args],
                              cwd=ROOT, env=clean, input=source, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=10)

    def test_syntax(self):
        for script in ("scripts/check.sh", "examples/train.sh"):
            with self.subTest(script=script):
                result = self.bash("-n", script)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_account_gate_precedes_storage(self):
        # Stop before touching real lab paths. HOME is a fictional path.
        prefix = ("HOME=/home/demo\nid() { echo demo; }\n"
                  "lab-check() { echo storage-probe >&2; return 1; }\n")
        body = (ROOT / "scripts" / "check.sh").read_text(encoding="utf-8")
        mismatch = self.bash("-s", "--", "other", "-", source=prefix + body)
        self.assertEqual(mismatch.returncode, 10, mismatch.stderr)
        self.assertNotIn("storage-probe", mismatch.stderr)
        failure = self.bash("-s", "--", "demo", "-", source=prefix + body)
        self.assertEqual(failure.returncode, 11, failure.stderr)
        self.assertIn("storage-probe", failure.stderr)

    def test_preview(self):
        result = self.bash("examples/train.sh", *self.sample)
        self.assertEqual(result.returncode, 0, result.stderr)
        for value in ("/srv/fast/datasets/weather/v2", "/mnt/lab/datasets/weather/v2",
                      "/mnt/lab/projects/storm/$USER/run-", "my-env", "src/train.py"):
            self.assertIn(value, result.stdout)

    def test_invalid_training_arguments(self):
        self.assertEqual(self.bash("examples/train.sh").returncode, 2)
        for position, value in ((0, "2"), (1, ".."), (2, "/abs"), (3, "v1;bad"),
                                (4, "base"), (4, "root"), (5, "../script.py"),
                                (5, "src/../file.py"), (5, "x.sh")):
            with self.subTest(position=position, value=value):
                args = self.sample.copy()
                args[position] = value
                self.assertNotEqual(self.bash("examples/train.sh", *args).returncode, 0)


if __name__ == "__main__":
    unittest.main()
