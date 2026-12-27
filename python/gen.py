# -*- coding: utf-8 -*-
"""
STAR-GEN — STAR BR RANK GLORY (FINAL + 24x7 PROXY POOL)
- Banner: fixed random RGB color per run (different from menu)
- Menu: fixed random RGB color per run (different from banner)
- Each STEP: different fixed color per run
- Password: 64-char UPPERCASE hex (0-9 A-F)
- accounts/Accounts-{region}.json -> uid, password, account_id, nickname, created_at, region
- equipped/Equipped-{region}.json -> full details
- Keeps socks4:// & socks5://, target-checks proxies, quarantines failing ones, auto-refills
"""

import os
import sys
import re
import json
import time
import uuid
import hmac
import socket
import base64
import random
import string
import hashlib
import ipaddress
import threading
import traceback
from datetime import datetime
from typing import Dict, Optional, List, Any, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    import urllib3.util.connection as _u3_conn
    _u3_conn.allowed_gai_family = lambda: socket.AF_INET
except Exception:
    pass

# ==================== MULTI-COLOR ENGINE ====================
def _rand_rgb():
    return random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)


def _fg(rgb):
    return f"\033[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def _bright(rgb, add=60):
    return (min(255, rgb[0] + add), min(255, rgb[1] + add), min(255, rgb[2] + add))


BANNER_RGB = _rand_rgb()
MENU_RGB = _rand_rgb()
STEP_COLORS = {
    "REGISTER":   _rand_rgb(),
    "MAJORLOGIN": _rand_rgb(),
    "LOGINDATA":  _rand_rgb(),
    "BIO":        _rand_rgb(),
    "EQUIP":      _rand_rgb(),
    "PROXY":      _rand_rgb(),
    "OK":         (0, 255, 120),
    "ERROR":      (255, 80, 80),
    "SUMMARY":    _rand_rgb(),
    "BANNER":     BANNER_RGB,
    "MENU":       MENU_RGB,
}


class Colors:
    RESET = "\033[0m"
    BOLD  = "\033[1m"
    DIM   = "\033[2m"

    BANNER   = _fg(BANNER_RGB)
    BANNER_B = _fg(_bright(BANNER_RGB))
    MENU     = _fg(MENU_RGB)
    MENU_B   = _fg(_bright(MENU_RGB))

    STEP = {k: _fg(v) for k, v in STEP_COLORS.items()}
    STEP_B = {k: _fg(_bright(v)) for k, v in STEP_COLORS.items()}


# ==================== PRINT HELPERS ====================
def cprint(msg, color=None):
    c = color or Colors.MENU
    with _PRINT_LOCK:
        print(f"{c}{msg}{Colors.RESET}", flush=True)


def cbprint(msg, color=None):
    c = color or Colors.MENU_B
    with _PRINT_LOCK:
        print(f"{c}{Colors.BOLD}{msg}{Colors.RESET}", flush=True)


def print_success(msg):
    c = Colors.STEP_B["OK"]
    with _PRINT_LOCK:
        print(f"{c}{Colors.BOLD}✅ {msg}{Colors.RESET}", flush=True)


def print_error(msg):
    c = Colors.STEP_B["ERROR"]
    with _PRINT_LOCK:
        print(f"{c}{Colors.BOLD}❌ {msg}{Colors.RESET}", flush=True)


def print_warning(msg):
    for ig in ["429", "503", "Too Many Requests", "Service Temporarily"]:
        if ig in msg:
            return
    c = Colors.STEP_B["BIO"]
    with _PRINT_LOCK:
        print(f"{c}{Colors.BOLD}⚠️ {msg}{Colors.RESET}", flush=True)


def print_step_live(step, msg):
    c = Colors.STEP_B.get(step, Colors.MENU_B)
    with _PRINT_LOCK:
        print(f"{c}{Colors.BOLD}[LIVE] [{step}] {msg}{Colors.RESET}", flush=True)


# ==================== PATHS ====================
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
STAR_ROOT = os.path.join(CURRENT_DIR, "STAR-GEN")
ACCOUNTS_DIR = os.path.join(STAR_ROOT, "accounts")
EQUIPPED_DIR = os.path.join(STAR_ROOT, "equipped")
DEVICES_FILE = os.path.join(STAR_ROOT, "devices.json")
ALIVE_PROXIES_FILE = os.path.join(STAR_ROOT, "alive_proxies.txt")

for _d in (STAR_ROOT, ACCOUNTS_DIR, EQUIPPED_DIR):
    os.makedirs(_d, exist_ok=True)

_FILE_LOCK = threading.Lock()
_PRINT_LOCK = threading.Lock()
REQ_TIMEOUT = (4, 8)


# ==================== 24x7 PROXY MANAGER ====================
class ProxyManager:
    CHECK_URLS = [
        "https://ffmconnect.ppmainecoonghj.com/",
        "https://api.ipify.org?format=json",
    ]
    COOLDOWN_SECONDS = 900  # 15 min quarantine for failed proxies

    def __init__(self):
        self._lock = threading.Lock()
        self.source_file: Optional[str] = None
        self.raw_proxies: List[str] = []
        self.alive_proxies: List[str] = []
        self.cooldown_until: Dict[str, float] = {}
        self.fail_counts: Dict[str, int] = {}
        self._rr_index = 0
        self.initialized = False
        self._last_refresh = 0.0

    @staticmethod
    def _normalize_proxy(line: str) -> Optional[str]:
        s = line.strip()
        if not s or s.startswith("#"):
            return None
        if "://" not in s:
            parts = s.split(":")
            if len(parts) == 4:
                ip, port, user, pwd = parts
                return f"http://{user}:{pwd}@{ip}:{port}"
            return f"http://{s}"
        if s.lower().startswith("socks5://"):
            return "socks5h://" + s[9:]
        return s

    def find_proxy_file(self) -> Optional[str]:
        candidates = [
            os.path.join(STAR_ROOT, "proxies.txt"),
            os.path.join(STAR_ROOT, "proxy.txt"),
            os.path.join(CURRENT_DIR, "proxies.txt"),
            os.path.join(CURRENT_DIR, "proxy.txt"),
        ]
        for path in candidates:
            if os.path.isfile(path):
                return path
        return None

    def load_from_file(self, filepath: Optional[str] = None) -> List[str]:
        path = filepath or self.find_proxy_file()
        self.source_file = path
        if not path:
            self.raw_proxies = []
            return []
        proxies = []
        seen = set()
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                norm = self._normalize_proxy(line)
                if norm and norm not in seen:
                    seen.add(norm)
                    proxies.append(norm)
        self.raw_proxies = proxies
        return proxies

    def _check_one(self, proxy: str, timeout: float = 4.0) -> Tuple[str, bool]:
        proxies = {"http": proxy, "https": proxy}
        for url in self.CHECK_URLS:
            try:
                r = requests.get(url, proxies=proxies, timeout=timeout, verify=False)
                if r.status_code in (200, 400, 403, 404, 405):
                    return proxy, True
            except Exception:
                continue
        return proxy, False

    def _persist_alive(self, alive: List[str]):
        try:
            with _FILE_LOCK:
                with open(ALIVE_PROXIES_FILE, "w", encoding="utf-8") as f:
                    f.write("\n".join(alive) + ("\n" if alive else ""))
        except Exception:
            pass

    def refresh_alive_proxies(self, workers: int = 60, timeout: float = 4.0, force_reload: bool = True) -> List[str]:
        if force_reload or not self.raw_proxies:
            self.load_from_file()

        if not self.raw_proxies:
            with self._lock:
                self.alive_proxies = []
                self.initialized = True
                self._last_refresh = time.time()
            return []

        now = time.time()
        with self._lock:
            candidates = [p for p in self.raw_proxies if self.cooldown_until.get(p, 0) <= now]
            if not candidates:
                self.cooldown_until.clear()
                candidates = list(self.raw_proxies)

        print_warning(f"Testing {len(candidates)}/{len(self.raw_proxies)} proxies against target...")
        alive: List[str] = []
        done = 0
        total = len(candidates)

        with ThreadPoolExecutor(max_workers=max(1, min(workers, total))) as pool:
            futs = [pool.submit(self._check_one, p, timeout) for p in candidates]
            for fut in as_completed(futs):
                proxy, ok = fut.result()
                done += 1
                if ok:
                    alive.append(proxy)
                else:
                    with self._lock:
                        self.cooldown_until[proxy] = time.time() + self.COOLDOWN_SECONDS
                if done % 300 == 0 or done == total:
                    print_step_live("PROXY", f"Checked {done}/{total} | Healthy: {len(alive)}")

        with self._lock:
            self.alive_proxies = alive
            self._rr_index = 0
            self.initialized = True
            self._last_refresh = time.time()

        self._persist_alive(alive)
        if alive:
            print_success(f"Healthy proxies: {len(alive)}/{total}")
        else:
            print_warning("No healthy proxies found; falling back to direct connection.")
        return alive

    def ensure_loaded(self) -> List[str]:
        if not self.initialized:
            return self.refresh_alive_proxies(force_reload=True)
        return self.alive_proxies

    def get_proxy(self) -> Optional[str]:
        self.ensure_loaded()
        now = time.time()
        with self._lock:
            pool = [p for p in self.alive_proxies if self.cooldown_until.get(p, 0) <= now]
            if not pool and (now - self._last_refresh) > 120:
                pass
            else:
                if not pool:
                    return None
                proxy = pool[self._rr_index % len(pool)]
                self._rr_index += 1
                return proxy

        # Auto-refill when pool drains
        refreshed = self.refresh_alive_proxies(workers=50, timeout=4.0, force_reload=True)
        with self._lock:
            pool = [p for p in refreshed if self.cooldown_until.get(p, 0) <= time.time()]
            if not pool:
                return None
            proxy = pool[self._rr_index % len(pool)]
            self._rr_index += 1
            return proxy

    def mark_dead(self, proxy: Optional[str]):
        if not proxy:
            return
        with self._lock:
            cnt = self.fail_counts.get(proxy, 0) + 1
            self.fail_counts[proxy] = cnt
            # Quarantine after 1 failure for fast 24x7 throughput
            self.cooldown_until[proxy] = time.time() + self.COOLDOWN_SECONDS
            if proxy in self.alive_proxies:
                self.alive_proxies.remove(proxy)
            snapshot = list(self.alive_proxies)
        self._persist_alive(snapshot)

    @property
    def stats_text(self) -> str:
        if not self.source_file:
            return "NONE (direct)"
        now = time.time()
        with self._lock:
            active = sum(1 for p in self.alive_proxies if self.cooldown_until.get(p, 0) <= now)
        return f"{active} healthy / {len(self.raw_proxies)} total"


