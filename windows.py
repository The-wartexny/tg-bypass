from __future__ import annotations

import ctypes
import json
import logging
import os
import psutil
import subprocess
import sys
import threading
import time
import webbrowser
import pystray
import pyperclip
import asyncio as _asyncio
import customtkinter as ctk
from pathlib import Path
from typing import Dict, Optional
from PIL import Image, ImageDraw, ImageFont
from colorama import *

import proxy.tg_ws_proxy as tg_ws_proxy

brand_name = "wartexny bypass"
app_name = brand_name
app_dir = Path(os.environ.get("APPDATA", Path.home())) / app_name
config_file = app_dir / "config.json"
log_file = app_dir / "proxy.log"
first_run_marker = app_dir / ".first_run_done"

default_config = {
    "port": 1080,
    "host": "127.0.0.1",
    "dc_ip": ["2:149.154.167.220", "4:149.154.167.220"],
    "verbose": False,
    "optimization_mode": "low_ping",
    "tcp_nodelay": True,
    "keepalive": True,
    "connect_timeout": 6.0,
}

_proxy_thread: Optional[threading.Thread] = None
_async_stop: Optional[object] = None
_tray_icon: Optional[object] = None
_config: dict = {}
_exiting: bool = False
_tray_panel_active: bool = False

log = logging.getLogger("tg-ws-tray")

font_family = "Segoe UI"
accent = "#00e676"
accent_hover = "#00c853"
bg = "#050608"
panel = "#101318"
panel_2 = "#171b22"
field_bg = "#0b0e12"
field_border = "#2a3039"
text_primary = "#f5f7fa"
text_secondary = "#9aa4b2"
danger = "#ff5252"

profile_presets = {
    "low_ping": {
        "title": "Низкий пинг",
        "connect_timeout": 4.0,
        "ws_timeout": 4.0,
        "fallback_timeout": 4.0,
        "socks_timeout": 6.0,
        "init_timeout": 8.0,
        "buffer_size": 32768,
    },
    "stable": {
        "title": "Стабильность",
        "connect_timeout": 10.0,
        "ws_timeout": 10.0,
        "fallback_timeout": 10.0,
        "socks_timeout": 12.0,
        "init_timeout": 15.0,
        "buffer_size": 65536,
    },
}

def _acquire_lock() -> bool:
    _ensure_dirs()
    lock_files = list(app_dir.glob("*.lock"))
        
    for f in lock_files:
        try:
            pid = int(f.stem)
            if psutil.pid_exists(pid):
                try:
                    psutil.Process(pid).status()
                    return False
                except (psutil.NoSuchProcess, psutil.ZombieProcess):
                    pass
        except Exception:
            pass

        f.unlink(missing_ok=True)

    lock_file = app_dir / f"{os.getpid()}.lock"
    lock_file.touch()
    return True

def _ensure_dirs():
    app_dir.mkdir(parents=True, exist_ok=True)

def load_config() -> dict:
    _ensure_dirs()
    if config_file.exists():
        try:
            with open(config_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in default_config.items():
                data.setdefault(k, v)
            if data.get("optimization_mode") not in profile_presets:
                data["optimization_mode"] = "low_ping"
            return data
        except Exception as exc:
            log.warning(Fore.YELLOW + "Failed to load config: %s", exc)
    return dict(default_config)

def save_config(cfg: dict):
    _ensure_dirs()
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)

def setup_logging(verbose: bool = False):
    _ensure_dirs()
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if verbose else logging.INFO)

    class ColoredFormatter(logging.Formatter):
        colors = {
            logging.INFO: Fore.GREEN,
            logging.WARNING: Fore.YELLOW,
            logging.ERROR: Fore.RED,
            logging.CRITICAL: Fore.RED,
            logging.DEBUG: Fore.YELLOW,
        }
        
        def format(self, record):
            log_color = self.colors.get(record.levelno, Fore.WHITE)
            record.levelname = f"{log_color}{record.levelname}{Fore.RESET}"
            return super().format(record)

    fh = logging.FileHandler(str(log_file), encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-5s  %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"))
    root.addHandler(fh)

    if not getattr(sys, "frozen", False):
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.DEBUG if verbose else logging.INFO)
        ch.setFormatter(ColoredFormatter(
            f"{Fore.CYAN}%(asctime)s  %(levelname)-5s  %(message)s",
            datefmt="%H:%M:%S"))
        root.addHandler(ch)

