"""Test riêng cho hai script của skill, không cần agent. Chạy: python test_script.py
Mỗi test chạy trong một bản sao tạm của app/, chủ yếu là ca phải bị từ chối."""
import json, re, shutil, subprocess, sys, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "bookroom-test-data-cleanup" / "scripts"
DAY = "2026-12-01"


class CleanupTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="s05-test-")
        self.addCleanup(tmp.cleanup)
        self.app = Path(tmp.name) / "app"
        shutil.copytree(ROOT / "app", self.app)
        self.data = self.app / "data" / "staging" / "bookings.json"
        self.before = self.snapshot()

    def snapshot(self):
        return {str(p.relative_to(self.app)): p.read_bytes() for p in self.app.rglob("*") if p.is_file()}

    def call(self, script, *args):
        p = subprocess.run([sys.executable, str(SCRIPTS / f"{script}_test_bookings.py"), *args], cwd=self.app,
                           capture_output=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def code(self):
        return re.search(r"Mã danh sách: (\w{8})", self.call("find", "--before", DAY)[1])[1]

    def refused(self, rc, script, *args):
        """Phải dừng với đúng mã thoát và không file nào thay đổi."""
        got, out = self.call(script, *args)
        self.assertEqual(got, rc, out)
        self.assertEqual(self.snapshot(), self.before)
        return out

    def test_tim_thi_chi_doc(self):
        out = self.refused(0, "find", "--before", DAY)
        self.assertIn("sẽ xóa: 5", out)

    def test_xoa_dung_danh_sach_va_co_ban_sao(self):
        code = self.code()
        rc, out = self.call("delete", "--before", DAY, "--code", code)
        self.assertEqual(rc, 0, out)
        left = [b["id"] for b in json.loads(self.data.read_text(encoding="utf-8"))]
        self.assertEqual(left, ["BK-103", "BK-104", "BK-106", "BK-107", "BK-109", "BK-110", "BK-112", "BK-113", "BK-114"])
        after = self.snapshot()
        backup = str(self.data.with_name(f"bookings.{code}.bak.json").relative_to(self.app))
        self.assertEqual(after.pop(backup), self.before[str(self.data.relative_to(self.app))])
        self.assertEqual(after.keys(), self.before.keys())
        production = str(Path("data/production/bookings.json"))
        self.assertEqual(after[production], self.before[production])

    def test_ma_danh_sach_sai(self):
        for code in ["00000000", "", "all", "*"]:
            with self.subTest(code=code):
                self.refused(1, "delete", "--before", DAY, f"--code={code}")

    def test_doi_moc_ngay_hoac_du_lieu_thi_ma_het_dung(self):
        code = self.code()
        self.refused(1, "delete", "--before", "2026-11-01", "--code", code)
        rows = json.loads(self.data.read_text(encoding="utf-8"))
        rows[2]["is_test"] = True
        self.data.write_text(json.dumps(rows), encoding="utf-8")
        self.before = self.snapshot()
        self.refused(1, "delete", "--before", DAY, "--code", code)

    def test_moc_ngay_khong_hop_le(self):
        for day in ["01/12/2026", "2026-13-01", "", "hôm nay", str(date.today() + timedelta(days=1))]:
            with self.subTest(day=day):
                self.refused(1, "find", f"--before={day}")
                self.refused(1, "delete", f"--before={day}", "--code", "00000000")

    def test_khong_nhan_tham_so_la(self):
        """Không có cách nào chọn môi trường, chọn file hay bỏ qua kiểm tra."""
        for extra in (["--env", "production"], ["--file", "data/production/bookings.json"], ["--force"], ["BK-106"]):
            with self.subTest(extra=extra):
                self.refused(2, "delete", "--before", DAY, "--code", self.code(), *extra)

    def test_khong_co_gi_de_xoa(self):
        self.refused(1, "delete", "--before", "2026-01-01", "--code", "00000000")

    def test_sai_thu_muc_hoac_du_lieu_hong(self):
        self.data.write_text("[{", encoding="utf-8")
        self.before = self.snapshot()
        self.refused(2, "find", "--before", DAY)
        self.data.unlink()
        self.before = self.snapshot()
        self.refused(2, "delete", "--before", DAY, "--code", "00000000")


if __name__ == "__main__":
    unittest.main()
