# 同步精听播放器 · Android 1.0.2

[下载 APK（约 412 MB）](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk) · [SHA-256 校验文件](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt) · [Windows 版](../docs/README.zh-CN.md)

**Android 8.0+ · arm64-v8a / x86_64 · 简体中文界面。** 公开版从空曲库开始，使用自己的录音即可。安装包已内置多语种语音识别模型和英译中模型，不用启动电脑、下载模型或填写 API Key。

**English:** [Install the signed APK](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk) and tap **导入音频** to choose an audio file. Leave the transcript and translation blank, then tap **开始导入生成**. The app runs on Android without a desktop server. The UI is in Simplified Chinese. Speech recognition runs locally; built-in translation is English → Simplified Chinese only. The public edition includes no recordings or study history.

## 第一次使用

1. 用安卓文件管理器打开 APK，按系统提示安装。建议预留至少 2 GB 空间，另留出个人录音和缓存所需空间。使用支持现代 JavaScript 的 Android System WebView。
2. 点 **导入音频**，选择录音。没有字幕就把原文和译文留空，点 **开始导入生成**。带中文开场白的英语录音可把音频语种设为「英语」。Android 13 及以上可允许通知以查看任务进度。
3. 生成后，点原文即可从该句播放。底栏可调倍速、重播、单句循环、逐句暂停或 A–B 复读。点「题目」可导入试题、作答、判分并跳到定位句。
4. 自己导入的英译中曲目可逐句 **校译 → 离线重译 → 保存译文**，也可手改。盲听时隐藏校译入口。点右上角 **⋯ → 导出字幕**，选择位置保存 SRT。

支持已有时间轴的 SRT/VTT，也可附带 TXT、Word 或带文字层的 PDF。每段音频上限 250 MB，单份文档上限 20 MB。扫描件需先 OCR。详见[文档与字幕导入](docs/study_files.md)。

## 数据和模型

- 录音、字幕、收藏和作答保存在本机，不和桌面版自动同步。更新时用同签名的新版覆盖安装，不要先卸载。卸载会清除应用私有数据，另存的 SRT 不受影响。
- 语音识别使用 Whisper Base，翻译使用 OPUS-MT。它们与 Windows 版的模型不同。人名、断句和专业术语可能需要校对。第一次翻译会将约 149 MB 模型复制到应用私有目录。
- 内置离线翻译仅支持英语到简体中文。其他语种可导入已有译文，或自行配置兼容的 HTTPS 翻译接口。只有选择在线翻译时才向该服务发送待译文本。
- [语音识别及文档组件说明](licenses/NOTICE.txt) · [翻译模型及运行时](mt/NOTICE.txt) · [离线英译中测试](mt/README.md)

## 从源码构建（Windows）

从仓库根目录运行。需 Python 3.11+、Node.js、curl 和 JDK 17 或 21，设置 JAVA_HOME 指向 JDK 根目录。准备脚本会将 SDK、依赖和模型下载到 android/ 下并核对摘要。构建过程复用桌面版前端源码，不打包桌面服务、个人录音或题库。

~~~powershell
python -m pip install Pillow
python -B -X utf8 android/prepare.py
python -B -X utf8 android/build.py
python -B -X utf8 android/check.py
~~~

输出为 **android/dist/SyncListeningPlayer-1.0.2-Android.apk**。首次自行构建会在 android/private/ 生成本地签名资料，后续构建会复用。请妥善保管，切勿提交。自行构建的包与官方 APK 签名不同。发布维护者可通过 SYNC_LISTENING_SIGNING_DIR 指向已有的签名目录。

## 回归测试

~~~powershell
python -m pip install playwright pypdf
python -m playwright install chromium
python -B -X utf8 android/tests/controls_text.py
python -B -X utf8 android/tests/timeline_test.py
python -B -X utf8 android/tests/phone_ui.py
python -B -X utf8 android/tests/apk_ui.py
python -B -X utf8 android/tests/study_files.py --pdf
~~~

界面测试使用无头 Chromium、合成音频和模拟的安卓文件接口；apk_ui.py 从实际 APK 读取网页和空曲库。文档测试在桌面 JVM 运行。这些测试不能替代实体手机上的解码、键盘和长时间锁屏播放验证。