PROXY_MANAGER = ProxyManager()


# ==================== BANNER / MENU ====================
def clear_screen():
    os.system('cls' if os.name == 'nt' else 'clear')


def display_banner():
    C = Colors.BANNER
    CB = Colors.BANNER_B
    R = Colors.RESET
    B = Colors.BOLD

    logo = f"""
{C}{B}
      ███████╗████████╗ █████╗ ██████╗
      ██╔════╝╚══██╔══╝██╔══██╗██╔══██╗
      ███████╗   ██║   ███████║██████╔╝
      ╚════██║   ██║   ██╔══██║██╔══██╗
      ███████║   ██║   ██║  ██║██║  ██║
      ╚══════╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝
{R}"""
    print(logo)
    print(f"{CB}{B}      ★PRINCE 𝗚𝗨𝗘𝗦𝗧 𝗚𝗘𝗡𝗘𝗥𝗔𝗧𝗢𝗥 𝗣𝗥𝗢★{R}")
    print(f"{C}{B}     TELEGRAM : @PRINCE_H4X{R}")
    print(f"{C}{B}     INSTAGRAM : @PRINCE_H4X\n", flush=True)


def print_menu():
    C = Colors.MENU
    CB = Colors.MENU_B
    R = Colors.RESET
    B = Colors.BOLD

    print(f"\n{C}{B}╔══════════════════════════════════════════════════════════════╗{R}")
    print(f"{C}{B}║{R}   {CB}{B}★  PRINCE-GEN  MAIN MENU  ★{R}   {C}{B}║{R}")
    print(f"{C}{B}╠══════════════════════════════════════════════════════════════╣{R}")
    print(f"{C}║{R}   {CB}[1]{R}  {B}{C}GENERATE ACCOUNTS{R}                 {C}║{R}")
    print(f"{C}║{R}   {CB}[2]{R}  {B}{C}VIEW SAVED ACCOUNTS{R}              {C}║{R}")
    print(f"{C}║{R}   {CB}[3]{R}  {B}{C}RELOAD / TEST PROXIES.TXT{R}        {C}║{R}")
    print(f"{C}║{R}   {CB}[0]{R}  {B}{C}EXIT{R}                             {C}║{R}")
    print(f"{C}{B}╚══════════════════════════════════════════════════════════════╝{R}", flush=True)


def print_prompt(msg):
    return input(f"{Colors.MENU_B}{Colors.BOLD}{msg}{Colors.RESET} ")


def print_success_box(acc, cnt, total):
    C = Colors.STEP_B["OK"]
    CB = _fg(_bright(STEP_COLORS["OK"]))
    R = Colors.RESET
    B = Colors.BOLD
    print(f"\n{C}{B}╔════════════════════════════════════════╗{R}")
    print(f"{C}{B}║ ✅ #{cnt}/{total}{R}")
    print(f"{C}{B}╠════════════════════════════════════════╣{R}")
    print(f"{C}║ 📌 UID  : {CB}{acc.get('uid','N/A')}{R}")
    print(f"{C}║ 🔑 PASS : {CB}{acc.get('password','N/A')}{R}")
    print(f"{C}║ 👤 NAME : {CB}{acc.get('name','N/A')}{R}")
    print(f"{C}║ 🎮 ID   : {CB}{acc.get('account_id','N/A')}{R}")
    print(f"{C}║ 🌍 REG  : {CB}{acc.get('region','N/A')}{R}")
    print(f"{C}║ 🧪 LEVEL: {CB}{acc.get('level','N/A')}{R}")
    print(f"{C}{B}╚════════════════════════════════════════╝{R}", flush=True)


def print_fail_box(uid, step, error):
    C = Colors.STEP_B["ERROR"]
    CB = _fg(_bright(STEP_COLORS["ERROR"]))
    R = Colors.RESET
    B = Colors.BOLD
    print(f"\n{C}{B}╔════════════════════════════════════════╗{R}")
    print(f"{C}{B}║ ❌ FAILED{R}")
    print(f"{C}{B}╠════════════════════════════════════════╣{R}")
    print(f"{C}║ 📌 UID  : {CB}{uid}{R}")
    print(f"{C}║ 🔴 STEP : {CB}{step}{R}")
    print(f"{C}║ 💬 ERR  : {CB}{error}{R}")
    print(f"{C}{B}╚════════════════════════════════════════╝{R}", flush=True)


def print_summary(generated, elapsed, folder):
    C = Colors.STEP_B["SUMMARY"]
    CB = _fg(_bright(STEP_COLORS["SUMMARY"]))
    R = Colors.RESET
    B = Colors.BOLD
    speed = generated / elapsed if elapsed > 0 else 0
    print(f"\n{C}{B}{'='*60}{R}")
    print(f"{C}{B}📊 SUMMARY{R}")
    print(f"{C}{B}{'='*60}{R}")
    print(f"{C}✅ Generated: {CB}{generated}{R}")
    print(f"{C}⏱  Time:      {CB}{elapsed}s{R}")
    print(f"{C}⚡ Speed:     {CB}{speed:.2f}/s{R}")
    print(f"{C}🌐 Proxies:   {CB}{PROXY_MANAGER.stats_text}{R}")
    print(f"{C}📁 Saved:     {CB}{folder}{R}", flush=True)


# ==================== CONFIG ====================
class Config:
    ACCOUNTS_FILE = os.path.join(STAR_ROOT, "accounts.json")
    DEVICES_FILE = DEVICES_FILE
    API_KEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
    APP_ID = 100067
    API_BASE = "https://100067.connect.garena.com"
    API_FALLBACK_BASE = "https://ffmconnect.ppmainecoonghj.com"
    REGISTER_AES_KEY = b'4>!?DMF*4U+:T$.4'
    REGISTER_AES_IV = b'tru1*eN!tIC.b}j~'
    DEFAULT_AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
    DEFAULT_AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
    APP_VERSION = "2.136.1"
    CLIENT_VERSION = "1.135.3"
    CLIENT_VERSION_CODE = "2019118645"
    RELEASE_VERSION = "OB56"
    GAME_VERSION = "1.135.2"
    UNITY_VERSION = "2018.4.12f1"
    UNITY_UA = f"UnityPlayer/{UNITY_VERSION} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
    EQUIP_UNITY_VERSION = "2022.3.47f1"
    EQUIP_UA = "UnityPlayer/2022.3.47f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
    EQUIP_CBP_URL = "https://clientbp.ppmainecoonghj.com"
    REGION_LANG = {
        "BD": "bn", "IND": "hi", "IN": "hi", "PK": "ur", "SG": "en", "ID": "id",
        "ME": "ar", "MENA": "ar", "CIS": "ru", "RU": "ru", "TH": "th", "EU": "en",
        "EUROPE": "en", "US": "en", "USA": "en", "SAC": "es", "LK": "en",
        "VN": "vi", "BR": "pt", "NA": "en", "TW": "zh",
    }
    BRAND = "PRINCE"
    NICK_PREFIX = "PRINCE"
    BIO_TEXT = "[b]IG:[FF3333]@PRINCE_GAMER067.[00BFFF]TG:@PRINCE_GMR"
    BIO_FALLBACKS = ["PRINCE GAMER", "Free Fire"]
    EMOTE_ID = 909000001
    NEWBIE_ROLE_ID = 3
    PROFICIENCY_AVATAR_ID = 102000007
    AVATAR_ID = 902000030
    CHARACTER_ID = 102000037


BRAND_NAME = Config.BRAND
API_KEY = Config.API_KEY
APP_ID = Config.APP_ID
REGISTER_AES_KEY = Config.REGISTER_AES_KEY
REGISTER_AES_IV = Config.REGISTER_AES_IV
DEFAULT_AES_KEY = Config.DEFAULT_AES_KEY
DEFAULT_AES_IV = Config.DEFAULT_AES_IV
APP_VERSION = Config.APP_VERSION
CLIENT_VERSION = Config.CLIENT_VERSION
CLIENT_VERSION_CODE = Config.CLIENT_VERSION_CODE
UNITY_VERSION = Config.UNITY_VERSION
RELEASE_VERSION = Config.RELEASE_VERSION
WORKER_COUNT = 4
MAX_RETRIES = 4

