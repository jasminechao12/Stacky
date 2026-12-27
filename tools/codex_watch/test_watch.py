import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from watch import Monitor, sessions


class WatchTest(unittest.TestCase):
    def call(self, call, name=None):
        payload = {"call_id": call, "type": "function_call_output"}
        if name:
            payload.update(type="function_call", name=name, arguments="private prompt")
        with self.path.open("a") as f:
            print(json.dumps({"type": "response_item", "payload": payload}), file=f)

    def test_input_and_completion(self):
        self.append("task_started")
        self.assertEqual(self.scan(), "Working")
        self.call("one", "request_user_input")
        self.assertEqual(self.scan(), "Needs you")
        first = self.monitor.ask_sequence
        self.assertGreater(first, 0)
        self.call("unrelated", "exec_command")
        self.call("unrelated")
        self.assertEqual(self.scan(), "Needs you")
        self.assertEqual(self.monitor.ask_sequence, first)
        self.call("one")
        self.assertEqual(self.scan(), "Working")
        self.call("two", "request_permissions")
        self.assertEqual(self.scan(), "Needs you")
        self.assertGreater(self.monitor.ask_sequence, first)
        self.append("task_complete")
        self.assertEqual(self.scan(), "Done")
        self.assertFalse(self.monitor.waiting)
        self.assertGreater(self.monitor.sequence, 0)

    def test_answered_before_poll_and_aborted(self):
        self.append("task_started")
        self.call("one", "request_user_input")
        self.call("one")
        self.assertEqual(self.scan(), "Working")
        self.assertEqual(self.monitor.ask_sequence, 0)
        self.call("two", "request_user_input")
        self.append("turn_aborted")
        self.assertEqual(self.scan(), "Stopped")
        self.assertEqual(self.monitor.sequence, 0)

    def test_permission_hook_is_scoped_to_turn(self):
        from approval_hook import record
        self.monitor = Monitor(self.home)
        directory = self.home / "stacky-requests"
        event = dict(session_id="abc", hook_event_name="PermissionRequest",
                     turn_id="a", tool_input="private command")
        self.append("task_started")
        record(directory, event)
        self.assertEqual((directory / "abc").read_text(), "a")
        self.assertEqual(self.scan(), "Needs you")
        record(directory, dict(event, hook_event_name="PostToolUse"))
        self.assertEqual(self.scan(), "Working")
        record(directory, event)
        self.append("task_started", "b")
        self.assertEqual(self.scan(), "Working")
        self.append("task_complete", "b")
        self.assertEqual(self.scan(), "Done")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "rollout.jsonl"
        self.path.touch()
        self.threads = [("abc", "Build docs", str(self.path))]
        self.monitor = Monitor()

    def append(self, event, turn="a"):
        with self.path.open("a") as f:
            print(json.dumps({"type": "event_msg", "payload": {
                "type": event, "turn_id": turn, "message": "private text"}}), file=f)

    def scan(self):
        return self.monitor.scan(self.threads, 0)[0][1]

    def test_resume_and_complete_once(self):
        self.append("task_complete")
        self.assertEqual(self.scan(), "Done")
        self.assertEqual(self.monitor.sequence, 0)
        self.append("task_started", "b")
        self.append("task_complete", "a")
        self.assertEqual(self.scan(), "Working")
        self.append("task_complete", "b")
        self.assertEqual(self.scan(), "Done")
        seq = self.monitor.sequence
        self.assertGreater(seq, 0)
        self.append("turn_complete", "b")
        self.scan()
        self.assertEqual(self.monitor.sequence, seq)
        self.assertEqual(self.monitor.alert, "Build docs")

    def test_partial_and_stopped(self):
        self.path.write_bytes(b'{"type":"event_msg","payload":')
        self.assertEqual(self.scan(), "Unknown")
        with self.path.open("ab") as f:
            f.write(b'{"type":"turn_started"}}\n')
        self.assertEqual(self.scan(), "Working")
        os.utime(self.path, (1, 1))
        self.assertEqual(self.scan(), "Quiet")
        self.append("turn_aborted")
        self.assertEqual(self.scan(), "Stopped")
        self.assertEqual(self.monitor.sequence, 0)

    def test_full_list_and_privacy(self):
        threads = [(str(i), f"Session {i}", str(self.path)) for i in range(15)]
        self.append("task_started")
        self.monitor.scan(threads, 0)
        self.append("task_complete")
        rows = self.monitor.scan(threads, 1)

        for i in range(4):
            packet = self.monitor.packet(rows, "012345", i * 6 + 1)
            self.assertNotIn(b"private text", packet)
            self.assertNotIn(bytes(self.path), packet)
            self.assertLess(len(packet), 6144)
            data = json.loads(packet)
            self.assertNotIn("page", data)
            self.assertEqual(bool(data["done"]), i < 2)
            self.assertEqual(list(map(tuple, data["rows"])), rows)

    def test_recent_and_pinned(self):
        db = sqlite3.connect(self.home / "state_5.sqlite")
        db.execute("CREATE TABLE threads(id, title, rollout_path, archived, source, updated_at)")
        for i in range(20):
            db.execute("INSERT INTO threads VALUES(?,?,?,?,?,?)",
                       (str(i), f"test {i}", str(self.path), i == 19,
                        "subagent" if i == 18 else "cli", i))
        db.execute("ALTER TABLE threads ADD COLUMN updated_at_ms INTEGER")
        db.execute("UPDATE threads SET updated_at_ms=19000 WHERE id='17'")
        db.commit()
        db.close()
        (self.home / "session_index.jsonl").write_text(
            '{"id":"17","thread_name":"old"}\n{"id":"17","thread_name":"Latest"}\n{')
        recent = sessions(self.home, [], 15)
        self.assertEqual(len(recent), 15)
        self.assertEqual(recent[0][0], "17")
        self.assertEqual(recent[0][1], "Latest")
        with sqlite3.connect(self.home / "state_5.sqlite") as conn:
            conn.execute("UPDATE threads SET updated_at_ms=20000 WHERE id='1'")
        self.assertEqual(sessions(self.home, [], 15)[0][0], "1")
        self.assertEqual([r[0] for r in sessions(self.home, ["1", "19"], 15)], ["1"])
