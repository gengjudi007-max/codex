import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest import mock

from codex import desktop_app


class DesktopRuntimeReadinessTests(unittest.TestCase):
    def test_wait_for_server_returns_after_socket_accepts_connection(self):
        connection = mock.Mock()
        with mock.patch.object(
            desktop_app.socket, "create_connection", side_effect=[OSError("starting"), connection]
        ), mock.patch.object(desktop_app.time, "sleep"):
            desktop_app.wait_for_server("127.0.0.1", 8000, timeout=1)
        connection.close.assert_called_once_with()

    def test_wait_for_server_fails_after_timeout(self):
        # The implementation reads monotonic time for the deadline, socket timeout,
        # and final deadline check. Keep the fake clock stable until that final check.
        with mock.patch.object(
            desktop_app.socket, "create_connection", side_effect=OSError("connection refused")
        ), mock.patch.object(desktop_app.time, "monotonic", side_effect=[0.0, 0.0, 2.0]):
            with self.assertRaisesRegex(RuntimeError, "did not become ready"):
                desktop_app.wait_for_server("127.0.0.1", 8000, timeout=1)

    def test_local_directories_are_created_under_app_data_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "NewsroomOS"
            with mock.patch.object(desktop_app, "app_data_dir", return_value=root):
                result = desktop_app.ensure_local_dirs()
            self.assertEqual(Path(result["root"]), root)
            for name in ("data", "logs", "cache", "exports"):
                self.assertTrue((root / name).is_dir())

    def test_dashboard_opens_only_after_api_is_ready(self):
        events = []
        thread = mock.Mock()
        with ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(desktop_app, "ensure_local_dirs", return_value={"root": "/tmp/newsroom"})
            )
            stack.enter_context(mock.patch.object(desktop_app.threading, "Thread", return_value=thread))
            stack.enter_context(
                mock.patch.object(
                    desktop_app, "wait_for_server", side_effect=lambda *_args: events.append("ready")
                )
            )
            stack.enter_context(
                mock.patch.object(
                    desktop_app.webbrowser, "open", side_effect=lambda _url: events.append("browser")
                )
            )
            stack.enter_context(
                mock.patch.dict(desktop_app.os.environ, {"NEWSROOM_OS_PORT": "8123"})
            )
            desktop_app.launch_desktop()
        self.assertEqual(events, ["ready", "browser"])
        thread.start.assert_called_once_with()
        thread.join.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
