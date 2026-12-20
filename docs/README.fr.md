<div align="center">
  <img src="banner.png" alt="Sync Listening Player" width="100%" />

  <p>
    <a href="../README.md">English</a> &middot;
    <a href="README.zh-CN.md">简体中文</a> &middot;
    <a href="README.ja.md">日本語</a> &middot;
    <a href="README.ko.md">한국어</a> &middot;
    <strong>Français</strong> &middot;
    <a href="README.de.md">Deutsch</a> &middot;
    <a href="README.es.md">Español</a> &middot;
    <a href="README.ru.md">Русский</a>
  </p>

  <p>
    Lecteur hors ligne d’écoute intensive phrase par phrase pour les examens de langue, podcasts, entretiens et exercices de shadowing.<br />
    Importez vos propres enregistrements — avec ou sans transcription — pour obtenir sous-titres synchronisés, traduction locale, écoute masquée et questionnaires.
  </p>

  <table>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SyncListeningPlayer-1.0.3-Windows-x64.exe"><strong>Télécharger l’installateur hors ligne Windows x64 (v1.0.3 &middot; ~1,92 Go)</strong></a><br />
        <sub>Environnement CPU intégré + modèles quantifiés Whisper &amp; Qwen &middot; <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/v1.0.3/SHA256SUMS.txt">SHA256SUMS.txt</a></sub><br />
        <sub>Windows 10 (2004+) / Windows 11 x64 &middot; 10 Go d’espace libre et 16 Go de RAM recommandés</sub><br />
        <sub><strong>Interface en chinois simplifié</strong> &middot; Transcription et traduction en 8 langues (FR, EN, ZH, JA, KO, DE, ES, RU)</sub>
      </td>
    </tr>
    <tr>
      <td align="center">
        <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SyncListeningPlayer-1.0.2-Android.apk"><strong>Télécharger l’APK Android (v1.0.2 · 412 MB)</strong></a><br />
        <sub>Android 8.0 ou version ultérieure · Interface en chinois simplifié · Transcription hors ligne et traduction de l’anglais vers le chinois simplifié</sub><br />
        <sub>arm64-v8a / x86_64 · <a href="../android/README.md">Guide Android</a> · <a href="https://github.com/shiyi1290-cmd/sync-listening-player/releases/download/android-v1.0.2/SHA256SUMS.txt">SHA-256</a></sub>
      </td>
    </tr>
  </table>
</div>

<br />

![Annonce en gare avec sous-titres synchronisés en anglais et en chinois et questionnaire à choix multiple](player.png)

> **À propos de l’interface :** L’interface de l’application est en **chinois simplifié**. La transcription et la traduction prennent en charge 8 langues : français, anglais, chinois, japonais, coréen, allemand, espagnol et russe. Les libellés chinois exacts sont indiqués ci-dessous afin de repérer facilement chaque commande.

## Prise en main de la version Windows

1. **Installation :** Téléchargez `SyncListeningPlayer-1.0.3-Windows-x64.exe`, double-cliquez dessus et suivez l’assistant. Il inclut un environnement CPU dédié, les modèles quantifiés Whisper et Qwen ainsi que les lecteurs de documents, et installe WebView2 si nécessaire — sans installation séparée de Python, sans téléchargement de modèles ni clé API.
2. **Importer un enregistrement :** La bibliothèque est vide au premier lancement (aucun enregistrement tiers n’est fourni). Cliquez sur **导入音频** (Importer un audio), sélectionnez un fichier audio et, si souhaité, un projet.
   - **Audio seul (sans transcription) :** Fonctionne directement — le lecteur détecte la langue, génère les repères temporels phrase par phrase et traduit localement.
   - **Déjà une transcription ou des sous-titres ?** Ajoutez un document texte ou un fichier `SRT`/`VTT` dans **完整原文** (Transcription). Les fichiers `SRT`/`VTT` à forte confiance conservent leurs repères temporels et évitent une nouvelle transcription Whisper. Ajoutez votre propre traduction dans **完整译文** (Traduction) pour l’aligner sans recourir à la traduction automatique.
   - **Mode de traduction :** Lorsqu’un modèle local est détecté, le premier import sélectionne par défaut **自动生成双语（本地翻译）** (Traduction bilingue locale). Passez sur **仅原文和时间轴** (Texte et repères temporels uniquement) pour désactiver la traduction, ou choisissez **自定义在线翻译（OpenAI 兼容 API）** pour un fournisseur externe.
3. **Commencer l’entraînement :** Cliquez sur **开始导入生成** (Lancer l’import). Cliquez sur n’importe quelle phrase pour la réécouter depuis le début. Après un défilement manuel, le suivi automatique reprend après 8 secondes d’inactivité (ou cliquez sur **回到当前句**).