# ==================== CONSTANTS ====================
DEVICES = [
    ("Asus ASUS_AI2501_B", "Android OS 12 / API-31 (SP1A.210812.016.C2)", "Adreno (TM) 640", "OpenGL ES 3.2"),
    ("Redmi Note 12 Pro", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 618", "OpenGL ES 3.2"),
    ("Samsung SM-M135F", "Android OS 13 / API-33 (TP1A.220624.014)", "Mali-G68", "OpenGL ES 3.2"),
    ("Realme RMX3630", "Android OS 12 / API-31 (SP1A.210812.016)", "Adreno (TM) 610", "OpenGL ES 3.2"),
    ("Vivo V2149", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 642L", "OpenGL ES 3.2"),
    ("OnePlus CPH2411", "Android OS 13 / API-33 (TP1A.220624.014)", "Adreno (TM) 730", "OpenGL ES 3.2"),
    ("Poco M4 Pro 5G", "Android OS 12 / API-31 (SP1A.210812.016)", "Mali-G57 MC2", "OpenGL ES 3.2"),
]

MIDX_MODELS = ["SM-S918B", "SM-S908B", "SM-S928B", "SM-S921B", "SM-S911B",
               "OnePlus 11", "OnePlus 10 Pro", "Pixel 7 Pro", "Pixel 7", "iQOO 11"]

FIELD_22 = bytes.fromhex(
    "4747524501010100620200001052aa0d669c6a368f08338060d2ee0690053af8"
    "4a41edcd3558556ec10f24f46c93ac64ca41a16732c46a2cb071246a79b89290"
    "32f9e1b6f4ef331bd53cabf29b09b97349a46e9863c0314e1a0d80819fef8aab"
    "f03876b3d037db354a7ccb5c1bce96411fb3753f6f50e44c69c4ed617fa30efb"
    "8ffc0517ff2f636739be1f304d999cfd6fd48bf69454199794c3dc88f55a4bdb"
    "d66534d5a061359cdfd1fb680cd37918df9fdb3cf7d80067b0a3506c90063cf6"
    "2b2ccec11e23913a2fd7c4ef091331967bb518a5ad1e551146b90821be800883"
    "abadde39d6c80a5d798611466c748f075481806c5842ce45e6bd4e3368ec08fe"
    "2ec41ceb880cd86249eb71693f79f0bccf9e590c3fae12519fe08c7a1905d092"
    "7690109e0df28574bb14847225db1a59230e6662ed7730e15ff9a6c815cb41b4"
    "20edeada735a4b03e181037c37c2c850257311df2f07b0a56e759372cbd0268e"
    "3f13a292ee4373e38ab5096e0342a5e0d7fec6da2bbc265d74baadd2b24ee4f7"
    "4862f82c21d6694bac53f8ce80312a30068a6276a641c19b11d0305c6fe2f531"
    "ac7de578b29f543697f5c73663e6f23aa15277b6122dcd4d4171e38f9ac0b173"
    "f39c58416a16c5c1f4a35acd065ce78f449cf538a249339e763272d458e4ed86"
    "c976591a9c066b3a37111e44091eb6b5a795249f3e5145db022a6055f2cc6759"
    "36391312f688f89627845df222a91156555225be36f9714a0ba50246d0f003bd"
    "a3c9c1292ab73b4f79635ddd023218eda93a302d79e023404c14396544a930b9"
    "8ed54771aca7fec10d095587685b473e81a9619764fad9256529dcd6e911f4f4"
    "629612287d4ee3ec5389f6ec4ec020b0e2aac017232a9197be9e46239ce690fe"
    "5d4872b2e98e651510c971667f3aca8b59f3e9d50e43"
)

FIELD_108 = bytes.fromhex(
    "474752450101010082020000243aa1bf13554be33f0200f6d1767341689308bc"
    "b2ea6977a24ad323be3aad7b0f970045730779eb3f10f98ec4545e7fc20809af"
    "d8b9ac72e102d368fd113c6fdf63de2e115e752baf5f9de63ba60fcfad85e322"
    "d3b8f43f0acf550f20197c806017da72975385ac1b7b60af2a62d17c2cdd4d00"
    "bd79ba4f3ee333332f616c8ac050469ca0da21d28f747dfc1f4341d4cde7dc5a"
    "5b68077ae3193ce4b5af27f051136e7e89730aba2eee8815a8543347bbbb1cd2"
    "bec50fea4f3854a446515374517da113d03a6d5ba41fa40e92a210818dc16330"
    "162541af3cfbb64f959294ddfaffb6a2786008888443b5b62de9a66f935dfcb8"
    "131549899b44ba189660b994e37b05e11f1e6c8a87382334c77c5e6dc12dded7"
    "bdedb9162a20c67b8a68cd796eee4b1d4ccba7afbfb4f333dbd8c2e1244026b9"
    "3dceeb1e105c3ab5b8fc8a81b621a2fa4bb5c6ce3419f5f4a774a5d36d6e4f5a"
    "b1696320b06f00d15df1708f97c45d74fa320492ef57f3efecdc9a2c55e72f42"
    "3db2d801f0c2601f1d4840bd25154d8343af2213fdef18a0e8d8b3465e25a9c7"
    "d53fe048ba8df26ce698a67ae0417f44dd5f0a4800b191e335189b63a9a2e861"
    "bb2906a8965f7c600d2cd30fdc7f3ff76ca3a665236af3d8468e7e97abff75e7"
    "fa5c777e06f94fb7dec27e5895dbb1482c5edac0d152dc2980ca67861198eb4f"
    "c98192a460a4e84f36301bcda484ba20c7732a525581407670ca265c5515971f"
    "44a50b58f0ea226e0a6c787c471d8159933b973781354425723baba8ac941f92"
    "3980b361db944ae691bad32f7cfc0985516e102c9d6f8beab6952eda6109c423"
    "1439f2962a1698b9d5340b25d7c54eeeb3181f29727d5eea11d841344d22accc"
    "0c1fee17e91899dce883bcf1dde6860d8b8954925bd592014865185ac7fd86b4"
    "04189baaea684a857d98ed4b3ea0c2a7f8cdf3d86825"
)

KEYSTREAM = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30,
    0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31,
    0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
])

COOKIE_POOL = [
    "datadome=y23Z3X17pgkMHEt5zY8dqxC6BIf7WJMgC0RXNbqifHT7t9zajKe_hegFb1Ie9_7JixXpz7FRGVodOn~mWPk_NrqIIhUOXDYqKOahzoRQcyEy77GWEMcdA9_MqPJeM5qv",
    "datadome=oYpIhVco_RFvLHe_T9KFd5wuY0gcQuNfrlt4rHJY5QOkwv4TGt8gPMK32MbHuBdzJyfXnXlfzNZT_2tHr2kys8AMYT2~T71QP1S78_7Pdx4JLOXdSrflPT6cOX2vsyJh",
    "datadome=xJ8LmPnQvRtYbKc2dWfGhS4eZa9iUjM3oXpN6qT1vR7yL5kC8mB0nD4fH2gE6aJ",
]

# ==================== REGION ROUTING ====================
REGION_URLS = {
    "IND": {"server": "https://loginbp.ppmainecoonghj.com/", "fallback_server": "https://loginbp.ppmainecoonghj.com/",
            "client": "https://clientbp.freefireind.in/", "fallback_client": "https://clientbp.freefireind.in/"},
    "AMERICA": {"server": "https://loginbp.ppmainecoonghj.com/", "fallback_server": "https://loginbp.ppmainecoonghj.com/",
                "client": "https://client.us.freefiremobile.com/", "fallback_client": "https://client.us.freefiremobile.com/"},
    "OTHERS": {"server": "https://loginbp.ppmainecoonghj.com/", "fallback_server": "https://loginbp.ppmainecoonghj.com/",
               "client": "https://clientbp.ppmainecoonghj.com/", "fallback_client": "https://clientbp.ppmainecoonghj.com/"},
}
AMERICA_REGIONS = {"AMERICA", "US", "USA", "NA", "BR", "SAC", "CA", "MX", "LATAM"}
LOGIN_REGION_OVERRIDES = {"BR": "SAC"}
_CHOOSE_ALIASES = {"USA": "US", "NA": "US", "EUROPE": "EU", "CIS": "RU"}
ALL_SERVERS = ["IND", "BR", "USA", "ID", "TH", "VN", "ME", "SG", "PK", "BD", "EUROPE", "RU", "NA", "SAC", "TW"]
SPOOF_IP_HEADERS = str(os.environ.get("SPOOF_IP_HEADERS", "1")).strip().lower() not in ("0", "false", "no", "off")

REGION_IP_CIDRS = {
    "IND": ["27.56.0.0/13", "49.32.0.0/11", "106.51.0.0/16", "117.192.0.0/12", "182.64.0.0/11"],
    "BD": ["27.147.128.0/17", "37.111.192.0/19", "114.130.0.0/17", "115.127.0.0/17"],
    "ID": ["36.64.0.0/11", "101.255.0.0/16", "114.120.0.0/13", "180.240.0.0/12"],
    "TH": ["1.46.0.0/15", "27.55.0.0/16", "49.228.0.0/15", "171.96.0.0/13"],
    "VN": ["1.52.0.0/14", "14.160.0.0/11", "27.64.0.0/12", "113.160.0.0/12"],
    "PK": ["39.32.0.0/11", "111.68.96.0/19", "182.176.0.0/12"],
    "ME": ["2.88.0.0/13", "5.100.0.0/14", "37.104.0.0/13", "94.200.0.0/13"],
    "BR": ["177.0.0.0/13", "186.192.0.0/12", "189.0.0.0/11", "200.96.0.0/12"],
    "EUROPE": ["2.16.0.0/12", "5.144.0.0/14", "62.0.0.0/12", "80.0.0.0/11"],
    "RU": ["2.92.0.0/14", "5.136.0.0/13", "31.128.0.0/12"],
    "NA": ["3.0.0.0/9", "8.0.0.0/12", "24.0.0.0/10"],
    "US": ["3.0.0.0/9", "8.0.0.0/12", "24.0.0.0/10"],
    "SAC": ["186.0.0.0/10", "190.0.0.0/11", "200.0.0.0/11"],
    "TW": ["1.160.0.0/12", "36.224.0.0/12", "114.24.0.0/12"],
    "SG": ["116.12.0.0/14", "118.189.0.0/16", "119.56.0.0/16"],
}


def region_group(region):
    reg = str(region or "").upper()
    if reg in ("IND", "IN"): return "IND"
    if reg in AMERICA_REGIONS: return "AMERICA"
    return "OTHERS"


def region_urls(region): return REGION_URLS[region_group(region)]
def region_server(region): return region_urls(region)["server"].rstrip("/")
def region_client(region): return region_urls(region)["client"].rstrip("/")


def region_client_ip(region):
    reg = str(region or "IND").upper()
    cidrs = REGION_IP_CIDRS.get(reg) or REGION_IP_CIDRS["IND"]
    try:
        net = ipaddress.ip_network(random.choice(cidrs), strict=False)
        total = 2 ** (32 - net.prefixlen)
        if total <= 2: return str(net.network_address)
        return str(net.network_address + random.randint(1, total - 2))
    except Exception:
        return "27.59.76.116"


def apply_ip_headers(headers, client_ip):
    if not client_ip or not SPOOF_IP_HEADERS: return headers
    headers["X-Forwarded-For"] = client_ip
    headers["X-Real-IP"] = client_ip
    headers["Client-IP"] = client_ip
    return headers


