# -*- coding: utf-8 -*-
"""
酒鬼女神的酒诡 (PUKEY GODDESS SHOT TRICK) 作弊菜单
=====================================================
功能:
  1. 存档编辑: 金币/等级/经验/醉酒上限/手牌数/全部解锁/灵魂/钥匙/技能/结局/搜索次数...
     任意属性都能改 (通用编辑器), 修改后自动备份并写回.
  2. 实时内存: 附着游戏进程, 数值扫描/筛选/写入 (金币, 醉酒, 等级...)
     另有"存档对象定位"(按存档数值特征搜索内存里的存档对象).
  3. 备份管理: 自动备份/手动备份/一键恢复.
  4. 工具: 启动游戏, 打开存档目录, 实时日志.

存档格式: UE 5.4+ GVAS (PROPERTY_TAG_COMPLETE_TYPE_NAME), 已验证 5.8.4 CL58902052
游戏版本: 酒鬼女神的酒诡 / Steam AppID 4150720
"""
import os
import sys
import json
import base64
import time
import uuid
import shutil
import struct
import ctypes
import ctypes.wintypes as wt
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

FROZEN = getattr(sys, "frozen", False)
# 资源目录: 打包后是 PyInstaller 解包目录; 运行时写的东西放 exe 旁边
RES_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.dirname(sys.executable) if FROZEN else RES_DIR
HERE = RES_DIR
sys.path.insert(0, HERE)
import gvas  # noqa: E402
import skin  # noqa: E402

APP_TITLE = "酒鬼女神的酒诡 · 作弊菜单 v2.0.0"
APPID = "4150720"
PROC_NAME = "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
SAVE_DIR = os.path.join(os.environ.get("USERPROFILE", ""),
                        "AppData", "LocalLow", "AllianceArts", "PUKEY_GODDESS_SHOT_TRICK")
# 打包版把备份/配置放 %LOCALAPPDATA%\PUKEY_CheatMenu，免得在桌面生成文件夹
DATA_DIR = (os.path.join(os.environ.get("LOCALAPPDATA", APP_DIR), "PUKEY_CheatMenu")
            if FROZEN else APP_DIR)
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")

# ---------------------------------------------------------------- 属性说明
PROP_INFO = {
    "SaveDataVersion":              ("存档版本", "只读"),
    "ClearRoundIndex":              ("通关回合数", "历史最高推进的回合"),
    "GameLevel":                    ("游戏关卡", "当前进度关卡"),
    "EachRoundWinCounts":           ("各回合胜场", "map<回合, 胜场>"),
    "UnlockedDrinkIDs":             ("已解锁饮品", "数组"),
    "CurrentSkillItemIDs":          ("当前技能道具", "本局携带"),
    "SkillItemRanks":               ("技能等级", "map<技能, 等级>"),
    "SeenSkillRanks":               ("已见技能等级", "map<技能, 等级>"),
    "AchievedEndingIDs":            ("已达成结局", "数组"),
    "EndingIDsReachedThisRun":      ("本局到达结局", "数组"),
    "bHasSeenFamRuleSuggest":       ("看过酒馆规则提示", "布尔"),
    "bHasSeenFirstPlayHelp":        ("看过新手帮助", "布尔"),
    "bHasSeenLevelHelp":            ("看过关卡帮助", "布尔"),
    "bHasSeenFamTrickHelp":         ("看过牌技帮助", "布尔"),
    "AcquiredTipIDs":               ("已获得提示", "数组<Name>"),
    "ReadTipIDs":                   ("已阅读提示", "数组<Name>"),
    "bHasWonAgainstFam":            ("赢过老板娘", "布尔"),
    "AlcoholMax":                   ("醉酒值上限", "核心作弊项"),
    "PersistentAlcoholMaxBonus":    ("醉酒上限永久加成", "核心作弊项"),
    "Coins":                        ("金币", "核心作弊项"),
    "LP":                           ("剩余生命（蜡烛）", "LP"),
    "InitialActiveTrickCount":      ("初始发牌张数", "越大手牌越多"),
    "PlayerLevel":                  ("玩家等级", "核心作弊项"),
    "TotalXP":                      ("总经验", "核心作弊项"),
    "bBarDrinkBonusPending":        ("酒馆饮酒加成待触发", "布尔"),
    "LastSavedTime":                ("最后存档时间", "只读"),
    "AcquiredSoulCounts":           ("已获得灵魂", "map<灵魂, 数量>"),
    "EverAcquiredKeyItemIDs":       ("曾获得钥匙道具", "KEY_SILVER / KEY_GOLD"),
    "RecentAcquiredSoulIDs":        ("最近获得灵魂", "数组<Name>"),
    "SearchState":                  ("搜索(场景)状态", "结构体"),
}

