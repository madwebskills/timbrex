"""First use of the portable Windows mixer."""
from pathlib import Path
import hashlib,io,os,subprocess,sys,tempfile,webbrowser,winreg,zipfile
import tkinter as tk
from tkinter import messagebox,ttk
from PIL import Image,ImageTk
from timbrex_art import ROOT,header,gradient,key,mic,text
from receiver_mode import current,ReceiverAbsent
from windows_setup import elevate_setup

PACKAGE='bc44e8974191a5a2427d6c979e2dab08dbb09925f3f435dfa2f0ba3e45b6eb90'
BG='#e6e7eb'
TEAL=(65,242,216)
PINK=(255,88,159)

def cable_present():
	for service in ('VBAudioVACMME','VBAudioVACWDM'):
		try:
			with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Services\\'+service):
				return True
		except FileNotFoundError:pass
	return False

def unpack(folder):
	archive=ROOT/('vendor' if getattr(sys,'frozen',False) else 'captures')/'cable46.zip'
	data=archive.read_bytes()
	if hashlib.sha256(data).hexdigest()!=PACKAGE:raise RuntimeError('VB-CABLE package check failed.')
	with zipfile.ZipFile(io.BytesIO(data)) as z:z.extractall(folder)
	return Path(folder)/'VBCABLE_Setup_x64.exe'

def install_cable():
	# The elevated process accepts neither a path nor installer arguments.
	if cable_present():return False
	with tempfile.TemporaryDirectory(prefix='TimbreX-',ignore_cleanup_errors=True) as folder:
		exe=unpack(folder)
		subprocess.run([str(exe)],cwd=folder,check=False)
	return cable_present()

def offer_cable(parent):
	from playback_restore import remember,restore,forget,cable_is_default
	if cable_present():
		messagebox.showinfo('Virtual microphone','VB-CABLE is installed. Restart Windows if you just installed it. Otherwise enable CABLE Input and its recording device in Windows Sound, then reopen TimbreX.',parent=parent)
		return False
	if not messagebox.askokcancel('Add a virtual microphone',
		'To send your voice to other apps, install VB-CABLE by VB-Audio.\n\n'
		'Approve Windows setup, then choose Install Driver. TimbreX will try to keep your current speakers selected. Restart Windows and reopen TimbreX to finish.\n\n'
		'VB-CABLE is donationware. Support its developers at www.vb-cable.com.',parent=parent):return False
	saved=remember()
	installed=False
	try:
		installed=elevate_setup('--install-cable')
	except (RuntimeError,OSError) as exc:
		messagebox.showerror('Virtual microphone',str(exc),parent=parent)
		return False
	finally:
		if installed or cable_present():restore(saved)
		else:forget()
	if not installed:return False
	if cable_is_default():speaker_help(parent)
	messagebox.showinfo('Virtual microphone','Restart Windows before using Apps. Reopen TimbreX afterwards to check your speakers.',parent=parent)
	return True

def speaker_help(parent):
	if messagebox.askyesno('Restore PC sound',
		'Windows is sending sound to the virtual cable. To hear your PC again, choose your TV, speakers or headphones under Output.\n\nOpen Windows Sound settings now?',parent=parent):
		os.startfile('ms-settings:sound')

def support(parent):
	b=tk.Button(parent,text='VB-CABLE is donationware. Support VB-Audio at www.vb-cable.com',
		font=('Segoe UI',-13,'underline'),fg='#005c59',bg=BG,bd=0,cursor='hand2',
		command=lambda:webbrowser.open('https://vb-audio.com/Cable/'))
	b.pack(anchor='w')
	return b

