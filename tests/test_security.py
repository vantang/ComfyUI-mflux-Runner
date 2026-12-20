"""Safety and interruption checks. Workers use tiny fixtures only."""

import os
import socket
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import runner
import worker
from engine import REGISTRY


class WorkerGuards(unittest.TestCase):
    def test_offline_policy_without_opening_sockets(self):
        for event in ("urllib.Request", "socket.getaddrinfo"):
            with self.assertRaisesRegex(RuntimeError, "Local inference"):
                worker.offline(event, ())
        for family in (socket.AF_INET, socket.AF_INET6):
            with self.assertRaisesRegex(RuntimeError, "Local inference"):
                worker.offline("socket.connect", (SimpleNamespace(family=family), None))
        worker.offline("socket.connect", (SimpleNamespace(family=socket.AF_UNIX), None))

    def test_cli_contract_and_untrusted_prompt(self):
        prompt = '--low-ram --output /tmp/file\n"$(echo hello)"; $HOME'
        job = dict(
            model="/local/model", adapters=[("/local/a b.safetensors", 1.0)],
            base_model="flux2-klein-4b", bits=8,
            task="generate", seed=1, prompt=prompt, images=[], steps=4, width=1024, height=1024,
        )
        _, argv = REGISTRY.invocation(job)
        self.assertEqual(argv[argv.index("--output") + 1], "out.png")
        self.assertIn("--prompt=" + prompt, argv)
        self.assertIn("--no-bake-lora", argv)
        for key, value in {"--model": job["model"], "--lora": job["adapters"][0][0],
                           "--guidance": "1.0", "--quantize": "8",
                           "--mlx-cache-limit-gb": "2.5"}.items():
            self.assertEqual(argv[argv.index(key) + 1], value)
        self.assertNotIn("--low-ram", argv)
        self.assertNotIn("--lora", REGISTRY.invocation(dict(job, adapters=[]))[1])
        job["adapters"].append(("/local/b.safetensors", -0.3))
        _, argv = REGISTRY.invocation(job)
        self.assertEqual(argv[-7:], ["--lora", "/local/a b.safetensors", "1.0",
                                    "--lora", "/local/b.safetensors", "-0.3", "--no-bake-lora"])

    def test_fixed_process_boundary(self):
        with patch.object(runner.subprocess, "Popen") as popen:
            runner._launch(Path.cwd(), sys.stdout)
        args, options = popen.call_args
        self.assertEqual(args, ([sys.executable, "-I", "-B", str(runner.WORKER)],))
        self.assertFalse(options["shell"])
        self.assertTrue(options["close_fds"] and options["start_new_session"])
        self.assertEqual(options["stdin"], runner.subprocess.DEVNULL)
        self.assertEqual(options["env"]["HF_HUB_OFFLINE"], "1")
        self.assertEqual(options["env"]["TRANSFORMERS_OFFLINE"], "1")
        self.assertEqual(options["env"]["TORCH_FORCE_WEIGHTS_ONLY_LOAD"], "1")
        for key, path in (("HF_HUB_CACHE", "hub"), ("HF_HOME", "hf"), ("MFLUX_CACHE_DIR", "mflux-cache"),
                          ("MPLCONFIGDIR", "matplotlib")):
            self.assertEqual(Path(options["env"][key]), Path.cwd() / path)


