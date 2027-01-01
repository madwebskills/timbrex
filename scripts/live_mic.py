"""RX-A monitor with adjustable room effect, no recording."""
from pathlib import Path
import sys,re,subprocess,threading,time
from collections import deque
import numpy as np
import sounddevice as sd
import tkinter as tk
from tkinter import ttk
import cued
root=Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from rx_packets import Reader
from mic_motion import Motion,tilt
from lips_decode import Decoder

if __name__=='__main__':
	names={d['name'] for d in sd.query_devices() if d['max_input_channels'] and re.fullmatch(r'Headset Microphone \(XBOX_360_DEVICE_\d+:\d+\)',d['name'])}
	if len(names)!=1:
		raise RuntimeError('Expected one active Xbox microphone')
	cued.name=names.pop()

class Room:
	def __init__(self):
		self.lines=[np.zeros(n+256) for n in (947,1129,1361,1511,1747,1931)]
		self.prev=0.
		self.pos=np.arange(1,385)*2/3
		self.grid=np.arange(257)
		self.delay=np.zeros((25,256)) # 25 x 8 ms
		self.cursor=0
		self.mix=None
		self.ramp=np.linspace(0,1,256)
	def render(self,x,gain,wet,echo=0.):
		a=x.astype(float)/32768
		tail=np.zeros(256)
		for line in self.lines:
			tap=line[:256].copy()
			tail+=tap
			line[:-256]=line[256:]
			line[-256:]=a+.74*tap
		if self.mix is None:self.mix=(wet,echo)
		room,repeat=self.mix
		self.mix=(wet,echo)
		if room!=wet:wet=room+(wet-room)*self.ramp
		if repeat!=echo:echo=repeat+(echo-repeat)*self.ramp
		signal=a+tail*(wet/4)
		if repeat or self.mix[1]:
			tap=self.delay[self.cursor]
			signal+=tap*echo
			tap[:]=a+.38*tap
			self.cursor=(self.cursor+1)%len(self.delay)
			if not self.mix[1]:self.delay.fill(0)
		y=np.tanh(signal*gain)
		out=np.interp(self.pos,self.grid,np.r_[self.prev,y])
		self.prev=y[-1]
		return out.astype('f')

def periodic_fill(history,after):
	"""Repeat a stable cycle across one lost 8 ms block, using 48 kHz audio."""
	if len(history)<3:return None
	x=np.concatenate(history)
	n=len(after)
	template=x[-n:]
	energy=float(template@template)
	if energy<1e-6:return None
	# Compare the last block against earlier windows, from 1 to 13 ms back.
	power=np.cumsum(np.r_[0.,x*x],dtype=float)
	window=(power[n:]-power[:-n])[::-1]
	score=2*np.correlate(x,template,'valid')[::-1]/(window+energy)
	lag=48+int(np.argmax(score[48:625]))
	if score[lag]<.90:return None
	cycle=x[-lag:]
	prediction=np.resize(cycle,2*n)
	# Reject onsets, stops and pitch changes rather than extending a vowel.
	match=2*(prediction[n:]@after)/(float(prediction[n:]@prediction[n:])+float(after@after)+1e-12)
	if match<.75:return None
	fill=prediction[:n].copy()
	if lag<=n:
		back=after[np.arange(-n,0)%lag]
		w=np.linspace(0,1,n,dtype='f')
		fill+=(back-fill)*w
	else:
		fill[-48:]+=(after[0]-prediction[n])*np.linspace(0,1,48,dtype='f')
		np.clip(fill,-1,1,out=fill)
	return fill

def bridge(before,after,missing,history=()):
	"""Cover short packet losses with a tapered continuation from each side."""
	if missing>3:
		return ()
	n=len(before)
	w=np.linspace(0,1,n,dtype=np.float32)
	# Reflect the ends so both joins are continuous. Fade long losses to silence.
	if missing==1:
		fill=periodic_fill(history,after)
		if fill is not None:return (fill,)
		return (before[::-1]*(1-w)+after[::-1]*w,)
	return (before[::-1]*(1-w),)+(np.zeros_like(before),)*(missing-2)+(after[::-1]*w,)

