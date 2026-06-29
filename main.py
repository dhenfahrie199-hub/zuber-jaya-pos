#!/usr/bin/env python3
# ==============================================
import re
import sys
import subprocess
import time
import curses
import json
import os
import shutil
import tempfile
import traceback
from datetime import datetime, timedelta

# ──────────────────────────────────────────────
# REQUESTS (untuk Cek Kuota XL)
# ──────────────────────────────────────────────
try:
    import requests
    from urllib3.exceptions import InsecureRequestWarning
    requests.packages.urllib3.disable_warnings(InsecureRequestWarning)
except ImportError:
    print("❌ requests belum terinstall. Jalankan: pip install requests")
    sys.exit(1)

# ==============================================
# BAGIAN 1: CEK KUOTA XL — FULL ORIGINAL (TIDAK DIUBAH)
# ==============================================

# ──────────────────────────────────────────────
# KONFIGURASI
# ──────────────────────────────────────────────
API_URL          = "https://apigw.kmsp-store.com/sidompul/v4/cek_kuota"
API_PARAMS_EXTRA = {"isJSON": "true"}

HEADERS = {
    "Authorization": "Basic c2lkb21wdWxhcGk6YXBpZ3drbXNw",
    "X-API-Key"    : "60ef29aa-a648-4668-90ae-20951ef90c55",
    "X-App-Version": "4.0.0",
    "User-Agent"   : "okhttp/4.9.3",
    "Accept"       : "application/json",
}

CFG = {
    "max_retry"    : 5,
    "connect_to"   : 10,
    "read_to"      : 22,
    "retry_base"   : 2.0,
    "retry_mult"   : 2.0,
    "retry_max"    : 12.0,
    "base_delay"   : 1.9,
    "max_delay"    : 7.0,
    "streak_inc"   : 0.5,
    "rate_limit_w" : 8,
}

# ──────────────────────────────────────────────
# GLOBAL STATE
# ──────────────────────────────────────────────
_error_streak = 0
CURRENT_MODE = "xcp"

# ──────────────────────────────────────────────
# SESSION & UTILITIES
# ──────────────────────────────────────────────
def _new_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(HEADERS)
    s.verify = False
    return s

_session = _new_session()

_DATE_CACHE: dict = {}

def _safe(v, default="-") -> str:
    if v is None: return default
    s = str(v).strip()
    return s if s else default

def _fmt_date(v) -> str:
    if not v or v == "-": return "-"
    key = str(v)
    if key in _DATE_CACHE: return _DATE_CACHE[key]
    try: result = datetime.strptime(key.split("T")[0], "%Y-%m-%d").strftime("%d %B %Y")
    except: result = key
    _DATE_CACHE[key] = result
    if len(_DATE_CACHE) > 500: _DATE_CACHE.clear()
    return result

def _sisa_hari(tgl) -> str:
    try:
        if not tgl or tgl == "-": return "-"
        d = datetime.strptime(str(tgl).split("T")[0], "%Y-%m-%d").date()
        return str(max(0, (d - datetime.now().date()).days))
    except: return "-"

def _to_mb(v) -> float:
    if not v: return 0.0
    s = str(v).replace(",", ".").replace(" ", "").upper()
    try:
        if "GB" in s: return float(s.replace("GB", "")) * 1024
        if "MB" in s: return float(s.replace("MB", ""))
        if "KB" in s: return float(s.replace("KB", "")) / 1024
        return float(s)
    except: return 0.0

def _fmt_size(mb: float) -> str:
    if mb <= 0: return "0"
    if mb >= 1024:
        val = mb / 1024
        return f"{int(val)}GB" if val == int(val) else f"{round(val, 2)}GB"
    return f"{int(mb)}MB" if mb == int(mb) else f"{round(mb, 2)}MB"

def _bar(pct: int) -> str:
    p = max(0, min(100, int(pct)))
    fill = p // 10
    return f"[{'▓' * fill}{'░' * (10 - fill)}]"

def _norm(n: str) -> str:
    n = re.sub(r"\D", "", _safe(n))
    if n.startswith("6208"): return "62" + n[3:]
    if n.startswith("08"):   return "62" + n[1:]
    if n.startswith("8"):    return "62" + n
    return n

def _disp(n: str) -> str:
    n = re.sub(r"\D", "", _safe(n))
    if n.startswith("62"): return "0" + n[2:]
    if n.startswith("8"):  return "0" + n
    return n

# ──────────────────────────────────────────────
# LABEL MAPS
# ──────────────────────────────────────────────
_GAME_MAP = {
    "mobile legends": "🎮 Mobile Legends", " ml ": "🎮 Mobile Legends",
    "free fire": "🎮 Free Fire", " ff ": "🎮 Free Fire",
    "pubg": "🎮 PUBG", "valorant": "🎮 Valorant", "roblox": "🎮 Roblox",
    "genshin": "🎮 Genshin", "aov": "🎮 AOV",
    "call of duty": "🎮 COD", " cod ": "🎮 COD",
    "higgs": "🎮 Higgs Domino", "clash of clans": "🎮 Clash of Clans",
    "clash royale": "🎮 Clash Royale",
}

_SOSMED_MAP = {
    "instagram": "📸 Instagram", "facebook": "📘 Facebook",
    "youtube": "▶️ YouTube", "tiktok": "🎵 TikTok",
    "spotify": "🎧 Spotify", "twitter": "🐦 Twitter",
    "x.com": "🐦 Twitter", "telegram": "✈️ Telegram",
    "joox": "🎶 Joox", "vidio": "📺 Vidio",
    "netflix": "🎬 Netflix", " viu": "🎞️ VIU",
    "wetv": "🎥 WeTV", "iflix": "🎥 iFlix",
    "vision+": "📺 Vision+", "disney+": "🎬 Disney+",
}

_SHORT_MAP = {
    "xtra combo vip": "Xtra Combo VIP", "xtra combo": "Xtra Combo",
    "xtra mini": "Xtra Mini", "xtra flex": "Xtra Flex",
    "xtra unlimited": "Xtra Unlimited", "xtra edukasi": "Xtra Edukasi",
    "xtra conference": "Xtra Conference", "xtra belajar": "Xtra Belajar",
    "xtra gaming": "Xtra Gaming", "xtra secure": "Xtra Secure",
    "xtra kuota": "Xtra Kuota", "xtra movie": "Xtra Movie",
    "xtra vip": "Xtra VIP", "flexmax": "FlexMax",
    "flex max": "FlexMax", "hotrod": "HotRod",
    "akrab": "XL Akrab", "prioritas": "XL Prioritas",
    "whatsapp": "WhatsApp", "facebook": "Facebook",
    "instagram": "Instagram", "youtube": "YouTube",
    "tiktok": "TikTok", "spotify": "Spotify",
    "twitter": "Twitter", "pubg": "PUBG",
    "free fire": "Free Fire", "mobile legends": "Mobile Legends",
    "valorant": "Valorant", "roblox": "Roblox",
    "genshin": "Genshin", "aov": "AOV",
    "unlimited": "Unlimited", "gaming": "Gaming",
    "lokal": "Lokal", "nasional": "Nasional",
    "area": "Area", "mini": "Mini",
    "edukasi": "Eduksi", "belajar": "Belajar",
    "conference": "Conference",
}

def _label(bname: str, is_bonus: bool, area_idx: int, pkg: str) -> str:
    g = f" {pkg.lower()} {bname.lower()} "
    if "akumulasi" in g: return "📦 Akumulasi Kuota"
    for k, v in _GAME_MAP.items():
        if k in g: return v
    if "whatsapp" in g: return "📱 WhatsApp" if is_bonus else "📱 Unlimited WhatsApp"
    for k, v in _SOSMED_MAP.items():
        if k in g: return v
    if "edukasi" in g or "belajar" in g: return "📚 Xtra Edukasi"
    if "conference" in g: return "💼 Conference"
    if "game" in g or "gaming" in g: return "🎮 Games"
    if "music" in g: return "🎵 Music"
    if "movie" in g: return "🎬 Movie"
    if "area" in g: return f"📶 Utama Area {area_idx}"
    if "lokal" in g: return "📍 Kuota Lokal"
    if ("24jam" in g or "24 jam" in g or "semua jaringan" in g or "nasional" in g) and not is_bonus: return "📶 Utama Nasional"
    if "xtra combo vip" in g: return "👑 Xtra Combo VIP"
    if "xtra combo" in g: return "📦 Xtra Combo"
    if "xtra mini" in g: return "📦 Xtra Mini"
    if "xtra flex" in g: return "📦 Xtra Flex"
    if "xtra unlimited" in g: return "♾️ Xtra Unlimited"
    if "flexmax" in g or "flex max" in g: return "⚡ FlexMax"
    if "hotrod" in g: return "🔥 HotRod"
    if "akrab" in g: return "👨‍👩‍👧 XL Akrab"
    if "prioritas" in g: return "⭐ XL Prioritas"
    if "vip" in g: return "👑 VIP"
    src = pkg if is_bonus else bname
    clean = src
    for junk in ["24jam", "24 jam", "semua jaringan", "2g3g4g"]: clean = clean.replace(junk, "")
    clean = re.sub(r"\s+", " ", clean).strip(" -_/")
    return f"📦 {clean or src}"

def _short_label(bname: str, pkg: str) -> str:
    g = f" {pkg.lower()} {bname.lower()} "
    for k, v in _SHORT_MAP.items():
        if k in g: return v
    return _safe(pkg or bname)

def _is_minimal_only(all_benefits: list) -> bool:
    if not all_benefits: return False
    specific_games = { "mobile legends", " ml ", "free fire", " ff ", "pubg", "valorant", "roblox", "genshin", "aov", "call of duty", " cod ", "higgs", "clash of clans", "clash royale" }
    for bname, pkg in all_benefits:
        g = f" {pkg.lower()} {bname.lower()} "
        is_tiktok = "tiktok" in g
        is_generic_game = (("game" in g or "gaming" in g) and not any(s in g for s in specific_games))
        if not (is_tiktok or is_generic_game): return False
    return True

# ──────────────────────────────────────────────
# PARSER RESPONSE API
# ──────────────────────────────────────────────
def _parse_normal(data: dict) -> tuple:
    sp = (data.get("data") or {}).get("data_sp") or {}
    dmain = data.get("data") or {}
    nomor = _disp(dmain.get("msisdn") or "")
    operator = _safe((sp.get("prefix") or {}).get("value"), "XL").upper()
    umur = _safe((sp.get("active_card") or {}).get("value"))
    aktif_r = (sp.get("active_period") or {}).get("value")
    tengg_r = (sp.get("grace_period") or {}).get("value")
    aktif = _fmt_date(aktif_r)
    header = (f"*✅ CEK NOMOR {operator}*\n" f"📱 Nomor Pelanggan : {nomor}\n" f"💳 Operator        : {operator}\n" f"📅 Umur Kartu      : {umur}\n" f"⏰ Masa Aktif      : {aktif}\n" f"⌛ Sisa Masa Aktif : {_sisa_hari(aktif_r)} hari\n" f"⚠️ Sisa Masa Tenggang   : {_sisa_hari(tengg_r)} hari")
    utama_blok = []; bonus_lines = []; ringkas = []; ringkas_set = set(); total_mb = 0.0; ada_paket = False; all_benefits = []
    for group in ((sp.get("quotas") or {}).get("value") or []):
        if not isinstance(group, list): continue
        area_idx = 0
        for pkg_obj in group:
            if not isinstance(pkg_obj, dict): continue
            pkgs = pkg_obj.get("packages") or {}; name = _safe(pkgs.get("name")); exp = _fmt_date(pkgs.get("expDate")); is_bonus = "bonus" in name.lower()
            pkg_lines = [] if is_bonus else [f"📦 {name}\n⏳ Exp: {exp}"]
            for b in (pkg_obj.get("benefits") or []):
                if not isinstance(b, dict) or b.get("type") != "DATA": continue
                bname = _safe(b.get("bname")); q_str = _safe(b.get("quota")).replace(" ", ""); r_str = _safe(b.get("remaining")).replace(" ", ""); q_mb = _to_mb(q_str); r_mb = _to_mb(r_str)
                if q_mb > 0: ada_paket = True
                total_mb += r_mb; pct = int((r_mb / q_mb) * 100) if q_mb else 0
                if "area" in bname.lower(): area_idx += 1
                line = f"{_label(bname, is_bonus, area_idx, name)}\n• {_bar(pct)}   {r_str} / {q_str}"
                if is_bonus: bonus_lines.append(line)
                else: pkg_lines.append(line)
                all_benefits.append((bname, name))
                sl = _short_label(bname, name)
                if sl not in ringkas_set: ringkas.append({"l": sl, "mb": r_mb}); ringkas_set.add(sl)
                else:
                    for rx in ringkas:
                        if rx["l"] == sl: rx["mb"] += r_mb; break
            if pkg_lines: utama_blok.append("\n".join(pkg_lines))
    if not ada_paket: txt = header + "\n\n⚠️ Tidak ada paket aktif"; short = f"{nomor}\n└ Tidak ada paket aktif"; return txt, short, txt, short
    parts = [header, "*📊 DETAIL KUOTA*"]
    if utama_blok: parts.append("\n\n".join(utama_blok))
    if bonus_lines: parts.append("\n".join(bonus_lines))
    parts.append(f"*📦 TOTAL KUOTA: {_fmt_size(total_mb)}*")
    full_text = "\n\n".join(parts)
    if not ringkas: short_text = f"{nomor}\n└ Tidak ada detail kuota"
    else: lines = [f"{rx['l']} {'0' if rx['mb'] <= 0 else _fmt_size(rx['mb'])}" for rx in ringkas]; short_text = f"{nomor}\n├ " + "\n├ ".join(lines[:-1]) + f"\n└ {lines[-1]}" if len(lines) > 1 else f"{nomor}\n└ {lines[0]}"
    minimal = _is_minimal_only(all_benefits); copy_full = header if minimal else full_text; copy_short = nomor if minimal else short_text
    return full_text, short_text, copy_full, copy_short

