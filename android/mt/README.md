# 安卓离线英译中

在仓库根目录运行下列命令。只在构建前下载模型；应用内运行不依赖电脑、网络或 Google Play 服务。

~~~powershell
python android/mt/fetch.py
python android/mt/fetch.py --verify
~~~

模型和词表固定为 [OPUS-MT en→zh INT8](https://huggingface.co/ukrbublik/opus-mt-en-zh-int8-shift-att/tree/5222c3a40932f04a0864804a68c766746a7b7a56)，共 148,567,358 字节。脚本逐文件校验 SHA-256。将 assets/mt 下三个文件解压到同一个私有目录，传给 Translator(File)。每个任务只创建一次实例，在工作线程中按顺序翻译，结束时关闭。只支持英语到简体中文，不能把桌面版的 Qwen 权重放进这个目录。

测试需 Python 3、curl 和 JDK 17 或 21。运行时按需设置 MT_JAVAC 和 MT_JAVA，分别指向 javac 和 java 可执行文件。Windows 上若旧版 JBR 自带的 VC++ 运行时无法加载 ONNX Runtime，换用新版 JDK 测试，不要替换 IDE 的 DLL。

~~~powershell
python android/mt/fetch.py --desktop
python android/tests/mt_smoke.py
~~~

测试用 Android AAR 编译 Translator，在桌面 JVM 上运行同版本 ONNX Runtime 和同一份模型，检查空文本、常见口语、交通、问路、翻书指令以及跨段落长句。它检查译文关键词，不能替代人工校对或安卓真机验收。机器翻译可能增译或漏译。授权和来源见 NOTICE.txt 及同目录许可证。
