# Windows build and installation

This is the machine-specific build record for the Klawing documentation workspace. It records the current hardware, toolchain, model, and local paths. For the reusable installation procedure, see [Aeo DesignFlow’s Windows setup guide](../editor/docs/LLAMA_CPP_SETUP.md); for daily operation, see [the usage guide](../editor/docs/USAGE.md).

## 1. Target machine and known working configuration

The setup recorded for this project is:

| Component | Version / value |
|---|---|
| OS | Windows 10/11 x64 |
| CPU | Intel Core i7-7700HQ |
| GPU | NVIDIA GTX 1050 Mobile, 4 GB VRAM, compute capability 6.1 (`sm_61`) |
| RAM | 32 GB |
| NVIDIA driver | 582.78 |
| CUDA Toolkit | 12.9.2 |
| Compiler | Visual Studio 2022, MSVC v143 x64 |
| llama.cpp source | `D:\Prog\Env\AI\llama.cpp` (record its exact Git commit before rebuilding) |
| llama.cpp output | `D:\Prog\Env\AI\llama.cpp\build\bin\Release\llama-server.exe` |
| Model | `mradermacher/translategemma-4b-it-GGUF:Q4_K_M` |

The CUDA architecture is explicitly set to `61`. Do not replace it with `native` or a newer GPU architecture: the target card is Pascal. NVIDIA removed offline compilation for pre-Turing architectures from CUDA 13.0; CUDA 12.x remains the supported build line for this GPU. NVIDIA identifies driver branch R580 as the final driver branch for Pascal; the recorded 582.78 driver is in that branch.

## 2. Install the build tools

Install these components before building anything:

1. **Visual Studio 2022 Community** or Build Tools. Select the **Desktop development with C++** workload. Ensure these components are installed: MSVC v143 x64/x86 build tools, a Windows 10/11 SDK, C++ CMake tools for Windows, and MSBuild.
2. **CMake** for Windows. Use a current release and ensure `cmake.exe` is on `PATH`.
3. **Git for Windows**. Use HTTPS remotes for the steps below. Git for Windows also supplies an SSH client, but SSH is not required for this build.
4. **NVIDIA driver** and **CUDA Toolkit 12.9.2**. The configured GPU is Pascal (`sm_61`); CUDA 13.x removed offline compilation support for Pascal, so use CUDA 12.x. CUDA 12.9.2 is the latest 12.9 patch listed in NVIDIA’s archive. Confirm that `nvcc.exe` is on `PATH` after installation.
5. **Strawberry Perl** for the native Windows OpenSSL build.
6. **NASM** for OpenSSL's x86-64 assembly routines. Add `nasm.exe` to `PATH`.
7. **Python 3.10 or newer** for Aeo DesignFlow itself.

Open a **Developer PowerShell for VS 2022** after installing Visual Studio. Check the toolchain before continuing:

```powershell
cmake --version
 git --version
cl
nvcc --version
perl -v
nasm -v
py -3 --version
```

The `cl` command must resolve to the Visual Studio x64 compiler. If it does not, the shell is not the Developer PowerShell environment.

## 3. Build OpenSSL for HTTPS support

`llama.cpp` can build without OpenSSL, but the resulting server may not support HTTPS model downloads. The Aeo DesignFlow launcher uses `-hf` with a Hugging Face model identifier, so HTTPS support is required for the configured model source.

The dependency chain is **OpenSSL → Perl + NASM + MSVC**:

- Perl runs OpenSSL's Windows configuration scripts. Strawberry Perl is the recommended distribution.
- NASM assembles optimized x86/x64 routines.
- MSVC and `nmake` compile and install the library.
- OpenSSL's Windows instructions also require the Perl `Text::Template` module. If the OpenSSL configure step reports it missing, install it from the Strawberry Perl prompt with `cpan Text::Template`.

Use the supported OpenSSL 3.5 LTS line. The example below pins 3.5.9 so the build is reproducible; update the tag deliberately when upgrading the dependency.

