"""Exercise local-only fill admission, serialization and non-destructive failure."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import threading
import unittest
from unittest.mock import patch

from listening_player import server


class FillJobs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        dirs = {k.upper() + "_DIR": root / k for k in ("jobs", "uploads", "data", "subtitles", "models")}
        for d in dirs.values():
            d.mkdir()
        model = dirs["MODELS_DIR"] / "local"
        model.mkdir()
        for filename in ("config.json", "model.safetensors", "tokenizer.json"):
            (model / filename).write_bytes(b"{}")
        self.manager = server.JobManager()
        mock = patch.multiple(server, **dirs, DEFAULT_LOCAL_TRANSLATION_MODEL=model,
                              PLAYER_DIR=root, PROJECTS_FILE=root / "projects.json", JOB_MANAGER=self.manager)
        mock.start()
        self.addCleanup(mock.stop)
        self.path = dirs["DATA_DIR"] / "custom_abc.json"
        self.audio = dirs["UPLOADS_DIR"] / "custom_abc.wav"
        self.audio.write_bytes(b"sample")
        self.srt = dirs["SUBTITLES_DIR"] / "custom_abc.srt"
        self.srt.write_bytes(b"original")
        self.data = {"set_id": self.path.stem, "title": "测试", "audio_rel": "uploads/" + self.audio.name,
                     "source_lang": "en", "target_lang": "zh", "translate_mode": "openai",
                     "segments": [{"en": "One.", "zh": "一。"}, {"en": "Two.", "zh": "  "}]}
        server.atomic_write_json(self.path, self.data)
        server.atomic_write_json(server.PROJECTS_FILE, {"assignments": {self.path.stem: "proj_abc"}})
        self.http, self.port = server.create_server("127.0.0.1", 0)
        self.addCleanup(self.http.server_close)
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": .02}, daemon=True).start()
        self.addCleanup(self.http.shutdown)

    def request(self, path="/api/sets/custom_abc/fill-translations", method="POST", body=b""):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.request(method, path, body)
            r = conn.getresponse()
            return r.status, json.loads(r.read())
        finally:
            conn.close()

    def test_rejected_requests_leave_files_and_queue_untouched(self):
        for sid, expected in [("bad", 400), ("2026-06_set1", 403), ("custom_nonexistent", 404)]:
            self.assertEqual(self.request(f"/api/sets/{sid}/fill-translations")[0], expected)
        self.assertEqual(self.request(body=b"{}")[0], 400)
        for fields, code in [
            ({"target_lang": "en"}, 400), ({"source_lang": "unknown"}, 400),
            ({"audio_rel": "uploads/absent.wav"}, 404),
            ({"segments": [{"en": "hi", "zh": "你好"}, {"en": "  ", "zh": ""}]}, 400),
            ({"segments": [None]}, 400), ({"set_id": "custom_xyz"}, 400),
        ]:
            with self.subTest(fields=fields):
                server.atomic_write_json(self.path, {**self.data, **fields})
                self.assertEqual(self.request()[0], code)
        server.atomic_write_json(self.path, self.data)
        (server.DEFAULT_LOCAL_TRANSLATION_MODEL / "model.safetensors").unlink()
        self.assertEqual(self.request()[0], 400)
        self.assertEqual(self.manager.list_jobs(), [])
        self.assertEqual(self.audio.read_bytes(), b"sample")

    def test_only_one_worker_and_block_concurrent_writers(self):
        entered, release = threading.Event(), threading.Event()

        def execute(cmd, **kwargs):
            entered.set()
            release.wait(5)
            path = Path(cmd[cmd.index("--status-file") + 1])
            status = json.loads(path.read_text(encoding="utf8"))
            server.atomic_write_json(path, {**status, "status": "done", "stage": "done",
                                            "translated_count": 1, "missing_translations": 0})
            return CompletedProcess(cmd, 0)

        with patch.object(server.subprocess, "run", side_effect=execute) as run:
            try:
                with ThreadPoolExecutor(2) as pool:
                    replies = list(pool.map(lambda _: self.request(), range(2)))
                self.assertEqual(sorted(code for code, _ in replies), [202, 409])
                queued = next(job for code, job in replies if code == 202)
                self.assertEqual((queued["kind"], queued["set_id"]), ("fill", self.path.stem))
                self.assertTrue(entered.wait(3))
                path = "/api/jobs/" + queued["job_id"]
                self.assertEqual(self.request(path, "GET")[1]["kind"], "fill")
                self.assertEqual(self.request("/api/sets/custom_abc", "DELETE")[0], 409)
                self.assertEqual(self.request("/api/sets/custom_abc/questions", "DELETE")[0], 409)
                self.assertEqual(self.request("/api/sets/custom_abc/questions")[0], 409)
                self.assertEqual(self.request("/api/sets/custom_other/questions", "DELETE")[0], 404)
                self.assertEqual(self.request("/api/boundaries/custom_abc", "GET")[0], 409)
            finally:
                release.set()
                self.manager._queue.join()
            self.assertEqual(run.call_count, 1)
            cmd = run.call_args.args[0]
            self.assertIn("--fill-missing", cmd)
            self.assertEqual(cmd[cmd.index("--translate-mode")+1], "local")
            self.assertEqual(Path(cmd[cmd.index("--local-model-path")+1]), server.DEFAULT_LOCAL_TRANSLATION_MODEL.resolve())
            self.assertNotIn("--api-base", cmd)
            self.assertNotIn("IMPORT_API_KEY", run.call_args.kwargs["env"])
        final = self.request(path, "GET")[1]
        self.assertEqual((final["status"], final["translated_count"], final["missing_translations"]),
                         ("done", 1, 0))
        self.assertFalse(self.manager.is_set_busy(self.path.stem))

    def test_failed_fill_never_cleans_up_an_existing_recording(self):
        def fail(cmd, **kwargs):
            # Even if the track JSON disappears outside the app, the import
            # cleanup branch must never delete this user's audio/project/SRT.
            self.path.unlink()
            return CompletedProcess(cmd, 1, stderr="simulated worker failure")

        saved_projects = server.PROJECTS_FILE.read_bytes()
        with patch.object(server.subprocess, "run", side_effect=fail):
            code, job = self.request()
            self.assertEqual(code, 202)
            self.manager._queue.join()
        status = self.manager.get_job(job["job_id"])
        self.assertEqual((status["kind"], status["status"]), ("fill", "error"))
        self.assertEqual(self.audio.read_bytes(), b"sample")
        self.assertEqual(self.srt.read_bytes(), b"original")
        self.assertEqual(server.PROJECTS_FILE.read_bytes(), saved_projects)


if __name__ == "__main__":
    unittest.main()
