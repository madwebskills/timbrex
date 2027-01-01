"""Windows x64 setup for the private test build. Preserve the installed Xbox driver."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
from pathlib import Path
import os,subprocess,time,sys,uuid

from rx_native import Receiver

P=c.c_void_p
D=w.DWORD
XNA=(c.c_ubyte*16).from_buffer_copy(uuid.UUID('d61ca365-5af4-4486-998b-9db4734c6ca3').bytes_le)
class Detail(c.Structure):
	_fields_=[('size',D),('date',w.FILETIME),('offset',D),('length',D),('reserved',P),
		('section',c.c_wchar*256),('inf',c.c_wchar*260),('description',c.c_wchar*256),('hardware',c.c_wchar)]

class Device(c.Structure):
	_fields_=[('size',D),('guid',c.c_ubyte*16),('instance',D),('reserved',P)]

class Params(c.Structure):
	_fields_=[('size',D),('flags',D),('extra',D),('window',P),('callback',P),
		('context',P),('queue',P),('class_reserved',P),('reserved',D),('path',c.c_wchar*260)]

class Driver(c.Structure):
	_fields_=[('size',D),('kind',D),('reserved',P),('description',c.c_wchar*256),
		('manufacturer',c.c_wchar*256),('provider',c.c_wchar*256),('date',w.FILETIME),('version',c.c_uint64)]

def api(lib,name,result,*types):
	fn=getattr(lib,name)
	fn.argtypes=types
	fn.restype=result
	return fn

setup=c.WinDLL('setupapi',use_last_error=True)
newdev=c.WinDLL('newdev',use_last_error=True)
devices=api(setup,'SetupDiGetClassDevsW',P,P,w.LPCWSTR,P,D)
enum=api(setup,'SetupDiEnumDeviceInfo',w.BOOL,P,D,P)
prop=api(setup,'SetupDiGetDeviceRegistryPropertyW',w.BOOL,P,P,D,P,P,D,P)
release=api(setup,'SetupDiDestroyDeviceInfoList',w.BOOL,P)
get_params=api(setup,'SetupDiGetDeviceInstallParamsW',w.BOOL,P,P,P)
set_params=api(setup,'SetupDiSetDeviceInstallParamsW',w.BOOL,P,P,P)
build=api(setup,'SetupDiBuildDriverInfoList',w.BOOL,P,P,D)
driver_info=api(setup,'SetupDiEnumDriverInfoW',w.BOOL,P,P,D,D,P)
detail=api(setup,'SetupDiGetDriverInfoDetailW',w.BOOL,P,P,P,P,D,P)
install=api(newdev,'DiInstallDevice',w.BOOL,P,P,P,P,D,P)

def require(ok):
	if not ok:raise c.WinError(c.get_last_error())

def strings(handle,device,key):
	buf=c.create_unicode_buffer(4096)
	if not prop(handle,c.byref(device),key,None,buf,c.sizeof(buf),None):
		if c.get_last_error()==13:return []
		raise c.WinError(c.get_last_error())
	return buf[:].split('\0\0',1)[0].upper().split('\0')

@contextmanager
def receiver_driver():
	if [c.sizeof(t) for t in (Device,Params,Driver)]!=[32,584,1568]:
		raise RuntimeError('This build requires 64-bit Windows.')
	handle=devices(XNA,'USB',None,2) # Present Xbox peripherals only
	require(handle!=P(-1).value)
	try:
		found=[]
		n=0
		while True:
			dev=Device(c.sizeof(Device))
			if not enum(handle,n,c.byref(dev)):
				if c.get_last_error()==259:break
				raise c.WinError(c.get_last_error())
			n+=1
			if r'USB\VID_045E&PID_0291' in strings(handle,dev,1):found.append(dev)
		if len(found)!=1:raise RuntimeError('Connect one supported receiver (045E:0291) with the Microsoft Xbox 360 Wireless Receiver driver selected in Device Manager.')
		dev=found[0]
		if strings(handle,dev,4)!=['XUSB22']:
			raise RuntimeError('Choose Xbox 360 Wireless Receiver for Windows in Device Manager first, then reopen Lips Live.')
		params=Params(c.sizeof(Params))
		ref=c.byref(dev)
		require(get_params(handle,ref,c.byref(params)))
		# RX-A reports 0291. The manually selected Microsoft model lists
		# 0719, so a compatible-only search can return an empty list.
		model=strings(handle,dev,0)[0] # SPDRP_DEVICEDESC, localised
		params.extra|=0x800 # DI_FLAGSEX_ALLOWEXCLUDEDDRVS
		require(set_params(handle,ref,c.byref(params)))
		driver=receiver_model(handle,ref,model)
		yield handle,dev,driver
	finally:
		release(handle)

def receiver_model(handle,ref,model):
	require(build(handle,ref,1)) # SPDIT_CLASSDRIVER
	matches=[]
	for i in range(128):
		driver=Driver(c.sizeof(Driver))
		if not driver_info(handle,ref,1,i,c.byref(driver)):
			if c.get_last_error()==259:break
			raise c.WinError(c.get_last_error())
		if not model or driver.description.upper()!=model:continue
		# Check the returned model, without restricting discovery to one INF.
		buf=c.create_string_buffer(65536)
		info=Detail.from_buffer(buf)
		info.size=c.sizeof(Detail)
		require(detail(handle,ref,c.byref(driver),buf,len(buf),None))
		hardware=c.wstring_at(c.addressof(buf)+Detail.hardware.offset)
		expected=Path(os.environ['SystemRoot'])/'INF'/'xusb22.inf'
		if Path(info.inf)==expected and hardware.upper()==r'USB\VID_045E&PID_0719':
			matches.append(driver)
	if len(matches)!=1:
		raise RuntimeError('The installed model does not uniquely match the Microsoft receiver driver. Check Device Manager.')
	return matches[0]

def active():
	try:
		with Receiver(True,8) as rx:rx.colours()
	except FileNotFoundError:return False
	except OSError as e:
		if e.winerror in (5,32):raise RuntimeError('Receiver busy or access denied. Close any other receiver mixer and reopen Lips Live.') from e
		raise
	return True

class ShellInfo(c.Structure):
	_fields_=[('size',D),('mask',D),('window',P),('verb',w.LPCWSTR),('file',w.LPCWSTR),
		('args',w.LPCWSTR),('directory',w.LPCWSTR),('show',c.c_int),('instance',P),
		('idlist',P),('class_name',P),('key',P),('hotkey',D),('icon',P),('process',P)]

def elevate_setup(action='--setup-only'):
	if action not in ('--setup-only','--bind-winusb','--bind-xusb22','--install-cable'):raise ValueError(action)
	# Run a fresh copy of this bundle. Never pass a driver path from the caller.
	if not getattr(sys,'frozen',False):
		raise RuntimeError('Use the packaged executable for driver setup.')
	shell=c.WinDLL('shell32',use_last_error=True)
	kernel=c.WinDLL('kernel32',use_last_error=True)
	run=api(shell,'ShellExecuteExW',w.BOOL,P)
	wait=api(kernel,'WaitForSingleObject',D,P,D)
	code=api(kernel,'GetExitCodeProcess',w.BOOL,P,P)
	close=api(kernel,'CloseHandle',w.BOOL,P)
	info=ShellInfo(c.sizeof(ShellInfo),0x140,None,'runas',sys.executable,action,None,1)
	previous=os.environ.get('PYINSTALLER_RESET_ENVIRONMENT')
	os.environ['PYINSTALLER_RESET_ENVIRONMENT']='1'
	try:
		if not run(c.byref(info)):
			if c.get_last_error()==1223:return False
			raise c.WinError(c.get_last_error())
	finally:
		if previous is None:os.environ.pop('PYINSTALLER_RESET_ENVIRONMENT',None)
		else:os.environ['PYINSTALLER_RESET_ENVIRONMENT']=previous
	try:
		require(wait(info.process,0xffffffff)==0)
		rc=D()
		require(code(info.process,c.byref(rc)))
		if rc.value==2:return False
		if rc.value:raise RuntimeError('Setup did not finish. Check the installer message and try again.')
	finally:close(info.process)
	if action=='--setup-only' and not active():raise RuntimeError('Receiver setup finished but v8 is not active. Reconnect the receiver and reopen Lips Live.')
	return True

def staged(folder):
	expected=(folder/'rx_observer.inf').read_bytes()
	for path in (Path(os.environ['SystemRoot'])/'INF').glob('oem*.inf'):
		try:
			if path.stat().st_size==len(expected) and path.read_bytes()==expected:
				return path.name
		except FileNotFoundError:
			continue

def check_pending(folder):
	name=staged(folder)
	if name:
		raise RuntimeError(f'Windows already has v8 ({name}), but its microphone connection is unavailable. Setup has stopped.\n\n'
			'If you already restarted, open Device Manager and select the Xbox 360 Wireless Receiver for Windows. '
			'Choose Update driver → Browse my computer → Let me pick and select the same receiver again.')

def prepare(confirm,folder):
	if active():return True
	with receiver_driver() as (_,dev,driver):
		check_pending(folder)
		if not confirm(driver.description):return False
	return elevate_setup()

def setup_only(folder):
	if active():return
	if not c.windll.shell32.IsUserAnAdmin():
		raise RuntimeError('Windows needs administrator approval for receiver setup.')
	with receiver_driver():
		check_pending(folder)
		exe=Path(os.environ['SystemRoot'])/'System32'/'pnputil.exe'
		result=subprocess.run([exe,'/add-driver',folder/'rx_observer.inf'],capture_output=True,
			creationflags=subprocess.CREATE_NO_WINDOW)
		if result.returncode:
			raise RuntimeError('Windows could not stage the private test driver.\n'+
				(result.stdout+result.stderr).decode('oem','replace')[-700:])
	# Rebuild the list after staging the extension.
	with receiver_driver() as (handle,dev,driver):
		reboot=w.BOOL()
		require(install(None,handle,c.byref(dev),c.byref(driver),0,c.byref(reboot)))
	for _ in range(12):
		time.sleep(.5)
		if active():return True
	if reboot.value:return False
	raise RuntimeError('Windows has not activated the extension. Reselect the receiver in Device Manager using Update driver, Browse, Let me pick.')
