<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <a href="README.zh-CN.md">简体中文</a> &middot;
    <a href="README.ja.md">日本語</a> &middot;
    <strong>한국어</strong> &middot;
    <a href="README.fr.md">Français</a> &middot;
    <a href="README.de.md">Deutsch</a> &middot;
    <a href="README.es.md">Español</a> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    어학 시험 대비, 팟캐스트, 인터뷰, 섀도잉을 위한 문장 단위 오프라인 정청 플레이어.<br />
    원문 유무와 관계없이 내 오디오를 가져와 동기화 자막, 로컬 번역, 블라인드 듣기, 문제 풀이를 한곳에서 연습할 수 있습니다.
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Windows x64 오프라인 설치 파일 다운로드 (v1.0.3 &middot; 약 1.92 GB)</strong></a><br />
        <sub>독립 CPU 런타임 + 양자화 Whisper &amp; Qwen 모델 포함 &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10 (2004 이상) / Windows 11 x64 &middot; 여유 공간 10 GB 및 16 GB RAM 권장</sub><br />
        <sub><strong>중국어 간체 UI</strong> &middot; 8개 언어 음성 전사 및 번역 지원 (한 / 영 / 중 / 일 / 불 / 독 / 서 / 러)</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Android APK 다운로드 (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0 이상 · 중국어 간체 UI · 오프라인 음성 인식 및 영어 → 중국어 간체 번역</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">Android 사용 안내</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![동기화된 영중 자막과 듣기 문제가 함께 표시된 역 안내 방송 연습 화면](player.png)

> **UI 언어 안내:** 앱 인터페이스는 **중국어 간체**로 제공됩니다. 음성 전사와 번역은 한국어, 영어, 중국어, 일본어, 프랑스어, 독일어, 스페인어, 러시아어 8개 언어를 지원합니다. 아래 설명에는 실제 화면의 중국어 버튼명을 함께 표기했습니다.

## Windows 빠른 시작

1. **설치:** `SyncListeningPlayer-1.0.3-Windows-x64.exe`를 내려받아 실행한 뒤 설치 마법사를 따릅니다. 전용 CPU 런타임, 양자화된 Whisper·Qwen 모델, 문서 리더가 포함되어 있으며 필요 시 WebView2도 자동 설치됩니다. 별도의 Python 설치, 모델 다운로드, API 키가 필요하지 않습니다.
2. **오디오 가져오기:** 처음 실행하면 라이브러리는 비어 있습니다(외부 음원이나 문제집은 포함되지 않음). **导入音频**(오디오 가져오기)를 클릭해 오디오 파일과 선택적으로 프로젝트를 지정합니다.
   - **원문이 없어도 바로 사용:** 오디오만 넣어도 언어 감지, 문장별 타임스탬프 생성, 로컬 번역이 자동으로 진행됩니다.
   - **원문이나 자막이 있는 경우:** 일반 문서나 `SRT`/`VTT` 파일을 **完整原文**(원문)에 넣습니다. 언어 신뢰도가 높은 `SRT`/`VTT`는 기존 타임스탬프를 그대로 활용하고 Whisper 재인식을 건너뜁니다. 직접 준비한 번역문이 있다면 **完整译文**(번역문)에 넣어 자동 번역 대신 정렬할 수 있습니다.
   - **번역 설정:** 로컬 번역 모델이 감지되면 최초 가져오기 시 **自动生成双语（本地翻译）**(로컬 이중언어 번역)가 기본 선택됩니다. 원문과 타임스탬프만 필요하면 **仅原文和时间轴**(원문과 타임스탬프만)로 바꾸고, 외부 API를 쓰려면 **自定义在线翻译（OpenAI 兼容 API）**를 선택하세요.
3. **연습 시작:** **开始导入生成**(가져오기 시작)을 클릭합니다. 자막이 생성되면 원하는 문장을 눌러 처음부터 다시 들을 수 있습니다. 직접 스크롤한 뒤 8초 동안 조작이 없으면 현재 재생 문장으로 자동 복귀합니다(**回到当前句**로 즉시 이동 가능).

### 지원 형식

| 항목 | 제한 | 지원 형식 |
| --- | --- | --- |
| 오디오 | 최대 250 MB | `MP3`, `M4A`, `WAV`, `FLAC`, `OGG`, `AAC`, `MP4`, `WebM`, `Opus` |
| 원문 / 번역문 | 파일당 최대 20 MB | `TXT`, `DOCX`, `DOC`, 텍스트 기반 `PDF`(최대 300쪽), `SRT`, `VTT` |
| 문제 및 해설 | 최대 20 MB(또는 직접 붙여넣기) | `TXT`, `Markdown (.md)`, `JSON`, `DOCX`, `DOC`, 텍스트 기반 `PDF` |

스캔된 PDF는 가져오기 전에 먼저 OCR을 실행해 주세요.

### 개인정보 보호 및 오프라인 처리

로컬 모드는 Windows 데스크톱 창 또는 로컬 브라우저에서 완전히 기기 내부로 동작하며 오디오와 텍스트를 외부로 보내지 않습니다. **自定义在线翻译（OpenAI 兼容 API）**를 직접 선택하고 공급자를 설정한 경우에만 번역할 텍스트가 해당 서비스로 전송됩니다. 자동 전사·번역 결과의 고유명사와 전문 용어는 원문과 대조해 확인하는 것을 권장합니다.

## 주요 기능

v1.0.3에서는 일부 문장에만 번역이 있는 자막 처리, 재생 위치 저장, 마지막 문장 반복, A–B 구간 밖의 근거 문장으로 이동하는 기능을 수정했습니다. 가져오기 중단 처리, 반복 발화 인식, 문맥을 반영한 짧은 문장 번역도 개선했습니다.

- **최초 가져오기 시 로컬 번역 기본 활성화:** 로컬 번역 모델이 준비되어 있으면 처음 가져올 때 **自动生成双语（本地翻译）**가 기본 선택되며, 모델이 없을 때만 **仅原文和时间轴**로 전환됩니다.
- **누락된 번역 문장만 보완:** 가져온 트랙에 번역이 비어 있는 문장이 있으면 이중언어 모드 도구 모음의 **本地补译** 버튼으로 빠진 문장만 로컬 번역합니다. 기존 번역, 타임스탬프, 문제는 그대로 유지됩니다.
- **문장별 자동 일시정지 (`逐句暂停`):** 한 문장이 끝날 때마다 자동으로 멈춰 섀도잉, 받아쓰기, 정독 연습에 유용합니다. `Space`를 누르면 다음 문장으로 이어집니다.
- **블라인드 듣기 개선 (`盲听`):** 가려진 문장 카드를 클릭해도 텍스트가 열리지 않고 해당 문장 오디오만 다시 재생합니다. 확인이 필요할 때만 카드 오른쪽 위의 눈 아이콘으로 표시/숨김을 전환하세요.
- **고신뢰 SRT / VTT 재인식 생략:** 언어 신호가 뚜렷한 `SRT`/`VTT` 자막은 전체 Whisper 재전사를 건너뛰고 실제 음성 경계에 맞춰 타이밍을 보정합니다(이중언어 자막 자동 분리 지원).
- **긴 원문 정렬:** 긴 텍스트(`TXT`, `DOCX`, `DOC`, 텍스트 `PDF`)를 토큰 시퀀스 매칭으로 Whisper 타임스탬프에 맞춰 정렬하며 사용자가 제공한 원문 표현을 유지합니다.
- **원문 없이도 사용 가능:** 순수 오디오 파일만으로도 문장 동기화 자막과 로컬 번역을 생성할 수 있습니다.

## 문제 및 해설과 함께 연습하기

오디오를 가져올 때 문제 세트를 함께 첨부하거나, 기존 트랙의 도구 모음에서 **+ 上传题目/解析**(문제/해설 업로드)를 클릭하세요(오른쪽 패널의 **更新题目**에서 수정 또는 초기화 가능). 문제 번호와 보기 기호는 유지해야 하며 정답, 위치(타임스탬프 또는 원문 구절), 해설은 선택 사항입니다. 아래 영어 라벨을 그대로 사용할 수 있습니다.

```text
1. 열차는 어느 승강장에서 출발합니까?
A) 2번 승강장
B) 4번 승강장
Answer: B
Location: 00:10
Explanation: 출발 승강장이 2번에서 4번으로 변경되었습니다.
```

`Location`에는 녹음 내 시간 또는 해당 문장을 입력합니다. **核对答案**(정답 확인)은 정답이 포함된 문항만 채점하며, **跳到定位句**(근거 문장으로 이동)를 누르면 관련 문장을 재생합니다. 문제가 없는 트랙에서는 오른쪽 문제 패널이 자동으로 숨겨집니다.

## 단축키 및 라이브러리 관리

| 키 | 동작 |
| --- | --- |
| `Space` · `E` | 재생 / 일시정지 (**逐句暂停** 활성 시 다음 문장) · 현재 문장 다시 듣기 |
| `↑` / `↓` 또는 `K` / `J` | 이전 문장 / 다음 문장 |
| `←` / `→` | 5초 뒤로 / 5초 앞으로 |
| `[` / `]` | 재생 속도 느리게 / 빠르게 (`0.75x` – `1.5x`) |
| `R` | 한 문장 반복 (**单句循环**) 전환 |
| `A` / `B` · `Esc` | A–B 구간 시작 / 끝 설정 · 반복 및 검색 해제 |
| `1`–`4` | 이중언어 (**双语**) / 원문만 / 번역문만 / 블라인드 (**盲听**) |
| `/` · `?` | 자막 검색 · 단축키 도움말 열기 / 닫기 |

- **즐겨찾기 집중 반복:** 어려운 문장에 별표를 누른 뒤 **只看收藏**(즐겨찾기만 보기)과 **循环收藏句**(즐겨찾기 문장 반복)로 반복 훈련할 수 있습니다.
- **프로젝트 관리 및 내보내기:** **新建项目**(새 프로젝트)와 **管理曲库**(라이브러리 관리)에서 트랙을 분류·일괄 이동·삭제합니다. 프로젝트를 삭제하면 소속 트랙은 미분류로 이동합니다. 트랙을 삭제하면 라이브러리 복사본과 자막이 삭제되므로 보관할 이중언어 자막은 먼저 **.srt** 버튼으로 내려받으세요.

## 자주 묻는 질문 및 데이터 저장 위치

- **라이브러리는 어디에 저장되나요?** Windows 설치 버전의 기본 경로는 `%LOCALAPPDATA%\Programs\SyncListeningPlayer`, 소스 버전은 `listening_player/`입니다. 프로그램을 제거해도 개인 라이브러리와 설정은 유지되지만 `uploads/`, `data/`, `subtitles/`, `library_projects.json`을 미리 백업하는 것이 좋습니다. 별표, 답안, 재생 위치는 데스크톱 앱 또는 브라우저 프로필에 저장됩니다.
- **SRT / VTT가 있는데도 Whisper가 실행되는 이유는?** 자막이 매우 짧거나 언어 자동 감지 신호가 모호한 경우 음성 언어를 직접 지정해 주세요. 타임스탬프가 없는 일반 원문은 정렬을 위해 항상 Whisper가 필요합니다.
- **시험 안내 음성과 긴 정지 구간을 건너뛸 수 있나요?** **隐藏说明**(안내 숨기기)을 켜면 인식된 시험 안내 구간을 숨기고 건너뛰며, **跳过答题停顿**(풀이 공백 건너뛰기)은 문항 사이 긴 무음을 건너뜁니다. 두 옵션 모두 원본 오디오를 변경하지 않습니다.

## 소스에서 실행 및 개발

Windows 오프라인 설치 파일을 사용한다면 이 섹션은 건너뛰어도 됩니다. 소스 실행에는 **Python 3.10 이상**이 필요하며 저장소에는 모델 가중치나 오디오가 포함되어 있지 않습니다.

<details>
<summary><strong>소스 설치, 모델 다운로드, Windows 데스크톱 빌드 및 테스트 보기</strong></summary>

### 1. 저장소 복제 및 가상 환경 설정

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows (명령 프롬프트):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash 또는 Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. 의존성 설치 및 로컬 서버 실행

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

기본적으로 브라우저에서 `http://127.0.0.1:8765`가 열립니다(포트 사용 중이면 터미널에 출력된 주소 사용). 종료는 `Ctrl+C`입니다. 자막을 직접 넣더라도 가져오기 의존성에는 PyTorch가 포함됩니다.

### 3. 소스 버전용 로컬 모델 다운로드

오디오 단독 가져오기, 언어 자동 감지, 타임스탬프 없는 원문 정렬에는 Whisper를 한 번 내려받습니다:

```sh
python listening_player/scripts/download_models.py --model whisper
```

오프라인 로컬 번역도 사용하려면 Qwen을 추가로 내려받고 **自动生成双语（本地翻译）**를 선택하세요:

```sh
python listening_player/scripts/download_models.py --model qwen
```

기본 다운로드는 ModelScope를 사용하며, 명령 끝에 `--source huggingface`를 붙이면 Hugging Face에서 내려받습니다. 모델은 `listening_player/models/`에 저장됩니다. 음성 인식 워커가 별도 Python 환경을 쓰는 경우 `LISTENING_ASR_PYTHON`에 해당 Python 실행 파일 경로를 지정하세요.

### 4. Windows 데스크톱 앱 실행, 패키징 및 테스트

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

`python listening_player/build_exe.py`로 실행 파일을 빌드한 뒤 `listening_player/` 폴더 안의 `web/`, `scripts/`와 함께 두세요(오디오 가져오기는 위 Python 환경을 계속 사용합니다).

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

스크린샷에는 직접 작성한 연습용 대본을 사용했습니다. 소스 코드는 [MIT 라이선스](../LICENSE)로 제공됩니다. Windows 오프라인 설치 파일에 포함된 서드파티 구성 요소 및 모델 라이선스는 [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt)에서 확인할 수 있습니다.