def _parse_xcp(data: dict) -> tuple:
    sp = (data.get("data") or {}).get("data_sp") or {}; dmain = data.get("data") or {}
    nomor = _disp(dmain.get("msisdn") or ""); operator = _safe((sp.get("prefix") or {}).get("value"), "XL").upper(); umur = _safe((sp.get("active_card") or {}).get("value"))
    aktif_r = (sp.get("active_period") or {}).get("value"); tengg_r = (sp.get("grace_period") or {}).get("value"); aktif = _fmt_date(aktif_r)
    header = (f"*✅ CEK NOMOR {operator}*\n" f"📱 Nomor Pelanggan : {nomor}\n" f"💳 Operator        : {operator}\n" f"📅 Umur Kartu      : {umur}\n" f"⏰ Masa Aktif      : {aktif}\n" f"⌛ Sisa Masa Aktif : {_sisa_hari(aktif_r)} hari\n" f"⚠️ Sisa Masa Tenggang   : {_sisa_hari(tengg_r)} hari")
    utama_map = {}; bonus_lines = []; ringkas = []; ringkas_set = set(); total_mb = 0.0; ada_paket = False; all_benefits = []; area_counters = {}
    for group in ((sp.get("quotas") or {}).get("value") or []):
        if not isinstance(group, list): continue
        for pkg_obj in group:
            if not isinstance(pkg_obj, dict): continue
            pkgs = pkg_obj.get("packages") or {}; name = _safe(pkgs.get("name")); exp = _fmt_date(pkgs.get("expDate")); is_bonus = "bonus" in name.lower()
            is_xcp_pkg = "xtra combo plus" in name.lower() or "xtra combo vip" in name.lower()
            for b in (pkg_obj.get("benefits") or []):
                if not isinstance(b, dict) or b.get("type") != "DATA": continue
                bname = _safe(b.get("bname")); q_str = _safe(b.get("quota")).replace(" ", ""); r_str = _safe(b.get("remaining")).replace(" ", ""); q_mb = _to_mb(q_str); r_mb = _to_mb(r_str)
                if q_mb > 0: ada_paket = True; total_mb += r_mb
                pct = int((r_mb / q_mb) * 100) if q_mb else 0
                current_area_idx = area_counters.get(name, 0)
                if "area" in bname.lower(): current_area_idx += 1; area_counters[name] = current_area_idx
                lbl = _label(bname, is_bonus, current_area_idx, name)
                if lbl == "📱 Unlimited WhatsApp": continue
                is_main_quota = (lbl.startswith("📶 Utama") or lbl.startswith("📍 Kuota Lokal")); is_akumulasi = (lbl == "📦 Akumulasi Kuota")
                if is_xcp_pkg:
                    if lbl in ["👑 Xtra Combo VIP", "📦 Xtra Combo", "👑 VIP"]: is_main_quota = True
                if is_bonus: line = f"{lbl}\n• {_bar(pct)}   {r_str} / {q_str}"; bonus_lines.append(line)
                else:
                    key = (name, exp)
                    if key not in utama_map: utama_map[key] = {'main': {'t': 0.0, 'r': 0.0}, 'akumulasi': {'t': 0.0, 'r': 0.0}, 'others': []}
                    if is_main_quota: utama_map[key]['main']['t'] += q_mb; utama_map[key]['main']['r'] += r_mb
                    elif is_akumulasi: utama_map[key]['akumulasi']['t'] += q_mb; utama_map[key]['akumulasi']['r'] += r_mb
                    else: line = f"{lbl}\n• {_bar(pct)}   {r_str} / {q_str}"; utama_map[key]['others'].append(line)
                all_benefits.append((bname, name))
                sl = _short_label(bname, name)
                if sl not in ringkas_set: ringkas.append({"l": sl, "mb": r_mb}); ringkas_set.add(sl)
                else:
                    for rx in ringkas: 
                        if rx["l"] == sl: rx["mb"] += r_mb; break
    utama_blok = []
    for (name, exp), data in utama_map.items():
        block_lines = []; total_main_val = data['main']['t']; total_main_str = _fmt_size(total_main_val); display_name = name
        if total_main_val > 0:
            match = re.search(r'(\s\d+[\.,]?\d*\s?(GB|MB|KB))$', name, re.IGNORECASE)
            if match: display_name = name[:match.start()] + f" {total_main_str}"
            else: display_name = f"{name} {total_main_str}"
        block_lines.append(f"📦 {display_name}"); block_lines.append(f"⏳ Exp: {exp}")
        if total_main_val > 0: r_main_str = _fmt_size(data['main']['r']); pct_main = int((data['main']['r'] / total_main_val) * 100) if total_main_val else 0; block_lines.append("📱 Full Utama"); block_lines.append(f"• {_bar(pct_main)}   {r_main_str} / {total_main_str}")
        if data['akumulasi']['t'] > 0: ak_t = data['akumulasi']['t']; ak_r = data['akumulasi']['r']; ak_t_str = _fmt_size(ak_t); ak_r_str = _fmt_size(ak_r); pct_ak = int((ak_r / ak_t) * 100) if ak_t else 0; block_lines.append("📦 Akumulasi Kuota"); block_lines.append(f"• {_bar(pct_ak)}   {ak_r_str} / {ak_t_str}")
        if data['others']: block_lines.extend(data['others'])
        utama_blok.append("\n".join(block_lines))
    if not ada_paket: txt = header + "\n\n⚠️ Tidak ada paket aktif"; short = f"{nomor}\n└ Tidak ada paket aktif"; return txt, short, txt, short
    parts = [header, "*📊 DETAIL KUOTA*"]
    if utama_blok: parts.append("\n\n".join(utama_blok))
    if bonus_lines: parts.append("\n".join(bonus_lines))
    parts.append(f"*📦 TOTAL KUOTA: {_fmt_size(total_mb)}*"); full_text = "\n\n".join(parts)
    if not ringkas: short_text = f"{nomor}\n└ Tidak ada detail kuota"
    else: lines = [f"{rx['l']} {'0' if rx['mb'] <= 0 else _fmt_size(rx['mb'])}" for rx in ringkas]; short_text = f"{nomor}\n├ " + "\n├ ".join(lines[:-1]) + f"\n└ {lines[-1]}" if len(lines) > 1 else f"{nomor}\n└ {lines[0]}"
    minimal = _is_minimal_only(all_benefits); copy_full = header if minimal else full_text; copy_short = nomor if minimal else short_text
    return full_text, short_text, copy_full, copy_short

# ──────────────────────────────────────────────
# CEK KUOTA ENGINE
# ──────────────────────────────────────────────
def cek(nomor: str) -> tuple:  
    global _error_streak, _session  
    fmt = _norm(nomor); disp = _disp(fmt); delay = CFG["retry_base"]  
    for attempt in range(CFG["max_retry"]):  
        try:  
            resp = _session.get(API_URL, params={"msisdn": fmt, **API_PARAMS_EXTRA}, timeout=(CFG["connect_to"], CFG["read_to"]))
            if resp.status_code == 429: w = CFG["rate_limit_w"] + attempt * 3; print(f"   ⚠️  Rate limit, tunggu {w}s..."); time.sleep(w); continue
            if resp.status_code != 200: raise ValueError(f"HTTP {resp.status_code}")
            raw = resp.text.strip()
            if not raw: raise ValueError("Response kosong")
            try: data = resp.json()
            except: raise ValueError("JSON tidak valid")
            if not isinstance(data, dict): raise ValueError("JSON bukan objek")
            if not data.get("status"): msg = (data.get("message") or data.get("msg") or data.get("error") or "api menolak"); raise ValueError(f"API: {msg}")
            _error_streak = 0
            if CURRENT_MODE == "xcp": return _parse_xcp(data)
            else: return _parse_normal(data)
        except Exception:
            if attempt < CFG["max_retry"] - 1:
                print(f"   ⏳ {round(delay,1)}s")
                time.sleep(delay)
                delay = min(delay * CFG["retry_mult"], CFG["retry_max"])
            else:
                _error_streak += 1
    fail = f"❌ {disp} — gagal ({CFG['max_retry']}x retry)"; fshrt = f"{disp}\n└ Gagal"; return fail, fshrt, fail, fshrt

def proses(numbers: list) -> tuple:
    global _error_streak
    all_full = []; all_short = []; all_copy = []; total = len(numbers); single = total == 1
    for i, n in enumerate(numbers, 1):
        disp = _disp(_norm(n)); print(f"\n{i}/{total} • {disp}")
        full, short, copy_full, copy_short = cek(n)
        print(("\n" + full) if single else short)
        if not full.startswith("❌"): all_full.append(full); all_short.append(short); all_copy.append(copy_full if single else copy_short)
        if i < total: d = min(CFG["base_delay"] + _error_streak * CFG["streak_inc"], CFG["max_delay"]); print(f"   ⌛ {round(d,1)}s"); time.sleep(d)
    return all_full, all_short, all_copy

def ekstrak(raw: str) -> list:
    hasil = []
    seen = set()

    for line in raw.splitlines():
        num = re.sub(r"\D", "", line)

        if not num:
            continue

        if num.startswith("6208"):
            num = "62" + num[3:]
        elif num.startswith("08"):
            num = "62" + num[1:]
        elif num.startswith("8"):
            num = "62" + num

        if (
            num.startswith("62")
            and 10 <= len(num) <= 15
            and num not in seen
        ):
            hasil.append(num)
            seen.add(num)

    return hasil

# ──────────────────────────────────────────────
# INPUT READING (DOUBLE ENTER LOGIC)
# ──────────────────────────────────────────────
def baca_input_blok() -> str | None:
    """
    Membaca input baris per baris.
    Return hanya jika user menekan Enter pada baris kosong (Enter 2x / Empty Line).
    Menangani perintah 'm' dan 'q' secara instan jika buffer kosong.
    """
    lines = []
    try:
        while True:
            line = sys.stdin.readline()
            if not line:
                return None
            line = line.rstrip("\n")
            if not line:
                if lines:
                    return "\n".join(lines)
                continue
            if not lines:
                cmd = line.strip().lower()
                if cmd in {"m", "q", "quit", "exit"}:
                    return cmd
            lines.append(line)
    except KeyboardInterrupt:
        return None

def clipboard(text: str):
    try: subprocess.run(["termux-clipboard-set"], input=text.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=True); print("📋 Tersalin ke clipboard")
    except: print("⚠️  Gagal salin")