### Formats pris en charge

| Type de fichier | Limite | Formats acceptés |
| --- | --- | --- |
| Audio | Jusqu’à 250 Mo | `MP3`, `M4A`, `WAV`, `FLAC`, `OGG`, `AAC`, `MP4`, `WebM`, `Opus` |
| Transcription / Traduction | Jusqu’à 20 Mo chacun | `TXT`, `DOCX`, `DOC`, `PDF` avec texte sélectionnable (300 pages max.), `SRT`, `VTT` |
| Questions et explications | Jusqu’à 20 Mo (ou texte collé) | `TXT`, `Markdown (.md)`, `JSON`, `DOCX`, `DOC`, `PDF` avec texte sélectionnable |

Pour un PDF numérisé, effectuez d’abord une reconnaissance de caractères (OCR).

### Confidentialité et fonctionnement hors ligne

En mode local, tout s’exécute sur votre ordinateur (fenêtre Windows ou navigateur local) : vos audios et textes restent sur votre machine. Le texte n’est transmis sur le réseau que si vous sélectionnez explicitement **自定义在线翻译（OpenAI 兼容 API）** et configurez un prestataire. Vérifiez toujours les noms propres et termes techniques dans les résultats automatiques.

## Fonctionnalités

La version 1.0.3 corrige les sous-titres partiellement bilingues, la perte de la position de lecture, la répétition de la dernière phrase et les sauts hors de la boucle A–B. Elle améliore aussi la gestion des imports interrompus, la reconnaissance des phrases répétées et la traduction en contexte des phrases courtes.

- **Traduction locale par défaut au premier import :** Sélectionne automatiquement **自动生成双语（本地翻译）** dès qu’un modèle local est disponible, et revient à **仅原文和时间轴** dans le cas contraire.
- **Compléter uniquement les traductions manquantes :** Sur une piste contenant des lignes non traduites, cliquez sur **本地补译** en mode bilingue pour traduire localement uniquement les phrases vides tout en conservant traductions existantes, repères temporels et questions.
- **Pause après chaque phrase (`逐句暂停`) :** Met automatiquement en pause à la fin de chaque phrase — idéal pour le shadowing ou la dictée. Appuyez sur `Space` pour passer à la suivante.
- **Mode écoute masquée amélioré (`盲听`) :** Cliquer sur une carte masquée rejoue uniquement l’audio sans dévoiler le texte ; utilisez l’icône en forme d’œil sur la carte pour afficher ou masquer cette phrase.
- **Import rapide des SRT / VTT fiables :** Les sous-titres `SRT`/`VTT` dont la langue est clairement identifiée évitent une reconnaissance Whisper complète, s’ajustent aux frontières vocales réelles et séparent automatiquement les sous-titres bilingues.
- **Alignement de textes longs :** Un alignement séquentiel par jetons synchronise les longs scripts (`TXT`, `DOCX`, `DOC`, `PDF` texte) avec les repères Whisper sans modifier votre formulation.
- **Utilisable sans transcription :** Un simple fichier audio suffit pour générer des sous-titres synchronisés et une traduction locale.

## S’entraîner avec des questions

Joignez un questionnaire lors de l’import ou cliquez sur **+ 上传题目/解析** (Ajouter questions/explications) sur une piste existante (**更新题目** dans le panneau permet de modifier ou vider). Conservez les numéros de questions et lettres d’options ; la réponse, l’emplacement et l’explication sont facultatifs. Gardez les libellés anglais de cet exemple :

```text
1. De quelle voie partira le train ?
A) De la voie deux.
B) De la voie quatre.
Answer: B
Location: 00:10
Explanation: Le départ a été déplacé de la voie deux à la voie quatre.
```

Indiquez dans `Location` un repère temporel ou une citation de l’enregistrement. **核对答案** (Vérifier les réponses) note uniquement les questions disposant d’une réponse de référence, et **跳到定位句** (Aller au passage clé) rejoue la phrase associée. Sans questionnaire, le panneau de droite reste masqué automatiquement.

## Raccourcis et gestion de la bibliothèque

| Touches | Action |
| --- | --- |
| `Space` · `E` | Lecture / pause (ou phrase suivante en mode **逐句暂停**) · Réécouter la phrase |
| `↑` / `↓` ou `K` / `J` | Phrase précédente / suivante |
| `←` / `→` | Reculer / avancer de 5 secondes |
| `[` / `]` | Réduire / augmenter la vitesse (`0.75x` – `1.5x`) |
| `R` | Activer / désactiver la boucle sur une phrase (**单句循环**) |
| `A` / `B` · `Esc` | Définir les bornes A–B · Effacer la boucle et la recherche |
| `1`–`4` | Bilingue (**双语**) / Original / Traduction / Écoute masquée (**盲听**) |
| `/` · `?` | Rechercher dans les sous-titres · Afficher / masquer les raccourcis |

