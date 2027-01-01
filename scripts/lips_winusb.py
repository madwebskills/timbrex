"""Private WinUSB mixer with optional in-box driver selection."""
import os,sys,subprocess,threading,time
os.environ.pop('SD_ENABLE_ASIO',None)
from pathlib import Path
from tkinter import messagebox

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from receiver_mode import current,switch
from windows_setup import elevate_setup

def change(target):
	if not elevate_setup('--bind-'+target):return False
	for _ in range(16):
		try:
			if current()==target:return True
		except (OSError,RuntimeError):pass
		time.sleep(.25)
	raise RuntimeError('Windows has not activated the selected driver. Check Device Manager before retrying.')

def reopen():
	env=os.environ.copy()
	env['PYINSTALLER_RESET_ENVIRONMENT']='1'
	cmd=[sys.executable] if getattr(sys,'frozen',False) else [sys.executable,__file__]
	subprocess.Popen(cmd,env=env,creationflags=subprocess.CREATE_NO_WINDOW)

def launch():
	args=sys.argv[1:]
	if args==['--install-cable']:
		from timbrex_setup import install_cable
		if not install_cable():sys.exit(2)
		return
	if args in (['--bind-winusb'],['--bind-xusb22']):
		if switch(args[0][7:]):
			messagebox.showinfo('Receiver mode','Windows requested a restart. Restart once before using the receiver.')
			sys.exit(2)
		return
	if args not in ([],['--setup']):raise ValueError('Unexpected launch options.')
	from playback_restore import PENDING,restore as restore_playback
	if PENDING.is_file():restore_playback()
	try:mode=current()
	except (OSError,RuntimeError):mode=None
	config=Path(os.environ['LOCALAPPDATA'])/'Lips Live'
	if args or mode!='winusb' or not (config/'setup-complete').exists():
		from timbrex_setup import setup
		if not setup(change):return
		config.mkdir(exist_ok=True,parents=True)
		(config/'setup-complete').touch()
		# Keep the setup Tk interpreter out of the mixer and its audio threads.
		reopen()
		return
	sys.argv.append('--winusb')
	import lips_live
	restore=threading.Event()
	reconnect=lips_live.main(restore)
	if restore.is_set():
		if change('xusb22'):messagebox.showinfo('Controller mode','Windows selected the Xbox receiver driver.')
	elif reconnect:reopen()

if __name__=='__main__':
	try:launch()
	except Exception as exc:
		messagebox.showerror('TimbreX',str(exc))
		sys.exit(2)