def _network_profile_from_config(cfg: dict) -> dict:
    mode = cfg.get("optimization_mode", "low_ping")
    if mode not in profile_presets:
        mode = "low_ping"
    preset = dict(profile_presets.get(mode, profile_presets["low_ping"]))
    preset.update({
        "mode": mode,
        "tcp_nodelay": bool(cfg.get("tcp_nodelay", True)),
        "keepalive": bool(cfg.get("keepalive", True)),
    })
    try:
        preset["connect_timeout"] = float(
            cfg.get("connect_timeout", preset["connect_timeout"]))
        preset["ws_timeout"] = preset["connect_timeout"]
        preset["fallback_timeout"] = preset["connect_timeout"]
    except (TypeError, ValueError):
        pass
    return preset

def _apply_network_profile(cfg: dict):
    tg_ws_proxy.set_network_profile(_network_profile_from_config(cfg))

def _theme_window(root):
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")
    root.configure(fg_color=bg)

def _profile_label(mode: str) -> str:
    return profile_presets.get(mode, profile_presets["low_ping"])["title"]

def _make_icon_image(size: int = 64):
    if Image is None:
        raise RuntimeError("Pillow is required for tray icon")
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    margin = 2
    draw.ellipse([margin, margin, size - margin, size - margin],
                 fill=(5, 6, 8, 255),
                 outline=(0, 230, 118, 255), width=max(2, size // 14))
                 
    try:
        font = ImageFont.truetype("arial.ttf", size=int(size * 0.55))
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), "W", font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (size - tw) // 2 - bbox[0]
    ty = (size - th) // 2 - bbox[1]
    draw.text((tx, ty), "W", fill=(0, 230, 118, 255), font=font)

    return img

def _load_icon():
    return _make_icon_image()

def _run_proxy_thread(port: int, dc_opt: Dict[int, str], verbose: bool,
                      host: str = '127.0.0.1'):
    global _async_stop
    loop = _asyncio.new_event_loop()
    _asyncio.set_event_loop(loop)
    stop_ev = _asyncio.Event()
    _async_stop = (loop, stop_ev)

    try:
        loop.run_until_complete(
            tg_ws_proxy._run(port, dc_opt, stop_event=stop_ev, host=host))
    except Exception as exc:
        log.error("Proxy thread crashed: %s", exc)
        if "10048" in str(exc) or "Address already in use" in str(exc):
            _show_error("Не удалось запустить прокси:\nПорт уже используется другим приложением.\n\nЗакройте приложение, использующее этот порт, или измените порт в настройках прокси и перезапустите.")
    finally:
        loop.close()
        _async_stop = None

def start_proxy():
    global _proxy_thread, _config
    if _proxy_thread and _proxy_thread.is_alive():
        log.info("Proxy already running")
        return

    cfg = _config
    port = cfg.get("port", default_config["port"])
    host = cfg.get("host", default_config["host"])
    dc_ip_list = cfg.get("dc_ip", default_config["dc_ip"])
    verbose = cfg.get("verbose", False)

    try:
        dc_opt = tg_ws_proxy.parse_dc_ip_list(dc_ip_list)
    except ValueError as e:
        log.error("Bad config dc_ip: %s", e)
        _show_error(f"Ошибка конфигурации:\n{e}")
        return

    _apply_network_profile(cfg)
    log.info(f"Starting {brand_name} on {Fore.GREEN}%s:%d {Fore.CYAN}...", host, port)
    _proxy_thread = threading.Thread(
        target=_run_proxy_thread,
        args=(port, dc_opt, verbose, host),
        daemon=True, name="proxy")
    _proxy_thread.start()

def stop_proxy():
    global _proxy_thread, _async_stop
    if _async_stop:
        loop, stop_ev = _async_stop
        loop.call_soon_threadsafe(stop_ev.set)
        if _proxy_thread:
            _proxy_thread.join(timeout=2)
    _proxy_thread = None
    log.info("Proxy stopped")

def restart_proxy():
    log.info("Restarting proxy...")
    stop_proxy()
    time.sleep(0.3)
    start_proxy()

def _show_error(text: str, title: str = "wartexny bypass — ошибка"):
    ctypes.windll.user32.MessageBoxW(0, text, title, 0x10)

def _show_info(text: str, title: str = "wartexny bypass"):
    ctypes.windll.user32.MessageBoxW(0, text, title, 0x40)

def _telegram_client_name(path: str) -> str:
    name = Path(path).stem.replace("_", " ").replace("-", " ").strip()
    known = {
        "telegram": "Telegram Desktop",
        "ayugram": "AyuGram Desktop",
        "kotatogram": "Kotatogram Desktop",
        "64gram": "64Gram Desktop",
        "nekogram": "NekoGram Desktop",
    }
    return known.get(name.lower(), name or "Telegram client")

def _add_telegram_candidate(items: list[dict], seen: set[str],
                            path: str, source: str):
    try:
        resolved = str(Path(path).expanduser().resolve())
    except Exception:
        resolved = path
    key = resolved.lower()
    if key in seen or not Path(resolved).exists():
        return
    seen.add(key)
    items.append({
        "name": _telegram_client_name(resolved),
        "path": resolved,
        "source": source,
    })

def _find_telegram_clients() -> list[dict]:
    items: list[dict] = []
    seen: set[str] = set()
    keywords = ("telegram", "ayugram", "kotatogram", "64gram", "nekogram")

    for proc in psutil.process_iter(["name", "exe"]):
        try:
            name = (proc.info.get("name") or "").lower()
            exe = proc.info.get("exe")
            if exe and any(k in name for k in keywords):
                _add_telegram_candidate(items, seen, exe, "запущен")
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    appdata = Path(os.environ.get("APPDATA", ""))
    local_appdata = Path(os.environ.get("LOCALAPPDATA", ""))
    common_paths = [
        appdata / "Telegram Desktop" / "Telegram.exe",
        local_appdata / "Programs" / "Telegram Desktop" / "Telegram.exe",
        local_appdata / "Telegram Desktop" / "Telegram.exe",
        appdata / "AyuGram Desktop" / "AyuGram.exe",
        local_appdata / "Programs" / "AyuGram Desktop" / "AyuGram.exe",
        local_appdata / "AyuGram Desktop" / "AyuGram.exe",
        appdata / "Kotatogram Desktop" / "Kotatogram.exe",
        local_appdata / "Programs" / "Kotatogram Desktop" / "Kotatogram.exe",
        appdata / "64Gram Desktop" / "64Gram.exe",
        local_appdata / "Programs" / "64Gram Desktop" / "64Gram.exe",
    ]
    for path in common_paths:
        _add_telegram_candidate(items, seen, str(path), "установлен")
    return items

def _open_url_with_client(url: str, client: Optional[dict] = None) -> bool:
    try:
        if client:
            subprocess.Popen([client["path"], url], close_fds=True)
            return True
        return bool(webbrowser.open(url))
    except Exception as exc:
        log.warning("Telegram open failed: %s", exc)
        return False

def _select_telegram_client(clients: list[dict], url: str):
    if ctk is None:
        return _open_url_with_client(url)

    root = ctk.CTk()
    root.title("Куда добавить прокси")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    _theme_window(root)

    w, h = 440, min(420, 170 + len(clients) * 54)
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    frame = ctk.CTkScrollableFrame(root, fg_color=bg, corner_radius=0)
    frame.pack(fill="both", expand=True, padx=20, pady=18)

    ctk.CTkLabel(frame, text="Выбери клиент Telegram",
                 font=(font_family, 20, "bold"), text_color=accent,
                 anchor="w").pack(anchor="w", pady=(0, 6))
    ctk.CTkLabel(frame, text="Прокси будет открыт через выбранное приложение.",
                 font=(font_family, 12), text_color=text_secondary,
                 anchor="w").pack(anchor="w", pady=(0, 14))

    def choose(client: Optional[dict]):
        ok = _open_url_with_client(url, client)
        root.destroy()
        if not ok:
            _copy_proxy_url(url)

    for client in clients:
        label = f"{client['name']}  ({client['source']})"
        ctk.CTkButton(frame, text=label, height=40,
                      font=(font_family, 13, "bold"), corner_radius=8,
                      fg_color=panel_2, hover_color=field_border,
                      text_color=text_primary,
                      command=lambda c=client: choose(c)).pack(
                          fill="x", pady=(0, 8))

    ctk.CTkButton(frame, text="Системный клиент по умолчанию", height=40,
                  font=(font_family, 13), corner_radius=8,
                  fg_color=accent, hover_color=accent_hover,
                  text_color="#050608",
                  command=lambda: choose(None)).pack(fill="x", pady=(4, 0))

    root.mainloop()

def _copy_proxy_url(url: str):
    try:
        pyperclip.copy(url)
        _show_info(
            "Не удалось открыть Telegram автоматически.\n\n"
            "Ссылка скопирована в буфер обмена, отправьте её в нужный клиент "
            f"Telegram и нажмите по ней:\n{url}",
            brand_name)
    except Exception as exc:
        log.error("Clipboard copy failed: %s", exc)
        _show_error(f"Не удалось скопировать ссылку:\n{exc}")

def _on_open_in_telegram(icon=None, item=None):
    host = _config.get("host", default_config["host"])
    port = _config.get("port", default_config["port"])
    url = f"tg://socks?server={host}&port={port}"
    log.info("Opening %s", url)
    clients = _find_telegram_clients()
    if len(clients) > 1:
        _select_telegram_client(clients, url)
        return
    client = clients[0] if clients else None
    if not _open_url_with_client(url, client):
        _copy_proxy_url(url)

def _on_restart(icon=None, item=None):
    threading.Thread(target=restart_proxy, daemon=True).start()

def _on_edit_config(icon=None, item=None):
    threading.Thread(target=_edit_config_dialog, daemon=True).start()

def _cursor_position() -> tuple[int, int]:
    class point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    pt = point()
    try:
        ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    except Exception:
        return 120, 120

def _on_tray_panel(icon=None, item=None):
    threading.Thread(target=_tray_panel_dialog, daemon=True).start()

def _tray_panel_dialog():
    global _tray_panel_active
    if _tray_panel_active:
        return
    if ctk is None:
        _show_error("customtkinter не установлен.")
        return

    _tray_panel_active = True
    root = ctk.CTk()
    root.title("wartexny bypass")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    _theme_window(root)

    w, h = 330, 430
    x, y = _cursor_position()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    x = max(8, min(x - w + 20, sw - w - 8))
    y = max(8, min(y - h - 12, sh - h - 48))
    root.geometry(f"{w}x{h}+{x}+{y}")

    frame = ctk.CTkFrame(root, fg_color=bg, corner_radius=0)
    frame.pack(fill="both", expand=True, padx=16, pady=14)

    ctk.CTkLabel(frame, text="wartexny bypass",
                 font=(font_family, 22, "bold"), text_color=accent,
                 anchor="w").pack(anchor="w", pady=(0, 2))

    host = _config.get("host", default_config["host"])
    port = _config.get("port", default_config["port"])
    ctk.CTkLabel(frame, text=f"{host}:{port}  |  {_profile_label(_config.get('optimization_mode', 'low_ping'))}",
                 font=(font_family, 12), text_color=text_secondary,
                 anchor="w").pack(anchor="w", pady=(0, 14))

    def run_and_close(action):
        root.destroy()
        action()

    actions = [
        ("Открыть в Telegram", _on_open_in_telegram, accent, accent_hover, "#050608"),
        ("Статус и пинг DC", _on_status, panel_2, field_border, text_primary),
        ("Настройки", _on_edit_config, panel_2, field_border, text_primary),
        ("Перезапустить прокси", _on_restart, panel_2, field_border, text_primary),
        ("Открыть логи", _on_open_logs, panel_2, field_border, text_primary),
    ]

    for label, action, color, hover, text_color in actions:
        ctk.CTkButton(frame, text=label, height=40,
                      font=(font_family, 13, "bold"), corner_radius=8,
                      fg_color=color, hover_color=hover,
                      text_color=text_color,
                      command=lambda a=action: run_and_close(a)).pack(
                          fill="x", pady=(0, 8))

    ctk.CTkFrame(frame, fg_color=field_border, height=1,
                 corner_radius=0).pack(fill="x", pady=(4, 12))

    ctk.CTkButton(frame, text="Выход", height=38,
                  font=(font_family, 13, "bold"), corner_radius=8,
                  fg_color="#2a1114", hover_color="#4a1a20",
                  text_color="#ff8a80",
                  command=lambda: run_and_close(_on_exit)).pack(fill="x")

    def on_close():
        global _tray_panel_active
        _tray_panel_active = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    try:
        root.mainloop()
    finally:
        _tray_panel_active = False

def _edit_config_dialog():
    if ctk is None:
        _show_error("customtkinter не установлен.")
        return

    cfg = dict(_config)

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")

    root = ctk.CTk()
    root.title("wartexny bypass - настройки")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    _theme_window(root)

    w, h = 480, 560
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
    root.configure(fg_color=bg)

    frame = ctk.CTkScrollableFrame(root, fg_color=bg, corner_radius=0)
    frame.pack(fill="both", expand=True, padx=18, pady=16)

    ctk.CTkLabel(frame, text="wartexny bypass",
                 font=(font_family, 24, "bold"), text_color=accent,
                 anchor="w").pack(anchor="w", pady=(0, 4))
    ctk.CTkLabel(frame, text="Черная сборка с быстрыми сетевыми пресетами",
                 font=(font_family, 12), text_color=text_secondary,
                 anchor="w").pack(anchor="w", pady=(0, 16))

    # Host
    ctk.CTkLabel(frame, text="IP-адрес прокси",
                 font=(font_family, 13), text_color=text_primary,
                 anchor="w").pack(anchor="w", pady=(0, 4))
    host_var = ctk.StringVar(value=cfg.get("host", "127.0.0.1"))
    host_entry = ctk.CTkEntry(frame, textvariable=host_var, width=200, height=36,
                              font=(font_family, 13), corner_radius=10,
                              fg_color=field_bg, border_color=field_border,
                              border_width=1, text_color=text_primary)
    host_entry.pack(anchor="w", pady=(0, 12))

    # Port
    ctk.CTkLabel(frame, text="Порт прокси",
                 font=(font_family, 13), text_color=text_primary,
                 anchor="w").pack(anchor="w", pady=(0, 4))
    port_var = ctk.StringVar(value=str(cfg.get("port", 1080)))
    port_entry = ctk.CTkEntry(frame, textvariable=port_var, width=120, height=36,
                              font=(font_family, 13), corner_radius=10,
                              fg_color=field_bg, border_color=field_border,
                              border_width=1, text_color=text_primary)
    port_entry.pack(anchor="w", pady=(0, 12))

    # DC-IP mappings
    ctk.CTkLabel(frame, text="DC → IP маппинги (по одному на строку, формат DC:IP)",
                 font=(font_family, 13), text_color=text_primary,
                 anchor="w").pack(anchor="w", pady=(0, 4))
    dc_textbox = ctk.CTkTextbox(frame, width=370, height=120,
                                font=("Consolas", 12), corner_radius=10,
                                fg_color=field_bg, border_color=field_border,
                                border_width=1, text_color=text_primary)
    dc_textbox.pack(anchor="w", pady=(0, 12))
    dc_textbox.insert("1.0", "\n".join(cfg.get("dc_ip", default_config["dc_ip"])))

    # Verbose
    verbose_var = ctk.BooleanVar(value=cfg.get("verbose", False))
    ctk.CTkCheckBox(frame, text="Подробное логирование (verbose)",
                    variable=verbose_var, font=(font_family, 13),
                    text_color=text_primary,
                    fg_color=accent, hover_color=accent_hover,
                    corner_radius=6, border_width=2,
                    border_color=field_border).pack(anchor="w", pady=(0, 8))

    ctk.CTkLabel(frame, text="Профиль оптимизации",
                 font=(font_family, 13), text_color=text_primary,
                 anchor="w").pack(anchor="w", pady=(4, 4))
    profile_values = [
        profile_presets["low_ping"]["title"],
        profile_presets["stable"]["title"],
    ]
    title_to_mode = {v["title"]: k for k, v in profile_presets.items()}
    mode_to_title = {k: v["title"] for k, v in profile_presets.items()}
    profile_var = ctk.StringVar(
        value=mode_to_title.get(cfg.get("optimization_mode", "low_ping"),
                                profile_presets["low_ping"]["title"]))
    ctk.CTkSegmentedButton(frame, values=profile_values,
                           variable=profile_var,
                           fg_color=panel_2, selected_color=accent,
                           selected_hover_color=accent_hover,
                           unselected_color=panel_2,
                           unselected_hover_color=field_border,
                           text_color=text_primary,
                           width=370, height=34).pack(anchor="w",
                                                       pady=(0, 10))

    socket_frame = ctk.CTkFrame(frame, fg_color="transparent")
    socket_frame.pack(fill="x", pady=(0, 8))

    tcp_nodelay_var = ctk.BooleanVar(value=cfg.get("tcp_nodelay", True))
    ctk.CTkCheckBox(socket_frame, text="TCP_NODELAY",
                    variable=tcp_nodelay_var, font=(font_family, 13),
                    text_color=text_primary,
                    fg_color=accent, hover_color=accent_hover,
                    border_color=field_border).pack(side="left",
                                                     padx=(0, 18))

    keepalive_var = ctk.BooleanVar(value=cfg.get("keepalive", True))
    ctk.CTkCheckBox(socket_frame, text="Keepalive",
                    variable=keepalive_var, font=(font_family, 13),
                    text_color=text_primary,
                    fg_color=accent, hover_color=accent_hover,
                    border_color=field_border).pack(side="left")

    timeout_row = ctk.CTkFrame(frame, fg_color="transparent")
    timeout_row.pack(fill="x", pady=(0, 12))
    ctk.CTkLabel(timeout_row, text="Таймаут соединения, сек",
                 font=(font_family, 13), text_color=text_primary,
                 anchor="w").pack(side="left", padx=(0, 10))
    timeout_var = ctk.StringVar(value=str(cfg.get("connect_timeout", 6.0)))
    ctk.CTkEntry(timeout_row, textvariable=timeout_var, width=80, height=32,
                 font=(font_family, 13), corner_radius=8,
                 fg_color=field_bg, border_color=field_border,
                 border_width=1, text_color=text_primary).pack(side="left")

    # Info label
    ctk.CTkLabel(frame, text="Изменения вступят в силу после перезапуска прокси.",
                 font=(font_family, 11), text_color=text_secondary,
                 anchor="w").pack(anchor="w", pady=(0, 16))

    def on_save():
        import socket as _sock
        host_val = host_var.get().strip()
        try:
            _sock.inet_aton(host_val)
        except OSError:
            _show_error("Некорректный IP-адрес.")
            return

        try:
            port_val = int(port_var.get().strip())
            if not (1 <= port_val <= 65535):
                raise ValueError
        except ValueError:
            _show_error("Порт должен быть числом 1-65535")
            return

        lines = [l.strip() for l in dc_textbox.get("1.0", "end").strip().splitlines()
                 if l.strip()]
        try:
            tg_ws_proxy.parse_dc_ip_list(lines)
        except ValueError as e:
            _show_error(str(e))
            return

        try:
            timeout_val = float(timeout_var.get().strip().replace(",", "."))
            if not (2.0 <= timeout_val <= 30.0):
                raise ValueError
        except ValueError:
            _show_error("Таймаут должен быть числом от 2 до 30 секунд.")
            return

        new_cfg = {
            "host": host_val,
            "port": port_val,
            "dc_ip": lines,
            "verbose": verbose_var.get(),
            "optimization_mode": title_to_mode.get(profile_var.get(),
                                                   "low_ping"),
            "tcp_nodelay": tcp_nodelay_var.get(),
            "keepalive": keepalive_var.get(),
            "connect_timeout": timeout_val,
        }
        save_config(new_cfg)
        _config.update(new_cfg)
        log.info("Config saved: %s", new_cfg)

        if _tray_icon:
            _tray_icon.menu = _build_menu()

        from tkinter import messagebox
        if messagebox.askyesno("Перезапустить?",
                               "Настройки сохранены.\n\n"
                               "Перезапустить прокси сейчас?",
                               parent=root):
            root.destroy()
            restart_proxy()
        else:
            root.destroy()

    def on_cancel():
        root.destroy()

    btn_frame = ctk.CTkFrame(frame, fg_color="transparent")
    btn_frame.pack(fill="x")
    ctk.CTkButton(btn_frame, text="Сохранить", width=140, height=38,
                  font=(font_family, 14, "bold"), corner_radius=10,
                  fg_color=accent, hover_color=accent_hover,
                  text_color="#ffffff",
                  command=on_save).pack(side="left", padx=(0, 10))
    ctk.CTkButton(btn_frame, text="Отмена", width=140, height=38,
                  font=(font_family, 14), corner_radius=10,
                  fg_color=panel_2, hover_color=field_border,
                  text_color=text_primary, border_width=1,
                  border_color=field_border,
                  command=on_cancel).pack(side="left")

    root.mainloop()

def _on_open_logs(icon=None, item=None):
    log.info("Opening log file: %s", log_file)
    if log_file.exists():
        os.startfile(str(log_file))
    else:
        _show_info("Файл логов ещё не создан.", brand_name)

def _on_status(icon=None, item=None):
    threading.Thread(target=_status_dialog, daemon=True).start()

def _status_dialog():
    if ctk is None:
        _show_error("customtkinter не установлен.")
        return

    root = ctk.CTk()
    root.title("wartexny bypass - статус")
    root.resizable(False, False)
    root.attributes("-topmost", True)
    _theme_window(root)

    w, h = 520, 520
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

    frame = ctk.CTkFrame(root, fg_color=bg, corner_radius=0)
    frame.pack(fill="both", expand=True, padx=24, pady=22)

    ctk.CTkLabel(frame, text="wartexny bypass",
                 font=(font_family, 24, "bold"), text_color=accent,
                 anchor="w").pack(anchor="w")
    status_label = ctk.CTkLabel(frame, text="Статус: прокси запущен",
                                font=(font_family, 12),
                                text_color=text_secondary, anchor="w")
    status_label.pack(anchor="w", pady=(0, 14))

    stats_box = ctk.CTkTextbox(frame, width=470, height=170,
                               font=("Consolas", 12), corner_radius=8,
                               fg_color=field_bg, border_color=field_border,
                               border_width=1, text_color=text_primary)
    stats_box.pack(fill="x", pady=(0, 12))

    ping_box = ctk.CTkTextbox(frame, width=470, height=170,
                              font=("Consolas", 12), corner_radius=8,
                              fg_color=field_bg, border_color=field_border,
                              border_width=1, text_color=text_primary)
    ping_box.pack(fill="x", pady=(0, 14))
    ping_box.insert("1.0", "Нажмите «Проверить DC», чтобы измерить latency.\n")
    ping_box.configure(state="disabled")

    def set_text(box, text):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.insert("1.0", text)
        box.configure(state="disabled")

    def refresh_stats():
        snap = tg_ws_proxy.get_stats_snapshot()
        blacklist = ", ".join(snap["ws_blacklist"]) or "нет"
        cooldowns = ", ".join(
            f"{k}:{v}s" for k, v in snap["cooldowns"].items()) or "нет"
        profile = snap["profile"]
        text = (
            f"Профиль: {_profile_label(profile.get('mode', 'low_ping'))}\n"
            f"TCP_NODELAY: {profile.get('tcp_nodelay')} | "
            f"Keepalive: {profile.get('keepalive')}\n"
            f"Соединений: {snap['connections_total']} | "
            f"WS: {snap['connections_ws']} | "
            f"TCP fallback: {snap['connections_tcp_fallback']}\n"
            f"Passthrough: {snap['connections_passthrough']} | "
            f"WS errors: {snap['ws_errors']}\n"
            f"Upload: {snap['bytes_up_human']} | "
            f"Download: {snap['bytes_down_human']}\n"
            f"WS blacklist: {blacklist}\n"
            f"Cooldowns: {cooldowns}\n"
        )
        set_text(stats_box, text)
        if root.winfo_exists():
            root.after(1000, refresh_stats)

    def run_ping():
        set_text(ping_box, "Проверяю DC через WebSocket handshake...\n")

        def worker():
            try:
                dc_opt = tg_ws_proxy.parse_dc_ip_list(
                    _config.get("dc_ip", default_config["dc_ip"]))
                results = _asyncio.run(tg_ws_proxy.measure_dc_latency(dc_opt))
                lines = []
                for item in results:
                    if item["latency_ms"] is None:
                        lines.append(
                            f"DC{item['dc']} {item['ip']} -> ошибка: "
                            f"{item['error'] or 'нет ответа'}")
                    else:
                        lines.append(
                            f"DC{item['dc']} {item['ip']} -> "
                            f"{item['latency_ms']} ms ({item['domain']})")
                text = "\n".join(lines) or "Нет DC для проверки."
            except Exception as exc:
                text = f"Проверка не удалась: {exc}"
            root.after(0, lambda: set_text(ping_box, text + "\n"))

        threading.Thread(target=worker, daemon=True).start()

    btns = ctk.CTkFrame(frame, fg_color="transparent")
    btns.pack(fill="x")
    ctk.CTkButton(btns, text="Проверить DC", width=150, height=38,
                  font=(font_family, 14, "bold"), corner_radius=8,
                  fg_color=accent, hover_color=accent_hover,
                  command=run_ping).pack(side="left", padx=(0, 10))
    ctk.CTkButton(btns, text="Закрыть", width=120, height=38,
                  font=(font_family, 14), corner_radius=8,
                  fg_color=panel_2, hover_color=field_border,
                  command=root.destroy).pack(side="left")

    refresh_stats()
    root.mainloop()

def _on_exit(icon=None, item=None):
    global _exiting
    if _exiting:
        os._exit(0)
        return
    _exiting = True
    log.info("User requested exit")

    def _force_exit():
        time.sleep(3)
        os._exit(0)
    threading.Thread(target=_force_exit, daemon=True, name="force-exit").start()

    target_icon = icon or _tray_icon
    if target_icon:
        target_icon.stop()

def _show_first_run():
    _ensure_dirs()
    if first_run_marker.exists():
        return

    host = _config.get("host", default_config["host"])
    port = _config.get("port", default_config["port"])
    tg_url = f"tg://socks?server={host}&port={port}"

    if ctk is None:
        first_run_marker.touch()
        return

    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("green")

    root = ctk.CTk()
    root.title("wartexny bypass")
    root.resizable(False, False)
    root.attributes("-topmost", True)

    w, h = 520, 440
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
    _theme_window(root)

    frame = ctk.CTkScrollableFrame(root, fg_color=bg, corner_radius=0)
    frame.pack(fill="both", expand=True, padx=28, pady=24)

    title_frame = ctk.CTkFrame(frame, fg_color="transparent")
    title_frame.pack(anchor="w", pady=(0, 16), fill="x")

    # Blue accent bar
    accent_bar = ctk.CTkFrame(title_frame, fg_color=accent,
                              width=4, height=32, corner_radius=2)
    accent_bar.pack(side="left", padx=(0, 12))

    ctk.CTkLabel(title_frame, text="wartexny bypass запущен в системном трее",
                 font=(font_family, 17, "bold"),
                 text_color=text_primary).pack(side="left")

    # Info sections
    sections = [
        ("Как подключить Telegram Desktop:", True),
        ("  Автоматически:", True),
        (f"  ЛКМ по иконке в трее откроет черную панель", False),
        (f"  В панели нажмите «Открыть в Telegram»", False),
        (f"  Или ссылка: {tg_url}", False),
        ("\n  Вручную:", True),
        ("  Настройки → Продвинутые → Тип подключения → Прокси", False),
        (f"  SOCKS5 → {host} : {port} (без логина/пароля)", False),
    ]

    for text, bold in sections:
        weight = "bold" if bold else "normal"
        ctk.CTkLabel(frame, text=text,
                     font=(font_family, 13, weight),
                     text_color=text_primary,
                     anchor="w", justify="left").pack(anchor="w", pady=1)

    # Spacer
    ctk.CTkFrame(frame, fg_color="transparent", height=16).pack()

    # Separator
    ctk.CTkFrame(frame, fg_color=field_border, height=1,
                 corner_radius=0).pack(fill="x", pady=(0, 12))

    # Checkbox
    auto_var = ctk.BooleanVar(value=True)
    ctk.CTkCheckBox(frame, text="Открыть прокси в Telegram сейчас",
                    variable=auto_var, font=(font_family, 13),
                    text_color=text_primary,
                    fg_color=accent, hover_color=accent_hover,
                    corner_radius=6, border_width=2,
                    border_color=field_border).pack(anchor="w", pady=(0, 16))

    def on_ok():
        first_run_marker.touch()
        open_tg = auto_var.get()
        root.destroy()
        if open_tg:
            _on_open_in_telegram()

    ctk.CTkButton(frame, text="Начать", width=180, height=42,
                  font=(font_family, 15, "bold"), corner_radius=10,
                  fg_color=accent, hover_color=accent_hover,
                  text_color="#ffffff",
                  command=on_ok).pack(pady=(0, 0))

    root.protocol("WM_DELETE_WINDOW", on_ok)
    root.mainloop()


def _build_menu():
    if pystray is None:
        return None
    return pystray.Menu(
        pystray.MenuItem(
            "Открыть черную панель",
            _on_tray_panel,
            default=True,
            visible=False),
    )

def run_tray():
    global _tray_icon, _config

    _config = load_config()
    save_config(_config)

    if log_file.exists():
        try:
            log_file.unlink()
        except Exception:
            pass

    setup_logging(_config.get("verbose", False))
    log.info(f"{Fore.WHITE}{brand_name} {Fore.GREEN}starting")
    log.info(f"{Fore.WHITE}Config: {Fore.GREEN}%s", _config)
    log.info(f"{Fore.WHITE}Log file: {Fore.GREEN}%s", log_file)

    if pystray is None or Image is None:
        log.error("pystray or Pillow not installed; "
                  "running in console mode")
        start_proxy()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            stop_proxy()
        return

    start_proxy()

    _show_first_run()

    icon_image = _load_icon()
    _tray_icon = pystray.Icon(
        app_name,
        icon_image,
        brand_name,
        menu=_build_menu())

    log.info("Tray icon running")
    _tray_icon.run()

    stop_proxy()
    log.info("Tray app exited")

def main():
    tg_ws_proxy.cls()
    print(Fore.CYAN + tg_ws_proxy.banner)
    time.sleep(1)

    if not _acquire_lock():
        _show_info("Приложение уже запущено.", os.path.basename(sys.argv[0]))
        return

    run_tray()

if __name__ == "__main__":
    main()


