"""Test riêng cho script của skill, không cần agent. Chạy: python test_script.py"""
import copy, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "bookroom-test-case-writer" / "scripts" / "test_cases.py"


def case(n, ac, kind, expected="Booking vẫn còn trên lịch"):
    return {"id": f"TC-{n:02d}", "ac": ac, "type": kind, "title": "Tên ca", "precondition": "Đã đăng nhập",
            "steps": ["Mở chi tiết booking", "Bấm Hủy"], "expected": expected}


GOOD = {"ticket": "BR-202", "questions": ["AC-3 áp dụng cho ngày nào?"], "cases": [
    case(1, "AC-1", "boundary"), case(2, "AC-1", "boundary", 'Hiện "Đã quá hạn hủy"'), case(3, "AC-2", "negative"),
    case(4, "AC-3", "positive"), case(5, "AC-4", "boundary"), case(6, "AC-4", "boundary")]}


class ScriptTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="s06-test-")
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "app"
        shutil.copytree(ROOT / "app", self.app)
        self.page = self.app / "test-cases" / "BR-202.md"

    def call(self, action, data=None, ticket="BR-202", *more):
        if data is not None:
            text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
            (self.app / "test-cases" / f"{ticket}.json").write_text(text, encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), action, ticket, *more], cwd=self.app, capture_output=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def fails(self, words, change):
        data = copy.deepcopy(GOOD)
        change(data)
        code, out = self.call("check", data, "BR-202", "--lam-lai")
        self.assertEqual(code, 1, out)
        self.assertIn(words, out)

    def test_dat_thi_xuat_duoc_file(self):
        self.assertEqual(self.call("check", GOOD), (0, "ĐẠT: 6 ca, đủ 4 AC. Số vòng sửa: 0/3. Làm tiếp bước 5.\n"))
        self.assertEqual(self.call("render")[0], 0)
        text = self.page.read_text(encoding="utf-8")
        self.assertIn("| TC-06 | AC-4 |", text)
        self.assertNotIn("{{", text)

    def test_con_loi_thi_khong_xuat(self):
        self.assertEqual(self.call("render")[0], 1)  # bản nháp có sẵn đang sai
        self.assertFalse(self.page.exists())

    def test_tu_dem_vong_va_dung_sau_3_vong(self):
        bad = copy.deepcopy(GOOD)
        bad["cases"][0]["ac"] = "AC-9"
        for turn, words in enumerate(["LỖI. Số vòng sửa: 0/3", "LỖI. Số vòng sửa: 1/3", "LỖI. Số vòng sửa: 2/3",
                                      "DỪNG. Số vòng sửa: 3/3"]):
            bad["cases"][0]["title"] = f"Lần sửa {turn}"
            self.assertIn(words, self.call("check", bad)[1])
            self.assertIn(words, self.call("check")[1])  # chạy lại mà chưa sửa thì không tính thêm vòng
        self.assertIn("Đã hết số vòng sửa", self.call("check", GOOD)[1])
        self.assertIn("ĐẠT", self.call("check", GOOD, "BR-202", "--lam-lai")[1])
        self.call("render")
        self.assertFalse((self.app / "test-cases" / ".vong-sua.json").exists())

    def test_sai_cau_truc(self):
        self.assertEqual(self.call("check", '{"ticket": ')[0], 1)
        self.fails("đúng ba trường", lambda d: d.pop("questions"))
        self.fails("id phải là TC-02", lambda d: d["cases"][1].update(id="TC-01"))
        self.fails("thiếu precondition", lambda d: d["cases"][0].pop("precondition"))
        self.fails("type phải là", lambda d: d["cases"][0].update(type="edge"))

    def test_sai_noi_dung(self):
        self.fails("AC-9 không có trong ticket", lambda d: d["cases"][2].update(ac="AC-9"))
        self.fails("AC-2: chưa có ca nào", lambda d: d["cases"][2].update(ac="AC-3"))
        self.fails("AC-1: có con số giới hạn", lambda d: [c.update(type="positive") for c in d["cases"][:2]])
        self.fails("chưa có ca negative", lambda d: d["cases"][2].update(type="positive"))
        self.fails("viết chung chung", lambda d: d["cases"][0].update(expected="App hoạt động bình thường"))
        self.fails("không có trong ticket", lambda d: d["cases"][0].update(expected='Hiện "Bạn đã hủy"'))

    def test_thieu_file_hoac_thieu_ac(self):
        self.assertEqual(self.call("check", ticket="BR-201")[0], 2)
        code, out = self.call("check", GOOD, ticket="BR-203")
        self.assertEqual(code, 2)
        self.assertIn("chưa có acceptance criteria", out)


if __name__ == "__main__":
    unittest.main()