class Isolation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.script = self.root / "worker with spaces.py"
        for obj, key, value in [(runner, "WORKER", self.script), (tempfile, "tempdir", tmp.name)]:
            ctx = patch.object(obj, key, value)
            ctx.start()
            self.addCleanup(ctx.stop)

    def tearDown(self):
        self.assertEqual(list(self.root.glob("mflux-runner-*")), [])

    def run_mock(self, **kwargs):
        return runner.run({"prompt": "$(echo secret)\n--help", "steps": 4},
                          kwargs.get("check", lambda: None), kwargs.get("progress", lambda _: None))

    def test_private_job_and_filtered_env(self):
        self.script.write_text("""
import os, sys, json
from pathlib import Path
from PIL import Image
assert sys.flags.isolated and sys.flags.dont_write_bytecode
assert len(sys.argv) == 1
assert not any(k in os.environ for k in ('HF_TOKEN', 'PYTHONPATH', 'FAKE_SECRET'))
assert Path.cwd().stat().st_mode & 0o077 == 0
assert Path(os.environ['TMPDIR']).resolve() == Path.cwd()
assert os.getpid() == os.getpgrp()
assert json.load(open('job.json'))['prompt'].startswith('$(echo secret)')
Image.new('RGB',(2,2)).save('out.png')
""")
        with patch.dict(os.environ, {"HF_TOKEN": "fake", "FAKE_SECRET": "test", "PYTHONPATH": "."}):
            self.assertEqual(self.run_mock().size, (2, 2))

    def test_failed_worker_does_not_echo_logs_or_job(self):
        self.script.write_text("print('example private prompt')\nraise SystemExit(72)")
        with self.assertRaisesRegex(RuntimeError, "MLX or mflux") as error:
            self.run_mock()
        self.assertNotIn("private prompt", str(error.exception))
        self.assertNotIn(str(self.root), str(error.exception))
        self.script.write_text("open('out.png','w').write('not an image')")
        with self.assertRaisesRegex(RuntimeError, "unreadable PNG"):
            self.run_mock()

    def test_waiting_task_can_cancel_before_start(self):
        def cancel():
            raise InterruptedError

        with runner._slot, patch.object(runner, "_launch") as launch:
            with self.assertRaises(InterruptedError):
                self.run_mock(check=cancel)
            launch.assert_not_called()

    def test_darwin_exit_race_does_not_hide_cancellation(self):
        # A dead but unreaped group leader may return EPERM before waitpid.
        for signals in ([PermissionError(), ProcessLookupError()],
                        [None, PermissionError(), ProcessLookupError()]):
            proc = Mock(pid=123, poll=Mock(return_value=0), wait=Mock(return_value=0))
            with patch.object(runner.sys, "platform", "darwin"), patch.object(
                runner.os, "killpg", side_effect=signals
            ) as send:
                runner.stop(proc)
            proc.wait.assert_called()
            self.assertEqual(send.call_args.args, (proc.pid, 0))

    def test_darwin_keeps_real_group_permission_errors(self):
        for waiting, probe in ((False, None), (False, PermissionError()), (True, None)):
            proc = Mock(pid=123)
            if waiting:
                proc.wait.side_effect = runner.subprocess.TimeoutExpired("worker", 0.1)
            with patch.object(runner.sys, "platform", "darwin"), patch.object(
                runner.os, "killpg", side_effect=[PermissionError(), probe]
            ), self.assertRaises(PermissionError):
                runner.stop(proc)

    def test_log_progress_is_bounded(self):
        log = self.root / "log"
        log.write_bytes(b"4/4 [stale]" + b"A" * 8192 + b" 999/999 [noise] 3/4 [valid] 2/4 [old]")
        self.assertEqual(runner._step(log, 4), 3)

    def test_cancel_terminates_private_group(self):
        self.script.write_text("""
import os, signal, time
from pathlib import Path
child = os.fork()
if child == 0:
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    Path('../helper').write_text(str(os.getpid()))
time.sleep(15)
""")
        helper = self.root / "helper"
        deadline = time.monotonic() + 8

        def cancel():
            if helper.exists() or time.monotonic() > deadline:
                raise InterruptedError

        with self.assertRaises(InterruptedError):
            self.run_mock(check=cancel)
        pid = int(helper.read_text())
        # An adopted child may remain a zombie briefly while init reaps it.
        for _ in range(50):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            if sys.platform == "linux":
                status = Path(f"/proc/{pid}/stat")
                if not status.exists() or ") Z " in status.read_text():
                    break
            time.sleep(0.02)
        else:
            self.fail("Worker helper remained active")