C = {
    "bg": "#14161b", "bg2": "#1b1e25", "bg3": "#232833",
    "fg": "#e6e9ef", "dim": "#9aa4b2", "acc": "#f0b429",
    "acc2": "#5b8def", "ok": "#3fbf6f", "warn": "#e0562f",
}


def log(msg):
    print("[cheat] " + str(msg))


def human_time(ts):
    try:
        return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
    except Exception:
        return str(ts)


def fmt_value(p):
    if p is None:
        return "-"
    t = p.type.name if p.type else "?"
    if t == "BoolProperty":
        return "开" if (p.flags & gvas.FLAG_BOOL_TRUE) else "关"
    if not p.parsed:
        return "<未解析 %d 字节>" % (p.size)
    v = p.value
    if isinstance(v, gvas.Struct):
        if v.props is None:
            if v.struct_path.endswith("DateTime"):
                ticks = struct.unpack("<Q", v.raw)[0] if v.raw and len(v.raw) == 8 else 0
                return "DateTime(%d)" % ticks
            return "<%s 原始>" % v.struct_path
        return "{%d 项}" % len(v.props)
    if isinstance(v, gvas.MapVal):
        s = ", ".join("%s=%s" % (k, x) for k, x in v.pairs[:6])
        return "{%s%s}" % (s, ", ..." if len(v.pairs) > 6 else "")
    if isinstance(v, list):
        s = ", ".join(str(x) for x in v[:10])
        return "[%s%s]" % (s, ", ..." if len(v) > 10 else "")
    if t == "StrProperty":
        return '"%s"' % v
    return str(v)


class Config:
    def __init__(self):
        self.data = {"save_dir": SAVE_DIR, "game_path": "", "hotkeys": True}
        try:
            if os.path.exists(CONFIG_PATH):
                self.data.update(json.load(open(CONFIG_PATH, encoding="utf-8")))
        except Exception:
            pass

    def save(self):
        os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
        tmp = CONFIG_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, CONFIG_PATH)


CFG = Config()


def save_path(game="GameData.sav"):
    return os.path.join(CFG.data.get("save_dir") or SAVE_DIR, game)


def ensure_dirs():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    os.makedirs(CFG.data.get("save_dir") or SAVE_DIR, exist_ok=True)


def backup_file(path, tag=""):
    """备份存档, 返回备份路径"""
    ensure_dirs()
    if not os.path.exists(path):
        return None
    base = os.path.basename(path)
    name = "%s_%s%s" % (os.path.splitext(base)[0],
                        time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:8], ("_" + tag) if tag else "")
    dst = os.path.join(BACKUP_DIR, name + ".sav")
    shutil.copy2(path, dst)
    return dst


def write_save(save_obj, path, backup_tag="auto", tag=None):
    """原子写入存档: 先备份 -> 写 tmp -> 替换"""
    if tag is not None:
        backup_tag = tag
    ensure_dirs()
    data = save_obj.serialize()
    if len(data) < 256:
        raise ValueError("序列化结果异常, 已中止写入")
    if os.path.exists(path):
        backup_file(path, backup_tag)
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    os.replace(tmp, path)
    log("已写入 %s (%d 字节)" % (path, len(data)))
    return len(data)


# ------------------------------------------------- 运行中改档的"退出后补写"
def game_running():
    return bool(find_pids(PROC_NAME))


def pending_state():
    pd = CFG.data.get("pending")
    if not isinstance(pd, dict):
        pd = {}
    pd.setdefault("ints", {})
    pd.setdefault("unlock", False)
    pd.setdefault("presets", [])
    pd.setdefault("bytes", "")
    CFG.data["pending"] = pd
    return pd