def buka_wa():
    try: subprocess.run(["am", "start", "-n", "com.whatsapp/.Main"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=6, check=False)
    except: pass

def _gabung(all_full: list, all_short: list, all_copy: list, numbers: list) -> str:
    if not all_copy and not all_full: return ""
    if all_copy:
        if len(numbers) == 1: return all_copy[0]
        return "\n".join(all_copy)
    if len(numbers) == 1: return "\n\n".join(all_full)
    return "\n".join(all_short)

def _print_banner():
    print(f"\n📶 CEK KUOTA XL [{CURRENT_MODE.upper()}]")

#──────────────────────────────────────
# MAIN LOOP CEK KUOTA (DIUBAH NAMA MENJADI run_cek_kuota AGAR BISA DIPANGGIL)
# ==============================================
def run_cek_kuota():
    global CURRENT_MODE
    _print_banner()

    last_numbers: list = []
    last_full: list = []
    last_short: list = []
    last_copy: list = []

    while True:
        # Ditambahkan petunjuk shortcut X untuk Dor XL
        print(f"\n[Mode: {CURRENT_MODE.upper()}] 📲 (m=mode, 1=catatan, 2=zuber, x=dor xl, q=keluar)")
        raw = baca_input_blok()

        if raw is None: print("\n👋 Sampai jumpa"); break
        if raw.lower() in {"q", "quit", "exit"}: print("👋 Sampai jumpa"); break
        if raw.lower() == "m":
            CURRENT_MODE = "xcp" if CURRENT_MODE == "normal" else "normal"
            print(f"🔄 Mode diubah ke: {CURRENT_MODE.upper()}")
            continue

        cmd = raw.strip().lower()
        if cmd in {"/catatan", "c", "catatan", "catat", "ctt", "cattan", "ctatan", "1", "/1"}:
            print("\n🚀 Beralih ke CATATAN...")
            os.execv(sys.executable, [sys.executable, sys.argv[0], "--catatan"])

        elif cmd in {"/zuber", "z", "zuber", "zbr", "pos", "zubr", "zube", "2", "/2"}:
            print("\n🚀 Beralih ke ZUBER JAYA POS...")
            os.execv(sys.executable, [sys.executable, sys.argv[0], "--zuber"])

        # Tambahan untuk lompat ke Dor XL dengan chdir agar sessi terbaca
        elif cmd in {"x", "dor", "dor xl", "dorxl", "4", "/4"}:
            print("\n🚀 Beralih ke DOR XL...")
            os.chdir(os.path.expanduser("~/Dor XL"))
            os.execv(sys.executable, [sys.executable, "main.py"])

        numbers = ekstrak(raw)
        if not numbers:
            print("❌ Tidak ada nomor")
            continue

        print(f"\n📦 {len(numbers)} nomor ditemukan")
        last_numbers = numbers
        last_full, last_short, last_copy = proses(numbers)

        if not last_full and not last_short: 
            print("\n❌ Gagal")
            continue 

        while True:
            gabung = _gabung(last_full, last_short, last_copy, last_numbers)

            # Prompt menu ditambahkan X
            cmd_line = input(
                "\n[ w=WA | s=salin | u=ulang | m=mode | 1=catatan | 2=zuber | x=dor xl | q=keluar ] : "
            ).strip().lower()

            if not cmd_line: 
                break 

            if cmd_line == "w":
                if gabung: clipboard(gabung); buka_wa()
                else: print("⚠️  Tidak ada data")
                break
            elif cmd_line == "s":
                if gabung: clipboard(gabung)
                else: print("⚠️  Tidak ada data")
                break
            elif cmd_line == "u":
                if last_numbers:
                    print("🔄 Mengulang pengecekan...")
                    last_full, last_short, last_copy = proses(last_numbers)
                    if not last_full and not last_short: print("⚠️  Semua nomor gagal dicek"); break
                else: print("⚠️  Belum ada nomor")
            elif cmd_line == "m":
                CURRENT_MODE = "xcp" if CURRENT_MODE == "normal" else "normal"
                print(f"🔄 Mode diubah ke: {CURRENT_MODE.upper()}")
                print("   (Ketik 'u' untuk refresh data dengan mode baru)")
            elif cmd_line in {"q", "quit", "exit"}:
                print("👋 Sampai jumpa"); return
            
            # === NAVIGASI ANTAR SCRIPT ===
            elif cmd_line in {"catat", "c", "catatan", "ctt", "cattan", "ctatan", "1"}:
                print("\n🚀 Beralih ke CATATAN...")
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--catatan"])
            elif cmd_line in {"zuber", "pos", "z", "buka pos", "buka-pos", "7", "zbr", "zubr", "zube", "2"}:
                print("\n🚀 Beralih ke ZUBER JAYA POS...")
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--zuber"])
            
            # Tambahan untuk lompat ke Dor XL dari dalam menu aksi
            elif cmd_line in {"x", "dor", "dor xl", "dorxl", "4"}:
                print("\n🚀 Beralih ke DOR XL...")
                os.chdir(os.path.expanduser("~/Dor XL"))
                os.execv(sys.executable, [sys.executable, "main.py"])
            
            else:
                print(f"❓ Perintah '{cmd_line}' tidak dikenal")

# ==============================================
# BAGIAN 2: APLIKASI CATATAN — FULL ORIGINAL (TIDAK DIUBAH KECUALI PENAMBAHAN TOMBOL K)
# ==============================================

# ================= KONFIGURASI =================
PAKET_FILE = "db_pelanggan.json"
HUTANG_FILE = "hutang.json"
LOG_FILE = "log_transaksi.txt"
MAX_BELI = 4

# ================= BAHASA INDONESIA =================
HARI_ID = {0: "Senin", 1: "Selasa", 2: "Rabu", 3: "Kamis", 4: "Jumat", 5: "Sabtu", 6: "Minggu"}
BULAN_ID = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "Mei", 6: "Jun", 7: "Jul", 8: "Ags", 9: "Sep", 10: "Okt", 11: "Nov", 12: "Des"}

def get_tanggal_id(dt):
    return f"{HARI_ID[dt.weekday()]}, {dt.day} {BULAN_ID[dt.month]} {dt.year}"

# ================= HELPER UI =================
def safe_addstr(win, y, x, text, attr=0):
    try:
        h, w = win.getmaxyx()
        if y < 0 or y >= h: return
        if x < 0:
            text = text[-x:]; x = 0
        if x >= w: return
        max_len = w - x - 1
        if max_len <= 0: return
        win.addstr(y, x, text[:max_len], attr)
    except: pass

def draw_box(win, y, x, h, w, title="", color=0):
    try:
        attr = curses.color_pair(color) if color else 0
        win.attron(attr)
        win.addch(y, x, curses.ACS_ULCORNER); win.addch(y, x+w-1, curses.ACS_URCORNER)
        win.addch(y+h-1, x, curses.ACS_LLCORNER); win.addch(y+h-1, x+w-1, curses.ACS_LRCORNER)
        win.hline(y, x+1, curses.ACS_HLINE, w-2); win.hline(y+h-1, x+1, curses.ACS_HLINE, w-2)
        for i in range(1, h-1): win.addch(y+i, x, curses.ACS_VLINE); win.addch(y+i, x+w-1, curses.ACS_VLINE)
        win.attroff(attr)
        if title: safe_addstr(win, y, x + (w-len(title)-2)//2, f" {title} ", curses.color_pair(2)|curses.A_BOLD)
    except: pass

def fill_rect(win, y, x, h, w, attr=0):
    try:
        for row in range(y, y+h):
            safe_addstr(win, row, x, " " * w, attr)
    except: pass

# ================= DATABASE MANAGER =================
class DB:
    @staticmethod
    def load(fn):
        if not os.path.exists(fn): return {}
        try:
            with open(fn, 'r', encoding='utf-8') as f: return json.load(f)
        except: return {}

    @staticmethod
    def save(fn, data):
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(fn)) or '.', suffix='.tmp')
            with os.fdopen(fd, 'w', encoding='utf-8') as f: json.dump(data, f, indent=2, ensure_ascii=False)
            shutil.move(tmp, fn)
        except: pass

    @staticmethod
    def log(msg):
        try:
            with open(LOG_FILE, 'a', encoding='utf-8') as f:
                f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M')}] {msg}\n")
        except: pass

# ================= LOGIC: PAKET =================
class PaketLogic:
    def __init__(self):
        self.data = DB.load(PAKET_FILE)
        self._normalize_existing_keys()

    def _norm_hp(self, hp):
        hp = _disp(_norm(hp))
        return hp if re.fullmatch(r"08\d{8,12}", hp or "") else ""

    def _normalize_existing_keys(self):
        if not self.data:
            return
        changed = False
        hasil = {}
        for hp, d in self.data.items():
            hp_norm = self._norm_hp(hp)
            if not hp_norm:
                hasil[hp] = d
                continue
            if hp_norm in hasil:
                lama = hasil[hp_norm]
                if d.get('last_update', '') >= lama.get('last_update', ''):
                    hasil[hp_norm] = d
            else:
                hasil[hp_norm] = d
            if hp_norm != hp:
                changed = True
        if changed or len(hasil) != len(self.data):
            self.data = hasil
            self.save()

    def save(self): DB.save(PAKET_FILE, self.data)

    def add_update(self, nama, hp):
        hp = self._norm_hp(hp)
        if not hp:
            return "Error: Nomor HP tidak valid"
        now = datetime.now()
        p = self.data.setdefault(hp, {'nama': nama, 'counter': 0, 'expired': "", 'last_update': ""})
        p['nama'] = nama
        if p['counter'] >= MAX_BELI: p['counter'] = 0
        p['counter'] += 1
        p['last_update'] = now.strftime("%Y-%m-%d %H:%M:%S")
        p['expired'] = (now.date() + timedelta(days=6)).strftime("%Y-%m-%d")
        self.save()
        DB.log(f"PAKET UPDATE | {hp} | {nama} | {p['counter']}")
        return f"Sukses: {nama} ({p['counter']}/{MAX_BELI})"

    def check_expired(self):
        today = datetime.now().date()
        changed = False
        for k, d in self.data.items():
            if d.get('expired'):
                try:
                    exp = datetime.strptime(d['expired'], "%Y-%m-%d").date()
                    if exp < today and d['counter'] > 0:
                        d['counter'] = 0
                        d['expired'] = ""
                        changed = True
                except:
                    pass
        if changed:
            self.save()
    
    def get_sisa_hari(self, d):
        if not d.get('expired'):
            return 0
        try:
            exp = datetime.strptime(d['expired'], "%Y-%m-%d").date()
            today = datetime.now().date()
            return max(0, (exp - today).days + 1)
        except:
            return 0

# ================= LOGIC: HUTANG =================
class HutangLogic:
    def __init__(self):
        self.data = DB.load(HUTANG_FILE)

    def save(self): DB.save(HUTANG_FILE, self.data)
    
    def sisa(self, d):
        try: return max(0, float(d.get('total', 0)) - float(d.get('dibayar', 0)))
        except: return 0
        
    def fmt(self, n):
        try: return f"Rp {int(n):,}".replace(",", ".")
        except: return "Rp 0"

    def add(self, nama, nominal):
        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        try: nom = float(str(nominal).replace(".", "").replace(",", ""))
        except: return False, "Nominal error"
        
        k = nama.lower()
        d = self.data.setdefault(k, {'nama': nama, 'total': 0, 'dibayar': 0, 'riwayat': [], 'update': now})
        d['total'] += nom
        d['nama'] = nama
        d['update'] = now
        if not isinstance(d.get('riwayat'), list): d['riwayat'] = []
        d['riwayat'].append({'tanggal': now, 'nominal': nom})
        self.save()
        return True, f"Hutang {nama} ditambah."

    def bayar(self, key, jumlah):
        if key not in self.data: return False, "Error"
        try: jml = float(str(jumlah).replace(".", "").replace(",", ""))
        except: return False, "Nominal error"
        
        sisa_hutang = self.sisa(self.data[key])
        jml = min(jml, sisa_hutang)
        
        self.data[key]['dibayar'] += jml
        self.data[key]['update'] = datetime.now().strftime("%d/%m/%Y %H:%M")
        if not isinstance(self.data[key].get('riwayat'), list): self.data[key]['riwayat'] = []
        self.data[key]['riwayat'].append({'tanggal': datetime.now().strftime("%d/%m/%Y %H:%M"), 'nominal': -jml})
        self.save()
        
        sisa_baru = self.sisa(self.data[key])
        msg = f"Bayar {self.fmt(jml)}. Sisa: {self.fmt(sisa_baru)}"
        if sisa_baru == 0: msg += " (LUNAS)"
        return True, msg

    def edit(self, key, mode, nominal):
        if key not in self.data: return False, "Error"
        try: nom = float(str(nominal).replace(".", "").replace(",", ""))
        except: return False, "Nominal error"

        now = datetime.now().strftime("%d/%m/%Y %H:%M")
        total_lama = self.data[key]['total']
        
        if mode == "tambah":
            self.data[key]['total'] += nom
            ket = f"[+] Tambah {self.fmt(nom)}"
        elif mode == "kurangi":
            nom = min(nom, self.data[key]['total'])
            self.data[key]['total'] -= nom
            if self.data[key]['dibayar'] > self.data[key]['total']:
                self.data[key]['dibayar'] = self.data[key]['total']
            ket = f"[-] Kurangi {self.fmt(nom)}"
        else:
            self.data[key]['total'] = nom
            if self.data[key]['dibayar'] > nom:
                self.data[key]['dibayar'] = nom
            ket = f"[≈] Ubah jadi {self.fmt(nom)}"

        self.data[key]['update'] = now
        if not isinstance(self.data[key].get('riwayat'), list): self.data[key]['riwayat'] = []
        self.data[key]['riwayat'].append({'tanggal': now, 'nominal': self.data[key]['total'] - total_lama})
        
        self.save()
        return True, f"Total diupdate: {self.fmt(self.data[key]['total'])}"

