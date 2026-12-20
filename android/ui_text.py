"""Mobile-only prompts and recovery for filtered favourites in the copied web UI."""


def adapt(html: str, js: str) -> tuple[str, str]:
    html = html.replace("按空格继续", "点播放继续")
    js = js.replace("按空格继续", "点播放继续").replace("请先按 A 设置起点", "请先点“设 A 点”")
    old = '      } else if (state.starredOnly) {\n        emptyMsg = "当前曲目还没有收藏的句子，点击任意句子右上角 ☆ 即可收藏。";'
    if js.count(old) != 1:
        raise ValueError("Desktop starred-empty message changed")
    # The query branch above still takes precedence. Reuse the existing toggle to
    # update its stored preference, skip ranges and display without starting audio.
    hidden = '''      } else if (state.starredOnly && state.hideDirections &&
          state.segments.some(seg => state.starredIds.has(seg.id) && isSkippableDirection(seg))) {
        container.innerHTML = '<div class="empty-state"><p>已开启“隐藏说明”，收藏的说明句暂不显示。</p>' +
          '<button type="button" class="phone-btn phone-reveal-hidden-stars">显示说明并查看收藏</button></div>';
        container.querySelector(".phone-reveal-hidden-stars").onclick = () => els.hideDirectionsBtn.click();
        return;
'''
    return html, js.replace(old, hidden + old)
