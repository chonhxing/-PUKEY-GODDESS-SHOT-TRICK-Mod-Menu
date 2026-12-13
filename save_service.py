"""Validated field edits, applied to the latest save without overwriting other progress."""
import copy
import math
import gvas
import pukey_cheat as pc
from runtime import int32
READ_ONLY = {'SaveDataVersion', 'LastSavedTime'}


def as_json(p):
    if p.type.name == 'BoolProperty':
        return bool(p.flags & gvas.FLAG_BOOL_TRUE)
    if isinstance(p.value, gvas.MapVal):
        return [list(pair) for pair in p.value.pairs]
    if isinstance(p.value, gvas.Struct):
        if p.value.props is None:
            raise ValueError('原始结构体保持只读')
        return {q.name: as_json(q) for q in p.value.props}
    if not p.parsed or isinstance(p.value, bytes):
        raise ValueError('此字段尚未解析，保持只读')
    return p.value


def typed(t, value):
    name = t.name
    if name in ('IntProperty', 'Int32Property', 'Int64Property', 'UInt32Property', 'ByteProperty'):
        if type(value) is not int:
            raise ValueError('整数类型需要整数，不能填写文本或小数')
        lo, hi = {'Int64Property':(-2**63,2**63-1),'UInt32Property':(0,2**32-1),
                  'ByteProperty':(0,255)}.get(name,(-2**31,2**31-1))
        if not lo <= value <= hi:
            raise ValueError('整数超出范围')
    elif name in ('FloatProperty','DoubleProperty'):
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError('需要有限数值')
    elif name in ('NameProperty','StrProperty'):
        if not isinstance(value,str):
            raise ValueError('需要文本')
    elif name in ('ArrayProperty','SetProperty'):
        if not isinstance(value,list) or len(value)>10000:
            raise ValueError('需要 JSON 数组，最多 10000 项')
        value = [typed(t.get(0), x) for x in value]
    elif name == 'MapProperty':
        if not isinstance(value,list) or len(value)>10000:
            raise ValueError('映射格式为 [[键, 值], ...]')
        out=[]
        for pair in value:
            if not isinstance(pair,list) or len(pair)!=2:
                raise ValueError('映射每项必须有一个键和一个值')
            k,v=typed(t.get(0),pair[0]),typed(t.get(1),pair[1])
            if any(k==other for other,_ in out):
                raise ValueError('映射中包含重复的键')
            out.append((k,v))
        return out
    else:
        raise ValueError('此类型保持只读：'+name)
    return value


def set_prop(p,value):
    if p.name in READ_ONLY:
        raise ValueError('存档版本和时间字段保持只读')
    if p.type.name == 'BoolProperty':
        if type(value) is not bool:
            raise ValueError('布尔值请填写 true 或 false')
        p.flags = p.flags | gvas.FLAG_BOOL_TRUE if value else p.flags & ~gvas.FLAG_BOOL_TRUE
    elif isinstance(p.value,gvas.Struct):
        if not p.value.props or not isinstance(value,dict):
            raise ValueError('此结构体需要 JSON 对象')
        names={x.name:x for x in p.value.props}
        if set(value)-set(names):
            raise ValueError('结构体含未知字段')
        for key,val in value.items():
            set_prop(names[key],val)
    elif p.parsed:
        new=typed(p.type,value)
        if isinstance(p.value,gvas.MapVal):
            p.value.pairs=new
        else:
            p.value=new
    else:
        raise ValueError('字段尚未解析，不能修改')


def apply_edits(save, edits):
    # Validate the full batch before mutating the source object.
    trial=copy.deepcopy(save)
    for name,value in edits.items():
        prop=trial.find(name)
        if prop is None:
            raise ValueError('存档没有此字段：'+name)
        set_prop(prop,value)
    data=trial.serialize()
    if gvas.SaveFile.parse(data).serialize()!=data:
        raise ValueError('存档回读校验未通过')
    save.props=trial.props
    return save


def load():
    save,path=pc.load_game_save()
    if save is None:
        raise ValueError('未找到存档：先在游戏中创建存档，或在工具页选择存档文件')
    return save,path


def pending_edits():
    return pc.CFG.data.setdefault('pending_edits',{})


def commit(edits,tag='edit'):
    save,path=load();apply_edits(save,edits)
    if pc.game_running():
        queue=dict(pending_edits());queue.update(edits)
        pc.CFG.data['pending_edits']=queue;pc.CFG.save()
        return '已加入待保存队列；保持本工具开启，退出游戏后自动保存，下次启动生效'
    pc.write_save(save,path,tag=tag)
    return '已保存并自动备份；下次启动游戏生效'


def flush():
    if pc.game_running():
        return None
    edits=dict(pending_edits())
    if not edits:
        return None
    save,path=load();apply_edits(save,edits)
    pc.write_save(save,path,tag='queued')
    pc.CFG.data['pending_edits']={};pc.CFG.save()
    return f'游戏已退出，已保存 {len(edits)} 个待处理字段（已备份）'


def preset(kind):
    save,_=load()
    if kind=='souls':
        p=save.find('AcquiredSoulCounts');pairs=as_json(p)
        if not pairs:
            raise ValueError('还没有已收集的灵魂，请先在游戏中收集')
        return {'AcquiredSoulCounts':[[k,max(int(v),99)] for k,v in pairs]}
    if kind=='search':
        st=save.get_struct('SearchState')
        if not st or not st.props:
            raise ValueError('当前存档没有可编辑的搜索状态')
        values={p.name:999 for p in st.props if p.name in ('RemainingSearchCount','MaxSearchCount')}
        if not values:
            raise ValueError('此存档尚未记录搜索次数')
        return {'SearchState':values}
    if kind=='skills':
        ranks=save.get_map('SkillItemRanks');seen=save.get_map('SeenSkillRanks')
        if not ranks or not ranks.pairs or not seen:
            raise ValueError('还没有可提升的已获得技能')
        known=dict(seen.pairs)
        return {'SkillItemRanks':[[k,max(v,known.get(k,v))] for k,v in ranks.pairs]}
    raise ValueError('未知预设')
