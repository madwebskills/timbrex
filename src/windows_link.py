"""Receive microphone packets through USBPcap or the opt-in v6 filter."""
import sys
from collections import deque
import os,re,shutil,subprocess,threading,time
from pathlib import Path
import sounddevice as sd
from rx_packets import Reader

def locate():
	if '--rx6' in sys.argv:
		names={m.group().upper() for d in sd.query_devices() if d['max_input_channels']
			if (m:=re.search(r'\bXBOX_360_DEVICE_\d+:\d+\b',d['name'],re.I))}
		return None,'Rx6',0,sorted(names)
	exe=Path(os.environ['ProgramFiles'])/'USBPcap'/'USBPcapCMD.exe'
	if not exe.is_file():exe=shutil.which('USBPcapCMD.exe')
	if not exe:raise RuntimeError('Windows capture requires USBPcap.')
	def query(*args):
		return subprocess.check_output([exe,*args],timeout=8,creationflags=subprocess.CREATE_NO_WINDOW).decode(errors='replace')
	found=[]
	for bus in re.findall(r'interface {value=([^}]+)}',query('--extcap-interfaces')):
		cfg=query('--extcap-interface',bus,'--extcap-config')
		for addr in re.findall(r'\{value=(\d+)\}\{display=\[\d+\] Xbox 360 Wireless Receiver for Windows\}',cfg):
			names=re.findall(r'\{display=(XBOX_360_DEVICE_\d+:\d+)\}\{enabled=false\}\{parent='+addr+r'\}',cfg)
			found.append((exe,bus,addr,names))
	if len(found)!=1:raise RuntimeError('Connect one Xbox 360 receiver and reopen Lips Live.')
	return found[0]

def activate_inputs(streams,names):
	# RDP can hide WASAPI endpoints while the local KS pins remain available.
	devices=sd.query_devices()
	opened=set()
	error=None
	for api in ('Windows WASAPI','Windows WDM-KS'):
		for d in devices:
			if not d['max_input_channels'] or sd.query_hostapis(d['hostapi'])['name']!=api:continue
			match=re.search(r'\bXBOX_360_DEVICE_\d+:\d+\b',d['name'],re.I)
			if not match:continue
			name=match.group().upper()
			if name not in names or name in opened:continue
			try:
				options=sd.WasapiSettings(exclusive=True) if api=='Windows WASAPI' else None
				streams.enter_context(sd.RawInputStream(device=d['index'],channels=1,dtype='int16',
					samplerate=16000,extra_settings=options,callback=lambda *a:None))
				opened.add(name)
			except sd.PortAudioError as exc:error=exc
	if not opened:
		if error:raise error
		raise RuntimeError('Power on a paired mic and reopen Lips Live.')

def receiver_key(info):
	_,bus,addr,names=info
	return bus,addr,tuple(sorted(names))

class Recovery:
	"""Poll only while both channels are silent. Wait for stable enumeration."""
	def __init__(self,link,now):
		self.link=link
		self.last=now
		self.next_check=now
		self.seen=False
		self.candidate=None
		self.note=''
	def poll(self,now,active):
		if '--winusb' in sys.argv:return False
		if active:
			self.last=now
			self.seen=True
			self.candidate=None
			self.note=''
			return False
		if now-self.last<6 or now<self.next_check:return False
		self.next_check=now+3
		try:key=receiver_key(locate())
		except (OSError,RuntimeError,subprocess.SubprocessError):
			self.note='Check the USB receiver connection'
			self.candidate=None
			return False
		if not key[2]:
			self.note='Waiting for a paired microphone'
			self.candidate=None
			return False
		if key==self.link.identity and not self.seen:
			self.note='No audio. Check power or replug receiver.'
			return False
		self.note='Checking receiver connection'
		if self.candidate==key:return True
		self.candidate=key
		return False

class PacketRate:
	"""Measure receiver completions before frame assembly, using driver time."""
	def __init__(self):
		self.times=deque(maxlen=1024)
	def add(self,stamp):
		q=self.times
		if q and (stamp<q[-1] or stamp-q[-1]>500000):q.clear()
		q.append(stamp)
		while len(q)>2 and stamp-q[1]>=5000000:q.popleft()
		span=stamp-q[0]
		return (len(q)-1)*1e6/span if span>=1000000 else None

