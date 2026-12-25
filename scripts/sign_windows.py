#!/usr/bin/env python
"""Windows 构建的可选 Authenticode 签名钩子。

为什么单独成脚本：证书属于发布者身份，不能进仓库，也不该把签名逻辑散在
两个构建脚本里。证书就绪后设置环境变量即可，构建脚本自动调用：

    MELEE_SIGN_CERT=C:\\keys\\melee.pfx
    MELEE_SIGN_PASSWORD=...
    # 可选：
    MELEE_SIGN_SIGTOOL=C:\\path\\signtool.exe
    MELEE_SIGN_TIMESTAMP=http://timestamp.digicert.com

没有证书时 `signing_configured()` 为 False，构建脚本跳过签名并提示安装包未签名；
这不会阻断本地构建。签名结果仍要用 `signtool verify /pa /v <file>` 复核，
所以这里签完会再跑一次 verify；失败直接让构建失败，绝不把未签名/坏签名当成功。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

DEFAULT_TIMESTAMP = "http://timestamp.digicert.com"
REQUIRED_ENV = ("MELEE_SIGN_CERT", "MELEE_SIGN_PASSWORD")


class SigningError(RuntimeError):
    """签名或验签失败。"""


def _env(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if env is None else env


def signing_configured(env: Mapping[str, str] | None = None) -> bool:
    """是否提供了签名证书路径与密码；两者缺一就按未配置处理。"""
    values = _env(env)
    return all(values.get(name, "").strip() for name in REQUIRED_ENV)


def find_signtool(env: Mapping[str, str] | None = None) -> str | None:
    """查找 signtool.exe：显式变量 → PATH → 已安装的 Windows SDK 新版。"""
    values = _env(env)
    explicit = values.get("MELEE_SIGN_SIGTOOL", "").strip()
    if explicit:
        return explicit if Path(explicit).exists() or shutil.which(explicit) else None
    for name in ("signtool.exe", "signtool"):
        found = shutil.which(name)
        if found:
            return found
    kits_root = Path(values.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    if kits_root.is_dir():
        candidates = sorted(kits_root.glob("*/x64/signtool.exe"), reverse=True)
        if candidates:
            return str(candidates[0])
    return None


def build_sign_command(
    signtool: str,
    target: str | Path,
    *,
    cert: str,
    password: str,
    timestamp: str = DEFAULT_TIMESTAMP,
) -> list[str]:
    """Authenticode 签名命令：SHA-256 摘要 + RFC 3161 时间戳。"""
    return [
        signtool,
        "sign",
        "/fd", "SHA256",
        "/tr", timestamp,
        "/td", "SHA256",
        "/f", cert,
        "/p", password,
        str(target),
    ]


def build_verify_command(signtool: str, target: str | Path) -> list[str]:
    return [signtool, "verify", "/pa", "/v", str(target)]


def redacted_command(command: Sequence[str]) -> str:
    """给日志看的命令文本：隐藏 `/p` 后面的密码。"""
    parts = list(command)
    for index, part in enumerate(parts[:-1]):
        if part == "/p":
            parts[index + 1] = "***"
    return " ".join(parts)


def _run(command: Sequence[str], *, runner: Any | None = None) -> Any:
    run = runner or subprocess.run
    return run(list(command), capture_output=True, text=True)


def sign_file(
    target: str | Path,
    *,
    env: Mapping[str, str] | None = None,
    runner: Any | None = None,
) -> bool:
    """按环境变量给一个 PE 文件签名并验签。

    - 返回 False：没有配置证书（调用方打印未签名提示即可）。
    - 返回 True：签名且 `signtool verify /pa /v` 通过。
    - 抛 SigningError：找不到目标/工具，或 signtool 返回非零。
    """
    if not signing_configured(env):
        return False
    values = _env(env)
    path = Path(target)
    if not path.exists():
        raise SigningError(f"签名目标不存在：{path}")
    signtool = find_signtool(values)
    if signtool is None:
        raise SigningError(
            "配置了 MELEE_SIGN_CERT 但找不到 signtool.exe；请安装 Windows SDK 或设置 MELEE_SIGN_SIGTOOL"
        )
    cert = values["MELEE_SIGN_CERT"].strip()
    password = values["MELEE_SIGN_PASSWORD"]
    timestamp = values.get("MELEE_SIGN_TIMESTAMP", DEFAULT_TIMESTAMP).strip() or DEFAULT_TIMESTAMP

    sign_cmd = build_sign_command(signtool, path, cert=cert, password=password, timestamp=timestamp)
    sign_result = _run(sign_cmd, runner=runner)
    if sign_result.returncode != 0:
        detail = (sign_result.stderr or sign_result.stdout or "").strip()[-400:]
        detail = detail.replace(password, "***") if password else detail
        raise SigningError(f"签名失败（{redacted_command(sign_cmd)}）：{detail}")

    verify_cmd = build_verify_command(signtool, path)
    verify_result = _run(verify_cmd, runner=runner)
    if verify_result.returncode != 0:
        detail = (verify_result.stderr or verify_result.stdout or "").strip()[-400:]
        detail = detail.replace(password, "***") if password else detail
        raise SigningError(f"验签失败（{path.name}）：{detail}")
    return True


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"-h", "--help"}:
        print("用法：python scripts/sign_windows.py <exe> [<exe>...]")
        return 0 if args else 2
    if not signing_configured():
        print("未配置 MELEE_SIGN_CERT / MELEE_SIGN_PASSWORD，跳过签名")
        return 0
    try:
        for item in args:
            sign_file(item)
            print(f"signed: {item}")
    except SigningError as exc:
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())