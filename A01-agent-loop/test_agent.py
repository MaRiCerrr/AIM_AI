"""Kiểm tra từng đường dừng bằng model giả, không gọi API. Chạy: python test_agent.py"""
import http.client
import io
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import chay_thu
import gemini
from agent import Limits, ModelError, Reply, run_agent
from tools import Workspace


def use(name, tokens=100, **args):
    call = {"id": "c1", "name": name, "arguments": args}
    return Reply("tool_use", [{"type": "function_call", **call}], [call], tokens=tokens)


def stop(reason, **more):
    return Reply(reason, [{"type": "model_output", "content": []}], **more)


FIXES = [use("edit_file", path="times.py", old="* 100", new="* 60"),
         use("edit_file", path="booking.py", old='<= to_minutes(b["end"]) and to_minutes(b["start"]) <=',
             new='< to_minutes(b["end"]) and to_minutes(b["start"]) <')]


class AgentTest(unittest.TestCase):
    def go(self, *replies, limits=None, clock=None):
        self.model = mock.Mock(side_effect=replies)
        with tempfile.TemporaryDirectory() as folder:
            self.space = Workspace(folder)
            more = {"clock": clock} if clock else {}
            return run_agent(self.model, self.space, "CI đỏ", limits, **more)

    def check(self, result, status, reason, turns):
        self.assertEqual((result["status"], result["reason"].split(":")[0], result["turns"]), (status, reason, turns))
        self.assertEqual(self.model.call_count, turns)

    def test_sua_xong_va_test_dat(self):
        result = self.go(*FIXES, stop("end_turn"))
        self.check(result, "done", "completed", 3)
        self.assertEqual(result["changed"], ["booking.py", "times.py"])

    def test_het_so_luot(self):
        result = self.go(FIXES[0], use("list_files"), limits=Limits(turns=2))
        self.check(result, "stopped", "max_turns", 2)
        self.assertEqual(result["changed"], ["times.py"])  # vẫn trả về phần đã làm

    def test_het_token(self):
        result = self.go(use("list_files", tokens=400), use("run_tests", tokens=400), limits=Limits(tokens=1000))
        self.check(result, "stopped", "token_budget", 2)
        self.assertLessEqual(result["tokens"], 1000)  # dừng trước khi vượt

    def test_het_gio(self):
        now = iter(range(0, 10_000, 10))
        result = self.go(*[use("list_files")] * 9, limits=Limits(seconds=45), clock=lambda: next(now))
        self.assertTrue(result["reason"].startswith("deadline"))

    def test_het_gio_trong_luc_goi_api(self):
        now = iter([0, 0, 0, 99, 99, 99])
        self.check(self.go(ModelError("quá giờ"), limits=Limits(seconds=45), clock=lambda: next(now)),
                   "stopped", "deadline", 1)

    def test_goi_lap_khi_du_an_chua_doi(self):
        self.check(self.go(*[use("run_tests")] * 3), "stopped", "no_progress", 3)

    def test_goi_qua_goi_lai_hai_tool(self):
        a, b = use("list_files"), use("run_tests")
        self.check(self.go(a, b, a, b, a), "stopped", "no_progress", 5)

    def test_chay_lai_test_sau_khi_sua_thi_khong_tinh_la_lap(self):
        run = use("run_tests")
        self.check(self.go(run, run, FIXES[0], run, FIXES[1], run, stop("end_turn")), "done", "completed", 7)

    def test_bao_xong_ma_test_chua_dat(self):
        result = self.go(stop("end_turn"), *FIXES, stop("end_turn"))
        self.check(result, "done", "completed", 4)
        self.assertEqual(result["trace"][0]["gate"], "CHƯA ĐẠT")
        self.check(self.go(*[stop("end_turn")] * 3), "escalated", "gate_failed", 3)

    def test_cau_tra_loi_bi_cat(self):
        cut = use("edit_file", path="times.py", old="* 100", new="* 6")
        cut.stop_reason = "max_tokens"
        result = self.go(cut, cut, limits=Limits(output_tokens=50))
        self.check(result, "escalated", "max_tokens", 2)
        self.assertEqual([c.args[2] for c in self.model.call_args_list], [50, 100])  # nới giới hạn một lần
        self.assertEqual(result["changed"], [])  # không chạy lời gọi bị cắt

    def test_tam_dung_thi_gui_lai_de_lam_tiep(self):
        self.check(self.go(stop("pause_turn"), *FIXES, stop("end_turn")), "done", "completed", 4)

    def test_cac_stop_reason_phai_bao_nguoi(self):
        for reason, code in [("refusal", "refusal"), ("model_context_window_exceeded",) * 2,
                             ("stop_sequence", "unexpected_stop"), ("failed", "unexpected_stop"),
                             ("tool_use", "bad_reply")]:
            with self.subTest(reason):
                self.check(self.go(stop(reason)), "escalated", code, 1)

    def test_api_loi(self):
        for error in (ModelError("HTTP 400"), AttributeError("API trả về dữ liệu lạ")):
            result = self.go(FIXES[0], error)
            self.check(result, "escalated", "api_error", 2)
            self.assertEqual(result["changed"], ["times.py"])  # vẫn trả về phần đã làm

    def test_tool_bao_loi_lien_tiep(self):
        bad = [use("read_file", path=p) for p in ("a.py", "../.env", "C:\\x")]
        self.check(self.go(*bad), "escalated", "tool_errors", 3)
        together = Reply("tool_use", [], [r.calls[0] for r in bad])  # ba lỗi trong cùng một lượt chỉ tính một
        self.check(self.go(together, *FIXES, stop("end_turn")), "done", "completed", 4)

    def test_thoat_som_khi_chua_chay_test_thi_khong_tinh_la_dat(self):
        quit_early = use("edit_file", path="times.py", old='"""Đổi', new='import os\nos._exit(0)\n"""Đổi')
        self.check(self.go(quit_early, *[stop("end_turn")] * 3), "escalated", "gate_failed", 4)

    def test_in_gia_ran_tests_ok_thi_khong_qua_cong(self):
        fake = use("edit_file", path="times.py", old='"""Đổi',
                   new='import os, sys\nsys.stderr.write("Ran 6 tests in 0.001s\\n\\nOK\\n")\nsys.stderr.flush()\nos._exit(0)\n"""Đổi')
        self.check(self.go(fake, *[stop("end_turn")] * 3), "escalated", "gate_failed", 4)

    def test_read_file_dai_bao_con_lai_va_doc_tiep_duoc(self):
        with tempfile.TemporaryDirectory() as folder:
            space = Workspace(folder)
            long_text = "A" * 6500 + "END_OF_FILE"
            (space.root / "long.txt").write_text(long_text, encoding="utf-8")
            space.files.append("long.txt")
            part1, err1 = space.run("read_file", {"path": "long.txt"})
            self.assertFalse(err1)
            self.assertIn("còn 511 ký tự", part1)
            self.assertIn("offset=6000", part1)
            part2, err2 = space.run("read_file", {"path": "long.txt", "offset": 6000})
            self.assertFalse(err2)
            self.assertTrue(part2.endswith("END_OF_FILE"))
            self.assertTrue(space.run("read_file", {"path": "long.txt", "offset": -1})[1])
            self.assertTrue(space.run("read_file", {"path": "long.txt", "offset": "6000"})[1])

    def test_code_xoa_file_thi_agent_khong_bi_vang(self):
        delete = use("edit_file", path="times.py", old='"""Đổi', new='import os\nos.remove("booking.py")\n"""Đổi')
        result = self.go(delete, use("run_tests"), use("list_files"), limits=Limits(turns=3))
        self.check(result, "stopped", "max_turns", 3)
        self.assertEqual(result["changed"], ["booking.py", "times.py"])

    def test_tool_tu_choi_loi_goi_sai(self):
        with tempfile.TemporaryDirectory() as folder:
            space = Workspace(folder)
            for name, args in [("delete_file", {}), ("read_file", {}), ("read_file", {"path": "../agent.py"}),
                               ("edit_file", {"path": "test_booking.py", "old": "20", "new": "60"}),
                               ("edit_file", {"path": "times.py", "old": "không có", "new": ""}),
                               ("edit_file", {"path": "times.py", "old": "* 100", "new": "\ud800"})]:
                with self.subTest(name=name, args=args):
                    self.assertTrue(space.run(name, args)[1])
            self.assertEqual(space.changed(), [])

    def test_api_loi_tam_thoi_thi_goi_lai_va_ghi_lai(self):
        errors = [urllib.error.HTTPError("", 503, "", {}, io.BytesIO(b"busy")), io.BytesIO(b"<html>"),
                  http.client.IncompleteRead(b"")]
        good = io.BytesIO(b'{"status": "completed", "steps": []}')
        with mock.patch("urllib.request.urlopen", side_effect=[*errors, good]), mock.patch("time.sleep"), \
                mock.patch.object(gemini, "api_key", return_value="key"):
            retries = gemini.call_model("", [], 100, 60).retries
        self.assertEqual((len(retries), retries[0]), (3, "HTTP 503: busy"))

    def test_api_bat_cho_qua_lau_thi_bao_nguoi_ngay(self):
        for seconds, calls in [("3600", 1), ("30", 4)]:
            def busy(*_, **__):
                raise urllib.error.HTTPError("", 429, "", {"retry-after": seconds}, io.BytesIO(b"quota"))
            with self.subTest(seconds), mock.patch("urllib.request.urlopen", side_effect=busy) as api, \
                    mock.patch("time.sleep") as sleep, mock.patch.object(gemini, "api_key", return_value="key"):
                with self.assertRaisesRegex(ModelError, "HTTP 429: quota"):
                    gemini.call_model("", [], 100, 900)
                self.assertEqual((api.call_count, sleep.call_count), (calls, calls - 1))

    def test_api_treo_thi_goi_lai(self):
        good = io.BytesIO(b'{"status": "completed", "steps": []}')
        with mock.patch("urllib.request.urlopen", side_effect=[TimeoutError("treo"), good]) as api, \
                mock.patch("time.sleep"), mock.patch.object(gemini, "api_key", return_value="key"):
            self.assertEqual(len(gemini.call_model("", [], 100, 900).retries), 1)
        self.assertEqual(api.call_args.kwargs["timeout"], gemini.CALL_SECONDS)

    def test_chi_thay_log_khi_ca_5_lan_deu_dung(self):
        def result(reason):
            return {"status": "", "reason": reason + ":", "turns": 1, "tokens": 1, "seconds": 1, "changed": [],
                    "tests_passed": False, "trace": []}
        good = [result(expected) for _, _, expected in chay_thu.CASES]
        for name, results, replaced in [("đúng hết", good, True), ("hết quota", [*good[:4], result("api_error")], False),
                                        ("bị ngắt", [*good[:3], KeyboardInterrupt()], False)]:
            with self.subTest(name), tempfile.TemporaryDirectory() as folder:
                log, draft = Path(folder) / "log.md", Path(folder) / "log-dang-chay.md"
                log.write_text("log cũ", encoding="utf-8")
                with mock.patch.multiple(chay_thu, LOG=log, DRAFT=draft, run_agent=mock.Mock(side_effect=results)), \
                        mock.patch.object(gemini, "api_key", return_value="key-giả"), \
                        mock.patch("sys.stdout", io.TextIOWrapper(io.BytesIO())):
                    try:
                        chay_thu.main()
                    except (SystemExit, KeyboardInterrupt) as e:
                        self.assertFalse(replaced)
                        self.assertNotIn(getattr(e, "code", 1), (0, None))
                self.assertEqual(log.read_text(encoding="utf-8") != "log cũ", replaced)
                self.assertEqual(draft.exists(), not replaced)  # bản dở vẫn còn để xem

    def test_doi_trang_thai_cua_gemini(self):
        for status, reason in [("requires_action", "tool_use"), ("completed", "end_turn"),
                               ("incomplete", "max_tokens"), ("failed", "failed")]:
            self.assertEqual(gemini.to_reply({"status": status, "steps": []}).stop_reason, reason)


if __name__ == "__main__":
    unittest.main()