class WindowsLink:
	lights=False
	def __init__(self,packet):
		self.lights='--winusb' in sys.argv or ('--rx6' in sys.argv and '--rgb' in sys.argv)
		self.light_note=['Waiting','Waiting']
		self.packet=packet
		self.stop=threading.Event()
		self.thread=threading.Thread(target=self.run,daemon=True)
		self.status='Checking Windows receiver'
		self.error=''
		self.wanted=[None,None]
		self.sent=[None,None]
		self.link_frames=[None,None]
		self.link_losses=[None,None]
		self.proc=None
		self.identity=None
		self.capture_us=[None,None]
		self.packet_rate=[None,None]
	def run(self):
		from contextlib import ExitStack
		import ctypes
		ole=ctypes.windll.ole32
		result=ole.CoInitializeEx(None,0)
		try:
			if '--winusb' in sys.argv:
				from winusb_rx import WinReceiver
				self.follow_winusb(WinReceiver)
				return
			exe,bus,addr,names=locate()
			self.identity=receiver_key((exe,bus,addr,names))
			with ExitStack() as streams:
				if exe is None:
					from rx_native import Receiver
					reader=streams.enter_context(Receiver(self.lights,8 if '--rx8' in sys.argv else 6))
					activate_inputs(streams,names)
					self.read_native(reader)
					return
				activate_inputs(streams,names)
				self.status='Windows USB  /  Waiting for audio'
				self.proc=subprocess.Popen([exe,'-d',bus,'--devices',addr,'-o','-'],stdin=subprocess.PIPE,
					stdout=subprocess.PIPE,bufsize=0,creationflags=subprocess.CREATE_NO_WINDOW)
				try:
					reader=threading.Thread(target=self.read,args=(int(addr),),daemon=True)
					reader.start()
					start=time.monotonic()
					while reader.is_alive() and not self.stop.wait(.15):
						if time.monotonic()-start>10 and self.status.endswith('Waiting for audio'):
							self.status='No audio. Check mic power and receiver.'
				finally:
					if self.proc.poll() is None:self.proc.terminate()
					self.proc.wait()
					reader.join(2)
					self.proc.stdout.close()
					self.proc.stdin.close()
		except Exception as e:self.error=self.status=str(e)
		finally:
			if result in (0,1):ole.CoUninitialize()
	def follow_winusb(self,factory):
		# A quiet slot is normal. Only reopen the USB handles on transport
		# failure. Keep audio devices and the mixer window alive throughout.
		while not self.stop.is_set():
			self.sent[:]=[None,None]
			self.packet_rate[:]=[None,None]
			self.light_note[:]=['Waiting','Waiting']
			try:
				with factory() as reader:
					self.read_native(reader)
			except (ConnectionError,subprocess.SubprocessError) as exc:
				if self.stop.is_set():return
				self.status='WinUSB  /  Reconnecting receiver'
				self.error=str(exc)
				self.stop.wait(1)

	def read_native(self,reader):
		self.receiver_events=getattr(reader,'events',None)
		self.error=None
		self.status=('WinUSB' if '--winusb' in sys.argv else 'Rx6')+'  /  Waiting for audio'
		last=[None,None]
		rates=[PacketRate(),PacketRate()]
		issued=[None,None]
		check=0
		rgb=self.lights
		while not self.stop.is_set():
			got=False
			for i,stamp,row in reader.batch():
				got=True
				self.capture_us[i]=stamp
				self.packet_rate[i]=rates[i].add(stamp)
				fresh=last[i] is None or stamp-last[i]>500000
				if fresh:
					self.sent[i]=issued[i]=None
				self.packet(i,stamp&0xffffffff,row,fresh)
				last[i]=stamp
				mode='Rx7  /  Audio + RGB' if rgb and check else 'Rx6  /  Audio only'
				if '--rx8' in sys.argv:mode='Rx8  /  '+('Audio + RGB' if rgb and check else 'Audio only')
				if '--winusb' in sys.argv:mode='WinUSB  /  '+('Audio + RGB' if rgb and check else 'Audio only')
				self.status=f'{mode}  /  {reader.skips} skipped'
			if got and rgb and time.monotonic()>=check:
				check=time.monotonic()+.10
				try:
					for i,state in enumerate(reader.colours()):
						if state==2:self.sent[i]=issued[i]
						self.light_note[i]=('Waiting','Queued','Sent','USB write failed')[state]
						target=self.wanted[i]
						if last[i] is None or stamp-last[i]>100000 or target is None:continue
						if target!=issued[i] or state==0:
							reader.set_colour(i,target)
							issued[i]=target
							self.sent[i]=None
							self.light_note[i]='Queued'
							if '--winusb' in sys.argv:
								state=reader.colours()[i]
								if state==2:self.sent[i]=target
								self.light_note[i]=('Waiting','Queued','Sent','USB write failed')[state]
				except (OSError,ValueError,IndexError):
					rgb=False
					self.light_note[:]=['RGB unavailable']*2
			if not got:
				if '--winusb' in sys.argv and any(last):
					if time.perf_counter_ns()//1000-max(t or 0 for t in last)>500000:
						self.status='WinUSB  /  Waiting for microphones'
				self.stop.wait(.002)
	def read(self,addr):
		last=[0.,0.]
		readers=[Reader(addr,ep) for ep in (0x88,0x86,0x84,0x82)]
		assigned=[None,None]
		try:
			while not self.stop.is_set():
				chunk=self.proc.stdout.read(8192)
				if not chunk:
					if self.stop.is_set():return
					raise RuntimeError('USBPcap stopped. Check receiver access.')
				for r in readers:
					for t,row in r.feed(chunk):
						now=time.monotonic()
						if r not in assigned:
							# Keep the original channel order on known slots.
							preferred=int(r.endpoint==0x86)
							slot=next((j for j in (preferred,1-preferred)
								if assigned[j] is None),None)
							if slot is None:continue
							assigned[slot]=r
						i=assigned.index(r)
						self.status='Windows USB  /  Audio only'
						self.capture_us[i]=r.origin+round(t*1e6)
						self.packet(i,round(t*1e6)&0xffffffff,row,now-last[i]>.5)
						last[i]=now
		except Exception as e:self.error=self.status=str(e)
