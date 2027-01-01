"""Read active WASAPI sessions before attempting an exclusive, silent test."""
from contextlib import contextmanager
from windows_audio import Ptr,UUID,c,sd,method

@contextmanager
def service(index,iid):
	device=Ptr()
	get=c.CDLL(sd._libname).PaWasapi_GetIMMDevice
	if get(index,c.byref(device))!=0 or not device:raise OSError('No endpoint')
	obj=Ptr()
	method(device,3,c.c_char_p(UUID(iid).bytes_le),c.c_uint(23),Ptr(),c.pointer(obj))
	try:yield obj
	finally:method(obj,2)

def active_sessions(index):
	result=[]
	with service(index,'77aa99a0-1bd6-484f-8bc7-2c654c9a9b6f') as manager:
		enum=Ptr()
		method(manager,5,c.pointer(enum))
		try:
			count=c.c_int()
			method(enum,3,c.pointer(count))
			for i in range(count.value):
				session=Ptr()
				method(enum,4,c.c_int(i),c.pointer(session))
				try:
					state=c.c_int()
					method(session,3,c.pointer(state))
					if state.value!=1:continue
					control=Ptr()
					method(session,0,c.c_char_p(UUID('bfb7ff88-7239-4fc9-8fa2-07c950be9c6d').bytes_le),c.pointer(control))
					try:
						pid=c.c_uint()
						method(control,14,c.pointer(pid))
						result.append(pid.value)
					finally:method(control,2)
				finally:method(session,2)
		finally:method(enum,2)
	return result

if __name__=='__main__':
	from windows_audio import Routes
	i,name=Routes().monitor()
	if i is None:raise RuntimeError(name)
	print(name,'active sessions',active_sessions(i))
	with service(i,'1cb9ad4c-dbfa-4c32-b178-c2f568a703b2') as client:
		default,minimum=c.c_int64(),c.c_int64()
		method(client,9,c.pointer(default),c.pointer(minimum))
		print('device periods ms',default.value/10000,minimum.value/10000)
	for n in sorted({2,sd.query_devices(i)['max_output_channels']}):
		for fmt in ('float32','int16','int32'):
			try:
				sd.check_output_settings(device=i,channels=n,samplerate=48000,dtype=fmt,extra_settings=sd.WasapiSettings(exclusive=True,explicit_sample_format=True))
				print(n,fmt,'accepted')
			except sd.PortAudioError as e:print(n,fmt,str(e))