# ==================== PACING ====================
_REG_GATE_LOCK = threading.Lock()
_REG_LAST_TS = 0.0
_REG_MIN_GAP = 0.8
_THROTTLE_N = 0
_THROTTLE_LOCK = threading.Lock()
_WORKING_LOGIN_PROFILE = {}
_PROFILE_LOCK = threading.Lock()


def _register_gate():
    global _REG_LAST_TS
    while True:
        with _REG_GATE_LOCK:
            now = time.time()
            wait = _REG_LAST_TS + _REG_MIN_GAP - now
            if wait <= 0:
                _REG_LAST_TS = now; return
        time.sleep(min(wait, 0.2))


def _throttle_pause(err):
    global _THROTTLE_N
    txt = str(err)
    if "429" not in txt and "rate limited" not in txt.lower(): return 0.0
    with _THROTTLE_LOCK:
        _THROTTLE_N += 1; n = _THROTTLE_N
    return min(2.0 * (2 ** (n - 1)), 10.0)


def _throttle_clear():
    global _THROTTLE_N
    with _THROTTLE_LOCK: _THROTTLE_N = 0


# ==================== CRYPTO & PROTOBUF ====================
def sign(payload): return hmac.new(API_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()


def aes_encrypt(plain, key=None, iv=None):
    return AES.new(key or REGISTER_AES_KEY, AES.MODE_CBC, iv or REGISTER_AES_IV).encrypt(pad(plain, AES.block_size))


def encode_varint(n):
    if n < 0: n &= (1 << 64) - 1
    res = bytearray()
    while True:
        b = n & 0x7F; n >>= 7
        if n: res.append(b | 0x80)
        else: res.append(b); break
    return bytes(res)


def decode_varint(data, offset):
    result = 0; shift = 0
    while offset < len(data):
        b = data[offset]; offset += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80): return result, offset
        shift += 7
        if shift > 64: return None, offset
    return None, offset


def create_proto(fields):
    buf = bytearray()
    for fn in sorted(int(k) for k in fields.keys()):
        value = fields[fn] if fn in fields else fields.get(str(fn))
        if value is None: continue
        if isinstance(value, dict) and not value: continue
        if isinstance(value, bool):
            buf.extend(encode_varint((fn << 3) | 0)); buf.extend(encode_varint(int(value)))
        elif isinstance(value, int):
            buf.extend(encode_varint((fn << 3) | 0)); buf.extend(encode_varint(value))
        elif isinstance(value, str):
            enc = value.encode("utf-8")
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(enc))); buf.extend(enc)
        elif isinstance(value, (bytes, bytearray)):
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(value))); buf.extend(value)
        elif isinstance(value, dict):
            sub = create_proto(value)
            buf.extend(encode_varint((fn << 3) | 2)); buf.extend(encode_varint(len(sub))); buf.extend(sub)
    return bytes(buf)


def _xor_open_id(open_id):
    b = open_id.encode("utf-8")
    return bytes(x ^ KEYSTREAM[i % len(KEYSTREAM)] for i, x in enumerate(b))


field14 = _xor_open_id


def _read_varint(data, pos):
    result = 0; shift = 0
    while pos < len(data):
        bv = data[pos]; pos += 1
        result |= (bv & 0x7F) << shift
        if not (bv & 0x80): break
        shift += 7
    return result, pos


def _parse_proto_try(raw):
    if not raw: return None
    out = {}; pos = 0; seen = 0
    try:
        while pos < len(raw):
            tag, pos = _read_varint(raw, pos)
            if tag == 0: return None
            fn, wt = tag >> 3, tag & 7
            if fn == 0 or fn > 536870911: return None
            if wt == 0:
                v, pos = _read_varint(raw, pos); out[fn] = v
            elif wt == 2:
                ln, pos = _read_varint(raw, pos)
                if pos + ln > len(raw): return None
                val = raw[pos:pos + ln]; pos += ln
                nested = _parse_proto_try(val)
                if nested: out[fn] = nested
                else:
                    try: out[fn] = val.decode("utf-8")
                    except Exception: out[fn] = val.hex()
            elif wt == 5:
                if pos + 4 > len(raw): return None
                out[fn] = raw[pos:pos + 4].hex(); pos += 4
            elif wt == 1:
                if pos + 8 > len(raw): return None
                out[fn] = raw[pos:pos + 8].hex(); pos += 8
            else: return None
            seen += 1
        return out if seen else None
    except Exception:
        return None


def _aes_decrypt(d, key=None, iv=None):
    if not d or len(d) % 16 != 0: return d
    try:
        raw = AES.new(key or REGISTER_AES_KEY, AES.MODE_CBC, iv or REGISTER_AES_IV).decrypt(d)
        try: return unpad(raw, AES.block_size)
        except ValueError: return raw
    except Exception: return d


def decode_response_proto(raw):
    if not raw: return None
    for off in (0, 64, 65, 48, 32, 16, 8, 4):
        if off >= len(raw): continue
        cand = _parse_proto_try(raw[off:])
        if cand: return cand
    for k, v in ((REGISTER_AES_KEY, REGISTER_AES_IV), (DEFAULT_AES_KEY, DEFAULT_AES_IV)):
        dec = _aes_decrypt(raw, k, v)
        if dec != raw:
            for off in (0, 64, 48, 32):
                if off >= len(dec): continue
                cand = _parse_proto_try(dec[off:])
                if cand: return cand
    return None


# ==================== 64-CHAR UPPERCASE HEX PASSWORD ====================
def generate_64hex_password():
    return "".join(random.choice("0123456789ABCDEF") for _ in range(64))


def generate_random_name(prefix="STAR"):
    clean_pfx = (prefix or "STAR").strip().rstrip("_")
    chars = string.ascii_uppercase + string.digits
    return f"{clean_pfx}_{''.join(random.choices(chars, k=5))}"


def _lang_for(region): return Config.REGION_LANG.get(str(region or "BD").upper(), "en")


def ua(region="BD"):
    reg = str(region or "BD").upper(); lang = _lang_for(reg)
    model = random.choice(MIDX_MODELS)
    ver = random.choice(["11", "12", "13", "14"])
    return f"GarenaMSDK/4.0.44({model} ;Android {ver};{lang};{reg};app {APP_VERSION} {CLIENT_VERSION_CODE};)"


def _make_session(proxy: Optional[str] = None):
    s = requests.Session()
    s.verify = False
    if proxy:
        s.proxies.update({"http": proxy, "https": proxy})
    return s


def _clean_base_url(url):
    base = str(url or "").strip().rstrip("/")
    for suffix in ("/MajorLogin", "/GetLoginData", "/ChooseNewbieChoice", "/MajorRegister", "/ChooseRegion"):
        if base.endswith(suffix): base = base[:-len(suffix)]; break
    if base and "://" not in base: base = f"https://{base}"
    return base


def _save_device_entry(uid_key, device_id, client_ip, dev_tuple=None):
    model, sys_sw, gpu_r, gpu_v = dev_tuple or random.choice(DEVICES)
    brand = model.split()[0] if model else "Xiaomi"
    with _FILE_LOCK:
        try:
            devs = {}
            if os.path.exists(DEVICES_FILE):
                with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    if isinstance(d, dict): devs = d
            devs[str(uid_key)] = {"unique_device_id": device_id, "client_ip": client_ip,
                                  "brand": brand, "model": model, "gpu_renderer": gpu_r,
                                  "gpu_version": gpu_v, "system_software": sys_sw}
            tmp = DEVICES_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f: json.dump(devs, f, indent=2)
            os.replace(tmp, DEVICES_FILE)
        except Exception: pass


# ==================== SAVE LOGIC (with REGION field) ====================
def _region_file(base_dir, region, prefix="Accounts"):
    return os.path.join(base_dir, f"{prefix}-{str(region or 'BD').upper()}.json")


