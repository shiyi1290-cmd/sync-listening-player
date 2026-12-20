# 安卓端文档与字幕导入

应用从用户选择的文件读取正文，不调用电脑上的 Office 或 Python。保存临时文件时须保留后缀，读完后由调用方清理。

- `StudyFiles.read(file)`：读取 TXT、MD、JSON、SRT、VTT、DOCX、Word 97–2003 DOC 和带文字层的 PDF。文档限 20 MB，PDF 限 300 页。扫描件需先 OCR；加密文件需先解密。DOCX 读取正文和表格，并识别常见自动编号。PDF 的阅读顺序取决于文件里的文字层，复杂多栏内容建议先另存为纯文本。
- `StudyFiles.subtitles(text, source, target)`：按秒返回 SRT/VTT 时间轴，处理双行中英字幕和两种语言上下顺序。无时间轴时返回空数组。纯外语换行不自动视为双语翻译。
- `StudyFiles.align(segments, text, false)`：依据原文重新分句，将识别词与原文按顺序匹配，补间估算未匹配文字的起止点；原文与录音不一致时，时间点可能有偏差。传入 `true` 时按重叠时间或句子顺序补入译文，不动原时间轴。
- `StudyFiles.questions(text, segments, duration)`：读取 JSON 或题号、选项、答案、定位与解析文本。时间点以音频实际秒数校验；无明确定位时尝试匹配引文。返回以题号为键的对象，并把题干编号挂到匹配的字幕行。

## 依赖和验证

APK 内使用 [PdfBox-Android 2.0.27.0](https://github.com/TomRoush/PdfBox-Android)（Apache-2.0）。打包 AAR 的 classes.jar、assets，Application 或 Activity 初始化时调用 PDFBoxResourceLoader.init(getApplicationContext())。仅处理无加密的文字层，不打包证书签章和加密 PDF 组件。

准备依赖后，在仓库根目录运行：

    python -B -X utf8 android/tests/study_files.py --pdf

要求 JAVA_HOME 指向含 javac 的 JDK。测试使用 `android/build/docs/json.jar`（仅桌面 JVM 需要、APK 用 Android 内置 org.json）。加 --pdf 时需要 Python 的 pypdf 生成测试文件，使用实际 Android PDFBox 解析器和测试替身提供 Android 日志、绘图及资源访问；不等同于设备端验收。测试文档和字幕均为运行时生成的示例，不依赖个人曲库。
