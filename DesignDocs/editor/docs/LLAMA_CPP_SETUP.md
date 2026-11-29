# Build the local llama.cpp translation server on Windows

This guide covers the optional local model service used by Aeo DesignFlow. The editor itself requires Python; llama.cpp is needed only for AI translation. Keep the model server on loopback and configure its executable/model in the host project's ignored `designdocs.config.json`.

Host projects should keep their machine-specific hardware, model, and absolute paths in their own `docs/` directory, outside the reusable editor repository.

## 1. Install the native toolchain

Install:

1. Visual Studio 2022 or Build Tools with **Desktop development with C++**, MSVC x64, Windows SDK, and CMake tools.
2. Current CMake and Git for Windows.
3. Python 3.10 or newer.
4. An NVIDIA driver and a CUDA Toolkit version that supports the target GPU architecture. Do not choose a toolkit by version number alone; check its supported compute capabilities.
5. OpenSSL 3.x only if the server must download Hugging Face models with `-hf` over HTTPS.
6. Strawberry Perl and NASM only when building OpenSSL from source on Windows.

Use a **Developer PowerShell for VS 2022** and verify the compiler environment:

```powershell
cmake --version
git --version
cl
py -3 --version
```

For CUDA builds, also verify:

```powershell
nvcc --version
nvcc --list-gpu-arch
```

Choose `CMAKE_CUDA_ARCHITECTURES` from the target GPU's supported compute capability. NVIDIA removed offline compilation for pre-Turing architectures (including Pascal) in CUDA 13.0. Pascal GPUs must use a CUDA 12.x toolkit; CUDA 12.9.2 is the latest 12.9 patch listed in NVIDIA's archive. Other GPUs should use a compatible currently supported toolkit.

## 2. Build OpenSSL when Hugging Face downloads are required

The `llama.cpp` server can run without OpenSSL. Enable it when the configured model is downloaded from Hugging Face using `-hf` and the server reports that HTTPS is unavailable.

For a native Windows OpenSSL build, the dependency chain is **OpenSSL → Perl + NASM + MSVC**:

- Perl runs OpenSSL's Windows configuration scripts.
- NASM assembles optimized x86/x64 routines.
- MSVC and `nmake` compile and install the library.
- OpenSSL's Windows build may require Perl's `Text::Template` module; install it with `cpan Text::Template` if the configure step reports it missing.

Use the supported OpenSSL 3.5 LTS line. Pin the exact patch version and source commit in the host project's local build record. Example using OpenSSL 3.5.9:

```powershell
$EnvRoot = "D:/tools/ai"
$OpenSslRoot = "$EnvRoot/openssl"

cd $EnvRoot
git clone --depth 1 --branch openssl-3.5.9 https://github.com/openssl/openssl.git openssl-src
cd openssl-src

perl Configure VC-WIN64A `
  --prefix=$OpenSslRoot `
  --openssldir=$OpenSslRoot/ssl

nmake
nmake test
nmake install
```

Verify the installation:

```powershell
& "$OpenSslRoot/bin/openssl.exe" version
Test-Path "$OpenSslRoot/include/openssl/ssl.h"
Test-Path "$OpenSslRoot/lib/libssl.lib"
Test-Path "$OpenSslRoot/lib/libcrypto.lib"
```

Add the OpenSSL `bin` directory to `PATH` if the server needs its runtime DLLs. Restart Developer PowerShell after changing `PATH`.

## 3. Install or build llama.cpp

Record the exact llama.cpp Git commit used by the host project. Do not use an unpinned `master` checkout for a reproducible environment.

```powershell
$EnvRoot = "D:/tools/ai"
cd $EnvRoot
git clone https://github.com/ggml-org/llama.cpp.git
cd "$EnvRoot/llama.cpp"
git checkout --detach <RECORDED_LLAMA_CPP_COMMIT>
git rev-parse HEAD
```

For a CUDA build with HTTPS support, configure the actual GPU architecture and OpenSSL installation:

```powershell
cmake -S . -B build `
  -DGGML_CUDA=ON `
  -DCMAKE_CUDA_ARCHITECTURES=<COMPUTE_CAPABILITY> `
  -DLLAMA_OPENSSL=ON `
  -DOPENSSL_ROOT_DIR=D:/tools/ai/openssl

cmake --build build --config Release -j 4
```

If CUDA or Hugging Face HTTPS downloads are not needed, omit the corresponding options. Build only the capabilities the host project uses.

The expected server binary is normally `build/bin/Release/llama-server.exe` on Windows. Check the configure output and cache:

```powershell
cmake -LA -N build | findstr /I "GGML_CUDA LLAMA_OPENSSL OPENSSL"
& .\build\bin\Release\llama-server.exe --version
```

A successful build alone does not prove that CUDA or HTTPS works. Run a short server smoke test with the actual model source and verify `/v1/models` before configuring the editor.

## 4. OpenSSH is optional

OpenSSH is not a llama.cpp, CUDA, Perl, NASM, or OpenSSL dependency. Git for Windows already includes an SSH client. If the host project's Git remote uses SSH and the Windows system client/agent is desired, install only the **OpenSSH Client** capability from elevated PowerShell:

```powershell
Add-WindowsCapability -Online -Name OpenSSH.Client~~~~0.0.1.0
Get-WindowsCapability -Online | Where-Object Name -like 'OpenSSH.Client*'
ssh -V
```

Do not install OpenSSH Server for this workflow. If the Git remote uses HTTPS, skip OpenSSH entirely. It does not fix an `HTTPS is not supported` error from llama.cpp; that requires OpenSSL support in the llama.cpp build.

## 5. Configure Aeo DesignFlow

The host project contains the portable `designdocs.config.example.json`. On first launch, the host launcher copies it to the ignored machine-local `designdocs.config.json` if necessary.

Set the `llamaServer.executable` path to the built `llama-server.exe`. Keep the configured host on `127.0.0.1`. Set the model identifier and runtime arguments in the same configuration file; do not duplicate the host, port, endpoint, or model in another launcher or environment variable.

The workspace server has its own host/port because it is a separate process. The browser talks to the Python workspace only; Python forwards translation requests to llama.cpp.

Install the editor's Python dependencies from the host project root:

```powershell
py -3 -m pip install -r editor\requirements.txt
```

Then run `Start_DesignDocs.bat`. Reading and editing documents do not require the model server; translation does.

## References

- [llama.cpp Windows/CUDA build guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md)
- [llama.cpp server guide](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md)
- [OpenSSL Windows build notes](https://github.com/openssl/openssl/blob/master/NOTES-WINDOWS.md)
- [OpenSSL 3.5 LTS source releases](https://openssl-library.org/source/)
- [CUDA Toolkit archive](https://developer.nvidia.com/cuda-toolkit-archive)
- [NVIDIA CUDA architecture support](https://developer.nvidia.com/blog/navigating-gpu-architecture-support-a-guide-for-nvidia-cuda-developers/)
- [Strawberry Perl](https://strawberryperl.com/)
- [NASM downloads](https://www.nasm.us/)
