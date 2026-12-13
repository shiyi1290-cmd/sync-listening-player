# Sync Listening Player | 문장별 듣기 연습

[English](../README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · **한국어** · [Français](README.fr.md) · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md)

**[Windows 10/11(x64) 오프라인 설치 파일 다운로드 · v1.0.0](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.0/SyncListeningPlayer-1.0.0-Windows-x64.exe)**

Windows 10 버전 2004 이상 또는 Windows 11의 x64 버전이 필요합니다. 오프라인 음성 인식 및 번역에는 16 GB 메모리를 권장합니다.

**Windows에서 설치하기:** 디스크 여유 공간을 10 GB 정도 확보하세요. EXE 파일 하나만 내려받아 두 번 클릭한 다음 안내에 따라 설치합니다. 처음에는 보관함이 비어 있으니 **导入音频**(오디오 가져오기)을 눌러 준비한 녹음을 추가하세요.

설치 파일에 CPU 실행 환경, 양자화된 Whisper 및 Qwen 모델, 문서 읽기 구성 요소가 들어 있습니다. WebView2가 없으면 자동으로 설치합니다. 로컬 음성 인식과 번역을 위해 Python을 따로 설치하거나 모델을 내려받거나 API 키를 입력할 필요가 없습니다.

가지고 있는 녹음으로 한 문장씩 듣기 연습을 할 수 있습니다. 자막을 클릭하면 해당 문장을 다시 재생합니다. 먼저 자막을 가리고 들어 본 뒤, 잘 들리지 않는 문장에 별표를 표시해 그 문장들만 반복해서 들어 보세요. 브라우저나 Windows 데스크톱에서 실행할 수 있습니다.

**음성 인식 및 번역 지원 언어:** 한국어, 중국어, 영어, 일본어, 프랑스어, 독일어, 스페인어, 러시아어. 화면은 중국어 간체로 표시됩니다. 이 안내서에서는 화면에 보이는 버튼 이름을 함께 표기했습니다.

![기차역 안내 방송을 영어와 중국어 자막으로 듣고 문제를 푸는 화면](player.png)

## 첫 녹음으로 연습하기

1. **导入音频**(오디오 가져오기)을 눌러 녹음을 선택합니다. 저장할 프로젝트도 지정할 수 있습니다.
2. SRT나 VTT가 있다면 **完整原文**(원문)에 넣고 녹음 언어를 직접 선택하세요. 자동 번역을 끄면 기존 자막의 시간 정보를 사용하므로 별도의 모델을 내려받지 않아도 됩니다.
3. **开始导入生成**(가져오기 시작)을 누릅니다. 자막이 나타나면 듣고 싶은 문장을 클릭하세요. 다른 문장을 보려고 스크롤하더라도 8초 동안 조작하지 않으면 재생 중인 문장으로 돌아갑니다.

| 입력 | 지원 형식 |
| --- | --- |
| 오디오, 최대 250 MB | MP3, M4A, WAV, FLAC, OGG, AAC, MP4, WebM, Opus |
| 원문 또는 번역문, 각각 최대 20 MB | TXT, DOCX, DOC, 텍스트를 선택할 수 있는 PDF, SRT, VTT |
| 문제, 최대 20 MB | TXT, Markdown(.md), JSON, DOCX, DOC, 텍스트를 선택할 수 있는 PDF |

PDF는 최대 300쪽까지 지원합니다. 스캔한 자료는 먼저 OCR로 문자를 인식하세요. **完整译文**(번역문)에 번역 파일을 넣으면 자동 번역 대신 해당 번역문을 원문에 맞춰 표시합니다.

번역이 필요하면 번역 언어와 **本地模型离线翻译**(오프라인 번역)를 선택하세요. 음성 인식만 하려면 번역 설정을 기본값으로 두세요.

로컬 모드에서는 녹음과 텍스트를 컴퓨터 안에서 처리합니다. OpenAI 호환 번역 API를 선택하면 번역할 텍스트가 지정한 서비스로 전송됩니다. 인명과 전문 용어는 원문과 대조해 보세요.

## 문제와 해설 추가하기

녹음을 가져올 때 문제 한 세트를 첨부하거나 기존 녹음에서 **上传题目/解析**(문제 및 해설 올리기)을 선택하세요. 문제 번호와 선택지 문자는 유지해야 합니다. 정답, 재생 시점, 해설은 선택 사항입니다. 아래 영문 항목명은 그대로 사용하세요.

```text
1. 열차는 몇 번 승강장에서 출발합니까?
A) 2번 승강장
B) 4번 승강장
Answer: B
Location: 00:10
Explanation: 출발 승강장이 2번에서 4번으로 변경되었습니다.
```

