"""Exclusive audio reader with optional v7 microphone colours."""
import ctypes as c
from ctypes import wintypes as w
import struct

FRAME=struct.Struct('<QII64s')
READ=(0x22<<16)|(1<<14)|(0x801<<2)
COLOUR=(0x22<<16)|(2<<14)|(0x802<<2)
STATUS=(0x22<<16)|(1<<14)|(0x803<<2)
kernel=c.WinDLL('kernel32',use_last_error=True)
create=kernel.CreateFileW
create.argtypes=(w.LPCWSTR,w.DWORD,w.DWORD,c.c_void_p,w.DWORD,w.DWORD,w.HANDLE)
create.restype=w.HANDLE
read=kernel.DeviceIoControl
read.argtypes=(w.HANDLE,w.DWORD,c.c_void_p,w.DWORD,c.c_void_p,w.DWORD,c.POINTER(w.DWORD),c.c_void_p)
read.restype=w.BOOL
kernel.CloseHandle.argtypes=(w.HANDLE,)

class Receiver:
	def __init__(self,lights=False,version=6):
		self.path=r'\\.\LipsRx8' if version==8 else r'\\.\LipsRx6'
		self.lights=lights
		self.buffer=c.create_string_buffer(64*FRAME.size)
		self.handle=None
		self.sequence=None
		self.skips=0
	def __enter__(self):
		self.handle=create(self.path,0xc0000000 if self.lights else 0x80000000,0,None,3,0,None)
		if self.handle==c.c_void_p(-1).value:
			code=c.get_last_error()
			self.handle=None
			if code==2:
				raise FileNotFoundError(2,'Windows cannot find the receiver interface. Check the active receiver driver.')
			raise c.WinError(code)
		return self
	def __exit__(self,*args):
		kernel.CloseHandle(self.handle)
		self.handle=None
	def set_colour(self,slot,rgb):
		if slot not in (0,1) or len(rgb)!=3:raise ValueError('Expected slot and RGB')
		buf=c.create_string_buffer(bytes([slot])+bytes(rgb),4)
		size=w.DWORD()
		if not read(self.handle,COLOUR,buf,4,None,0,c.byref(size),None):
			raise c.WinError(c.get_last_error())
	def colours(self):
		state=(w.DWORD*2)()
		size=w.DWORD()
		if not read(self.handle,STATUS,None,0,state,8,c.byref(size),None):
			raise c.WinError(c.get_last_error())
		if size.value!=8:raise ValueError('Unexpected lighting status')
		return tuple(state)
	def batch(self):
		size=w.DWORD()
		if not read(self.handle,READ,None,0,self.buffer,len(self.buffer),c.byref(size),None):
			raise c.WinError(c.get_last_error())
		return self.unpack(self.buffer[:size.value])
	def unpack(self,data):
		for stamp,seq,slot,row in FRAME.iter_unpack(data):
			if slot>1:raise ValueError('Unknown receiver slot')
			if self.sequence is not None:self.skips+=(seq-self.sequence-1)&0xffffffff
			self.sequence=seq
			yield slot,stamp,row
