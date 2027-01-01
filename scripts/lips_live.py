"""Windows mixer and lighting controls for two RX-A microphone slots."""
import json,time,os,sys,threading,subprocess,colorsys
from contextlib import ExitStack
import tkinter as tk
from tkinter import messagebox,ttk
import numpy as np
import sounddevice as sd
from live_mic import Input,Channel,Playback,root
from mic_lights import colour_field
from windows_link import WindowsLink as Link,Recovery
from windows_audio import Routes,open_output,exclusive_output,MIC_NAME,ORIGINAL_NAME

bg='#e6e7eb'
fg='#17191e'
sub='#424955'
dim='#b3b6be'
accents=['#006561','#9b1448']
presets={'Dry':(0,0),'Club':(15,8),'Stage':(30,18),'Arena':(55,38)}
light_modes=('Solid','Rainbow','VU','Disco','Tilt')

def light_frame(mode,base,level,now,slot,angle=0):
	if mode=='Solid':return base
	if mode=='Tilt':
		heat=min(1.,max(0.,(angle-45)/90))
		# One short glint at irregular intervals, staggered between mics.
		frame=int(now*8)+slot*17
		glint=frame%7==(frame//7*3+slot)%5
		hue=(222-222*heat+(-47+75*heat if glint else 0))/360
		value=1 if glint else .84+.06*np.sin(now*9+slot)
		return bytes(round(x*255) for x in colorsys.hsv_to_rgb(hue,1,value))
	power=min(1.,max(0.,(level-.005)*2.5))**.5
	if mode=='VU':
		hue=(1-power)*.34
		value=.04+.96*power
	else:
		hue=(now/(8 if mode=='Rainbow' else 3)+slot*.5)%1
		value=1 if mode=='Rainbow' else .14+.86*power
	return bytes(round(x*255) for x in colorsys.hsv_to_rgb(hue,1,value))
from pathlib import Path
frozen=getattr(sys,'frozen',False)
state=Path(os.environ['LOCALAPPDATA'])/'Lips Live' if frozen else root/'captures'
state.mkdir(parents=True,exist_ok=True)
settings=state/'live-settings.json'
status=state/'live-status.json'

def save_settings(config):
	temp=settings.with_suffix('.tmp')
	with temp.open('w') as f:
		f.write(config)
		f.flush()
		os.fsync(f.fileno())
	os.replace(temp,settings)

def mixer(players,split=None):
	def mix(out,n,t,flags):
		if split and split[0] and out.shape[1]>=2:
			# Playback fills its view, including silence for muted or absent slots.
			players[0].callback(out[:,:1],n,t,flags)
			players[1].callback(out[:,1:2],n,t,flags)
			if out.shape[1]>2:out[:,2:].fill(0)
		else:
			players[0].callback(out,n,t,flags)
			tmp=np.empty_like(out)
			players[1].callback(tmp,n,t,flags)
			out+=tmp
		np.clip(out,-1,1,out=out)
	return mix

def stereo16(mix,level):
	def render(out,n,t,flags):
		scratch=np.empty((n,2),dtype='f')
		mix(scratch,n,t,flags)
		np.multiply(scratch,32767*level[0],out=out,casting='unsafe')
	return render

def cable_device():
	return Routes().cable

def main(controller_mode=None):
	win=tk.Tk()
	win.title('TimbreX')
	win.configure(bg=bg)
	win.resizable(False,False)
	win.option_add('*Font','{Segoe UI} 10')
	states=[Input(),Input()]
	players=[Playback(m) for m in states]
	sends=[Input(),Input()]
	app_players=[Playback(m) for m in sends]
	for m,dest in zip(states,sends):m.outputs=(m,dest)
	routes=Routes()
	cable=routes.cable
	cable_stream=None
	monitor_stream=None
	monitor_index=None
	monitor_stack=ExitStack()
	exclusive=False
	requested=tk.BooleanVar(value=False)
	level=[.05]
	channels=[None,None]
	last=[0,0]
	elapsed=[0,0]
	def packet(i,stamp,row,fresh):
		m=states[i]
		if fresh:
			m.offset=None
			for dest in m.outputs:dest.set_muted(True)
			channels[i]=Channel(m,0,0)
		else:
			elapsed[i]+=(stamp-last[i])&0xffffffff
		last[i]=stamp
		channels[i].packet(elapsed[i]/1e6,row)
	link=Link(packet)
	recovery=Recovery(link,time.monotonic())
	refresh_requested=threading.Event()
	def watch():
		while not link.stop.wait(.5):
			now=time.monotonic()
			if recovery.poll(now,any(now-m.last<.5 for m in states)):
				if not any(time.monotonic()-m.last<.5 for m in states):
					refresh_requested.set()
					return
	try:
		values=json.loads(settings.read_text())
		if len(values)!=2:raise ValueError()
	except (ValueError,OSError):values=[['#007aff',85,4,25],['#ff305c',85,4,25]]
	for v in values:
		if len(v)==4:v.append(0)
		if len(v)==5:v.append('Solid')
		if v[5] not in light_modes:v[5]='Solid'
	from timbrex_ui import Console
	from timbrex_settings import Settings,QuietTimer,TIMES
	idle_file=state/'auto-mute.txt'
	try:minutes=int(idle_file.read_text())
	except (ValueError,OSError):minutes=0
	if minutes not in TIMES:minutes=0
	timers=[QuietTimer(),QuietTimer()]
	def restore():
		if messagebox.askokcancel('Restore Xbox controller support',
			'Close TimbreX and restore the Xbox receiver driver? Microphone audio and lighting will stop.',parent=dialog):
			controller_mode.set()
			close()
	def change_mode():
		for m in states:m.set_muted(True)
		if exclusive:switch_monitor(False)
		mode_note.configure(text='Exclusive can reduce delay. While monitoring, only TimbreX can play here. Start low.' if requested.get() else 'Shared lets music and other apps play through the same output.',fg=sub)
		volume.configure(state='normal' if requested.get() else 'disabled')
	def adjust(value):
		level[0]=int(value)/100
		volume_text.configure(text=f'Monitor volume  {value}%')
	def change_route():
		requested.set(False)
		change_mode()
		switch_monitor(False)
	panel=Settings(win,routes,requested,change_mode,adjust,refresh_requested.set,
		restore if controller_mode else None,change_route,minutes)
	dialog,conn,stats=panel.dialog,panel.conn,panel.stats
	volume,volume_text,mode_note=panel.volume,panel.volume_text,panel.note
	output_label,footer=panel.output,panel.footer
	fix_audio=ttk.Button(output_label.master,text='Choose Windows speakers',command=lambda:os.startfile('ms-settings:sound'))
	layout_file=state/'apps-layout.txt'
	try:split=[layout_file.read_text().strip()=='split']
	except OSError:split=[False]
	def layout_changed(save=True):
		# Tk variables must stay on the UI thread.
		split[0]=bool(panel.split.get())
		panel.guide.configure(text='Mic 1 goes left and Mic 2 goes right. Choose stereo in your recording app.' if split[0] else
			'Turn on Apps for each singer. Both voices play on both sides.')
		if save:
			try:layout_file.write_text('split' if split[0] else 'mix')
			except OSError:panel.guide.configure(text='This choice applies until you close TimbreX.')
	panel.split.set(int(split[0]))
	layout_changed(False)
	panel.split.trace_add('write',lambda *args:layout_changed())
	name_choice=state/'apps-name-choice.txt'
	def update_label():
		if not routes.recording:return
		footer.configure(text=f'In your app, choose this microphone\n{routes.recording}')
		if routes.label in (MIC_NAME,ORIGINAL_NAME):
			panel.rename.delete(0,'end')
			target=ORIGINAL_NAME if routes.label==MIC_NAME else MIC_NAME
			panel.rename.add_command(label=f'Change Windows microphone name to “{target}”…',command=rename_input)
			panel.options.pack(side='right',before=footer)
	def unavailable(reason):
		panel.options.pack_forget()
		panel.guide.pack_forget()
		panel.layout.pack_forget()
		footer.configure(text=reason,fg='#a0340b')
	def rename_input(first=False):
		target=ORIGINAL_NAME if routes.label==MIC_NAME else MIC_NAME
		accepted=messagebox.askyesno('Microphone name',
			f'Use “{target}” as the microphone name in your apps?\n\n'
			f'This replaces “{routes.label}” in Windows. Choose No to keep the current name. Audio works either way.',
			parent=win if first else dialog)
		if accepted:
			try:routes.rename()
			except (OSError,AttributeError):
				messagebox.showwarning('Apps recording name',
					'Windows could not confirm the rename. Check the recording name in Windows Sound settings. Apps audio is still available.',
					parent=win if first else dialog)
			else:update_label()
		try:name_choice.write_text('asked')
		except OSError:pass
	update_label()
	def save_timeout(event):
		for timer in timers:timer.start=None
		try:idle_file.write_text(str(panel.minutes))
		except OSError:mode_note.configure(text='Could not save auto mute. Setting applies this session.')
	panel.timeout.bind('<<ComboboxSelected>>',save_timeout)
	def switch_monitor(want):
		nonlocal monitor_index,monitor_stream,exclusive
		for m in states:m.set_muted(True)
		monitor_stack.close()
		monitor_stream=None
		exclusive=False
		monitor_index,name=panel.monitor(routes)
		if monitor_index is None:return
		if want:
			try:
				stream=exclusive_output(monitor_index,stereo16(mixer(players),level))
				monitor_stream=monitor_stack.enter_context(stream)
				exclusive=True
				mode_note.configure(text='Exclusive is active. Other apps cannot play here. Esc mutes all and returns to Shared.',fg=accents[0])
				return
			except (sd.PortAudioError,ValueError,OSError,RuntimeError,AttributeError):
				requested.set(False)
				volume.configure(state='disabled')
				mode_note.configure(text='Exclusive unavailable or busy. Monitor muted. Try shared mode.',fg='#a0340b')
		try:
			monitor_stream=monitor_stack.enter_context(open_output(monitor_index,mixer(players)))
		except (sd.PortAudioError,ValueError):pass
	def follow_default():
		from playback_restore import cable_is_default
		if cable_is_default():
			if not fix_audio.winfo_manager():
				fix_audio.pack(after=output_label,anchor='w')
				from timbrex_setup import speaker_help
				speaker_help(dialog if dialog.winfo_viewable() else win)
		else:fix_audio.pack_forget()
		index,name=panel.monitor(routes)
		if index!=monitor_index or (monitor_stream is not None and not monitor_stream.active):
			requested.set(False)
			volume.configure(state='disabled')
			mode_note.configure(text='Shared lets music and other apps play through the same output.')
			switch_monitor(False)
		if index is not None and monitor_stream is None:name='Cannot open '+name
		output_label.configure(text='Monitor → '+name[:82],fg=sub if monitor_stream else '#a0340b')
		win.after(1000,follow_default)
	def mute(event=None):
		for dest in states+sends:dest.set_muted(True)
		if requested.get():
			requested.set(False)
			change_mode()
	win.bind('<Escape>',mute)
	dialog.bind('<Escape>',lambda e:(mute(),dialog.withdraw()))
	def show_settings(i=None):
		dialog.deiconify()
		dialog.lift()
	def toggle(i,apps=False):
		m=states[i]
		if time.monotonic()-m.last>=.5:return
		dest=sends[i] if apps else m
		if not apps and dest.muted and requested.get() and not exclusive:
			switch_monitor(True)
			if not exclusive:
				show_settings()
				return
		stream=cable_stream if apps else monitor_stream
		if stream is None or not stream.active:
			show_settings()
			return
		if apps and dest.muted and routes.label==ORIGINAL_NAME and not name_choice.exists():
			generation=dest.generation
			rename_input(True)
			if time.monotonic()-m.last>=.5 or generation!=dest.generation or not stream.active:return
		dest.set_muted(not dest.muted)
	console=Console(win,values,presets,light_modes,dict(settings=show_settings,
		reconnect=lambda i:refresh_requested.set(),mute=mute,Monitor=toggle,Apps=lambda i:toggle(i,True)),
		state/'swap-shells',link.lights)
	held=[None,None]
	def close():
		for dest in states+sends:dest.set_muted(True)
		link.stop.set()
		win.destroy()
	win.protocol('WM_DELETE_WINDOW',close)
	last_saved=json.dumps(values) if settings.exists() else None
	def tick():
		nonlocal last_saved
		if refresh_requested.is_set():
			close()
			return
		now=time.monotonic()
		if cable_stream is not None and not cable_stream.active:
			for dest in sends:
				if not dest.muted:dest.set_muted(True)
			unavailable('Reopen TimbreX to reconnect your virtual microphone.')
		conn.configure(text=link.error or recovery.note or link.status,fg='#a0340b' if link.error else accents[0])
		rows=[]
		view=[]
		for i,m in enumerate(states):
			active=now-m.last<.5
			for dest in m.outputs:
				if not active and not dest.muted:dest.set_muted(True)
			if timers[i].expired(now,panel.minutes,active and any(not d.muted for d in m.outputs),m.level):
				for dest in m.outputs:dest.set_muted(True)
			base,brightness,gain,wet,echo,mode=values[i]
			m.gain,m.wet,m.echo=gain,wet/100,echo/100
			if not active:held[i]=None
			elif m.tilt is not None:
				held[i]=m.tilt if held[i] is None else held[i]+.65*(m.tilt-held[i])
			rgb=light_frame(mode,bytes.fromhex(base[1:]),m.level if active else 0,time.perf_counter(),i,held[i] or 0)
			link.wanted[i]=colour_field(rgb,brightness)
			sent=link.sent[i]
			rate=link.packet_rate[i]
			speed=f'  {rate:.1f} packets/s' if active and rate else ''
			stats[i].configure(text=f'Mic {i+1}    {m.frames} frames    {m.missing} est. lost    {players[i].gaps}/{app_players[i].gaps} gaps{speed}    {link.light_note[i]}' if active else f'Mic {i+1}    Waiting for microphone')
			view.append(dict(active=active,values=values[i],rgb=tuple(sent or link.wanted[i]),tilt=m.tilt,
				peak=m.level,Monitor=not m.muted,Apps=not sends[i].muted))
			rows.append(dict(active=active,frames=m.frames,tilt=m.tilt,peak=m.level,missing=m.missing,gaps=players[i].gaps,muted=m.muted,offset=m.offset,colour=sent.hex() if sent else None))
			rows[-1].update(apps=not sends[i].muted,app_gaps=app_players[i].gaps)
			rows[-1].update(receiver_pps=rate if active else None,link_intervals=link.link_frames[i],link_skips=link.link_losses[i],
				restarts=players[i].restarts,app_restarts=app_players[i].restarts,
				short_ms=players[i].shortfall/48,trimmed_ms=players[i].trimmed/48,
				overlap_ms=players[i].overlap/48,app_overlap_ms=app_players[i].overlap/48,
				app_short_ms=app_players[i].shortfall/48,app_trimmed_ms=app_players[i].trimmed/48,
				queue_drops=m.drops,app_queue_drops=sends[i].drops)
		console.paint(view,not link.error and link.status!='Checking Windows receiver',
			routes.label if cable_stream is not None and cable_stream.active else None,monitor_stream is not None and monitor_stream.active,panel.device.current()!=0)
		if exclusive and all(m.muted for m in states):
			switch_monitor(False)
			mode_note.configure(text='Exclusive can reduce delay. Turning on Monitor takes this output away from other apps.',fg=sub)
		try:
			config=json.dumps(values)
			if config!=last_saved:
				save_settings(config)
				last_saved=config
			status.write_text(json.dumps(dict(link=link.status,receiver_events=getattr(link,'receiver_events',None),channels=rows,monitor=output_label['text'],exclusive=exclusive,apps_layout='split' if split[0] else 'mix',apps_device=routes.recording if cable_stream else None),default=float))
		except OSError:pass
		win.after(120,tick)
	with ExitStack() as streams:
		streams.enter_context(monitor_stack)
		follow_default()
		if cable is not None:
			try:
				cable_stream=streams.enter_context(open_output(cable,mixer(app_players,split)))
			except (sd.PortAudioError,ValueError):
				pass
		if cable_stream is None:
			unavailable('To use Apps, add a virtual microphone. Monitor works without it.')
			if controller_mode is not None:
				from timbrex_setup import offer_cable,support,cable_present
				box=footer.master
				ttk.Button(box,text='Check setup' if cable_present() else 'Set up Apps',
					command=lambda:offer_cable(dialog)).pack(side='right',before=footer)
				support(box.master)
			else:footer.configure(text='Install or enable VB-CABLE, then reopen TimbreX.')
		link.thread.start()
		threading.Thread(target=watch,daemon=True).start()
		try:
			tick()
			win.mainloop()
		finally:
			link.stop.set()
			link.thread.join(25)
	return refresh_requested.is_set() and not link.thread.is_alive()

if __name__=='__main__':
	try:
		if main():
			# A fresh PortAudio enumeration picks up newly assigned headset IDs.
			args=[sys.executable] if frozen else [sys.executable,str(root/'scripts/lips_live.py')]
			if '--rx6' in sys.argv:args.append('--rx6')
			if '--winusb' in sys.argv:args.append('--winusb')
			if '--rgb' in sys.argv:args.append('--rgb')
			env=os.environ.copy()
			if frozen:env['PYINSTALLER_RESET_ENVIRONMENT']='1'
			subprocess.Popen(args,cwd=state if frozen else root,env=env,
				creationflags=subprocess.CREATE_NO_WINDOW)
	except Exception as e:
		messagebox.showerror('TimbreX',str(e))
		raise
