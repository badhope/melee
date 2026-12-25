"""Windows 签名钩子的行为契约：没证书时跳过、有证书时签名并验签、密码不进日志。"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("sign_windows", ROOT / "scripts" / "sign_windows.py")
sign_windows = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(sign_windows)


def _env(tmp_path: Path, **extra: str) -> dict[str, str]:
    target = tmp_path / "binary"
    target.write_bytes(b"MZ")
    tool = tmp_path / "signtool.exe"
    tool.write_text("", encoding="utf-8")
    env = {
        "MELEE_SIGN_CERT": str(tmp_path / "cert.pfx"),
        "MELEE_SIGN_PASSWORD": "s3cret",
        "MELEE_SIGN_SIGTOOL": str(tool),
        "PATH": "",
        "ProgramFiles(x86)": str(tmp_path / "kits"),
    }
    env.update(extra)
    return env


def test_signing_requires_both_certificate_and_password():
    assert sign_windows.signing_configured({}) is False
    assert sign_windows.signing_configured({"MELEE_SIGN_CERT": "a.pfx"}) is False
    assert sign_windows.signing_configured({"MELEE_SIGN_PASSWORD": "pw"}) is False
    assert sign_windows.signing_configured({"MELEE_SIGN_CERT": "a.pfx", "MELEE_SIGN_PASSWORD": "pw"}) is True


def test_sign_file_skips_without_a_certificate(tmp_path, monkeypatch):
    def explode(*args, **kwargs):  # pragma: no cover - 不该被调用
        raise AssertionError("未配置证书时不该执行 signtool")

    target = tmp_path / "melee-setup.exe"
    target.write_bytes(b"MZ")
    assert sign_windows.sign_file(target, env={}, runner=explode) is False


def test_sign_file_runs_sha256_timestamp_sign_then_verify(tmp_path):
    env = _env(tmp_path)
    target = tmp_path / "melee-setup.exe"
    target.write_bytes(b"MZ")
    calls: list[list[str]] = []

    def fake_run(command, capture_output, text):
        calls.append(command)
        return SimpleNamespace(returncode=0, stdout="ok", stderr="")

    assert sign_windows.sign_file(target, env=env, runner=fake_run) is True
    assert len(calls) == 2
    sign_cmd, verify_cmd = calls
    tool = env["MELEE_SIGN_SIGTOOL"]
    assert sign_cmd == [
        tool, "sign",
        "/fd", "SHA256",
        "/tr", sign_windows.DEFAULT_TIMESTAMP,
        "/td", "SHA256",
        "/f", env["MELEE_SIGN_CERT"],
        "/p", "s3cret",
        str(target),
    ]
    assert verify_cmd == [tool, "verify", "/pa", "/v", str(target)]


def test_sign_file_redacts_password_and_fails_when_sign_or_verify_fails(tmp_path):
    env = _env(tmp_path)
    target = tmp_path / "melee-setup.exe"
    target.write_bytes(b"MZ")

    sign_fail = lambda command, **kwargs: SimpleNamespace(returncode=1, stdout="", stderr="bad cert: s3cret?")  # noqa: E731
    with pytest.raises(sign_windows.SigningError) as excinfo:
        sign_windows.sign_file(target, env=env, runner=sign_fail)
    assert "s3cret" not in str(excinfo.value)  # 命令回显里密码必须打码
    assert "***" in str(excinfo.value)

    results = iter([
        SimpleNamespace(returncode=0, stdout="", stderr=""),
        SimpleNamespace(returncode=2, stdout="", stderr="untrusted"),
    ])
    with pytest.raises(sign_windows.SigningError, match="验签失败"):
        sign_windows.sign_file(target, env=env, runner=lambda command, **kwargs: next(results))


def test_find_signtool_prefers_configured_path_and_reports_missing(tmp_path):
    env = _env(tmp_path)
    assert sign_windows.find_signtool(env) == env["MELEE_SIGN_SIGTOOL"]
    missing = dict(env, MELEE_SIGN_SIGTOOL=str(tmp_path / "nope.exe"))
    assert sign_windows.find_signtool(missing) is None
    # PATH 和 Windows Kits 都没有时，sign_file 要给出明确错误
    target = tmp_path / "x.exe"
    target.write_bytes(b"MZ")
    with pytest.raises(sign_windows.SigningError, match="signtool"):
        sign_windows.sign_file(target, env=missing, runner=lambda *a, **k: None)


def test_build_scripts_call_the_shared_signing_hook():
    for rel in ("scripts/build_exe.py", "scripts/build_installer.py"):
        source = (ROOT / rel).read_text(encoding="utf-8")
        assert "from sign_windows import" in source, f"{rel} 没接入共享签名钩子"
        assert "sign_file(" in source and "signing_configured()" in source
        assert "MELEE_SIGN_CERT" in source, f"{rel} 没提示证书环境变量"