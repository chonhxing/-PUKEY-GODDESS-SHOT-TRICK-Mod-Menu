"""Read reflected UE properties; all writes are checked against object/session identity.
Profile validated on the installed Windows shipping executable. No game files or code patches.
"""
import ctypes
from ctypes import wintypes as wt
from dataclasses import dataclass
import struct
import math
import numpy as np
import pukey_cheat as pc

PROFILE = (3847441077, 155058176)
NAME_POOL_RVA = 0x884FB00
CLASSES = ('BCS_PlayerProgressSubsystem', 'BCS_MainGameSubsystem', 'BCS_Drinker',
           'BCS_DrinkerStatusComponent', 'BCS_Glass', 'BCS_GlassPlacementHandler',
           'BCS_DrinkDataAsset', 'BCS_SaveGame')
# Explicit field names replace fragile array-position mapping.
TARGETS = {
 'Coins': ('金币', 'progress', 'CurrentCoins', 999999),
 'PlayerLevel': ('玩家等级', 'progress', 'CurrentPlayerLevel', 99),
 'TotalXP': ('总经验', 'progress', 'CurrentTotalXP', 999999),
 'AlcoholMax': ('永久醉酒上限', 'progress', 'CurrentAlcoholMax', 999),
 'InitialActiveTrickCount': ('初始手牌', 'progress', 'InitialActiveTrickCount', 9),
 'LP': ('剩余生命（蜡烛）', 'progress', 'CurrentLP', 99),
 'PersistentAlcoholMaxBonus': ('上限永久加成', 'progress', 'PersistentAlcoholMaxBonus', 99),
 'DrinkValue': ('我方当前醉酒值', 'player', 'AlcoholCurrent', 0),
 'PlayerBattleMax': ('我方本局醉酒上限', 'player', 'AlcoholMax', 999),
 'FamAlcohol': ('女神当前醉酒值', 'fam', 'AlcoholCurrent', 0),
 'FamBattleMax': ('女神本局醉酒上限', 'fam', 'AlcoholMax', 66),
 'PlayerTP': ('我方 TP', 'player', 'TotalTP', 99),
}


def int32(value):
    value = int(str(value).strip())
    if not -2147483648 <= value <= 2147483647:
        raise ValueError('数值超出 32 位整数范围')
    return value


@dataclass
class Binding:
    proc: object
    key: str
    owner: int
    address: int
    identity: bytes
    generation: int

    def validate(self):
        if self.proc.generation != self.generation:
            raise RuntimeError('游戏已重连，请重新定位')
        if self.owner and self.proc.read(self.owner, len(self.identity)) != self.identity:
            raise RuntimeError('对象已切换或失效，请重新定位')

    def read(self):
        self.validate()
        b = self.proc.read(self.address, 4)
        if not b or len(b) != 4:
            raise RuntimeError('地址不可读，请重新定位')
        return struct.unpack('<i', b)[0]

    def write(self, value):
        self.validate()
        value = int32(value)
        if not self.proc.write(self.address, struct.pack('<i', value)):
            raise RuntimeError('写入失败，已停止本次操作')
        if self.read() != value:
            raise RuntimeError('写入后校验不一致，游戏可能正在更新此值')
        return value


class LiveSelection:
    def __init__(self):
        self.select('Coins')

    def select(self, key):
        self.key, self.binding, self.last, self.locked = key, None, None, False
        self.mode, self.value = 'fixed', 0

    def arm(self, mode, value):
        if mode != 'fixed' and self.key not in ('DrinkValue', 'FamAlcohol'):
            raise ValueError('变化增减模式仅用于双方当前醉酒值')
        if self.binding is None:
            raise ValueError('请先定位当前目标')
        value = int32(value)
        if mode != 'fixed' and value < 0:
            raise ValueError('增减量请输入非负整数')
        self.last = self.binding.read()
        self.mode, self.value, self.locked = mode, value, True

    def tick(self):
        if not self.locked or self.binding is None:
            return
        current = self.binding.read()
        if self.mode == 'fixed':
            desired = self.value
        elif current != self.last:
            desired = max(0, int32(self.last + (self.value if self.mode == 'change_add' else -self.value)))
        else:
            return
        if current != desired:
            self.binding.write(desired)
        self.last = desired