def save_account_split(data):
    region = str(data.get("region") or "BD").upper()
    acc_path = _region_file(ACCOUNTS_DIR, region, "Accounts")
    eqp_path = _region_file(EQUIPPED_DIR, region, "Equipped")

    acc_record = {
        "uid": str(data.get("uid")),
        "password": data.get("password"),
        "account_id": str(data.get("account_id")),
        "nickname": data.get("nickname") or data.get("name"),
        "region": region,
        "created_at": data.get("created_at") or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    eqp_record = dict(data); eqp_record["region"] = region

    with _FILE_LOCK:
        for path, rec, key in ((acc_path, acc_record, "uid"), (eqp_path, eqp_record, "uid")):
            existing = []
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        c = json.load(f)
                        if isinstance(c, list): existing = c
                except Exception: existing = []
            replaced = False
            for i, e in enumerate(existing):
                if str(e.get(key)) == str(rec.get(key)):
                    existing[i] = rec; replaced = True; break
            if not replaced: existing.append(rec)
            try:
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(existing, f, indent=2, ensure_ascii=False)
                os.replace(tmp, path)
            except Exception: pass


# ==================== OB56 MAJORLOGIN PROFILES ====================
def _build_login_fields_for_profile(profile, open_id, auth_token, lang, region, client_ip, device_id, login_data=False):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    reg = str(region or "BD").upper()

    if profile == "max_profile":
        fields = {
            3: now, 4: "free fire", 5: 1, 7: "2.133.21",
            8: "Android OS 10 / API-29 (QP1A.190711.020/1617006012)",
            9: "Handheld", 10: "Vi India", 11: "WIFI", 12: 1600, 13: 720, 14: "320",
            15: "ARM64 FP ASIMD AES | 2301 | 8", 16: 2799,
            17: "PowerVR Rogue GE8320", 18: "OpenGL ES 3.2 build 1.11@5425693",
            19: f"Google|{uuid.uuid4()}", 20: client_ip or "27.59.76.116",
            21: lang or "en", 22: str(open_id), 23: "4", 24: "Handheld",
            25: "realme RMX2189", 26: reg, 29: str(auth_token), 30: 1,
            41: "Vi India", 42: "WIFI", 57: "1ac4b80ecf0478a44203bf8fac6120f5",
            60: 19799, 61: 398, 62: 5056, 64: 630, 65: 19999, 66: 398, 67: 19799, 73: 1,
            74: "/data/app/com.dts.freefiremax-wM_nCGkPxQvCg13Ysj9JlQ==/lib/arm64", 76: 2,
            77: "38f4751a330688ab124c2c804cec90a5|/data/app/com.dts.freefiremax-wM_nCGkPxQvCg13Ysj9JlQ==/base.apk",
            78: 2, 79: 2, 81: "64", 83: "2019118527", 85: 3, 86: "OpenGLES3", 87: 3071,
            88: 4, 92: 26920, 93: "android_max",
            94: "KqsHT6NSaJMIoBpF19ueWylT2LLilQWlyDB5nQyQ2jsLu3lEd8JXKTxMx65YpoRiQkxpKiSBnUtmwpxCc5vDg6wfBGbnRWlykj7m2+kr9/ErkBD9",
            95: 111207, 96: '{"cur_rate":null,"support_etc2":true}', 97: 1,
            99: "0" if login_data else "4", 100: "4", 104: 13135, 105: 1,
            106: "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|b6756df94c9ff39b46f783f0998378a7",
            107: "1.ba9dc3de1bf701c3",
        }
        if login_data: fields[90] = "New Delhi"; fields[91] = "DL"
        return aes_encrypt(create_proto(fields), REGISTER_AES_KEY, REGISTER_AES_IV)

    if profile == "v3_th":
        fields = {
            3: now, 4: "free fire", 5: 1, 7: "1.132.21",
            8: "Android OS 10 / API-29 (QKQ1.190910.002/V12.5.3.0.QFGMIXM)",
            9: "Handheld", 10: "Banglalink", 11: "WIFI", 12: 1625, 13: 750, 14: "480",
            15: "ARM64 FP ASIMD AES | 2208 | 8", 16: 3736,
            17: "Adreno (TM) 512",
            18: "OpenGL ES 3.2 V@415.0 (GIT@389f9e1, I4b4012dc33, 1605186217) (Date:11/12/20)",
            19: device_id, 20: client_ip or "103.123.168.247", 21: "en", 22: str(open_id),
            23: "4", 24: "Handheld", 25: "Xiaomi Redmi Note 7", 26: reg, 29: str(auth_token),
            30: 1, 41: "Banglalink", 42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf",
            60: 51013, 61: 5607, 62: 3471, 63: 10, 64: 5751, 65: 51013, 66: 5751, 67: 51013, 73: 2,
            74: "/data/app/com.dts.freefireth-nEgDZj5QvYYPnCotpnFl8A==/lib/arm64", 76: 1,
            77: "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-nEgDZj5QvYYPnCotpnFl8A==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121489", 86: "OpenGLES2", 87: 3071, 88: 4, 92: 8643,
            93: "android",
            94: "KqsHT0ON/tZL2/nZlhh0IpPba+i/fp/yRzmQMPDHXf3mvkLFBQrsme6WHtOLXga9MRCt7wXdiOEuyfWvj0kHjjpmth0=",
            95: 1111107, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1, 98: 1,
            99: "0" if login_data else "4", 100: "4", 102: bytes.fromhex("165d4d15560a0f0537"),
            104: 2910, 105: 1,
            106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
            107: "1.d730388340c30660", 108: FIELD_108,
        }
        if login_data: fields[90] = "Oran"; fields[91] = "31"; fields[103] = 1
        return aes_encrypt(create_proto(fields), REGISTER_AES_KEY, REGISTER_AES_IV)

    if profile == "v2_th":
        fields = {
            3: now, 4: "free fire", 5: 1, 7: "1.135.2",
            8: "Android OS 9 / API-28 (PQ3A.190605.07291804/3793265)",
            9: "Handheld", 10: "Grameenphone", 11: "WIFI", 12: 1334, 13: 750, 14: "240",
            15: "x86-64 SSE3 SSE4.1 SSE4.2 AVX | 2865 | 6", 16: 3003,
            17: "Adreno (TM) 750", 18: "OpenGL ES 3.1 v1", 19: f"Google|{uuid.uuid4()}",
            20: client_ip or "127.0.0.1", 21: "en", 22: str(open_id), 23: "4", 24: "Handheld",
            25: "Honor PGT-AN10", 26: reg, 29: str(auth_token), 30: 1, 41: "Grameenphone",
            42: "WIFI", 57: "7428b253defc164018c604a1ebbfebdf", 60: 52692, 61: 47931, 62: 2519,
            63: 726, 64: 24262, 65: 28234, 66: 50255, 67: 52692, 73: 2,
            74: "/data/app/com.dts.freefireth-VPWGe-4P0G_LGL5yj69Irw==/lib/arm64", 76: 1,
            77: "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-VPWGe-4P0G_LGL5yj69Irw==/base.apk",
            78: 3, 79: 2, 81: "64", 83: "2019121489", 85: 3, 86: "OpenGLES2", 87: 4095, 88: 4,
            92: 14785, 93: "android",
            94: "KqsHTxvCCrOkHI486SLJ8ykx7WNQBWhjELz2pcN2nc5mjG3DjK/bqKDt/GtxSvHwh9k2rre5VTnCP7gQoNJI3xwWxy4=",
            95: 1111107, 96: '{"cur_rate":[60,45,30],"support_etc2":false}', 97: 1, 98: 1,
            99: "0" if login_data else "4", 100: "4",
            102: b"D\x01B\x15\x02ZYT\x19P^A_UC_\x11<\n\x03[\\\f)]_\"X\x04Ya\b\x046",
            104: 9164, 105: 1,
            106: "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685",
            107: "1.ca0297f5195a4bdf", 108: FIELD_108,
        }
        if login_data: fields[90] = "Oran"; fields[91] = "31"; fields[103] = 1
        return aes_encrypt(create_proto(fields), REGISTER_AES_KEY, REGISTER_AES_IV)
    return None


# ==================== REGISTRATION & LOGIN ====================
REG_HEADERS = {"Connection": "Keep-Alive", "Accept": "application/json", "Accept-Encoding": "gzip",
               "Content-Type": "application/json; charset=utf-8", "Host": "100067.connect.garena.com"}
MAJOR_HEADERS = {"User-Agent": Config.UNITY_UA, "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
                 "X-GA-SV": "1789535859", "Authorization": "Bearer ", "X-GA": "v1 1",
                 "ReleaseVersion": RELEASE_VERSION, "Content-Type": "application/x-www-form-urlencoded",
                 "X-Unity-Version": UNITY_VERSION}


def _oauth_post(session, path, headers, data, proxy=None):
    last_exc = None
    for base in (Config.API_BASE, Config.API_FALLBACK_BASE):
        try:
            h = dict(headers); h["Host"] = base.split("//", 1)[-1].split("/", 1)[0]
            return session.post(f"{base}{path}", headers=h, data=data, timeout=REQ_TIMEOUT, verify=False)
        except Exception as e:
            last_exc = e; time.sleep(0.15)
    if proxy:
        PROXY_MANAGER.mark_dead(proxy)
    raise last_exc


def _register_global_direct(reg, password, name):
    reg = str(reg or "BD").upper()
    ip_reg = LOGIN_REGION_OVERRIDES.get(reg, reg)
    lang = _lang_for(ip_reg); client_ip = region_client_ip(ip_reg)
    _register_gate()
    proxy = PROXY_MANAGER.get_proxy()
    session = _make_session(proxy)
    try:
        reg_payload = json.dumps({"app_id": APP_ID, "client_type": 2, "password": password, "source": 2}, separators=(",", ":"))
        h = dict(REG_HEADERS); h["User-Agent"] = ua(ip_reg); h["Cookie"] = random.choice(COOKIE_POOL)
        h["Authorization"] = f"Signature {sign(reg_payload)}"; apply_ip_headers(h, client_ip)
        r = _oauth_post(session, "/api/v2/oauth/guest:register", h, reg_payload, proxy=proxy)
        if r.status_code == 429: time.sleep(1.0); raise RuntimeError("rate limited (429)")
        if r.status_code != 200: raise RuntimeError(f"guest:register HTTP {r.status_code}")
        j = r.json()
        if j.get("code") != 0: raise RuntimeError(f"guest:register api_{j.get('code')}")
        uid = str(j["data"]["uid"])

        time.sleep(random.uniform(0.08, 0.2))

        hx = "0123456789abcdef"
        device_id = ("02-" + "".join(random.choice(hx) for _ in range(8)) + "-" +
                     "".join(random.choice(hx) for _ in range(4)) + "-" +
                     "".join(random.choice(hx) for _ in range(4)) + "-" +
                     "".join(random.choice(hx) for _ in range(4)) + "-" +
                     "".join(random.choice(hx) for _ in range(12)))
        tok_payload = json.dumps({"client_id": APP_ID, "client_secret": API_KEY, "client_type": 2,
                                  "device_id": device_id, "password": password, "response_type": "token",
                                  "uid": int(uid)}, separators=(",", ":"))
        th = dict(h); th["Authorization"] = f"Signature {sign(tok_payload)}"; th["Cookie"] = random.choice(COOKIE_POOL)
        apply_ip_headers(th, client_ip)
        r = _oauth_post(session, "/api/v2/oauth/guest/token:grant", th, tok_payload, proxy=proxy)
        if r.status_code != 200: raise RuntimeError(f"token:grant HTTP {r.status_code}")
        j = r.json()
        if j.get("code") != 0: raise RuntimeError(f"token:grant api_{j.get('code')}")
        access_token = j["data"]["access_token"]; open_id = j["data"]["open_id"]

        time.sleep(random.uniform(0.08, 0.2))

        proto = create_proto({1: name, 2: access_token, 3: open_id, 4: device_id,
                              5: 102000007, 6: 4, 7: 1, 9: "guest", 13: 1,
                              14: field14(open_id), 15: lang, 16: 1, 22: FIELD_22})

        reg_servers = []
        for s_url in (region_server(ip_reg), region_urls(ip_reg).get("fallback_server", "").rstrip("/")):
            if s_url and s_url not in reg_servers: reg_servers.append(s_url)

        r = None; used_mbase = reg_servers[0]; last_reg_err = "MajorRegister failed"
        for mbase in reg_servers:
            mh = dict(MAJOR_HEADERS); mh["Host"] = mbase.split("//", 1)[-1].split("/", 1)[0]
            mh["X-GA-SV"] = str(int(time.time())); mh["Content-Type"] = "application/octet-stream"
            mh["Authorization"] = f"Bearer {access_token}"; apply_ip_headers(mh, client_ip)
            try:
                resp_try = session.post(f"{mbase}/MajorRegister", headers=mh,
                                        data=aes_encrypt(proto, REGISTER_AES_KEY, REGISTER_AES_IV),
                                        timeout=REQ_TIMEOUT, verify=False)
                if resp_try.status_code == 200: r = resp_try; used_mbase = mbase; break
                body_text = (resp_try.text or "")[:180]
                if "dirty" in body_text.lower(): raise RuntimeError("dirty nickname rejected")
                last_reg_err = f"MajorRegister[{mbase}] HTTP {resp_try.status_code}: {body_text}"
            except RuntimeError: raise
            except Exception as e:
                last_reg_err = f"MajorRegister[{mbase}] exc: {e}"
                if proxy: PROXY_MANAGER.mark_dead(proxy)

        if r is None: raise RuntimeError(last_reg_err)

        assigned = None; reg_acc_id = None; resp = r.content or b""
        parsed_r1 = decode_response_proto(resp)
        if isinstance(parsed_r1, dict):
            if parsed_r1.get(3) and str(parsed_r1.get(3)).isdigit(): reg_acc_id = str(parsed_r1[3])
            if isinstance(parsed_r1.get(9), str) and parsed_r1.get(9): assigned = parsed_r1[9]
        if not assigned and resp[:1] == b"\x4a" and len(resp) >= 2:
            n = resp[1]; assigned = resp[2:2 + n].decode("utf-8", "replace")

        if assigned:
            proto2 = create_proto({1: assigned, 2: access_token, 3: open_id, 4: device_id,
                                   5: 102000007, 6: 4, 7: 1, 9: "guest", 13: 1,
                                   14: field14(open_id), 15: lang, 16: 1, 22: FIELD_22})
            mh = dict(MAJOR_HEADERS); mh["Host"] = used_mbase.split("//", 1)[-1].split("/", 1)[0]
            mh["X-GA-SV"] = str(int(time.time())); mh["Content-Type"] = "application/octet-stream"
            mh["Authorization"] = f"Bearer {access_token}"; apply_ip_headers(mh, client_ip)
            r2 = session.post(f"{used_mbase}/MajorRegister", headers=mh,
                              data=aes_encrypt(proto2, REGISTER_AES_KEY, REGISTER_AES_IV),
                              timeout=REQ_TIMEOUT, verify=False)
            if r2.status_code != 200: raise RuntimeError(f"MajorRegister confirm HTTP {r2.status_code}")
            parsed_r2 = decode_response_proto(r2.content or b"")
            if isinstance(parsed_r2, dict) and parsed_r2.get(3) and str(parsed_r2.get(3)).isdigit():
                reg_acc_id = str(parsed_r2[3])

        if reg_acc_id:
            try:
                nc_body = aes_encrypt(create_proto({1: int(reg_acc_id), 2: 1, 3: 3}), REGISTER_AES_KEY, REGISTER_AES_IV)
                nch = dict(MAJOR_HEADERS); nch["Host"] = used_mbase.split("//", 1)[-1].split("/", 1)[0]
                nch["X-GA-SV"] = str(int(time.time())); apply_ip_headers(nch, client_ip)
                session.post(f"{used_mbase}/ChooseNewbieChoice", headers=nch, data=nc_body, timeout=REQ_TIMEOUT, verify=False)
            except Exception: pass

        return uid, device_id, (assigned or name), reg_acc_id, used_mbase, access_token, open_id, proxy
    finally:
        try: session.close()
        except Exception: pass


def _parse_majorlogin_body(body):
    if not body or len(body) < 20: raise RuntimeError("MajorLogin empty body")
    token = None; parsed = None
    candidates = [_aes_decrypt(body, REGISTER_AES_KEY, REGISTER_AES_IV),
                  _aes_decrypt(body, DEFAULT_AES_KEY, DEFAULT_AES_IV)]
    if len(body) > 64: candidates.append(body[64:])
    candidates.append(body)
    for off in (48, 32, 16, 8):
        if len(body) > off: candidates.append(body[off:])
    for buf in candidates:
        if not buf: continue
        p = _parse_proto_try(buf)
        if isinstance(p, dict):
            cand = p.get(8)
            if isinstance(cand, str) and cand.startswith("eyJ") and cand.count(".") == 2:
                token = cand; parsed = p; break
    if not token:
        m = re.search(rb"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", body)
        if not m: raise RuntimeError("MajorLogin: no JWT in response")
        token = m.group(0).decode("utf-8", errors="ignore")
    try:
        pb = token.split(".")[1]; pad_ = "=" * (4 - len(pb) % 4)
        dj = json.loads(base64.urlsafe_b64decode(pb + pad_))
    except Exception: raise RuntimeError("JWT decode failed")
    acc_id = dj.get("account_id") or dj.get("external_id") or dj.get("uid")
    if not acc_id: raise RuntimeError("MajorLogin: no account_id")
    lock = str(dj.get("lock_region") or dj.get("noti_region") or "")
    server_url = ""; server_time = int(time.time())
    if isinstance(parsed, dict):
        u = parsed.get(10)
        if isinstance(u, str) and u: server_url = u
        st = parsed.get(21)
        if st and str(st).isdigit(): server_time = int(st)
    return {"account_id": str(acc_id), "lock_region": lock, "jwt": token,
            "server_url": server_url, "server_time": server_time}


def _post_majorlogin(session, access_token, open_id, lang, reg, client_ip, device_id, preferred_mbase=None, proxy=None):
    login_reg = LOGIN_REGION_OVERRIDES.get(reg, reg)
    login_lang = _lang_for(login_reg) if login_reg != reg else lang
    grp = region_group(reg)
    with _PROFILE_LOCK: cached = _WORKING_LOGIN_PROFILE.get(grp)
    default_order = ["max_profile", "v3_th", "v2_th"] if grp == "IND" else ["v3_th", "v2_th", "max_profile"]
    order = ([cached] + [p for p in default_order if p != cached]) if cached in default_order else default_order
    servers = []
    for s_url in (preferred_mbase, region_server(reg), region_urls(reg).get("fallback_server", "").rstrip("/")):
        if s_url and s_url not in servers: servers.append(s_url)
    last_err = "MajorLogin failed"
    for mbase in servers:
        for prof in order:
            body = _build_login_fields_for_profile(prof, open_id, access_token, login_lang, login_reg,
                                                   client_ip, device_id, login_data=False)
            if not body: continue
            mh = dict(MAJOR_HEADERS); mh["Host"] = mbase.split("//", 1)[-1].split("/", 1)[0]
            mh["X-GA-SV"] = str(int(time.time())); apply_ip_headers(mh, client_ip)
            try:
                r = session.post(f"{mbase}/MajorLogin", headers=mh, data=body, timeout=REQ_TIMEOUT, verify=False)
            except Exception as e:
                last_err = f"MajorLogin[{prof}@{mbase}] exc: {e}"
                if proxy: PROXY_MANAGER.mark_dead(proxy)
                continue
            if r.status_code == 200:
                info = _parse_majorlogin_body(r.content)
                with _PROFILE_LOCK: _WORKING_LOGIN_PROFILE[grp] = prof
                return info, prof, mbase
            txt = (r.text or "")[:140]
            last_err = f"MajorLogin[{prof}@{mbase}] HTTP {r.status_code}: {txt}"
    raise RuntimeError(last_err)


def _post_choose_region(session, jwt, region, client_ip, mbase=None):
    region = str(region or "ID").upper(); reg = _CHOOSE_ALIASES.get(region, region)
    cbase = (mbase or region_server(region)).rstrip("/")
    body = aes_encrypt(create_proto({1: reg}), REGISTER_AES_KEY, REGISTER_AES_IV)
    h = {"Host": cbase.split("//", 1)[-1].split("/", 1)[0], "User-Agent": Config.UNITY_UA,
         "Connection": "Keep-Alive", "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
         "Content-Type": "application/x-www-form-urlencoded", "Authorization": f"Bearer {jwt}",
         "X-Unity-Version": UNITY_VERSION, "X-GA": "v1 1", "X-GA-SV": str(int(time.time())),
         "ReleaseVersion": RELEASE_VERSION}
    apply_ip_headers(h, client_ip)
    r = session.post(f"{cbase}/ChooseRegion", data=body, headers=h, timeout=REQ_TIMEOUT, verify=False)
    if r.status_code != 200: raise RuntimeError(f"ChooseRegion HTTP {r.status_code}")
    return True


def _majorlogin_lock(access_token, open_id, lang, reg, device_id, preferred_mbase=None, client_ip=None, bind_region=None, proxy=None):
    active_proxy = proxy or PROXY_MANAGER.get_proxy()
    session = _make_session(active_proxy)
    try:
        login_reg = LOGIN_REGION_OVERRIDES.get(reg, reg)
        client_ip = client_ip or region_client_ip(login_reg)
        info, prof, used_mbase = _post_majorlogin(session, access_token, open_id, lang, reg,
                                                  client_ip, device_id, preferred_mbase=preferred_mbase, proxy=active_proxy)
        if bind_region and (not info.get("lock_region") or info.get("lock_region", "").upper() != bind_region.upper()):
            try:
                _post_choose_region(session, info["jwt"], bind_region, client_ip, mbase=used_mbase)
                time.sleep(0.25)
                info, prof, used_mbase = _post_majorlogin(session, access_token, open_id, lang, reg,
                                                          client_ip, device_id, preferred_mbase=used_mbase, proxy=active_proxy)
            except Exception: pass
        return info, client_ip, prof, active_proxy
    finally:
        try: session.close()
        except Exception: pass


def _post_getlogindata(jwt, open_id, lang, reg, device_id, profile, client_ip=None, server_url=None, proxy=None):
    login_reg = LOGIN_REGION_OVERRIDES.get(reg, reg)
    login_lang = _lang_for(login_reg) if login_reg != reg else lang
    rurls = region_urls(reg); bases = []
    for cand in (_clean_base_url(rurls.get("client", "")), _clean_base_url(server_url or ""),
                 _clean_base_url(rurls.get("fallback_client", ""))):
        if cand and cand not in bases: bases.append(cand)
    body = _build_login_fields_for_profile(profile, open_id, jwt, login_lang, login_reg,
                                           client_ip or region_client_ip(login_reg), device_id, login_data=True) \
        or _build_login_fields_for_profile("v3_th", open_id, jwt, login_lang, login_reg,
                                           client_ip or region_client_ip(login_reg), device_id, login_data=True)
    active_proxy = proxy or PROXY_MANAGER.get_proxy()
    session = _make_session(active_proxy); last_err = "GetLoginData failed"
    try:
        for cbase in bases:
            gh = {"Host": cbase.replace("https://", "").replace("http://", "").split("/")[0],
                  "User-Agent": Config.EQUIP_UA, "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
                  "Authorization": f"Bearer {jwt}", "X-GA": "v1 1", "X-GA-SV": str(int(time.time())),
                  "ReleaseVersion": RELEASE_VERSION, "Content-Type": "application/octet-stream",
                  "X-Unity-Version": Config.EQUIP_UNITY_VERSION}
            apply_ip_headers(gh, client_ip or region_client_ip(login_reg))
            try:
                r = session.post(f"{cbase}/GetLoginData", headers=gh, data=body, timeout=REQ_TIMEOUT, verify=False)
            except Exception as e:
                last_err = f"GetLoginData[{cbase}] exc: {e}"
                if active_proxy: PROXY_MANAGER.mark_dead(active_proxy)
                continue
            if r.status_code == 200 and len(r.content) >= 20:
                dec = decode_response_proto(r.content) or {}
                return {"ok": True, "base_used": cbase, "size": len(r.content),
                        "account_id": str(dec.get(1)) if dec.get(1) else None,
                        "nickname": str(dec.get(4)) if dec.get(4) else None,
                        "level": int(dec.get(6)) if str(dec.get(6, "")).isdigit() else 2,
                        "exp": int(dec.get(7)) if str(dec.get(7, "")).isdigit() else 48}
            last_err = f"GetLoginData[{cbase}] HTTP {r.status_code}"
        raise RuntimeError(last_err)
    finally:
        try: session.close()
        except Exception: pass


# ==================== GARENA CLIENT ====================
class GarenaClient:
    def __init__(self, client_ip=None, proxy=None):
        self.proxy = proxy or PROXY_MANAGER.get_proxy()
        self.session = _make_session(self.proxy)
        self.client_ip = client_ip

    def _candidate_bases(self, server_url, region="BD"):
        rurls = region_urls(region); bases = []
        for cand in (_clean_base_url(rurls.get("client", "")), _clean_base_url(server_url or ""),
                     _clean_base_url(rurls.get("fallback_client", ""))):
            if cand and cand not in bases: bases.append(cand)
        return bases or [Config.EQUIP_CBP_URL]

    def client_call(self, endpoint, payload, jwt, server_url):
        base = _clean_base_url(server_url)
        if not base: return 0, b""
        path = endpoint if endpoint.startswith("/") else f"/{endpoint}"
        url = f"{base}{path}"
        host = base.replace("https://", "").replace("http://", "").split("/")[0]
        headers = {"Host": host, "User-Agent": Config.EQUIP_UA, "Accept": "*/*",
                   "Accept-Encoding": "deflate, gzip", "Authorization": f"Bearer {jwt}",
                   "X-GA": "v1 1", "X-GA-SV": str(int(time.time())), "ReleaseVersion": RELEASE_VERSION,
                   "Content-Type": "application/x-www-form-urlencoded",
                   "X-Unity-Version": Config.EQUIP_UNITY_VERSION}
        apply_ip_headers(headers, self.client_ip)
        try:
            r = self.session.post(url, headers=headers, data=payload, verify=False, timeout=REQ_TIMEOUT)
            return r.status_code, r.content
        except Exception:
            if self.proxy:
                PROXY_MANAGER.mark_dead(self.proxy)
                self.proxy = PROXY_MANAGER.get_proxy()
                self.session.close()
                self.session = _make_session(self.proxy)
            return 0, b""

    def post_endpoint(self, endpoint, fields, jwt, server_url, region="BD", retries=2):
        if not jwt: return False, None, 0, b""
        path = endpoint if endpoint.startswith("/") else f"/{endpoint}"
        body = aes_encrypt(create_proto(fields), REGISTER_AES_KEY, REGISTER_AES_IV)
        last_status = 0; last_raw = b""
        for base in self._candidate_bases(server_url, region):
            for attempt in range(1, retries + 1):
                st, raw = self.client_call(path, body, jwt, base)
                last_status, last_raw = st, raw
                if st == 200: return True, decode_response_proto(raw), st, raw
                if attempt < retries: time.sleep(0.15 * attempt)
        return False, None, last_status, last_raw

    def change_bio(self, jwt, server_url, region="BD", bio_text=None):
        target_bio = bio_text if bio_text is not None else Config.BIO_TEXT
        attempts = [target_bio] + [t for t in Config.BIO_FALLBACKS if t != target_bio]
        for text in attempts:
            fields = {5: "", 6: "", 8: str(text), 9: 1, 11: "", 12: "", 16: ""}
            ok, _dec, _st, _raw = self.post_endpoint("/UpdateSocialBasicInfo", fields, jwt, server_url, region=region)
            if ok: return True, str(text)
        return False, ""

    def choose_emote(self, jwt, server_url, region="BD"):
        eid = int(Config.EMOTE_ID)
        ok, _d, _s, _r = self.post_endpoint("/ChooseEmote", {6: {1: 1, 2: eid}}, jwt, server_url, region=region)
        return ok, eid

    def give_account_newbie_roles(self, jwt, server_url, region="BD"):
        ok, _d, _s, _r = self.post_endpoint("/GiveAccountNewbieRoles", {1: Config.NEWBIE_ROLE_ID}, jwt, server_url, region=region)
        return ok

    def claim_avatar_proficiency_award(self, jwt, server_url, region="BD"):
        ok, _d, _s, _r = self.post_endpoint("/ClaimAvatarProficiencyAward",
                                            {1: Config.PROFICIENCY_AVATAR_ID, 2: 1}, jwt, server_url, region=region)
        return ok

    def choose_head_pic(self, jwt, server_url, region="BD"):
        hid = int(Config.AVATAR_ID)
        ok, _d, _s, _r = self.post_endpoint("/ChooseHeadPic", {1: hid}, jwt, server_url, region=region)
        return ok, hid

    def select_preset_loadout(self, jwt, server_url, region="BD"):
        cid = int(Config.CHARACTER_ID)
        fields = {1: {1: cid}, 2: {1: cid, 2: {0: ""}, 3: {88: "c6258a20"}, 4: {0: 0}},
                  6: {1: {1: 1, 2: 101000011, 3: {1: 3, 2: 4106}, 6: "PRESET 1"}}, 11: 1}
        ok, _d, _s, _r = self.post_endpoint("/SelectPresetLoadout", fields, jwt, server_url, region=region)
        return ok, cid

    def claim_fresh_signin_rewards(self, jwt, server_url, region="BD"):
        ok, dec, _s, _r = self.post_endpoint("/ClaimFreshSigninRewards", {1: 1}, jwt, server_url, region=region)
        bag_id = ""
        if ok and isinstance(dec, dict):
            try: bag_id = str(dec[1][1][1])
            except Exception: bag_id = ""
        return ok, bag_id

    def choose_game_bag_show(self, jwt, server_url, bag_id, region="BD"):
        if not bag_id: return False
        ok, _d, _s, _r = self.post_endpoint("/ChooseGameBagShow", {1: str(bag_id)}, jwt, server_url, region=region)
        return ok


# ==================== ACCOUNT CREATOR ====================
def create_guest_account(region="BD", name_prefix="STAR", active_mode=True, bio_text=None, idx=0, total=0):
    reg = str(region or "BD").upper()
    lang = _lang_for(reg)
    password = generate_64hex_password()
    name = generate_random_name(name_prefix or Config.NICK_PREFIX)
    tag = f"#{idx}/{total}" if total else ""

    print_step_live("REGISTER", f"{tag} {reg} | {name} | pass={password[:12]}...")
    uid, device_id, assigned_name, reg_acc_id, used_mbase, access_token, open_id, used_proxy = _register_global_direct(reg, password, name)
    print_step_live("REGISTER", f"{tag} UID={uid} ✓")

    print_step_live("MAJORLOGIN", f"{tag} UID={uid} -> MajorLogin...")
    ml_info, mip, used_prof, used_proxy = _majorlogin_lock(access_token, open_id, lang, reg, device_id,
                                                          preferred_mbase=used_mbase, bind_region=reg, proxy=used_proxy)
    acc_id = ml_info["account_id"] or reg_acc_id or ""
    mjwt = ml_info["jwt"]; lock = ml_info["lock_region"] or reg; client_url = region_client(reg)
    print_step_live("MAJORLOGIN", f"{tag} account_id={acc_id} | lock={lock} | profile={used_prof} ✓")

    _save_device_entry(uid, device_id, mip)
    _save_device_entry(open_id, device_id, mip)

    level = 1; exp = 0; final_nick = assigned_name or name

    if active_mode:
        print_step_live("LOGINDATA", f"{tag} GetLoginData (ID={acc_id})...")
        try:
            ld = _post_getlogindata(mjwt, open_id, lang, reg, device_id, used_prof,
                                    client_ip=mip, server_url=ml_info.get("server_url") or client_url, proxy=used_proxy)
            if ld.get("base_used"): client_url = ld["base_used"]
            if ld.get("account_id"): acc_id = ld["account_id"]
            if ld.get("nickname"): final_nick = ld["nickname"]
            level = ld.get("level", 2); exp = ld.get("exp", 48)
            print_step_live("LOGINDATA", f"{tag} level={level} nick={final_nick} ✓")
        except Exception as e:
            print_step_live("LOGINDATA", f"{tag} note: {str(e)[:80]}")
            level = 2; exp = 48

    print_step_live("BIO", f"{tag} Setting bio...")
    equip_client = GarenaClient(client_ip=mip, proxy=used_proxy)
    try:
        bio_ok, bio_applied = equip_client.change_bio(mjwt, client_url, region=reg, bio_text=bio_text)
        print_step_live("BIO", f"{tag} {'OK' if bio_ok else 'FAILED'}")

        print_step_live("EQUIP", f"{tag} Starting 7-step equip...")
        emote_ok, emote_id = equip_client.choose_emote(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [1/7] Emote {'✓' if emote_ok else '✗'}")
        newbie_ok = equip_client.give_account_newbie_roles(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [2/7] NewbieRole {'✓' if newbie_ok else '✗'}")
        prof_ok = equip_client.claim_avatar_proficiency_award(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [3/7] Proficiency {'✓' if prof_ok else '✗'}")
        avatar_ok, avatar_id = equip_client.choose_head_pic(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [4/7] HeadPic {'✓' if avatar_ok else '✗'}")
        char_ok, char_id = equip_client.select_preset_loadout(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [5/7] Loadout {'✓' if char_ok else '✗'}")
        signin_ok, bag_id = equip_client.claim_fresh_signin_rewards(mjwt, client_url, region=reg)
        print_step_live("EQUIP", f"{tag} [6/7] Signin {'✓' if signin_ok else '✗'}")
        bag_ok = equip_client.choose_game_bag_show(mjwt, client_url, bag_id, region=reg) if bag_id else False
        print_step_live("EQUIP", f"{tag} [7/7] BagShow {'✓' if bag_ok else '✗'}")
        equip_res = {"bio": bio_applied if bio_ok else "", "bio_status": bio_ok,
                     "emote_id": emote_id, "avatar_id": avatar_id, "character_id": char_id,
                     "bag_id": bag_id,
                     "equip_status": {"bio": bio_ok, "emote": emote_ok, "newbie_roles": newbie_ok,
                                      "proficiency_award": prof_ok, "avatar": avatar_ok,
                                      "character": char_ok, "signin_rewards": signin_ok, "bag_show": bag_ok}}
    except Exception as e:
        print_step_live("EQUIP", f"{tag} note: {str(e)[:80]}")
        equip_res = {"bio": "", "bio_status": False, "emote_id": Config.EMOTE_ID,
                     "avatar_id": Config.AVATAR_ID, "character_id": Config.CHARACTER_ID,
                     "bag_id": "", "equip_status": {}}
    finally:
        try: equip_client.session.close()
        except Exception: pass

    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {"provider": BRAND_NAME, "uid": str(uid), "password": password,
            "account_id": str(acc_id), "name": final_nick, "nickname": final_nick,
            "region": reg, "lock_region": lock, "date_created": ts, "created_at": ts,
            "jwt_token": mjwt, "server_url": region_client(reg), "login_url": used_mbase,
            "client_url": region_client(reg), "open_id": open_id,
            "access_token": access_token, "device_id": device_id, "account_ip": mip,
            "proxy_used": used_proxy or "DIRECT",
            "activation": bool(active_mode), "activated": bool(active_mode),
            "status": "ACTIVE" if active_mode else "NON-ACTIVE",
            "level": level, "exp": exp, "bio": equip_res.get("bio", ""),
            "bio_status": equip_res.get("bio_status", False),
            "avatar_id": equip_res.get("avatar_id"), "character_id": equip_res.get("character_id"),
            "emote_id": equip_res.get("emote_id"), "bag_id": equip_res.get("bag_id", ""),
            "equip_status": equip_res.get("equip_status", {})}


# ==================== BATCH GENERATION ====================
def generate_batch(count, region, prefix, workers, active_mode=True, bio_text=None):
    PROXY_MANAGER.ensure_loaded()
    results = []; res_lock = threading.Lock(); start = time.time()

    def _slot(idx, reg):
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                acc = create_guest_account(region=reg, name_prefix=prefix, active_mode=active_mode,
                                           bio_text=bio_text, idx=idx, total=count)
                _throttle_clear(); save_account_split(acc)
                eq = acc.get("equip_status") or {}
                eq_ok = sum(1 for v in eq.values() if v)
                with res_lock:
                    results.append(acc); cur = len(results)
                    print_success_box(acc, cur, count)
                    print(f"{Colors.STEP_B['OK']}  Bio: {'OK' if acc.get('bio_status') else 'NO'} | Equip: {eq_ok}/{len(eq)} | Proxy: {acc.get('proxy_used')} | Bag: {acc.get('bag_id') or '-'}{Colors.RESET}", flush=True)
                return acc
            except Exception as e:
                print_fail_box("?", f"gen #{idx} (try {attempt}/{MAX_RETRIES})", str(e)[:120])
                time.sleep(_throttle_pause(e) or 0.4)
        return None

    targets = [region.upper()] * count
    with ThreadPoolExecutor(max_workers=max(1, min(workers, count))) as pool:
        futs = [pool.submit(_slot, i + 1, reg) for i, reg in enumerate(targets)]
        for _ in as_completed(futs): pass

    elapsed = round(time.time() - start, 2)
    print_summary(len(results), elapsed, ACCOUNTS_DIR)
    return results


# ==================== VIEW SAVED ACCOUNTS ====================
def view_saved_accounts():
    clear_screen(); display_banner()
    cbprint("  📁 VIEW SAVED ACCOUNTS\n", color=Colors.MENU_B)
    found = False; total = 0
    for fname in sorted(os.listdir(ACCOUNTS_DIR)):
        if not fname.startswith("Accounts-") or not fname.endswith(".json"): continue
        path = os.path.join(ACCOUNTS_DIR, fname)
        region = fname.replace("Accounts-", "").replace(".json", "")
        try:
            with open(path, "r", encoding="utf-8") as f: accs = json.load(f)
            if not isinstance(accs, list) or not accs: continue
            found = True; total += len(accs)
            cbprint(f"\n🌍 Region: {region}  ({len(accs)} accounts)", color=Colors.MENU_B)
            cprint("─" * 64, color=Colors.MENU)
            for i, a in enumerate(accs, 1):
                cprint(f"  {i:>3}. UID: {a.get('uid','?')}", color=Colors.MENU)
                cprint(f"       Pass: {a.get('password','?')}", color=Colors.MENU)
                cprint(f"       ID: {a.get('account_id','?')} | Nick: {a.get('nickname','?')}", color=Colors.MENU)
                cprint(f"       Region: {a.get('region','?')} | Created: {a.get('created_at','?')}", color=Colors.MENU)
        except Exception as e:
            print_error(f"Error reading {fname}: {e}")
    if not found: print_warning("No saved accounts found yet.")
    else: cbprint(f"\n📊 TOTAL: {total} accounts", color=Colors.MENU_B)
    print_prompt("\n▶ Press Enter to continue...")


# ==================== GENERATE FLOW ====================
def generate_flow():
    clear_screen(); display_banner()
    PROXY_MANAGER.ensure_loaded()
    cbprint("  🚀 GENERATE NEW ACCOUNTS\n", color=Colors.MENU_B)

    region = print_prompt("🌍 Enter Region (BR/IND/BD/ID/TH/US/ALL):").strip().upper() or "BR"
    nickname = print_prompt("👤 Enter Nickname Prefix (PRINCE):").strip().upper() or "PRINCE"

    while True:
        try:
            count = int(print_prompt("🔢 Enter Count (exact number):").strip())
            if count > 0: break
        except ValueError: pass
        print_error("Invalid count — enter a positive number.")

    while True:
        try:
            workers = int(print_prompt("🧵 Enter Threads (4):").strip() or "4")
            if workers > 0: break
        except ValueError: pass
        print_error("Invalid threads.")

    clear_screen(); display_banner()
    cbprint("  🚀 STARTING GENERATION", color=Colors.MENU_B)
    cprint("─" * 60, color=Colors.MENU)
    cprint(f"  Region:  {region}", color=Colors.MENU)
    cprint(f"  Prefix:  {nickname}", color=Colors.MENU)
    cprint(f"  Count:   {count}", color=Colors.MENU)
    cprint(f"  Threads: {workers}", color=Colors.MENU)
    cprint(f"  Proxies: {PROXY_MANAGER.stats_text}", color=Colors.MENU)
    cprint(f"  Folder:  {STAR_ROOT}", color=Colors.MENU)
    cprint("─" * 60 + "\n", color=Colors.MENU)

    if region == "ALL":
        per = count // len(ALL_SERVERS); rem = count % len(ALL_SERVERS)
        for i, r in enumerate(ALL_SERVERS):
            c = per + (1 if i < rem else 0)
            if c > 0: generate_batch(c, r, nickname, workers)
    else:
        generate_batch(count, region, nickname, workers)

    print_prompt("\n▶ Press Enter to return to menu...")


# ==================== MAIN ====================
def main():
    PROXY_MANAGER.refresh_alive_proxies(workers=60, timeout=4.0, force_reload=True)
    while True:
        clear_screen(); display_banner(); print_menu()
        try:
            ch = print_prompt("🎯 Choose:").strip()
            if ch == "1": generate_flow()
            elif ch == "2": view_saved_accounts()
            elif ch == "3":
                clear_screen(); display_banner()
                PROXY_MANAGER.refresh_alive_proxies(workers=60, timeout=4.0, force_reload=True)
                print_prompt("\n▶ Press Enter to return to menu...")
            elif ch == "0": print_success("Bye!"); sys.exit(0)
            else: print_error("Invalid choice"); time.sleep(1)
        except KeyboardInterrupt:
            print_success("Bye!"); sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print_success("Bye!"); sys.exit(0)
    except Exception as e:
        print_error(f"Fatal: {e}")
        traceback.print_exc()
        sys.exit(1)