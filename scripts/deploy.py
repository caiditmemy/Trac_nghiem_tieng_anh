#!/usr/bin/env python3
"""Sets up NamBeDe with one command on Windows, macOS and Linux.

    python3 scripts/deploy.py install    install what this machine is missing: Docker, JDK 17, Android CLI, SDK, an emulator
    python3 scripts/deploy.py env        create .env with a random JWT secret (the deploy does it too)
    python3 scripts/deploy.py status     is this machine ready to deploy? and what is running now
    python3 scripts/deploy.py            everything: the system in Docker, demo data, the Android app on an emulator
    python3 scripts/deploy.py backend    only the system in Docker (PostgreSQL, 4 services, gateway, web)
    python3 scripts/deploy.py seed       only the demo data
    python3 scripts/deploy.py android    only the Android app: build it, start an emulator, install and open it
    python3 scripts/deploy.py smoke      check the app on the emulator: log in, open every screen, take screenshots
    python3 scripts/deploy.py stop       stop the containers, keep the data

On Windows type `py scripts\\deploy.py` instead of `python3 scripts/deploy.py`; on macOS and Linux `make deploy` works too.
Needs Docker (Docker Desktop on Windows and macOS) and Python 3.9 or newer; Java, Maven and Node run in containers.
The Android steps also need the Android SDK and an emulator, from Google's Android CLI (`android`, which `install` sets
up) or Android Studio. Every deploy first checks the machine like `status` does and stops before changing anything when
something is missing; --no-android leaves the Android part out. When the Android CLI is there it starts the emulator,
installs and opens the app and reads the screen; otherwise the SDK's own emulator and adb do. The APK is built with
the machine's JDK 17 when there is one (fast), otherwise inside Docker with the same image as CI.
"""

from __future__ import annotations  # the type hints below also work on the Python 3.9 that ships with macOS

import argparse
import getpass
import json
import os
import platform
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, NamedTuple, NoReturn

ROOT = Path(__file__).resolve().parent.parent
ANDROID_DIR = ROOT / "android"
APK = ANDROID_DIR / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
SHOTS = ANDROID_DIR / "app" / "build" / "smoke"
PACKAGE = "vn.edu.qnu.st.nambede"
ACTIVITY = PACKAGE + ".MainActivity"
API = "http://localhost:8000/api"
ANDROID_IMAGE = "ghcr.io/cirruslabs/android-sdk:35"  # same image as the android job in .gitlab-ci.yml
SDK_PACKAGES = ["platforms/android-35", "build-tools/35.0.0"]  # what app/build.gradle.kts compiles against
NEW_AVD_PROFILE = "medium_phone"
EMULATOR_HELP = ("Máy ảo cần ảo hóa phần cứng: bật VT-x / AMD-V trong BIOS; Windows bật Windows Hypervisor Platform; "
                 "Linux cần quyền dùng KVM (sudo usermod -aG kvm $USER rồi đăng nhập lại).")
TABS = [("Bài tập", "bai-tap"), ("Luyện tập", "luyen-tap"), ("Từ vựng", "tu-vung"), ("Xếp hạng", "xep-hang")]
WINDOWS = os.name == "nt"
EXE = ".exe" if WINDOWS else ""
SELF = r"py scripts\deploy.py" if WINDOWS else "python3 scripts/deploy.py"  # how to run this script, for the hints


def step(title: str) -> None:
    print(f"\n==> {title}", flush=True)


def note(text: str) -> None:
    print(f"    {text}", flush=True)


def fail(text: str) -> NoReturn:
    print(f"\n[!] {text}", file=sys.stderr, flush=True)
    sys.exit(1)


def run(cmd: list, cwd: Path = ROOT, env: dict | None = None, check: bool = True) -> int:
    """Runs a command in the foreground and shows it first; stops the script when it fails, unless check is off."""
    cmd = [str(part) for part in cmd]
    print("    $ " + " ".join(shlex.quote(part) for part in cmd), flush=True)
    try:
        code = subprocess.run(cmd, cwd=cwd, env=env).returncode
    except OSError as error:
        fail(f"Không chạy được {cmd[0]}: {error}")
    if code != 0 and check:
        fail(f"Lệnh trên dừng với mã {code}.")
    return code


