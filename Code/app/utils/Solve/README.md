# 报告和证书的 DRM 组件

使用授权方提供的 `vita_drm` 包，Python 3.10 及以上。旧的 `DRM_CONFIG` 不再用于这条调用链。SDK 自带调用凭据，不能提交到 Git、前端静态目录或公开发布包。

- Linux：在服务端单独安装 `Code/vita_drm/__init__.py` 和同版本的 `libvita_drm_core.so`。只允许服务账号访问（目录 `0700`、文件 `0600`）。替换时将两个文件作为同一版本一起切换。
- Windows：将包含 `vita_drm` 的父目录加入启动后端时的 `PYTHONPATH`，包内需有配套的 `vita_drm_core.dll`。不需要复制 `example.py`。

报告流程保留下载的终版原件，下载链接也指向原件。Excel 提取和证书 OCR 使用 `with readable_file(path) as readable:`，离开上下文后不能再使用临时路径。`drmed()` 是保留的命令行原地处理接口，不用于报告下载。

当前 Linux SDK 在 Python 清理完成后的进程退出阶段出现过段错误，因此只在独立子进程里加载。父进程负责超时和清理，子进程在 SDK 清理后退出。认证或文件处理失败时，报告接口返回 HTTP 503，不将失败结果当作明文。

在 `Code` 下执行 `python -m unittest discover -s tests -p test_drm.py` 可离线验证，不使用实际凭据。升级 SDK 后还需在目标环境用授权样本确认可读、原件不变、临时副本清理及子进程退出正常。
