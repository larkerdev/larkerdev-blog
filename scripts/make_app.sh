#!/bin/bash
# 把管理端包成一个 macOS 应用：双击即起服务 + 用 Chrome 应用窗口打开（无地址栏）。
# 用法：bash scripts/make_app.sh
set -e

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$HOME/Applications/创作志管理端.app"
PY=/usr/bin/python3
URL="http://127.0.0.1:8800/admin/"

[ -f "$ROOT/admin/ui/icon-512.png" ] || python3 "$ROOT/scripts/make_icons.py"

rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>创作志管理端</string>
  <key>CFBundleDisplayName</key><string>创作志管理端</string>
  <key>CFBundleIdentifier</key><string>com.larkerdev.blogadmin</string>
  <key>CFBundleVersion</key><string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launch</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>LSUIElement</key><true/>
  <key>NSHighResolutionCapable</key><true/>
</dict>
</plist>
PLIST

cat > "$APP/Contents/MacOS/launch" <<LAUNCH
#!/bin/bash
ROOT="$ROOT"
PY="$PY"
URL="$URL"
LOG=/tmp/blogadmin-app.log

if [ ! -f "\$ROOT/scripts/appctl.py" ]; then
  osascript -e 'display alert "找不到项目目录" message "\$ROOT 不存在"' >/dev/null 2>&1
  exit 1
fi

"\$PY" "\$ROOT/scripts/appctl.py" start >>"\$LOG" 2>&1

for B in "/Applications/Google Chrome.app" "/Applications/Microsoft Edge.app" "/Applications/Brave Browser.app"; do
  if [ -d "\$B" ]; then
    open -na "\$B" --args --app="\$URL" --window-size=1320,940
    exit 0
  fi
done
open "\$URL"
LAUNCH
chmod +x "$APP/Contents/MacOS/launch"

TMP="$(mktemp -d)/icon.iconset"
mkdir -p "$TMP"
# iconutil 要求完整的 iconset 命名，缺一个就报 Invalid Iconset
make_icon() { sips -z "$2" "$2" "$ROOT/admin/ui/icon-512.png" --out "$TMP/$1" >/dev/null; }
make_icon icon_16x16.png 16
make_icon icon_16x16@2x.png 32
make_icon icon_32x32.png 32
make_icon icon_32x32@2x.png 64
make_icon icon_128x128.png 128
make_icon icon_128x128@2x.png 256
make_icon icon_256x256.png 256
make_icon icon_256x256@2x.png 512
make_icon icon_512x512.png 512
make_icon icon_512x512@2x.png 1024
iconutil -c icns "$TMP" -o "$APP/Contents/Resources/icon.icns"
rm -rf "$TMP"

/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" >/dev/null 2>&1 || true
echo "已生成：$APP"
echo "打开方式：启动台 / 聚焦搜索「创作志管理端」，或 open -a \"$APP\""
