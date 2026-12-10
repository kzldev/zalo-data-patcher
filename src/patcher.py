"""Build and manage isolated Zalo copies on macOS."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import itertools
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

COPY_ID = "dev.kzldev.zalodata.copy"
LAUNCHER_ID = "dev.kzldev.zalodata.launcher"
VERSION = "26.11.10"
BUILD = "26.11.10.3400"
RELEASE = BUILD + "-2"
ASAR_HASH = "9217d0e419c4f2b89033cf23e89073de0052d7417e6e16270afc2d68e31896d2"
INFO_HASH = "f2333b6a27ba384ea176f71d8bf45f323ae465092921ca51ea121f20912abe1a"
VENDOR = '=identifier "com.vng.zalo" and anchor apple generic and certificate leaf[subject.OU] = "CVB6BX97VM"'
DISK_CHECK = rb'let e="";e="/";const\{error:t,result:n\}=([or])\(e\);'
SET_PROFILE = (
    b"const a=require('electron').app;"
    b"const paths=require('path');"
    b"const releaseDir=paths.resolve(process.resourcesPath,'../../..');"
    b"const profileDir=paths.join(releaseDir,'profile');"
    b"const homeDir=paths.join(releaseDir,'home');"
    b"if(process.env.ZP?.normalize()!==profileDir.normalize()||"
    b"process.env.CFFIXED_USER_HOME?.normalize()!==homeDir.normalize()){"
    b"const launcher=paths.resolve(releaseDir,'../..','M\\u1edf Zalo DATA.app');"
    b"if(require('fs').existsSync(launcher)){"
    b"require('child_process').spawn('/bin/sh',['-c',"
    b"'i=0; while kill -0 \"$1\" 2>/dev/null; do "
    b"[ \"$i\" -lt 50 ] || exit 1; i=$((i+1)); /bin/sleep 0.2; done; "
    b"exec /usr/bin/open \"$2\"','zalo-launcher',String(process.pid),launcher],"
    b"{detached:true,stdio:'ignore'}).unref();"
    b"}else{require('electron').dialog.showErrorBox("
    b"'Zalo DATA','H\\u00e3y m\\u1edf M\\u1edf Zalo DATA.app t\\u1eeb th\\u01b0 m\\u1ee5c .zalo-data-patcher.');}"
    b"a.exit(0);return;}"
    b"a.setPath('appData',profileDir);"
    b"a.setPath('userData',paths.join(profileDir,'ZaloData'));"
)


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.hexdigest()


def write_json(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as temp:
        tmp = Path(temp.name)
        json.dump(data, temp, indent=2)
        temp.flush()
        os.fsync(temp.fileno())
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def executable(app):
    return app / "Contents/MacOS/Zalo"


def processes():
    lines = subprocess.check_output(("/bin/ps", "-axww", "-o", "pid=,comm="), text=True)
    return [line.strip().split(None, 1) for line in lines.splitlines() if line.strip()]


def volume_identity(volume):
    info = plistlib.loads(subprocess.check_output(
        ("/usr/sbin/diskutil", "info", "-plist", str(volume))))
    if info.get("MountPoint") != str(volume) or not info.get("VolumeUUID"):
        raise ValueError("Hãy chọn ổ đĩa đã gắn, ví dụ /Volumes/DATA.")
    return info["VolumeUUID"]


def existing_directory(path):
    if not path.is_dir() or path.resolve() != path:
        raise ValueError(f"Không tìm thấy thư mục thật: {path}")
    return path


@contextmanager
def operation(root, create=False):
    if create:
        root.mkdir(mode=0o700, exist_ok=True)
    existing_directory(root)
    if root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        raise ValueError("Thư mục công cụ cần thuộc người dùng hiện tại và có quyền 700.")
    fd = os.open(root / ".lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)


def packed_files(entries, prefix=""):
    for name, entry in entries.items():
        path = prefix + name
        if "files" in entry:
            yield from packed_files(entry["files"], path + "/")
        elif "offset" in entry:
            yield path, entry


def patch(archive, volume):
    data = archive.read_bytes()
    _, padded, _, json_size = struct.unpack_from("<4I", data)
    archive_start = 8 + padded
    header = json.loads(data[16:16 + json_size])
    literal = json.dumps(str(volume)).encode("ascii")
    files = sorted(packed_files(header["files"]), key=lambda pair: int(pair[1]["offset"]))
    changes = []
    chunks = []
    cursor = archive_start
    offset_delta = 0
    for path, entry in files:
        start = archive_start + int(entry["offset"])
        end = start + entry["size"]
        entry["offset"] = str(int(entry["offset"]) + offset_delta)
        if path != "bootstrap.js" and not (path.startswith("pc-dist/") and path.endswith(".js")):
            continue
        old = data[start:end]
        if path == "bootstrap.js":
            compact = old.replace(b"require('electron').app", b"a")
            compact = re.sub(rb"\s*([{}();=,])\s*", rb"\1", compact).strip()
            new, count = SET_PROFILE + compact, 1
        else:
            def substitute(match):
                return b"const{error:t,result:n}=" + match[1] + b"(" + literal + b");"
            new, count = re.subn(DISK_CHECK, substitute, old)
        if not count:
            continue
        if count != 1 or cursor > start:
            raise ValueError(f"Không thể vá an toàn mục {path}.")
        integrity = entry["integrity"]
        if integrity["algorithm"] != "SHA256" or integrity["hash"] != digest(old):
            raise ValueError(f"Thông tin toàn vẹn không khớp: {path}.")
        block = integrity["blockSize"]
        integrity["hash"] = digest(new)
        integrity["blocks"] = [digest(new[i:i + block]) for i in range(0, len(new), block)]
        chunks.extend((memoryview(data)[cursor:start], new))
        cursor = end
        offset_delta += len(new) - len(old)
        entry["size"] = len(new)
        changes.append(path)
    if len(changes) != 5 or not any("compact-app-pc" in path for path in changes):
        raise ValueError(f"Số điểm sửa không khớp bản đã kiểm thử: {len(changes)}.")
    new_header = json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode()
    aligned = (len(new_header) + 3) & ~3
    fields = struct.pack("<4I", 4, aligned + 8, aligned + 4, len(new_header))
    with archive.open("wb") as stream:
        stream.writelines(itertools.chain(
            (fields, new_header, bytes(aligned - len(new_header))),
            chunks, (memoryview(data)[cursor:],)))
    return digest(new_header)


def check_original(app):
    existing_directory(app)
    info_path = app / "Contents/Info.plist"
    info = plistlib.loads(info_path.read_bytes())
    if (info.get("CFBundleShortVersionString"), info.get("CFBundleVersion")) != (VERSION, BUILD):
        raise ValueError(f"Phiên bản chưa hỗ trợ: {info.get('CFBundleVersion')}.")
    run("/usr/bin/codesign", "--verify", "--strict", "--deep", "-R", VENDOR, app)
    if file_hash(info_path) != INFO_HASH or file_hash(app / "Contents/Resources/app.asar") != ASAR_HASH:
        raise ValueError("SHA-256 khác bản chính thức đã kiểm thử.")


def verify_copy(app):
    existing_directory(app)
    run("/usr/bin/codesign", "--verify", "--strict", "--deep", "-R",
        f'=identifier "{COPY_ID}"', app)
    recorded = json.loads((app.parent / "integrity.json").read_text())
    if file_hash(app / "Contents/Resources/app.asar") != recorded["asar"]:
        raise ValueError("Bản sao đã thay đổi. Có thể chọn Quay lại nếu còn bản trước.")
    if file_hash(app / "Contents/Info.plist") != recorded["plist"]:
        raise ValueError("Info.plist của bản sao đã thay đổi.")


def sign_copy(app, original, work):
    frameworks = app / "Contents/Frameworks"
    nested = [path for path in app.rglob("*.app") if path.is_dir() and not path.is_symlink()]
    nested.sort(key=lambda path: len(path.parts), reverse=True)
    for framework in frameworks.glob("*.framework"):
        if framework.is_dir() and not framework.is_symlink():
            run("/usr/bin/codesign", "--force", "--sign", "-", "--preserve-metadata=entitlements",
                framework)
    for target in [*nested, app]:
        source = original / target.relative_to(app)
        entitlements = subprocess.run(("/usr/bin/codesign", "-d", "--entitlements", ":-", source),
                                      capture_output=True, check=True).stdout
        command = ["/usr/bin/codesign", "--force", "--sign", "-"]
        if entitlements:
            path = work / "entitlements.plist"
            path.write_bytes(entitlements)
            command.extend(("--entitlements", path))
        run(*command, target)


def make_version(root, source, old_release):
    versions = root / "versions"
    versions.mkdir(mode=0o700, exist_ok=True)
    existing_directory(versions)
    release = versions / RELEASE
    if release.exists():
        verify_copy(release / "Zalo DATA.app")
        return
    with tempfile.TemporaryDirectory(prefix=".build-", dir=versions) as temporary:
        work = Path(temporary)
        candidate = work / RELEASE
        candidate.mkdir()
        app = candidate / "Zalo DATA.app"
        run("/usr/bin/ditto", source, app)
        resources = app / "Contents/Resources"
        plist_path = app / "Contents/Info.plist"
        archive = resources / "app.asar"
        if file_hash(archive) != ASAR_HASH or file_hash(plist_path) != INFO_HASH:
            raise ValueError("Bản nguồn thay đổi trong lúc chép.")
        info = plistlib.loads(plist_path.read_bytes())
        info["CFBundleIdentifier"] = COPY_ID
        info["ElectronAsarIntegrity"]["Resources/app.asar"]["hash"] = patch(archive, root.parent)
        plist_path.write_bytes(plistlib.dumps(info))
        sign_copy(app, source, work)
        write_json(candidate / "integrity.json", {"asar": file_hash(archive), "plist": file_hash(plist_path)})
        verify_copy(app)
        profile = candidate / "profile"
        if old_release:
            previous = existing_directory(versions / old_release / "profile")
            links = [p for p in previous.rglob("*") if p.is_symlink()
                     and not (p.parent == previous / "ZaloData" and p.name.startswith("Singleton"))]
            if links:
                raise ValueError("Hồ sơ bản vá trước có symlink. Hãy giữ bản đó để kiểm tra.")
            shutil.copytree(previous, profile, ignore=shutil.ignore_patterns("Singleton*"))
        else:
            profile.mkdir()
        (profile / "ZaloData").mkdir(exist_ok=True)
        (candidate / "home/tmp").mkdir(parents=True)
        candidate.rename(release)


def state(root):
    result = json.loads((root / "state.json").read_text())
    for name in ("active", "previous"):
        if result[name] is not None and not re.fullmatch(r"[0-9][0-9.]*-[0-9]+", result[name]):
            raise ValueError("Mã phiên bản trong cấu hình không hợp lệ.")
    return result


def build_launcher(root, volume, uuid):
    app = root / "Mở Zalo DATA.app"
    if app.exists():
        existing_directory(app)
        run("/usr/bin/codesign", "--verify", "--strict", "-R",
            f'=identifier "{LAUNCHER_ID}"', app)
        return
    source = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix=".launcher-", dir=root) as temporary:
        bundle = Path(temporary) / app.name
        resources = bundle / "Contents/Resources"
        resources.mkdir(parents=True)
        binary = bundle / "Contents/MacOS/OpenZalo"
        binary.parent.mkdir()
        info = {
            "CFBundleExecutable": binary.name, "CFBundleIdentifier": LAUNCHER_ID,
            "CFBundleName": "Mở Zalo DATA", "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": "1.0.0", "CFBundleVersion": "1", "LSUIElement": True,
        }
        (bundle / "Contents/Info.plist").write_bytes(plistlib.dumps(info))
        shutil.copy2(__file__, resources / "patcher.py")
        write_json(resources / "location.json", {"volume": str(volume), "uuid": uuid})
        run("/usr/bin/swiftc", "-O", "-module-cache-path", Path(temporary) / "module-cache",
            source / "Launcher.swift", "-o", binary)
        run("/usr/bin/codesign", "--force", "--sign", "-", bundle)
        run("/usr/bin/codesign", "--verify", "--strict", bundle)
        bundle.rename(app)


def start_copy(candidate):
    profile = existing_directory(candidate / "profile")
    home = existing_directory(candidate / "home")
    user_data = existing_directory(profile / "ZaloData")
    env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home),
               TMPDIR=str(home / "tmp") + "/", ZP=str(profile))
    with (home / "launch.log").open("wb") as log:
        return subprocess.Popen(
            (executable(candidate / "Zalo DATA.app"), "--use-mock-keychain",
             f"--user-data-dir={user_data}"), env=env, cwd=home,
            stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True,
        )


def launch(root, config):
    active = root / "versions" / config["active"]
    app = active / "Zalo DATA.app"
    verify_copy(app)
    source = Path(config["source"])
    for pid, image in processes():
        if image == str(executable(app)):
            return
        if image in {str(executable(source)), "/Applications/Zalo.app/Contents/MacOS/Zalo"}:
            raise ValueError("Hãy thoát Zalo gốc trước khi mở bản vá.")
        if image.startswith(str(root / "versions") + "/") and image.endswith("/Contents/MacOS/Zalo"):
            raise ValueError("Hãy thoát bản vá đang mở trước khi chuyển phiên bản.")
    process = start_copy(active)
    deadline = time.monotonic() + 40
    child_prefix = str(app / "Contents/Frameworks") + "/"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            break
        if any(image.startswith(child_prefix) and image.endswith("/Zalo Helper (Renderer)")
               for _, image in processes()):
            return
        time.sleep(0.5)
    raise ValueError(f"Zalo chưa mở được giao diện. Xem {active / 'home/launch.log'}.")


def entry(args):
    if args.command == "launcher":
        location = json.loads(args.path.read_text())
        volume = Path(location["volume"])
        if volume_identity(volume) != location["uuid"]:
            raise ValueError("Đang gắn nhầm ổ đĩa.")
    else:
        volume = args.volume.expanduser().resolve()
        volume_identity(volume)
    root = volume / ".zalo-data-patcher"
    with operation(root, create=args.command == "install"):
        if args.command == "install":
            source = args.source.expanduser().resolve()
            if source.is_relative_to(root):
                raise ValueError("Hãy chọn Zalo gốc đã cài.")
            check_original(source)
            if shutil.disk_usage(volume).free < 2 * 1024**3:
                raise ValueError("Ổ đích cần ít nhất 2 GiB trống để tạo bản sao.")
            config = state(root) if (root / "state.json").exists() else {"active": None, "previous": None}
            old = config["active"]
            if old and old != RELEASE and any(image.startswith(str(root / "versions" / old) + "/")
                                             for _, image in processes()):
                raise ValueError("Hãy thoát bản vá đang dùng trước khi tạo hồ sơ phiên bản mới.")
            make_version(root, source, old)
            build_launcher(root, volume, volume_identity(volume))
            config.update(source=str(source), active=RELEASE, previous=old if old != RELEASE else config["previous"])
            write_json(root / "state.json", config)
            print(root / "Mở Zalo DATA.app")
            return
        config = state(root)
        if args.command == "rollback":
            previous = config["previous"]
            if not previous:
                raise ValueError("Chưa có bản cũ để quay lại.")
            if any(image.startswith(str(root / "versions") + "/") for _, image in processes()):
                raise ValueError("Hãy thoát bản vá đang mở trước khi quay lại.")
            verify_copy(root / "versions" / previous / "Zalo DATA.app")
            config["active"], config["previous"] = previous, config["active"]
            write_json(root / "state.json", config)
            print(f"Đã chọn bản {previous}.")
        elif args.command == "status":
            print(f'Bản đang chọn {config["active"]}, bản trước {config["previous"] or "chưa có"}.')
            verify_copy(root / "versions" / config["active"] / "Zalo DATA.app")
        else:
            launch(root, config)


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    install = commands.add_parser("install")
    install.add_argument("source", type=Path)
    install.add_argument("volume", type=Path)
    for command in ("open", "status", "rollback"):
        sub = commands.add_parser(command)
        sub.add_argument("volume", type=Path)
    commands.add_parser("launcher").add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        entry(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == "__main__":
    os.umask(0o077)
    main()
