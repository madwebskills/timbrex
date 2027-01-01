# -*- mode: python ; coding: utf-8 -*-


from PyInstaller.utils.win32.versioninfo import VSVersionInfo,FixedFileInfo,StringFileInfo,StringTable,StringStruct,VarFileInfo,VarStruct
from runpy import run_path
info=run_path('src/timbrex_version.py')
version=info['VERSION']
numbers=tuple(map(int,version.split('.')))+(0,)
fields=dict(CompanyName=info['STUDIO'],FileDescription='TimbreX wireless microphone mixer',
	FileVersion=version,InternalName='TimbreX',OriginalFilename='TimbreX.exe',
	ProductName='TimbreX',ProductVersion=version)
metadata=VSVersionInfo(ffi=FixedFileInfo(filevers=numbers,prodvers=numbers,fileType=1),
	kids=[StringFileInfo([StringTable('040904B0',[StringStruct(k,v) for k,v in fields.items()])]),
		VarFileInfo([VarStruct('Translation',[1033,1200])])])

a = Analysis(
	['scripts\\lips_winusb.py'],
	pathex=['src'],
	binaries=[],
	datas=[('assets','assets'),('docs/FFmpeg-NOTICE.txt', '.'),('data/lips-minimal.npz', 'data'),('captures/cable46.zip','vendor')],
	hiddenimports=[],
	hookspath=[],
	hooksconfig={},
	runtime_hooks=[],
	excludes=['pkg_resources','setuptools','pip'],
	noarchive=False,
	optimize=0,
)
# Ship only the x64 PortAudio library used by Windows audio.
for collection in (a.binaries,a.datas):
	collection[:]=[item for item in collection if 'libportaudio' not in item[0].lower() or item[0].lower().endswith('libportaudio64bit.dll')]
pyz = PYZ(a.pure)

exe = EXE(
	pyz,
	a.scripts,
	a.binaries,
	a.datas,
	[],
	name='TimbreX',icon='assets/timbrex.ico',
	version=metadata,
	debug=False,
	bootloader_ignore_signals=False,
	strip=False,
	upx=True,
	upx_exclude=[],
	runtime_tmpdir=None,
	console=False,
	disable_windowed_traceback=False,
	argv_emulation=False,
	target_arch=None,
	codesign_identity=None,
	entitlements_file=None,
)
