# -*- mode: python ; coding: utf-8 -*-
a = Analysis(['pukey_cheat.py'], pathex=[], binaries=[], datas=[('assets','assets')],
    hiddenimports=['gvas','skin','menu_ui','runtime','save_service'], hookspath=[],
    hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False, optimize=0)
pyz = PYZ(a.pure)
exe = EXE(pyz,a.scripts,a.binaries,a.datas,[],name='PUKEY_CheatMenu',debug=False,
    bootloader_ignore_signals=False,strip=False,upx=True,upx_exclude=[],
    runtime_tmpdir=None,console=False,disable_windowed_traceback=False,
    argv_emulation=False,target_arch=None,codesign_identity=None,entitlements_file=None,
    icon=['assets\\icon.ico'])
