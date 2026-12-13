"""PUKEY 2.0 interface. Tk operations run on the UI thread."""
import os, json, time, queue, threading, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from PIL import Image, ImageTk, ImageDraw
import pukey_cheat as pc
import save_service as saves
from runtime import Runtime, Binding, LiveSelection, TARGETS, int32

BG='#100f16'; SIDE='#16131e'; PANEL='#1d1926'; PANEL2='#252030'; LINE='#352c42'
TEXT='#f6eff8'; DIM='#aaa0b6'; PINK='#f05b9d'; GOLD='#e4be78'; GREEN='#78d6b1'; RED='#ff899d'
FONT=('Microsoft YaHei UI',10); SMALL=('Microsoft YaHei UI',9)

def label(parent,text='',size=10,color=TEXT,bold=False,**kw):
    return tk.Label(parent,text=text,font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),fg=color,bg=parent.cget('bg'),anchor='w',**kw)
def button(parent,text,command,primary=False,small=False):
    return tk.Button(parent,text=text,command=command,font=SMALL if small else FONT,bg=PINK if primary else PANEL2,fg='#190d19' if primary else TEXT,activebackground='#ff86b7' if primary else '#3b2c48',activeforeground=TEXT,relief='flat',bd=0,highlightthickness=0,cursor='hand2',padx=16,pady=8)
def card(parent):
    return tk.Frame(parent,bg=PANEL,highlightbackground=LINE,highlightthickness=1,bd=0)
def entry(parent,var=None,width=14):
    return ttk.Entry(parent,textvariable=var,width=width,font=FONT)

class ScrollPage(tk.Frame):
    def __init__(self,master):
        super().__init__(master,bg=BG)
        self.cv=tk.Canvas(self,bg=BG,highlightthickness=0);self.sb=ttk.Scrollbar(self,command=self.cv.yview)
        self.cv.configure(yscrollcommand=self.sb.set);self.sb.pack(side='right',fill='y');self.cv.pack(side='left',fill='both',expand=True)
        self.body=tk.Frame(self.cv,bg=BG);self.win=self.cv.create_window(0,0,window=self.body,anchor='nw')
        self.body.bind('<Configure>',lambda e:self.cv.configure(scrollregion=self.cv.bbox('all')))
        self.cv.bind('<Configure>',lambda e:self.cv.itemconfigure(self.win,width=e.width))

class JsonDialog(tk.Toplevel):
    def __init__(self,master,title,value):
        super().__init__(master);self.title(title);self.configure(bg=PANEL);self.result=None
        self.geometry('630x430');self.minsize(480,300);self.transient(master)
        label(self,title,15,bold=True).pack(anchor='w',padx=22,pady=(20,5))
        label(self,'整数、true / false、数组或映射；保留 JSON 格式。',9,DIM).pack(anchor='w',padx=22)
        self.text=tk.Text(self,bg=BG,fg=TEXT,insertbackground=PINK,relief='flat',font=FONT,undo=True)
        self.text.pack(fill='both',expand=True,padx=22,pady=16);self.text.insert('1.0',json.dumps(value,ensure_ascii=False,indent=2))
        row=tk.Frame(self,bg=PANEL);row.pack(fill='x',padx=22,pady=(0,20))
        button(row,'应用到编辑草稿',self.accept,True).pack(side='right');button(row,'取消',self.destroy).pack(side='right',padx=10)
        self.bind('<Escape>',lambda e:self.destroy());self.grab_set();self.text.focus_set()
    def accept(self):
        try:self.result=json.loads(self.text.get('1.0','end'))
        except Exception as exc:messagebox.showerror('JSON 格式有误',str(exc),parent=self);return
        self.destroy()