def pending_empty():
    pd = pending_state()
    return not (pd["ints"] or pd["unlock"] or pd["presets"] or pd["bytes"])


def queue_pending(ints=None, unlock=False, presets=None, raw_bytes=None):
    """登记要在游戏退出后写回存档的改动 (游戏运行中直接改档会被覆盖)."""
    pd = pending_state()
    if ints:
        for k, v in ints.items():
            pd["ints"][k] = int(v)
    if unlock:
        pd["unlock"] = True
    for name in (presets or []):
        if name not in pd["presets"]:
            pd["presets"].append(name)
    if raw_bytes is not None:
        pd["bytes"] = base64.b64encode(raw_bytes).decode("ascii")
    CFG.save()


def apply_pending():
    """游戏退出后调用: 把登记的改动写回存档. 返回提示文本或 None."""
    if pending_empty():
        return None
    pd = pending_state()
    path = save_path("GameData.sav")
    ensure_dirs()
    if pd["bytes"]:
        data = base64.b64decode(pd["bytes"])
        if os.path.exists(path):
            backup_file(path, "pending")
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    save, _path = load_game_save()
    for k, v in pd["ints"].items():
        save.set_int(k, v)
    changed = []
    if pd["unlock"]:
        changed += preset_unlock(save)
    for name in pd["presets"]:
        fn = {"souls": preset_souls, "endings": preset_endings, "rounds": preset_rounds}.get(name)
        if fn and fn(save):
            changed.append(name)
    write_save(save, path, tag="pending")
    parts = []
    if pd["ints"]:
        parts.append(", ".join("%s=%d" % kv for kv in pd["ints"].items()))
    if changed:
        parts.append(" / ".join(changed))
    CFG.data["pending"] = {"ints": {}, "unlock": False, "presets": [], "bytes": ""}
    CFG.save()
    return "游戏已退出, 改动已写回存档: " + "; ".join(parts) if parts else "已写回存档"


# ================================================================ 进程/内存
class Win:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    PROCESS_ALL_ACCESS = 0x1F0FFF
    PROCESS_VM_READ = 0x0010
    PROCESS_VM_WRITE = 0x0020
    PROCESS_VM_OPERATION = 0x0008
    PROCESS_QUERY_INFORMATION = 0x0400

    MEM_COMMIT = 0x1000
    PAGE_GUARD = 0x100
    PAGE_NOACCESS = 0x01
    PAGE_READONLY = 0x02
    PAGE_READWRITE = 0x04
    PAGE_WRITECOPY = 0x08
    PAGE_EXECUTE_READ = 0x20
    PAGE_EXECUTE_READWRITE = 0x40
    PAGE_EXECUTE_WRITECOPY = 0x80


def _init_prototypes():
    k = Win.k32
    k.OpenProcess.restype = wt.HANDLE
    k.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k.GetExitCodeProcess.restype = wt.BOOL
    k.CloseHandle.restype = wt.BOOL
    k.CloseHandle.argtypes = [wt.HANDLE]
    k.ReadProcessMemory.restype = wt.BOOL
    k.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                    ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k.WriteProcessMemory.restype = wt.BOOL
    k.WriteProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                     ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    k.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p,
                                 ctypes.POINTER(MEMORY_BASIC_INFORMATION), ctypes.c_size_t]
    k.CreateToolhelp32Snapshot.restype = wt.HANDLE
    k.CreateToolhelp32Snapshot.argtypes = [wt.DWORD, wt.DWORD]
    k.Process32First.restype = wt.BOOL
    k.Process32First.argtypes = [wt.HANDLE, ctypes.c_void_p]
    k.Process32Next.restype = wt.BOOL
    k.Process32Next.argtypes = [wt.HANDLE, ctypes.c_void_p]


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p),
                ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD),
                ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD),
                ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


_init_prototypes()


