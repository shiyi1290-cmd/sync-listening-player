# Windows offline build — v1.0.3

The installed app runs from a **private 64-bit CPython** directory. It does not change PATH, require a GPU or use a system copy of Python. The launcher starts the same desktop entry point as the source release, pointing audio jobs at the bundled worker. Model installation runs during Setup, not on first use.

## Layout on the build machine

Use a clean staging directory outside the source tree. Never build from a personal library. The Inno Setup script expects the following layout under the directory passed in as `Bundle`:

```text
stage/
  SyncListeningPlayer.exe
  desktop_app.py   server.py   LICENSE
  assets/   scripts/   web/
  runtime/           CPython 3.12.10 Windows embeddable package, x64
    Lib/site-packages/
  models/
    whisper-large-v3-turbo/     JSON and tokenizer files only
    Qwen2.5-1.5B-Instruct/       JSON and tokenizer files only
notices/                       third-party license and attribution text files
downloads/WebView2.exe         Microsoft Evergreen Standalone Installer x64
packages/
  whisper-large-v3-turbo.slpw
  Qwen2.5-1.5B-Instruct.slpw
```

1. Copy the listed app files from `listening_player/` and the repository license. Put `weights.py` next to the other scripts in `stage/scripts/`. Do not include machine configuration, the browser profile, uploaded audio, tasks, exam files, development tools or credentials.
2. Extract [CPython for Windows](https://www.python.org/downloads/windows/) into `stage/runtime/`. Set `python312._pth` to the following five lines. Importing the user's site is intentionally disabled.

   ```text
   python312.zip
   .
   Lib/site-packages
   ..
   ../scripts
   ```

3. Use a 64-bit Windows build environment to populate the private site-packages with the versions in `runtime-requirements.txt` (PyTorch CPU). The release was built with binary wheels plus a pure Python wheel for proxy-tools. Include the corresponding Microsoft Visual C++ runtime files beside the interpreter and retain the Python and dependency licenses. Verify the Microsoft signature on the [WebView2 standalone installer](https://developer.microsoft.com/microsoft-edge/webview2/).
4. Compile `Launcher.cs` with the .NET Framework C# compiler, e.g. from this directory, replacing paths as needed:

   ```bat
   csc /nologo /target:winexe /platform:x64 /optimize+ /reference:System.Windows.Forms.dll /win32icon:stage\assets\app_icon.ico /out:stage\SyncListeningPlayer.exe Launcher.cs
   ```

5. Obtain the original weight files as described in the source installation guide. On a build machine with NumPy, run the following for each model, replacing NAME with the directory name. Pack **only** existing local model files. The build does not send audio to a service.

   ```bat
   python weights.py pack models\NAME\model.safetensors packages\NAME.slpw
   ```

   The matrices are quantized in groups of 64 weights, using 6 bits for Whisper and 5 for Qwen. The archive contains the SHA-256 of the reconstructed tensor file. Setup validates this digest before replacing each packed file. The resulting safetensors files use the original numeric types, not the original precision. Do not overwrite your source models.

6. Compile with Inno Setup 7.1.1 x64: `ISCC.exe /DBundle=D:\Build\SyncPlayer setup.iss`. The installer is written under `out/`. Inspect its inventory, verify the model licenses, then test installation, playback, import, translation and uninstallation in an isolated directory before distribution.

## Test

On an isolated Windows machine, run the installed `SyncListeningPlayer.exe --smoke-test` and check its exit code. To capture the detailed result, run `runtime\python.exe -I -B -X utf8 desktop_app.py --smoke-test --port 0`. For the full test import an audio clip without a transcript, set the language to automatic, select local translation and check the bilingual result. Test a second clip with an SRT and explicit language. Uninstalling should leave the generated library intact.

On Windows, launch from both installed shortcuts. Check that the taskbar and title bar use the player icon rather than the Python icon, and that opening the second shortcut brings the same window to the front. Keep the two shortcut AppUserModelIDs in sync with `WINDOWS_APP_ID` in the desktop entry point across upgrades.

## 1.0.3 installation checks

The installer ships both SLPW1 archives. It expands each into a unique staging file,
checks the reconstructed digest and applies optional Windows LZX file compression
on the staging file only. On unsupported volumes it keeps the regular file.
It checks the digest again before replacing the active model. The two models
remain standard safetensors files. No network access or extra runtime is needed.

After a clean install, import audio with no transcript, then a bilingual SRT,
and test filling missing translations on a custom track. Preserve the user's
existing translations, timestamps and answers when testing an upgrade.

Setup budgets extra disk space for both model expansion and the optional
compression scratch space. It releases each archive as soon as that model is
ready. If a compression attempt damages the temporary output, Setup re-expands
that model once without compression before considering replacement.

For 1.0.3, also run the optional isolated browser checks from the repository
root: `python listening_player/tests/browser_playback.py --channel msedge`.
Verify mixed single- and double-line cues, refresh an import while a JSON
question sheet is attached, and check that a second server cannot delete
a track during a local translation job. Use a disposable library, not user data.
