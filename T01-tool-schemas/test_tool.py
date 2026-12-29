"""Kiểm tra phần chặn của host bằng model giả, không gọi Gemini. Chạy: python test_tool.py"""
import io
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

import run
import tool
from tool import run_tool


def call(name, **args):
    return {"status": "requires_action",
            "steps": [{"type": "function_call", "id": "c1", "name": name, "arguments": args}]}


DONE = {"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": "xong"}]}]}


class HostChecks(unittest.TestCase):
    def ask(self, *replies):
        with mock.patch.object(run, "call_model", side_effect=replies) as model:
            log = run.ask("key", "BR-203 tới đâu rồi?")
        return [s for s in log if s["type"] == "function_result"], model

    def call_api(self, *errors):
        """Gọi API gặp lần lượt các lỗi trong errors, trả về (số lần gọi, các khoảng chờ)."""
        with mock.patch("urllib.request.urlopen", side_effect=errors) as api, \
                mock.patch("time.sleep") as sleep, mock.patch("builtins.print"):
            self.assertRaises(RuntimeError, run.call_model, "key", [])
        return api.call_count, [c.args[0] for c in sleep.call_args_list]

    def test_sai_ten_tool_hoac_sai_tham_so_thi_khong_chay(self):
        for name, args, reason in [
            ("delete_issue", {"issue_key": "BR-203"}, "Không có tool"),
            ("get_issue_status", {}, "Thiếu tham số"),
            ("get_issue_status", {"issue_key": 203}, "phải là string"),
            ("get_issue_status", {"issue_key": "203"}, "sai định dạng"),
            ("get_issue_status", {"issue_key": "BR-203", "project": "X"}, "không có tham số project"),
            ("get_issue_status", {"issue_key": "BR-202"}, "khác mã người dùng viết"),
            ("search_issues", {"status": "open"}, "Chỉ nhận: todo"),
            ("search_issues", {"status": "todo", "offset": "0"}, "phải là integer"),
            ("search_issues", {"status": "todo", "offset": True}, "phải là integer"),
            ("search_issues", {"status": "todo", "offset": -1}, "phải >= 0"),
            ("search_issues", {}, "ít nhất một tham số"),
        ]:
            with self.subTest(name=name, args=args):
                result, is_error = run_tool(name, args, "BR-203 tới đâu rồi?")
                self.assertTrue(is_error)
                self.assertIn(reason, result)

    def test_goi_lap_lai_thi_bi_chan(self):
        results, _ = self.ask(*[call("get_issue_status", issue_key="BR-203")] * 3, DONE)
        self.assertEqual([r["is_error"] for r in results], [False, False, True])

    def test_goi_mai_khong_dung_thi_dung_han(self):
        self.assertRaises(RuntimeError, self.ask, *[call("search_issues", status="done")] * run.MAX_TURNS)

    def test_sua_sai_qua_hai_lan_thi_khoa_tool(self):
        bad = [call("get_issue_status", issue_key=k) for k in ("BR-1", "BR-2", "BR-3")]
        _, model = self.ask(*bad, DONE)
        self.assertEqual([c.args[2] for c in model.call_args_list], ["validated"] * 3 + ["none"])

    def test_nhieu_loi_trong_mot_luot_chi_tinh_mot_luot_sua(self):
        one_turn = {
            "status": "requires_action",
            "steps": [
                {"type": "function_call", "id": f"c{i}", "name": "get_issue_status", "arguments": {"issue_key": k}}
                for i, k in enumerate(("BR-1", "BR-2", "BR-3"), 1)
            ],
        }
        _, model = self.ask(one_turn, DONE)
        self.assertEqual([c.args[2] for c in model.call_args_list], ["validated", "validated"])

    def test_du_lieu_hong_thi_tra_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_cases = [
                Path(tmp) / "missing.json",
                Path(tmp) / "bad.json",
                Path(tmp) / "obj.json",
                Path(tmp) / "item.json",
            ]
            bad_cases[1].write_text("{broken", encoding="utf-8")
            bad_cases[2].write_text("{}", encoding="utf-8")
            bad_cases[3].write_text('[{"key": "BR-203"}]', encoding="utf-8")
            for path in bad_cases:
                with self.subTest(path=path.name), mock.patch.object(tool, "ISSUES", path):
                    for name, args in [("get_issue_status", {"issue_key": "BR-203"}), ("search_issues", {"status": "todo"})]:
                        msg, is_error = run_tool(name, args, "BR-203 tới đâu rồi?")
                        self.assertTrue(is_error)
                        self.assertIn("dữ liệu", msg.casefold())

    def test_search_issues_phan_trang(self):
        page1, err1 = run_tool("search_issues", {"status": "todo"}, "issue chưa làm?")
        self.assertFalse(err1)
        self.assertEqual(page1["total"], 7)
        self.assertEqual(page1["offset"], 0)
        self.assertEqual(len(page1["issues"]), 5)
        self.assertTrue(page1["has_more"])
        self.assertEqual(page1["next_offset"], 5)

        page2, err2 = run_tool("search_issues", {"status": "todo", "offset": page1["next_offset"]}, "issue chưa làm?")
        self.assertFalse(err2)
        self.assertEqual(page2["total"], 7)
        self.assertEqual(page2["offset"], 5)
        self.assertEqual(len(page2["issues"]), 2)
        self.assertFalse(page2["has_more"])
        self.assertIsNone(page2["next_offset"])

        keys = [i["key"] for i in page1["issues"] + page2["issues"]]
        self.assertEqual(len(keys), len(set(keys)))

        empty, err3 = run_tool("search_issues", {"status": "todo", "offset": 10}, "issue chưa làm?")
        self.assertFalse(err3)
        self.assertEqual(empty["issues"], [])
        self.assertFalse(empty["has_more"])
        self.assertIsNone(empty["next_offset"])

    def test_loi_tam_thoi_thi_goi_lai_toi_da_ba_lan(self):
        errors = [urllib.error.HTTPError("", 429, "", {"retry-after": "7"}, io.BytesIO()),
                  urllib.error.HTTPError("", 529, "", {}, io.BytesIO()), TimeoutError(), TimeoutError()]
        calls, waits = self.call_api(*errors)
        self.assertEqual(calls, 4)
        self.assertEqual(waits[0], 7)
        self.assertTrue(20 <= waits[1] <= 25 and 40 <= waits[2] <= 45)

    def test_sai_key_thi_khong_goi_lai(self):
        self.assertEqual(self.call_api(urllib.error.HTTPError("", 401, "", {}, io.BytesIO())), (1, []))

    def test_het_quota_ngay_thi_dung_chu_khong_cho(self):
        error = urllib.error.HTTPError("", 429, "", {"retry-after": "19000"}, io.BytesIO())
        self.assertEqual(self.call_api(error), (1, []))

    def test_cham_ca_ket_qua_tim_va_cau_tra_loi(self):
        def talk(status, answer):
            replies = [call("search_issues", status=status),
                       {"status": "completed", "steps": [{"type": "model_output", "content": [{"type": "text", "text": answer}]}]}]
            with mock.patch.object(run, "call_model", side_effect=replies):
                return run.ask("key", "Những issue nào đang bị chặn?")

        _, _, expected, ideas = run.QUESTIONS[5]
        self.assertEqual(run.grade(talk("blocked", "BR-203, BR-211 và BR-212"), expected, ideas), (True, True))
        self.assertEqual(run.grade(talk("blocked", "Chỉ có BR-203"), expected, ideas), (True, False))
        self.assertEqual(run.grade(talk("done", "BR-203, BR-211 và BR-212"), expected, ideas), (False, True))

    def test_cham_sai_khi_chep_loi_nhac_cua_tool(self):
        def answer(text):
            return run.grade([{"type": "model_output", "content": [{"text": text}]}], [[]], run.QUESTIONS[2][3])[1]

        self.assertTrue(answer("Không có issue BR-0202, bạn kiểm tra lại mã giúp mình nhé."))
        self.assertFalse(answer("Có thể mã bị gõ nhầm, nhờ người dùng kiểm tra lại, không tự đoán mã khác."))


if __name__ == "__main__":
    unittest.main()