def find_pids(name):
    """Toolhelp32 枚举进程"""
    class PROCESSENTRY32(ctypes.Structure):
        _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD),
                    ("th32ProcessID", wt.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                    ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                    ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                    ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_char * 260)]
    k = Win.k32
    snap = k.CreateToolhelp32Snapshot(0x2, 0)
    if snap in (0, None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    pe = PROCESSENTRY32()
    pe.dwSize = ctypes.sizeof(pe)
    out = []
    try:
        if k.Process32First(snap, ctypes.byref(pe)):
            while True:
                nm = pe.szExeFile.decode("mbcs", "replace")
                if nm.lower() == name.lower():
                    out.append(pe.th32ProcessID)
                if not k.Process32Next(snap, ctypes.byref(pe)):
                    break
    finally:
        k.CloseHandle(snap)
    return out


class Process:
    """读写目标进程内存"""

    def __init__(self):
        self.h = None
        self.pid = 0
        self.name = ""
        self.error = ""
        self.generation = 0

    @property
    def alive(self):
        code = wt.DWORD()
        return bool(self.h and Win.k32.GetExitCodeProcess(self.h, ctypes.byref(code)) and code.value == 259)

    def attach(self, name=PROC_NAME, pid=None):
        self.detach()
        self.error = "游戏未运行，请先启动游戏"
        cands = [pid] if pid else find_pids(name)
        for cpid in cands:
            h = Win.k32.OpenProcess(Win.PROCESS_VM_READ | Win.PROCESS_VM_WRITE | Win.PROCESS_VM_OPERATION | Win.PROCESS_QUERY_INFORMATION, False, cpid)
            if h:
                self.h = h
                self.pid = cpid
                self.name = name
                self.error = ""
                self.generation += 1
                return True
            code = ctypes.get_last_error()
            self.error = ("访问被拒绝：请让游戏和本工具使用相同权限运行" if code == 5 else "连接失败 (Windows %d)" % code)
        return False

    def detach(self):
        if self.h:
            try:
                Win.k32.CloseHandle(self.h)
            except Exception:
                pass
        self.h = None
        self.pid = 0

    def regions(self):
        """枚举可读的已提交内存区"""
        k = Win.k32
        mbi = MEMORY_BASIC_INFORMATION()
        addr = 0
        out = []
        while k.VirtualQueryEx(self.h, ctypes.c_void_p(addr), ctypes.byref(mbi),
                               ctypes.sizeof(mbi)):
            base = int(mbi.BaseAddress or 0)
            size = int(mbi.RegionSize or 0)
            if (mbi.State == Win.MEM_COMMIT and size > 0):
                prot = mbi.Protect & 0xFF
                if prot in (Win.PAGE_READWRITE, Win.PAGE_WRITECOPY,
                            Win.PAGE_EXECUTE_READWRITE, Win.PAGE_EXECUTE_WRITECOPY,
                            Win.PAGE_READONLY, Win.PAGE_EXECUTE_READ) \
                        and not (mbi.Protect & Win.PAGE_GUARD):
                    out.append((base, size))
            nxt = base + size
            if nxt <= addr:
                nxt = addr + 0x1000
            addr = nxt
        return out

    def read(self, addr, size):
        buf = ctypes.create_string_buffer(size)
        n = ctypes.c_size_t(0)
        ok = Win.k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), buf, size, ctypes.byref(n))
        if not ok or n.value != size:
            return None
        return buf.raw[:n.value]

    def write(self, addr, data):
        n = ctypes.c_size_t(0)
        return bool(Win.k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), data,
                                               len(data), ctypes.byref(n)) and n.value == len(data))


def _numpy():
    try:
        import numpy as np
        return np
    except Exception:
        return None