- **Favoris et révision ciblée :** Ajoutez une étoile aux phrases difficiles, puis utilisez **只看收藏** (Favoris uniquement) et **循环收藏句** (Boucler les favoris) pour les retravailler en continu.
- **Projets et export :** Utilisez **新建项目** (Nouveau projet) et **管理曲库** (Gérer la bibliothèque) pour classer, déplacer en lot ou supprimer des pistes. Supprimer un projet place ses pistes dans Non classé ; supprimer une piste efface sa copie locale et ses sous-titres — exportez d’abord le fichier bilingue via **.srt** si vous souhaitez le conserver.

## FAQ et stockage des données

- **Où est enregistrée ma bibliothèque ?** Par défaut dans `%LOCALAPPDATA%\Programs\SyncListeningPlayer` avec l’installateur Windows, ou dans `listening_player/` depuis les sources. La désinstallation conserve votre bibliothèque et vos réglages, mais il reste recommandé de sauvegarder `uploads/`, `data/`, `subtitles/` et `library_projects.json`. Les étoiles, réponses et positions de lecture sont stockées dans le profil de l’application ou du navigateur.
- **Pourquoi un import SRT / VTT lance-t-il encore Whisper ?** Si le texte est très court ou si la langue reste ambiguë en détection automatique, sélectionnez manuellement la langue parlée. Les transcriptions sans repères temporels nécessitent toujours Whisper pour l’alignement.
- **Comment ignorer les consignes d’examen et les longues pauses ?** Activez **隐藏说明** (Masquer les consignes) pour masquer et sauter les instructions détectées, et **跳过答题停顿** (Ignorer les pauses de réponse) pour sauter les silences entre questions. Aucune de ces options ne modifie le fichier audio d’origine.

## Installation depuis les sources et développement

Ignorez cette section si vous utilisez l’installateur hors ligne Windows. L’exécution depuis les sources nécessite **Python 3.10+** ; le dépôt ne contient ni poids de modèles ni enregistrements.

<details>
<summary><strong>Exécuter depuis les sources, télécharger les modèles, compiler l’application Windows et lancer les tests</strong></summary>

### 1. Cloner le dépôt et créer un environnement virtuel

```sh
git clone https://github.com/shiyi1290-cmd/sync-listening-player.git
cd sync-listening-player
```

**Windows (Invite de commandes) :**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux (Bash ou Zsh) :**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Installer les dépendances et démarrer le serveur local

```sh
python -m pip install -r requirements.txt -r requirements-asr.txt
python listening_player/server.py --open
```

Le lecteur s’ouvre par défaut sur `http://127.0.0.1:8765` (ou sur l’adresse affichée dans le terminal si le port est occupé). Appuyez sur `Ctrl+C` pour arrêter le serveur. Les dépendances d’import incluent PyTorch même si vous fournissez déjà des sous-titres.

### 3. Télécharger les modèles (version sources)

Pour l’audio seul, la détection automatique de langue ou l’alignement d’une transcription sans horodatage, téléchargez Whisper une fois :

```sh
python listening_player/scripts/download_models.py --model whisper
```

Pour la traduction locale hors ligne, téléchargez également Qwen puis choisissez **自动生成双语（本地翻译）** :

```sh
python listening_player/scripts/download_models.py --model qwen
```

Le script utilise ModelScope par défaut ; ajoutez `--source huggingface` pour passer par Hugging Face. Les modèles sont placés dans `listening_player/models/`. Si votre worker ASR utilise un autre environnement Python, définissez `LISTENING_ASR_PYTHON` vers son exécutable Python.

### 4. Application Windows, empaquetage et tests

```sh
python -m pip install -r requirements-desktop.txt
python listening_player/desktop_app.py
```

Compilez l’exécutable avec `python listening_player/build_exe.py` et laissez-le dans `listening_player/` aux côtés de `web/` et `scripts/` (l’import audio continue d’utiliser l’environnement Python ci-dessus).

```sh
python -m unittest discover -s listening_player/tests
python listening_player/desktop_app.py --smoke-test
```

</details>

---

La capture d’écran utilise un texte d’entraînement original. Le code source est distribué sous [licence MIT](../LICENSE). Les licences des logiciels tiers et des modèles inclus dans l’installateur hors ligne Windows figurent dans [THIRD_PARTY_NOTICES.txt](../packaging/windows/notices/THIRD_PARTY_NOTICES.txt).
