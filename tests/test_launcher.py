import subprocess
import signal
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

import run


class LauncherTests(unittest.TestCase):
    @unittest.skipUnless(hasattr(signal, "SIGBREAK"), "Windows console signal")
    def test_console_break_uses_normal_child_cleanup(self):
        child = Mock()
        child.poll.return_value = None
        original_handler = signal.getsignal(signal.SIGBREAK)

        def interrupt(_delay):
            signal.getsignal(signal.SIGBREAK)(signal.SIGBREAK, None)

        with (
            patch.object(run, "SERVICES", [("synthetic", ["synthetic"], Path.cwd())]),
            patch("run.subprocess.Popen", return_value=child),
            patch("run.time.sleep", side_effect=interrupt),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(run.main(), 0)
        child.send_signal.assert_called_once_with(signal.CTRL_BREAK_EVENT)
        child.wait.assert_called_once()
        self.assertEqual(signal.getsignal(signal.SIGBREAK), original_handler)

    def test_failed_child_returns_nonzero_and_stops_sibling(self):
        failed = Mock(returncode=3)
        failed.poll.return_value = 3
        sibling = Mock(returncode=0)
        sibling.poll.return_value = None
        children = [failed, sibling]
        services = [(name, ["synthetic"], Path.cwd()) for name in ("first", "second")]
        with (
            patch.object(run, "SERVICES", services),
            patch("run.subprocess.Popen", side_effect=children),
            patch.object(subprocess, "CREATE_NEW_PROCESS_GROUP", 1, create=True),
            patch.object(run.signal, "CTRL_BREAK_EVENT", 123, create=True),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(run.main(), 1)
        sibling.send_signal.assert_called_once_with(123)
        for child in children:
            child.wait.assert_called_once()
