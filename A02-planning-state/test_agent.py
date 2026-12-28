"""Kiểm tra kế hoạch, điểm lưu và chạy tiếp bằng model giả, không gọi API. Chạy: python test_agent.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import agent
from agent import Agent
from gemini import ModelError, Reply
from project import SOURCE
from state import Store, only_one

TIMES = 'def to_minutes(text):\n    hour, minute = text.split(":")\n    return int(hour) * 60 + int(minute)\n'
NEW = {"times.py": TIMES}
for name in ("booking.py", "report.py", "reminder.py", "schedule.py"):
    NEW[name] = (SOURCE / name).read_text(encoding="utf-8")
for name, old_name in (("booking.py", "_minutes("), ("reminder.py", "to_min(")):
    head, _, rest = NEW[name].split("\n\n\n", 2)
    NEW[name] = f"{head}\n\nfrom times import to_minutes\n\n\n" + rest.replace(old_name, "to_minutes(")
NEW["report.py"] = (NEW["report.py"].split("\n")[0] + "\n\nfrom times import to_minutes\n\n\ndef minutes_by_room(bookings):\n    total = {}\n    for b in bookings:\n"
                    "        total[b[\"room\"]] = total.get(b[\"room\"], 0) + to_minutes(b[\"end\"]) - to_minutes(b[\"start\"])\n    return total\n")
lines = NEW["schedule.py"].replace("m(", "to_minutes(").replace("key=m)", "key=to_minutes)").splitlines()
lines = [x for x in lines if "def to_minutes" not in x and "split" not in x]
NEW["schedule.py"] = "\n".join([lines[0], "", "from times import to_minutes", *lines[1:]]) + "\n"


def use(name, **args):
    call = {"id": "c", "name": name, "arguments": args}
    return Reply("tool_use", [], [call], tokens=10)


def write(name):
    if name == "times.py":
        return use("create_file", path=name, content=TIMES)
    return use("edit_file", path=name, old=(SOURCE / name).read_text(encoding="utf-8"), new=NEW[name])


def step(name, *more):
    checks = [c for c in agent.GOAL_CHECKS if c["file"] == name] + [{"check": "uses", "file": name, "text": x} for x in more]
    return {"title": f"Sửa {name}", "detail": "Dùng to_minutes", "done_when": checks}


DONE = Reply("end_turn", [], tokens=10)
FILES = list(NEW)
PLAN = use("save_plan", steps=[step(n) for n in FILES])


def work(*names):
    return [r for n in names for r in (write(n), DONE)]


class AgentTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name) / "chay"
        mock.patch("builtins.print").start()
        self.addCleanup(mock.patch.stopall)

    def go(self, *replies):
        """Một lần chạy mới, chỉ biết những gì đã lưu ra file."""
        self.model = mock.Mock(side_effect=replies)
        self.store = Store(self.folder, SOURCE)
        status = Agent(self.store, self.model).run()
        self.data = json.loads(self.store.file.read_text(encoding="utf-8"))
        return status

    def sent(self):
        return [json.loads(x)["key"].split(":")[1] for x in self.store.team.file.read_text(encoding="utf-8").splitlines()]

    def test_lam_het_ke_hoach(self):
        self.assertEqual(self.go(PLAN, *work(*FILES)), "done")
        self.assertEqual([s["status"] for s in self.data["steps"]], ["done"] * 5)
        self.assertEqual((self.data["checkpoint"], self.sent()), (5, list("12345")))

    def test_bi_ngat_thi_lam_tiep_tu_diem_luu(self):
        # Bước 3 đã sửa file rồi mới bị ngắt
        self.assertRaises(KeyboardInterrupt, self.go, PLAN, *work(*FILES[:2]), write("report.py"), KeyboardInterrupt())
        used = json.loads((self.folder / "state.json").read_text(encoding="utf-8"))
        self.assertEqual([s["status"] for s in used["steps"]], ["done", "done", "doing", "todo", "todo"])
        self.assertEqual(self.go(*work(*FILES[2:])), "done")
        self.assertEqual(self.sent(), list("12345"))                 # không báo trùng
        self.assertEqual(self.data["model_calls"], used["model_calls"] + 6)  # giới hạn được cộng dồn
        task = self.model.call_args_list[0].args[1][0]["content"][0]["text"]
        self.assertIn("2. [done] Sửa booking.py", task)               # lần chạy mới biết phần đã xong

    def test_tat_han_tien_trinh(self):
        code = ("import sys; from unittest import mock; import test_agent as t\n"
                "s = t.Store(sys.argv[1], t.SOURCE, sys.argv[2])\n"
                "t.Agent(s, mock.Mock(side_effect=[t.PLAN, *t.work(*t.FILES)])).run()")
        for point, left in (("dang-sua", 2), ("dang-luu", 2), ("chua-bao", 3), ("vua-bao", 3)):
            with self.subTest(point):
                self.setUp()
                done = subprocess.run([sys.executable, "-B", "-X", "utf8", "-c", code, str(self.folder), point + ":3"],
                                      cwd=Path(__file__).parent, capture_output=True)
                self.assertEqual(done.returncode, 1, done.stderr)
                self.assertEqual(self.go(*work(*FILES[left:])), "done")
                self.assertEqual(self.sent(), list("12345"))

    def test_ngat_giua_luc_luu_va_luc_bao_thi_bao_bu(self):
        with mock.patch.object(Store, "notify", side_effect=KeyboardInterrupt):
            self.assertRaises(KeyboardInterrupt, self.go, PLAN, *work("times.py"))
        self.assertEqual(self.go(*work(*FILES[1:])), "done")
        self.assertEqual(self.sent(), list("12345"))

    def test_ngat_luc_dang_luu_thi_state_cu_van_dung(self):
        with mock.patch("os.replace", side_effect=KeyboardInterrupt):
            self.assertRaises(KeyboardInterrupt, Store, self.folder, SOURCE)
        self.assertEqual(self.go(PLAN, *work(*FILES)), "done")

    def test_chay_lai_khi_da_xong_thi_khong_lam_gi(self):
        self.go(PLAN, *work(*FILES))
        self.assertEqual(self.go(), "done")
        self.assertEqual(self.model.call_count, 0)

    def test_buoc_hong_thi_lap_lai_ke_hoach(self):
        bad = use("save_plan", steps=[step("times.py"), step("booking.py", "khong_co"), *[step(n) for n in FILES[2:]]])
        new = use("save_plan", steps=[step(n) for n in FILES[1:]])
        self.assertEqual(self.go(bad, *work("times.py"), write("booking.py"), *[DONE] * (agent.MAX_TURNS - 1),
                                 new, *work(*FILES[1:])), "done")
        self.assertEqual([(s["id"], s["status"]) for s in self.data["steps"]],
                         [(1, "done"), (2, "failed"), (3, "done"), (4, "done"), (5, "done"), (6, "done")])
        self.assertEqual(self.data["replans"], 1)

    def test_ke_hoach_bo_sot_file_thi_bi_tra_lai(self):
        self.assertEqual(self.go(use("save_plan", steps=[step(n) for n in FILES[:4]]), PLAN, *work(*FILES)), "done")
        result = self.model.call_args_list[1].args[1]
        self.assertIn("schedule.py phải dùng tới to_minutes", str(result))
        self.assertEqual(self.data["replans"], 0)

    def test_mat_phan_mo_ta_hoac_import_sai_cho_thi_chua_tinh_la_xong(self):
        good = NEW["booking.py"]
        for bad, why in [(good.split("\n", 2)[2], "bị mất hoặc đổi phần mô tả đầu file"),
                         (good.replace("\n\nfrom", "\n\n\nfrom"), "cần đúng 1 dòng trống, đang có 2"),
                         (good.replace("\nfrom times import to_minutes\n", "") + "\n\nfrom times import to_minutes\n", "import phải nằm đầu file")]:
            with self.subTest(why):
                self.setUp()
                write_bad = use("edit_file", path="booking.py", old=(SOURCE / "booking.py").read_text(encoding="utf-8"), new=bad)
                fix = use("edit_file", path="booking.py", old=bad, new=good)
                self.assertEqual(self.go(PLAN, *work("times.py"), write_bad, DONE, fix, DONE, *work(*FILES[2:])), "done")
                self.assertIn(why, (self.folder / "nhat-ky.txt").read_text(encoding="utf-8"))

    def test_doi_hanh_vi_ma_test_khong_thay_thi_chua_tinh_la_xong(self):
        project = agent.Project(Store(self.folder, SOURCE).project)
        self.assertTrue(project.same_behavior())
        path = project.root / "reminder.py"
        path.write_text(path.read_text(encoding="utf-8").replace("<= within", "< within"), encoding="utf-8")
        self.assertTrue(project.test()[0])
        self.assertFalse(project.same_behavior())

    def test_bi_ngat_luc_dang_lap_lai_ke_hoach(self):
        look = [use("read_file", path="booking.py")] * agent.MAX_REPEATS
        self.assertRaises(KeyboardInterrupt, self.go, PLAN, *look, KeyboardInterrupt())
        self.assertEqual(self.go(PLAN, *work(*FILES)), "done")
        self.assertEqual(self.data["replans"], 1)
        self.assertIn("giống hệt 3 lần", self.model.call_args_list[0].args[1][0]["content"][0]["text"])

    def test_tin_ghi_do_thi_gui_lai(self):
        store = Store(self.folder, SOURCE)
        store.team.file.write_text('{"key": "a:1", "te', encoding="utf-8")
        self.assertTrue(store.team.send("a:1", "x"))
        self.assertFalse(store.team.send("a:1", "x"))

    def test_viet_ten_ham_trong_chu_thich_thi_chua_tinh_la_dung(self):
        project = agent.Project(Store(self.folder, SOURCE).project)
        (project.root / "booking.py").write_text("from times import to_minutes\n# to_minutes()\n", encoding="utf-8")
        self.assertFalse(project.met({"check": "uses", "file": "booking.py", "text": "to_minutes"}))

    def test_moi_buoc_chi_ghi_duoc_file_cua_buoc_do(self):
        self.assertEqual(self.go(PLAN, write("booking.py"), *work(*FILES)), "done")
        self.assertIn("chỉ được ghi vào times.py", (self.folder / "nhat-ky.txt").read_text(encoding="utf-8"))

    def test_khong_chay_hai_agent_cung_luc(self):
        with only_one(self.folder):
            with self.assertRaises(OSError), only_one(self.folder):
                pass
        with only_one(self.folder):
            pass

    def test_lap_lai_ke_hoach_qua_hai_lan_thi_bao_nguoi(self):
        look = [use("read_file", path="booking.py")] * agent.MAX_REPEATS
        self.assertEqual(self.go(PLAN, *look, PLAN, *look, PLAN, *look), "escalated")
        self.assertIn("replan_limit", self.data["reason"])

    def test_ke_hoach_khong_kiem_duoc_thi_bi_tra_lai(self):
        for bad in ([], [{**step("times.py"), "done_when": []}], [step("../x.py")],
                    [{**step("booking.py"), "done_when": [{"check": "defines", "file": "booking.py", "text": "can_book"}]}],
                    [{**step("times.py"), "done_when": agent.GOAL_CHECKS}], [step("times.py")] * 9, "không phải danh sách"):
            with self.subTest(str(bad)[:60]):
                self.setUp()
                self.assertEqual(self.go(use("save_plan", steps=bad), PLAN, *work(*FILES)), "done")
                self.assertEqual(self.data["model_calls"], 12)

    def test_api_loi_thi_lan_sau_chay_tiep_duoc(self):
        self.assertEqual(self.go(PLAN, *work("times.py"), ModelError("HTTP 429")), "running")
        self.assertIn("api_error", self.data["reason"])
        self.assertEqual(self.go(*work(*FILES[1:])), "done")

    def test_het_ngan_sach_thi_bao_nguoi(self):
        with mock.patch.object(agent, "MAX_CALLS", 3):
            self.assertEqual(self.go(PLAN, *work(*FILES)), "escalated")
        self.assertIn("budget", self.data["reason"])

    def test_khong_du_token_cho_luot_sau_thi_khong_goi(self):
        with mock.patch.object(agent, "MAX_TOKENS", 5000):
            self.assertEqual(self.go(PLAN), "escalated")
        self.assertEqual((self.model.call_count, self.data["tokens"]), (0, 0))

    def test_khong_sua_duoc_file_test_va_file_ngoai(self):
        store = Store(self.folder, SOURCE)
        for name, args in [("edit_file", {"path": "test_bookroom.py", "old": "20", "new": "21"}),
                           ("create_file", {"path": "test_x.py", "content": ""}), ("create_file", {"path": "../x.py", "content": ""}),
                           ("read_file", {"path": "../state.json"}), ("create_file", {"path": "booking.py", "content": ""})]:
            with self.subTest(args=args):
                self.assertTrue(Agent(store, None).project.run(name, args, [agent.READ, agent.EDIT, agent.CREATE], args["path"])[1])


if __name__ == "__main__":
    unittest.main()