class App(tk.Tk):
    def __init__(self,testing=False):
        super().__init__();self.testing=testing;self.closing=False
        self.title('酒鬼女神的酒诡 · 酒馆助手 2.0');self.geometry('1280x860');self.minsize(1020,700);self.configure(bg=BG)
        try:self.iconbitmap(default=os.path.join(pc.HERE,'assets','icon.ico'))
        except tk.TclError:pass
        self.proc=pc.Process();self.runtime=None;self.busy=False;self.jobs=queue.Queue();self.worker=None
        self.selection=LiveSelection();self.scanner=None;self.scan_epoch=0;self.scan_busy=False
        self.save_edits={};self.save_view=None;self.current_page='home';self.pages={};self.nav={}
        self.logs=[];self.glass_rows=[];self.overlay=None;self.support=None
        self.scope=tk.StringVar(value='save');self.auto=tk.BooleanVar(value=True)
        self.hotkey_var=tk.BooleanVar(value=bool(pc.CFG.data.get('hotkeys',True)))
        self.hotkeys=None;self._last_running=False;self._stopped_at=None;self._queue_error=False;self._last_locate=0
        self._styles();self._shell();self._build_home();self._build_live();self._build_glasses();self._build_save();self._build_tools()
        self.show_page('home');self.protocol('WM_DELETE_WINDOW',self.on_close)
        self.bind_all('<MouseWheel>',self._wheel,add='+');self.bind('<Escape>',lambda e:self.stop_locks())
        if not testing:
            self.after(200,self._pump);self.after(300,self._poll);self.after(200,self._lock_tick);self.toggle_hotkeys()
        self._dark_titlebar()

    def _styles(self):
        st=ttk.Style(self);st.theme_use('clam');st.configure('.',font=FONT,background=BG,foreground=TEXT)
        st.configure('TEntry',fieldbackground=BG,foreground=TEXT,insertcolor=PINK,bordercolor=LINE,padding=8)
        st.configure('TCombobox',fieldbackground=BG,background=PANEL2,foreground=TEXT,arrowcolor=PINK,padding=7)
        st.map('TCombobox',fieldbackground=[('readonly',BG)],foreground=[('readonly',TEXT)],selectbackground=[('readonly',BG)])
        st.configure('TCheckbutton',background=PANEL,foreground=TEXT,font=SMALL)
        st.map('TCheckbutton',background=[('active',PANEL)],indicatorcolor=[('selected',PINK)])
        st.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=TEXT,rowheight=34,borderwidth=0,font=SMALL)
        st.configure('Treeview.Heading',background=PANEL2,foreground=DIM,font=SMALL,padding=8,relief='flat')
        st.map('Treeview',background=[('selected','#563047')],foreground=[('selected',TEXT)])
        st.configure('Vertical.TScrollbar',background=LINE,troughcolor=BG,borderwidth=0,arrowcolor=DIM)
        st.configure('Horizontal.TProgressbar',background=PINK,troughcolor=PANEL2,borderwidth=0)
        for opt,val in [('background',PANEL),('foreground',TEXT),('selectBackground','#563047'),('font',FONT)]:self.option_add('*TCombobox*Listbox.'+opt,val)

    def _shell(self):
        self.sidebar=tk.Frame(self,bg=SIDE,width=214);self.sidebar.pack(side='left',fill='y');self.sidebar.pack_propagate(False)
        im=Image.open(os.path.join(pc.HERE,'assets','logo_small.png')).convert('RGBA');im.thumbnail((178,100));self.logo=ImageTk.PhotoImage(im)
        tk.Label(self.sidebar,image=self.logo,bg=SIDE).pack(pady=(28,2));label(self.sidebar,'酒 馆 助 手',13,GOLD,True).pack(pady=(0,6))
        label(self.sidebar,'PUKEY  /  TOOLKIT 2.0',8,DIM).pack(pady=(0,30))
        for key,title,num in [('home','一键爽玩','01'),('live','实时修改','02'),('glasses','酒杯透视','03'),('save','存档编辑','04'),('tools','工具与备份','05')]:
            b=button(self.sidebar,f'{num}     {title}',lambda k=key:self.show_page(k));b.configure(anchor='w',bg=SIDE,padx=20,pady=14);b.pack(fill='x',padx=12,pady=3);self.nav[key]=b
        bottom=tk.Frame(self.sidebar,bg=SIDE);bottom.pack(side='bottom',fill='x',padx=18,pady=20)
        button(bottom,'♡  支持作者',self.show_support).pack(fill='x',pady=(0,18))
        self.conn_label=label(bottom,'●  等待游戏启动',10,DIM,True);self.conn_label.pack(anchor='w')
        self.conn_detail=label(bottom,'离线时可以编辑存档',8,DIM,wraplength=177,justify='left');self.conn_detail.pack(anchor='w',pady=8)
        self.connect_btn=button(bottom,'连接 / 重新定位',self.connect,True,True);self.connect_btn.pack(fill='x')
        button(bottom,'启动游戏',self.launch,small=True).pack(fill='x',pady=(8,0))
        self.main=tk.Frame(self,bg=BG);self.main.pack(side='left',fill='both',expand=True)
        top=tk.Frame(self.main,bg=BG);top.pack(fill='x',padx=28,pady=(25,14))
        self.page_title=label(top,'一键爽玩',22,bold=True);self.page_title.pack(side='left');label(top,'单机助手  /  v2.0.0',9,DIM).pack(side='right',padx=4)
        self.subtitle=label(self.main,'',9,DIM);self.subtitle.pack(anchor='w',padx=28,pady=(0,16))
        self.footer=tk.Frame(self.main,bg=SIDE);self.footer.pack(side='bottom',fill='x')
        self.status=tk.StringVar(value='欢迎来到酒馆。先启动游戏，或直接编辑已有存档。')
        self.status_label=label(self.footer,textvariable=self.status,size=9,color=DIM,wraplength=830,justify='left');self.status_label.pack(anchor='w',padx=24,pady=12)
        self.container=tk.Frame(self.main,bg=BG);self.container.pack(fill='both',expand=True,padx=24,pady=(0,14))

    def _page(self,key):
        p=ScrollPage(self.container);self.pages[key]=p;return p.body
    def show_page(self,key):
        self.current_page=key
        for k,p in self.pages.items():p.pack_forget();self.nav[k].configure(bg='#352235' if k==key else SIDE,fg=PINK if k==key else DIM)
        self.pages[key].pack(fill='both',expand=True)
        titles={'home':('一键爽玩','选好生效方式，再按需要使用预设。每一次操作都有明确反馈。'),'live':('实时修改','目标、定位和锁定共享同一份状态。切换目标会停止锁定。'),'glasses':('酒杯透视','读取当前桌面真实饮品数据；每秒刷新，也可以打开悬浮窗。'),'save':('存档编辑','先编辑草稿，再保存。仅更新你修改的字段，每次写入都会备份。'),'tools':('工具与备份','恢复存档、管理待保存内容、查看操作记录。')}
        self.page_title.configure(text=titles[key][0]);self.subtitle.configure(text=titles[key][1])
        if key=='save' and self.save_view is None:self.reload_save()
        if key=='tools':self.refresh_tools()
        if key=='home':self.refresh_values()

    def _build_home(self):
        p=self._page('home');hero=tk.Frame(p,bg='#302035',height=150);hero.pack(fill='x',pady=(0,16));hero.pack_propagate(False)
        self.hero_canvas=tk.Canvas(hero,bg='#302035',highlightthickness=0);self.hero_canvas.pack(fill='both',expand=True);self.hero_canvas.bind('<Configure>',self._draw_hero)
        strip=card(p);strip.pack(fill='x',pady=(0,12));label(strip,'生效方式',10,bold=True).pack(side='left',padx=18,pady=15)
        for text,val in [('实时 · 当前游戏','live'),('存档 · 下次启动','save')]:
            tk.Radiobutton(strip,text=text,variable=self.scope,value=val,command=self.scope_changed,bg=PANEL,fg=TEXT,selectcolor='#573147',activebackground=PANEL,activeforeground=PINK,font=SMALL,indicatoron=False,relief='flat',bd=0,padx=16,pady=9).pack(side='left',padx=4)
        self.scope_hint=label(p,'',9,GOLD,wraplength=840,justify='left');self.scope_hint.pack(anchor='w',pady=(0,12))
        grid=tk.Frame(p,bg=BG);grid.pack(fill='x')
        for c in range(3):grid.columnconfigure(c,weight=1,uniform='cards')
        self.quick_labels={}
        quick=[('Coins','金币','购买、加注的底气','999,999'),('PlayerLevel','玩家等级','直接设置当前等级','99'),('TotalXP','总经验','设置累计经验值','999,999'),('AlcoholMax','永久醉酒上限','本局上限在实时页修改','999'),('InitialActiveTrickCount','初始手牌','下一次发牌时使用','9'),('LP','剩余生命','蜡烛数量 / LP','99')]
        for idx,(key,title,desc,value) in enumerate(quick):
            c=card(grid);c.grid(row=idx//3,column=idx%3,sticky='nsew',padx=(0,12 if idx%3!=2 else 0),pady=(0,12))
            label(c,title,11,bold=True).pack(anchor='w',padx=18,pady=(14,4));lab=label(c,'—',25,GOLD,True);lab.pack(anchor='w',padx=18);self.quick_labels[key]=lab
            label(c,desc,8,DIM).pack(anchor='w',padx=18,pady=(2,10));button(c,'设为 '+value,lambda k=key:self.quick({k:TARGETS[k][3]}),small=True).pack(fill='x',padx=18,pady=(0,14))
        c=card(p);c.pack(fill='x',pady=(2,14));label(c,'少点几次，多玩一会儿',12,bold=True).pack(anchor='w',padx=18,pady=(16,4))
        label(c,'资源礼包：金币 999999、等级 99、经验 999999、永久上限 999、手牌 9、生命 99。',9,DIM,wraplength=840,justify='left').pack(anchor='w',padx=18)
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=16)
        button(row,'应用资源礼包',lambda:self.quick({k:TARGETS[k][3] for k in self.quick_labels}),True).pack(side='left')
        button(row,'我方清醒（实时归零）',lambda:self.quick({'DrinkValue':0},force_live=True)).pack(side='left',padx=10)
        button(row,'查看酒杯度数 →',lambda:self.show_page('glasses')).pack(side='left')
        c=card(p);c.pack(fill='x',pady=(0,12));label(c,'收集与探索  /  写入存档，下次启动生效',11,bold=True).pack(anchor='w',padx=18,pady=(16,10))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=(0,16))
        for text,kind in [('已收集灵魂 ×99','souls'),('搜索次数补至 999','search'),('技能提升至已见最高级','skills')]:button(row,text,lambda k=kind:self.preset(k),small=True).pack(side='left',padx=(0,8))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=(0,16))
        button(row,'解锁已识别饮品',self.unlock_drinks,small=True).pack(side='left')
        self.catalog_hint=label(row,'连接游戏后识别真实饮品 ID',8,DIM);self.catalog_hint.pack(side='left',padx=12)
        self.scope_changed()
    def _draw_hero(self,event):
        w,h=max(1,event.width),max(1,event.height)
        im=Image.open(os.path.join(pc.HERE,'assets','bg.jpg')).convert('RGB').resize((w,h),Image.Resampling.LANCZOS);tint=Image.new('RGBA',(w,h));draw=ImageDraw.Draw(tint)
        for x in range(w):draw.line((x,0,x,h),fill=(31,19,37,int(225-80*x/max(1,w))))
        self.hero_image=ImageTk.PhotoImage(Image.alpha_composite(im.convert('RGBA'),tint));cv=self.hero_canvas;cv.delete('all');cv.create_image(0,0,image=self.hero_image,anchor='nw');cv.create_rectangle(0,0,4,h,fill=PINK,outline='')
        cv.create_text(25,27,text='WELCOME TO THE BAR',font=('Segoe UI',9,'bold'),fill=GOLD,anchor='w')
        cv.create_text(25,64,text='今晚，按你的规则干杯。',font=('Microsoft YaHei UI',21,'bold'),fill=TEXT,anchor='w')
        cv.create_text(25,108,text='01  启动并连接游戏     02  选择生效方式     03  应用并查看结果',font=SMALL,fill='#c8b6ce',anchor='w')
    def scope_changed(self):
        if hasattr(self,'scope_hint'):self.scope_hint.configure(text='实时模式：先连接并自动定位；写入后回读校验。部分游戏 UI 在下一次交互时刷新。' if self.scope.get()=='live' else '存档模式：不用连接。游戏运行中会排队，退出游戏后保存；请保持本工具开启。')
        self.refresh_values()

    def _build_live(self):
        p=self._page('live');c=card(p);c.pack(fill='x',pady=(0,14));label(c,'01  选择要修改的目标',12,bold=True).pack(anchor='w',padx=20,pady=(18,12))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=20,pady=(0,12));self.target_keys=list(TARGETS)+['Custom']
        self.target_combo=ttk.Combobox(row,state='readonly',values=[v[0] for v in TARGETS.values()]+['自定义整数（高级扫描）'],width=24)
        self.target_combo.current(0);self.target_combo.pack(side='left');self.target_combo.bind('<<ComboboxSelected>>',lambda e:self.target_changed())
        button(row,'自动定位此目标',self.bind_target,True).pack(side='left',padx=12);self.live_current=label(row,'当前  —',13,GOLD,True);self.live_current.pack(side='left',padx=8)
        self.binding_info=label(c,'连接后可以直接定位常用目标，无需手动搜索数字。',9,DIM);self.binding_info.pack(anchor='w',padx=20,pady=(0,18))
        c=card(p);c.pack(fill='x',pady=(0,14));label(c,'02  修改或持续锁定',12,bold=True).pack(anchor='w',padx=20,pady=(18,12))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=20,pady=(0,14));label(row,'目标值',9,DIM).pack(side='left',padx=(0,12));self.write_value=tk.StringVar(value='999999')
        entry(row,self.write_value).pack(side='left');button(row,'写入一次',self.write_once,True).pack(side='left',padx=12);button(row,'读取当前值',self.read_target).pack(side='left')
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=20,pady=(0,12));self.mode_combo=ttk.Combobox(row,state='readonly',values=['固定为目标值'],width=24);self.mode_combo.current(0)
        self.mode_combo.pack(side='left');self.mode_combo.bind('<<ComboboxSelected>>',lambda e:self.stop_locks());self.lock_button=button(row,'开启锁定',self.toggle_lock);self.lock_button.pack(side='left',padx=12)
        button(row,'停止全部锁定  Esc',self.stop_locks).pack(side='left');self.lock_hint=label(c,'当前未锁定。目标值同时用于单次写入与固定锁定。',9,DIM,wraplength=820,justify='left');self.lock_hint.pack(anchor='w',padx=20,pady=(0,18))
        c=card(p);c.pack(fill='x',pady=(0,14));label(c,'高级扫描  /  自动定位不可用时使用',12,bold=True).pack(anchor='w',padx=20,pady=(18,5))
        label(c,'输入当前整数 → 扫描 → 让数值变化 → 填新值并筛选；只绑定一个确认的地址。',9,DIM,wraplength=820,justify='left').pack(anchor='w',padx=20,pady=(0,12))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=20,pady=(0,10));self.scan_value=tk.StringVar();entry(row,self.scan_value).pack(side='left')
        button(row,'首次扫描',self.scan_first,small=True).pack(side='left',padx=8);button(row,'按新值筛选',self.scan_filter,small=True).pack(side='left');button(row,'取消 / 清空',self.reset_scan,small=True).pack(side='left',padx=8)
        self.scan_label=label(c,'尚未扫描',9,DIM);self.scan_label.pack(anchor='w',padx=20,pady=(0,8));self.scan_progress=ttk.Progressbar(c,maximum=100);self.scan_progress.pack(fill='x',padx=20,pady=(0,8))
        self.results=ttk.Treeview(c,columns=('addr','value'),show='headings',height=4,selectmode='browse');self.results.heading('addr',text='候选地址（最多显示 200 个）');self.results.heading('value',text='读到的整数');self.results.pack(fill='x',padx=20);self.results.bind('<Double-1>',lambda e:self.use_candidate())
        button(c,'绑定选中地址',self.use_candidate,small=True).pack(anchor='w',padx=20,pady=12)

    def target_changed(self):
        self.stop_locks();self.reset_scan();key=self.target_keys[self.target_combo.current()];self.selection.select(key)
        self.mode_combo.configure(values=['固定为目标值','每次数值变化后 +N','每次数值变化后 −N'] if key in ('DrinkValue','FamAlcohol') else ['固定为目标值']);self.mode_combo.current(0)
        self.write_value.set(str(TARGETS[key][3]) if key in TARGETS else '0');self.binding_info.configure(text='目标已切换，旧地址已清除。请重新定位。');self.live_current.configure(text='当前  —')
        self.lock_hint.configure(text='增减模式响应任何醉酒值变化（含技能和恢复），不能把变化次数当作精确喝酒次数。' if key in ('DrinkValue','FamAlcohol') else '当前目标仅支持固定锁定；数值变化模式不会作用到金币或等级。')
    def bind_target(self):
        if self.selection.key=='Custom':self.notify('自定义目标请使用下方高级扫描。');return
        if not self.runtime:self.connect();return
        try:
            self.stop_locks();self.selection.binding=self.runtime.binding(self.selection.key)
            self.binding_info.configure(text='已绑定：'+TARGETS[self.selection.key][0]+'  ·  地址 0x%X'%self.selection.binding.address);self.read_target();self.notify('已定位当前目标，可以写入或锁定。')
        except Exception as e:self.notify(str(e),error=True)
    def read_target(self):
        try:
            if not self.selection.binding:raise ValueError('请先自动定位目标或绑定扫描地址')
            self.live_current.configure(text=f'当前  {self.selection.binding.read():,}')
        except Exception as e:self.notify(str(e),error=True)
    def write_once(self):
        try:
            if not self.selection.binding:raise ValueError('请先定位当前目标')
            self.stop_locks();value=int32(self.write_value.get());self.selection.binding.write(value);self.read_target();self.refresh_values();self.notify(f'已写入 {value:,}，回读校验通过。')
        except Exception as e:self.notify(str(e),error=True)
    def toggle_lock(self):
        if self.selection.locked:self.stop_locks();return
        try:
            self.selection.arm(('fixed','change_add','change_sub')[self.mode_combo.current()],self.write_value.get());self.lock_button.configure(text='锁定中 · 点击停止',bg='#51314a',fg=PINK)
            self.notify('已锁定 '+TARGETS.get(self.selection.key,('自定义整数',))[0]+'；切换目标或按 Esc 会停止。')
        except Exception as e:self.notify(str(e),error=True)
    def stop_locks(self):
        self.selection.locked=False;self.selection.last=None
        if hasattr(self,'lock_button'):self.lock_button.configure(text='开启锁定',bg=PANEL2,fg=TEXT)
    def _lock_tick(self):
        if self.closing:return
        try:
            if self.selection.locked:
                if not self.proc.alive:raise RuntimeError('游戏已退出，锁定已停止')
                if self.selection.binding.owner and self.runtime:
                    if self.runtime.binding(self.selection.key).address!=self.selection.binding.address:raise RuntimeError('场景目标已变更，锁定已停止')
                self.selection.tick();self.read_target()
        except Exception as e:self.stop_locks();self.selection.binding=None;self.notify(str(e),error=True)
        self.after(180,self._lock_tick)
    def reset_scan(self):
        self.scan_epoch+=1
        if self.scanner:self.scanner.cancelled=True
        self.scanner=None;self.stop_locks();self.selection.binding=None
        if hasattr(self,'results'):self.results.delete(*self.results.get_children());self.scan_label.configure(text='尚未扫描');self.scan_progress['value']=0
    def scan_first(self):
        if self.busy or self.scan_busy:self.notify('请等待当前定位或扫描完成。');return
        if not self.proc.alive:self.notify('请先启动并连接游戏。',error=True);return
        try:value=int32(self.scan_value.get())
        except Exception:self.notify('请输入范围内的整数。',error=True);return
        self.reset_scan();self.scanner=pc.Scanner(self.proc);scanner=self.scanner;epoch=self.scan_epoch;self.scan_busy=True;self.scan_label.configure(text='正在扫描；可以取消，界面仍可操作。')
        self._background(lambda:scanner.first_scan(value,lambda f:self.jobs.put(('progress',epoch,f))),lambda n:self._scan_done(epoch,n),lambda e:self._scan_error(epoch,e))
    def scan_filter(self):
        if self.scan_busy or self.busy:return
        if not self.scanner:self.notify('请先进行首次扫描。');return
        try:value=int32(self.scan_value.get())
        except Exception:self.notify('请输入变化后的整数。',error=True);return
        self.stop_locks();self.selection.binding=None;self.scan_busy=True;epoch=self.scan_epoch;scanner=self.scanner
        self._background(lambda:scanner.filter('eq',value),lambda n:self._scan_done(epoch,n),lambda e:self._scan_error(epoch,e))
    def _scan_done(self,epoch,n):
        self.scan_busy=False
        if epoch!=self.scan_epoch or not self.scanner:return
        self.results.delete(*self.results.get_children())
        for addr,value in self.scanner.read_values(200):self.results.insert('','end',iid=str(addr),values=('0x%X'%addr,value))
        self.scan_progress['value']=100;self.scan_label.configure(text=f'剩余 {n:,} 个候选。'+('请继续变化数值并筛选；不会自动猜选地址。' if n>1 else ''))
        if n==1:self.results.selection_set(str(self.scanner.results[0]));self.use_candidate()
        elif n==0:self.notify('没有匹配结果，请核对游戏数值后重新扫描。')
    def _scan_error(self,epoch,error):
        self.scan_busy=False
        if epoch==self.scan_epoch:self.notify('扫描失败：'+str(error),error=True)
    def use_candidate(self):
        if self.scan_busy:return
        selected=self.results.selection()
        if not selected:self.notify('请先在候选表中选中一个地址。');return
        self.stop_locks();addr=int(selected[0]);self.selection.binding=Binding(self.proc,self.selection.key,0,addr,b'',self.proc.generation)
        self.binding_info.configure(text='手动绑定 0x%X · 仅本次连接有效；换场景后请重新扫描。'%addr);self.read_target()

    def _build_glasses(self):
        p=self._page('glasses');bar=card(p);bar.pack(fill='x',pady=(0,16));left=tk.Frame(bar,bg=PANEL);left.pack(side='left',padx=20,pady=18)
        label(left,'看清这一桌，再决定下一杯。',14,bold=True).pack(anchor='w');self.glass_status=label(left,'进入酒吧，打出饮品后显示当前桌面的酒杯。',9,DIM);self.glass_status.pack(anchor='w',pady=(6,0))
        button(bar,'打开悬浮窗',self.toggle_overlay,True).pack(side='right',padx=20);button(bar,'刷新',self.refresh_glasses).pack(side='right')
        grid=tk.Frame(p,bg=BG);grid.pack(fill='x',pady=(0,14));self.glass_display=[]
        for i in range(3):
            grid.columnconfigure(i,weight=1,uniform='glass');c=card(grid);c.grid(row=0,column=i,sticky='nsew',padx=(0,12 if i<2 else 0))
            label(c,f'酒 杯  {i+1:02d}',10,GOLD,True).pack(anchor='w',padx=20,pady=(18,10))
            cv=tk.Canvas(c,width=180,height=82,bg=PANEL,highlightthickness=0);cv.pack(fill='x',padx=18)
            cv.create_polygon(60,10,124,10,114,68,70,68,fill='#39293f',outline='#9b6e96',width=2);cv.create_polygon(67,34,117,34,111,63,73,63,fill='#ba4d81',outline='');cv.create_line(78,16,75,28,fill='#f1b6d0',width=3)
            degree=label(c,'—',32,PINK,True);degree.pack(anchor='w',padx=20);detail=label(c,'等待桌面酒杯',9,DIM,justify='left');detail.pack(anchor='w',padx=20,pady=(0,18));self.glass_display.append((degree,detail))
        c=card(p);c.pack(fill='x',pady=(0,14));label(c,'当前桌面 · 全部酒杯',11,bold=True).pack(anchor='w',padx=18,pady=14)
        self.glass_tree=ttk.Treeview(c,columns=('index','id','alcohol','multiplier','degree','known'),show='headings',height=5)
        for key,title,width in [('index','桌面序号',80),('id','饮品 ID',90),('alcohol','基础酒精值',100),('multiplier','酒杯倍率',100),('degree','杯面参考值',120),('known','游戏杯面状态',130)]:self.glass_tree.heading(key,text=title);self.glass_tree.column(key,width=width,anchor='center')
        self.glass_tree.pack(fill='x',padx=16,pady=(0,16));c=card(p);c.pack(fill='x');label(c,'读数说明',11,bold=True).pack(anchor='w',padx=18,pady=(14,6))
        label(c,'序号按游戏桌面列表排列，不保证对应屏幕左右。杯面参考值 = 基础酒精值 × 酒杯倍率；忽略酒杯效果的饮品保留基础值。\n特殊饮品和角色技能仍可能改变最终结算；这里不预测最终醉酒增量。',9,DIM,wraplength=820,justify='left').pack(anchor='w',padx=18,pady=(0,16))
    def refresh_glasses(self,quiet=False):
        rows=[];state='等待连接游戏并自动定位'
        if self.runtime:
            try:rows=self.runtime.glasses();state=f'已读取 {len(rows)} 杯 · '+time.strftime('%H:%M:%S') if rows else '桌面暂无酒杯，打出饮品后自动显示。'
            except Exception as e:state=str(e)
        self.glass_rows=rows;self.glass_status.configure(text=state)
        for i,(degree,detail) in enumerate(self.glass_display):
            if i<len(rows):
                r=rows[i];degree.configure(text=f"{r['degree']:g}°");detail.configure(text=f"饮品 #{r['DrinkID']}  ·  {'已揭示' if r['opened'] else '隐藏'}\n基础 {r['Alcohol']}  ×  {r['multiplier']:g}{'（此饮品忽略倍率）' if r['ignores_multiplier'] else ''}")
            else:degree.configure(text='—');detail.configure(text='等待桌面酒杯')
        self.glass_tree.delete(*self.glass_tree.get_children())
        for r in rows:self.glass_tree.insert('','end',values=(r['index'],r['DrinkID'],r['Alcohol'],f"{r['multiplier']:g}"+('（忽略）' if r['ignores_multiplier'] else ''),f"{r['degree']:g}",'已揭示' if r['opened'] else '隐藏'))
        if self.overlay and self.overlay.winfo_exists():self.overlay_text.set('\n'.join(f"第 {r['index']} 杯     {r['degree']:g}°    饮品 #{r['DrinkID']}" for r in rows) or state)
        if not quiet:self.notify(state)
    def toggle_overlay(self):
        if self.overlay and self.overlay.winfo_exists():self.overlay.destroy();self.overlay=None;return
        top=tk.Toplevel(self);self.overlay=top;top.title('酒杯透视 · 悬浮窗');top.configure(bg=PANEL);top.geometry('360x260');top.attributes('-topmost',True);top.attributes('-alpha',.95)
        label(top,'PUKEY  /  酒杯透视',12,PINK,True).pack(anchor='w',padx=18,pady=18);self.overlay_text=tk.StringVar(value='等待桌面酒杯')
        label(top,textvariable=self.overlay_text,size=13,justify='left',wraplength=325).pack(anchor='w',padx=18)
        label(top,'窗口化 / 无边框游戏可显示悬浮窗\n每秒更新 · 关闭窗口即可隐藏',8,DIM).pack(side='bottom',anchor='w',padx=18,pady=16);self.refresh_glasses(quiet=True)

    def _build_save(self):
        p=self._page('save');c=card(p);c.pack(fill='x',pady=(0,14));row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=14)
        button(row,'保存已编辑字段',self.save_changes,True).pack(side='left');button(row,'重新读取',self.reload_save).pack(side='left',padx=10);button(row,'编辑选中项',self.edit_save).pack(side='left')
        self.search_var=tk.StringVar();self.search_var.trace_add('write',lambda *_:self.render_save());entry(row,self.search_var,18).pack(side='right');label(row,'搜索 ',9,DIM).pack(side='right')
        self.save_path_label=label(c,'',8,DIM,wraplength=820,justify='left');self.save_path_label.pack(anchor='w',padx=18,pady=(0,14))
        c=card(p);c.pack(fill='both',expand=True);self.save_tree=ttk.Treeview(c,columns=('name','value','state'),show='headings',height=13,selectmode='browse')
        for key,text,width in [('name','属性 / 字段',270),('value','当前值',380),('state','状态',80)]:self.save_tree.heading(key,text=text);self.save_tree.column(key,width=width,minwidth=70)
        sb=ttk.Scrollbar(c,command=self.save_tree.yview);self.save_tree.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');self.save_tree.pack(fill='both',expand=True,padx=8,pady=8);self.save_tree.bind('<Double-1>',lambda e:self.edit_save())
        self.save_draft_label=label(p,'双击条目进行编辑。数组、映射和已解析结构体支持 JSON 编辑。',9,DIM,wraplength=820,justify='left');self.save_draft_label.pack(anchor='w',pady=12)
    def reload_save(self):
        if self.save_edits and not messagebox.askyesno('放弃未保存的草稿？',f'将丢弃 {len(self.save_edits)} 个尚未保存的字段。',parent=self):return
        try:self.save_view,path=saves.load();self.save_edits={};self.save_path_label.configure(text=path);self.render_save();self.notify(f'已读取 {len(self.save_view.props)} 个存档字段。')
        except Exception as e:self.save_view=None;self.save_path_label.configure(text=str(e));self.notify(str(e),error=True)
    def render_save(self):
        if not hasattr(self,'save_tree'):return
        self.save_tree.delete(*self.save_tree.get_children())
        if not self.save_view:return
        query=self.search_var.get().lower().strip()
        for prop in self.save_view.props:
            name=pc.PROP_INFO.get(prop.name,(prop.name,''))[0]
            if query and query not in (name+' '+prop.name).lower():continue
            try:saves.as_json(prop);readonly=prop.name in saves.READ_ONLY
            except ValueError:readonly=True
            state='只读' if readonly else ('待保存' if prop.name in self.save_edits else '可编辑')
            self.save_tree.insert('','end',iid=prop.name,values=(name+'  /  '+prop.name,pc.fmt_value(prop),state))
        self.save_draft_label.configure(text=f'草稿：{len(self.save_edits)} 个修改。保存时，游戏运行中的改动会加入队列。')
    def edit_save(self):
        selected=self.save_tree.selection()
        if not selected:return
        prop=self.save_view.find(selected[0])
        try:
            if prop.name in saves.READ_ONLY:raise ValueError('此字段保持只读')
            dlg=JsonDialog(self,'修改 '+pc.PROP_INFO.get(prop.name,(prop.name,''))[0],saves.as_json(prop));self.wait_window(dlg)
            if dlg.result is None:return
            saves.apply_edits(self.save_view,{prop.name:dlg.result});self.save_edits[prop.name]=dlg.result;self.render_save()
        except Exception as e:self.notify(str(e),error=True)
    def save_changes(self):
        if not self.save_edits:self.notify('没有待保存的草稿。');return
        try:msg=saves.commit(dict(self.save_edits),'manual');self.save_edits={};self.render_save();self.notify(msg)
        except Exception as e:self.notify('保存失败：'+str(e),error=True)

    def _build_tools(self):
        p=self._page('tools');c=card(p);c.pack(fill='x',pady=(0,14));label(c,'连接与存档',12,bold=True).pack(anchor='w',padx=18,pady=(16,12))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=(0,12));button(row,'选择 GameData.sav',self.choose_save,small=True).pack(side='left');button(row,'打开存档目录',lambda:self.open_path(os.path.dirname(pc.save_path())),small=True).pack(side='left',padx=8);button(row,'导出诊断日志',self.export_log,small=True).pack(side='left')
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=(0,16));ttk.Checkbutton(row,text='自动连接游戏',variable=self.auto).pack(side='left');ttk.Checkbutton(row,text='启用热键 F5–F9（实时资源修改）',variable=self.hotkey_var,command=self.toggle_hotkeys).pack(side='left',padx=20)
        label(c,'F5 金币 999999  ·  F6 等级 99  ·  F7 我方本局上限 999  ·  F8 初始手牌 9  ·  F9 经验 999999',8,DIM,wraplength=820,justify='left').pack(anchor='w',padx=18,pady=(0,16))
        c=card(p);c.pack(fill='x',pady=(0,14));label(c,'待保存队列',12,bold=True).pack(anchor='w',padx=18,pady=(16,8));self.pending_label=label(c,'暂无待保存内容',9,GOLD,wraplength=820,justify='left');self.pending_label.pack(anchor='w',padx=18,pady=(0,8))
        row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=(0,16));button(row,'退出游戏后立即保存',self.flush_queue,small=True).pack(side='left');button(row,'清空待保存队列',self.clear_pending,small=True).pack(side='left',padx=10)
        c=card(p);c.pack(fill='x',pady=(0,14));label(c,'自动备份 · 恢复点',12,bold=True).pack(anchor='w',padx=18,pady=(16,10))
        self.backup_tree=ttk.Treeview(c,columns=('time','name','size'),show='headings',height=5,selectmode='browse')
        for key,title,width in [('time','备份时间',160),('name','文件名',480),('size','大小',80)]:self.backup_tree.heading(key,text=title);self.backup_tree.column(key,width=width)
        self.backup_tree.pack(fill='x',padx=18);row=tk.Frame(c,bg=PANEL);row.pack(fill='x',padx=18,pady=14)
        button(row,'立即备份',self.backup_now,True,True).pack(side='left');button(row,'恢复选中备份',self.restore_backup,small=True).pack(side='left',padx=10);button(row,'打开备份目录',lambda:self.open_path(pc.BACKUP_DIR),small=True).pack(side='left')
        c=card(p);c.pack(fill='x');label(c,'操作记录',12,bold=True).pack(anchor='w',padx=18,pady=14);self.log_text=tk.Text(c,height=6,bg=PANEL,fg=DIM,font=SMALL,relief='flat',state='disabled',wrap='word');self.log_text.pack(fill='x',padx=18,pady=(0,16))
    def refresh_tools(self):
        pending=saves.pending_edits();names=[pc.PROP_INFO.get(k,(k,''))[0] for k in pending]
        self.pending_label.configure(text=('待保存 '+str(len(names))+' 个字段：'+ '、'.join(names) if names else '暂无待保存字段')+('；存在旧版任务，可执行或清空。' if not pc.pending_empty() else ''))
        self.backup_tree.delete(*self.backup_tree.get_children());os.makedirs(pc.BACKUP_DIR,exist_ok=True)
        for f in sorted(Path(pc.BACKUP_DIR).glob('*.sav'),key=lambda p:p.stat().st_mtime,reverse=True)[:200]:
            st=f.stat();self.backup_tree.insert('','end',iid=str(f),values=(pc.human_time(st.st_mtime),f.name,f'{st.st_size:,} B'))
        self._render_log()
    def choose_save(self):
        if saves.pending_edits() or not pc.pending_empty():self.notify('请先执行或清空待保存队列，再切换存档目录。',error=True);return
        path=filedialog.askopenfilename(parent=self,title='选择 GameData.sav',filetypes=[('GameData.sav','GameData.sav')])
        if not path:return
        try:
            pc.gvas.SaveFile.load(path)
            if Path(path).name!='GameData.sav':raise ValueError('请选择名称为 GameData.sav 的主存档')
            if self.save_edits and not messagebox.askyesno('切换存档','切换会丢弃当前编辑草稿。继续？',parent=self):return
            pc.CFG.data['save_dir']=str(Path(path).parent);pc.CFG.save();self.save_edits={};self.save_view=None;self.reload_save();self.refresh_values()
        except Exception as e:self.notify(str(e),error=True)
    def backup_now(self):
        try:_,path=saves.load();dest=pc.backup_file(path,'manual');self.notify('已创建备份：'+Path(dest).name);self.refresh_tools()
        except Exception as e:self.notify(str(e),error=True)
    def restore_backup(self):
        selected=self.backup_tree.selection()
        if not selected:self.notify('请先选择一个备份。');return
        if pc.game_running():self.notify('恢复备份前请先退出游戏，避免被游戏覆盖。',error=True);return
        if saves.pending_edits() or not pc.pending_empty():self.notify('请先执行或清空待保存队列，避免恢复后被再次改写。',error=True);return
        src=Path(selected[0])
        if not messagebox.askyesno('恢复此备份？',src.name+'\n\n当前存档会先自动备份，然后恢复所选内容。',parent=self):return
        try:save=pc.gvas.SaveFile.load(str(src));pc.write_save(save,pc.save_path(),tag='before_restore');self.save_edits={};self.save_view=None;self.refresh_values();self.refresh_tools();self.notify('已恢复：'+src.name)
        except Exception as e:self.notify('恢复失败：'+str(e),error=True)
    def clear_pending(self):
        if not messagebox.askyesno('清空待保存队列？','这些尚未写入的修改将被取消，当前存档不受影响。',parent=self):return
        pc.CFG.data['pending_edits']={};pc.CFG.data['pending']={};pc.CFG.save();self.refresh_tools();self.notify('待保存队列已清空。')
    def flush_queue(self):
        if pc.game_running():self.notify('游戏仍在运行，待退出后再保存。');return
        try:
            legacy=pc.apply_pending() if not pc.pending_empty() else None;msg=saves.flush();self._queue_error=False;self.notify(msg or legacy or '暂无待保存内容。');self.refresh_tools()
        except Exception as e:self._queue_error=True;self.notify('自动保存失败，队列已保留：'+str(e),error=True)
    def open_path(self,path):
        try:os.makedirs(path,exist_ok=True);os.startfile(path)
        except Exception as e:self.notify(str(e),error=True)
    def export_log(self):
        path=filedialog.asksaveasfilename(parent=self,title='导出诊断日志',defaultextension='.txt',initialfile='PUKEY_诊断日志.txt',filetypes=[('文本','*.txt')])
        if path:Path(path).write_text('PUKEY Toolkit 2.0\nPID: '+str(self.proc.pid)+'\n状态: '+self.conn_detail.cget('text')+'\n\n'+'\n'.join(self.logs),encoding='utf8');self.notify('诊断日志已导出。')

    def show_support(self):
        if self.support and self.support.winfo_exists():self.support.lift();return
        top=tk.Toplevel(self);self.support=top;top.title('支持作者 · 感谢你的鼓励');top.configure(bg=BG);top.resizable(False,False);top.transient(self)
        size=min(520,max(320,self.winfo_screenheight()-220));im=Image.open(os.path.join(pc.HERE,'assets','support_author.jpg'));im.thumbnail((size,size),Image.Resampling.LANCZOS);top.qr_image=ImageTk.PhotoImage(im)
        label(top,'谢谢你，请我喝一杯咖啡。',15,bold=True).pack(anchor='w',padx=22,pady=(20,6));label(top,'自愿赞赏，感谢支持作者继续维护。',9,DIM).pack(anchor='w',padx=22,pady=(0,16))
        tk.Label(top,image=top.qr_image,bg=BG).pack(padx=22);button(top,'关闭',top.destroy).pack(fill='x',padx=22,pady=18);top.bind('<Escape>',lambda e:top.destroy());top.update_idletasks()
        top.geometry('+%d+%d'%(self.winfo_rootx()+max(0,(self.winfo_width()-top.winfo_width())//2),self.winfo_rooty()+30));self._dark_titlebar(top)

    def refresh_values(self):
        if not hasattr(self,'quick_labels'):return
        values={}
        if self.scope.get()=='live' and self.runtime:
            try:values=self.runtime.values()
            except Exception:pass
        elif self.scope.get()=='save':
            try:save,_=saves.load();values={key:save.get_int(key,None) for key in self.quick_labels}
            except Exception:pass
        for key,lab in self.quick_labels.items():
            value=values.get(key);lab.configure(text=f'{value:,}' if value is not None else '—')
    def quick(self,edits,force_live=False):
        try:
            if force_live or self.scope.get()=='live':
                if not self.proc.alive or not self.runtime:raise ValueError('请先启动并连接游戏，等待自动定位完成')
                bindings={k:self.runtime.binding(k) for k in edits};originals={k:b.read() for k,b in bindings.items()};written=[]
                try:
                    for k,b in bindings.items():b.write(edits[k]);written.append(k)
                except Exception:
                    for k in written:
                        try:bindings[k].write(originals[k])
                        except Exception:pass
                    raise
                self.notify(f'已实时写入 {len(edits)} 项并回读校验；游戏 UI 在下一次交互时刷新。')
            else:self.notify(saves.commit(edits,'quick'))
            self.refresh_values()
        except Exception as e:self.notify(str(e),error=True)
    def unlock_drinks(self):
        try:
            if not self.runtime or not self.runtime.catalog:raise ValueError('请先连接游戏并完成自动定位，识别真实饮品目录')
            save,_=saves.load();ids=sorted(set(save.get_array('UnlockedDrinkIDs') or [])|set(self.runtime.catalog))
            self.notify(saves.commit({'UnlockedDrinkIDs':ids},'drinks'))
        except Exception as exc:self.notify(str(exc),error=True)
    def preset(self,kind):
        try:self.notify(saves.commit(saves.preset(kind),kind));self.refresh_values()
        except Exception as e:self.notify(str(e),error=True)
    def connect(self):
        if self.busy or self.scan_busy:self.notify('正在处理，请稍候。');return
        self.stop_locks();self.reset_scan();self.runtime=None
        if not self.proc.alive:
            if not self.proc.attach():
                self.conn_label.configure(text='●  等待连接',fg=GOLD);self.conn_detail.configure(text=self.proc.error);self.notify(self.proc.error,error=True);return
        self.busy=True;self._last_locate=time.monotonic();self.connect_btn.configure(state='disabled',text='正在自动定位…')
        self.conn_label.configure(text='●  已连接游戏',fg=GREEN);self.conn_detail.configure(text=f'PID {self.proc.pid} · 定位中')
        runtime=Runtime(self.proc);self._locating=runtime;self.notify('已连接游戏，正在识别当前运行对象…');self._background(lambda:runtime.locate(),self._located,self._locate_error)
    def _located(self,runtime):
        self.busy=False;self.connect_btn.configure(state='normal',text='连接 / 重新定位')
        if runtime.generation!=self.proc.generation or not self.proc.alive:return
        self.conn_label.configure(text='●  已连接游戏',fg=GREEN)
        self.runtime=runtime;self.catalog_hint.configure(text=f'当前已识别 {len(runtime.catalog)} 种启用饮品；不会填入猜测 ID')
        self.scope_changed();in_bar='BCS_MainGameSubsystem' in runtime.instances
        self.conn_detail.configure(text=f'PID {self.proc.pid} · '+('实时功能就绪' if in_bar else '等待进入酒吧'))
        self.notify('自动定位完成。'+('可使用实时修改与酒杯透视。' if in_bar else '当前为标题场景，进入酒吧后继续定位。'));self.bind_target();self.refresh_glasses(quiet=True)
    def _locate_error(self,error):
        self.busy=False;self.runtime=None;self.connect_btn.configure(state='normal',text='连接 / 重新定位');self.conn_detail.configure(text='已连接，自动定位暂不可用');self.notify(str(error),error=True)
    def _background(self,fn,done,error):
        def work():
            try:result=fn();self.jobs.put(('done',done,result))
            except Exception as exc:self.jobs.put(('done',error,exc))
        self.worker=threading.Thread(target=work,daemon=True);self.worker.start()
    def _pump(self):
        if self.closing:return
        try:
            while True:
                kind,a,b=self.jobs.get_nowait()
                try:
                    if kind=='done':a(b)
                    elif kind=='progress' and a==self.scan_epoch:self.scan_progress['value']=b*100
                    elif kind=='hotkey':self._hotkey(a)
                except Exception as exc:self.notify('后台任务回调失败：'+str(exc),error=True)
        except queue.Empty:pass
        self.after(60,self._pump)
    def _poll(self):
        if self.closing:return
        try:
            running=pc.game_running()
            if self.proc.h and not self.proc.alive:
                self.stop_locks();self.reset_scan();self.proc.detach();self.runtime=None;self.glass_rows=[]
                self.conn_label.configure(text='●  游戏已退出',fg=DIM);self.conn_detail.configure(text='离线存档编辑可用');self.notify('游戏已退出，实时地址和锁定已清除。');self.refresh_glasses(quiet=True)
            if self._last_running and not running:self._stopped_at=time.monotonic()
            if running:self._stopped_at=None
            self._last_running=running
            if not running and not self._queue_error and (saves.pending_edits() or not pc.pending_empty()):
                if self._stopped_at is None:self._stopped_at=time.monotonic()
                elif time.monotonic()-self._stopped_at>=3:self.flush_queue()
            if self.runtime:
                try:
                    for cls in self.runtime.instances:self.runtime.instance(cls)
                except RuntimeError:
                    self.runtime=None;self.stop_locks();self.selection.binding=None
            if running and self.auto.get() and not self.busy and not self.scan_busy:
                need=not self.proc.alive or not self.runtime or 'BCS_MainGameSubsystem' not in self.runtime.instances
                if need and time.monotonic()-self._last_locate>12:self.connect()
            if self.proc.alive and self.runtime:
                if self.current_page=='home':self.refresh_values()
                if self.current_page=='glasses' or self.overlay:self.refresh_glasses(quiet=True)
                if self.current_page=='live' and self.selection.binding:
                    try:self.live_current.configure(text=f'当前  {self.selection.binding.read():,}')
                    except Exception:self.stop_locks();self.selection.binding=None;self.live_current.configure(text='当前  —')
        except Exception as exc:self.notify('状态检查：'+str(exc),error=True)
        self.after(1000,self._poll)
    def launch(self):
        try:os.startfile('steam://rungameid/'+pc.APPID);self.auto.set(True);self.notify('正在通过 Steam 启动游戏；启动后会自动连接。')
        except Exception as e:self.notify('启动失败：'+str(e),error=True)
    def toggle_hotkeys(self):
        if self.hotkeys:self.hotkeys.stop();self.hotkeys=None
        pc.CFG.data['hotkeys']=self.hotkey_var.get()
        if self.hotkey_var.get() and not self.testing:
            binds=[('F5','Coins'),('F6','PlayerLevel'),('F7','PlayerBattleMax'),('F8','InitialActiveTrickCount'),('F9','TotalXP')]
            self.hotkeys=pc.GlobalHotkeys(binds,lambda key:self.jobs.put(('hotkey',key,None)));self.hotkeys.start();self.after(800,self._check_hotkeys)
    def _check_hotkeys(self):
        if self.closing or not self.hotkeys:return
        if len(self.hotkeys.registered)<5:self.notify('部分热键已被其他程序占用；界面按钮仍可使用。',error=True)
    def _hotkey(self,key):self.quick({key:TARGETS[key][3]},force_live=True)
    def notify(self,text,error=False):
        text=str(text);self.status.set(text);self.status_label.configure(fg=RED if error else DIM);self.logs.append(time.strftime('%H:%M:%S')+'  '+text);self.logs=self.logs[-300:]
        if self.current_page=='tools' and hasattr(self,'log_text'):self._render_log()
    def _render_log(self):
        self.log_text.configure(state='normal');self.log_text.delete('1.0','end');self.log_text.insert('1.0','\n'.join(self.logs));self.log_text.see('end');self.log_text.configure(state='disabled')
    def report_callback_exception(self,exc,value,tb):
        self.notify('操作失败：'+str(value),error=True);self.logs.append(''.join(traceback.format_exception(exc,value,tb)))
    def _wheel(self,event):
        if event.widget.winfo_toplevel() is not self:return
        if isinstance(event.widget,(ttk.Treeview,tk.Text,ttk.Combobox)):return
        if self.current_page in self.pages:self.pages[self.current_page].cv.yview_scroll(int(-event.delta/120),'units')
    def _dark_titlebar(self,window=None):
        try:
            import ctypes
            target=window or self;target.update_idletasks();hwnd=ctypes.windll.user32.GetParent(target.winfo_id());v=ctypes.c_int(1);ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd,20,ctypes.byref(v),4)
        except Exception:pass
    def on_close(self):
        if self.save_edits and not messagebox.askyesno('关闭助手？',f'有 {len(self.save_edits)} 个编辑草稿尚未保存。关闭将丢弃草稿。',parent=self):return
        if (saves.pending_edits() or not pc.pending_empty()) and pc.game_running():
            if not messagebox.askyesno('待保存队列仍在等待游戏退出','关闭后队列会保留，但需要下次打开本工具才会执行。仍要关闭？',parent=self):return
        if not pc.game_running() and (saves.pending_edits() or not pc.pending_empty()):self.flush_queue()
        self.closing=True;self.stop_locks();self.reset_scan()
        if hasattr(self,'_locating'):self._locating.cancelled=True
        if self.hotkeys:self.hotkeys.stop()
        pc.CFG.save();self.withdraw();self._finish_close()
    def _finish_close(self):
        if self.worker and self.worker.is_alive():self.after(50,self._finish_close);return
        self.proc.detach();self.destroy()
