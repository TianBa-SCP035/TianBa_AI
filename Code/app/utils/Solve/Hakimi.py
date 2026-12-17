#!/usr/bin/env python3
"""Vita DRM 适配层。业务读取使用 readable_file，保留 drmed 的旧批处理接口。"""
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

CODE_ROOT = Path(__file__).resolve().parents[3]


class DRMError(RuntimeError):
    """仅包含可安全展示的错误，不传递原生库的输出。"""


@contextmanager
def readable_file(path, *, temp_dir=None):
    """明文直接读取；受保护文件只在上下文内提供可读副本，退出时一并清理。"""
    source = Path(path).resolve()
    if not source.is_file():
        raise DRMError("待处理文件不存在")
    with TemporaryDirectory(prefix="tianba-drm-", dir=temp_dir) as directory:
        target = Path(directory) / source.name
        # SDK 内部也会生成临时文件，统一放进父进程负责清理的目录。
        env = dict(os.environ, TEMP=directory, TMP=directory, TMPDIR=directory)
        try:
            worker = subprocess.run(
                [sys.executable, "-B", "-m", "app.utils.Solve.drm_worker", str(source), str(target)],
                cwd=CODE_ROOT, env=env, timeout=90, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            raise DRMError("DRM 文件处理超时") from exc
        except OSError as exc:
            raise DRMError("无法启动 DRM 组件") from exc
        if worker.returncode == 2:
            raise DRMError("DRM 组件或文件不可用")
        if worker.returncode == 3:
            raise DRMError("DRM 认证失败，请联系管理员检查授权")
        if worker.returncode:
            raise DRMError("DRM 文件处理失败")
        yield target if target.is_file() else source


def drmed(file_paths):
    """兼容命令行的原地处理，只有成功验证的副本才可替换原文件。"""
    result = dict(total_files=0, encrypted_count=0, decrypted_count=0, failed_count=0)
    paths = [file_paths] if isinstance(file_paths, (str, os.PathLike)) else file_paths
    for path in map(Path, paths):
        files = [p for p in path.iterdir() if p.is_file()] if path.is_dir() else [path]
        for source in files:
            result["total_files"] += 1
            try:
                with readable_file(source, temp_dir=source.resolve().parent) as clear:
                    if clear != source.resolve():
                        result["encrypted_count"] += 1
                        clear.chmod(0o600)
                        clear.replace(source)
                        result["decrypted_count"] += 1
            except (DRMError, OSError):
                result["failed_count"] += 1
    return result


def print_result(result):
    """打印处理结果"""
    print(f"总文件数: {result['total_files']}")
    print(f"加密文件数: {result['encrypted_count']}")
    print(f"解密文件数: {result['decrypted_count']}")
    print(f"失败文件数: {result['failed_count']}")

if __name__ == '__main__':
    # 命令行参数处理
    if len(sys.argv) < 2:
        print("使用方法:")
        print("  python Hakimi.py <文件路径或文件夹路径>")
        print("  python Hakimi.py <文件路径1> <文件路径2> ...")
        sys.exit(1)

    result = drmed(sys.argv[1:])
    print_result(result)
    sys.exit(1 if result["failed_count"] else 0)