# ==============================================
# BAGIAN 2B: CICILAN KUOTA — DIMASUKKAN KE CATATAN SEBAGAI ISI KE-3
# Dashboard launcher tetap 3 menu; tampilan modul asli tidak dirombak.
# ==============================================

# ═══════════════════════════════════════════════════════
# KONFIGURASI
# ═══════════════════════════════════════════════════════
KUOTA_DB_FILE     = "db_kuota.json"
KUOTA_BACKUP_FILE = "db_kuota_bak.json"
KUOTA_LOG_FILE    = "log_kuota.txt"

KUOTA_HARI_ID  = {0:"Senin",1:"Selasa",2:"Rabu",3:"Kamis",4:"Jumat",5:"Sabtu",6:"Minggu"}
KUOTA_BULAN_ID = {1:"Jan",2:"Feb",3:"Mar",4:"Apr",5:"Mei",6:"Jun",
            7:"Jul",8:"Agu",9:"Sep",10:"Okt",11:"Nov",12:"Des"}

def kuota_tgl_indo(dt=None):
    if dt is None:
        dt = datetime.now()
    return (f"{KUOTA_HARI_ID[dt.weekday()]}, {dt.day} "
            f"{KUOTA_BULAN_ID[dt.month]} {dt.year} {dt.strftime('%H:%M')}")


