"""Optional, large test-only dependencies. Android app builds do not need an emulator."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from prepare import SDK, fetch
if __name__ == '__main__':
    fetch(('build/sdk/avdimg.zip',SDK+'sys-img/android/x86_64-35_r02.zip','2d857d170c0d1b827149565da34b3383e5306f7f'))
    fetch(('build/sdk/emu35.zip',SDK+'emulator-windows_x64-12836668.zip','dd2b5df9386c82b78977acc0e9ae312be4da16eba06ef656fd0d4ea74dd83574'))
