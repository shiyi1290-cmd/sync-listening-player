"""Adapt only the Android copy of the shared player's track/seek lifecycle."""


def adapt(js):
    def replace(before, after):
        nonlocal js
        if js.count(before) != 1:
            raise RuntimeError("Desktop timeline changed: " + before[:85])
        js = js.replace(before, after)

    # The phone drawer closes on its own. Do not reload the current item or
    # discard its paused position, A/B loop, search, or playback state.
    replace('    btn.addEventListener("click", () => selectSet(item.set_id, { restoreSavedPos: false }));',
            '''    btn.addEventListener("click", () => {
      if (item.set_id === state.currentSetId && !els.audio.error) {
        savePlaybackPosition();
        return;
      }
      selectSet(item.set_id, { restoreSavedPos: true });
    });''')
    replace('await selectSet(nextSet.set_id, { restoreSavedPos: false });',
            'await selectSet(nextSet.set_id, { restoreSavedPos: true });')
    replace('savedPos > 3 && savedPos < dur - 2', 'savedPos > 0 && savedPos < dur - 0.05')

    # Assigning currentTime with HAVE_NOTHING sets a *default* start time
    # which WebView can carry to the next src, even after removeAttribute/load.
    # Keep the last user request in the current track's state instead.
    replace('    pendingRestorePos: false,', '    pendingRestorePos: false,\n    pendingSeek: null,')
    replace('    state.pendingRestorePos = Boolean(restoreSavedPos);',
            '    state.pendingSeek = null;\n    state.pendingRestorePos = Boolean(restoreSavedPos);')
    replace('''    if (!els.audio.src) return;
    state.positionTouched = true;''',
            '''    if (state.isSwitchingSet || !els.audio.src) return;
    if (els.audio.error) {
      showToast("音频加载失败，请重新选择这首音频或重新导入。");
      return;
    }
    if (els.audio.readyState < 1) {
      state.pendingSeek = { seconds, syncTimeOverride, sentenceIdx };
      state.pendingRestorePos = false;
      if (autoPlay && els.audio.paused) els.audio.play().catch(() => {});
      return;
    }
    state.pendingSeek = null;
    state.positionTouched = true;''')
    replace('''    els.audio.addEventListener("loadedmetadata", () => {
      if (state.isSwitchingSet) return;''',
            '''    els.audio.addEventListener("error", () => {
      if (!els.audio.error || !els.audio.src || state.isSwitchingSet) return;
      state.pendingSeek = null;
      els.audio.pause();
      updatePlayButtonUI();
      showToast("音频加载失败，请重新选择这首音频或重新导入。", 3600);
    });
    els.audio.addEventListener("loadedmetadata", () => {
      if (state.isSwitchingSet || els.audio.readyState < 1 || state.loadedAudioSetId !== state.currentSetId) return;''')
    replace('      if (state.pendingRestorePos && state.currentSetId && state.loadedAudioSetId === state.currentSetId) {',
            '''      if (state.pendingSeek) {
        const { seconds, syncTimeOverride, sentenceIdx } = state.pendingSeek;
        seekTo(seconds, false, syncTimeOverride, sentenceIdx);
      } else if (state.pendingRestorePos && !state.isSeeking) {''')
    replace('''  function handlePlaybackTick() {
    if (state.isSwitchingSet) return;''',
            '''  function handlePlaybackTick() {
    if (state.isSwitchingSet || els.audio.readyState < 1 || els.audio.error) return;''')
    replace('''    els.audio.addEventListener("seeked", () => {
      resetAudioClockAnchor();''',
            '''    els.audio.addEventListener("seeked", () => {
      if (els.audio.paused) savePlaybackPosition();
      resetAudioClockAnchor();''')
    replace('    if (!els.audio.src || els.audio.readyState < 1) return;',
            '    if (!els.audio.src || els.audio.readyState < 1 || els.audio.error) return;')
    replace('''  function togglePlayPause() {
    if (!els.audio.src) {''',
            '''  function togglePlayPause() {
    if (els.audio.error) {
      showToast("音频加载失败，请重新选择这首音频或重新导入。");
      return;
    }
    if (!els.audio.src) {''')
    return js