def setup(change,probe=current):
	"""Return True only when the user chooses to start the mixer."""
	win=tk.Tk()
	win.title('TimbreX  /  Get started')
	win.iconbitmap(str(ROOT/'assets/timbrex.ico'))
	win.resizable(False,False)
	win.configure(bg=BG)
	result=False
	images=[]
	top=tk.Label(win,bd=0)
	top.pack()
	body=tk.Frame(win,bg=BG,padx=18,pady=12)
	body.pack(fill='both')
	im=gradient(188,322,('#e6e7eb','#fafafa','#e6e7eb')).copy()
	mic(im,0,5,False,TEAL)
	images.append(ImageTk.PhotoImage(im))
	tk.Label(body,image=images[-1],bd=0).pack(side='left')
	right=tk.Frame(body,bg=BG)
	right.pack(side='left',padx=(12,0),fill='both',expand=True)
	def line(size,colour='#252930',bold=False):
		l=tk.Label(right,bg=BG,fg=colour,font=('Segoe UI',-size,'bold' if bold else 'normal'),
			wraplength=463,justify='left',anchor='w')
		l.pack(fill='x',pady=3)
		return l
	title=line(24,bold=True)
	lead=line(16)
	status=line(15,'#006561',True)
	tip=line(15)
	apps=tk.BooleanVar(value=False)
	offer=not cable_present()
	if offer:
		ttk.Checkbutton(right,text='Also send my voice to other apps',variable=apps).pack(anchor='w',pady=(9,0))
		line(14).configure(text='Optional VB-CABLE driver. Requires a Windows restart.')
		support(right)
	else:
		line(14).configure(text='VB-CABLE detected. Turn on Apps in the mixer to send your voice to recording or karaoke software.')
		support(right)
	bar=tk.Frame(win,bg=BG,padx=20,pady=12)
	bar.pack(fill='x')
	def button(parent,command):
		b=tk.Button(parent,bd=0,highlightthickness=1,highlightcolor='#006561',highlightbackground=BG,
			bg=BG,activebackground=BG,cursor='hand2',command=command)
		b.bind('<Return>',lambda e:b.invoke())
		return b
	def caption(b,name,width,lit=None):
		img=Image.new('RGB',(width,46),BG)
		key(img,2,2,width-6,39,name,lit,16,'b')
		b.image=ImageTk.PhotoImage(img)
		b.configure(image=b.image,text=name)
	mode=None
	busy=False
	def refresh():
		nonlocal mode
		try:mode=probe()
		except ReceiverAbsent:mode=None
		except (OSError,RuntimeError) as exc:
			mode='blocked'
			detail=str(exc)
		img=Image.new('RGB',(710,80),BG)
		header(img,(TEAL,PINK),mode in ('winusb','xusb22','unconfigured'),False)
		top.image=ImageTk.PhotoImage(img)
		top.configure(image=top.image)
		ready=mode=='winusb'
		found=mode in ('xusb22','unconfigured')
		title.configure(text='Ready to sing' if ready else 'Enable microphone mode' if found else 'Connect your receiver')
		lead.configure(text='Turn on your microphone. Choose Monitor in the mixer to hear yourself through speakers or headphones.' if ready else
			'TimbreX uses the WinUSB driver included with Windows. Approve the driver change to use this receiver for microphones.' if found else
			'Plug one compatible Xbox 360 wireless receiver into a USB port. TimbreX will check again automatically.')
		status.configure(text=detail if mode=='blocked' else {None:'Waiting for receiver…','xusb22':'Receiver found in controller mode','unconfigured':'New receiver found','winusb':'Microphone mode is active'}[mode])
		tip.configure(text='The mixer starts muted. Press Esc at any time to mute all outputs.' if ready else
			'Gamepads will stop working on this receiver. To switch back, open Settings and choose Controller mode.' if found else
			'You can use speakers or headphones without installing a virtual microphone.')
		caption(start,'Open mixer' if ready else 'Enable microphone mode' if found else 'Check again',242,TEAL)
	def proceed():
		nonlocal result,busy
		previous=mode
		refresh()
		if mode!=previous or mode in (None,'blocked'):return
		busy=True
		start.configure(state='disabled')
		cancel.configure(state='disabled')
		win.update_idletasks()
		try:
			if mode!='winusb' and not change('winusb'):return
			if apps.get():offer_cable(win)
			result=True
		except (OSError,RuntimeError) as exc:
			messagebox.showerror('Receiver setup',str(exc),parent=win)
		finally:
			busy=False
			if result:win.destroy()
			else:
				start.configure(state='normal')
				cancel.configure(state='normal')
				refresh()
	start=button(bar,proceed)
	start.pack(side='right')
	cancel=button(bar,win.destroy)
	caption(cancel,'Close',102)
	cancel.pack(side='left')
	win.protocol('WM_DELETE_WINDOW',lambda:None if busy else win.destroy())
	def poll():
		if not busy and mode in (None,'blocked'):refresh()
		win.after(1200,poll)
	refresh()
	win.after(1200,poll)
	win.mainloop()
	return result
