"""Preserve playback defaults during an optional VB-CABLE install."""
import ctypes as c
import json,os,time
from pathlib import Path
from windows_audio import default_id,playback_driver,set_playback_default

CABLE='vbaudiovacwdm'
PENDING=Path(os.environ['LOCALAPPDATA'])/'Lips Live'/'speaker-setup.json'

def boot_time():
	ticks=c.windll.kernel32.GetTickCount64
	ticks.restype=c.c_ulonglong
	return time.time()-ticks()/1000

def remember():
	outputs={}
	for role in range(3):
		try:
			key=default_id(role)
			driver=playback_driver(key)
			if driver and driver!=CABLE:outputs[str(role)]=key
		except (OSError,ValueError):pass
	data=dict(boot=boot_time(),saved=time.time(),outputs=outputs)
	try:
		PENDING.parent.mkdir(parents=True,exist_ok=True)
		PENDING.write_text(json.dumps(data))
	except OSError:pass
	return data

def forget():
	try:PENDING.unlink(missing_ok=True)
	except OSError:pass

def restore(data=None):
	at_launch=data is None
	if data is None:
		try:data=json.loads(PENDING.read_text())
		except (OSError,ValueError):return
	if not isinstance(data,dict) or not isinstance(data.get('outputs'),dict):return
	try:
		if not 0<=time.time()-float(data['saved'])<48*3600:
			forget()
			return
		restarted=abs(boot_time()-float(data['boot']))>60
	except (KeyError,ValueError,TypeError):return
	if at_launch and not restarted:return
	for role in range(3):
		target=data['outputs'].get(str(role))
		if not target:continue
		try:
			now=default_id(role)
			if now==target:continue
			if playback_driver(now)!=CABLE:
				# Respect a new choice of speakers before a later reboot.
				data['outputs'].pop(str(role),None)
				continue
			if playback_driver(target) in ('',CABLE):continue
			if default_id(role)!=now:continue
			set_playback_default(target,role)
		except (OSError,ValueError,AttributeError):continue
	if restarted:forget()
	else:
		try:PENDING.write_text(json.dumps(data))
		except OSError:pass

def cable_is_default():
	try:return playback_driver(default_id())==CABLE
	except (OSError,ValueError,AttributeError):return False
