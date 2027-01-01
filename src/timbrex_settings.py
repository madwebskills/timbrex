"""Audio routing and receiver controls for the desktop mixer."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
from timbrex_art import gradient,text,key,ROOT

BG='#e6e7eb'
INK='#17191e'
LCD='#09232a'
TEAL='#65ffed'
TIMES=(0,1,5,10,15,30,60)

class QuietTimer:
	def __init__(self):
		self.start=None

	def expired(self,now,minutes,enabled,level):
		if not minutes or not enabled or level>=.005:
			self.start=None
		elif self.start is None:
			self.start=now
		elif now-self.start>=minutes*60:
			self.start=None
			return True
		return False

class Settings:
	def __init__(self,win,routes,requested,change_mode,adjust,reconnect,restore,route_change,minutes):
		d=self.dialog=tk.Toplevel(win)
		d.withdraw()
		d.title('TimbreX  /  Settings')
		d.transient(win)
		d.configure(bg=BG)
		d.resizable(False,False)
		d.protocol('WM_DELETE_WINDOW',d.withdraw)
		d.iconbitmap(str(ROOT/'assets/timbrex.ico'))
		self.images=[]
		def art(parent,img):
			self.images.append(ImageTk.PhotoImage(img))
			tk.Label(parent,image=self.images[-1],bd=0).pack(fill='x')
		def label(parent,s='',size=15,colour=INK,background=BG):
			return tk.Label(parent,text=s,font=('Segoe UI',-size),bg=background,fg=colour,anchor='w',bd=0,padx=0,pady=1)
		def row(parent,space=3):
			r=tk.Frame(parent,bg=BG)
			r.pack(fill='x',pady=space)
			return r
		def button(parent,title,command,width):
			img=Image.new('RGB',(width,39),BG)
			key(img,1,1,width-4,34,title,None,16,'b')
			self.images.append(ImageTk.PhotoImage(img))
			b=tk.Button(parent,image=self.images[-1],text=title,bg=BG,activebackground=BG,bd=0,
				highlightthickness=1,highlightbackground=BG,highlightcolor='#006561',command=command,cursor='hand2')
			b.pack(side='left',padx=(0,6))
		def section(title):
			img=gradient(640,37,('#ffffff','#e2e3e6','#cacdd1')).copy()
			text(img,18,18,title,15,INK,'o','l')
			for i,c in enumerate(('#14d8c7','#ff3886')):
				img.paste(c,(465-i*6,12+i*8,620-i*6,18+i*8))
			art(d,img)
			frame=tk.Frame(d,bg=BG,padx=18,pady=6)
			frame.pack(fill='x')
			return frame
		def choice(parent,title,items,index):
			r=row(parent)
			label(r,title).pack(side='left')
			box=ttk.Combobox(r,values=items,state='readonly',width=43,font=('Segoe UI',-15))
			box.current(index)
			box.pack(side='right')
			return box
		f=section('AUDIO ROUTING')
		self.ids=[None]+[i for i in routes.outputs.values() if i not in routes.virtual and 'XBOX_360_DEVICE_' not in routes.names[i]]
		self.device=choice(f,'Monitor through',['Windows default']+[routes.names[i] for i in self.ids[1:]],0)
		self.device.bind('<<ComboboxSelected>>',lambda e:route_change())
		self.output=label(f,size=14)
		self.output.pack(fill='x')
		r=row(f)
		label(r,'Monitor mode').pack(side='left')
		self.mode=tk.IntVar(value=int(requested.get()))
		def choose():
			if bool(self.mode.get())!=requested.get():
				requested.set(bool(self.mode.get()))
				change_mode()
		for title,value in [('Exclusive',True),('Shared',False)]:
			b=ttk.Radiobutton(r,text=title,variable=self.mode,value=int(value),width=18,
				command=choose)
			b.pack(side='right')
		self.note=label(f,'Shared lets music and other apps play through the same output.',14)
		self.note.pack(fill='x')
		extra=tk.Frame(f,bg=BG)
		r=row(extra)
		self.volume_text=label(r,'Monitor volume  5%',14)
		self.volume_text.pack(side='left')
		self.volume=tk.Scale(r,from_=0,to=100,showvalue=False,orient='horizontal',command=adjust,
			bg=BG,highlightthickness=0,borderwidth=0,troughcolor='#b3b6be',sliderlength=16,width=12,length=158)
		self.volume.set(5)
		self.volume.configure(state='disabled')
		self.volume.pack(side='right',fill='x',expand=True,padx=(16,2))
		label(extra,'Adjusts your voice in the speakers or headphones only. Apps volume stays the same.',14).pack(fill='x')
		def update_mode(*args):
			self.mode.set(int(requested.get()))
			if requested.get():extra.pack(fill='x')
			else:extra.pack_forget()
		requested.trace_add('write',update_mode)
		apps=row(f,4)
		self.options=ttk.Menubutton(apps,text='Advanced')
		self.rename=tk.Menu(self.options,tearoff=False)
		self.options.configure(menu=self.rename)
		self.footer=label(apps,size=15,colour='#006561')
		self.footer.pack(side='left',fill='x',expand=True)
		self.layout=row(f)
		label(self.layout,'Apps audio').pack(side='left')
		self.split=tk.IntVar(value=0)
		for title,value in [('Split stereo',1),('Mix',0)]:
			ttk.Radiobutton(self.layout,text=title,variable=self.split,value=value,width=18).pack(side='right')
		self.guide=label(f,'',14)
		self.guide.configure(wraplength=590,justify='left')
		self.guide.pack(fill='x')
		f=section('AUTO MUTE')
		self.timeout=choice(f,'Mute each quiet mic after',['Never']+[f'{m} min' for m in TIMES[1:]],TIMES.index(minutes))
		label(f,'Mutes Monitor and Apps for that mic. The microphone stays powered on.',14).pack(fill='x')
		f=section('RECEIVER')
		self.conn=label(f,size=15)
		self.conn.pack(fill='x')
		screen=tk.Frame(f,bg=LCD,padx=10,pady=6,relief='sunken',bd=2)
		screen.pack(fill='x',pady=5)
		self.stats=[label(screen,'',14,TEAL,LCD) for _ in range(2)]
		for line in self.stats:line.pack(fill='x')
		if restore:
			label(f,'Controller mode closes TimbreX and restores the Xbox driver for gamepads.',14).pack(fill='x')
			label(f,'Mic audio and lights stop. Reopen TimbreX to switch back. Windows asks for approval.',14).pack(fill='x')
		r=row(f)
		button(r,'Reconnect',reconnect,127)
		if restore:button(r,'Controller mode',restore,165)
		from timbrex_about import show_about
		button(r,'About',lambda:show_about(d),83)
		button(r,'Done',d.withdraw,95)
		label(r,'Esc mutes all',13).pack(side='right')
		for line in (self.output,self.footer,self.note,self.conn,*self.stats):
			line.configure(wraplength=578,justify='left')
		self.footer.configure(wraplength=454)
	@property
	def minutes(self):
		return TIMES[self.timeout.current()]
	def monitor(self,routes):
		i=self.ids[self.device.current()]
		return routes.monitor() if i is None else (i,routes.names[i])