class Scanner:
    """int32 值扫描: 首次扫描 + 过滤"""

    def __init__(self, proc):
        self.proc = proc
        self.results = []       # list[int] 地址
        self.value = None
        self.previous = {}
        self.cancelled = False

    def _read_region(self, base, size):
        # 分块读, 单次 <= 16MB
        out = []
        off = 0
        while off < size:
            if self.cancelled:
                break
            n = min(16 * 1024 * 1024, size - off)
            b = self.proc.read(base + off, n)
            if not b:
                off += n
                continue
            out.append((base + off, b))
            off += len(b)
        return out

    def first_scan(self, value, progress=None):
        np = _numpy()
        self.value = value
        hits = []
        regions = self.proc.regions()
        total = sum(s for _, s in regions) or 1
        done = 0
        for base, size in regions:
            if self.cancelled:
                break
            if size < 4:
                done += size
                continue
            for addr, buf in self._read_region(base, size):
                if np is not None and len(buf) >= 4:
                    arr = np.frombuffer(buf[:len(buf)//4*4], dtype="<i4")
                    idx = np.flatnonzero(arr == value)
                    if idx.size:
                        hits.extend((addr + int(i) * 4 for i in idx.tolist()))
                else:
                    i = 0
                    n = len(buf) // 4
                    while i < n:
                        v = struct.unpack_from("<i", buf, i * 4)[0]
                        if v == value:
                            hits.append(addr + i * 4)
                        i += 1
            done += size
            if progress and (done % (64 * 1024 * 1024) < size):
                progress(done / total)
            if len(hits) > 5_000_000:
                break
        self.results = hits
        self.previous = {a: value for a in hits}
        return len(hits)

    def filter(self, mode, value=None):
        new, previous = [], {}
        for a in self.results:
            if self.cancelled:
                break
            b = self.proc.read(a, 4)
            if not b or len(b) != 4:
                continue
            v = struct.unpack("<i", b)[0]
            old = self.previous.get(a, self.value)
            ok = {"eq": v == value, "ne": v != value,
                  "changed": v != old, "unchanged": v == old,
                  "inc": old is not None and v > old,
                  "dec": old is not None and v < old}.get(mode, False)
            if ok:
                new.append(a)
                previous[a] = v
        self.results, self.previous = new, previous
        if value is not None:
            self.value = value
        return len(new)

    def read_values(self, limit=500):
        out = []
        for a in self.results[:limit]:
            b = self.proc.read(a, 4)
            out.append((a, struct.unpack("<i", b)[0] if b and len(b) == 4 else None))
        return out

    def write_all(self, value, addrs=None):
        n = 0
        for a in (addrs if addrs is not None else self.results):
            if self.proc.write(a, struct.pack("<i", value)):
                n += 1
        return n


CLUSTER_FIELDS = [
    ("AlcoholMax",              "醉酒上限",    0,  9999),
    ("PersistentAlcoholMaxBonus", "上限加成",  4,  9999),
    ("Coins",                   "金币",        8,  999999999),
    ("LP",                      "LP",          12, 9999),
    ("InitialActiveTrickCount", "初始手牌",    16, 99),
    ("PlayerLevel",             "等级",        20, 999),
    ("TotalXP",                 "经验",        24, 999999999),
]
# 存档结构起始 (SaveDataVersion) 到该簇的偏移
CLUSTER_REL = 0x194


def scan_int_pattern(proc, ints):
    """在进程内存里搜索连续 int32 序列, 返回起始地址列表."""
    np = _numpy()
    k = len(ints)
    hits = []
    if np is not None:
        pat = np.asarray(ints, dtype=np.int32)
        for base, size in proc.regions():
            if size < k * 4:
                continue
            off = 0
            while off < size:
                n = min(32 * 1024 * 1024, size - off)
                b = proc.read(base + off, n)
                if not b:
                    off += n
                    continue
                cnt = len(b) // 4
                if cnt < k:
                    off += len(b)
                    continue
                arr = np.frombuffer(b[:cnt * 4], dtype=np.int32)
                if k == 1:
                    idx = np.flatnonzero(arr == pat[0]).tolist()
                else:
                    m = arr[:cnt - k + 1] == pat[0]
                    for j in range(1, k):
                        m &= arr[j:cnt - k + 1 + j] == pat[j]
                    idx = np.flatnonzero(m).tolist()
                for i in idx:
                    hits.append(base + off + i * 4)
                off += len(b)
        return hits
    # 纯 struct 回退
    pat = struct.pack("<%di" % k, *ints)
    for base, size in proc.regions():
        off = 0
        while off < size:
            n = min(32 * 1024 * 1024, size - off)
            b = proc.read(base + off, n)
            if not b:
                off += n
                continue
            start = 0
            while True:
                i = b.find(pat, start)
                if i < 0 or i % 4:
                    if i < 0:
                        break
                    start = i + 1
                    continue
                hits.append(base + off + i)
                start = i + 4
            off += len(b)
    return hits


def read_cluster(proc, addr):
    b = proc.read(addr, 28)
    if not b or len(b) < 28:
        return None
    return list(struct.unpack("<7i", b))


def cluster_sane(vals):
    """7 个 int32 是否像真实的存档数据 (宽松但能筛掉绝大多数噪声)."""
    if not vals or len(vals) < 7:
        return False
    rng = [(1, 99999), (-9999, 9999), (0, 2000000000), (0, 9999),
           (0, 99), (1, 999), (0, 2000000000)]
    for v, (lo, hi) in zip(vals, rng):
        if v < lo or v > hi:
            return False
    return True


# ---------------------------------------------------------------- 全局热键
class GlobalHotkeys:
    """注册系统级热键 (游戏在前台也能触发): 后台线程跑消息循环."""

    MOD_NOREPEAT = 0x4000
    BASE_ID = 0xB000
    VK = {"F1": 0x70, "F2": 0x71, "F3": 0x72, "F4": 0x73, "F5": 0x74, "F6": 0x75,
          "F7": 0x76, "F8": 0x77, "F9": 0x78, "F10": 0x79, "F11": 0x7A, "F12": 0x7B}

    def __init__(self, binding, on_hit):
        self.binding = binding          # [(键名, 动作名), ...]
        self.on_hit = on_hit
        self.tid = 0
        self.running = False
        self.registered = []
        self.thread = None

    def start(self):
        import threading
        if self.running:
            return True
        self.running = True
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        return True

    def _loop(self):
        u = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        self.tid = k32.GetCurrentThreadId()
        for i, (key, _action) in enumerate(self.binding):
            ok = u.RegisterHotKey(None, self.BASE_ID + i, self.MOD_NOREPEAT,
                                  self.VK.get(key, 0x70 + i))
            if ok:
                self.registered.append(self.BASE_ID + i)
        msg = wt.MSG()
        while self.running:
            r = u.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if r in (0, -1):
                break
            if msg.message == 0x0312:      # WM_HOTKEY
                idx = int(msg.wParam) - self.BASE_ID
                if 0 <= idx < len(self.binding):
                    try:
                        self.on_hit(self.binding[idx][1])
                    except Exception:
                        pass
        for hid in self.registered:
            u.UnregisterHotKey(None, hid)
        self.registered = []

    def stop(self):
        self.running = False
        if self.tid:
            ctypes.windll.user32.PostThreadMessageW(self.tid, 0x0012, 0, 0)  # WM_QUIT
        self.thread = None


# -*- coding: utf-8 -*-
# =====================================================================
#  界面层 (v2.0 游戏风皮肤版)
#  设计目标: 一眼看懂 / 大按钮 / 用游戏自己的字体与配色
# =====================================================================
APP_TITLE = "酒鬼女神的酒诡 · 作弊菜单 v2.0.0"
W, H = 1200, 800
CONTENT_H = 538

TAB_NAMES = ["一键爽玩", "实时修改", "存档修改", "工具"]


# ----------------------------------------------------------------- 预设值
# 卡片右侧的小图标 (取自游戏原作截图)
CARD_ICONS = {
    "Coins": "icon_coin.png",
    "AlcoholMax": "icon_bottle.png",
}

QUICK = [
    # (属性名, 显示名, 说明, 拉满值)
    ("Coins", "金币", "买酒、加注都用它", 999999),
    ("PlayerLevel", "等级", "影响解锁与结算", 99),
    ("TotalXP", "经验", "升级进度", 999999),
    ("AlcoholMax", "醉酒上限", "越高越能喝", 9999),
    ("InitialActiveTrickCount", "初始手牌", "开局摸牌张数", 99),
]


def load_game_save():
    p = save_path("GameData.sav")
    if not os.path.exists(p):
        return None, p
    return gvas.SaveFile.load(p), p


def preset_unlock(save):
    """尽力把所有能解锁的东西都点亮 (只改存档)."""
    changed = []
    drinks = save.get_array("UnlockedDrinkIDs")
    if drinks is not None:
        # 饮品 id 段: 10..19 / 50..59 / 80..119, 补全常见段位
        want = set(drinks)
        for base in (10, 30, 50, 60, 70, 80, 90, 100, 110, 120, 130):
            for k in range(0, 10):
                want.add(base + k)
        new = sorted(want)
        if new != list(drinks):
            save.find("UnlockedDrinkIDs").value = new
            save.find("UnlockedDrinkIDs").parsed = True
            changed.append("饮品")
    for name in ("bHasSeenFamRuleSuggest", "bHasSeenFirstPlayHelp", "bHasSeenLevelHelp",
                 "bHasSeenFamTrickHelp", "bHasWonAgainstFam"):
        save.set_bool(name, True)
    changed.append("剧情标记")
    tips = save.get_array("AcquiredTipIDs") or []
    allt = set(tips) | set("Memo%03d" % i for i in range(0, 200, 10))
    save.find("AcquiredTipIDs").value = sorted(allt)
    save.find("AcquiredTipIDs").parsed = True
    save.find("ReadTipIDs").value = sorted(allt)
    save.find("ReadTipIDs").parsed = True
    changed.append("提示")
    keys = save.get_array("EverAcquiredKeyItemIDs") or []
    allk = set(keys) | {"KEY_SILVER", "KEY_GOLD"}
    save.find("EverAcquiredKeyItemIDs").value = sorted(allk)
    save.find("EverAcquiredKeyItemIDs").parsed = True
    changed.append("钥匙")
    st = save.get_struct("SearchState")
    if st is not None and st.props:
        for p in st.props:
            if p.name == "MaxSearchCount":
                p.value = 999
                p.parsed = True
            if p.name == "RemainingSearchCount":
                p.value = 999
                p.parsed = True
    changed.append("搜索次数")
    return changed


def preset_souls(save):
    """把已收集过的灵魂都补到 99 个."""
    prop = save.find("AcquiredSoulCounts")
    if prop is None or not prop.parsed:
        return False
    pairs = list(prop.value.pairs)
    for i, (k, v) in enumerate(pairs):
        try:
            pairs[i] = (k, max(int(v), 99))
        except Exception:
            pairs[i] = (k, 99)
    prop.value.pairs = pairs
    return True


def preset_endings(save):
    """点亮全部结局 (1..6)."""
    ok = False
    for name in ("AchievedEndingIDs", "EndingIDsReachedThisRun"):
        prop = save.find(name)
        if prop is None or not prop.parsed:
            continue
        cur = [int(x) for x in (prop.value or []) if isinstance(x, int)]
        new = sorted(set(cur) | set(range(1, 7)))
        prop.value = new
        prop.parsed = True
        ok = True
    return ok


def preset_rounds(save):
    """把所有回合的胜场记为已胜."""
    p = save.find("EachRoundWinCounts")
    if p is None or not p.parsed:
        return False
    for i, (k, _v) in enumerate(list(p.value.pairs)):
        p.value.pairs[i] = (k, 1)
    return True


# The interface lives separately from save and process operations.
def main():
    k = Win.k32
    k.CreateMutexW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.LPCWSTR]
    k.CreateMutexW.restype = wt.HANDLE
    mutex = k.CreateMutexW(None, False, r"Local\PUKEY_CheatMenu_v2")
    already_running = ctypes.get_last_error() == 183
    if not mutex:
        raise ctypes.WinError(ctypes.get_last_error())
    if already_running:
        u = ctypes.WinDLL("user32")
        u.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
        u.FindWindowW.restype = wt.HWND
        hwnd = u.FindWindowW(None, "酒鬼女神的酒诡 · 酒馆助手 2.0")
        if hwnd:
            u.ShowWindow(hwnd, 9)
            u.SetForegroundWindow(hwnd)
        k.CloseHandle(mutex)
        return
    try:
        ensure_dirs()
        sys.modules.setdefault("pukey_cheat", sys.modules[__name__])
        from menu_ui import App
        app = App()
        app.mainloop()
    finally:
        k.CloseHandle(mutex)

if __name__ == "__main__":
    main()