# ═══════════════════════════════════════════════════════
# DATABASE
# ═══════════════════════════════════════════════════════
class KuotaDatabase:
    """
    Struktur db_kuota.json :
    {
      "sellers": ["UMUM", ...],
      "pelanggan": {
        "08xxx": { "nama": "...", "seller": "UMUM", "sisa": 10 }
      }
    }
    """

    def __init__(self):
        self.data = self._load()
        self._normalize_existing_keys()

    def _normalize_existing_keys(self):
        pelanggan = self.data.get("pelanggan", {})
        if not pelanggan:
            return
            
        changed = False
        hasil = {}
        
        for hp, d in pelanggan.items():
            # Normalisasi persis seperti catatan paket
            hp_norm = _disp(_norm(hp))
            if not re.fullmatch(r"08\d{8,12}", hp_norm or ""):
                hp_norm = ""
                
            if not hp_norm:
                hasil[hp] = d
                continue
                
            if hp_norm in hasil:
                # Jika terjadi duplikat antara 628 dan 08, timpa dengan data yang sedang diproses
                hasil[hp_norm] = d
            else:
                hasil[hp_norm] = d
                
            if hp_norm != hp:
                changed = True
                
        if changed or len(hasil) != len(pelanggan):
            self.data["pelanggan"] = hasil
            self.save()

    def _default(self):
        return {"sellers": ["UMUM"], "pelanggan": {}}

    def _load(self):
        if not os.path.exists(KUOTA_DB_FILE):
            d = self._default()
            self._write(d)
            return d
        try:
            with open(KUOTA_DB_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                raise ValueError
            d.setdefault("sellers", ["UMUM"])
            d.setdefault("pelanggan", {})
            return d
        except Exception:
            if os.path.exists(KUOTA_BACKUP_FILE):
                try:
                    with open(KUOTA_BACKUP_FILE, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
            return self._default()

    def _write(self, data):
        try:
            if os.path.exists(KUOTA_DB_FILE):
                shutil.copy(KUOTA_DB_FILE, KUOTA_BACKUP_FILE)
            fd, tmp = tempfile.mkstemp(
                dir=os.path.dirname(os.path.abspath(KUOTA_DB_FILE)) or ".",
                suffix=".tmp"
            )
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            shutil.move(tmp, KUOTA_DB_FILE)
        except Exception:
            pass

    def save(self):
        self._write(self.data)

    def log(self, msg: str):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(KUOTA_LOG_FILE, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] {msg}\n")
        except Exception:
            pass

    @property
    def sellers(self):
        return self.data["sellers"]

    @property
    def pelanggan(self):
        return self.data["pelanggan"]

# ═══════════════════════════════════════════════════════
# WARNA
# ═══════════════════════════════════════════════════════
def init_kuota_colors():
    curses.start_color()
    curses.use_default_colors()
    curses.init_pair(10, curses.COLOR_CYAN,    -1)   # cyan
    curses.init_pair(11, curses.COLOR_GREEN,   -1)   # green
    curses.init_pair(12, curses.COLOR_RED,     -1)   # red
    curses.init_pair(13, curses.COLOR_YELLOW,  -1)   # yellow
    curses.init_pair(14, 8,                    -1)   # dim
    curses.init_pair(15, curses.COLOR_WHITE,   -1)   # white
    curses.init_pair(16, curses.COLOR_MAGENTA, -1)   # orange/magenta

# Warna KUOTA disamakan dengan tema utama CATATAN (PAKET/HUTANG).
# Pair 1–9 adalah tema utama yang sudah dipakai App.
KCY  = lambda: curses.color_pair(2)   # cyan judul/garis
KGR  = lambda: curses.color_pair(3)   # hijau sukses
KRE  = lambda: curses.color_pair(4)   # merah bahaya
KYE  = lambda: curses.color_pair(5)   # kuning highlight
KDIM = lambda: curses.color_pair(8)   # putih normal/redup
KWH  = lambda: curses.color_pair(8)   # putih teks
KOR  = lambda: curses.color_pair(5)   # aksen seller
KBO  = lambda: curses.A_BOLD


# ═══════════════════════════════════════════════════════
# HELPER UI
# ═══════════════════════════════════════════════════════
def kuota_safe_addstr(win, y, x, text, attr=0):
    h, w = win.getmaxyx()
    if y < 0 or y >= h or x < 0 or x >= w:
        return
    max_len = w - x - 1
    if max_len <= 0:
        return
    try:
        win.addstr(y, x, str(text)[:max_len], attr)
    except curses.error:
        pass


def kuota_draw_hline(win, y, x, length, char="─", attr=0):
    kuota_safe_addstr(win, y, x, char * length, attr)


def kuota_input_text(stdscr, prompt: str, default: str = "") -> str | None:
    h, w = stdscr.getmaxyx()
    box_w = min(w - 4, 60)
    box_h = 5
    box_y = max(0, h // 2 - box_h // 2)
    box_x = max(0, w // 2 - box_w // 2)

    win = curses.newwin(box_h, box_w, box_y, box_x)
    win.keypad(True)
    buf = list(default)

    while True:
        win.erase()
        win.attron(KCY())
        try:
            win.box()
        except curses.error:
            pass
        win.attroff(KCY())

        kuota_safe_addstr(win, 0, 2, f" {prompt} ", KCY() | KBO())
        kuota_safe_addstr(win, 2, 2, "ESC=Batal  Enter=OK", KDIM())

        field = "".join(buf)
        kuota_safe_addstr(win, 1, 2, " " * (box_w - 4))
        kuota_safe_addstr(win, 1, 2, field[:box_w - 4], KWH() | KBO())

        win.refresh()
        key = win.getch()

        if key == 27:
            del win
            return None
        elif key in (10, 13):
            del win
            result = "".join(buf).strip()
            return result if result else default
        elif key in (curses.KEY_BACKSPACE, 127, 8):
            if buf:
                buf.pop()
        elif 32 <= key <= 126:
            buf.append(chr(key))


def kuota_confirm_dialog(stdscr, message: str) -> bool:
    h, w = stdscr.getmaxyx()
    box_w = min(w - 4, 50)
    box_y = h // 2 - 3
    box_x = w // 2 - box_w // 2

    win = curses.newwin(5, box_w, box_y, box_x)
    win.keypad(True)
    win.attron(KRE())
    try:
        win.box()
    except curses.error:
        pass
    win.attroff(KRE())

    kuota_safe_addstr(win, 0, 2, " KONFIRMASI ", KRE() | KBO())
    kuota_safe_addstr(win, 1, 2, message[:box_w - 4], KWH())
    kuota_safe_addstr(win, 3, 2, "[Y] Ya          [N/ESC] Batal", KDIM())
    win.refresh()

    while True:
        key = win.getch()
        if key in (ord("y"), ord("Y")):
            del win
            return True
        if key in (ord("n"), ord("N"), 27):
            del win
            return False


def kuota_select_from_list(stdscr, title: str, items: list) -> str | None:
    if not items:
        return None

    h, w = stdscr.getmaxyx()
    box_h = min(len(items) + 4, h - 4)
    box_w = min(max(len(title) + 6, max(len(i) for i in items) + 8), w - 4)
    box_y = h // 2 - box_h // 2
    box_x = w // 2 - box_w // 2

    win = curses.newwin(box_h, box_w, box_y, box_x)
    win.keypad(True)
    idx = 0

    while True:
        win.erase()
        win.attron(KCY())
        try:
            win.box()
        except curses.error:
            pass
        win.attroff(KCY())
        kuota_safe_addstr(win, 0, 2, f" {title} ", KCY() | KBO())
        kuota_safe_addstr(win, box_h - 1, 2, " ↑↓=Gerak  Enter=Pilih  ESC=Batal ", KDIM())

        visible = box_h - 4
        start = max(0, idx - visible + 1)

        for i, item in enumerate(items[start:start + visible]):
            real_i = i + start
            attr = (KCY() | KBO() | curses.A_REVERSE) if real_i == idx else KWH()
            prefix = "▶ " if real_i == idx else "  "
            kuota_safe_addstr(win, i + 2, 2, prefix + item[:box_w - 6], attr)

        win.refresh()
        key = win.getch()

        if key == curses.KEY_UP:
            idx = max(0, idx - 1)
        elif key == curses.KEY_DOWN:
            idx = min(len(items) - 1, idx + 1)
        elif key in (10, 13):
            del win
            return items[idx]
        elif key == 27:
            del win
            return None


def kuota_flash_message(stdscr, msg: str, color_fn=None, duration=900):
    h, w = stdscr.getmaxyx()
    attr = (color_fn() if color_fn else KGR()) | KBO()
    kuota_safe_addstr(stdscr, h - 1, 0, " " * (w - 1))
    kuota_safe_addstr(stdscr, h - 1, 0, (" " + msg)[:w - 1], attr)
    stdscr.refresh()
    curses.napms(duration)


# ═══════════════════════════════════════════════════════
# TAB CICILAN KUOTA
# ═══════════════════════════════════════════════════════
class TabKuota:

    def __init__(self, db: KuotaDatabase, stdscr):
        self.db      = db
        self.stdscr  = stdscr
        self.sel_idx = 0
        self.scroll  = 0

    @property
    def pel(self):
        return self.db.pelanggan

    @property
    def sellers(self):
        return self.db.sellers

    @property
    def all_hp(self):
        # Urutan nomor mengikuti tampilan per SELLER.
        ordered = []
        seen = set()
        for seller in self.sellers:
            for hp, d in self.pel.items():
                if d.get("seller") == seller and hp not in seen:
                    ordered.append(hp)
                    seen.add(hp)
        for hp in self.pel.keys():
            if hp not in seen:
                ordered.append(hp)
                seen.add(hp)
        return ordered

    # ── render ───────────────────────────────────────
    def draw(self, win):
        """
        Tampilan KUOTA model daftar per SELLER dengan scroll:
        - tanpa garis tengah
        - tanpa panel detail
        - bisa menampilkan puluhan nomor dengan tombol ↑/↓
        """
        win.erase()
        h, w = win.getmaxyx()

        if h < 6 or w < 45:
            safe_addstr(win, 1, 2, "Layar terlalu kecil untuk menampilkan KUOTA", curses.color_pair(4) | curses.A_BOLD)
            win.refresh()
            return

        all_hp = self.all_hp
        self.sel_idx = max(0, min(self.sel_idx, len(all_hp) - 1))
        sel_hp = all_hp[self.sel_idx] if all_hp else None

        line_w = max(1, w - 1)

        if not all_hp:
            self.scroll = 0
            safe_addstr(win, 1, 2, "Belum ada data kuota", curses.color_pair(8))
            safe_addstr(win, 3, 2, "Tekan [1] untuk tambah pelanggan", curses.color_pair(5) | curses.A_BOLD)
            win.refresh()
            return

        # Lebar kolom responsif, meniru format contoh user.
        col_sisa = 17
        col_hp = 15
        col_nama = max(10, min(22, w - col_hp - col_sisa - 5))

        # Buat daftar baris virtual supaya bisa discroll.
        rows = []

        def add_seller_block(seller_name, pelanggan_seller):
            if not pelanggan_seller:
                return
            rows.append(("line_bold", "═" * line_w, None))
            rows.append(("seller", f"SELLER : {seller_name}"[:line_w], None))
            rows.append(("line_bold", "═" * line_w, None))
            rows.append(("blank", "", None))
            rows.append(("header", f"{'Nama':<{col_nama}} {'HP':<{col_hp}} {'Sisa':>{col_sisa}}"[:line_w], None))
            rows.append(("line", "─" * line_w, None))

            for hp, d in pelanggan_seller:
                nama = str(d.get("nama", "N/A"))[:col_nama]
                sisa = str(d.get("sisa", "-"))[:col_sisa]
                baris = f"{nama:<{col_nama}} {hp:<{col_hp}} {sisa:>{col_sisa}}"
                rows.append(("customer", baris[:line_w], hp))

            rows.append(("blank", "", None))

        for seller in self.sellers:
            pelanggan_seller = [
                (hp, self.pel[hp]) for hp in all_hp
                if hp in self.pel and self.pel[hp].get("seller") == seller
            ]
            add_seller_block(seller, pelanggan_seller)

        # Data dengan seller yang tidak ada di master seller tetap ditampilkan.
        seller_tidak_terdaftar = [
            (hp, self.pel[hp]) for hp in all_hp
            if hp in self.pel and self.pel[hp].get("seller") not in self.sellers
        ]
        add_seller_block("LAINNYA", seller_tidak_terdaftar)

        # Cari posisi baris nomor yang sedang dipilih.
        selected_row = 0
        for i, (_, _, hp) in enumerate(rows):
            if hp == sel_hp:
                selected_row = i
                break

        visible_h = max(1, h - 1)

        # Auto-scroll: kalau pilihan melewati bawah layar, layar ikut turun.
        if selected_row < self.scroll:
            self.scroll = selected_row
        elif selected_row >= self.scroll + visible_h:
            self.scroll = selected_row - visible_h + 1

        max_scroll = max(0, len(rows) - visible_h)
        self.scroll = max(0, min(self.scroll, max_scroll))

        # Render baris yang sedang terlihat.
        visible_rows = rows[self.scroll:self.scroll + visible_h]

        for y, (kind, line, hp) in enumerate(visible_rows):
            is_sel = (kind == "customer" and hp == sel_hp)

            if is_sel:
                fill_rect(win, y, 0, 1, line_w, curses.color_pair(7))
                attr = curses.color_pair(7) | curses.A_BOLD
            elif kind == "seller":
                attr = curses.color_pair(5) | curses.A_BOLD
            elif kind == "header":
                attr = curses.color_pair(2) | curses.A_BOLD
            elif kind == "line_bold":
                attr = curses.color_pair(2) | curses.A_BOLD
            else:
                attr = curses.color_pair(8)

            safe_addstr(win, y, 0, line[:line_w], attr)

        # Indikator scroll kecil di pojok kanan bawah.
        info = f" {self.sel_idx + 1}/{len(all_hp)} "
        if self.scroll > 0:
            info = "↑" + info
        if self.scroll < max_scroll:
            info = info + "↓"

        safe_addstr(win, h - 1, max(0, w - len(info) - 1), info[:w - 1], curses.color_pair(5) | curses.A_BOLD)

        win.refresh()

    # ── aksi ─────────────────────────────────────────
    def tambah(self):
        nama = kuota_input_text(self.stdscr, "Nama Pelanggan")
        if nama is None:
            return
            
        hp_raw = kuota_input_text(self.stdscr, "Nomor HP (angka)")
        if hp_raw is None:
            return
            
        # --- NORMALISASI SINKRON DENGAN CATATAN PAKET ---
        hp = _disp(_norm(hp_raw))
        
        # Validasi regex sama persis dengan _norm_hp di PaketLogic
        if not hp or not re.fullmatch(r"08\d{8,12}", hp):
            kuota_flash_message(self.stdscr, "✗ Nomor HP tidak valid (harus 08xx, 10-14 digit)", KRE)
            return

        seller = kuota_select_from_list(self.stdscr, "Pilih Seller", self.sellers)
        if seller is None:
            return
            
        sisa = kuota_input_text(self.stdscr, "Sisa Kuota", "")
        if sisa is None:
            return

        self.pel[hp] = {"nama": nama, "seller": seller, "sisa": sisa}
        self.db.save()
        self.db.log(f"KUOTA ADD | {hp} | {nama} | {seller} | {sisa}")

        all_hp = self.all_hp
        if hp in all_hp:
            self.sel_idx = all_hp.index(hp)
        kuota_flash_message(self.stdscr, f"✓ {nama} ditambahkan", KGR)


    def edit(self):
        all_hp = self.all_hp
        if not all_hp:
            return
        hp = all_hp[self.sel_idx]
        d  = self.pel[hp]

        nama = kuota_input_text(self.stdscr, "Nama Baru", d["nama"])
        if nama is None:
            return
        seller = kuota_select_from_list(self.stdscr, "Pilih Seller", self.sellers)
        if seller is None:
            seller = d["seller"]
        sisa = kuota_input_text(self.stdscr, "Sisa Kuota", str(d["sisa"]))
        if sisa is None:
            sisa = d["sisa"]

        self.pel[hp] = {"nama": nama, "seller": seller, "sisa": sisa}
        self.db.save()
        self.db.log(f"KUOTA EDIT | {hp} | {nama} | {seller} | {sisa}")
        kuota_flash_message(self.stdscr, f"✓ Data {nama} diperbarui", KGR)

    def hapus(self):
        all_hp = self.all_hp
        if not all_hp:
            return
        hp   = all_hp[self.sel_idx]
        nama = self.pel[hp]["nama"]
        if kuota_confirm_dialog(self.stdscr, f"Hapus {nama}?"):
            del self.pel[hp]
            self.db.save()
            self.db.log(f"KUOTA DEL | {hp} | {nama}")
            self.sel_idx = max(0, self.sel_idx - 1)
            kuota_flash_message(self.stdscr, f"✓ {nama} dihapus", KGR)

    def topup(self):
        all_hp = self.all_hp
        if not all_hp:
            return
        hp = all_hp[self.sel_idx]
        d  = self.pel[hp]
        sisa = kuota_input_text(
            self.stdscr,
            "Sisa Kuota Baru",
            str(d["sisa"])
        )
        if sisa is None:
            return
        d["sisa"] = sisa
        self.db.save()
        self.db.log(f"KUOTA TOPUP | {hp} | {d['nama']} | {sisa}")
        kuota_flash_message(self.stdscr, f"✓ Kuota {d['nama']} → {sisa}", KGR)

    def salin_semua_nomor(self):
        # Ambil nomor langsung dari key JSON db_kuota.json.
        # Jangan pakai tampilan/all_hp agar nomor yang tersalin sama persis
        # seperti yang tersimpan di JSON, tanpa normalisasi/format ulang.
        pelanggan_json = self.db.data.get("pelanggan", {})
        nomor = list(pelanggan_json.keys())

        if not nomor:
            kuota_flash_message(self.stdscr, "✗ Tidak ada nomor untuk disalin", KRE)
            return

        teks = "\n".join(str(hp) for hp in nomor)
        try:
            subprocess.run(
                ["termux-clipboard-set"],
                input=teks.encode("utf-8"),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=True
            )
            kuota_flash_message(self.stdscr, f"✓ {len(nomor)} nomor disalin sesuai JSON", KGR)
        except:
            kuota_flash_message(self.stdscr, "✗ Gagal salin clipboard", KRE)

    def cari(self):
        q = kuota_input_text(self.stdscr, "Cari Nama / HP / Seller", "")
        if q is None or not q:
            return
        q_lo = q.lower()
        hasil = []
        for hp, d in self.pel.items():
            if q_lo in (d["nama"] + hp + d["seller"]).lower():
                hasil.append(
                    f"{d['nama']:<18}  {hp:<14}  {d['seller']:<10}  {d['sisa']}"
                )
        if not hasil:
            kuota_flash_message(self.stdscr, "✗ Tidak ditemukan", KRE)
            return
        kuota_select_from_list(self.stdscr, f"Hasil Cari: '{q}'", hasil)

    def menu_seller(self):
        while True:
            choice = kuota_select_from_list(self.stdscr, "Menu Seller",
                                      ["1. Tambah Seller",
                                       "2. Edit Seller",
                                       "3. Hapus Seller",
                                       "0. Kembali"])
            if not choice or choice.startswith("0"):
                return
            if choice.startswith("1"):
                self._tambah_seller()
            elif choice.startswith("2"):
                self._edit_seller()
            elif choice.startswith("3"):
                self._hapus_seller()

    def _tambah_seller(self):
        nama = kuota_input_text(self.stdscr, "Nama Seller Baru")
        if not nama:
            return
        nama = nama.upper().strip()
        if nama not in self.sellers:
            self.sellers.append(nama)
            self.db.save()
            kuota_flash_message(self.stdscr, f"✓ Seller {nama} ditambahkan", KGR)

    def _edit_seller(self):
        lama = kuota_select_from_list(self.stdscr, "Pilih Seller", self.sellers)
        if not lama:
            return
        baru = kuota_input_text(self.stdscr, "Nama Baru", lama)
        if not baru:
            return
        baru = baru.upper().strip()
        idx  = self.sellers.index(lama)
        self.sellers[idx] = baru
        for d in self.pel.values():
            if d["seller"] == lama:
                d["seller"] = baru
        self.db.save()
        kuota_flash_message(self.stdscr, f"✓ Seller {lama} → {baru}", KGR)

    def _hapus_seller(self):
        if len(self.sellers) <= 1:
            kuota_flash_message(self.stdscr, "✗ Minimal satu seller", KRE)
            return
        hapus = kuota_select_from_list(self.stdscr, "Hapus Seller", self.sellers)
        if not hapus:
            return
        tujuan_list = [s for s in self.sellers if s != hapus]
        tujuan = kuota_select_from_list(self.stdscr, "Pindahkan ke Seller", tujuan_list)
        if not tujuan:
            return
        for d in self.pel.values():
            if d["seller"] == hapus:
                d["seller"] = tujuan
        self.sellers.remove(hapus)
        self.db.save()
        kuota_flash_message(self.stdscr,
                      f"✓ Seller {hapus} dihapus, pelanggan → {tujuan}", KGR)

    def handle_key(self, key):
        all_hp = self.all_hp
        n = len(all_hp)

        if key == curses.KEY_UP:
            self.sel_idx = max(0, self.sel_idx - 1)
        elif key == curses.KEY_DOWN:
            self.sel_idx = min(n - 1, self.sel_idx + 1) if n > 0 else 0
        elif key == curses.KEY_PPAGE:
            self.sel_idx = max(0, self.sel_idx - 10)
        elif key == curses.KEY_NPAGE:
            self.sel_idx = min(n - 1, self.sel_idx + 10) if n > 0 else 0
        elif key == curses.KEY_HOME:
            self.sel_idx = 0
        elif key == curses.KEY_END:
            self.sel_idx = max(0, n - 1)
        elif key == ord("1"):
            self.tambah()
        elif key == ord("2"):
            self.cari()
        elif key == ord("3"):
            self.menu_seller()
        elif key in (ord("e"), ord("E")):
            self.edit()
        elif key in (ord("h"), ord("H")):
            self.hapus()
        elif key in (ord("t"), ord("T")):
            self.topup()
        elif key in (ord("s"), ord("S")):
            self.salin_semua_nomor()

# ================= UI ENGINE =================
class App:
    def __init__(self, stdscr):
        self.s = stdscr
        self.paket = PaketLogic()
        self.hutang = HutangLogic()
        self.kuota_db = KuotaDatabase()
        self.kuota_tab = TabKuota(self.kuota_db, stdscr)
        self.modes = ["HUTANG", "KUOTA", "PAKET"]
        self.mode = "HUTANG" 
        self.idx = 0
        self.scroll = 0
        
        curses.start_color()
        curses.use_default_colors()
        curses.init_pair(1, curses.COLOR_BLACK, curses.COLOR_CYAN)
        curses.init_pair(2, curses.COLOR_CYAN, -1)
        curses.init_pair(3, curses.COLOR_GREEN, -1)
        curses.init_pair(4, curses.COLOR_RED, -1)
        curses.init_pair(5, curses.COLOR_YELLOW, -1)
        curses.init_pair(6, curses.COLOR_BLACK, curses.COLOR_GREEN)
        curses.init_pair(7, curses.COLOR_WHITE, curses.COLOR_BLUE)
        curses.init_pair(8, curses.COLOR_WHITE, -1)
        curses.init_pair(9, curses.COLOR_BLACK, curses.COLOR_YELLOW)
        init_kuota_colors()
        curses.curs_set(0)

    def input_box(self, title, fields):
        h, w = self.s.getmaxyx()
        pw = min(52, w-4); ph = len(fields)*2 + 5
        py, px = (h-ph)//2, (w-pw)//2
        
        pop = self.s.derwin(ph, pw, py, px)
        pop.keypad(1); curses.echo(); 
        
        try: curses.curs_set(1)
        except: pass

        pop.bkgd(' ', curses.color_pair(7))
        pop.erase()
        draw_box(pop, 0, 0, ph, pw, title=title, color=2)
        
        vals = {}
        for i, (key, label, default) in enumerate(fields):
            row = 2 + i*2
            safe_addstr(pop, row, 2, f"{label}:", curses.color_pair(5)|curses.A_BOLD)
            safe_addstr(pop, row, 2 + len(label) + 2, "_" * (pw - len(label) - 6), curses.color_pair(7))
            
            try: pop.move(row, 2 + len(label) + 2)
            except: pass
            
            try:
                inp = pop.getstr(max(1, pw - len(label) - 7)).decode('utf-8').strip()
                vals[key] = inp if inp else default
            except:
                vals[key] = default
            
        curses.noecho()
        try: curses.curs_set(0)
        except: pass
        return vals

    def msg_box(self, msg, color=3):
        h, w = self.s.getmaxyx()
        pw = min(len(msg) + 8, w-4); ph = 4
        py, px = (h-ph)//2, (w-pw)//2
        pop = self.s.derwin(ph, pw, py, px)
        pop.bkgd(' ', curses.color_pair(color))
        pop.erase()
        draw_box(pop, 0, 0, ph, pw, color=color)
        safe_addstr(pop, 1, 3, msg[:pw-4], curses.color_pair(color)|curses.A_BOLD)
        safe_addstr(pop, 2, 3, "(tekan tombol)", curses.color_pair(8))
        pop.refresh()
        self.s.getch()

    def confirm_box(self, msg):
        h, w = self.s.getmaxyx()
        pw = len(msg) + 10; ph = 5
        py, px = (h-ph)//2, (w-pw)//2
        pop = self.s.derwin(ph, pw, py, px)
        pop.bkgd(' ', curses.color_pair(9))
        pop.erase()
        draw_box(pop, 0, 0, ph, pw, title=" Konfirmasi ", color=9)
        safe_addstr(pop, 2, 3, msg, curses.color_pair(9)|curses.A_BOLD)
        safe_addstr(pop, 3, 3, "Y = Ya   N = Tidak", curses.color_pair(8))
        self.s.refresh()
        while True:
            ch = self.s.getch()
            if ch in (ord('y'), ord('Y')): return True
            if ch in (ord('n'), ord('N'), 27): return False

    def render(self):
        self.s.erase()
        h, w = self.s.getmaxyx()
        now = datetime.now()
        
        fill_rect(self.s, 0, 0, 1, w, curses.color_pair(1)|curses.A_BOLD)
        title = f" 💰 CATATAN ({self.mode}) "
        safe_addstr(self.s, 0, 1, title, curses.color_pair(1)|curses.A_BOLD)
        safe_addstr(self.s, 0, w - 22, f" {get_tanggal_id(now)} ", curses.color_pair(1))
        
        if self.mode == "PAKET":
            self.render_paket(h, w)
        elif self.mode == "KUOTA":
            self.render_kuota(h, w)
            return
        else:
            self.render_hutang(h, w)
            
        fill_rect(self.s, h-1, 0, 1, w, curses.color_pair(1))
        # MENAMBAHKAN TEKS [X] Dor XL KE FOOTER
        footer = "[A] + [E] ? [D] Hapus [C] Cek [Z] Zuber [X] Dor XL"
        if self.mode == "HUTANG": footer += "  [B] Bayar"
        elif self.mode == "PAKET": footer += "  [S] Salin"
        safe_addstr(self.s, h-1, 2, footer, curses.color_pair(1)|curses.A_BOLD)

    # ================= RENDER: CICILAN KUOTA =================
    def render_kuota(self, h, w):
        try:
            # Statistik KUOTA disamakan dengan tema PAKET/HUTANG.
            n_pel = len(self.kuota_db.pelanggan)
            n_seller = len(self.kuota_db.sellers)
            total_sisa = 0.0

            for d in self.kuota_db.pelanggan.values():
                try:
                    total_sisa += float(str(d.get("sisa", 0)).replace(",", "."))
                except:
                    pass

            if total_sisa > 0 and total_sisa == int(total_sisa):
                total_sisa_txt = str(int(total_sisa))
            else:
                total_sisa_txt = str(round(total_sisa, 2)) if total_sisa > 0 else "-"

            stat_text = f"  👥 {n_pel} Pelanggan  │  🧑‍💼 {n_seller} Seller  │  📶 Total Sisa: {total_sisa_txt}"
            fill_rect(self.s, 1, 0, 1, w, curses.color_pair(9) | curses.A_BOLD)
            safe_addstr(self.s, 1, 0, stat_text[:w - 1], curses.color_pair(9) | curses.A_BOLD)

            content_h = h - 4
            if content_h <= 0 or w <= 0:
                return

            sub = self.s.derwin(content_h, w, 2, 0)
            self.kuota_tab.draw(sub)

            # Footer KUOTA memakai bar tema utama Catatan.
            fill_rect(self.s, h - 1, 0, 1, w, curses.color_pair(1))
            footer = "[1] + [2] ? [3] Seller [E] Edit  [H] Hapus [T] Topup [S] Salin"
            safe_addstr(self.s, h - 1, 2, footer[:w - 3], curses.color_pair(1) | curses.A_BOLD)

        except Exception as e:
            safe_addstr(self.s, 5, 5, f"Error Render Kuota: {e}", curses.color_pair(4))

    # ================= RENDER: PAKET =================
    def render_paket(self, h, w):
        try:
            self.paket.check_expired()
            items = sorted(self.paket.data.items(), key=lambda x: x[1].get('last_update',''), reverse=True)
            
            total_p = len(items)
            aktif = sum(1 for k, d in items if d.get('counter', 0) > 0)
            exp_soon = sum(1 for k, d in items if 0 < self.paket.get_sisa_hari(d) <= 2)
            
            stat_text = f"  👥 {total_p} Pelanggan  │  📦 {aktif} Paket Aktif  │  ⚠ {exp_soon} Expiring Soon"
            fill_rect(self.s, 1, 0, 1, w, curses.color_pair(9)|curses.A_BOLD)
            safe_addstr(self.s, 1, 0, stat_text[:w-1], curses.color_pair(9)|curses.A_BOLD)
            
            list_w = max(28, min(38, w // 3))
            det_w = w - list_w
            content_h = h - 4 
            
            draw_box(self.s, 2, 0, content_h, list_w, "DAFTAR PELANGGAN")
            
            col_nama = max(5, list_w - 14 - 4) 
            
            safe_addstr(self.s, 3, 4, f"{'NAMA':<{col_nama}} {'STATUS':>10}", curses.color_pair(2)|curses.A_BOLD)
            try: self.s.hline(4, 1, curses.ACS_HLINE, list_w-2)
            except: pass
            
            max_rows = content_h - 5
            if self.idx < self.scroll: self.scroll = self.idx
            elif self.idx >= self.scroll + max_rows: self.scroll = self.idx - max_rows + 1
            
            for i, (k, d) in enumerate(items[self.scroll:self.scroll+max_rows]):
                row = 5 + i
                is_sel = (i == (self.idx - self.scroll))
                cnt = d.get('counter', 0)
                sisa_hari = self.paket.get_sisa_hari(d)
                
                if cnt == 0:
                    status_txt = "KOSONG"
                    color = curses.color_pair(8) 
                elif sisa_hari <= 2:
                    status_txt = f"{sisa_hari} HARI"
                    color = curses.color_pair(4) 
                else:
                    status_txt = f"{sisa_hari} HARI"
                    color = curses.color_pair(3) 
                
                if is_sel: 
                    attr = curses.color_pair(7) | curses.A_BOLD
                    fill_rect(self.s, row, 1, 1, list_w-2, curses.color_pair(7))
                    color = curses.color_pair(7) | curses.A_BOLD 
                else:
                    attr = color
                
                nama = d.get('nama', 'N/A')[:col_nama]
                line = f"{nama:<{col_nama}} {status_txt:>10}"
                safe_addstr(self.s, row, 4, line, attr)
                
            draw_box(self.s, 2, list_w, content_h, det_w, "DETAIL PAKET")
            
            if 0 <= self.idx < len(items):
                k, d = items[self.idx]
                y = 3
                x = list_w + 3
                
                safe_addstr(self.s, y, x, d.get('nama', 'N/A').upper(), curses.color_pair(5)|curses.A_BOLD)
                y += 1
                safe_addstr(self.s, y, x, f"📱 {k}", curses.color_pair(8))
                y += 2
                
                cnt = d.get('counter', 0)
                sisa_hari = self.paket.get_sisa_hari(d)
                
                if cnt == 0:
                    badge = " ○ KOSONG "
                    safe_addstr(self.s, y, x, badge, curses.color_pair(8)|curses.A_BOLD)
                elif sisa_hari <= 2:
                    badge = " ⚠ EXPIRING "
                    safe_addstr(self.s, y, x, badge, curses.color_pair(4)|curses.A_BOLD)
                else:
                    badge = " ● AKTIF "
                    safe_addstr(self.s, y, x, badge, curses.color_pair(3)|curses.A_BOLD)
                y += 2
                
                safe_addstr(self.s, y, x, "PROGRESS COUNTER", curses.color_pair(2)|curses.A_BOLD)
                y += 1
                
                pct = cnt / MAX_BELI if MAX_BELI > 0 else 0
                bar_w = det_w - 8
                if bar_w > 0:
                    filled = int(pct * bar_w)
                    bar = "█" * filled + "░" * (bar_w - filled)
                    safe_addstr(self.s, y, x, "[", curses.color_pair(8))
                    safe_addstr(self.s, y, x+1, bar[:bar_w], curses.color_pair(3) if pct > 0 else curses.color_pair(8))
                    safe_addstr(self.s, y, x+1+bar_w, "]", curses.color_pair(8))
                    safe_addstr(self.s, y, x+1+bar_w+2, f"{cnt}/{MAX_BELI}", curses.color_pair(5)|curses.A_BOLD)
                y += 2
                
                safe_addstr(self.s, y, x, f"{'Expired':<10}", curses.color_pair(8))
                exp_date = d.get('expired') or '-'
                if exp_date != '-':
                    try: 
                        dt_obj = datetime.strptime(exp_date, "%Y-%m-%d")
                        exp_str = dt_obj.strftime("%d %b %Y")
                    except: exp_str = exp_date
                else: exp_str = "-"
                safe_addstr(self.s, y, x+12, exp_str, curses.color_pair(4)|curses.A_BOLD)
                y += 1
                
                safe_addstr(self.s, y, x, f"{'Sisa Waktu':<10}", curses.color_pair(8))
                if cnt > 0:
                     safe_addstr(self.s, y, x+12, f"{sisa_hari} Hari Lagi", curses.color_pair(5)|curses.A_BOLD)
                else:
                     safe_addstr(self.s, y, x+12, "-", curses.color_pair(8))
                y += 2
                
                safe_addstr(self.s, y, x, "Tekan [A] untuk update beli", curses.color_pair(8))
        except Exception as e:
            safe_addstr(self.s, 5, 5, f"Error Render Paket: {e}", curses.color_pair(4))

    # ================= RENDER: HUTANG =================
    def render_hutang(self, h, w):
        items = sorted(self.hutang.data.items(), key=lambda x: -self.hutang.sisa(x[1]))
        
        n_orang = len(items)
        n_belum = sum(1 for k, d in items if self.hutang.sisa(d) > 0)
        total_rp = sum(self.hutang.sisa(d) for k, d in items)
        stat_text = f"  👥 {n_orang} Orang  │  ⚠ {n_belum} Belum Lunas  │  💸 Total: {self.hutang.fmt(total_rp)}"
        fill_rect(self.s, 1, 0, 1, w, curses.color_pair(9)|curses.A_BOLD)
        safe_addstr(self.s, 1, 0, stat_text[:w-1], curses.color_pair(9)|curses.A_BOLD)
        
        list_w = max(30, min(38, w // 3))
        det_w = w - list_w
        content_h = h - 4 
        
        draw_box(self.s, 2, 0, content_h, list_w, "DAFTAR HUTANG")
        
        col_no = 3; col_sisa = 13; col_nama = list_w - col_no - col_sisa - 4
        if col_nama < 5: col_nama = 5
        
        safe_addstr(self.s, 3, 2, f"  {'NAMA':<{col_nama}} {'SISA':>{col_sisa}}", curses.color_pair(2)|curses.A_BOLD)
        try: self.s.hline(4, 1, curses.ACS_HLINE, list_w-2)
        except: pass
        
        max_rows = content_h - 5
        if self.idx < self.scroll: self.scroll = self.idx
        elif self.idx >= self.scroll + max_rows: self.scroll = self.idx - max_rows + 1
        
        for i, (k, d) in enumerate(items[self.scroll:self.scroll+max_rows]):
            row = 5 + i
            is_sel = (i == (self.idx - self.scroll))
            lunas = self.hutang.sisa(d) == 0
            
            if is_sel: attr = curses.color_pair(7) | curses.A_BOLD
            elif lunas: attr = curses.color_pair(3)
            else: attr = curses.color_pair(8)
            
            if is_sel: fill_rect(self.s, row, 1, 1, list_w-2, curses.color_pair(7))
            
            nama = d.get('nama', 'N/A')[:col_nama]
            sisa_str = self.hutang.fmt(self.hutang.sisa(d))
            icon = "✓" if lunas else "●"
            
            line = f" {icon} {nama:<{col_nama}} {sisa_str:>{col_sisa}}"
            safe_addstr(self.s, row, 2, line, attr)
            
        draw_box(self.s, 2, list_w, content_h, det_w, "DETAIL")
        
        if 0 <= self.idx < len(items):
            k, d = items[self.idx]
            y = 3
            x = list_w + 3
            
            safe_addstr(self.s, y, x, d.get('nama', 'N/A').upper(), curses.color_pair(5)|curses.A_BOLD)
            y += 1
            
            lunas = self.hutang.sisa(d) == 0
            if lunas:
                badge = " ✓ LUNAS "
                safe_addstr(self.s, y, x, badge, curses.color_pair(6)|curses.A_BOLD)
            else:
                badge = " ● BELUM LUNAS "
                safe_addstr(self.s, y, x, badge, curses.color_pair(4)|curses.A_BOLD)
            y += 2
            
            safe_addstr(self.s, y, x, f"{'Total Hutang':<12}", curses.color_pair(8))
            safe_addstr(self.s, y, x+15, self.hutang.fmt(d.get('total',0)), curses.color_pair(4)|curses.A_BOLD)
            y += 1
            
            safe_addstr(self.s, y, x, f"{'Dibayar':<12}", curses.color_pair(8))
            safe_addstr(self.s, y, x+15, self.hutang.fmt(d.get('dibayar',0)), curses.color_pair(3)|curses.A_BOLD)
            y += 1
            
            pct = d['dibayar'] / d['total'] if d['total'] > 0 else 1
            bar_w = det_w - 8
            if bar_w > 0:
                filled = int(pct * bar_w)
                bar = "█" * filled + "░" * (bar_w - filled)
                safe_addstr(self.s, y, x, "[", curses.color_pair(8))
                safe_addstr(self.s, y, x+1, bar[:bar_w], curses.color_pair(3) if pct >= 1 else curses.color_pair(5))
                safe_addstr(self.s, y, x+1+bar_w, "]", curses.color_pair(8))
                safe_addstr(self.s, y, x+1+bar_w+2, f"{int(pct*100)}%", curses.color_pair(5)|curses.A_BOLD)
            y += 1
            
            safe_addstr(self.s, y, x, f"{'Sisa':<12}", curses.color_pair(8))
            safe_addstr(self.s, y, x+15, self.hutang.fmt(self.hutang.sisa(d)), curses.color_pair(4)|curses.A_BOLD)
            y += 1
            
            safe_addstr(self.s, y, x, f"Update: {d.get('update', '-')}", curses.color_pair(8))
            y += 2
            
            safe_addstr(self.s, y, x, "RIWAYAT", curses.color_pair(2)|curses.A_BOLD)
            y += 1
            try: self.s.hline(y, x, curses.ACS_HLINE, det_w-4)
            except: pass
            y += 1
            
            riwayat = d.get('riwayat', [])
            if isinstance(riwayat, list):
                for r in list(reversed(riwayat))[:10]:
                    nom = r.get('nominal', 0); tgl = r.get('tanggal', '')[:8]; sign, col = ("+", curses.color_pair(5)) if nom >= 0 else ("-", curses.color_pair(3)); safe_addstr(self.s, y, x, f"  {tgl}  {sign}{self.hutang.fmt(abs(nom))}", col); y += 1

    def run(self):
        while True:
            self.render()
            try: ch = self.s.getch()
            except: continue

            if self.mode == "KUOTA":
                if ch == ord('\t'):
                    cur = self.modes.index(self.mode) if self.mode in self.modes else 0
                    self.mode = self.modes[(cur + 1) % len(self.modes)]
                    self.idx = 0; self.scroll = 0
                elif ch in (ord('c'), ord('C')):
                    curses.endwin()
                    os.execv(sys.executable, [sys.executable, sys.argv[0], "--cek"])
                elif ch in (ord('z'), ord('Z')):
                    curses.endwin()
                    os.execv(sys.executable, [sys.executable, sys.argv[0], "--zuber"])
                # LOGIKA TOMBOL X DI TAB KUOTA UNTUK PINDAH KE DOR XL
                elif ch in (ord('x'), ord('X')):
                    curses.endwin()
                    os.chdir(os.path.expanduser("~/Dor XL"))
                    os.execv(sys.executable, [sys.executable, "main.py"])
                elif ch in (ord('q'), ord('Q'), 27):
                    break
                else:
                    self.kuota_tab.handle_key(ch)
                continue

            if self.mode == "PAKET":
                items = sorted(self.paket.data.items(), key=lambda x: x[1].get('last_update',''), reverse=True)
            else:
                items = sorted(self.hutang.data.items(), key=lambda x: -self.hutang.sisa(x[1]))
            
            total_items = len(items)

            if ch == curses.KEY_UP:
                self.idx = max(0, self.idx - 1)
            elif ch == curses.KEY_DOWN:
                self.idx = min(total_items - 1, self.idx + 1)
            elif ch == ord('\t'):
                cur = self.modes.index(self.mode) if self.mode in self.modes else 0
                self.mode = self.modes[(cur + 1) % len(self.modes)]
                self.idx = 0; self.scroll = 0
            
            elif ch in (ord('a'), ord('A')):
                if self.mode == "PAKET":
                    v = self.input_box("TAMBAH PAKET", [("nama","Nama",""), ("hp","No HP","")])
                    if v['nama'] and v['hp']: self.msg_box(self.paket.add_update(v['nama'], v['hp']))
                else:
                    v = self.input_box("TAMBAH HUTANG", [("nama","Nama",""), ("jml","Nominal","0")])
                    if v['nama'] and v['jml']:
                        ok, msg = self.hutang.add(v['nama'], v['jml'])
                        self.msg_box(msg, 3 if ok else 4)
            
            elif ch in (ord('e'), ord('E')):
                if 0 <= self.idx < len(items):
                    k, d = items[self.idx]
                    if self.mode == "PAKET":
                        v = self.input_box("EDIT PAKET", [
                            ("nama","Nama",d['nama']),
                            ("cnt","Counter",str(d['counter'])),
                            ("hari","Hari",str(self.paket.get_sisa_hari(d)))
                        ])

                        if v['nama']: d['nama'] = v['nama']
                        if v['cnt'].isdigit(): d['counter'] = min(int(v['cnt']), MAX_BELI)

                        if v['hari'].isdigit():
                            hari = int(v['hari'])
                            d['expired'] = "" if hari <= 0 else (
                                datetime.now().date() + timedelta(days=hari-1)
                            ).strftime("%Y-%m-%d")

                        self.paket.save()
                        self.msg_box("Tersimpan!")
                    else:
                        h, w = self.s.getmaxyx()
                        pw = 48; ph = 9
                        py, px = (h-ph)//2, (w-pw)//2
                        
                        pop = self.s.derwin(ph, pw, py, px)
                        pop.keypad(1)
                        pop.bkgd(' ', curses.color_pair(7))
                        pop.erase()
                        draw_box(pop, 0, 0, ph, pw, title=" EDIT NOMINAL ", color=2)
                        
                        safe_addstr(pop, 1, 2, f"Orang  : {d['nama'].upper()}", curses.color_pair(5)|curses.A_BOLD)
                        safe_addstr(pop, 2, 2, f"Total  : {self.hutang.fmt(d['total'])}", curses.color_pair(4)|curses.A_BOLD)
                        safe_addstr(pop, 3, 2, f"Sisa   : {self.hutang.fmt(self.hutang.sisa(d))}", curses.color_pair(4))
                        safe_addstr(pop, 5, 2, "[1] Tambah nominal", curses.color_pair(8))
                        safe_addstr(pop, 6, 2, "[2] Kurangi nominal", curses.color_pair(8))
                        safe_addstr(pop, 7, 2, "[3] Ubah total langsung  [ESC] Batal", curses.color_pair(8))
                        pop.refresh()
                        
                        mode_ed = None
                        while True:
                            c = self.s.getch()
                            if c == ord('1'): mode_ed = "tambah"; break
                            elif c == ord('2'): mode_ed = "kurangi"; break
                            elif c == ord('3'): mode_ed = "ubah"; break
                            elif c == 27: break
                        
                        if mode_ed:
                            pop.erase()
                            pop.refresh()
                            
                            hint = str(int(d['total'])) if mode_ed == "ubah" else "0"
                            v = self.input_box(f"EDIT ({mode_ed.upper()})", [("nominal","Nominal",hint)])
                            if v['nominal']:
                                ok, msg = self.hutang.edit(k, mode_ed, v['nominal'])
                                self.msg_box(msg, 3 if ok else 4)

            elif ch in (ord('b'), ord('B')) and self.mode == "HUTANG":
                if 0 <= self.idx < len(items):
                    k, d = items[self.idx]
                    s = self.hutang.sisa(d)
                    if s <= 0:
                        self.msg_box("Sudah LUNAS!", 3)
                    else:
                        v = self.input_box("BAYAR", [("jml","Nominal",str(int(s)))])
                        if v['jml']:
                            ok, msg = self.hutang.bayar(k, v['jml'])
                            self.msg_box(msg, 3 if ok else 4)

            elif ch in (ord('s'), ord('S')) and self.mode == "PAKET":
                nomor_paket = list(self.paket.data.keys())
                if not nomor_paket:
                    self.msg_box("Tidak ada nomor!", 4)
                else:
                    teks = "\n".join(str(hp) for hp in nomor_paket)
                    try:
                        subprocess.run(["termux-clipboard-set"], input=teks.encode("utf-8"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=True)
                        self.msg_box(f"✓ {len(nomor_paket)} nomor disalin!", 3)
                    except:
                        self.msg_box("✗ Gagal salin clipboard", 4)

            elif ch in (ord('d'), ord('D')):
                if 0 <= self.idx < len(items):
                    k, d = items[self.idx]
                    if self.confirm_box(f"Hapus {d.get('nama', 'ini')}?"):
                        if self.mode == "PAKET":
                            if k in self.paket.data: del self.paket.data[k]
                            self.paket.save()
                        else:
                            if k in self.hutang.data: del self.hutang.data[k]
                            self.hutang.save()
                        
                        if self.idx >= len(items) - 1:
                            self.idx = max(0, self.idx - 1)
                        
                        self.msg_box("Terhapus!", 3)

            # === INTEGRASI NAVIGASI ANTAR SCRIPT ===
            elif ch in (ord('c'), ord('C')):
                curses.endwin()
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--cek"])

            elif ch in (ord('z'), ord('Z')):
                curses.endwin()
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--zuber"])

            # LOGIKA TOMBOL X DI TAB PAKET/HUTANG UNTUK PINDAH KE DOR XL
            elif ch in (ord('x'), ord('X')):
                curses.endwin()
                os.chdir(os.path.expanduser("~/Dor XL"))
                os.execv(sys.executable, [sys.executable, "main.py"])

            elif ch in (ord('q'), ord('Q'), 27):
                break

# ================= MAIN KIOS (ORIGINAL) =================
def main():
    try:
        curses.wrapper(lambda s: App(s).run())
    except Exception as e:
        with open("error_log.txt", "w") as f:
            f.write(traceback.format_exc())
        print(f"\nTerjadi error: {e}")
        print("Detail error disimpan di file 'error_log.txt'")

# ==============================================
# BAGIAN 3: ZUBER JAYA POS — MODULAR CONSOLE UI (DITAMBAHKAN TANPA MENGUBAH APAPUN)
# ==============================================

# ================= IMPORTS (dari modul eksternal — pastikan file database.py, products.py, dll ada) =================
from database import (
    init_database,
    get_connection,
    backup_database,
    restore_database,
    integrity_check,
    optimize_database,
    database_info
)

from products import (
    import_default_products,
    import_default_categories,
    add_product,
    list_products,
    product_center,
    delete_category
)

from transaksi import (
    tambah_transaksi,
    list_transaksi,
    cari_transaksi
)

from laporan import dashboard_laporan

from utils import (
    clear,
    confirm,
    error,
    frame,
    input_int,
    pause,
    success,
    warning,
    dashboard_box,
    console
)


# ==========================================
# DASHBOARD
# ==========================================

from datetime import datetime

def dashboard_ringkas():

    conn = get_connection()
    cur = conn.cursor()

    today = datetime.now().strftime(
        "%Y-%m-%d"
    )

    month = datetime.now().strftime(
        "%Y-%m"
    )

    cur.execute("""
    SELECT
        COUNT(*) trx,
        COALESCE(SUM(jual),0) omzet,
        COALESCE(SUM(modal),0) modal,
        COALESCE(SUM(laba),0) laba
    FROM transactions
    WHERE substr(tanggal,1,10)=?
    """,
    (today,)
    )

    hari = cur.fetchone()

    cur.execute("""
    SELECT
        COUNT(*) trx,
        COALESCE(SUM(jual),0) omzet,
        COALESCE(SUM(laba),0) laba
    FROM transactions
    WHERE substr(tanggal,1,7)=?
    """,
    (month,)
    )

    bulan = cur.fetchone()

    conn.close()

    dashboard_box(
        hari,
        bulan
    )


# ==========================================
# MENU PRODUK
# ==========================================

def menu_produk():

    while True:

        clear()

        frame(
    "📦 PRODUCT CENTER",
    f"""
📋    Daftar Produk      [1]

➕    Tambah Produk      [2]

🏆    Produk Terlaris    [3]

🗑     Hapus Kategori     [4]

────────────────────────

  📦 Total Produk : {len(list_products())}

↩ Kembali                [0]
"""
)

        pilih = input(
            "\n➜ Pilih Menu : "
        ).strip()

        if pilih == "1":

            product_center()

        elif pilih == "2":

            clear()
            add_product()
            pause()

        elif pilih == "3":

            clear()

            from transaksi import produk_terlaris

            data = produk_terlaris()

            if not data:

                warning(
                    "Belum ada transaksi."
                )

            else:

                frame(
                    "🏆 PRODUK TERLARIS",
                    "\n".join(
                        f"{i}. {row['produk']} ({row['jumlah']}x)"
                        for i, row in enumerate(data, start=1)
                    )
                )

            pause()
            
        elif pilih == "4":

            clear()
            delete_category()

        elif pilih == "0":

            return

        else:

            warning(
                "Menu tidak tersedia."
            )

            pause()
#Singkron data produk
def sync_master_data():

    try:

        import_default_categories()

        tambah, update = (
            import_default_products()
        )

        success(
            f"Sinkronisasi selesai.\n"
            f"Tambah : {tambah}\n"
            f"Update : {update}"
        )

    except Exception as e:

        error(
            f"Gagal sinkronisasi: {e}"
        )

# ==========================================
# MAINTENANCE
# ==========================================

def menu_maintenance():

    while True:

        clear()

        info_db = database_info()

        frame(
            "🛠 MAINTENANCE",
            f"""
📦 Produk     : {info_db['produk']}
🧾 Transaksi  : {info_db['transaksi']}

[1] Optimize Database
[2] Backup Database
[3] Restore Backup
[4] Integrity Check
[5] Sinkronisasi Produk

[0] Kembali
"""
        )

        pilih = input(
            "\n➜ Pilih : "
        ).strip()

        if pilih == "1":

            optimize_database()

            success(
                "Database berhasil dioptimasi."
            )

            pause()

        elif pilih == "2":

            hasil = backup_database()

            success(
                f"Backup tersimpan:\n{hasil}"
            )

            pause()

        elif pilih == "3":

            from pathlib import Path

            files = sorted(
                Path("data/backup").glob("*.db"),
                reverse=True
            )

            if not files:

                warning(
                    "Backup tidak ditemukan."
                )

                pause()
                continue

            clear()

            print()

            for i, file in enumerate(
                files,
                start=1
            ):
                print(
                    f"{i}. {file.name}"
                )

            no = input_int(
                "\nPilih Backup : "
            )

            if no < 1 or no > len(files):

                warning(
                    "Pilihan tidak valid."
                )

                pause()
                continue

            if not confirm(
                "Restore database?"
            ):
                continue

            restore_database(
                str(files[no - 1])
            )

            success(
                "Restore berhasil."
            )

            pause()

        elif pilih == "4":

            if integrity_check():

                success(
                    "Database sehat."
                )

            else:

                error(
                    "Database bermasalah."
                )

            pause()
        
        elif pilih == "5":

            sync_master_data()

            pause()

        elif pilih == "0":

            return

        else:

            warning(
                "Menu tidak tersedia."
            )

            pause()

# ==========================================
# MENU UTAMA (FULL STABIL)
# ==========================================
def menu_utama():
    while True:
        try:
            clear()
            dashboard_ringkas()
            # Menyatukan navigasi dengan input yang bersih
            pilih = input("\n➜ Pilih Menu Zuber Jaya : ").strip().lower()

            if pilih in ["1", "01"]:
                tambah_transaksi()
            elif pilih in ["2", "02"]:
                clear()
                list_transaksi()
            elif pilih in ["3", "03"]:
                clear()
                dashboard_laporan()
            elif pilih in ["4", "04"]:
                menu_produk()
            elif pilih in ["5", "05"]:
                menu_maintenance()
                
            # === Navigasi Super Cepat Antar Modul ===
            elif pilih in ["6", "06", "c", "catatan"]:
                print("\n🚀 Beralih ke CATATAN...")
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--catatan"])
            elif pilih in ["7", "07", "k", "kuota"]:
                print("\n📶 Beralih ke CEK KUOTA XL...")
                os.execv(sys.executable, [sys.executable, sys.argv[0], "--cek"])
            elif pilih in ["8", "08", "x", "dor"]:
                print("\n🚀 Beralih ke DOR XL...")
                os.chdir(os.path.expanduser("~/Dor XL"))
                os.execv(sys.executable, [sys.executable, "main.py"])
                
            # === Keluar ===
            elif pilih in ["0", "00", "q"]:
                clear()
                success("Terima kasih menggunakan ZUBER JAYA POS. Sampai jumpa!")
                return
            elif pilih == "":
                # Kosong = Refresh dashboard (sangat berguna jika layar HP ter-resize)
                continue
            else:
                warning("Pilihan tidak valid. Silakan masukkan angka menu yang tersedia.")
                pause()

        # Sistem Pertahanan (Anti-Crash)
        except KeyboardInterrupt:
            warning("\n⚠️  Aksi dibatalkan secara paksa. Kembali ke Dashboard Zuber Jaya...")
            pause()
        except Exception as e:
            import traceback
            traceback.print_exc()
            error(f"\nTerjadi kesalahan fatal sistem: {e}")
            pause()


# ==========================================
# START
# ==========================================

def start():

    clear()

    try:

        init_database()

    except Exception as e:

        error(
            f"Gagal inisialisasi database: {e}"
        )

        return

    if not integrity_check():

        error(
            "Database terdeteksi bermasalah."
        )

        return

    try:

        import_default_categories()

        import_default_products()

    except Exception as e:

        warning(
            f"Import data default gagal: {e}"
        )

    menu_utama()


# ==========================================
# LAUNCHER GABUNGAN FINAL — SUPER USER-FRIENDLY
# ==========================================

def show_menu():
    w = min(shutil.get_terminal_size().columns - 2, 50)

    print("┌" + "─"*(w-2) + "┐")
    print("│" + " PILIH MODE TAMPILAN ".center(w-2) + "│")
    print("├" + "─"*(w-2) + "┤")
    print("│ [1] CATATAN".ljust(w-1) + "│")
    print("│ [2] ZUBER JAYA".ljust(w-1) + "│")
    print("│ [3] CEK KUOTA".ljust(w-1) + "│")
    print("│ [4] DOR XL".ljust(w-1) + "│")
    print("│ [0] KELUAR".ljust(w-1) + "│")
    print("└" + "─"*(w-2) + "┘")


if __name__ == "__main__":
    # === SUPPORT MODE LANGSUNG VIA ARG ===
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower().lstrip("-/")
        if arg in ("catatan", "cat", "CATATAN"):
            main()
            sys.exit(0)
        elif arg in ("cek", "cekkuota", "c", "kuota", "cek kuota"):
            run_cek_kuota()
            sys.exit(0)
        elif arg in ("zuber", "pos", "z", "zuber jaya", "zuberjaya"):
            start()
            sys.exit(0)
        # unknown arg -> fall to interactive menu

    show_menu()

    while True:
        pilihan = input("➜ Pilih mode (1 / 2 / 3 / 4 / 0) : ").strip()

        if pilihan in ("1", "01"):
            print("\n🚀 Menjalankan CATATAN + CEK KUOTA XL (via tombol [C]/[Z]/[X]) ...\n")
            try:
                main()
            except KeyboardInterrupt:
                print("\n👋 Kembali ke launcher...")
            except Exception as e:
                print(f"\n❌ Error saat menjalankan Catatan: {e}")
                import traceback
                traceback.print_exc()
            print("\n" + "─" * 50)
            show_menu()

        elif pilihan in ("2", "02"):
            print("\n🚀 Menjalankan ZUBER JAYA POS (dengan integrasi Kios & Dor XL) ...\n")
            try:
                start()
            except KeyboardInterrupt:
                print("\n👋 Kembali ke launcher...")
            except Exception as e:
                print(f"\n❌ Error saat menjalankan Zuber Jaya POS: {e}")
                import traceback
                traceback.print_exc()
            print("\n" + "─" * 50)
            show_menu()

        elif pilihan in ("3", "03"):
            print("\n📶 Menjalankan CEK KUOTA XL STANDALONE ...\n")
            print("   Mode: XCP (default) | Ketik 'm' untuk ganti mode")
            print("   Ketik 'q' untuk kembali ke launcher.\n")
            try:
                run_cek_kuota()
            except KeyboardInterrupt:
                print("\n👋 Kembali ke launcher...")
            except Exception as e:
                print(f"\n❌ Error saat menjalankan Cek Kuota: {e}")
                import traceback
                traceback.print_exc()
            print("\n" + "─" * 50)
            show_menu()

        # TAMBAHAN UNTUK DOR XL
        elif pilihan in ("4", "04", "x", "X"):
            print("\n🚀 Beralih ke DOR XL...\n")
            os.chdir(os.path.expanduser("~/Dor XL"))
            os.execv(sys.executable, [sys.executable, "main.py"])

        elif pilihan in ("0", "00", "q", "quit", "exit"):
            print("\n" + "═" * 72)
            print("👋  Terima kasih telah menggunakan aplikasi.")
            print("   Semua komponen berjalan mandiri tanpa saling mengganggu.")
            print("═" * 72 + "\n")
            sys.exit(0)

        else:
            print("❓ Pilihan tidak valid. Silakan pilih 1, 2, 3, 4, atau 0.")
