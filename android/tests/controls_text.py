"""Source-level regression checks for Android touch wording and hidden stars."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ui_text import adapt  # noqa: E402


def main() -> None:
    desktop = ROOT.parent / "listening_player" / "web"
    html, js = adapt(
        (desktop / "index.html").read_text(encoding="utf-8"),
        (desktop / "app.js").read_text(encoding="utf-8"),
    )
    assert "按空格继续" not in html + js
    assert "点播放继续" in html + js
    assert "收藏的说明句暂不显示" in js
    assert "isSkippableDirection(seg)" in js
    assert "state.starredIds.has(seg.id) && isSkippableDirection(seg)" in js
    assert "phone-reveal-hidden-stars" in js and "els.hideDirectionsBtn.click()" in js
    assert "每句播完自动暂停，点播放继续" in js
    print("Android touch wording and hidden-star recovery: PASS")


if __name__ == "__main__":
    main()
