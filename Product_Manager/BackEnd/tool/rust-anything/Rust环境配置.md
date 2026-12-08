# Windows 下的 Rust 环境配置（配合 rust-anything）

> 目标：在 Windows 10/11 上准备可用的 Rust（MSVC）工具链，能编译 `rust-anything` 以及它生成的 napi-rs / PyO3 / JNI 扩展。
> 官方 Windows 说明见 [docs/install.md](https://github.com/erkamyaman/rust-anything/blob/main/docs/install.md#windows)。本目录不含源码，需要本地仓库时按 [使用说明.md](./使用说明.md) 第 2 节克隆。

## 0. 一次性检查清单

```powershell
rustc -Vv
cargo -V
rustup show
rust-anything --version
rust-anything doctor
where.exe link        # 需在 “Developer PowerShell for VS” 中执行
```

全部通过即可跳到 [第 6 节](#6-安装并使用-rust-anything)。

## 1. 安装 Visual Studio Build Tools（MSVC 链接器）

Rust 在 Windows 上默认使用 `x86_64-pc-windows-msvc`，依赖 MSVC 的 `link.exe`。CI 也只验证 MSVC 目标，**不要用 GNU 目标**。

```powershell
winget install --id Microsoft.VisualStudio.2022.BuildTools -e
```

安装器中勾选：

- **使用 C++ 的桌面开发（Desktop development with C++）**
- 右侧确保包含 “MSVC v143 生成工具” 与 “Windows 10/11 SDK”

已有 Visual Studio 且安装了 C++ 工作负载的，可跳过。

## 2. 安装 rustup + stable 工具链

```powershell
winget install --id Rustlang.Rustup -e
```

或从 <https://rustup.rs> 下载 `rustup-init.exe`。安装后**重开终端**：

```powershell
rustup default stable-x86_64-pc-windows-msvc
rustup component add clippy rustfmt
rustc -Vv
cargo -V
```

确认 `rustc -Vv` 输出包含 `host: x86_64-pc-windows-msvc`。

PATH 中应包含：

```text
%USERPROFILE%\.cargo\bin
```

## 3. 国内网络加速（可选）

### 3.1 rustup 下载镜像（用户级环境变量）

```powershell
[Environment]::SetEnvironmentVariable("RUSTUP_DIST_SERVER", "https://rsproxy.cn", "User")
[Environment]::SetEnvironmentVariable("RUSTUP_UPDATE_ROOT", "https://rsproxy.cn/rustup", "User")
```

重开终端后生效。不需要时把两个变量删掉即可：

```powershell
[Environment]::SetEnvironmentVariable("RUSTUP_DIST_SERVER", $null, "User")
[Environment]::SetEnvironmentVariable("RUSTUP_UPDATE_ROOT", $null, "User")
```

### 3.2 crates.io 镜像

新建或编辑 `%USERPROFILE%\.cargo\config.toml`：

```toml
[source.crates-io]
replace-with = "rsproxy-sparse"

[source.rsproxy]
registry = "https://rsproxy.cn/crates.io-index"

[source.rsproxy-sparse]
registry = "sparse+https://rsproxy.cn/index/"

[registries.rsproxy]
index = "https://rsproxy.cn/crates.io-index"

[net]
git-fetch-with-cli = true
```

> 镜像只影响下载源，不改变依赖内容。公司有私有源时按内部规范替换 `rsproxy` 配置。

### 3.3 代理（如需）

```powershell
$env:HTTP_PROXY  = "http://127.0.0.1:7890"
$env:HTTPS_PROXY = "http://127.0.0.1:7890"
```

仅对当前终端生效；长期使用可写入用户环境变量。

## 4. 按需安装源语言运行时

`record` / `diff` / `bench` 会真实执行原实现，迁移哪种语言就装哪种运行时。

| 语言 | 版本要求 | 安装方式 |
| --- | --- | --- |
| Node.js | 22.6+；`profile` 需 24+ | `winget install OpenJS.NodeJS.LTS` |
| Python | 3.9+ | `winget install Python.Python.3.12`（或现有解释器） |
| Go | 1.22+ | `winget install GoLang.Go` |
| Ruby | 3+ | <https://rubyinstaller.org> |
| Java | JDK 17+ | `winget install EclipseAdoptium.Temurin.21.JDK` |
| Kotlin | `kotlinc` | 随 IntelliJ/独立编译器；Android 另需 NDK、`adb` |
| PHP | 8+，启用 `ext-ffi` | <https://windows.php.net> |
| C# | .NET SDK | `winget install Microsoft.DotNet.SDK.8` |
| PowerShell | 7.4+ | `winget install Microsoft.PowerShell` |
| C | MSVC（见第 1 节） | — |

WASM 桥额外需要：

```powershell
rustup target add wasm32-unknown-unknown
cargo install wasm-bindgen-cli --locked   # 版本需与生成的 crate 匹配，build 会提示确切版本
```

## 5. 验证工具链

在 **Developer PowerShell for VS**（开始菜单搜索）中：

```powershell
where.exe link
rustc -Vv
cargo -V
cargo new hello_rust
cd hello_rust
cargo run          # 应输出 Hello, world!
cd ..
Remove-Item hello_rust -Recurse -Force
```

`where.exe link` 能定位到 MSVC 的 `link.exe` 即配置成功。

## 6. 安装并使用 rust-anything

```powershell
cargo install rust-anything
rust-anything setup        # 注册 Agent / MCP（Claude Code、Codex、Cursor、Gemini CLI、OpenCode）
rust-anything doctor       # 检查运行时、Agent 配置、MCP 服务
```

不想装 Rust 工具链也可以用 npm 版二进制：

```powershell
npm install -g rust-anything
```

但真正迁移时仍需 Rust 工具链来编译生成的 crate。

## 7. 常见问题

| 现象 | 处理 |
| --- | --- |
| `error: linker 'link.exe' not found` | 未装 “使用 C++ 的桌面开发”；补装后重开终端，或在 Developer PowerShell 中执行 |
| `can't find crate for 'std'` | 重装当前 target：`rustup target remove x86_64-pc-windows-msvc`，再 `rustup target add x86_64-pc-windows-msvc` |
| `cargo install` 很慢或超时 | 配置第 3 节镜像；或改用 npm / Releases 预编译二进制 |
| 生成扩展后 Node/Python 加载失败 | 确认 `rustc -Vv` 的 host 是 MSVC；确认运行时架构（x64）与编译目标一致 |
| 中文或带空格路径 | 仓库 CI 已覆盖空格与 Unicode 路径；若个别工具仍报错，换成短英文路径 |
| 多版本 Rust 冲突 | `rustup show` 查看 override；用 `rustup override unset` 或 `rustup default stable-x86_64-pc-windows-msvc` |
| 磁盘占用大 | 工具链与 `target/` 缓存通常占数 GB，`cargo clean` 可清理项目构建缓存 |

## 8. 最小可用路径（赶时间版）

1. 装 VS Build Tools（勾选 C++ 桌面开发）。
2. `winget install Rustlang.Rustup` → 重开终端 → `rustup default stable-x86_64-pc-windows-msvc`。
3. 按需装源语言运行时（例如 Python 已有则跳过）。
4. `cargo install rust-anything` → `rust-anything setup` → `rust-anything doctor`。
5. 在项目副本上按 [使用说明.md](./使用说明.md) 第 4 节跑一遍。
