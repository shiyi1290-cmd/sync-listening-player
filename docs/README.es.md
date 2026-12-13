# Sync Listening Player · Práctica de comprensión auditiva

[English](../README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · **Español** · [Русский](README.ru.md)

**[Descargar el instalador sin conexión para Windows 10/11 (x64) · v1.0.1](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.1/SyncListeningPlayer-1.0.1-Windows-x64.exe)**

Se requiere Windows 10 (versión 2004 o posterior) o Windows 11 de 64 bits (x64). Para la transcripción y la traducción sin conexión se recomiendan 16 GB de RAM.

**En Windows:** reserva 10 GB de espacio libre. Descarga el único archivo EXE, haz doble clic en él y sigue los pasos del instalador. La biblioteca estará vacía al principio. Pulsa **导入音频** (Importar audio) para añadir tu propia grabación.

El instalador incluye el entorno de ejecución para CPU, los modelos cuantizados Whisper y Qwen y los componentes para leer documentos. Instala WebView2 si hace falta. Para transcribir y traducir en tu equipo no tienes que instalar Python ni descargar modelos por separado, ni introducir una clave de API.

Practica frase por frase con tus propias grabaciones. Haz clic en una línea para volver a escucharla, oculta el texto en la primera escucha y marca con una estrella las frases difíciles para repetirlas después. El reproductor funciona en tu equipo, en el navegador o en una ventana de Windows.

**Idiomas de transcripción y traducción:** español, inglés, chino, japonés, coreano, francés, alemán y ruso. La interfaz está en chino simplificado. Para que puedas localizar cada botón, la guía incluye su nombre en chino.

![Anuncio de una estación con subtítulos sincronizados en inglés y chino y preguntas de comprensión](player.png)

## Primera sesión

1. Pulsa **导入音频** (Importar audio), elige una grabación y, si quieres, selecciona un proyecto.
2. Si ya tienes un archivo SRT o VTT, añádelo en **完整原文** (Transcripción), indica manualmente el idioma de la grabación y deja desactivada la traducción automática. Así se usan las marcas de tiempo del archivo sin descargar modelos.
3. Pulsa **开始导入生成** (Iniciar importación). Cuando aparezcan los subtítulos, haz clic en la frase que quieras escuchar. Si te desplazas por el texto, la vista vuelve a la frase en curso tras ocho segundos de inactividad.

| Archivo | Formatos admitidos |
| --- | --- |
| Audio, hasta 250 MB | MP3, M4A, WAV, FLAC, OGG, AAC, MP4, WebM, Opus |
| Transcripción o traducción, hasta 20 MB por archivo | TXT, DOCX, DOC, PDF con texto seleccionable, SRT, VTT |
| Preguntas, hasta 20 MB | TXT, Markdown (.md), JSON, DOCX, DOC, PDF con texto seleccionable |

Los PDF admiten hasta 300 páginas. Si el documento está escaneado, aplica primero el reconocimiento óptico de caracteres (OCR). Si añades tu propia traducción en **完整译文** (Traducción), el programa la sincroniza con el original y omite la traducción automática.

Para traducir, elige el idioma de destino y **本地模型离线翻译** (Traducción sin conexión). Si solo quieres la transcripción, deja la opción de traducción predeterminada.

En modo local, el audio y el texto permanecen en tu equipo. Si eliges una API de traducción compatible con OpenAI, el texto que se va a traducir se envía al proveedor que configures. Revisa los nombres propios y los términos técnicos.

## Añadir preguntas

Adjunta un cuestionario al importar el audio o pulsa **上传题目/解析** (Añadir preguntas y explicaciones) en una grabación existente. Numera las preguntas e identifica las opciones con letras. La respuesta correcta, la marca de tiempo y la explicación son opcionales. Conserva las etiquetas en inglés del ejemplo.

```text
1. ¿De qué andén saldrá el tren?
A) Del andén dos.
B) Del andén cuatro.
Answer: B
Location: 00:10
Explanation: El tren saldrá del andén cuatro en lugar del dos.
```

Ajusta la marca de tiempo a tu grabación. **核对答案** solo puntúa las preguntas que tengan una respuesta de referencia. **跳到定位句** reproduce el fragmento correspondiente. Si no hay preguntas, el panel permanece oculto.

## Reproducción y biblioteca

| Teclas | Acción |
| --- | --- |
| `Espacio` · `E` | Reproducir o pausar · Volver a escuchar la frase |
| `K` / `J` · `←` / `→` | Frase anterior / siguiente · Retroceder / avanzar cinco segundos |
| `R` · `A` / `B` · `Esc` | Repetir una frase · Marcar los extremos del bucle · Quitar el intervalo |
| `[` / `]` · `1`–`4` | Ajustar la velocidad · Ambos idiomas, original, traducción, texto oculto |
| `/` · `?` | Buscar en los subtítulos · Ver atajos de teclado |

En **管理曲库** (Gestionar biblioteca) puedes mover grabaciones entre proyectos. Al eliminar un proyecto, las grabaciones quedan sin clasificar. Al eliminar una grabación, se borran su copia en la biblioteca y sus subtítulos. Descarga antes el archivo `.srt` si quieres conservarlo.

## Preguntas frecuentes

- **¿Dónde se guarda la biblioteca?** La carpeta predeterminada de instalación en Windows es `%LOCALAPPDATA%\Programs\SyncListeningPlayer`. Si ejecutas el código fuente, los archivos están en `listening_player/`. Al desinstalar la aplicación se conservan la biblioteca y los ajustes, pero conviene guardar antes una copia de `uploads/`, `data/`, `subtitles/` y `library_projects.json`. Los favoritos, las respuestas y el punto de reproducción se guardan en el perfil del navegador o de la aplicación.
- **¿Por qué necesito Whisper si ya tengo subtítulos?** Con SRT o VTT, elige el idioma manualmente en lugar de usar la detección automática. Para sincronizar texto sin marcas de tiempo sí hace falta Whisper.
- **¿Cómo salto las instrucciones del examen?** **隐藏说明** oculta las instrucciones detectadas y omite su audio. **跳过答题停顿** salta las pausas de respuesta detectadas. La grabación no se modifica.

## Solo para ejecutar el código fuente

Si usaste el instalador de Windows, puedes omitir esta sección. Para ejecutar el código fuente necesitas Python 3.10 o posterior. El archivo de código fuente no incluye los pesos de los modelos ni grabaciones.

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

Crea y activa un entorno virtual. **Windows (símbolo del sistema, cmd):**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash o Zsh):**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Instala las dependencias para leer documentos e importar audio y, a continuación, inicia el servidor local:

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