def capture(cmd: list, timeout: float = 120, stderr: bool = False) -> str | None:
    """Output of a command, or None when the program is missing, fails or hangs."""
    try:
        result = subprocess.run([str(part) for part in cmd], cwd=ROOT, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    return result.stderr if stderr else result.stdout


# ---------------------------------------------------------------- the system in Docker

def read_env() -> dict[str, str]:
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.strip().startswith("#"):
                values[key.strip()] = re.split(r"\s+#", value.strip(), maxsplit=1)[0].strip().strip("'\"")
    return values


def ensure_env() -> dict[str, str]:
    """Creates .env from .env.example on the first run. No secret to make: auth-service makes its own signing key."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        lines = (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()
        with open(env_file, "w", encoding="utf-8", newline="\n") as out:  # LF on Windows too
            out.write("\n".join(lines) + "\n")
        note("Đã tạo .env từ .env.example.")
    return read_env()


def docker_ready() -> None:
    if shutil.which("docker") is None:
        fail(f"Chưa có Docker. Cài tự động: {install_hint()} (hoặc tự cài: https://docs.docker.com/get-docker/)")
    if capture(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=60) is None:
        fail("Docker chưa chạy. Mở Docker Desktop rồi chạy lại. "
             "Trên Linux: sudo systemctl start docker, và thêm user vào nhóm docker để không cần sudo.")
    if capture(["docker", "compose", "version"]) is None:
        fail("Cần Docker Compose v2 (lệnh `docker compose`). Docker Desktop có sẵn; trên Linux cài gói docker-compose-plugin.")


def web_url(env: dict[str, str]) -> str:
    port = env.get("WEB_PORT", "80")
    return "http://nambede.dev.localhost" + ("" if port == "80" else f":{port}")


def backend() -> None:
    step("Hệ thống trong Docker: PostgreSQL, 4 service, gateway, web")
    docker_ready()
    env = ensure_env()
    note("Lần đầu mất vài phút để tải image và build, các lần sau nhanh hơn nhiều.")
    if run(["docker", "compose", "up", "-d", "--build", "--wait"], check=False) != 0:
        run(["docker", "compose", "ps", "-a"], check=False)
        fail("Có service chưa chạy được. Xem log: docker compose logs <tên service>. "
             "Nếu cổng 80 hoặc 5432 đang bị chiếm, đổi WEB_PORT hoặc POSTGRES_PORT trong .env rồi chạy lại.")
    note(f"Web: {web_url(env)}   Swagger: http://localhost:8000/docs")


def gateway_up(timeout: float) -> bool:
    deadline = time.time() + timeout
    while True:
        try:
            with urllib.request.urlopen(API + "/health", timeout=5) as response:
                if response.status == 200:
                    return True
        except (urllib.error.URLError, OSError):
            pass
        if time.time() >= deadline:
            return False
        time.sleep(2)


def seed() -> None:
    step("Dữ liệu demo")
    if not gateway_up(timeout=60):
        fail(f"Gateway ở {API} chưa trả lời. Chạy hệ thống trước: {command_hint('backend')}")
    run([sys.executable, ROOT / "scripts" / "demo_data.py", "--api", API])


# ---------------------------------------------------------------- Android: SDK, JDK, emulator

class Android:
    """The Android SDK of this machine, and Google's Android CLI when it is installed."""

    def __init__(self, sdk: Path, cli: str | None) -> None:
        self.sdk = sdk
        self.cli = cli
        self.adb = sdk / "platform-tools" / f"adb{EXE}"
        self.emulator = sdk / "emulator" / f"emulator{EXE}"

    def cli_cmd(self, *args: object) -> list:
        return [self.cli, f"--sdk={self.sdk}", *args]


def find_android_cli() -> str | None:
    """Google's Android CLI, also where its installers put it before PATH is refreshed. `android --version` prints a
    version number; the old SDK tool of the same name does not."""
    home = Path.home()
    candidates = [shutil.which("android"), str(home / ".local" / "bin" / "android"), "/opt/homebrew/bin/android",
                  "/usr/local/bin/android"]
    if WINDOWS:
        local = Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local")))
        candidates += [str(home / "AppData" / "AndroidCLI" / "android.exe"), str(local / "Microsoft" / "WinGet" / "Links" / "android.exe")]
    for cli in candidates:
        if cli and Path(cli).is_file():
            version = capture([cli, "--version"], timeout=60)
            if version and re.match(r"\s*\d+\.\d+", version):
                return cli
    return None


def find_sdk(cli: str | None) -> Path | None:
    home = Path.home()
    candidates = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT")]
    if cli:
        candidates.append((capture([cli, "info", "sdk"], timeout=60) or "").strip())
    if WINDOWS:
        candidates.append(str(Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local"))) / "Android" / "Sdk"))
    elif sys.platform == "darwin":
        candidates.append(str(home / "Library" / "Android" / "sdk"))
    candidates.append(str(home / "Android" / "Sdk"))
    for candidate in candidates:
        if candidate and (Path(candidate) / "platform-tools").is_dir():
            return Path(candidate)
    return None


def android_tools() -> Android | None:
    cli = find_android_cli()
    sdk = find_sdk(cli)
    if sdk is None and cli:
        note("Chưa có Android SDK: cài platform-tools và emulator bằng Android CLI")
        run([cli, "sdk", "install", "platform-tools", "emulator"])
        sdk = find_sdk(cli)
    if sdk is None:
        return None
    tools = Android(sdk, cli)
    if not tools.emulator.exists() and cli:
        run(tools.cli_cmd("sdk", "install", "emulator"))
    note(f"Android SDK: {sdk}. " + (f"Android CLI: {cli}" if cli else "Không có Android CLI, dùng emulator và adb của SDK."))
    return tools


def find_jdk() -> Path | None:
    """A JDK 17 to 21, the versions Gradle 8.9 runs on: JAVA_HOME, the system one, the ones package managers install,
    or the one bundled with Android Studio."""
    candidates = []
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]))
    if sys.platform == "darwin":
        for version in ("17", "21"):  # never run the /usr/bin/java stub, it asks to install Java
            java_home = capture(["/usr/libexec/java_home", "-v", version])
            if java_home:
                candidates.append(Path(java_home.strip()))
        candidates += [Path(prefix) / "opt" / "openjdk@17" / "libexec" / "openjdk.jdk" / "Contents" / "Home"
                       for prefix in ("/opt/homebrew", "/usr/local")]
        candidates.append(Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home"))
    else:
        java = shutil.which("java")
        if java:
            candidates.append(Path(java).resolve().parent.parent)
        if WINDOWS:
            program_files = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            candidates += sorted(program_files.glob("Eclipse Adoptium/jdk-17*")) + sorted(program_files.glob("Microsoft/jdk-17*"))
            candidates.append(program_files / "Android" / "Android Studio" / "jbr")
        else:
            candidates += sorted(Path("/usr/lib/jvm").glob("*17*")) + sorted(Path("/usr/lib/jvm").glob("*21*"))
            candidates += [Path("/opt/android-studio/jbr"), Path.home() / "android-studio" / "jbr"]
    for candidate in candidates:
        match = re.search(r'version "(\d+)', capture([candidate / "bin" / f"java{EXE}", "-version"], stderr=True) or "")
        if match and 17 <= int(match.group(1)) <= 21:
            return candidate
    return None


def build_apk(tools: Android, mode: str) -> None:
    jdk = None if mode == "docker" else find_jdk()
    if mode == "local" and jdk is None:
        fail("Không tìm thấy JDK 17 trở lên. Cài JDK 17 (ví dụ Eclipse Temurin) hoặc build trong Docker: --build docker")
    if jdk:
        note(f"Build trên máy này, JDK ở {jdk}")
        missing = [package for package in SDK_PACKAGES if not (tools.sdk / package).is_dir()]
        if missing and tools.cli:
            run(tools.cli_cmd("sdk", "install", *missing))  # without the Android CLI, Gradle downloads them itself
        env = {**os.environ, "ANDROID_HOME": str(tools.sdk), "JAVA_HOME": str(jdk)}
        run([ANDROID_DIR / ("gradlew.bat" if WINDOWS else "gradlew"), "assembleDebug"], cwd=ANDROID_DIR, env=env)
        return
    note("Build trong Docker, cùng image với job android của CI" + ("" if mode == "docker" else " (máy chưa có JDK 17)"))
    docker_ready()
    cmd = ["docker", "run", "--rm", "-v", f"{ANDROID_DIR}:/workspace", "-v", "nambede-gradle:/root/.gradle", "-w", "/workspace"]
    flags = []
    if platform.machine().lower() in ("arm64", "aarch64"):  # the image is amd64 only: emulate it, Kotlin in one process
        cmd += ["--platform", "linux/amd64"]
        flags = ["-Dorg.gradle.vfs.watch=false", "-Pkotlin.compiler.execution.strategy=in-process"]
    run(cmd + [ANDROID_IMAGE, "./gradlew", "--no-daemon", *flags, "assembleDebug"])


def list_avds(tools: Android) -> list[str]:
    out = capture(tools.cli_cmd("emulator", "list") if tools.cli else [tools.emulator, "-list-avds"], timeout=60) or ""
    return [line.strip() for line in out.splitlines() if re.fullmatch(r"[\w.-]+", line.strip())]


def running_emulator(tools: Android) -> str | None:
    for line in (capture([tools.adb, "devices"]) or "").splitlines()[1:]:
        serial, _, state = line.partition("\t")
        if serial.startswith("emulator-") and state.strip() == "device":
            return serial
    return None


def emulator_gpu(wanted: str) -> str | None:
    """The -gpu mode to start the emulator with, None to leave it to the emulator. On Linux its `auto` mode turns down
    many GPUs that work (an NVIDIA card under GNOME Wayland, for one) and falls back to SwiftShader, which draws the
    screen on the CPU: the window then lags so much that GNOME reports "Emulator is not responding". So on Linux a
    machine with a GPU render node gets `host`."""
    if wanted != "auto":
        return wanted
    if sys.platform.startswith("linux") and any(Path("/dev/dri").glob("renderD*")):
        return "host"
    return None


def start_emulator(tools: Android, wanted: str | None, gpu: str = "auto") -> str:
    serial = running_emulator(tools)
    if serial:
        note(f"Dùng máy ảo đang chạy: {serial}")
        renderer = capture([tools.adb, "-s", serial, "shell", "dumpsys", "SurfaceFlinger"]) or ""
        if "SwiftShader" in renderer and emulator_gpu(gpu) not in (None, "swiftshader_indirect"):
            note("Máy ảo này đang vẽ bằng CPU (SwiftShader) nên dễ đứng hình. Tắt nó đi "
                 f"({tools.adb} -s {serial} emu kill) rồi chạy lại để mở bằng GPU của máy.")
        return serial
    avds = list_avds(tools) or fail(f"Chưa có máy ảo nào: tạo bằng {install_hint()} hoặc trong Android Studio (Device Manager).")
    avd = wanted or avds[0]
    if avd not in avds:
        fail(f"Không có máy ảo tên {avd}. Các máy ảo đang có: {', '.join(avds)}")
    mode = emulator_gpu(gpu)
    if tools.cli and mode is None:  # `android emulator start` cannot pass -gpu
        if run(tools.cli_cmd("emulator", "start", avd), check=False) != 0:  # returns once the emulator has booted
            fail("Không mở được máy ảo. " + EMULATOR_HELP)
    else:
        log = Path(tempfile.gettempdir()) / "nambede-emulator.log"
        note(f"Mở máy ảo {avd}" + (f" với -gpu {mode}" if mode else "") + f", log ở {log}")
        if WINDOWS:
            detach = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            detach = {"start_new_session": True}
        with open(log, "ab") as out:  # keeps running after this script ends
            subprocess.Popen([str(tools.emulator), "-avd", avd, *(["-gpu", mode] if mode else [])],
                             stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, **detach)
    deadline = time.time() + 600
    while time.time() < deadline:
        serial = running_emulator(tools)
        if serial and (capture([tools.adb, "-s", serial, "shell", "getprop", "sys.boot_completed"]) or "").strip() == "1":
            note(f"Máy ảo {avd} đã sẵn sàng: {serial}")
            return serial
        time.sleep(3)
    fail("Máy ảo chưa khởi động xong sau 10 phút. " + EMULATOR_HELP)


def open_app(tools: Android, serial: str) -> int:
    if tools.cli:
        return run(tools.cli_cmd("run", f"--apks={APK}", f"--activity={ACTIVITY}", f"--device={serial}"), check=False)
    code = run([tools.adb, "-s", serial, "install", "-r", APK], check=False)
    if code == 0:
        code = run([tools.adb, "-s", serial, "shell", "am", "start", "-n", f"{PACKAGE}/.MainActivity"], check=False)
    return code


def android(args: argparse.Namespace, required: bool) -> str | None:
    """Builds the app, starts an emulator, installs and opens the app; returns the emulator's serial."""
    step("Ứng dụng Android")
    tools = android_tools()
    if tools is None:
        message = (f"Không tìm thấy Android SDK. Cài tự động: {install_hint()}, hoặc cài Android Studio, "
                   f"hoặc đặt ANDROID_HOME trỏ tới SDK; rồi chạy: {command_hint('android')}")
        if required:
            fail(message)
        note(message + " Phần Android được bỏ qua.")
        return None
    build_apk(tools, args.build)
    serial = start_emulator(tools, args.avd, args.gpu)
    if open_app(tools, serial) != 0:
        note("Không cài đè được (thường do bản cũ ký bằng khóa khác): gỡ bản cũ rồi cài lại")
        run([tools.adb, "-s", serial, "uninstall", PACKAGE], check=False)
        if open_app(tools, serial) != 0:
            fail("Không cài được app lên máy ảo.")
    note(f"App đã mở trên {serial}, gọi gateway ở http://10.0.2.2:8000/api/ (là localhost:8000 của máy này).")
    return serial


# ---------------------------------------------------------------- Android: check the app on the emulator

class Screen:
    """Reads the emulator screen (`android layout`, or `uiautomator dump` without the Android CLI) and taps on it."""

    def __init__(self, tools: Android, serial: str) -> None:
        self.tools = tools
        self.serial = serial
        size = re.findall(r"\d+", self.adb("shell", "wm", "size"))
        self.height = int(size[1]) if len(size) > 1 else 2400
        if not tools.cli:  # a layout server left by the Android CLI would hold UiAutomation, which uiautomator needs
            self.adb("shell", "am", "force-stop", "com.android.cli.interact.instrumentation")

    def adb(self, *args: str) -> str:
        return capture([self.tools.adb, "-s", self.serial, *args], timeout=60) or ""

    def elements(self) -> list[dict]:
        found = []
        if self.tools.cli:
            raw = capture(self.tools.cli_cmd("layout", "--flat", f"--device={self.serial}"), timeout=90) or ""
            try:
                items = json.loads(raw[raw.find("["):]) if "[" in raw else []
            except ValueError:
                items = []
            while items:  # older CLIs give the elements themselves, newer ones group them by window under "content"
                item = items.pop(0)
                if not isinstance(item, dict):
                    continue
                items += item.get("content") or []
                items += item.get("children") or []
                if "center" in item:
                    x, y = (int(n) for n in re.findall(r"\d+", item["center"])[:2])
                    found.append({"text": item.get("text") or "", "desc": item.get("content-desc") or "", "x": x, "y": y})
            return found
        self.adb("shell", "uiautomator", "dump", "/sdcard/nambede-ui.xml")
        try:
            nodes = ET.fromstring(self.adb("exec-out", "cat", "/sdcard/nambede-ui.xml")).iter("node")
        except ET.ParseError:
            return []
        for node in nodes:
            x1, y1, x2, y2 = (int(n) for n in re.findall(r"\d+", node.get("bounds", "[0,0][0,0]")))
            found.append({"text": node.get("text", ""), "desc": node.get("content-desc", ""), "x": (x1 + x2) // 2, "y": (y1 + y2) // 2})
        return found

    def wait_for(self, label: str, where: Callable[[dict], bool] = lambda element: True, last: bool = False,
                 timeout: float = 30) -> dict:
        """The element whose text or description is label, or starts with it when label ends with "…"
        (the lowest one on screen when last is set)."""
        prefix = label[:-1] if label.endswith("…") else None
        deadline = time.time() + timeout
        while True:
            matches = [e for e in self.elements()
                       if (e["text"].startswith(prefix) if prefix else label in (e["text"], e["desc"])) and where(e)]
            if matches:
                return max(matches, key=lambda e: e["y"]) if last else matches[0]
            if time.time() > deadline:
                raise LookupError(label)
            time.sleep(1)

    def tap(self, element: dict) -> None:
        self.adb("shell", "input", "tap", str(element["x"]), str(element["y"]))
        time.sleep(1)

    def type_text(self, value: str) -> None:
        self.adb("shell", "input", "text", shlex.quote(value))  # quoted for the emulator's shell
        time.sleep(0.5)

    def hide_keyboard(self) -> None:
        if "mInputShown=true" in self.adb("shell", "dumpsys", "input_method"):  # Back would leave the app otherwise
            self.adb("shell", "input", "keyevent", "4")
            time.sleep(1)

    def save(self, name: str) -> Path:
        SHOTS.mkdir(parents=True, exist_ok=True)
        path = SHOTS / f"{name}.png"
        if self.tools.cli:
            capture(self.tools.cli_cmd("screen", "capture", f"--output={path}", f"--device={self.serial}"), timeout=60)
        else:
            path.write_bytes(subprocess.run([str(self.tools.adb), "-s", self.serial, "exec-out", "screencap", "-p"],
                                            capture_output=True).stdout)
        return path


def smoke(args: argparse.Namespace) -> None:
    step("Kiểm tra app trên máy ảo")
    tools = android_tools() or fail("Không tìm thấy Android SDK.")
    serial = running_emulator(tools) or fail(f"Chưa có máy ảo nào đang chạy. Chạy trước: {command_hint('android')}")
    if not gateway_up(timeout=10):
        fail(f"Gateway ở {API} chưa trả lời. Chạy hệ thống trước: {command_hint('backend')}")
    screen = Screen(tools, serial)
    done = []

    def top_bar(element: dict) -> bool:
        return element["y"] < screen.height / 6

    def check(name: str, shot: str, action: Callable[[], object]) -> None:
        try:
            action()
        except LookupError as missing:
            fail(f"{name}: không thấy \"{missing}\" trên màn hình. Ảnh lúc lỗi: {screen.save(shot + '-loi')}")
        screen.save(shot)
        done.append(name)
        note(f"✓ {name}")

    def log_in() -> None:
        screen.tap(screen.wait_for("Email"))
        screen.type_text(args.email)
        screen.tap(screen.wait_for("Mật khẩu"))
        screen.type_text(args.password)
        screen.hide_keyboard()  # so the button is on screen
        screen.tap(screen.wait_for("Đăng nhập", last=True))
        screen.wait_for("Chào…", timeout=45)

    def open_tab(label: str) -> None:
        screen.tap(screen.wait_for(label, last=True))  # the tab at the bottom
        screen.wait_for(label, where=top_bar)  # its title at the top

    def open_account() -> None:
        screen.tap(screen.wait_for("Tài khoản của tôi"))
        screen.wait_for("Đổi mật khẩu")

    screen.adb("shell", "am", "force-stop", PACKAGE)
    screen.adb("shell", "pm", "clear", PACKAGE)  # start logged out
    screen.adb("shell", "am", "start", "-n", f"{PACKAGE}/.MainActivity")
    check("Màn đăng nhập", "01-dang-nhap", lambda: screen.wait_for("Email"))
    check(f"Đăng nhập bằng {args.email}, Tổng quan gộp dữ liệu 4 service", "02-tong-quan", log_in)
    for number, (label, name) in enumerate(TABS, start=3):
        check(f"Tab {label}", f"0{number}-{name}", lambda label=label: open_tab(label))
    check("Màn Tài khoản", "07-tai-khoan", open_account)
    screen.adb("shell", "input", "keyevent", "4")
    check("Quay về Tổng quan", "08-tong-quan", lambda: open_tab("Tổng quan"))
    note(f"Đạt cả {len(done)} bước. Ảnh chụp ở {SHOTS}")


# ---------------------------------------------------------------- status: is this machine ready to deploy?

FIXED_PORTS = [8000, 8081, 8082, 8083, 8084, 8085, 5672, 15672]  # gateway, the 5 services, RabbitMQ; WEB_PORT and POSTGRES_PORT come from .env
SERVICES = ["postgres", "rabbitmq", "auth-service", "class-service", "exercise-service", "learning-service",
            "notification-service", "gateway", "web"]


class Check(NamedTuple):
    ok: bool | None  # True ✓, None ! (a warning, the deploy copes), False ✗ (the deploy cannot run)
    text: str
    hint: str = ""


def install_hint() -> str:
    return r"scripts\install.cmd" if WINDOWS else command_hint("install")


def command_hint(action: str = "") -> str:
    """How to run an action on this machine: make <action> on macOS and Linux when make is there, else this script."""
    if not WINDOWS and shutil.which("make"):
        return f"make {action or 'deploy'}"
    return f"{SELF} {action}".strip()


def compose_containers() -> dict[str, dict]:
    """The containers of this compose project by service, running or not."""
    text = (capture(["docker", "compose", "ps", "-a", "--format", "json"], timeout=60) or "").strip()
    try:
        items = json.loads(text) if text.startswith("[") else [json.loads(line) for line in text.splitlines() if line.strip()]
    except ValueError:
        return {}
    return {item.get("Service", ""): item for item in items}


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def readiness(backend: bool, android: bool) -> list[Check]:
    """What a deploy needs, checked without changing anything."""
    checks = [Check(True, f"Python {platform.python_version()}")]
    docker = docker_binary()
    docker_running = False
    if backend or android:
        if docker is None:
            checks.append(Check(False, "Chưa có Docker", f"cài bằng {install_hint()}"))
        else:
            version = capture([docker, "info", "--format", "{{.ServerVersion}}"], timeout=60)
            docker_running = version is not None
            if not docker_running:
                checks.append(Check(False, "Docker chưa chạy", "mở Docker Desktop; Linux: sudo systemctl start docker, "
                                    "báo permission denied thì đăng nhập lại để nhận nhóm docker"))
            else:
                checks.append(Check(True, f"Docker {version.strip()} đang chạy"))
    if backend and docker_running:
        compose = capture([docker, "compose", "version", "--short"])
        checks.append(Check(True, f"Docker Compose {compose.strip()}") if compose
                      else Check(False, "Chưa có Docker Compose v2", f"cài bằng {install_hint()}"))
        memory = int((capture([docker, "info", "--format", "{{.MemTotal}}"]) or "0").strip() or 0) / 1024 ** 3
        if 0 < memory < 3.5:
            checks.append(Check(None, f"Docker chỉ có {memory:.1f} GB RAM", "nên từ 4 GB (Docker Desktop: Settings > Resources)"))
        env = read_env()
        if not (ROOT / ".env").exists():
            checks.append(Check(None, "Chưa có .env", "deploy sẽ tự tạo từ .env.example"))
        else:
            checks.append(Check(True, "Đã có .env"))
        ours = {int(publisher["PublishedPort"]) for container in compose_containers().values() if container.get("State") == "running"
                for publisher in container.get("Publishers") or [] if publisher.get("PublishedPort")}
        ports = [int(env.get("WEB_PORT", "80")), int(env.get("POSTGRES_PORT", "5432")), *FIXED_PORTS]
        taken = [port for port in ports if port not in ours and port_in_use(port)]
        if taken:
            checks.append(Check(False, f"Cổng {', '.join(map(str, taken))} đang bị chương trình khác dùng",
                                "tắt chương trình đó; riêng cổng web và PostgreSQL đổi được bằng WEB_PORT, POSTGRES_PORT trong .env"))
        else:
            checks.append(Check(True, "Các cổng " + ", ".join(map(str, ports)) + (": còn trống hoặc NamBeDe đang dùng" if ours else ": còn trống")))
    if android:
        checks += android_readiness(docker_running)
    return checks


def android_readiness(docker_running: bool) -> list[Check]:
    cli = find_android_cli()
    sdk = find_sdk(cli)
    if sdk is None:
        return [Check(False, "Chưa có Android SDK", f"cài bằng {install_hint()}, hoặc bỏ phần Android: --no-android")]
    tools = Android(sdk, cli)
    checks = [Check(True, f"Android SDK: {sdk}"),
              Check(True, f"Android CLI: {cli}") if cli else Check(True, "Không có Android CLI, dùng emulator và adb của SDK")]
    serial = running_emulator(tools)
    avds = list_avds(tools) if tools.emulator.exists() else []
    if serial:
        checks.append(Check(True, f"Máy ảo đang chạy: {serial}"))
    elif not tools.emulator.exists():
        checks.append(Check(False, "Android SDK chưa có gói emulator", f"cài bằng {install_hint()}"))
    elif not avds:
        checks.append(Check(False, "Chưa có máy ảo nào", f"tạo bằng {install_hint()}"))
    else:
        checks.append(Check(True, f"Máy ảo: {', '.join(avds)}"))
        if capture([tools.emulator, "-accel-check"], timeout=60) is None:
            checks.append(Check(False, "Máy ảo chưa có tăng tốc phần cứng nên không mở được", EMULATOR_HELP))
    jdk = find_jdk()
    if jdk:
        checks.append(Check(True, f"JDK để build app: {jdk}"))
    elif docker_running:
        checks.append(Check(None, "Không có JDK 17 đến 21", f"app sẽ build trong Docker, chậm hơn; cài JDK bằng {install_hint()}"))
    else:
        checks.append(Check(False, "Không có JDK 17 đến 21, cũng không có Docker để build app", f"cài bằng {install_hint()}"))
    missing = [package for package in SDK_PACKAGES if not (sdk / package).is_dir()]
    if jdk and missing:
        checks.append(Check(None, f"SDK còn thiếu {', '.join(missing)}", "lần build đầu sẽ tự tải"))
    return checks


def show_checks(checks: list[Check], deploying: bool = False) -> bool:
    """Prints the checklist; True when nothing blocks the deploy."""
    for check in checks:
        mark = {True: "✓", None: "!", False: "✗"}[check.ok]
        note(f"{mark} {check.text}" + (f": {check.hint}" if check.hint else ""))
    blocking = [check for check in checks if check.ok is False]
    print(flush=True)
    if blocking:
        note(f"=> CHƯA đủ để deploy: {len(blocking)} mục ✗, xử lý theo gợi ý ở từng dòng rồi chạy lại.")
    else:
        note("=> Đủ, bắt đầu deploy." if deploying else f"=> Đủ để deploy: {command_hint()}")
    return not blocking


def preflight(backend: bool, android: bool) -> None:
    """Stops before changing anything when the machine is not ready."""
    step("Kiểm tra môi trường trước khi deploy")
    if not show_checks(readiness(backend, android), deploying=True):
        fail("Chưa đủ để deploy nên chưa làm gì cả. Xử lý các mục ✗ ở trên rồi chạy lại"
             + (", hoặc bỏ phần Android: --no-android." if android else "."))


def data_summary() -> str:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import demo_data  # the demo data script's small gateway client

    api = demo_data.Gateway(API)
    email, password = demo_data.read_env_admin()
    token = demo_data.login(api, email, password)
    if token is None:
        return f"Không đăng nhập được admin {email} để đếm dữ liệu."

    def count(path: str) -> int:
        return len(api.call("GET", path, token)[1] or [])

    users = api.call("GET", "/users", token)[1] or []
    roles = {role: sum(user["role"] == role for user in users) for role in ("ADMIN", "TEACHER", "STUDENT")}
    text = (f"{len(users)} tài khoản ({roles['ADMIN']} quản trị, {roles['TEACHER']} giảng viên, {roles['STUDENT']} sinh viên), "
            f"{count('/classes')} lớp, {count('/questions')} câu hỏi, {count('/exercises')} bài tập")
    entries = (api.call("GET", "/ranking/weekly?limit=3", token)[1] or {}).get("entries", [])
    if entries:
        text += ". Xếp hạng tuần: " + ", ".join(f"#{e['rank']} {e['fullName']} {e['points']} điểm" for e in entries)
    elif not roles["STUDENT"]:
        text += ". Chưa có dữ liệu demo: make seed"
    return text


def running_state() -> None:
    step("Hệ thống đang chạy")
    docker = docker_binary()
    if docker is None or capture([docker, "info", "--format", "{{.ServerVersion}}"], timeout=60) is None:
        note("Docker chưa chạy nên chưa có gì.")
    else:
        containers = compose_containers()
        for service in SERVICES:
            container = containers.get(service)
            if container is None:
                note(f"✗ {service:<17} chưa tạo")
                continue
            ok = container.get("State") == "running" and container.get("Health") in ("healthy", "", None)
            ports = sorted({int(p["PublishedPort"]) for p in container.get("Publishers") or [] if p.get("PublishedPort")})
            note(f"{'✓' if ok else '✗'} {service:<17} {container.get('Status', container.get('State'))}"
                 + (f", cổng {', '.join(map(str, ports))}" if ports else ""))
        if gateway_up(timeout=0):
            note(f"✓ Gateway trả lời ở {API}; web: {web_url(read_env())}")
            note("Dữ liệu: " + data_summary())
        else:
            note(f"✗ Gateway chưa trả lời ở {API}: {command_hint()}")
    step("Android")
    cli = find_android_cli()
    sdk = find_sdk(cli)
    serial = running_emulator(Android(sdk, cli)) if sdk else None
    if serial is None:
        note("Chưa có Android SDK" if sdk is None else f"Chưa có máy ảo nào đang chạy: mở máy ảo và app bằng {command_hint('android')}")
        return
    adb = Android(sdk, cli).adb
    avd = (capture([adb, "-s", serial, "emu", "avd", "name"]) or "").splitlines()
    note(f"✓ Máy ảo {avd[0].strip() if avd else ''} đang chạy: {serial}")
    if f"package:{PACKAGE}" not in (capture([adb, "-s", serial, "shell", "pm", "list", "packages", PACKAGE]) or ""):
        note("✗ App NamBeDe chưa cài trên máy ảo")
        return
    package = capture([adb, "-s", serial, "shell", "dumpsys", "package", PACKAGE]) or ""
    version = re.search(r"versionName=(\S+)", package)
    updated = re.search(r"lastUpdateTime=([\d-]+ [\d:]+)", package)
    resumed = [line for line in (capture([adb, "-s", serial, "shell", "dumpsys", "activity", "activities"]) or "").splitlines()
               if "ResumedActivity" in line]
    on_screen = any(PACKAGE in line for line in resumed)
    note(f"✓ App {version.group(1) if version else ''} đã cài" + (f", cập nhật lúc {updated.group(1)}" if updated else "")
         + (", đang mở trên màn hình" if on_screen else ", chưa mở"))


def status(args: argparse.Namespace) -> None:
    step("Môi trường: đủ để deploy chưa?")
    ready = show_checks(readiness(backend=True, android=not args.no_android))
    running_state()
    if not ready:
        sys.exit(1)


# ---------------------------------------------------------------- install: the tools this machine is missing

HOMEBREW_INSTALL = '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
GET_DOCKER = "https://get.docker.com"  # Docker's official script: Docker Engine with the compose plugin
ANDROID_CLI_LINUX = "https://dl.google.com/android/cli/latest/linux_x86_64/install.sh"  # Google's, into ~/.local/bin
ANDROID_CLI_SYSTEMS = {("macos", "arm64"), ("macos", "x86_64"), ("linux", "x86_64"), ("windows", "x86_64")}
LINUX_INSTALL = {
    "apt-get": ["apt-get", "install", "-y"],
    "dnf": ["dnf", "install", "-y"],
    "pacman": ["pacman", "-S", "--noconfirm", "--needed"],
    "zypper": ["zypper", "--non-interactive", "install"],
}
LINUX_JDK = {  # JDK 17, or 21 where the distribution no longer has 17 (Debian 13, newer Fedora)
    "apt-get": ["openjdk-17-jdk-headless", "openjdk-21-jdk-headless"],
    "dnf": ["java-17-openjdk-devel", "java-21-openjdk-devel"],
    "pacman": ["jdk17-openjdk", "jdk21-openjdk"],
    "zypper": ["java-17-openjdk-devel", "java-21-openjdk-devel"],
}
LINUX_DOCKER = {"apt-get": ["docker.io", "docker-compose-v2"], "dnf": ["moby-engine", "docker-compose"],
                "pacman": ["docker", "docker-compose"], "zypper": ["docker", "docker-compose"]}


def docker_binary() -> str | None:
    """The docker command, also right after Docker Desktop is installed, before PATH is refreshed."""
    candidates = [shutil.which("docker"), "/usr/local/bin/docker", "/opt/homebrew/bin/docker",
                  "/Applications/Docker.app/Contents/Resources/bin/docker"]
    if WINDOWS:
        candidates.append(str(Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Docker" / "Docker" / "resources"
                              / "bin" / "docker.exe"))
    return next((candidate for candidate in candidates if candidate and Path(candidate).is_file()), None)


class Installer:
    """Installs what this machine is missing with its own package manager: Homebrew, winget, apt-get, dnf, pacman or zypper."""

    def __init__(self, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.todo: list[str] = []  # what is left for the user to do by hand
        self.installed = False
        self.system = "windows" if WINDOWS else "macos" if sys.platform == "darwin" else "linux"
        machine = platform.machine().lower()
        self.arch = {"amd64": "x86_64", "aarch64": "arm64"}.get(machine, machine)
        self.sudo = ["sudo"] if self.system == "linux" and os.geteuid() != 0 else []
        self.kind, self.manager = self.find_manager()
        self.apt_updated = False

    def find_manager(self) -> tuple[str | None, str | None]:
        if self.system == "macos":
            brew = shutil.which("brew") or next((p for p in ("/opt/homebrew/bin/brew", "/usr/local/bin/brew") if Path(p).exists()), None)
            return ("brew", brew) if brew else (None, None)
        if self.system == "windows":
            winget = shutil.which("winget")
            return ("winget", winget) if winget else (None, None)
        name = next((name for name in LINUX_INSTALL if shutil.which(name)), None)
        return name, name

    def run(self, cmd: list, sudo: bool = False) -> bool:
        cmd = (self.sudo if sudo else []) + [str(part) for part in cmd]
        if self.dry_run:
            note("(chạy thử, không cài) $ " + " ".join(shlex.quote(part) for part in cmd))
            return True
        return run(cmd, check=False) == 0

    def package(self, name: str, brew: str = "", cask: str = "", winget: str = "", linux: list | None = None) -> bool:
        """Installs one package with the machine's package manager."""
        if self.manager is None:
            self.bootstrap()
        note(f"Cài {name}")
        if self.kind == "brew":
            ok = self.run([self.manager, "install", "--cask", cask] if cask else [self.manager, "install", brew])
        elif self.kind == "winget":
            ok = self.run([self.manager, "install", "-e", "--id", winget, "--accept-source-agreements",
                           "--accept-package-agreements"])
        else:
            if self.kind == "apt-get" and not self.apt_updated:
                self.run(["apt-get", "update"], sudo=True)
                self.apt_updated = True
            ok = self.run(LINUX_INSTALL[self.kind] + (linux or []), sudo=True)
        self.installed = self.installed or ok
        return ok

    def bootstrap(self) -> None:
        """Homebrew on a Mac that has none; Windows and Linux come with their package manager."""
        if self.system == "macos":
            note("Chưa có Homebrew: cài bằng script chính thức của Homebrew (sẽ hỏi mật khẩu của máy)")
            self.run(["/bin/bash", "-c", HOMEBREW_INSTALL])
            self.kind, self.manager = self.find_manager()
            if self.manager is None and self.dry_run:
                self.kind, self.manager = "brew", "brew"
        if self.manager is None:
            fail({"macos": "Cài Homebrew không xong, xem https://brew.sh rồi chạy lại.",
                  "windows": "Máy chưa có winget: cài App Installer từ Microsoft Store rồi chạy lại.",
                  "linux": "Không nhận ra trình cài gói (apt-get, dnf, pacman, zypper) của bản Linux này."}[self.system])

    def download(self, url: str, name: str) -> Path:
        path = Path(tempfile.gettempdir()) / name
        if not self.dry_run:
            with urllib.request.urlopen(url, timeout=120) as response, open(path, "wb") as out:
                shutil.copyfileobj(response, out)
        return path

    def join_group(self, group: str, reason: str) -> bool:
        """Adds the user to a Linux group (docker, kvm); it takes effect at the next login."""
        import grp  # Unix only

        try:
            gid = grp.getgrnam(group).gr_gid
        except KeyError:
            return False
        if gid in os.getgroups():
            return False
        if self.run(["usermod", "-aG", group, getpass.getuser()], sudo=True):
            self.todo.append(f"Đăng xuất rồi đăng nhập lại để {reason} (vừa thêm bạn vào nhóm {group})")
            return True
        return False

    def docker_up(self, docker: str) -> bool:
        return capture(self.sudo + [docker, "info", "--format", "{{.ServerVersion}}"], timeout=60) is not None

    def docker(self) -> None:
        step("Docker")
        docker = docker_binary()
        if docker:
            note(f"Đã có: {docker}")
        elif self.system == "macos":
            self.package("Docker Desktop", cask="docker-desktop")
        elif self.system == "windows":
            self.package("Docker Desktop", winget="Docker.DockerDesktop")
        elif self.kind in ("apt-get", "dnf"):
            note("Cài Docker Engine bằng script chính thức của Docker")
            if not self.run(["sh", self.download(GET_DOCKER, "get-docker.sh")], sudo=True):
                self.package("Docker Engine", linux=LINUX_DOCKER[self.kind])
        else:
            self.package("Docker Engine", linux=LINUX_DOCKER.get(self.kind, []))
        docker = docker_binary()
        if self.dry_run:
            return
        if docker is None:
            self.todo.append("Cài Docker không xong: cài tay theo https://docs.docker.com/get-docker/")
            return
        if self.system == "linux" and self.sudo:
            self.join_group("docker", "dùng lệnh docker không cần sudo")
        if not self.docker_up(docker) and not self.start_docker(docker):
            self.todo.append("Khởi động Docker: sudo systemctl start docker" if self.system == "linux"
                             else "Mở Docker Desktop (lần đầu bấm đồng ý điều khoản), đợi nó báo đang chạy")
        if self.system == "linux" and capture(self.sudo + [docker, "compose", "version"]) is None:
            self.package("Docker Compose", linux=[{"apt-get": "docker-compose-v2"}.get(self.kind, "docker-compose")])

    def start_docker(self, docker: str) -> bool:
        if self.system == "macos":
            run(["open", "-a", "Docker"], check=False)
        elif self.system == "windows":
            desktop = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Docker" / "Docker" / "Docker Desktop.exe"
            if desktop.exists():
                subprocess.Popen([str(desktop)], creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        elif not self.run(["systemctl", "enable", "--now", "docker"], sudo=True):
            return False
        note("Đợi Docker chạy (lần đầu Docker Desktop hỏi đồng ý điều khoản: hãy bấm đồng ý)")
        deadline = time.time() + 300
        while time.time() < deadline:
            if self.docker_up(docker):
                return True
            time.sleep(5)
        return False

    def jdk(self) -> None:
        step("JDK 17, để build app Android ngay trên máy")
        jdk = find_jdk()
        if jdk:
            note(f"Đã có: {jdk}")
            return
        if self.system == "linux":
            any(self.package(f"JDK ({name})", linux=[name]) for name in LINUX_JDK.get(self.kind or "", []))
        else:
            self.package("JDK 17", brew="openjdk@17", winget="EclipseAdoptium.Temurin.17.JDK")
        if not self.dry_run and find_jdk() is None:
            self.todo.append("Chưa thấy JDK 17 sau khi cài: mở cửa sổ dòng lệnh mới; nếu vẫn thiếu, app sẽ được build trong Docker")

    def android(self) -> None:
        step("Android: Android CLI, SDK, máy ảo")
        if (self.system, self.arch) not in ANDROID_CLI_SYSTEMS:
            self.todo.append(f"Google chưa có Android CLI cho {self.system} {self.arch}: cần app Android thì cài Android Studio")
            return
        cli = find_android_cli()
        if cli:
            note(f"Đã có Android CLI: {cli}")
        elif self.system == "macos":
            self.package("Android CLI", cask="android-cli")
        elif self.system == "windows":
            self.package("Android CLI", winget="Google.AndroidCLI")
        else:
            if shutil.which("curl") is None:
                self.package("curl", linux=["curl"])
            note("Cài Android CLI bằng script chính thức của Google (vào ~/.local/bin)")
            self.installed = self.run(["bash", self.download(ANDROID_CLI_LINUX, "android-cli-install.sh")]) or self.installed
        cli = cli or find_android_cli()
        if self.dry_run:
            note(f"(chạy thử) sau đó cài platform-tools, emulator, {', '.join(SDK_PACKAGES)} và tạo máy ảo {NEW_AVD_PROFILE} nếu chưa có")
            return
        if cli is None:
            self.todo.append("Cài Android CLI không xong: xem https://developer.android.com/tools/agents/android-cli")
            return
        sdk = find_sdk(cli) or Path((capture([cli, "info", "sdk"], timeout=60) or "").strip() or Path.home() / "Android" / "Sdk")
        tools = Android(sdk, cli)
        missing = [package for package in ("platform-tools", "emulator", *SDK_PACKAGES) if not (sdk / package).is_dir()]
        if missing:
            note(f"Cài vào Android SDK ở {sdk}: {', '.join(missing)}")
            run(tools.cli_cmd("sdk", "install", *missing), check=False)
        else:
            note(f"Android SDK đã đủ gói: {sdk}")
        avds = list_avds(tools)
        if not avds:
            note(f"Tạo máy ảo {NEW_AVD_PROFILE} (tải system image khoảng 1-2 GB, khá lâu)")
            run(tools.cli_cmd("emulator", "create", NEW_AVD_PROFILE), check=False)
            avds = list_avds(tools)
        note("Máy ảo: " + (", ".join(avds) if avds else "chưa có"))
        if not avds:
            self.todo.append(f"Chưa tạo được máy ảo: thử lại bằng {install_hint()}, hoặc tạo trong Android Studio")
        regrouped = self.system == "linux" and self.sudo and Path("/dev/kvm").exists() and self.join_group("kvm", "máy ảo Android dùng được KVM")
        if not regrouped and tools.emulator.exists() and capture([tools.emulator, "-accel-check"], timeout=60) is None:
            self.todo.append("Máy ảo Android chưa có tăng tốc phần cứng nên sẽ không mở được. " + EMULATOR_HELP)

    def make(self) -> None:
        if self.system == "windows" or shutil.which("make"):
            return
        step("make")
        if self.system == "macos":
            self.todo.append("Cài Command Line Tools để có lệnh make: xcode-select --install")
        else:
            self.package("make", linux=["make"])

    def report(self) -> None:
        step("Kết quả" + (" (chạy thử, chưa cài gì)" if self.dry_run else ""))
        docker = docker_binary()
        cli = find_android_cli()
        sdk = find_sdk(cli)
        avds = list_avds(Android(sdk, cli)) if sdk else []
        rows = [
            ("Docker", bool(docker) and self.docker_up(docker)),
            ("Docker Compose", bool(docker) and capture(self.sudo + [docker, "compose", "version"]) is not None),
            (f"Python {platform.python_version()}", True),
            ("JDK 17", find_jdk() is not None),
            ("Android CLI", cli is not None),
            ("Android SDK" + (f" ({sdk})" if sdk else ""), sdk is not None),
            ("Máy ảo" + (f" ({', '.join(avds)})" if avds else ""), bool(avds)),
        ]
        if self.system != "windows":
            rows.append(("make", shutil.which("make") is not None))
        for name, ok in rows:
            note(("✓ " if ok else "✗ ") + name)
        if self.system == "windows" and self.installed:
            self.todo.append("Mở cửa sổ dòng lệnh mới để Windows nhận các chương trình vừa cài")
        if self.todo:
            print("\n    Việc còn lại cần làm tay:", flush=True)
            for item in self.todo:
                note(f"- {item}")
        print(flush=True)
        note(f"Tiếp theo: {'make deploy' if shutil.which('make') else SELF}")


def install(args: argparse.Namespace) -> None:
    installer = Installer(args.dry_run)
    step(f"Cài môi trường cho máy này: {installer.system} {installer.arch}" + (" (chạy thử, không cài gì)" if args.dry_run else ""))
    note(f"Trình cài gói: {installer.manager or 'chưa có'}; Python {platform.python_version()}")
    installer.docker()
    if not args.no_android:
        installer.jdk()
        installer.android()
    installer.make()
    installer.report()


def env_file() -> None:
    step("File .env")
    existed = (ROOT / ".env").exists()
    env = ensure_env()
    if existed:
        note("Đã có .env, giữ nguyên.")
    note(f"Web: {web_url(env)}; admin: {env.get('ADMIN_EMAIL', 'admin@nambede.local')} / {env.get('ADMIN_PASSWORD', 'Admin@123')}")
    note("Sửa .env trước lần deploy đầu tiên nếu muốn đổi cổng hay mật khẩu admin.")


# ---------------------------------------------------------------- entry point

def summary(env: dict[str, str], seeded: bool, serial: str | None) -> None:
    step("Xong")
    note(f"Web:      {web_url(env)}  (trình duyệt không mở được thì dùng http://localhost)")
    note("Swagger:  http://localhost:8000/docs")
    note(f"Admin:    {env.get('ADMIN_EMAIL', 'admin@nambede.local')} / {env.get('ADMIN_PASSWORD', 'Admin@123')}")
    if seeded:
        note("Demo:     teacher1@nambede.local / Teacher@123, student1@nambede.local / Student@123 (danh sách đủ ở trên)")
    if serial:
        note(f"Android:  app đang mở trên máy ảo {serial}. Tự kiểm tra app: {command_hint('smoke')}")
    note(f"Dừng:     {command_hint('stop')}   (dữ liệu vẫn giữ)")


def main() -> None:
    if sys.version_info < (3, 9):
        fail("Cần Python 3.9 trở lên.")
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # Vietnamese text on a console that cannot show it
    parser = argparse.ArgumentParser(description="Dựng NamBeDe bằng một lệnh trên Windows, macOS, Linux.")
    parser.add_argument("action", nargs="?", default="all",
                        choices=["all", "status", "install", "env", "backend", "seed", "android", "smoke", "stop"],
                        help="mặc định all: hệ thống, dữ liệu demo, app Android; install: cài các công cụ máy còn thiếu")
    parser.add_argument("--no-seed", action="store_true", help="không tạo dữ liệu demo")
    parser.add_argument("--no-android", action="store_true", help="bỏ qua phần Android")
    parser.add_argument("--dry-run", action="store_true", help="với install: chỉ in ra sẽ cài gì")
    parser.add_argument("--avd", help="máy ảo muốn mở (mặc định: máy ảo đầu tiên)")
    parser.add_argument("--gpu", choices=["auto", "host", "swiftshader_indirect"], default="auto",
                        help="cách máy ảo vẽ màn hình; auto: Linux có GPU thì host, còn lại để máy ảo tự chọn")
    parser.add_argument("--build", choices=["auto", "local", "docker"], default="auto",
                        help="build APK bằng JDK của máy (local) hay trong Docker; auto: có JDK 17 thì local")
    parser.add_argument("--email", default="student1@nambede.local", help="tài khoản sinh viên cho smoke")
    parser.add_argument("--password", default="Student@123")
    args = parser.parse_args()

    if args.action == "status":
        status(args)
    elif args.action == "install":
        install(args)
    elif args.action == "env":
        env_file()
    elif args.action == "stop":
        step("Dừng các container, giữ dữ liệu")
        docker_ready()
        run(["docker", "compose", "stop"])
    elif args.action == "backend":
        preflight(backend=True, android=False)
        backend()
    elif args.action == "seed":
        seed()
    elif args.action == "android":
        preflight(backend=False, android=True)
        android(args, required=True)
    elif args.action == "smoke":
        smoke(args)
    else:
        preflight(backend=True, android=not args.no_android)
        backend()
        if not args.no_seed:
            seed()
        serial = None if args.no_android else android(args, required=True)
        summary(read_env(), not args.no_seed, serial)


if __name__ == "__main__":
    main()
