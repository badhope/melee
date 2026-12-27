# 发布手册（1.20+）

## Windows 自动构建
推送 `v*` tag 或手动运行 **windows-release** 工作流（`.github/workflows/windows-release.yml`）：
1. 安装 Python、PyInstaller、Inno Setup，依次执行 `scripts/build_exe.py` 与 `scripts/build_installer.py`；
2. 启动 `dist\melee\melee.exe serve`，探测 `/health` 与 `/games`；
3. 用 `scripts/release_checksums.py` 生成并验证 `dist/SHA256SUMS.txt`；
4. 上传便携包、安装器与校验和到 GitHub Actions Artifacts 与 Release。

## 校验和
```bash
python scripts/release_checksums.py write dist
python scripts/release_checksums.py verify dist
```
清单按 `<sha256>  <文件名>` 覆盖 `melee-portable-win64.zip` 与 `melee-setup*.exe`。

## 安装包签名
配置 `MELEE_SIGN_CERT` 与 `MELEE_SIGN_PASSWORD` 后，两个构建脚本会调用 `scripts/sign_windows.py`。发布前执行 `signtool verify /pa dist\melee-setup*.exe`。**拿到受信任证书前必须把 Windows 产物标注为未签名，绝不写成已签名**；自签证书不能冒充公开下载签名。

## 发版演练
1. 构建 → 签名（若已配置）→ `release_checksums.py write` → `verify`。
2. 把已上传产物下载到干净目录 → `verify` → 解压便携包运行 `melee.exe serve`，检查 `/health` 与 `/games`。
3. 三端（GitHub / Gitee / GitCode）推送 `main` 与 `vX.Y.Z` tag，并用 `git ls-remote` 核对。
4. 回滚：三端删除该 tag/release；`main` 用新的 revert commit 回退，禁止强推；在发布说明中保留上一版 `SHA256SUMS.txt`。

回滚 rollback：三端删除 tag/release，main 用新的 revert commit 回退，禁止强推。
