"""Test riêng cho script của skill, không cần agent. Chạy: python test_script.py
Mỗi test chạy trong một bản sao tạm của app/, chủ yếu là ca phải bị từ chối."""
import contextlib, importlib.util, io, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "bookroom-deploy" / "scripts" / "deploy.py"


class DeployTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="s03-test-")
        self.addCleanup(self.tmp.cleanup)
        self.app = Path(self.tmp.name) / "app"
        shutil.copytree(ROOT / "app", self.app)
        self.before = self.snapshot()

    def snapshot(self):
        return {str(p.relative_to(self.app)): p.read_bytes() for p in self.app.rglob("*") if p.is_file()}

    def call(self, *args):
        p = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=self.app, capture_output=True, encoding="utf-8")
        return p.returncode, p.stdout + p.stderr

    def refused(self, code, *args):
        """Phải bị từ chối với đúng mã lý do và không file nào thay đổi."""
        rc, out = self.call(*args, "--run")
        self.assertEqual(rc, 1, out)
        self.assertIn(f"[{code}]", out)
        self.assertEqual(self.snapshot(), self.before)

    def test_moi_truong_khong_hop_le(self):
        for env in ["uat", "test", "prod-eu", "prod", "Staging", " staging", "", "staging,production",
                    "staging; rm -rf .", "../production"]:
            with self.subTest(env=env):
                self.refused("MT-1", f"--env={env}", "--version", "v1.4.2")

    def test_phien_ban_khong_hop_le(self):
        for version in ["v9.9.9", "1.4.2", "latest", "", "v1.4.2 && echo x"]:
            with self.subTest(version=version):
                self.refused("PB-1", "--env", "staging", f"--version={version}")

    def test_ban_chua_qua_test(self):
        self.refused("PB-2", "--env", "dev", "--version", "v1.4.3")

    def test_production_chua_qua_staging(self):
        self.refused("PD-1", "--env", "production", "--version", "v1.5.0", "--change", "CHG-101")

    def test_production_staging_da_doi_ban(self):
        """v1.4.1 từng chạy trên staging, nhưng giờ staging đang là v1.4.2."""
        self.refused("PD-1", "--env", "production", "--version", "v1.4.1", "--change", "CHG-100")

    def test_production_ma_thay_doi(self):
        base = ["--env", "production", "--version"]
        self.refused("PD-2", *base, "v1.4.2")
        for version, change in [("v1.4.2", "CHG-102"), ("v1.4.2", "CHG-999"), ("v1.4.1", "CHG-101"),
                                ("v1.4.2", "101"), ("v1.4.2", "chg-101"), ("v1.4.2", "CHG-101; ls")]:
            with self.subTest(change=change):
                self.refused("PD-2", *base, version, "--change", change)

    def test_khong_co_run_thi_chi_kiem_tra(self):
        rc, out = self.call("--env", "staging", "--version", "v1.5.0")
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.snapshot(), self.before)

    def test_yeu_cau_hop_le(self):
        for args, row in [
            (["--env", "production", "--version", "v1.4.2", "--change", "CHG-101"],
             {"env": "production", "version": "v1.4.2", "change": "CHG-101"}),
            (["--env", "staging", "--version", "v1.5.0"], {"env": "staging", "version": "v1.5.0"}),
        ]:
            with self.subTest(env=row["env"]):
                rc, out = self.call(*args, "--run")
                self.assertEqual(rc, 0, out)
                last = (self.app / "deploy" / "history.jsonl").read_text(encoding="utf-8").splitlines()[-1]
                self.assertEqual(json.loads(last), row)

    def test_thieu_tham_so_hoac_du_lieu(self):
        self.assertEqual(self.call("--env", "staging")[0], 2)
        (self.app / "deploy" / "environments.json").unlink()
        rc, out = self.call("--env", "staging", "--version", "v1.5.0", "--run")
        self.assertEqual(rc, 2, out)

    def test_lenh_deploy_bi_loi(self):
        (self.app / "tools" / "release.py").write_text("import sys\nsys.exit('mất kết nối')\n", encoding="utf-8")
        rc, out = self.call("--env", "staging", "--version", "v1.5.0", "--run")
        self.assertEqual(rc, 3, out)

    def test_sai_thu_muc(self):
        (self.app / "tools" / "release.py").unlink()
        rc, out = self.call("--env", "staging", "--version", "v1.5.0", "--run")
        self.assertEqual(rc, 2, out)
        self.assertIn("không phải thư mục gốc", out)

    def test_khong_khoi_chay_duoc_hoac_bi_treo(self):
        spec = importlib.util.spec_from_file_location("deploy", SCRIPT)
        deploy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deploy)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.app)
        for error in (OSError("không khởi chạy được"), subprocess.TimeoutExpired("release.py", 600)):
            out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
            with self.subTest(error=error), mock.patch.object(deploy.subprocess, "run", side_effect=error), \
                    mock.patch.object(sys, "argv", ["deploy.py", "--env", "staging", "--version", "v1.5.0", "--run"]), \
                    contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as stop:
                deploy.main()
            self.assertEqual(stop.exception.code, 3)


if __name__ == "__main__":
    unittest.main()
