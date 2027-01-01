"""Select only the two in-box Microsoft models for a single 045E:0291."""
import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
from pathlib import Path
import os
from windows_setup import (Device,Driver,Detail,Params,D,P,api,setup,devices,enum,
	strings,release,require,get_params,set_params,build,driver_info,detail,install)

models={
	'winusb':('winusb.inf',r'USB\MS_COMP_WINUSB'),
	'xusb22':('xusb22.inf',r'USB\VID_045E&PID_0719')
}
instance=api(setup,'SetupDiGetDeviceInstanceIdW',w.BOOL,P,P,P,D,P)
reopen=api(setup,'SetupDiOpenDeviceInfoW',w.BOOL,P,w.LPCWSTR,P,D,P)

class ReceiverAbsent(RuntimeError):
	pass

def needs_driver(dev):
	# Only a confirmed Device Manager code 28 counts as a fresh installation.
	status,problem=D(),D()
	check=api(c.WinDLL('cfgmgr32'),'CM_Get_DevNode_Status',D,P,P,D,D)
	return check(c.byref(status),c.byref(problem),dev.instance,0)==0 and problem.value==28

@contextmanager
def receiver():
	if c.sizeof(P)!=8:raise RuntimeError('Use the 64-bit Windows build.')
	h=devices(None,'USB',None,6)
	require(h!=P(-1).value)
	try:
		found=[]
		i=0
		while True:
			dev=Device(c.sizeof(Device))
			if not enum(h,i,c.byref(dev)):
				if c.get_last_error()==259:break
				raise c.WinError(c.get_last_error())
			i+=1
			if r'USB\VID_045E&PID_0291' in strings(h,dev,1):found.append(dev)
		if not found:raise ReceiverAbsent('Connect the Xbox receiver.')
		if len(found)!=1:raise RuntimeError('Connect exactly one supported Xbox receiver (045E:0291).')
		dev=found[0]
		service=strings(h,dev,4)
		if not service and needs_driver(dev):
			yield h,dev,'unconfigured'
			return
		if len(service)!=1 or service[0].lower() not in models:
			raise RuntimeError('Select the Microsoft Xbox 360 Wireless Receiver driver in Device Manager first.')
		yield h,dev,service[0].lower()
	finally:release(h)

def current():
	with receiver() as (_,__,mode):return mode

def select(h,dev,target):
	filename,hardware=models[target]
	path=Path(os.environ['SystemRoot'])/'INF'/filename
	params=Params(c.sizeof(Params))
	require(get_params(h,None,c.byref(params)))
	params.flags|=0x10000 # DI_ENUMSINGLEINF
	params.extra|=0x800 # DI_FLAGSEX_ALLOWEXCLUDEDDRVS
	params.path=str(path)
	require(set_params(h,None,c.byref(params)))
	# The target class differs from the current one. Inherit a global list
	# scoped to this system INF, then validate the exact model on this device.
	require(build(h,None,1))
	ref=c.byref(dev)
	name=c.create_unicode_buffer(512)
	require(instance(h,ref,name,len(name),None))
	require(reopen(h,name.value,None,2,ref)) # DIOD_INHERIT_CLASSDRVS
	matches=[]
	for i in range(128):
		driver=Driver(c.sizeof(Driver))
		if not driver_info(h,ref,1,i,c.byref(driver)):
			if c.get_last_error()==259:break
			raise c.WinError(c.get_last_error())
		buf=c.create_string_buffer(65536)
		info=Detail.from_buffer(buf)
		info.size=c.sizeof(Detail)
		require(detail(h,ref,c.byref(driver),buf,len(buf),None))
		if Path(info.inf)==path and c.wstring_at(c.addressof(buf)+Detail.hardware.offset).upper()==hardware:
			matches.append(driver)
	if len(matches)!=1:raise RuntimeError('Could not identify a unique Microsoft model in '+filename)
	return matches[0]

def switch(target):
	if not c.windll.shell32.IsUserAnAdmin():raise RuntimeError('Receiver setup requires administrator approval.')
	with receiver() as (h,dev,mode):
		if mode==target:return False
		if mode=='unconfigured' and target!='winusb':
			raise RuntimeError('Set up microphone mode first.')
		driver=select(h,dev,target)
		reboot=w.BOOL()
		require(install(None,h,c.byref(dev),c.byref(driver),0,c.byref(reboot)))
		return bool(reboot.value)
