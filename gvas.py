# -*- coding: utf-8 -*-
"""
UE5.4+ (PROPERTY_TAG_COMPLETE_TYPE_NAME) GVAS 存档读写库
适配: PUKEY GODDESS SHOT TRICK (酒鬼女神的酒诡) / UE 5.8.4

设计目标:
  * 完整解析 + 原样回写 (round-trip 字节一致)
  * 能按名字修改任意属性 (int/bool/name/str/array/map/struct)
  * 遇到不认识的类型时退化为"原始字节", 保证不损坏存档
"""
import struct


class FStr:
    """FString 读写"""


def read_fstring(r):
    n = r.i32()
    if n == 0:
        return ""
    if n > 0:
        raw = r.read(n)
        return raw.split(b"\x00")[0].decode("utf-8", "replace")
    raw = r.read(-n * 2)
    return raw.decode("utf-16-le", "replace").split("\x00")[0]


def write_fstring(w, s):
    if s == "":
        w.i32(0)
        return
    try:
        b = s.encode("ascii")
        if all(c < 128 for c in b):
            w.i32(len(b) + 1)
            w.raw(b + b"\x00")
            return
    except Exception:
        pass
    b = s.encode("utf-16-le")
    w.i32(-(len(b) // 2 + 1))
    w.raw(b + b"\x00\x00")


class Reader:
    def __init__(self, data, pos=0):
        self.data = data
        self.p = pos

    def u8(self):
        v = self.data[self.p]
        self.p += 1
        return v

    def i32(self):
        v = struct.unpack_from("<i", self.data, self.p)[0]
        self.p += 4
        return v

    def u32(self):
        v = struct.unpack_from("<I", self.data, self.p)[0]
        self.p += 4
        return v

    def u16(self):
        v = struct.unpack_from("<H", self.data, self.p)[0]
        self.p += 2
        return v

    def read(self, n):
        b = self.data[self.p:self.p + n]
        if len(b) != n:
            raise EOFError("read past end: need %d at %d" % (n, self.p))
        self.p += n
        return b

    def fstring(self):
        return read_fstring(self)


class Writer:
    def __init__(self):
        self.b = bytearray()

    def raw(self, data):
        self.b += data

    def u8(self, v):
        self.b.append(v & 0xFF)

    def i32(self, v):
        self.b += struct.pack("<i", v)

    def u32(self, v):
        self.b += struct.pack("<I", v & 0xFFFFFFFF)

    def u16(self, v):
        self.b += struct.pack("<H", v & 0xFFFF)

    def fstring(self, s):
        write_fstring(self, s)

    def getvalue(self):
        return bytes(self.b)


# ---------------------------------------------------------------- 类型树
class TypeName:
    """FPropertyTypeName: name + count + children"""

    def __init__(self, name, count=0, children=None):
        self.name = name
        self.count = count
        self.children = children or []

    def get(self, i):
        return self.children[i] if i < len(self.children) else TypeName("", 0)

    def __repr__(self):
        if not self.children:
            return self.name
        return "%s(%s)" % (self.name, ", ".join(repr(c) for c in self.children))

    @staticmethod
    def read(r):
        name = r.fstring()
        if name == "":
            return None
        count = r.u32()
        ch = []
        for _ in range(count):
            c = TypeName.read(r)
            if c is not None:
                ch.append(c)
        return TypeName(name, count, ch)

    def write(self, w):
        w.fstring(self.name)
        w.u32(self.count)
        for c in self.children:
            c.write(w)


NATIVE_STRUCTS = {
    "DateTime", "Guid", "Vector", "Vector2D", "Vector4", "Rotator", "Quat",
    "Transform", "LinearColor", "Color", "IntPoint", "IntVector", "Box",
    "Box2D", "Matrix", "Plane", "Sphere", "Timespan", "FrameNumber",
    "SoftObjectPath", "SoftClassPath", "PrimaryAssetType", "PrimaryAssetId",
}

FLAG_ARRAY_INDEX = 0x01
FLAG_GUID = 0x02
FLAG_EXTENSIONS = 0x04
FLAG_BINARY = 0x08
FLAG_BOOL_TRUE = 0x10


# ---------------------------------------------------------------- 属性值
class Struct:
    def __init__(self, struct_path, props, raw=None):
        self.struct_path = struct_path   # 如 /Script/Bacchus.BCS_SearchSaveState 或 DateTime
        self.props = props               # list[Prop] 或 None(native)
        self.raw = raw                   # native 结构的原始字节

    def __repr__(self):
        return "<Struct %s>" % self.struct_path


class MapVal:
    def __init__(self, unk=0, pairs=None):
        self.unk = unk
        self.pairs = pairs if pairs is not None else []

    def __repr__(self):
        return "<Map %d pairs>" % len(self.pairs)


class Prop:
    def __init__(self):
        self.name = ""
        self.type = None        # TypeName
        self.size = 0
        self.flags = 0
        self.array_index = 0
        self.guid = None        # 16 bytes
        self.value = None       # 解析后的值
        self.raw_value = None   # 未解析时保存原字节
        self.parsed = False

    # ---------------- 读取
    @staticmethod
    def read(r):
        p = Prop()
        p.name = r.fstring()
        if p.name in ("", "None"):
            return None
        p.type = TypeName.read(r)
        p.size = r.u32()
        p.flags = r.u8()
        if p.flags & FLAG_ARRAY_INDEX:
            p.array_index = r.u32()
        if p.flags & FLAG_GUID:
            p.guid = r.read(16)
        start = r.p
        try:
            p.value = read_value(r, p.type, p.size, p.flags & FLAG_BINARY)
            consumed = r.p - start
            if consumed != p.size:
                # 结构化解析长度不符 -> 回退原始字节
                r.p = start
                p.raw_value = r.read(p.size)
                p.value = None
                p.parsed = False
            else:
                p.parsed = True
        except Exception:
            r.p = start
            p.raw_value = r.read(p.size)
            p.value = None
            p.parsed = False
        return p

    # ---------------- 写出
    def write(self, w):
        w.fstring(self.name)
        self.type.write(w)
        data = self.encode_value()
        w.u32(len(data))
        w.u8(self.flags)
        if self.flags & FLAG_ARRAY_INDEX:
            w.u32(self.array_index)
        if self.flags & FLAG_GUID and self.guid:
            w.raw(self.guid)
        w.raw(data)

    def encode_value(self):
        if not self.parsed:
            return self.raw_value
        return encode_value(self.type, self.value, self.flags & FLAG_BINARY)

    # ---------------- 便捷访问
    def as_int(self):
        return self.value

    def is_bool(self):
        return self.type and self.type.name == "BoolProperty"


# ---------------------------------------------------------------- 值编解码
def read_value(r, t, size, binary):
    if t is None:
        return r.read(size)
    name = t.name
    if name == "BoolProperty":
        return None  # 值在 flags 里
    if name in ("IntProperty", "Int32Property"):
        return r.i32()
    if name in ("Int64Property",):
        return struct.unpack("<q", r.read(8))[0]
    if name == "UInt32Property":
        return r.u32()
    if name == "ByteProperty":
        return r.u8() if size == 1 else r.i32()
    if name in ("FloatProperty",):
        return struct.unpack("<f", r.read(4))[0]
    if name in ("DoubleProperty",):
        return struct.unpack("<d", r.read(8))[0]
    if name in ("NameProperty", "StrProperty", "ObjectProperty", "SoftObjectProperty",
                "ClassProperty", "SoftClassProperty", "InterfaceProperty", "TextProperty",
                "WeakObjectProperty", "LazyObjectProperty"):
        if name == "TextProperty":
            return r.read(size)
        return r.fstring()
    if name in ("EnumProperty", "GameplayTagContainer"):
        return r.read(size)
    if name == "StructProperty":
        struct_name, struct_path = describe_struct(t)
        if binary or struct_name in NATIVE_STRUCTS or size <= 0:
            return Struct(struct_path or struct_name, None, r.read(size))
        start = r.p
        props = read_props(r)
        if r.p - start != size:
            r.p = start
            return Struct(struct_path or struct_name, None, r.read(size))
        return Struct(struct_path or struct_name, props)
    if name in ("ArrayProperty", "SetProperty"):
        elems = []
        n = r.i32()
        et = t.get(0)
        for _ in range(n):
            elems.append(read_value(r, et, elem_hint(et), binary))
        return elems
    if name == "MapProperty":
        unk = r.i32()
        n = r.i32()
        kt, vt = t.get(0), t.get(1)
        pairs = []
        for _ in range(n):
            k = read_value(r, kt, elem_hint(kt), binary)
            v = read_value(r, vt, elem_hint(vt), binary)
            pairs.append((k, v))
        return MapVal(unk, pairs)
    # 未知类型
    return r.read(size)


def elem_hint(t):
    """元素大小未知时用 -1 让 read_value 自行判断"""
    return -1


def encode_value(t, v, binary):
    if t is None:
        return v
    name = t.name
    if name == "BoolProperty":
        return b""
    if name in ("IntProperty", "Int32Property"):
        return struct.pack("<i", int(v))
    if name == "Int64Property":
        return struct.pack("<q", int(v))
    if name == "UInt32Property":
        return struct.pack("<I", int(v) & 0xFFFFFFFF)
    if name == "ByteProperty":
        return bytes([int(v) & 0xFF])
    if name == "FloatProperty":
        return struct.pack("<f", float(v))
    if name == "DoubleProperty":
        return struct.pack("<d", float(v))
    if name in ("NameProperty", "StrProperty", "ObjectProperty", "SoftObjectProperty",
                "ClassProperty", "SoftClassProperty", "InterfaceProperty",
                "WeakObjectProperty", "LazyObjectProperty"):
        w = Writer()
        w.fstring(v if v is not None else "")
        return w.getvalue()
    if name == "StructProperty":
        if isinstance(v, Struct):
            if v.raw is not None and v.props is None:
                return v.raw
            return write_props_bytes(v.props)
        if isinstance(v, bytes):
            return v
        return b""
    if name in ("ArrayProperty", "SetProperty"):
        et = t.get(0)
        w = Writer()
        w.i32(len(v))
        for e in v:
            w.raw(encode_value(et, e, binary))
        return w.getvalue()
    if name == "MapProperty":
        kt, vt = t.get(0), t.get(1)
        w = Writer()
        w.i32(v.unk if isinstance(v, MapVal) else 0)
        pairs = v.pairs if isinstance(v, MapVal) else v
        w.i32(len(pairs))
        for k, val in pairs:
            w.raw(encode_value(kt, k, binary))
            w.raw(encode_value(vt, val, binary))
        return w.getvalue()
    if name in ("TextProperty", "EnumProperty", "GameplayTagContainer"):
        return v if isinstance(v, bytes) else b""
    return v if isinstance(v, bytes) else b""


def describe_struct(t):
    """返回 (struct_name, struct_path): 例如 ('BCS_SearchSaveState','/Script/Bacchus.BCS_SearchSaveState')
       或 ('DateTime','/Script/CoreUObject.DateTime')"""
    child = t.get(0)
    cname = child.name if child else ""
    if cname == "":
        return ("", "")
    sub = child.get(0)
    path = sub.name if sub else ""
    full = path + "." + cname if path else cname
    return (cname, full)


# ---------------------------------------------------------------- 属性列表
def read_props(r, limit=None):
    props = []
    while True:
        mark = r.p
        name = r.fstring()
        if name in ("", "None"):
            break
        r.p = mark
        p = Prop.read(r)
        if p is None:
            break
        props.append(p)
    return props


def write_props_bytes(props):
    w = Writer()
    for p in props:
        p.write(w)
    w.fstring("None")
    return w.getvalue()


# ---------------------------------------------------------------- 整体存档
class SaveFile:
    def __init__(self):
        self.save_version = 3
        self.ue4 = 0
        self.ue5 = 0
        self.engine = (0, 0, 0)
        self.changelist = 0
        self.branch = ""
        self.custom_versions = []   # list[(guid bytes, int)]
        self.cls = ""
        self.props = []
        self.trailer = b""
        self.raw_head = b""

    # -------- 读取
    @staticmethod
    def load(path):
        with open(path, "rb") as f:
            data = f.read()
        return SaveFile.parse(data)

    @staticmethod
    def parse(data):
        s = SaveFile()
        r = Reader(data)
        if r.read(4) != b"GVAS":
            raise ValueError("不是 GVAS 存档")
        s.save_version = r.i32()
        s.ue4 = r.i32()
        s.ue5 = r.i32()
        s.engine = (r.u16(), r.u16(), r.u16())
        s.changelist = r.u32()
        s.branch = r.fstring()
        fmt = r.i32()
        n = r.i32()
        if fmt != 3:
            raise ValueError("未知 CustomVersionFormat=%d" % fmt)
        for _ in range(n):
            g = r.read(16)
            v = r.i32()
            s.custom_versions.append((g, v))
        s.cls = r.fstring()
        # UE >= 5.4: 类名之后有一个 0 字节
        save_tail = data[-4:] if len(data) >= 4 else b""
        head_end = r.p
        # 尝试两种: 有/无 额外 0 字节
        best = None
        for skip in (1, 0):
            try:
                rr = Reader(data, head_end + skip)
                props = read_props(rr)
                consumed = rr.p
                if len(props) > 0 and consumed <= len(data):
                    best = (skip, props, consumed)
                    break
            except Exception:
                continue
        if best is None:
            raise ValueError("存档解析失败")
        skip, props, consumed = best
        s.head_skip = skip
        s.props = props
        s.trailer = data[consumed:]
        s._consumed = consumed
        return s

    # -------- 写出
    def serialize(self):
        w = Writer()
        w.raw(b"GVAS")
        w.i32(self.save_version)
        w.i32(self.ue4)
        w.i32(self.ue5)
        w.u16(self.engine[0]); w.u16(self.engine[1]); w.u16(self.engine[2])
        w.u32(self.changelist)
        w.fstring(self.branch)
        w.i32(3)
        w.i32(len(self.custom_versions))
        for g, v in self.custom_versions:
            w.raw(g); w.i32(v)
        w.fstring(self.cls)
        if getattr(self, "head_skip", 1):
            w.u8(0)
        w.raw(write_props_bytes(self.props))
        w.raw(self.trailer)
        return w.getvalue()

    # -------- 便捷
    def find(self, name):
        for p in self.props:
            if p.name == name:
                return p
        return None

    def get_int(self, name, default=0):
        p = self.find(name)
        if p is not None and p.parsed and isinstance(p.value, int):
            return p.value
        return default

    def set_int(self, name, v):
        p = self.find(name)
        if p is not None:
            p.value = int(v)
            p.parsed = True
            p.raw_value = None
            return True
        return False

    def get_bool(self, name):
        p = self.find(name)
        if p is None:
            return None
        return bool(p.flags & FLAG_BOOL_TRUE)

    def set_bool(self, name, v):
        p = self.find(name)
        if p is None:
            return False
        if v:
            p.flags |= FLAG_BOOL_TRUE
        else:
            p.flags &= ~FLAG_BOOL_TRUE
        return True

    def get_array(self, name):
        p = self.find(name)
        if p is not None and p.parsed and isinstance(p.value, list):
            return p.value
        return None

    def get_map(self, name):
        p = self.find(name)
        if p is not None and p.parsed and isinstance(p.value, MapVal):
            return p.value.pairs
        return None

    def get_struct(self, name):
        p = self.find(name)
        if p is not None and p.parsed and isinstance(p.value, Struct):
            return p.value
        return None
