# Project-local Android 15 test device. Do not operate a user's phone or existing AVD.
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../build/sdk").Path
if ($root -match '[^\x00-\x7f]') {
  # QEMU on Windows may fail to launch from a path with CJK characters.
  $alias=Join-Path ([IO.Path]::GetTempPath()) 'SyncListen-AndroidQA-5582'
  if(!(Test-Path $alias)){New-Item -ItemType Junction -Path $alias -Target $root | Out-Null}
  if((Get-Item $alias).Target -ne $root){throw 'The test SDK link points to a different project.'}
  $root=$alias
}
$env:ANDROID_HOME=$root
$env:ANDROID_SDK_ROOT=$root
$env:ANDROID_USER_HOME=Join-Path $root 'user'
$env:ANDROID_AVD_HOME=Join-Path $root 'user/avd'
$env:ANDROID_EMULATOR_HOME=$env:ANDROID_USER_HOME
$env:ANDROID_ADB_SERVER_PORT='5043'
$adb=Join-Path $root 'adb/platform-tools/adb.exe'
$env:PATH=(Split-Path $adb)+';'+$env:PATH
$serial='emulator-5582'
$emu=Join-Path $root 'emu35/emulator/emulator.exe'
$avd=Join-Path $env:ANDROID_AVD_HOME 'ListenCheck35.avd'
if($args[0] -eq 'start'){
  New-Item -Force -ItemType Directory -Path $avd | Out-Null
  New-Item -Force -ItemType Directory -Path "$root/platforms" | Out-Null
  if(!(Test-Path "$root/platform-tools")){Copy-Item -Recurse -LiteralPath "$root/adb/platform-tools" -Destination "$root/platform-tools"}
  @"
avd.ini.encoding=UTF-8
path=$avd
target=android-35
"@ | Set-Content "$env:ANDROID_AVD_HOME/ListenCheck35.ini" -Encoding utf8
  @"
AvdId=ListenCheck35
PlayStore.enabled=false
abi.type=x86_64
avd.ini.displayname=ListenCheck35
disk.dataPartition.size=5G
hw.cpu.arch=x86_64
hw.cpu.ncore=4
hw.gpu.enabled=yes
hw.gpu.mode=host
hw.keyboard=yes
hw.lcd.density=420
hw.lcd.height=2340
hw.lcd.width=1080
hw.ramSize=4096
hw.sensors.orientation=yes
image.sysdir.1=avdimg/x86_64/
tag.id=default
target=android-35
vm.heapSize=512
"@ | Set-Content "$avd/config.ini" -Encoding utf8
  & $adb -P 5043 start-server
  $homeDir=Split-Path $emu
  $env:PATH="$homeDir\lib64;$homeDir;$homeDir\lib64\qt\lib;$env:PATH"
  $qemu=Join-Path $homeDir 'qemu/windows-x86_64'
  foreach ($dll in (Get-ChildItem "$homeDir/lib64" -Filter '*.dll')) {
    if (!(Test-Path (Join-Path $qemu $dll.Name))) { Copy-Item -LiteralPath $dll.FullName -Destination $qemu }
  }
  $proc=Start-Process -WindowStyle Hidden -WorkingDirectory $root -FilePath $emu -ArgumentList '-avd ListenCheck35 -port 5582 -no-window -no-audio -no-boot-anim -no-snapshot -gpu host -no-metrics -feature -Vulkan -verbose -camera-back none -camera-front none' -RedirectStandardOutput "$root/emu.log" -RedirectStandardError "$root/errors.log" -PassThru
  "emulator pid $($proc.Id)"
  for ($i=0;$i -lt 80;$i++){
    Start-Sleep 3
    if($proc.HasExited){"exit "+$proc.ExitCode;Get-Content "$root/emu.log","$root/errors.log" -Tail 15;exit 1}
    if((& $adb -P 5043 -s $serial shell getprop sys.boot_completed 2>$null) -eq '1'){'boot ok'; exit 0}
  }
  Get-Content "$root/emu.log","$root/errors.log" -Tail 20; exit 2
} else {
  & $adb -P 5043 -s $serial @args
  exit $LASTEXITCODE
}
