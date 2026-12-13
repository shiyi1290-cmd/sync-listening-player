# Sync Listening Player — Entraînement à la compréhension orale

[English](../README.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · **Français** · [Deutsch](README.de.md) · [Español](README.es.md) · [Русский](README.ru.md)

**[Télécharger le programme d’installation hors ligne pour Windows 10/11 (x64) · v1.0.1](https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.1/SyncListeningPlayer-1.0.1-Windows-x64.exe)**

Le programme fonctionne sous Windows 10 (version 2004 ou ultérieure) ou Windows 11, en x64. Nous recommandons 16 Go de mémoire vive pour la transcription et la traduction hors ligne.

**Sous Windows :** prévoyez 10 Go d’espace libre. Téléchargez l’unique fichier EXE, double-cliquez dessus et suivez les instructions. La bibliothèque est vide au premier lancement. Cliquez sur **导入音频** (Importer un fichier audio) pour ajouter votre enregistrement.

Le programme d’installation inclut un environnement d’exécution sur processeur (CPU), les modèles quantifiés Whisper et Qwen et les composants de lecture des documents. Il installe WebView2 si nécessaire. Pour la transcription et la traduction locales, vous n’avez pas à installer Python, à télécharger les modèles séparément ni à fournir de clé API.

Travaillez un enregistrement phrase par phrase. Cliquez sur une ligne pour la réécouter, masquez les sous-titres pour une première écoute, puis mettez en boucle les phrases que vous avez marquées d’une étoile. Le lecteur fonctionne sur votre ordinateur, dans un navigateur ou dans une fenêtre Windows.

**Langues de transcription et de traduction :** français, anglais, chinois, japonais, coréen, allemand, espagnol et russe. L’interface est en chinois simplifié. Les libellés chinois ci-dessous vous permettent de retrouver les commandes à l’écran.

![Annonce en gare avec sous-titres synchronisés en anglais et en chinois et questionnaire à choix multiple](player.png)

## Première écoute

1. Cliquez sur **导入音频** (Importer un fichier audio), choisissez un enregistrement et, si vous le souhaitez, un projet.
2. Si vous avez un fichier SRT ou VTT, placez-le dans **完整原文** (Transcription), choisissez manuellement la langue parlée et laissez la traduction automatique désactivée. Le lecteur reprend les repères temporels du fichier, sans téléchargement de modèle.
3. Cliquez sur **开始导入生成** (Lancer l’import). Une fois les sous-titres affichés, cliquez sur la phrase qui vous intéresse. Après un défilement manuel, le suivi reprend au bout de huit secondes d’inactivité.

| Fichier | Formats acceptés |
| --- | --- |
| Audio, 250 Mo maximum | MP3, M4A, WAV, FLAC, OGG, AAC, MP4, WebM, Opus |
| Transcription ou traduction, 20 Mo par fichier | TXT, DOCX, DOC, PDF avec texte sélectionnable, SRT, VTT |
| Questions, 20 Mo maximum | TXT, Markdown (.md), JSON, DOCX, DOC, PDF avec texte sélectionnable |

Les PDF sont limités à 300 pages. Pour un document numérisé, effectuez d’abord une reconnaissance de caractères (OCR). Ajoutez votre propre traduction dans **完整译文** (Traduction) pour l’aligner sur le texte au lieu de faire appel à la traduction automatique.

Pour traduire, choisissez la langue cible et **本地模型离线翻译** (Traduction hors ligne). Pour la transcription seule, gardez le réglage de traduction par défaut.

En mode local, les fichiers audio et les textes restent sur votre ordinateur. Si vous choisissez une API de traduction compatible avec OpenAI, le texte à traduire est envoyé au prestataire configuré. Pensez à vérifier les noms propres et les termes techniques.

## Ajouter un questionnaire

Joignez un questionnaire lors de l’import ou cliquez sur **上传题目/解析** (Ajouter des questions et des explications) sur une piste existante. Conservez les numéros et les lettres des choix. La réponse, le repère temporel et l’explication sont facultatifs. Gardez les libellés anglais de cet exemple.

```text
1. De quelle voie partira le train ?
A) De la voie deux.
B) De la voie quatre.
Answer: B
Location: 00:10
Explanation: Le départ a été déplacé de la voie deux à la voie quatre.
```

Adaptez le repère à votre enregistrement. **核对答案** ne note que les questions accompagnées d’une réponse. **跳到定位句** permet de réécouter le passage correspondant. Sans questionnaire, le panneau reste masqué.

## Lecture et bibliothèque

| Touches | Action |
| --- | --- |
| `Espace` · `E` | Lecture ou pause · Réécouter la phrase |
| `K` / `J` · `←` / `→` | Phrase précédente / suivante · Reculer / avancer de cinq secondes |
| `R` · `A` / `B` · `Esc` | Répéter la phrase · Définir les bornes d’une boucle · Effacer la boucle |
| `[` / `]` · `1` à `4` | Régler la vitesse · Les deux langues, original, traduction, texte masqué |
| `/` · `?` | Rechercher dans les sous-titres · Afficher les raccourcis |

Utilisez **管理曲库** (Gérer la bibliothèque) pour déplacer des pistes entre projets. Supprimer un projet laisse ses pistes sans catégorie. Supprimer une piste efface sa copie audio et ses sous-titres dans la bibliothèque. Téléchargez d’abord le fichier `.srt` si vous voulez le conserver.

## Questions fréquentes

- **Où se trouve ma bibliothèque ?** Sous Windows, le dossier d’installation par défaut est `%LOCALAPPDATA%\Programs\SyncListeningPlayer`. Si vous lancez le code source, les fichiers se trouvent dans `listening_player/`. La désinstallation conserve la bibliothèque et les réglages. Par précaution, sauvegardez `uploads/`, `data/`, `subtitles/` et `library_projects.json`. Les favoris, les réponses et les positions de lecture restent dans le profil du navigateur ou de l’application.
- **Pourquoi faut-il Whisper malgré mes sous-titres ?** Avec un fichier SRT ou VTT, choisissez la langue manuellement. Un texte sans repères temporels nécessite toujours Whisper pour la synchronisation.
- **Comment passer les consignes d’examen ?** **隐藏说明** masque et saute les consignes reconnues. **跳过答题停顿** passe les silences détectés entre les questions. L’enregistrement reste intact.

## Exécution à partir du code source uniquement

Si vous avez utilisé le programme d’installation Windows, ignorez toute cette section. Pour exécuter le code source, utilisez Python 3.10 ou une version plus récente. L’archive du code source ne contient ni poids de modèles ni enregistrements.

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

Créez et activez un environnement virtuel. **Sous Windows, dans l’invite de commandes (cmd) :**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**Sous macOS ou Linux (Bash ou Zsh) :**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Installez les dépendances de lecture des documents et d’import audio, puis lancez le serveur local :

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

Le navigateur ouvre normalement `http://127.0.0.1:8765`. Si le port est occupé, utilisez l’adresse affichée dans le terminal. Pour arrêter le serveur, appuyez sur `Ctrl+C`. L’import audio nécessite les dépendances audio, dont PyTorch, même si vous fournissez les sous-titres.

## Télécharger les modèles pour la version source

Pour partir du seul enregistrement, détecter la langue ou synchroniser un texte sans repères temporels, téléchargez Whisper une fois :

```sh
python listening_player/scripts/download_models.py --model whisper
```

Pour traduire hors ligne, téléchargez également Qwen et sélectionnez **本地模型离线翻译** (Traduction locale) :

```sh
python listening_player/scripts/download_models.py --model qwen
```

Le script utilise ModelScope par défaut. Ajoutez `--source huggingface` à la commande pour utiliser Hugging Face. Les modèles sont stockés dans `listening_player/models/`. Si vous utilisez un autre environnement pour la transcription, indiquez le chemin de son exécutable Python dans `LISTENING_ASR_PYTHON`.

## Lancer, compiler et tester l’application Windows à partir du code source

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Pour créer l’exécutable, lancez `python listening_player/build_exe.py`. Laissez le fichier EXE dans `listening_player/` avec les dossiers `web/` et `scripts/`. L’import continue d’utiliser l’environnement Python configuré plus haut.

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

Le texte de la capture d’écran a été rédigé pour cette démonstration. Licence du code : [MIT](../LICENSE).
