<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <a href="README.zh-CN.md">简体中文</a> &middot;
    <a href="README.ja.md">日本語</a> &middot;
    <a href="README.ko.md">한국어</a> &middot;
    <a href="README.fr.md">Français</a> &middot;
    <a href="README.de.md">Deutsch</a> &middot;
    <strong>Español</strong> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    Reproductor sin conexión de escucha intensiva frase por frase para exámenes de idiomas, pódcasts, entrevistas y shadowing.<br />
    Importa tus propios audios —con o sin transcripción— para obtener subtítulos sincronizados, traducción local, escucha a ciegas y cuestionarios.
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Descargar instalador sin conexión para Windows x64 (v1.0.3 &middot; ~1,92 GB)</strong></a><br />
        <sub>Entorno CPU integrado + modelos cuantizados Whisper y Qwen &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10 (2004+) / Windows 11 x64 &middot; Se recomiendan 10 GB libres en disco y 16 GB de RAM</sub><br />
        <sub><strong>Interfaz en chino simplificado</strong> &middot; Transcripción y traducción en 8 idiomas (ES, EN, ZH, JA, KO, FR, DE, RU)</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Descargar el APK para Android (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0 o posterior · Interfaz en chino simplificado · Transcripción sin conexión y traducción del inglés al chino simplificado</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">Guía para Android</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![Anuncio de estación con subtítulos bilingües sincronizados y preguntas de comprensión auditiva](player.png)

> **Nota sobre la interfaz:** La interfaz de la aplicación está en **chino simplificado**. La transcripción y la traducción admiten 8 idiomas: español, inglés, chino, japonés, coreano, francés, alemán y ruso. Esta guía incluye las etiquetas exactas en chino para localizar cada botón fácilmente.

## Inicio rápido en Windows

1. **Instalar:** Descarga `SyncListeningPlayer-1.0.3-Windows-x64.exe`, haz doble clic y sigue el asistente. Incluye su propio entorno CPU, los modelos cuantizados Whisper y Qwen, lectores de documentos e instala WebView2 si hace falta —sin instalar Python aparte, descargar modelos ni usar claves API.
2. **Importar tu audio:** La biblioteca empieza vacía (no incluye grabaciones ni colecciones de terceros). Haz clic en **导入音频** (Importar audio), elige un archivo de audio y, si lo deseas, un proyecto.
   - **Sin transcripción previa:** Funciona directamente solo con audio: detecta el idioma, genera marcas de tiempo por frase y traduce en local.
   - **¿Ya tienes transcripción o subtítulos?** Añade un documento de texto o un archivo `SRT`/`VTT` en **完整原文** (Transcripción). Los archivos `SRT`/`VTT` con alta confianza reutilizan sus marcas de tiempo y evitan volver a ejecutar Whisper. Añade tu propia traducción en **完整译文** (Traducción) para alinearla en lugar de traducir automáticamente.
   - **Modo de traducción:** Cuando se detecta un modelo local, la primera importación selecciona por defecto **自动生成双语（本地翻译）** (Traducción bilingüe local). Cambia a **仅原文和时间轴** (Solo texto y marcas de tiempo) si no necesitas traducción, o elige **自定义在线翻译（OpenAI 兼容 API）** para usar una API externa.
3. **Empezar a practicar:** Haz clic en **开始导入生成** (Iniciar importación). Pulsa cualquier frase para reproducirla desde el principio. Si te desplazas manualmente, el seguimiento automático se reanuda tras 8 segundos de inactividad (o pulsa **回到当前句**).

### Formatos admitidos

| Entrada | Límite | Formatos admitidos |
| --- | --- | --- |
| Audio | Hasta 250 MB | `MP3`, `M4A`, `WAV`, `FLAC`, `OGG`, `AAC`, `MP4`, `WebM`, `Opus` |
| Transcripción / Traducción | Hasta 20 MB cada una | `TXT`, `DOCX`, `DOC`, `PDF` con texto seleccionable (hasta 300 páginas), `SRT`, `VTT` |
| Preguntas y explicaciones | Hasta 20 MB (o pegar texto) | `TXT`, `Markdown (.md)`, `JSON`, `DOCX`, `DOC`, `PDF` con texto seleccionable |

Aplica OCR primero a los PDF escaneados.

### Privacidad y procesamiento sin conexión

En modo local todo se ejecuta en tu equipo (ventana de escritorio en Windows o navegador local) y ni el audio ni el texto salen del ordenador. El texto solo se envía por red si eliges explícitamente **自定义在线翻译（OpenAI 兼容 API）** y configuras un proveedor. Conviene revisar nombres propios y términos técnicos en los resultados automáticos.

## Funciones principales

La versión 1.0.3 corrige los subtítulos parcialmente bilingües, la pérdida de la posición de reproducción, la repetición de la última frase y los saltos fuera del bucle A–B. También mejora la gestión de importaciones interrumpidas, el reconocimiento de frases repetidas y la traducción de frases cortas en contexto.

- **Traducción local predeterminada en la primera importación:** Selecciona automáticamente **自动生成双语（本地翻译）** si hay un modelo local disponible; si no, vuelve a **仅原文和时间轴**.
- **Completar solo las frases sin traducir:** En pistas importadas con líneas pendientes, pulsa **本地补译** en modo bilingüe para traducir en local únicamente las frases vacías, conservando traducciones existentes, marcas de tiempo y preguntas.
- **Pausa tras cada frase (`逐句暂停`):** Pausa automáticamente al terminar cada frase —ideal para shadowing, dictado y repaso detallado. Pulsa `Space` para continuar con la siguiente.
- **Modo de escucha a ciegas mejorado (`盲听`):** Al pulsar una tarjeta oculta solo se repite el audio sin descubrir el texto; utiliza el icono del ojo en cada tarjeta para mostrar u ocultar esa frase.
- **Importación rápida de SRT / VTT fiables:** Los subtítulos `SRT`/`VTT` con alta confianza de idioma omiten el reconocimiento completo con Whisper, calibran los límites de voz reales y separan automáticamente subtítulos bilingües.
- **Alineación de textos largos:** La alineación secuencial por tokens sincroniza transcripciones largas (`TXT`, `DOCX`, `DOC`, `PDF` de texto) con las marcas de tiempo de Whisper sin alterar tu redacción original.
- **Útil también sin texto original:** Con solo un archivo de audio ya obtienes subtítulos sincronizados por frase y traducción local opcional.

## Practicar con preguntas

Adjunta un cuestionario al importar o haz clic en **+ 上传题目/解析** (Subir preguntas/explicaciones) en una pista existente (**更新题目** en el panel permite actualizar o vaciar). Conserva la numeración y las letras de las opciones; la respuesta, ubicación y explicación son opcionales. Mantén las etiquetas en inglés del ejemplo:

```text
1. ¿De qué andén saldrá el tren?
A) Andén dos.
B) Andén cuatro.
Answer: B
Location: 00:10
Explanation: La salida cambió del andén dos al andén cuatro.
```

Indica en `Location` una marca de tiempo o una cita de la grabación. **核对答案** (Comprobar respuestas) califica solo las preguntas con respuesta de referencia y **跳到定位句** (Ir a la frase clave) reproduce la frase correspondiente. Si no hay preguntas, el panel derecho permanece oculto automáticamente.

## Atajos de teclado y gestión de biblioteca

| Teclas | Acción |
| --- | --- |
| `Space` · `E` | Reproducir / pausar (siguiente frase con **逐句暂停**) · Repetir frase actual |
| `↑` / `↓` o `K` / `J` | Frase anterior / siguiente |
| `←` / `→` | Retroceder / avanzar 5 segundos |
| `[` / `]` | Reducir / aumentar velocidad (`0.75x` – `1.5x`) |
| `R` | Activar / desactivar bucle de frase (**单句循环**) |
| `A` / `B` · `Esc` | Marcar inicio / fin A–B · Limpiar bucle y búsqueda |
| `1`–`4` | Bilingüe (**双语**) / Solo original / Solo traducción / Escucha a ciegas (**盲听**) |
| `/` · `?` | Buscar en subtítulos · Mostrar / ocultar atajos |

- **Favoritos y repaso intensivo:** Marca con estrella las frases difíciles y usa **只看收藏** (Solo favoritos) junto con **循环收藏句** (Bucle de favoritos) para repetir solo esas líneas.
- **Proyectos y exportación:** Usa **新建项目** (Nuevo proyecto) y **管理曲库** (Gestionar biblioteca) para organizar, mover por lotes o eliminar pistas. Eliminar un proyecto deja sus pistas sin categoría; eliminar una pista borra su copia y sus subtítulos —pulsa **.srt** antes si quieres conservar los subtítulos bilingües.

## Preguntas frecuentes y ubicación de datos

- **¿Dónde se guarda mi biblioteca?** Con el instalador de Windows se guarda por defecto en `%LOCALAPPDATA%\Programs\SyncListeningPlayer`; desde código fuente, en `listening_player/`. Desinstalar conserva tu biblioteca y ajustes, pero conviene respaldar `uploads/`, `data/`, `subtitles/` y `library_projects.json`. Los favoritos, respuestas y posiciones de reproducción se guardan en el perfil del navegador o la app de escritorio.
- **¿Por qué un archivo SRT / VTT activó Whisper igualmente?** Si el subtítulo es muy corto o la detección automática de idioma resulta ambigua, selecciona manualmente el idioma hablado. Las transcripciones sin marcas de tiempo siempre requieren Whisper para la alineación.
- **¿Cómo saltar instrucciones de examen y pausas largas?** Activa **隐藏说明** (Ocultar instrucciones) para ocultar y saltar las indicaciones detectadas, y **跳过答题停顿** (Saltar pausas de respuesta) para omitir silencios largos entre preguntas. Ninguna opción modifica el audio original.

## Instalación desde el código fuente y desarrollo

Omite esta sección si utilizas el instalador sin conexión para Windows. Ejecutar desde el código fuente requiere **Python 3.10+**, y el repositorio no incluye pesos de modelos ni archivos de audio.

<details>
<summary><strong>Ejecutar desde el código fuente, descargar modelos, compilar la app de Windows y ejecutar pruebas</strong></summary>

### 1. Clonar el repositorio y crear un entorno virtual

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows (Símbolo del sistema):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash o Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Instalar dependencias e iniciar el servidor local

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

El reproductor se abre en `http://127.0.0.1:8765` por defecto (si el puerto está ocupado, usa la dirección impresa en la terminal). Pulsa `Ctrl+C` para detenerlo. Las dependencias de importación incluyen PyTorch incluso cuando aportas subtítulos.

### 3. Descargar modelos locales (versión desde fuente)

Para importar solo audio, detectar el idioma automáticamente o alinear transcripciones sin marcas de tiempo, descarga Whisper una vez:

```sh
python listening_player/scripts/download_models.py --model whisper
```

Para traducción local sin conexión, descarga también Qwen y elige **自动生成双语（本地翻译）**:

```sh
python listening_player/scripts/download_models.py --model qwen
```

El script usa ModelScope por defecto; añade `--source huggingface` para descargar desde Hugging Face. Los modelos se guardan en `listening_player/models/`. Si tu worker ASR usa otro entorno de Python, apunta `LISTENING_ASR_PYTHON` a su ejecutable de Python.

### 4. Aplicación de escritorio en Windows, compilación y pruebas

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Compila el ejecutable con `python listening_player/build_exe.py` y déjalo dentro de `listening_player/` junto a `web/` y `scripts/` (la importación de audio sigue usando el entorno Python anterior).

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

La captura de pantalla usa un guion de práctica original. El código fuente se publica bajo la [licencia MIT](../LICENSE). Las licencias de software de terceros y modelos incluidos en el instalador sin conexión para Windows figuran en [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt).
