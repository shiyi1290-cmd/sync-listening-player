<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <a href="README.zh-CN.md">简体中文</a> &middot;
    <a href="README.ja.md">日本語</a> &middot;
    <a href="README.ko.md">한국어</a> &middot;
    <a href="README.fr.md">Français</a> &middot;
    <strong>Deutsch</strong> &middot;
    <a href="README.es.md">Español</a> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    Offline-Player für intensives satzweises Hörverstehen — für Sprachprüfungen, Podcasts, Interviews und Shadowing.<br />
    Importieren Sie eigene Aufnahmen (mit oder ohne Transkript) für synchronisierte Untertitel, lokale Übersetzung, Blindhören und Quiz-Übungen.
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Offline-Installer für Windows x64 herunterladen (v1.0.3 &middot; ca. 1,92 GB)</strong></a><br />
        <sub>Eigene CPU-Laufzeitumgebung + quantisierte Whisper- &amp; Qwen-Modelle enthalten &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10 (2004+) / Windows 11 x64 &middot; 10 GB freier Speicher und 16 GB RAM empfohlen</sub><br />
        <sub><strong>Benutzeroberfläche: Vereinfachtes Chinesisch</strong> &middot; Transkription &amp; Übersetzung in 8 Sprachen (DE, EN, ZH, JA, KO, FR, ES, RU)</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Android-APK herunterladen (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Ab Android 8.0 · Oberfläche auf Chinesisch (vereinfacht) · Offline-Transkription und Übersetzung aus dem Englischen ins vereinfachte Chinesisch</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">Android-Anleitung</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![Bahnhofsansage mit synchronisierten zweisprachigen Untertiteln und Hörverständnisfragen](player.png)

> **Hinweis zur Oberfläche:** Die Programmoberfläche ist auf **Vereinfachtem Chinesisch**. Transkription und Übersetzung unterstützen 8 Sprachen: Deutsch, Englisch, Chinesisch, Japanisch, Koreanisch, Französisch, Spanisch und Russisch. Die genauen chinesischen Schaltflächennamen stehen in dieser Anleitung jeweils dabei.

## Schnellstart für Windows

1. **Installieren:** Laden Sie `SyncListeningPlayer-1.0.3-Windows-x64.exe` herunter, starten Sie die Datei per Doppelklick und folgen Sie dem Assistenten. Das Paket enthält eine eigene CPU-Laufzeitumgebung, quantisierte Whisper- und Qwen-Modelle sowie Dokument-Reader und installiert bei Bedarf WebView2 — ohne separates Python, Modell-Downloads oder API-Schlüssel.
2. **Audio importieren:** Die Bibliothek ist beim ersten Start leer (es werden keine fremden Aufnahmen oder Aufgabenpakete mitgeliefert). Klicken Sie auf **导入音频** (Audio importieren), wählen Sie eine Audiodatei und optional ein Projekt.
   - **Auch ohne Transkript nutzbar:** Reine Audiodateien funktionieren direkt — Sprache, Satz-Zeitstempel und lokale Übersetzung werden automatisch erzeugt.
   - **Transkript oder Untertitel vorhanden?** Legen Sie Textdokumente oder `SRT`/`VTT` unter **完整原文** (Originaltext) ab. Eindeutige `SRT`/`VTT`-Dateien übernehmen ihre Zeitstempel und überspringen eine erneute Whisper-Erkennung. Eine eigene Übersetzung unter **完整译文** (Übersetzung) wird direkt ausgerichtet statt maschinell zu übersetzen.
   - **Übersetzungsmodus:** Ist ein lokales Modell verfügbar, wählt der erste Import standardmäßig **自动生成双语（本地翻译）** (Lokale zweisprachige Übersetzung). Für reines Transkript ohne Übersetzung wechseln Sie zu **仅原文和时间轴** (Nur Originaltext & Zeitstempel); für externe Dienste wählen Sie **自定义在线翻译（OpenAI 兼容 API）**.
3. **Übung starten:** Klicken Sie auf **开始导入生成** (Import starten). Ein Klick auf einen beliebigen Satz spielt ihn von vorn ab. Nach manuellem Scrollen kehrt die automatische Verfolgung nach 8 Sekunden Inaktivität zum aktuellen Satz zurück (oder sofort per **回到当前句**).

### Unterstützte Formate

| Eingabe | Limit | Unterstützte Formate |
| --- | --- | --- |
| Audio | Bis zu 250 MB | `MP3`, `M4A`, `WAV`, `FLAC`, `OGG`, `AAC`, `MP4`, `WebM`, `Opus` |
| Originaltext / Übersetzung | Jeweils bis zu 20 MB | `TXT`, `DOCX`, `DOC`, textbasierte `PDF` (max. 300 Seiten), `SRT`, `VTT` |
| Fragen & Erklärungen | Bis zu 20 MB (oder Text einfügen) | `TXT`, `Markdown (.md)`, `JSON`, `DOCX`, `DOC`, textbasierte `PDF` |

Gescannte PDFs bitte vor dem Import per OCR in durchsuchbaren Text umwandeln.

### Datenschutz & Offline-Betrieb

Der lokale Modus läuft vollständig auf Ihrem Computer (Windows-Desktopfenster oder lokaler Browser); Audio und Texte bleiben offline. Text wird nur dann ins Netzwerk gesendet, wenn Sie ausdrücklich **自定义在线翻译（OpenAI 兼容 API）** wählen und einen Anbieter konfigurieren. Prüfen Sie Eigennamen und Fachbegriffe in automatischen Ergebnissen immer anhand des Originals.

## Funktionen

Version 1.0.3 korrigiert teilweise zweisprachige Untertitel, verlorene Wiedergabepositionen, die Wiederholung des letzten Satzes und Sprünge aus der A–B-Schleife. Auch die Wiederaufnahme der Fortschrittsanzeige, die Erkennung wiederholter Sätze und die Übersetzung kurzer Sätze wurden verbessert.

- **Lokale Übersetzung beim ersten Import standardmäßig aktiv:** Wählt automatisch **自动生成双语（本地翻译）**, sobald ein lokales Modell bereitsteht, und fällt andernfalls auf **仅原文和时间轴** zurück.
- **Nur fehlende Übersetzungen nachholen:** Bei importierten Titeln mit unübersetzten Zeilen ergänzt **本地补译** im Zweisprachig-Modus lokal nur die fehlenden Sätze — bestehende Übersetzungen, Zeitstempel und Fragen bleiben unverändert.
- **Pause nach jedem Satz (`逐句暂停`):** Pausiert automatisch am Ende jedes Satzes — ideal für Shadowing, Diktat und konzentriertes Nachsprechen. Mit `Space` geht es zum nächsten Satz.
- **Verbesserter Blindhören-Modus (`盲听`):** Ein Klick auf eine verdeckte Satzkarte spielt nur den Ton erneut ab, ohne den Text aufzudecken. Das Augensymbol an der Karte blendet den einzelnen Satz gezielt ein oder wieder aus.
- **Schnellerer Import für verlässliche SRT / VTT:** Zeitgestempelte `SRT`/`VTT`-Dateien mit klarer Spracherkennung überspringen die vollständige Whisper-Neuerkennung, richten sich an realen Sprachgrenzen aus und trennen zweisprachige Zeilen automatisch.
- **Ausrichtung langer Texte:** Sequenzbasiertes Token-Alignment ordnet lange Volltexte (`TXT`, `DOCX`, `DOC`, Text-`PDF`) den Whisper-Zeitstempeln zu, ohne Ihren Wortlaut umzuschreiben.
- **Funktioniert auch ohne Vorlage:** Allein mit einer Audiodatei entstehen satzgenau synchronisierte Untertitel samt optionaler lokaler Übersetzung.

## Üben mit Fragen & Erklärungen

Fügen Sie beim Import einen Fragensatz hinzu oder klicken Sie bei einem vorhandenen Titel auf **+ 上传题目/解析** (Fragen/Erklärungen hochladen; über **更新题目** im Panel aktualisieren oder leeren). Behalten Sie Fragenummern und Antwortbuchstaben bei; Lösung, Zeitmarke und Erklärung sind optional. Verwenden Sie die englischen Feldnamen wie im Beispiel:

```text
1. Von welchem Gleis fährt der Zug ab?
A) Gleis zwei.
B) Gleis vier.
Answer: B
Location: 00:10
Explanation: Die Abfahrt wurde von Gleis zwei auf Gleis vier verlegt.
```

Tragen Sie unter `Location` eine Zeitmarke oder ein Zitat aus der Aufnahme ein. **核对答案** (Antworten prüfen) bewertet nur Fragen mit hinterlegter Lösung, und **跳到定位句** (Zur Textstelle springen) spielt den passenden Satz ab. Ohne Fragen bleibt das rechte Panel automatisch ausgeblendet.

## Tastenkürzel & Bibliotheksverwaltung

| Tasten | Aktion |
| --- | --- |
| `Space` · `E` | Wiedergabe / Pause (bei **逐句暂停**: nächster Satz) · Aktuellen Satz wiederholen |
| `↑` / `↓` oder `K` / `J` | Vorheriger / nächster Satz |
| `←` / `→` | 5 Sekunden zurück / vor |
| `[` / `]` | Tempo langsamer / schneller (`0.75x` – `1.5x`) |
| `R` | Satz-Schleife (**单句循环**) umschalten |
| `A` / `B` · `Esc` | A–B-Schleife Start / Ende setzen · Schleife & Suche löschen |
| `1`–`4` | Zweisprachig (**双语**) / Nur Original / Nur Übersetzung / Blindhören (**盲听**) |
| `/` · `?` | Untertitel durchsuchen · Tastenkürzel anzeigen / schließen |

- **Markierte Sätze gezielt üben:** Setzen Sie Sterne an schwierige Stellen und nutzen Sie **只看收藏** (Nur Markierte) sowie **循环收藏句** (Markierte in Schleife), um genau diese Sätze zu wiederholen.
- **Projekte & Export:** Mit **新建项目** (Neues Projekt) und **管理曲库** (Bibliothek verwalten) ordnen, verschieben oder löschen Sie Titel gesammelt. Das Löschen eines Projekts verschiebt Titel in „Unkategorisiert“; das Löschen eines Titels entfernt Kopie und Untertitel aus der Bibliothek — laden Sie zweisprachige Untertitel bei Bedarf vorher über **.srt** herunter.

## Häufige Fragen & Speicherort

- **Wo liegt meine Bibliothek?** Bei der Windows-Installation standardmäßig unter `%LOCALAPPDATA%\Programs\SyncListeningPlayer`, bei der Quellcode-Version unter `listening_player/`. Eine Deinstallation behält Bibliothek und Einstellungen, dennoch empfiehlt sich eine Sicherung von `uploads/`, `data/`, `subtitles/` und `library_projects.json`. Sterne, Antworten und Wiedergabepositionen werden im Desktop- bzw. Browser-Profil gespeichert.
- **Warum startet bei SRT / VTT trotzdem Whisper?** Bei sehr kurzen Untertiteln oder uneindeutiger Sprach-Automatik wählen Sie die gesprochene Sprache manuell aus. Reine Textskripte ohne Zeitstempel benötigen zur Ausrichtung immer Whisper.
- **Wie überspringe ich Prüfungsansagen und lange Antwortpausen?** Mit **隐藏说明** (Hinweise ausblenden) werden erkannte Ansagen ausgeblendet und übersprungen; **跳过答题停顿** (Antwortpausen überspringen) übergeht erkannte Pausen zwischen Fragen. Ihre Original-Audiodatei bleibt unverändert.

## Aus dem Quellcode starten & Entwicklung

Wenn Sie den Windows-Offline-Installer verwenden, können Sie diesen Abschnitt überspringen. Die Ausführung aus dem Quellcode erfordert **Python 3.10+**; im Repository sind weder Modellgewichte noch Audiodateien enthalten.

<details>
<summary><strong>Aus Quellcode starten, Modelle laden, Windows-Desktop-App bauen & Tests ausführen</strong></summary>

### 1. Repository klonen und virtuelle Umgebung erstellen

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows (Eingabeaufforderung):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash oder Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Abhängigkeiten installieren und lokalen Server starten

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

Der Player öffnet standardmäßig `http://127.0.0.1:8765` (bei belegtem Port die im Terminal angezeigte Adresse verwenden). Beenden mit `Ctrl+C`. Die Import-Abhängigkeiten enthalten auch bei vorhandenen Untertiteln PyTorch.

### 3. Lokale Modelle herunterladen (Quellcode-Version)

Für reine Audiodateien, automatische Spracherkennung oder das Ausrichten zeitstempelloser Texte einmalig Whisper laden:

```sh
python listening_player/scripts/download_models.py --model whisper
```

Für optionale Offline-Übersetzung zusätzlich Qwen laden und **自动生成双语（本地翻译）** wählen:

```sh
python listening_player/scripts/download_models.py --model qwen
```

Standardmäßig wird ModelScope genutzt; mit `--source huggingface` am Ende wechseln Sie zu Hugging Face. Modelle liegen unter `listening_player/models/`. Falls der ASR-Worker eine eigene Python-Umgebung nutzt, setzen Sie `LISTENING_ASR_PYTHON` auf deren Python-Binary.

### 4. Windows-Desktop-App, Build & Tests

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Mit `python listening_player/build_exe.py` erstellen Sie die ausführbare Datei; belassen Sie sie in `listening_player/` neben `web/` und `scripts/` (der Import nutzt weiterhin die obige Python-Umgebung).

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

Der Screenshot verwendet einen selbst erstellten Übungstext. Der Quellcode steht unter der [MIT-Lizenz](../LICENSE). Lizenzhinweise zu Drittanbieter-Komponenten und enthaltenen Modellen im Windows-Offline-Installer finden sich in [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt).