```powershell
cd D:\Prog\Env\AI
git clone --depth 1 --branch openssl-3.5.9 https://github.com/openssl/openssl.git openssl-src
cd openssl-src

perl Configure VC-WIN64A `
  --prefix=D:/Prog/Env/AI/openssl `
  --openssldir=D:/Prog/Env/AI/openssl/ssl

nmake
nmake test
nmake install
```

Verify the installation:

```powershell
D:\Prog\Env\AI\openssl\bin\openssl.exe version
Test-Path D:\Prog\Env\AI\openssl\include\openssl\ssl.h
Test-Path D:\Prog\Env\AI\openssl\lib\libssl.lib
Test-Path D:\Prog\Env\AI\openssl\lib\libcrypto.lib
```

Add `D:\Prog\Env\AI\openssl\bin` to the user `PATH` so the OpenSSL runtime DLLs can be found by `llama-server.exe`. Restart Developer PowerShell after changing `PATH`.

**OpenSSH is optional and unrelated to the model build.** Git for Windows already includes an SSH client. If your GitHub remote uses an SSH URL and you specifically want the Windows system client/agent, install only the OpenSSH Client capability from an elevated PowerShell:

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
Get-WindowsCapability -Online | Where-Object Name -like 'OpenSSH.Client*'
ssh -V
```

Do not install the OpenSSH Server for this workflow. If your Git remote uses HTTPS, skip OpenSSH entirely. OpenSSH does not fix `HTTPS is not supported`; that error is solved by building `llama.cpp` with OpenSSL.

## 4. Clone and build llama.cpp

The existing machine's llama.cpp checkout is outside this project archive, so its exact commit cannot be inferred here. Record it before making changes:

```powershell
cd D:\Prog\Env\AI\llama.cpp
git status --short
git rev-parse HEAD
```

Keep that SHA with the machine's build notes. Do not run `git pull` as a routine setup step: it changes the source revision and may change CMake options or server behaviour. For a clean machine, clone the repository and check out the recorded SHA explicitly:

```powershell
cd D:\Prog\Env\AI
git clone https://github.com/ggml-org/llama.cpp.git
cd D:\Prog\Env\AI\llama.cpp
git checkout --detach <RECORDED_LLAMA_CPP_COMMIT>
git rev-parse HEAD
```

Configure CUDA, the Pascal architecture, and OpenSSL. Adjust the OpenSSL root only if it was installed elsewhere:

```powershell
cmake -S . -B build `
  -DGGML_CUDA=ON `
  -DCMAKE_CUDA_ARCHITECTURES=61 `
  -DLLAMA_OPENSSL=ON `
  -DOPENSSL_ROOT_DIR=D:/Prog/Env/AI/openssl
```

Build the Release binaries:

```powershell
cmake --build build --config Release -j 4
```

The expected server executable is:

```text
D:\Prog\Env\AI\llama.cpp\build\bin\Release\llama-server.exe
```

Check that CMake detected both optional capabilities:

```powershell
cmake -LA -N build | findstr /I "GGML_CUDA LLAMA_OPENSSL OPENSSL"
& .\build\bin\Release\llama-server.exe --version
```

The configuration must show CUDA enabled and OpenSSL enabled/found. `nvcc --list-gpu-arch` should include `compute_61`; if it does not, the selected CUDA toolkit cannot target this GPU. If the server reports `HTTPS is not supported` for `-hf`, stop and fix OpenSSL detection before changing the model or DesignDocs code. Do not treat a successful CPU-only build as proof that CUDA or HTTPS support works.

## 5. Verify Hugging Face download support

Run the server from the llama.cpp repository directory so that relative runtime files resolve. This reproduces the previous batch-file launch, with the same context size and GPU settings:

```bat
@echo off
SET LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE=ru
SET LLAMA_ARG_CHAT_TEMPLATE_KWARGS_TARGET_LANG_CODE=en

