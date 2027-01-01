"""Tk interaction and presentation for the TimbreX mixer."""
import tkinter as tk
from tkinter import colorchooser,messagebox
from PIL import ImageTk,ImageDraw,Image
from timbrex_art import ROOT,face

controls={'gain':(2,16),'brightness':(1,100),'Reverb':(3,100),'Echo':(4,100)}

class Console:
	def __init__(self,win,values,presets,modes,commands,swapfile,lights):
		self.win,self.values,self.commands=win,values,commands
		self.presets,self.modes,self.swapfile,self.lights=presets,modes,swapfile,lights
		self.swap=swapfile.exists()
		self.drag=self.focus=self.snapshot=None
		self.hits=[]
		self.canvas=tk.Canvas(win,borderwidth=0,highlightthickness=0,bg='#e6e7ea',takefocus=True)
		self.canvas.pack()
		self.display=self.canvas.create_image(0,0,anchor='nw')
		win.iconbitmap(str(ROOT/'assets/timbrex.ico'))
		win.update_idletasks()
		try:
			import ctypes as c
			dwm=c.windll.dwmapi.DwmSetWindowAttribute
			hwnd=c.c_void_p(int(win.frame(),16))
			for attr,val in [(35,0xeae7e6),(36,0x191716)]:
				dwm(hwnd,attr,c.byref(c.c_uint(val)),4)
		except (AttributeError,OSError,ValueError):pass
		for event,fn in [('<Button-1>',self.press),('<B1-Motion>',self.move),('<ButtonRelease-1>',self.release),
			('<Motion>',self.hover),('<MouseWheel>',self.wheel),('<KeyPress>',self.key)]:
			self.canvas.bind(event,fn)
		self.canvas.focus_set()
	def paint(self,rows,connected,cable,speakers,custom=False):
		if self.win.state()=='iconic':return
		visible=tuple(i for i,s in enumerate(rows) if s['active'])
		if getattr(self,'visible',None)!=visible:
			self.focus=self.drag=None
			self.visible=visible
		snapshot=(str(rows),self.swap,connected,cable,speakers,custom,self.focus)
		if self.snapshot==snapshot:return
		self.snapshot=snapshot
		img,self.hits=face(rows,self.swap,connected,cable,speakers,self.lights,custom)
		if self.focus is not None:
			x,y,w,h,*_=self.focus
			ImageDraw.Draw(img).rounded_rectangle((x-2,y-2,x+w+1,y+h+1),6,outline='#0062a5',width=2)
		self.scale=min(1.,(self.win.winfo_screenheight()-110)/img.height,(self.win.winfo_screenwidth()-36)/img.width)
		if self.scale<1:img=img.resize(tuple(round(n*self.scale) for n in img.size),Image.Resampling.LANCZOS)
		if getattr(self,'size',None)!=img.size:
			self.size=img.size
			self.canvas.configure(width=img.width,height=img.height)
			left=self.win.winfo_x()
			if left+img.width+18>self.win.winfo_screenwidth():
				self.win.geometry(f'+{max(0,self.win.winfo_screenwidth()-img.width-24)}+{max(0,self.win.winfo_y())}')
		self.frame=ImageTk.PhotoImage(img)
		self.canvas.itemconfigure(self.display,image=self.frame)
	def hit(self,e):
		for item in self.hits:
			x,y,w,h,_,_=item
			if x<=e.x/self.scale<x+w and y<=e.y/self.scale<y+h:return item
	def hover(self,e):
		item=self.hit(e)
		self.canvas.configure(cursor=('sb_v_double_arrow' if item[4] in ('Reverb','Echo') else 'hand2') if item else '')
	def adjust(self,item,value):
		index,maximum=controls[item[4]]
		self.values[item[5]][index]=max(0,min(maximum,round(value)))
	def press(self,e):
		self.canvas.focus_set()
		self.focus=None
		item=self.hit(e)
		if not item:return
		x,y,w,h,name,i=item
		if name in controls:
			self.drag=item,e.y,self.values[i][controls[name][0]]
			if name in ('brightness','gain'):self.move(e)
		else:self.drag=item,e.y,None
	def move(self,e):
		if not self.drag:return
		item,y0,start=self.drag
		x,y,w,h,name,i=item
		if name in ('Reverb','Echo'):self.adjust(item,start+(y0-e.y)/self.scale)
		elif name in controls:self.adjust(item,(e.x/self.scale-x-11)/(w-22)*controls[name][1])
	def release(self,e):
		drag,self.drag=self.drag,None
		if drag and drag[2] is None and self.hit(e)==drag[0]:self.action(drag[0])
	def wheel(self,e):
		item=self.hit(e)
		if item and item[4] in controls:self.step(item,1 if e.delta>0 else -1)
	def step(self,item,n):
		self.adjust(item,self.values[item[5]][controls[item[4]][0]]+n)
	def key(self,e):
		k=e.keysym
		if k=='Tab' and self.hits:
			direction=-1 if e.state&1 else 1
			pos=self.hits.index(self.focus) if self.focus in self.hits else (-1 if direction==1 else 0)
			self.focus=self.hits[(pos+direction)%len(self.hits)]
			return 'break'
		if not self.focus:return
		if self.focus[4] in controls:
			if k in ('Left','Down','Right','Up'):self.step(self.focus,1 if k in ('Right','Up') else -1)
		elif k in ('Return','space'):self.action(self.focus)
	def action(self,item):
		x,y,w,h,name,i=item
		if name in self.commands:self.commands[name](i)
		elif name=='swap':
			self.swap=not self.swap
			if self.swap:self.swapfile.touch()
			else:self.swapfile.unlink(missing_ok=True)
		elif name in self.presets:self.values[i][3:5]=self.presets[name]
		elif name=='colour':
			result=colorchooser.askcolor(self.values[i][0],parent=self.win,title='Solid light colour')[1]
			if result:self.values[i][0],self.values[i][5]=result,'Solid'
		elif name=='mode':
			menu=tk.Menu(self.win,tearoff=False,font=('Segoe UI',11))
			for mode in self.modes:
				menu.add_command(label=mode,command=lambda m=mode:self.values[i].__setitem__(5,m))
			try:menu.tk_popup(self.canvas.winfo_rootx()+round(x*self.scale),self.canvas.winfo_rooty()+round((y+h)*self.scale))
			finally:menu.grab_release()