El navegador abre `http://127.0.0.1:8765` de forma predeterminada. Si el puerto está ocupado, usa la dirección que aparece en la terminal. Pulsa `Ctrl+C` para detener el servidor. La importación de audio requiere las dependencias de audio, incluido PyTorch, aunque ya tengas subtítulos.

## Descargar los modelos para la versión de código fuente

Descarga Whisper una vez si solo tienes el audio, quieres detectar el idioma automáticamente o necesitas sincronizar un texto sin marcas de tiempo:

```sh
python listening_player/scripts/download_models.py --model whisper
```

Para traducir sin conexión, descarga también Qwen y elige **本地模型离线翻译** (Traducción local):

```sh
python listening_player/scripts/download_models.py --model qwen
```

El programa descarga los modelos de ModelScope de forma predeterminada. Para usar Hugging Face, añade `--source huggingface` al final de cada comando. Los modelos se guardan en `listening_player/models/`. Si la transcripción usa otro entorno de Python, asigna a `LISTENING_ASR_PYTHON` la ruta de su intérprete.

## Ejecutar, compilar y probar la aplicación de Windows desde el código fuente

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Para crear el ejecutable, usa `python listening_player/build_exe.py`. Deja el EXE en `listening_player/` junto a las carpetas `web/` y `scripts/`. La importación sigue usando el entorno de Python configurado anteriormente.

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

El texto de la captura se escribió para esta demostración. Licencia del código: [MIT](../LICENSE).
