# -*- coding: utf-8 -*-
"""皮肤模块: 用游戏美术生成的 nine-slice 贴图, 给 ttk 控件换皮.

用法:
    import skin
    skin.init(root)            # 加载贴图 + 建立 "pukey" 主题
    skin.FONT_BODY / FONT_TITLE / FONT_NUM / FONT_HEAD ...
    ttk.Button(parent, text="金币拉满", style="Pink.TButton")
"""
import os
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

import sys as _sys
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(getattr(_sys, "_MEIPASS", HERE), "assets")

# 颜色
PINK = "#ee3a88"
PINK_HI = "#ff7ab4"
PINK_DIM = "#a83066"
CREAM = "#f5eef1"
INK = "#15100f"
INK2 = "#0c0809"
TEXT = "#efe6e9"
TEXT_DIM = "#b7a5ac"

_imgs = {}


def _load(name):
    if name not in _imgs:
        _imgs[name] = ImageTk.PhotoImage(Image.open(os.path.join(ASSETS, name)))
    return _imgs[name]


def _border(n):
    return (n, n, n, n)


def init(root):
    """建立主题 (只做一次)."""
    if getattr(init, "_done", False):
        return
    init._done = True

    # 字体族: 游戏内字体 (MiSans / Noto Serif SC Black / Oswald)
    global FONT_BODY, FONT_SMALL, FONT_TITLE, FONT_HEAD, FONT_NUM, FONT_TAB
    fm = root.tk.call("font", "families")
    fams = set(str(x) for x in fm)
    cn = "MiSans" if "MiSans" in fams else ("Microsoft YaHei UI" if "Microsoft YaHei UI" in fams else "Microsoft YaHei")
    serif = "Noto Serif SC Black" if "Noto Serif SC Black" in fams else cn
    num = "Oswald Medium" if "Oswald Medium" in fams else cn
    FONT_BODY = (cn, 11)
    FONT_SMALL = (cn, 9)
    FONT_TITLE = (serif, 20)
    FONT_HEAD = (serif, 13)
    FONT_NUM = (num, 15)
    FONT_TAB = (cn, 12)

    st = ttk.Style(root)
    st.theme_use("clam")

    # ---- 九宫格贴图元素
    st.element_create("Pukey.panel", "image", _load("panel.png"), border=_border(18), sticky="nsew")
    st.element_create("Pukey.panel_alt", "image", _load("panel_alt.png"), border=_border(18), sticky="nsew")
    st.element_create("Pukey.card", "image", _load("card.png"), border=_border(16), sticky="nsew")
    st.element_create("Pukey.band", "image", _load("band.png"), border=_border(10), sticky="nsew")
    st.element_create("Pukey.entry", "image", _load("entry.png"), border=_border(4), sticky="nsew")
    st.element_create("Pukey.btn", "image",
                      _load("btn.png"), ("active", _load("btn_hover.png")),
                      ("pressed", _load("btn_press.png")), border=_border(12), sticky="nsew")
    st.element_create("Pukey.btn_sm", "image",
                      _load("btn.png"), ("active", _load("btn_hover.png")),
                      ("pressed", _load("btn_press.png")), border=_border(5), sticky="nsew")
    st.element_create("Pukey.btnpink", "image",
                      _load("btn_pink.png"), ("active", _load("btn_pink_hover.png")),
                      ("pressed", _load("btn_pink.png")), border=_border(12), sticky="nsew")
    st.element_create("Pukey.btnpink_sm", "image",
                      _load("btn_pink.png"), ("active", _load("btn_pink_hover.png")),
                      ("pressed", _load("btn_pink.png")), border=_border(5), sticky="nsew")
    st.element_create("Pukey.tabon", "image", _load("tab_on.png"), border=_border(10), sticky="nsew")
    st.element_create("Pukey.taboff", "image",
                      _load("tab_off.png"), ("active", _load("btn.png")), border=_border(10), sticky="nsew")

    # ---- 布局
    for name, bg, edge in (("Pukey.TFrame", "#120d10", "#2b1c24"),
                           ("PukeyAlt.TFrame", "#0d090b", "#241a20"),
                           ("Card.TFrame", "#1b1318", "#3a2530")):
        st.layout(name, [("Frame.border", {"sticky": "nsew",
                                           "children": [("Frame.padding", {"sticky": "nsew"})]})])
        st.configure(name, background=bg, bordercolor=edge, borderwidth=1, relief="flat")
    st.layout("Band.TFrame", [("Pukey.band", {"sticky": "nsew"})])
    st.layout("Pukey.TButton", [("Pukey.btn", {"sticky": "nsew",
                                               "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("Small.TButton", [("Pukey.btn_sm", {"sticky": "nsew",
                                                  "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("PinkSmall.TButton", [("Pukey.btnpink_sm", {"sticky": "nsew",
                                                          "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("Pink.TButton", [("Pukey.btnpink", {"sticky": "nsew",
                                                  "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("TabOn.TButton", [("Pukey.tabon", {"sticky": "nsew",
                                                 "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("TabOff.TButton", [("Pukey.taboff", {"sticky": "nsew",
                                                   "children": [("Button.label", {"sticky": "nswe"})]})])
    st.layout("Pukey.TEntry", [("Entry.field", {"sticky": "nsew", "border": "1",
                                                "children": [("Entry.padding", {
                                                    "sticky": "nsew",
                                                    "children": [("Entry.textarea", {"sticky": "nsew"})]})]})])

    # ---- 样式
    st.configure(".", background=INK, foreground=TEXT, font=FONT_BODY, borderwidth=0)
    st.configure("TFrame", background=INK)
    st.configure("Pukey.TFrame", background=INK)
    st.configure("PukeyAlt.TFrame", background=INK2)
    st.configure("Card.TFrame", background="#1d1518")
    st.configure("Band.TFrame", background=PINK)

    for name, fg, f in (("Pukey.TButton", CREAM, FONT_BODY), ("Pink.TButton", "#1a0a12", FONT_BODY),
                        ("TabOn.TButton", "#1a0a12", FONT_TAB), ("TabOff.TButton", TEXT, FONT_TAB)):
        st.configure(name, font=f, foreground=fg, padding=(16, 9), borderwidth=0, focusthickness=0,
                     anchor="center")
        st.map(name, foreground=[("disabled", "#6b5a63")])
    st.configure("Pink.TButton", padding=(18, 6))
    st.configure("TabOn.TButton", padding=(20, 10))
    st.configure("TabOff.TButton", padding=(20, 10))

    st.configure("Pukey.TEntry", fieldbackground="#0b0809", foreground=CREAM, insertcolor=PINK_HI,
                 padding=(6, 4), borderwidth=1, bordercolor="#3a2530", relief="flat",
                 lightcolor="#3a2530", darkcolor="#3a2530")
    st.configure("TEntry", fieldbackground="#0b0809", foreground=CREAM, insertcolor=PINK_HI)

    # 下拉框
    st.configure("TCombobox", fieldbackground="#0b0809", background="#241a20", foreground=CREAM,
                 arrowcolor=PINK, bordercolor="#3a2530", lightcolor="#3a2530", darkcolor="#3a2530",
                 selectbackground="#0b0809", selectforeground=CREAM, padding=(8, 3))
    st.map("TCombobox", fieldbackground=[("readonly", "#0b0809")],
           foreground=[("readonly", CREAM)], background=[("active", "#2e2028")])
    root.option_add("*TCombobox*Listbox.background", "#140e11")
    root.option_add("*TCombobox*Listbox.foreground", CREAM)
    root.option_add("*TCombobox*Listbox.selectBackground", PINK)
    root.option_add("*TCombobox*Listbox.selectForeground", "#1a0a12")
    root.option_add("*TCombobox*Listbox.font", FONT_BODY)


    st.configure("TLabel", background=INK, foreground=TEXT, font=FONT_BODY)
    st.configure("Dim.TLabel", background=INK, foreground=TEXT_DIM, font=FONT_SMALL)
    st.configure("Title.TLabel", background=INK, foreground=CREAM, font=FONT_TITLE)
    st.configure("Head.TLabel", background=INK, foreground=CREAM, font=FONT_HEAD)
    st.configure("Num.TLabel", background=INK, foreground=PINK_HI, font=FONT_NUM)
    st.configure("Pink.TLabel", background=INK, foreground=PINK, font=FONT_BODY)
    st.configure("BandLabel.TLabel", background=PINK, foreground="#1a0a12", font=FONT_HEAD)
    st.configure("BandSmall.TLabel", background=PINK, foreground="#2a0e1a", font=FONT_SMALL)
    st.configure("Card.TLabel", background="#1d1518", foreground=CREAM, font=FONT_BODY)
    st.configure("CardHead.TLabel", background="#1d1518", foreground=CREAM, font=FONT_HEAD)
    st.configure("CardNum.TLabel", background="#1d1518", foreground=PINK_HI, font=FONT_NUM)
    st.configure("CardDim.TLabel", background="#1d1518", foreground=TEXT_DIM, font=FONT_SMALL)

    st.configure("TCheckbutton", background=INK, foreground=TEXT, font=FONT_BODY,
                 indicatorcolor="#2a1c24", focuscolor=PINK)
    st.configure("Pukey.TCheckbutton", background=INK, foreground=TEXT, font=FONT_BODY)
    st.map("Pukey.TCheckbutton", background=[("active", INK)], foreground=[("active", PINK_HI),
            ("selected", PINK)], indicatorcolor=[("selected", PINK), ("!selected", "#3a2530")])
    st.map("TCheckbutton", background=[("active", INK)], foreground=[("active", PINK_HI)],
           indicatorcolor=[("selected", PINK)])

    st.layout("Treeview", [("Treeview.field", {"sticky": "nsew", "border": "0",
                                               "children": [("Treeview.padding", {
                                                   "sticky": "nsew",
                                                   "children": [("Treeview.treearea", {"sticky": "nswe"})]})]})])
    st.configure("Treeview", background="#120d10", fieldbackground="#120d10", foreground=TEXT,
                 font=FONT_BODY, borderwidth=0, rowheight=26, bordercolor="#241a20",
                 lightcolor="#241a20", darkcolor="#241a20")
    st.configure("Treeview.Heading", background="#2a1c24", foreground=CREAM, font=FONT_SMALL, relief="flat")
    st.map("Treeview", background=[("selected", PINK_DIM)], foreground=[("selected", "#ffffff")])
    st.map("Treeview.Heading", background=[("active", "#3a2630")])

    # 滚动条
    st.layout("Pukey.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {
        "sticky": "ns", "children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
    st.configure("Pukey.Vertical.TScrollbar", background="#3a2630", troughcolor=INK2,
                 bordercolor=INK2, arrowcolor=PINK, borderwidth=0)
    st.map("Pukey.Vertical.TScrollbar", background=[("active", PINK_DIM)])

    try:
        root.tk.call("tk", "scaling", 1.25)
    except Exception:
        pass
    return st


_BG_CACHE = {}


def bg_image(width, height):
    """按窗口尺寸返回主背景 PhotoImage (带缓存, 拖动窗口时不重算)."""
    key = (width, height)
    if key in _BG_CACHE:
        return _BG_CACHE[key]
    img = _bg_image(width, height)
    _BG_CACHE[key] = img
    if len(_BG_CACHE) > 4:
        for k in list(_BG_CACHE)[:-4]:
            _BG_CACHE.pop(k, None)
    return img


def _bg_image(width, height):
    """按窗口尺寸返回主背景 PhotoImage (自动裁切缩放)."""
    src = Image.open(os.path.join(ASSETS, "bg.jpg")).convert("RGB")
    s = max(width / src.width, height / src.height)
    im = src.resize((max(1, int(src.width * s)), max(1, int(src.height * s))), Image.LANCZOS)
    l = (im.width - width) // 2
    t = (im.height - height) // 2
    im = im.crop((l, t, l + width, t + height))
    return ImageTk.PhotoImage(im)


def logo():
    return _load("logo.png")


def icon(name):
    return _load(name)
