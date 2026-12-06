#!/usr/bin/env python3
"""One-command setup for the JIBONMESH Flutter app.

What it does (run it from anywhere):
  1. runs `flutter create` to generate the Android project in  mobile/app/
  2. copies this folder's  lib/  and  pubspec.yaml  into it
  3. adds the Android permissions + cleartext HTTP flag to AndroidManifest.xml
  4. sets minSdk to 26 (needed by Nearby Connections)

Usage:   python mobile/tools/build_project.py          (add --skip-create if mobile/app already exists)
Then:    cd mobile/app && flutter pub get && flutter run
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

MOBILE = Path(__file__).resolve().parent.parent
APP = MOBILE / "app"

PERMISSIONS = [
    ('android.permission.INTERNET', ''),
    ('android.permission.ACCESS_NETWORK_STATE', ''),
    ('android.permission.ACCESS_WIFI_STATE', ''),
    ('android.permission.CHANGE_WIFI_STATE', ''),
    ('android.permission.BLUETOOTH', ' android:maxSdkVersion="30"'),
    ('android.permission.BLUETOOTH_ADMIN', ' android:maxSdkVersion="30"'),
    ('android.permission.ACCESS_COARSE_LOCATION', ''),
    ('android.permission.ACCESS_FINE_LOCATION', ''),
    ('android.permission.BLUETOOTH_ADVERTISE', ''),
    ('android.permission.BLUETOOTH_CONNECT', ''),
    ('android.permission.BLUETOOTH_SCAN', ''),
    ('android.permission.NEARBY_WIFI_DEVICES', ''),
]


def patch_manifest(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    lines = []
    for name, extra in PERMISSIONS:
        if f'"{name}"' not in text:
            lines.append(f'    <uses-permission android:name="{name}"{extra} />')
    if lines:
        block = "\n".join(lines) + "\n\n    "
        text, n = re.subn(r"<application", block + "<application", text, count=1)
        if n != 1:
            raise SystemExit("Could not find <application> in AndroidManifest.xml. Add the permissions manually (see README).")
    if "usesCleartextTraffic" not in text:
        text = text.replace("<application", '<application\n        android:usesCleartextTraffic="true"', 1)
    text = re.sub(r'android:label="jibonmesh"', 'android:label="JIBONMESH"', text)
    path.write_text(text, encoding="utf-8")
    print("  patched", path)


def patch_gradle() -> None:
    for name in ("build.gradle.kts", "build.gradle"):
        f = APP / "android" / "app" / name
        if not f.exists():
            continue
        text = f.read_text(encoding="utf-8")
        new, n1 = re.subn(r"minSdk\s*=\s*flutter\.minSdkVersion", "minSdk = 26", text)
        new, n2 = re.subn(r"minSdkVersion\s+flutter\.minSdkVersion", "minSdkVersion 26", new)
        if n1 + n2 == 0:
            print(f"  WARNING: could not find minSdk in {f}. Set it to 26 by hand.")
        else:
            f.write_text(new, encoding="utf-8")
            print("  patched", f)
        return
    print("  WARNING: android/app/build.gradle(.kts) not found. Set minSdk to 26 by hand.")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-create", action="store_true", help="do not run flutter create (mobile/app already exists)")
    args = ap.parse_args()

    if not args.skip_create:
        flutter = shutil.which("flutter")
        if not flutter:
            raise SystemExit("`flutter` was not found. Install Flutter and make sure `flutter --version` works in this terminal.")
        if APP.exists():
            raise SystemExit(f"{APP} already exists. Delete it or run with --skip-create.")
        print("1/4 flutter create ...")
        cmd = [flutter, "create", "--org", "com.jibonmesh", "--project-name", "jibonmesh", "--platforms", "android", "app"]
        r = subprocess.run(cmd, cwd=MOBILE, shell=(os.name == "nt"))
        if r.returncode != 0:
            raise SystemExit("flutter create failed. Fix the message above (run `flutter doctor`) and try again.")
    elif not APP.exists():
        raise SystemExit(f"{APP} does not exist; run without --skip-create.")

    print("2/4 copying lib/ and pubspec.yaml ...")
    shutil.rmtree(APP / "lib", ignore_errors=True)
    shutil.copytree(MOBILE / "lib", APP / "lib")
    shutil.copy2(MOBILE / "pubspec.yaml", APP / "pubspec.yaml")
    widget_test = APP / "test" / "widget_test.dart"
    if widget_test.exists():
        widget_test.unlink()  # the default counter test does not match this app

    print("3/4 patching AndroidManifest.xml ...")
    manifest = APP / "android" / "app" / "src" / "main" / "AndroidManifest.xml"
    if not manifest.exists():
        raise SystemExit(f"{manifest} not found.")
    patch_manifest(manifest)

    print("4/4 setting minSdk ...")
    patch_gradle()

    print("\nDone. Next:\n  cd mobile/app\n  flutter pub get\n  flutter run   (with an Android phone or emulator connected)")


if __name__ == "__main__":
    sys.exit(main())
