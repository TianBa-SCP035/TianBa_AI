"""离线回归：用测试替身运行真正的子进程，不需要私有 SDK 或网络。"""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.utils.Solve import Hakimi, drm_worker

FAKE_SDK = """
import atexit
from pathlib import Path

atexit.register(Path("cleanup").touch)

def is_encrypted(path):
    if path.read_bytes() == b"rejected":
        raise RuntimeError("DRM 认证失败")
    return path.read_bytes() != b"plain"

def decrypt(source, target):
    target.write_bytes(b"readable")
    if source.read_bytes() == b"broken":
        raise RuntimeError("private diagnostic")
"""


class DRMTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        worker = self.root / "app/utils/Solve/drm_worker.py"
        worker.parent.mkdir(parents=True)
        shutil.copyfile(drm_worker.__file__, worker)
        (self.root / "vita_drm.py").write_text(FAKE_SDK, encoding="utf-8")
        override = patch.object(Hakimi, "CODE_ROOT", self.root)
        override.start()
        self.addCleanup(override.stop)
        self.source = self.root / "终版.xlsx"

    def test_protected_source_survives_even_if_reader_raises(self):
        self.source.write_bytes(b"protected")
        with self.assertRaisesRegex(ValueError, "reader"):
            with Hakimi.readable_file(self.source) as clear:
                self.assertEqual(clear.read_bytes(), b"readable")
                self.assertEqual(clear.name, self.source.name)
                self.assertTrue((self.root / "cleanup").is_file())
                raise ValueError("reader")
        self.assertFalse(clear.parent.exists())
        self.assertEqual(self.source.read_bytes(), b"protected")

    def test_plain_file_unchanged(self):
        self.source.write_bytes(b"plain")
        with Hakimi.readable_file(self.source) as clear:
            self.assertEqual(clear, self.source.resolve())
        self.assertEqual(self.source.read_bytes(), b"plain")

    def test_auth_failure_and_partial_output_are_not_success(self):
        for value, message in ((b"rejected", "认证失败"), (b"broken", "处理失败")):
            with self.subTest(value=value):
                self.source.write_bytes(value)
                with self.assertRaisesRegex(Hakimi.DRMError, message):
                    with Hakimi.readable_file(self.source, temp_dir=self.root):
                        self.fail("不得读取失败结果")
                self.assertEqual(self.source.read_bytes(), value)
                self.assertFalse(list(self.root.glob("tianba-drm-*")))

    def test_timeout_is_not_plaintext(self):
        self.source.write_bytes(b"protected")
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 90)):
            with self.assertRaisesRegex(Hakimi.DRMError, "超时"):
                with Hakimi.readable_file(self.source):
                    self.fail("不得在超时后继续")

    def test_batch_counts_and_failed_original(self):
        self.source.write_bytes(b"protected")
        other = self.root / "证书.pdf"
        other.write_bytes(b"broken")
        self.assertEqual(Hakimi.drmed([self.source, other]), {
            "total_files": 2, "encrypted_count": 1, "decrypted_count": 1, "failed_count": 1,
        })
        self.assertEqual(self.source.read_bytes(), b"readable")
        self.assertEqual(other.read_bytes(), b"broken")
