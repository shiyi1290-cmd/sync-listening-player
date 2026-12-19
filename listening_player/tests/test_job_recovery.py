"""Task discovery and abandoned uploads. All files belong to a temporary library."""
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from listening_player import server


class JobRecovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        dirs = {name.upper() + "_DIR": base / name for name in ("jobs", "uploads", "data", "subtitles", "raw")}
        for d in dirs.values():
            d.mkdir()
        env = patch.multiple(server, **dirs, PLAYER_DIR=base, PROJECTS_FILE=base / "projects.json")
        env.start()
        self.addCleanup(env.stop)
        self.jobs = server.JobManager()
        self.jid = "job_20261219_120000_aabbccddeeff"
        self.sid = self.jid.replace("job_", "custom_")
        self.status = server.JOBS_DIR / (self.jid + ".json")
        self.audio = server.UPLOADS_DIR / (self.sid + ".wav")
        self.q = server.JOBS_DIR / (self.jid + "_questions_file.json")
        self.audio.write_bytes(b"original recording")
        self.q.write_bytes(b'[{"options":["yes","no"]}]')
        server.atomic_write_json(server.PROJECTS_FILE, {
            "projects": [{"id": "proj_abc", "name": "Test"}],
            "assignments": {self.sid: "proj_abc", "custom_other": "proj_abc"}})

    def assignment(self):
        return json.loads(server.PROJECTS_FILE.read_text(encoding="utf8"))["assignments"]

    def submit(self, fill=False):
        return self.jobs.submit(job_id=self.jid, set_id=self.sid, title="Example", source_filename="orig.wav",
                                audio_path=self.audio, audio_rel="uploads/" + self.audio.name,
                                translate_mode="local" if fill else "none", fill_missing=fill,
                                project_id="proj_abc", questions_file=None if fill else self.q)

    def queue(self, fill=False):
        # Hold a task in the queue, then release the owner's handle as on server exit.
        with patch.object(self.jobs, "_ensure_worker"):
            self.submit(fill)
        task = self.jobs._queue.get_nowait()
        lease = task.get("lease")
        if lease:
            self.addCleanup(lease.close)
        return lease

    def abandon(self, fill=False):
        lease = self.queue(fill)
        if lease:
            lease.close()
        return server.JobManager()

    def test_list_and_detail_exclude_json_attachments_and_malformed_records(self):
        valid = dict(job_id="job_20251201_181212_ab12", set_id="custom_abc", status="done")
        server.atomic_write_json(server.JOBS_DIR / (valid["job_id"] + ".json"), valid)
        for value in ([{"options": ["one", "two"]}], {"1": {"options": ["one", "two"]}},
                      dict(valid, job_id=self.q.stem)):
            with self.subTest(value=value):
                server.atomic_write_json(self.q, value)
                self.assertIsNone(self.jobs.get_job(self.q.stem))
                self.assertEqual(self.jobs.list_jobs(), [valid])
        for bad in (None, [], {"1": {}}, dict(valid, job_id="job_mismatch"),
                    dict(valid, job_id=self.jid, status={}), dict(valid, job_id=self.jid, created_at=[])):
            with self.subTest(bad=bad):
                server.atomic_write_json(self.status, bad)
                self.assertIsNone(self.jobs.get_job(self.jid))
                self.assertEqual(self.jobs.list_jobs(), [valid])
        self.assertEqual(self.jobs.get_job(valid["job_id"]), valid)

    def test_another_server_cannot_interrupt_the_queue_owner(self):
        self.queue()
        other = server.JobManager()
        self.assertEqual(other.get_job(self.jid)["status"], "queued")
        self.assertTrue(other.is_set_busy(self.sid))
        self.assertEqual([j["job_id"] for j in other.list_jobs()], [self.jid])
        self.assertTrue(self.q.exists())
        self.assertEqual(self.audio.read_bytes(), b"original recording")
        self.assertEqual(self.assignment()[self.sid], "proj_abc")

    def prepare_fill(self):
        data = server.DATA_DIR / (self.sid + ".json")
        server.atomic_write_json(data, dict(set_id=self.sid, audio_rel="uploads/" + self.audio.name,
                                            source_lang="en", target_lang="zh",
                                            segments=[dict(id=1, en="Hello.", zh="")]))
        model = patch.object(server, "inspect_local_translation_model", return_value={"ok": True, "path": "local"})
        model.start()
        self.addCleanup(model.stop)
        return data

    def test_peer_cannot_submit_or_edit_during_fill(self):
        data = self.prepare_fill()
        saved = data.read_bytes()
        peer = server.JobManager()
        with patch.object(server.JobManager, "_ensure_worker"), patch.object(server, "JOB_MANAGER", peer):
            code, job = self.jobs.submit_fill(self.sid)
            self.assertEqual(code, 202)
            lease = self.jobs._queue.get_nowait()["lease"]
            self.addCleanup(lease.close)
            self.assertEqual(peer.get_job(job["job_id"])["status"], "queued")
            self.assertTrue(peer.is_set_busy(self.sid))
            self.assertFalse(peer.is_set_busy("custom_other"))
            self.assertEqual(peer.submit_fill(self.sid)[0], 409)
            self.assertEqual(server.delete_set_by_id(self.sid)[0], 409)
            handler = Mock()
            for clear in (False, True):
                server.CET6ListeningHandler._handle_questions(handler, self.sid, clear=clear)
                self.assertEqual(handler._send_error_json.call_args.args[0], 409)
                handler.reset_mock()
            with patch.object(server.subprocess, "run") as run:
                server.CET6ListeningHandler._handle_boundaries(handler, self.sid, True)
                self.assertEqual(handler._send_error_json.call_args.args[0], 409)
                run.assert_not_called()
            self.assertEqual(data.read_bytes(), saved)
            self.assertEqual(self.audio.read_bytes(), b"original recording")
            lease.close()  # Simulate an abrupt owner exit, leaving its .lock on disk.
            self.assertEqual(peer.get_job(job["job_id"])["status"], "error")
            self.assertFalse(peer.is_set_busy(self.sid))
            self.assertFalse(list(server.JOBS_DIR.glob("*.lock")))
            self.assertEqual(peer.submit_fill(self.sid)[0], 202)
            server._release_job(peer._queue.get_nowait()["lease"])

    def test_invalid_fill_and_failed_status_write_release_the_track(self):
        self.assertEqual(self.jobs.submit_fill(self.sid)[0], 404)
        self.prepare_fill()
        with patch.object(self.jobs, "_ensure_worker"), patch.object(server, "atomic_write_json", side_effect=OSError):
            with self.assertRaises(OSError):
                self.jobs.submit_fill(self.sid)
        self.assertFalse(server.JobManager().is_set_busy(self.sid))
        self.assertFalse(list(server.JOBS_DIR.glob("*.lock")))

    def test_recover_only_the_unstarted_upload_once(self):
        other = self.abandon()
        unrelated = self.audio.with_suffix(".mp3")
        unrelated.write_bytes(b"keep")
        foreign = self.status.with_name(self.jid + "_second.json")
        server.atomic_write_json(foreign, dict(job_id=foreign.stem, set_id="custom_other", status="done"))
        self.assertEqual(other.get_job(self.jid)["status"], "error")
        self.assertFalse(self.audio.exists())
        self.assertFalse(self.q.exists())
        self.assertEqual(self.assignment(), {"custom_other": "proj_abc"})
        self.assertEqual(unrelated.read_bytes(), b"keep")
        self.assertEqual(other.get_job(foreign.stem)["status"], "done")
        self.audio.write_bytes(b"new")
        other.list_jobs()
        self.assertEqual(self.audio.read_bytes(), b"new")

    def test_previous_versions_and_running_tasks_do_not_own_deletion(self):
        for state in ("running", "queued"):
            server.atomic_write_json(self.status, dict(job_id=self.jid, set_id=self.sid, status=state,
                                                       stage=state, source_filename="orig.wav"))
            self.assertEqual(self.jobs.get_job(self.jid)["status"], "error")
            self.assertEqual(self.audio.read_bytes(), b"original recording")
            self.assertIn(self.sid, self.assignment())

    def test_existing_track_wins_over_abandoned_queue(self):
        other = self.abandon()
        server.atomic_write_json(server.DATA_DIR / (self.sid + ".json"), {"set_id": self.sid})
        self.assertEqual(other.get_job(self.jid)["status"], "error")
        self.assertTrue(self.audio.exists())
        self.assertIn(self.sid, self.assignment())

    def test_replacement_recording_is_not_owned_by_the_interrupted_upload(self):
        other = self.abandon()
        self.audio.write_bytes(b"replacement recording")
        self.assertEqual(other.get_job(self.jid)["status"], "error")
        self.assertEqual(self.audio.read_bytes(), b"replacement recording")
        self.assertIn(self.sid, self.assignment())

    def test_abandoned_fill_is_not_an_import(self):
        other = self.abandon(fill=True)
        self.assertEqual(other.get_job(self.jid)["status"], "error")
        self.assertTrue(self.audio.exists())
        self.assertIn(self.sid, self.assignment())

    def test_mark_started_before_launch_and_protect_another_servers_worker(self):
        entered, release = threading.Event(), threading.Event()

        def run(*args, **kw):
            entered.set()
            release.wait(5)
            data = json.loads(self.status.read_text(encoding="utf8"))
            server.atomic_write_json(server.DATA_DIR / (self.sid + ".json"), {"set_id": self.sid})
            server.atomic_write_json(self.status, {**data, "status": "done"})
            return CompletedProcess(args, 0)

        with patch.object(server.subprocess, "run", side_effect=run):
            try:
                self.submit()
                self.assertTrue(entered.wait(3))
                self.assertEqual(json.loads(self.status.read_text(encoding="utf8"))["status"], "running")
                other = server.JobManager()
                self.assertEqual(other.get_job(self.jid)["status"], "running")
                self.assertTrue(self.audio.exists() and self.q.exists())
            finally:
                release.set()
                self.jobs._queue.join()
        self.assertEqual(self.jobs.get_job(self.jid)["status"], "done")
        self.assertFalse(self.status.with_suffix(".lock").exists())