D:\Prog\Env\AI\llama.cpp\build\bin\Release\llama-server.exe ^
  -hf mradermacher/translategemma-4b-it-GGUF:Q4_K_M ^
  --no-mmproj ^
  -c 2024 ^
  -ngl auto ^
  --jinja ^
  --host 127.0.0.1 ^
  --port 8080 ^
  --parallel 1

pause
```

`--cors-origins "http://127.0.0.1:8000"` is not needed for the current editor architecture because browser requests go through the Python workspace API. The workspace forwards translation requests to llama.cpp server-side.
In another PowerShell window:

```powershell
curl.exe http://127.0.0.1:8080/v1/models
```

The response must contain the loaded model. Stop the test server with `Ctrl+C` before launching DesignDocs, unless you want the workspace to reuse the already-running instance.

If HTTPS is working but the model cannot be downloaded, verify the repository/model identifier and Hugging Face connectivity. If HTTPS is not supported, rebuild llama.cpp with `-DLLAMA_OPENSSL=ON` and a valid `OPENSSL_ROOT_DIR`.

The previous working launch used these process environment defaults before starting llama.cpp:

```bat
SET LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE=ru
SET LLAMA_ARG_CHAT_TEMPLATE_KWARGS_TARGET_LANG_CODE=en
```

The local `designdocs.config.json` now carries the same defaults under `llamaServer.environment`. The Python provider also sends `source_lang_code` and `target_lang_code` as request-level `chat_template_kwargs` for every translation; the selected document and target language therefore remain authoritative for an individual request. The environment values are startup defaults for manual/server-side use, not a replacement for the request-level fields. `--cors-origins` is omitted because the browser talks to the Python workspace, which proxies translation requests to llama.cpp.

## 6. Configure DesignDocs

The committed [`designdocs.config.example.json`](../designdocs.config.example.json) contains portable defaults and an empty executable path. On first launch, [`Start_DesignDocs.bat`](../Start_DesignDocs.bat) copies it to the ignored machine-local `designdocs.config.json` if that file does not exist.

Set the local executable path and model identifier:

```json
{
  "executable": "D:\\Prog\\Env\\AI\\llama.cpp\\build\\bin\\Release\\llama-server.exe",
  "host": "127.0.0.1",
  "port": 8080,
  "model": "mradermacher/translategemma-4b-it-GGUF:Q4_K_M",
  "arguments": ["--no-mmproj", "--ctx-size", "2024", "--n-gpu-layers", "auto", "--parallel", "1", "--jinja"],
  "environment": {
    "LLAMA_ARG_CHAT_TEMPLATE_KWARGS_SOURCE_LANG_CODE": "ru",
    "LLAMA_ARG_CHAT_TEMPLATE_KWARGS_TARGET_LANG_CODE": "en"
  }
}
```

The portable example supplies runtime flags, loopback host, and port; it deliberately leaves machine-specific executable and model values empty. The manual test command above mirrors the example's default llama.cpp host/port; if you change them, use the values from this file rather than adding another setting. Keep the model server on `127.0.0.1`; never expose it to the public network. The workspace server has a separate host/port because it is a different process.

Install the Python requirements once:

```powershell
py -3 -m pip install -r editor\requirements.txt
```

Then double-click `Start_DesignDocs.bat` in the project root. The launcher starts llama.cpp if needed and then opens the local Aeo DesignFlow workspace. The model server is optional for reading and editing documents; translation requires it.

## References

- [llama.cpp Windows and CUDA build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)
- [llama.cpp server documentation](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- [OpenSSL Windows build instructions](https://github.com/openssl/openssl/blob/master/NOTES-WINDOWS.md)
- [OpenSSL installation guide](https://github.com/openssl/openssl/blob/master/INSTALL.md)
- [OpenSSL 3.5 LTS source releases](https://openssl-library.org/source/)
- [Strawberry Perl](https://strawberryperl.com/)
- [NASM downloads](https://www.nasm.us/)
- [CUDA Toolkit downloads](https://developer.nvidia.com/cuda-downloads)
- [Visual Studio downloads](https://visualstudio.microsoft.com/downloads/)