class Input:
	def __init__(self):
		self.stop=threading.Event()
		self.audio=deque(maxlen=6)
		self.generation=0
		self.outputs=(self,)
		self.frames=self.drops=0
		self.level=self.last=0.
		self.gain=4
		self.wet=0 if "--clap" in sys.argv else .25
		self.echo=0.
		self.repair=True
		self.missing=0
		self.muted=True
		self.error=''
		self.proc=None
		self.offset=None
		self.tilt=None
	def set_muted(self,value):
		self.muted=True
		self.generation+=1
		self.audio.clear()
		self.muted=value
	def run(self):
		import ctypes
		com=ctypes.windll.ole32
		result=com.CoInitializeEx(None,0)
		try:
			self.capture()
		except Exception as e:
			self.error=str(e)
		finally:
			if self.proc and self.proc.poll() is None:
				self.proc.terminate()
				self.proc.wait()
			if result in (0,1):
				com.CoUninitialize()
	def capture(self):
		exe=r'C:\Program Files\USBPcap\USBPcapCMD.exe'
		bus=r'\\.\USBPcap2'
		cfg=subprocess.check_output([exe,'--extcap-interface',bus,'--extcap-config'],creationflags=subprocess.CREATE_NO_WINDOW).decode(errors='replace')
		addr,=re.findall(r'\{value=(\d+)\}\{display=\[\d+\] Xbox 360 Wireless Receiver for Windows\}',cfg)
		if '{display='+cued.name.split('(')[1][:-1]+'}{enabled=false}{parent='+addr+'}' not in cfg:
			raise RuntimeError('Switch on MIC-A and reopen the monitor.')
		self.proc=subprocess.Popen([exe,'-d',bus,'--devices',addr,'-o','-'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0,creationflags=subprocess.CREATE_NO_WINDOW)
		time.sleep(.35)
		factory=getattr(self,'channel_factory',Channel)
		channels=[factory(state,int(addr),ep) for ep,state in getattr(self,'routes',{0x88:self}).items()]
		while not self.stop.is_set():
			chunk=self.proc.stdout.read(8192)
			if self.stop.is_set():break
			if not chunk:
				raise RuntimeError('USBPcap stopped. Check receiver and administrator access.')
			for channel in channels:
				channel.feed(chunk)

class Channel:
	def __init__(self,state,address,endpoint):
		self.state=state
		self.reader=Reader(address,endpoint)
		self.motion=Motion()
		self.dec=Decoder(root/'data/lips-minimal.npz')
		self.room=Room()
		self.advanced={}
		self.early_repairs=0
		self.prev=self.last_t=None
		self.previous={}
		self.history=deque(maxlen=3)
	def feed(self,chunk):
		for t,row in self.reader.feed(chunk):
			self.packet(t,row)
	def packet(self,t,row):
		m=self.state
		sample=self.motion.feed(t,row)
		m.tilt=tilt(sample) if sample is not None else None
		# The motion marker also identifies the second half of an audio frame.
		if not (row[0]^row[32])&128:
			self.prev=None
			return
		m.offset=32 if row[0]&128 else 0
		if m.offset:
			old,self.prev=self.prev,(t,row)
			if old is None:return
			if t-old[0]>.011:
				# A lost transfer breaks both adjacent frames. The first repair
				# depends only on the previous block, so enqueue it immediately.
				if self.last_t is not None and m.repair and 2<=round((t-self.last_t)/.008)<=3:
					if not self.advanced:self.early_repairs+=1
					for dest in m.outputs:
						gen,previous=self.previous.get(dest,(None,None))
						if dest.muted or gen!=dest.generation or dest in self.advanced:continue
						fade=previous[::-1]*(1-np.linspace(0,1,len(previous),dtype=np.float32))
						dest.drops+=len(dest.audio)==dest.audio.maxlen
						dest.audio.append((fade,True))
						self.advanced[dest]=gen
				return
			row=old[1][32:]+row[:32]
		else:self.prev=None
		missing=0 if self.last_t is None else max(0,round((t-self.last_t)/.008)-1)
		m.missing+=missing
		self.last_t=t
		x=self.dec.decode(row[2:32]+row[34:])
		y=self.room.render(x,m.gain,m.wet,m.echo)
		m.frames+=1
		m.level=max(m.level*.88,float(np.max(abs(y))))
		m.last=time.monotonic()
		fills=None
		for dest in m.outputs:
			advanced=self.advanced.pop(dest,None)==dest.generation
			if dest.muted:
				self.previous.pop(dest,None)
				continue
			generation,previous=self.previous.get(dest,(None,None))
			if m.repair and missing and generation==dest.generation:
				if fills is None:fills=bridge(previous,y,missing,self.history)
				for fill in fills[int(advanced):]:
					dest.drops+=len(dest.audio)==dest.audio.maxlen
					dest.audio.append((fill,True))
			dest.drops+=len(dest.audio)==dest.audio.maxlen
			dest.audio.append((y,False))
			self.previous[dest]=(dest.generation,y)
		if missing:self.history.clear()
		self.history.append(y)

if __name__=='__main__' and '--probe' in sys.argv:
	m=Input()
	m.muted=False
	stream=sd.RawInputStream(**cued.settings(),callback=lambda *args:None)
	stream.start()
	th=threading.Thread(target=m.run,daemon=True)
	th.start()
	for i in range(50):
		time.sleep(.1)
		m.audio.clear()
		if m.error:
			break
		if i%5==4:
			print(m.frames,m.offset,round(m.level,4),getattr(m,"stats",{}))
	m.stop.set()
	if m.proc and m.proc.poll() is None:
		m.proc.terminate()
	th.join(1)
	stream.close()
	if m.error or not m.frames:
		raise RuntimeError(m.error or 'No frames')

class Playback:
	def __init__(self,m,prime=3,reserve=None,restart_floor=None):
		self.m=m
		self.prime=prime
		self.generation=m.generation
		self.pending=np.empty(0)
		self.primed=False
		self.gaps=0
		self.restarts=0
		self.shortfall=0
		self.trimmed=0
		self.covered=0
		# Experimental minimum in samples. The mixer retains all repairs by default.
		self.reserve=reserve
		self.restart_floor=restart_floor
		self.restart_credit=0
		self.overlap=0
		self.start_blocks=0
		self.recovering=False
		self.tail=np.empty(0)
		self.fade_in=np.linspace(0,1,96,dtype='f')
	def callback(self,out,n,t,status):
		out.fill(0)
		if self.m.muted or self.generation!=self.m.generation:
			self.generation=self.m.generation
			self.pending=np.empty(0)
			self.primed=False
			self.recovering=False
			self.covered=0
			self.restart_credit=0
			self.start_blocks=0
			self.tail=np.empty(0)
			if self.m.muted:return
		if not self.primed and len(self.m.audio)<self.prime:
			return
		if not self.primed:self.start_blocks=len(self.m.audio)
		fade=self.recovering or not self.primed
		self.primed=True
		budget=0
		reclaim=self.restart_credit and len(self.m.audio)>self.restart_floor
		self.restart_credit=0
		if self.covered and self.reserve is not None:
			budget=max(0,len(self.pending)+384*len(self.m.audio)-n-self.reserve)
		while len(self.pending)<n:
			try:block,repair=self.m.audio.popleft()
			except IndexError:break
			# Only reclaim a whole synthetic block immediately after a restart.
			if reclaim:
				reclaim=False
				if repair:
					self.trimmed+=len(block)
					continue
			# The last callback may already have covered the start of this loss.
			# Never trim a real mic block or carry credit into an unrelated gap.
			if not repair:self.covered=0
			if self.covered:
				overlap=min(self.covered,len(block))
				self.overlap+=overlap
				self.covered-=overlap
				skip=min(budget,overlap)
				budget-=skip
				self.trimmed+=skip
				block=block[skip:]
			self.pending=np.concatenate((self.pending,block))
		k=min(n,len(self.pending))
		out[:k,:2]=self.pending[:k,None]
		self.pending=self.pending[k:]
		if fade and k:
			size=min(k,len(self.fade_in))
			out[:size,:2]*=self.fade_in[:size,None]
		if k<n:
			# Give late packets one callback to catch up before rebuffering.
			# Reflect at the boundary and taper to silence over at most 5 ms.
			source=out[:k,0] if k else self.tail
			size=min(240,n-k,len(source))
			if size:
				out[k:k+size,:2]=(source[::-1][:size]*np.linspace(1,0,size))[:,None]
			if self.recovering:
				if self.restart_floor is not None and self.covered+n-k==384 and n==192:
					self.restart_credit=384
				self.primed=False
				self.restarts+=1
			self.shortfall+=n-k
			self.covered=self.covered+n-k if self.primed else 0
			self.gaps+=1
		self.recovering=k<n
		self.tail=out[-240:,0].copy() if k==n else np.empty(0)

def panel():
	m=Input()
	player=Playback(m)
	from windows_audio import Routes,open_output
	device,name=Routes().monitor()
	if device is None:raise RuntimeError(name)
	win=tk.Tk()
	win.title('Lips Revival  /  Live monitor')
	win.configure(bg='#142238',padx=26,pady=20)
	def label(text,size=11):
		w=tk.Label(win,text=text,bg='#142238',fg='#eef6ff',font=('Segoe UI',size),anchor='w',wraplength=420,justify='left')
		w.pack(fill='x',pady=4)
		return w
	label('MIC-A    /    Live monitor',20)
	label(name)
	state=label('Connecting…')
	meter=ttk.Progressbar(win,length=420,maximum=1)
	meter.pack(fill='x',pady=8)
	for name,key,limit,mul in [('Gain ×','gain',16,1),('Reverb %','wet',100,100)]:
		w=tk.Scale(win,label=name,from_=0,to=limit,resolution=1,orient='horizontal',bg='#142238',fg='white',highlightthickness=0,troughcolor='#243959',activebackground='#59d5bb',command=lambda v,k=key,a=mul:setattr(m,k,float(v)/a))
		w.set(mul*getattr(m,key))
		w.pack(fill='x',pady=6)
	def toggle():
		m.muted=not m.muted
		m.audio.clear()
		button.configure(text='Enable monitoring' if m.muted else 'Mute monitoring')
	repair=tk.BooleanVar(value=True)
	ttk.Checkbutton(win,text="Smooth missing packets",variable=repair,command=lambda:setattr(m,"repair",repair.get())).pack(fill="x")
	button=tk.Button(win,text='Enable monitoring',command=toggle,bg='#59d5bb',fg='#102235',font=('Segoe UI',12,'bold'),pady=7)
	button.pack(fill='x',pady=10)
	label('Start with headphones or low speaker volume. Space toggles mute.',10)
	win.bind('<space>',lambda e:(toggle(),'break')[1])
	th=threading.Thread(target=m.run,daemon=True)
	def update():
		if (root/'captures/stop-monitor.flag').exists():
			win.destroy()
			return
		if '--status' in sys.argv:
			(root/'captures/live-status.txt').write_text(str((m.frames,m.offset,m.level,m.error,player.gaps,m.drops,m.muted,m.missing,m.repair,m.wet)))
		active=time.monotonic()-m.last<.5
		state.configure(text=m.error or (f'{m.frames:,} packets    •    {player.gaps} gaps    •    {m.drops} dropped' if active else 'Waiting for microphone packets…'))
		meter.configure(value=m.level if active else 0)
		win.after(70,update)
	with sd.RawInputStream(**cued.settings(),callback=lambda *args:None), open_output(device,player.callback):
		th.start()
		update()
		try:
			win.mainloop()
		finally:
			m.stop.set()
			if m.proc and m.proc.poll() is None:
				m.proc.terminate()
			th.join(2)

if __name__=='__main__' and '--probe' not in sys.argv:
	panel()
