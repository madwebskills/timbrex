"""WinUSB receiver transport for 045e:0291."""
import ctypes as c
from ctypes import wintypes as w
import re
import subprocess
import sys
import time

P=c.c_void_p
kernel=c.WinDLL('kernel32',use_last_error=True)
usb=c.WinDLL('winusb',use_last_error=True)

def bind(lib,name,result,*args):
	f=getattr(lib,name)
	f.restype=result
	f.argtypes=args
	return f

create=bind(kernel,'CreateFileW',P,w.LPCWSTR,w.DWORD,w.DWORD,P,w.DWORD,w.DWORD,P)
close=bind(kernel,'CloseHandle',w.BOOL,P)
initialise=bind(usb,'WinUsb_Initialize',w.BOOL,P,P)
free=bind(usb,'WinUsb_Free',w.BOOL,P)
associated=bind(usb,'WinUsb_GetAssociatedInterface',w.BOOL,P,c.c_ubyte,P)
settings=bind(usb,'WinUsb_QueryInterfaceSettings',w.BOOL,P,c.c_ubyte,P)
query=bind(usb,'WinUsb_QueryPipe',w.BOOL,P,c.c_ubyte,c.c_ubyte,P)
policy=bind(usb,'WinUsb_SetPipePolicy',w.BOOL,P,c.c_ubyte,w.DWORD,w.DWORD,P)
read=bind(usb,'WinUsb_ReadPipe',w.BOOL,P,c.c_ubyte,P,w.DWORD,P,P)

class Pipe(c.Structure):
	_fields_=[('kind',c.c_int),('address',c.c_ubyte),('size',c.c_ushort),('interval',c.c_ubyte)]

def paths():
	out=subprocess.check_output(['pnputil.exe','/enum-devices','/connected','/deviceid',
		r'USB\VID_045E&PID_0291','/interfaces'],encoding='oem',errors='replace',creationflags=subprocess.CREATE_NO_WINDOW,timeout=8)
	return sorted(set(re.findall(r'\\\\\?\\USB#VID_045E&PID_0291#\S+',out,re.I)))
from contextlib import ExitStack
from collections import deque
import threading

write=bind(usb,'WinUsb_WritePipe',w.BOOL,P,c.c_ubyte,P,w.DWORD,P,P)

class WinReceiver:
	def __init__(self):
		self.stack=ExitStack()
		self.stop=threading.Event()
		self.rows=deque(maxlen=128)
		self.skips=0
		self.error=None
		self.pipes={}
		self.ready=[0,0]
		self.last=[0,0]
		self.states=[0,0]
		self.events=[0]*4

	def __enter__(self):
		try:return self.open_pipes()
		except (OSError,RuntimeError) as exc:
			raise ConnectionError(str(exc)) from exc

	def open_pipes(self):
		from receiver_mode import current
		if current()!='winusb':
			raise RuntimeError('Controller mode is active. Click Reconnect to enable microphone mode.')
		with ExitStack() as stack:
			choices=paths()
			if len({p.split('#')[2].lower() for p in choices})!=1:
				raise RuntimeError('Connect one WinUSB receiver.')
			for path in choices:
				h=create(path,0xc0000000,3,None,3,0x40000000,None)
				if h==P(-1).value:continue
				first=P()
				if initialise(h,c.byref(first)):break
				close(h)
			else:raise RuntimeError('Cannot open WinUSB receiver. Check driver and close other mixers.')
			stack.callback(close,h)
			stack.callback(free,first)
			for n in (0,2,4,5,6,7):
				other=first
				if n:
					other=P()
					if not associated(first,n-1,c.byref(other)):raise c.WinError(c.get_last_error())
					stack.callback(free,other)
				desc=(c.c_ubyte*9)()
				if not settings(other,0,desc):raise c.WinError(c.get_last_error())
				required={n+129}
				if n in (4,6):required.add(n+1)
				for i in range(desc[4]):
					p=Pipe()
					if not query(other,0,i,c.byref(p)):raise c.WinError(c.get_last_error())
					if desc[2]!=n or p.kind!=3 or p.address not in required or p.size!=32:continue
					timeout=w.DWORD(200)
					if not policy(other,p.address,3,4,c.byref(timeout)):raise c.WinError(c.get_last_error())
					self.pipes[p.address]=other
					required.remove(p.address)
				if required:raise RuntimeError('Unexpected receiver layout')
			for ep in (0x81,0x83,0x85,0x87,0x86,0x88):
				t=threading.Thread(target=self.listen,args=(ep,),daemon=True)
				t.start()
				stack.callback(t.join)
				stack.callback(self.stop.set)
			self.stack=stack.pop_all()
		return self

	def __exit__(self,*args):
		self.stack.close()

	def listen(self,ep):
		# Poll connection reports even while both audio pipes are idle.
		status=ep&1
		length=32 if status else 64
		i=(0x88-ep)//2
		buf=c.create_string_buffer(64)
		size=w.DWORD()
		while not self.stop.is_set():
			if not read(self.pipes[ep],ep,buf,length,c.byref(size),None):
				code=c.get_last_error()
				if code==121:continue
				self.error=c.WinError(code)
				return
			if status:
				self.events[(ep-0x81)//2]+=1
				continue
			row=buf.raw
			now=time.perf_counter_ns()//1000
			if size.value!=64 or not (row[0]^row[32])&128:
				self.ready[i]=0
				continue
			self.ready[i]=min(8,self.ready[i]+1) if now-self.last[i]<40000 else 1
			self.last[i]=now
			if len(self.rows)==self.rows.maxlen:self.skips+=1
			self.rows.append((i,now,row))

	def batch(self):
		if self.error:raise ConnectionError('Receiver disconnected. Waiting for USB.') from self.error
		return [self.rows.popleft() for _ in range(len(self.rows))]

	def colours(self):
		return tuple(self.states)

	def set_colour(self,i,rgb):
		if i not in (0,1) or len(rgb)!=3:raise ValueError('Invalid colour')
		if self.ready[i]<8 or time.perf_counter_ns()//1000-self.last[i]>100000:
			self.states[i]=0
			return
		ep=7-2*i
		buf=c.create_string_buffer(bytes([1,1,0,0,3,12,*rgb,0,0,0]),12)
		size=w.DWORD()
		self.states[i]=2 if write(self.pipes[ep],ep,buf,12,c.byref(size),None) and size.value==12 else 3
