"""Resolve Windows audio routes on the UI thread. IDs are local to this session."""
import ctypes as c
from uuid import UUID
from contextlib import contextmanager
import sounddevice as sd

Ptr=c.c_void_p
ole=c.windll.ole32

def method(obj,slot,*args):
	address=c.cast(obj,c.POINTER(c.POINTER(Ptr))).contents[slot]
	fn=c.WINFUNCTYPE(c.c_long,Ptr,*(type(a) for a in args))(address)
	result=fn(obj,*args)
	if result<0:raise OSError(f'Windows audio error {result & 0xffffffff:08x}')

def endpoint_id(device):
	value=c.c_wchar_p()
	method(device,5,c.pointer(value))
	try:return value.value
	finally:ole.CoTaskMemFree(value)

@contextmanager
def enumerator():
	obj=Ptr()
	cls=UUID('bcde0395-e52f-467c-8e3d-c4579291692e').bytes_le
	iid=UUID('a95664d2-9614-4f35-a746-de8db63617e6').bytes_le
	if ole.CoCreateInstance(cls,None,1,iid,c.byref(obj))<0:raise OSError('No audio enumerator')
	try:yield obj
	finally:method(obj,2)

def default_id(role=1):
	# IMMDeviceEnumerator.GetDefaultAudioEndpoint(eRender, role)
	device=Ptr()
	with enumerator() as obj:
		method(obj,4,c.c_int(0),c.c_int(role),c.pointer(device))
		try:return endpoint_id(device)
		finally:method(device,2)

def playback_driver(key):
	# Query Core Audio directly. PortAudio's device list predates installation.
	if not isinstance(key,str) or not key.startswith('{0.0.0.'):raise ValueError('Expected a playback device')
	device,store=Ptr(),Ptr()
	with enumerator() as obj:
		method(obj,5,c.c_wchar_p(key),c.pointer(device))
		try:
			state=c.c_ulong()
			method(device,6,c.pointer(state))
			if state.value!=1:raise OSError('Playback device unavailable')
			method(device,4,c.c_int(0),c.pointer(store))
			try:return string_property(store,'a8b865dd-2e3d-4094-ad97-e593a70c75d6',8).casefold()
			finally:method(store,2)
		finally:method(device,2)

def string_property(store,guid,pid):
	# IPropertyStore.GetValue, VT_LPWSTR in a PROPVARIANT.
	key=c.create_string_buffer(UUID(guid).bytes_le+pid.to_bytes(4,'little'))
	value=(c.c_ulonglong*3)()
	method(store,5,c.pointer(key),c.pointer(value))
	try:
		if value[0]&65535==31:return c.c_wchar_p.from_buffer(value,8).value or ''
		return ''
	finally:ole.PropVariantClear(c.byref(value))

def metadata(index):
	# PortAudio owns this IMMDevice. Release only the property store we open.
	device=Ptr()
	get=c.CDLL(sd._libname).PaWasapi_GetIMMDevice
	if get(index,c.byref(device))!=0 or not device:raise OSError('No endpoint')
	store=Ptr()
	method(device,4,c.c_int(0),c.pointer(store))
	try:
		driver=string_property(store,'a8b865dd-2e3d-4094-ad97-e593a70c75d6',8)
		desc=string_property(store,'a45c254e-df1c-4efd-8020-67d146a850e0',2)
		return endpoint_id(device),driver,desc
	finally:method(store,2)

MIC_NAME='TimbreX Virtual Mic'
ORIGINAL_NAME='CABLE Output'

@contextmanager
def audio_policy():
	# Undocumented Windows interface. Callers verify changes independently.
	client=Ptr()
	cls=UUID('870af99c-171d-4f9e-af0d-e63df40c2bc9').bytes_le
	iid=UUID('f8679f50-850a-41cf-9c72-430f290290c8').bytes_le
	if ole.CoCreateInstance(cls,None,1,iid,c.byref(client))<0:raise OSError('Audio policy unavailable')
	try:yield client
	finally:method(client,2)

def set_playback_default(endpoint,role):
	with audio_policy() as client:
		method(client,13,c.c_wchar_p(endpoint),c.c_int(role))

def set_capture_label(endpoint,label):
	with audio_policy() as client:
		key=c.create_string_buffer(UUID('a45c254e-df1c-4efd-8020-67d146a850e0').bytes_le+(2).to_bytes(4,'little'))
		buf=c.create_unicode_buffer(label)
		value=(c.c_ulonglong*3)(31,c.addressof(buf),0)
		method(client,12,c.c_wchar_p(endpoint),c.c_int(0),c.pointer(key),c.pointer(value))

class Routes:
	def __init__(self):
		self.outputs={}
		self.names={}
		self.cable=None
		self.recording=None
		self.capture=None
		self.label=None
		self.virtual=set()
		self.default=None
		inputs=[]
		outputs=[]
		for i,d in enumerate(sd.query_devices()):
			api=sd.query_hostapis(d['hostapi'])
			if api['name']!='Windows WASAPI':continue
			self.names[i]=d['name']
			if api['default_output_device']==i:self.default=i
			try:
				key,driver,desc=metadata(i)
			except (OSError,AttributeError):
				continue
			if d['max_output_channels']:self.outputs[key]=i
			if driver.casefold()!='vbaudiovacwdm':continue
			self.virtual.add(i)
			if desc=='CABLE Input' and d['max_output_channels']>=2:outputs.append(i)
			# The recording endpoint's friendly name can be changed in Windows.
			if d['max_input_channels']:inputs.append((i,key,desc))
		if len(outputs)==len(inputs)==1:
			self.cable=outputs[0]
			i,self.capture,self.label=inputs[0]
			self.capture_index=i
			self.recording=self.names[i]

	def rename(self):
		target={ORIGINAL_NAME:MIC_NAME,MIC_NAME:ORIGINAL_NAME}.get(self.label)
		if not target or not self.capture:raise OSError('No matching recording device')
		key,driver,old=metadata(self.capture_index)
		if (key,driver.casefold(),old)!=(self.capture,'vbaudiovacwdm',self.label):
			raise OSError('Recording device changed')
		set_capture_label(key,target)
		if metadata(self.capture_index)[2]!=target:raise OSError('Rename not confirmed')
		self.label=target
		self.recording=target+self.recording[len(old):] if self.recording.startswith(old) else target

	def monitor(self):
		try:index=self.outputs.get(default_id())
		except OSError:index=None
		if 'XBOX_360_DEVICE_' in self.names.get(index,''):
			return None,'Xbox headset selected. Choose speakers in Windows Sound settings'
		if index in self.virtual or (index is None and self.default in self.virtual):
			return None,'Choose speakers or headphones as the Windows default'
		if index is None:return None,'Check the Windows default output and reopen TimbreX'
		return index,self.names[index]

def open_output(index,callback):
	channels=sd.query_devices(index)['max_output_channels']
	return sd.OutputStream(device=index,channels=channels,samplerate=48000,latency='low',
		extra_settings=sd.WasapiSettings(auto_convert=True),callback=callback)

def exclusive_output(index,callback):
	"""Request one 4 ms stereo period. Fail if the device is already in use."""
	from audio_sessions import active_sessions
	if active_sessions(index):raise RuntimeError('Speakers in use by another audio session')
	return sd.OutputStream(device=index,channels=2,samplerate=48000,dtype='int16',
		blocksize=192,latency=0,callback=callback,
		extra_settings=sd.WasapiSettings(exclusive=True,explicit_sample_format=True))
