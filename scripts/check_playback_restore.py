"""Simulate installer and reboot changes without modifying Windows defaults."""
import sys,tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import playback_restore as audio

def check():
	current=['tv','tv','headset']
	drivers={'tv':'hdmi','headset':'usb','cable':audio.CABLE,'other':'realtek'}
	def driver(key):
		if key not in drivers:raise OSError('Unplugged')
		return drivers[key]
	def select(key,role):
		current[role]=key
	with tempfile.TemporaryDirectory() as temp, patch.multiple(audio,
		PENDING=Path(temp)/'pending.json',default_id=lambda role=1:current[role],
		playback_driver=driver,set_playback_default=select),patch.object(audio,'boot_time',return_value=1000) as boot:
		saved=audio.remember()
		current[:]=['cable','cable','cable']
		audio.restore(saved)
		assert current==['tv','tv','headset']
		current[:]=['cable','other','cable']
		audio.restore()
		assert current==['cable','other','cable']
		boot.return_value=3000
		audio.restore()
		assert current==['tv','other','headset'] and not audio.PENDING.exists()
		current[:]=['cable','tv','headset']
		saved=audio.remember()
		current[:]=['cable','cable','headset']
		del drivers['tv']
		audio.restore(saved)
		assert current==['cable','cable','headset'] and audio.cable_is_default()
		saved['saved']-=72*3600
		drivers['tv']='hdmi'
		audio.restore(saved)
		assert not audio.PENDING.exists() and current[1]=='cable'
	print('Installer, reboot, manual selection, missing TV and stale recovery passed')

if __name__=='__main__':check()