def module_info(pid):
    class MODULEENTRY32W(ctypes.Structure):
        _fields_ = [('size', wt.DWORD), ('mid', wt.DWORD), ('pid', wt.DWORD),
                    ('gcnt', wt.DWORD), ('pcnt', wt.DWORD), ('base', ctypes.c_void_p),
                    ('size_bytes', wt.DWORD), ('module', wt.HMODULE),
                    ('name', wt.WCHAR * 256), ('path', wt.WCHAR * 260)]
    k = pc.Win.k32
    k.Module32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(MODULEENTRY32W)]
    k.Module32FirstW.restype = wt.BOOL
    snap = k.CreateToolhelp32Snapshot(8 | 16, pid)
    if snap in (0, ctypes.c_void_p(-1).value):
        raise RuntimeError('无法读取游戏模块')
    try:
        m = MODULEENTRY32W(); m.size = ctypes.sizeof(m)
        if not k.Module32FirstW(snap, ctypes.byref(m)):
            raise RuntimeError('无法识别游戏模块')
        return m.base, m.path
    finally:
        k.CloseHandle(snap)


class Runtime:
    def __init__(self, proc):
        self.proc = proc
        self.generation = proc.generation
        self.classes, self.fields, self.names, self.instances = {}, {}, {}, {}
        self.catalog = {}
        self.effect_multiplier_offset = None
        self.base = 0
        self.cancelled = False
        self.ready = False

    def read(self, addr, size):
        b = self.proc.read(addr, size)
        if not b or len(b) != size:
            raise RuntimeError('游戏数据暂时不可读，请等待场景加载后重新定位')
        return b

    def q(self, addr):
        return struct.unpack('<Q', self.read(addr, 8))[0]

    def name(self, obj):
        if not obj:
            return ''
        b = self.proc.read(obj, 32)
        return self.names.get(struct.unpack_from('<I', b, 24)[0], '') if b and len(b) == 32 else ''

    def load_names(self):
        self.base, _ = module_info(self.proc.pid)
        pe = self.base + struct.unpack('<I', self.read(self.base + 0x3c, 4))[0]
        ts = struct.unpack('<I', self.read(pe + 8, 4))[0]
        image_size = struct.unpack('<I', self.read(pe + 24 + 56, 4))[0]
        if (ts, image_size) != PROFILE:
            raise RuntimeError('此游戏版本尚未验证自动定位；仍可使用存档编辑和高级扫描')
        pool = self.base + NAME_POOL_RVA
        h = self.read(pool, 16)
        block, cursor = struct.unpack_from('<II', h, 8)
        if not 0 <= block < 512 or not 0 < cursor <= 131072:
            raise RuntimeError('名称池校验失败，已停止自动定位')
        pointers = self.read(pool + 16, (block + 1) * 8)
        for idx in range(block + 1):
            address = struct.unpack_from('<Q', pointers, idx * 8)[0]
            b = self.read(address, cursor if idx == block else 131072)
            off = 0
            while off + 2 <= len(b):
                h = struct.unpack_from('<H', b, off)[0]; n, wide = h >> 6, h & 1
                if not n or n > 1023:
                    break
                end = off + 2 + n * (wide + 1)
                if end > len(b):
                    break
                text = b[off+2:end].decode('utf-16-le' if wide else 'utf-8', 'replace')
                self.names[(idx << 16) | (off // 2)] = text
                off = (end + 1) & ~1
        if self.names.get(0) != 'None' or self.names.get(10) != 'IntProperty':
            raise RuntimeError('游戏名称校验失败')

    def blocks(self, progress=None):
        regions = self.proc.regions(); total = sum(s for _, s in regions) or 1; done = 0
        for base, size in regions:
            if self.cancelled or self.generation != self.proc.generation or not self.proc.alive:
                raise RuntimeError('定位已取消或游戏已退出')
            for off in range(0, size, 8 * 1024 * 1024):
                n = min(size - off, 8 * 1024 * 1024)
                b = self.proc.read(base + off, n)
                if b:
                    yield base + off, b
                done += n
            if progress:
                progress(done / total)

    def locate(self, progress=None):
        self.load_names()
        ids = {k: v for k, v in self.names.items() if v in CLASSES}
        for base, b in self.blocks(lambda f: progress(f*.5) if progress else None):
            arr = np.frombuffer(b[:len(b)//4*4], dtype='<u4')
            for idx in np.flatnonzero(np.isin(arr, list(ids))):
                obj = base + int(idx)*4 - 24
                h = self.proc.read(obj, 40)
                if not h:
                    continue
                vf, flags, internal, cls, nm, number, outer = struct.unpack('<QIIQIIQ', h)
                if not self.base <= vf < self.base + PROFILE[1] or not 0 < internal < 2000000:
                    continue
                if self.name(cls) == 'Class' and number == 0 and self.name(outer) == '/Script/Bacchus':
                    self.classes[ids[nm]] = obj
        if any(c not in self.classes for c in CLASSES):
            raise RuntimeError('游戏对象尚未加载完整，请进入酒吧后重试')
        for cls in CLASSES:
            self.fields[cls] = self.read_fields(self.classes[cls])
        wanted = {self.classes[k]: k for k in CLASSES[:2]}
        matches = {key: set() for key in wanted.values()}
        wanted[self.classes['BCS_DrinkDataAsset']] = 'BCS_DrinkDataAsset'
        for base, b in self.blocks(lambda f: progress(.5+f*.5) if progress else None):
            arr = np.frombuffer(b[:len(b)//8*8], dtype='<u8')
            for idx in np.flatnonzero(np.isin(arr, list(wanted))):
                obj = base + int(idx)*8 - 16
                h = self.proc.read(obj, 40)
                if not h:
                    continue
                vf, flags, internal, cls, nm, number, outer = struct.unpack('<QIIQIIQ', h)
                if not self.base <= vf < self.base+PROFILE[1] or flags & 0x18030:
                    continue
                if wanted[cls] == 'BCS_DrinkDataAsset':
                    if self.names.get(nm,'').startswith('DA_Drink_') and 0 < internal < 2000000:
                        try:
                            enabled = self.read(self.field_address(obj, 'BCS_DrinkDataAsset', 'bIsEnabled', 'BoolProperty'), 1)[0]
                            ident = struct.unpack('<i', self.read(self.field_address(obj, 'BCS_DrinkDataAsset', 'DrinkID', 'IntProperty'), 4))[0]
                            alcohol = struct.unpack('<i', self.read(self.field_address(obj, 'BCS_DrinkDataAsset', 'Alcohol', 'IntProperty'), 4))[0]
                            if enabled and 0 < ident < 100000:
                                self.catalog[ident] = alcohol
                        except RuntimeError:
                            pass
                    continue
                if self.names.get(nm) != wanted[cls] or not 0 < internal < 2000000:
                    continue
                if not outer or not self.name(outer):
                    continue
                matches[wanted[cls]].add(obj)
        self.instances = {}
        for name, addrs in matches.items():
            if len(addrs) == 1:
                obj = next(iter(addrs)); self.instances[name] = (obj, self.read(obj, 40))
        self.ready = bool(self.instances)
        if not self.ready:
            raise RuntimeError('未找到唯一的运行对象，请进入酒吧后重试')
        return self

    def read_fields(self, cls):
        out, seen = {}, set()
        size = struct.unpack('<I', self.read(cls+0x58, 4))[0]
        field = self.q(cls + 0x50)
        while field and field not in seen and len(seen) < 512:
            seen.add(field); b = self.read(field, 112)
            nm = self.names.get(struct.unpack_from('<I', b, 32)[0], '')
            offset = struct.unpack_from('<I', b, 68)[0]
            field_cls = struct.unpack_from('<Q', b, 8)[0]
            typ = self.names.get(struct.unpack('<I', self.read(field_cls + 8, 4))[0], '')
            element_size = struct.unpack_from('<I', b, 52)[0]
            if nm == 'EffectToDrink' and typ == 'StructProperty':
                effect_struct = self.q(field + 112)
                if self.name(effect_struct) != 'BCS_GlassEffectToDrink':
                    raise RuntimeError('酒杯效果类型不匹配')
                effect_fields = self.read_fields(effect_struct)
                multiplier = effect_fields.get('Multiplier')
                if not multiplier or multiplier[1:] != ('FloatProperty', 4):
                    raise RuntimeError('酒杯倍率字段不匹配')
                self.effect_multiplier_offset = multiplier[0]
            if nm and 0 <= offset < size <= 0x10000:
                out[nm] = (offset, typ, element_size)
            field = struct.unpack_from('<Q', b, 24)[0]
        return out

    def instance(self, cls):
        if self.generation != self.proc.generation:
            raise RuntimeError('连接已变更，请重新定位')
        entry = self.instances.get(cls)
        if not entry or self.proc.read(entry[0], 40) != entry[1]:
            raise RuntimeError('当前场景尚未就绪，请进入酒吧并重新定位')
        return entry[0]

    def field_address(self, obj, cls, name, typ=None):
        definition = self.fields.get(cls, {}).get(name)
        if not definition or (typ and definition[1] != typ):
            raise RuntimeError('此版本字段不匹配：' + name)
        if not self.is_a(obj, cls):
            raise RuntimeError('场景对象已失效，请重新定位')
        return obj + definition[0]

    def is_a(self, obj, wanted):
        h = self.proc.read(obj, 40)
        if not h or struct.unpack_from('<I', h, 8)[0] & 0x18030:
            return False
        cls = struct.unpack_from('<Q', h, 16)[0]
        for _ in range(20):
            if cls == self.classes.get(wanted):
                return True
            b = self.proc.read(cls+0x40, 8) if cls else None
            if not b:
                break
            cls = struct.unpack('<Q', b)[0]
        return False

    def ptr(self, obj, cls, field):
        return self.q(self.field_address(obj, cls, field))

    def status_object(self, side):
        main = self.instance('BCS_MainGameSubsystem')
        actor = self.ptr(main, 'BCS_MainGameSubsystem', 'Player' if side == 'player' else 'Bartender')
        return self.ptr(actor, 'BCS_Drinker', 'DrinkerStatus')

    def binding(self, key):
        if key not in TARGETS:
            raise ValueError('未知目标')
        label, where, field, default = TARGETS[key]
        if where == 'progress':
            cls = 'BCS_PlayerProgressSubsystem'; obj = self.instance(cls)
        else:
            cls = 'BCS_DrinkerStatusComponent'; obj = self.status_object(where)
        addr = self.field_address(obj, cls, field, 'IntProperty')
        return Binding(self.proc, key, obj, addr, self.read(obj, 40), self.generation)

    def values(self):
        result = {}
        for key in TARGETS:
            try:
                result[key] = self.binding(key).read()
            except RuntimeError:
                pass
        return result

    def glasses(self):
        main = self.instance('BCS_MainGameSubsystem')
        handler = self.ptr(main, 'BCS_MainGameSubsystem', 'GlassPlacementHandler')
        address = self.field_address(handler, 'BCS_GlassPlacementHandler', 'GlassesOnBoard', 'ArrayProperty')
        ptr, count, capacity = struct.unpack('<Qii', self.read(address, 16))
        if not 0 <= count <= capacity <= 128:
            raise RuntimeError('酒杯列表校验失败，请重新定位')
        rows = []
        if not count:
            return rows
        pointers = self.read(ptr, count * 8)
        for i in range(count):
            glass = struct.unpack_from('<Q', pointers, i*8)[0]
            data = self.ptr(glass, 'BCS_Glass', 'DrinkData')
            values = {}
            for field in ('DrinkID', 'Alcohol', 'FinalAlcohol', 'ResultAlcohol', 'TP'):
                addr = self.field_address(data, 'BCS_DrinkDataAsset', field, 'IntProperty')
                values[field] = struct.unpack('<i', self.read(addr, 4))[0]
            known = self.read(self.field_address(glass, 'BCS_Glass', 'bIsKnownToPlayer', 'BoolProperty'), 1)[0]
            opened = self.read(self.field_address(glass, 'BCS_Glass', 'bIsOpenedToPlayer', 'BoolProperty'), 1)[0]
            if self.effect_multiplier_offset is None:
                raise RuntimeError('酒杯倍率尚未验证，请重新定位')
            effect_address = self.field_address(glass, 'BCS_Glass', 'EffectToDrink', 'StructProperty')
            multiplier = struct.unpack('<f', self.read(effect_address + self.effect_multiplier_offset, 4))[0]
            if not math.isfinite(multiplier) or abs(multiplier) > 1000000:
                raise RuntimeError('酒杯倍率无效，请等待场景稳定')
            ignores = bool(self.read(self.field_address(data, 'BCS_DrinkDataAsset', 'bIgnorePerGlassAlcoholEffects', 'BoolProperty'), 1)[0])
            degree = values['Alcohol'] if ignores else values['Alcohol'] * multiplier
            values.update(index=i+1, address=glass, known=bool(known), opened=bool(opened), multiplier=multiplier,
                          ignores_multiplier=ignores, degree=degree)
            rows.append(values)
        # A changing array must not produce a mixed view.
        if self.read(address, 16) != struct.pack('<Qii', ptr, count, capacity):
            raise RuntimeError('桌面正在变化，等待下一次刷新')
        return rows
