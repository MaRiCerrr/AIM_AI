"""Kiểm tra offline cho A05: NOTES.md ghi đĩa thật, ngắt giữa chừng rồi làm tiếp, và check stale_results_left."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agent


def tool_reply(call_id, name, args, input_tokens=100):
    return {
        "usage": {"total_input_tokens": input_tokens, "total_output_tokens": 10, "total_cached_tokens": 0},
        "steps": [{"type": "function_call", "id": call_id, "name": name, "arguments": args}],
    }


def text_reply(text, input_tokens=100):
    return {
        "usage": {"total_input_tokens": input_tokens, "total_output_tokens": 10, "total_cached_tokens": 0},
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": text}]}],
    }


class ContextMemoryTest(unittest.TestCase):
    def test_write_note_ghi_ra_file_that_ngay_lap_tuc(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes_path = Path(tmp) / "NOTES.md"
            notes = agent.Notes(notes_path)
            msg, err = agent.run_tool("write_note", {"line": "build-01.log | pass | ok"}, notes)
            self.assertFalse(err)
            self.assertIn("1 dòng", msg)
            self.assertTrue(notes_path.is_file())
            self.assertEqual(notes_path.read_text(encoding="utf-8").strip(), "build-01.log | pass | ok")

    def test_ngat_giua_chung_roi_lam_tiep_tu_notes_file_that(self):
        with tempfile.TemporaryDirectory() as tmp:
            notes_path = Path(tmp) / "NOTES.md"
            first_replies = [
                tool_reply("c1", "write_note", {"line": "build-01.log | pass | ok"}),
                tool_reply("c2", "write_note", {"line": "build-02.log | fail | missing holidays"}),
                tool_reply("c3", "write_note", {"line": "build-03.log | fail | postgres timeout"}),
            ]
            with mock.patch.object(agent.gemini, "call_model", side_effect=first_replies):
                part1 = agent.run("co-don", notes_path=notes_path, stop_after_turns=2)
            self.assertTrue(part1["interrupted"])
            self.assertEqual(len(notes_path.read_text(encoding="utf-8").splitlines()), 2)

            seen_prompts = []

            def second_model(system, steps, tools, max_tokens):
                seen_prompts.append(steps)
                if len(seen_prompts) == 1:
                    return tool_reply("c4", "write_note", {"line": "build-03.log | fail | postgres timeout"})
                return text_reply("Đã hoàn tất từ build-01 đến build-03.")

            with mock.patch.object(agent.gemini, "call_model", side_effect=second_model):
                part2 = agent.run("co-don", notes_path=notes_path, resume=True)

            self.assertFalse(part2["interrupted"])
            reminder_text = str(seen_prompts[0])
            self.assertIn("build-01.log | pass | ok", reminder_text)
            self.assertIn("build-02.log | fail | missing holidays", reminder_text)
            self.assertEqual(len(part2["notes"]), 3)
            self.assertEqual(len(notes_path.read_text(encoding="utf-8").splitlines()), 3)

    def test_stale_results_left_phat_hien_khi_compact_hong(self):
        replies = [
            tool_reply("old1", "read_file", {"path": "build-01.log"}, input_tokens=1000),
            tool_reply("old2", "write_note", {"line": "build-01.log | pass | ok"}, input_tokens=25_000),
            text_reply("xong", input_tokens=1000),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            notes_path = Path(tmp) / "NOTES.md"
            # Khi compact() hoạt động đúng: không còn kết quả cũ trong ngữ cảnh gửi đi
            with mock.patch.object(agent.gemini, "call_model", side_effect=replies):
                ok_res = agent.run("co-don", notes_path=notes_path)
            self.assertTrue(ok_res["cleanings"])
            self.assertEqual(ok_res["cleanings"][0]["stale_results_left"], 0)

            # Khi compact() hỏng (giữ nguyên toàn bộ steps cũ): stale_results_left phải > 0!
            with mock.patch.object(agent, "compact", side_effect=lambda steps, ex, n: steps), \
                    mock.patch.object(agent.gemini, "call_model", side_effect=replies):
                bad_res = agent.run("co-don", notes_path=notes_path)
            self.assertTrue(bad_res["cleanings"])
            self.assertGreater(bad_res["cleanings"][0]["stale_results_left"], 0)


if __name__ == "__main__":
    unittest.main()
