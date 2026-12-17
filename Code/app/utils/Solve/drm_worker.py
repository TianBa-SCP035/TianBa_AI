"""一次只处理一个文件。不要在 API 进程内加载厂商的原生库。"""
import atexit
import os
import sys
from pathlib import Path


def process(source: Path, target: Path) -> int:
    try:
        import vita_drm

        if not vita_drm.is_encrypted(source):
            return 0
        vita_drm.decrypt(source, target)
        return 0 if target.is_file() and target.stat().st_size else 1
    except (ImportError, FileNotFoundError, OSError):
        return 2
    except (ValueError, RuntimeError) as exc:
        if str(exc) in ("Token 无效", "Token 不能为空", "DRM 认证失败"):
            return 3
        return 1


if __name__ == "__main__":
    status = 1
    if sys.platform.startswith("linux"):
        # 当前 Linux 核心库在 Python 清理完成后的原生析构阶段崩溃。
        # 先注册，后执行：让 SDK 自己的 atexit 清理完成，再退出独立子进程。
        atexit.register(lambda: os._exit(status))
    status = process(Path(sys.argv[1]), Path(sys.argv[2]))
    sys.exit(status)
