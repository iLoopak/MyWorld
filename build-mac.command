#!/bin/zsh
set -euo pipefail
cd "${0:A:h}"
u="${UNITY_EDITOR:-$HOME/Applications/Unity/Hub/Editor/6000.3.29f1/Unity.app/Contents/MacOS/Unity}"
mkdir -p Logs
"$u" -batchmode -nographics -quit -projectPath "$PWD" -executeMethod MyWorldBuild.Build -logFile "$PWD/Logs/mac-build.log"
grep -F 'MYWORLD BUILD PASS' "$PWD/Logs/mac-build.log"
codesign --force --sign - Build/MyWorld.app
codesign --verify --deep --strict Build/MyWorld.app