재생 시점은 녹음에 맞게 수정하세요. **核对答案**는 정답이 있는 문제만 채점합니다. **跳到定位句**를 누르면 정답의 근거가 되는 문장을 다시 들을 수 있습니다. 문제가 없으면 문제 패널이 숨겨집니다.

## 재생과 보관함

| 키 | 동작 |
| --- | --- |
| `Space` · `E` | 재생 또는 일시 정지 · 현재 문장 다시 듣기 |
| `K` / `J` · `←` / `→` | 이전 / 다음 문장 · 5초 뒤로 / 앞으로 |
| `R` · `A` / `B` · `Esc` | 한 문장 반복 · 구간 시작점과 끝점 지정 · 구간 해제 |
| `[` / `]` · `1`–`4` | 속도 조절 · 두 언어, 원문만, 번역문만, 자막 가리기 |
| `/` · `?` | 자막 검색 · 단축키 보기 |

**管理曲库**(보관함 관리)에서 녹음을 다른 프로젝트로 옮길 수 있습니다. 프로젝트만 삭제하면 녹음은 미분류로 이동합니다. 녹음을 삭제하면 보관함의 오디오 사본과 자막도 삭제됩니다. 이중 언어 자막이 필요하다면 먼저 `.srt`로 내려받으세요.

## 자주 묻는 질문

- **보관함은 어디에 저장되나요?** Windows 설치 버전의 기본 경로는 `%LOCALAPPDATA%\Programs\SyncListeningPlayer`이고 소스 코드로 실행하면 `listening_player/`에 저장됩니다. 프로그램을 제거해도 보관함과 설정은 남지만, 먼저 `uploads/`, `data/`, `subtitles/`, `library_projects.json`을 백업하는 것이 좋습니다. 별표, 답안, 재생 위치는 브라우저나 데스크톱 앱의 프로필에 저장됩니다.
- **자막이 있는데도 Whisper가 필요한가요?** SRT나 VTT를 사용한다면 자동 감지 대신 녹음 언어를 직접 지정하세요. 시간 정보가 없는 원문을 동기화하려면 Whisper가 필요합니다.
- **시험 안내를 건너뛰려면 어떻게 하나요?** **隐藏说明**은 안내로 인식한 부분의 자막과 음성을 건너뜁니다. **跳过答题停顿**은 답안 작성용으로 감지한 무음 구간을 건너뜁니다. 원본 녹음은 바뀌지 않습니다.

## 소스 코드로 실행하는 경우에만 필요한 단계

Windows 설치 파일을 사용했다면 아래 과정은 건너뛰세요. 소스 코드로 실행하려면 Python 3.10 이상이 필요합니다. 소스 코드 압축 파일에는 모델 가중치와 녹음이 포함되어 있지 않습니다.

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

가상 환경을 만들고 활성화합니다. **Windows 명령 프롬프트:**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux(Bash 또는 Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

문서와 오디오를 불러오는 데 필요한 패키지를 설치하고 로컬 서버를 시작합니다.

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

기본 주소는 `http://127.0.0.1:8765`입니다. 포트가 사용 중이면 터미널에 표시된 주소를 여세요. `Ctrl+C`를 누르면 서버가 종료됩니다. 자막이 있어도 오디오를 가져오려면 PyTorch를 포함한 오디오 처리 패키지가 필요합니다.

## 소스 코드 버전용 모델 내려받기

오디오만 있거나, 언어를 자동으로 감지하거나, 시간 정보가 없는 원문을 녹음에 맞추려면 먼저 Whisper를 내려받으세요.

```sh
python listening_player/scripts/download_models.py --model whisper
```

오프라인 번역을 사용하려면 Qwen도 내려받고 **本地模型离线翻译**(로컬 모델로 번역)를 선택하세요.

```sh
python listening_player/scripts/download_models.py --model qwen
```

기본 다운로드 경로는 ModelScope입니다. 각 명령 끝에 `--source huggingface`를 붙이면 Hugging Face에서 내려받습니다. 모델은 `listening_player/models/`에 저장됩니다. 별도의 Python 환경에서 인식 작업을 실행하려면 `LISTENING_ASR_PYTHON` 환경 변수에 해당 Python 실행 파일의 경로를 지정하세요.

## 소스 코드로 Windows 앱 실행, 빌드 및 테스트

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

`python listening_player/build_exe.py`로 빌드합니다. EXE는 `listening_player/` 안에서 `web/`, `scripts/` 폴더와 함께 사용하세요. 오디오를 가져올 때는 앞서 설정한 Python 환경이 필요합니다.

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

화면 예시에는 직접 작성한 연습용 대본을 사용했습니다. 소스 코드 라이선스: [MIT](../LICENSE).
