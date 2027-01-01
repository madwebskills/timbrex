"""About window and offline notices."""
import tkinter as tk
from tkinter.scrolledtext import ScrolledText
import webbrowser
from PIL import ImageTk
from timbrex_art import ROOT,gradient,logo,text,plate,key
from timbrex_version import VERSION,AUTHOR,STUDIO

BG='#e6e7eb'
PROJECT='https://github.com/madwebskills/timbrex'
LINKS=[
	('GitHub project',PROJECT),
	('Report a bug',PROJECT+'/issues/new?title=Bug%3A%20'),
	('Request a feature',PROJECT+'/issues/new?title=Feature%3A%20'),
	('madwebskills.com','https://madwebskills.com/'),
	('Buy me a beer','https://ko-fi.com/madwebskills'),
	('Support VB-Audio','https://vb-audio.com/Cable/'),
]

def header():
	im=gradient(520,184,('#ffffff','#d1d5da','#fafafa',BG)).copy()
	mark=logo()
	im.paste(mark,(117,13),mark)
	for i,c in enumerate(('#08c6bb','#f12c70')):
		for x in (-8,420):
			im.paste(c,(x-i*6,35+i*9,x+108-i*6,41+i*9))
	text(im,260,92,'Because perfectly good hardware deserves better.',18,'#353944','s')
	plate(im,(24,120,472,46),('#05191e','#103941'),7)
	text(im,40,143,'WIRELESS MIC MIXER',14,'#84fff1','o','l')
	text(im,479,143,'v'+VERSION,16,'#84fff1','o','r')
	return im

def notices():
	yield (AUTHOR+'  /  '+STUDIO+
		'\n\nVB-CABLE by VB-Audio Software provides the optional virtual audio connection. VB-CABLE is donationware.'
		'\n\nBuilt with Python, Tk, Pillow, NumPy, sounddevice, PortAudio and PyInstaller. '
		'Decoder references include FFmpeg’s Nellymoser implementation and game-derived data from Lips. '
		'Typefaces by the Orbitron and Saira project authors.')
	ff=ROOT/'FFmpeg-NOTICE.txt'
	for title,path in [('FFmpeg',ff if ff.exists() else ROOT/'docs/FFmpeg-NOTICE.txt'),
		('Orbitron',ROOT/'assets/fonts/orbitron-OFL.txt'),('Saira Semi Condensed',ROOT/'assets/fonts/sairasemicondensed-OFL.txt')]:
		yield title+'\n\n'+path.read_text(encoding='utf-8-sig')

def show_about(parent):
	if 'about' in parent.children:
		parent.children['about'].lift()
		return
	d=tk.Toplevel(parent,name='about',bg=BG)
	d.withdraw()
	d.title('About TimbreX')
	d.transient(parent)
	d.resizable(False,False)
	d.iconbitmap(str(ROOT/'assets/timbrex.ico'))
	d.bind('<Escape>',lambda e:(d.destroy(),parent.event_generate('<Escape>')))
	d.images=[ImageTk.PhotoImage(header())]
	tk.Label(d,image=d.images[0],bd=0).pack()
	body=tk.Frame(d,bg=BG,width=520,height=192)
	body.pack()
	body.pack_propagate(False)
	main=tk.Frame(body,bg=BG)
	main.pack(fill='both',expand=True)
	tk.Label(main,text=AUTHOR+'   /   '+STUDIO,bg=BG,fg='#17191e',font=('Segoe UI',-19,'bold')).pack()
	links=tk.Frame(main,bg=BG)
	links.pack(pady=12)
	for i,(title,url) in enumerate(LINKS):
		b=tk.Button(links,text=title,command=lambda u=url:webbrowser.open(u),font=('Segoe UI',-15,'underline'),
			bg=BG,activebackground='#ffffff',fg='#005c59',bd=0,cursor='hand2',highlightthickness=1,highlightbackground=BG)
		b.grid(row=i%3,column=i//3,padx=29,pady=2)
		b.bind('<Return>',lambda e:e.widget.invoke())
	credits=ScrolledText(body,wrap='word',font=('Segoe UI',-14),bg='#fafafa',bd=0,padx=12,pady=6)
	credits.insert('end','\n\n'.join(notices()))
	credits.configure(state='disabled')
	def flip():
		if main.winfo_manager():
			main.pack_forget()
			credits.pack(fill='both',expand=True,padx=24,pady=4)
			toggle.configure(image=d.images[2],text='Back')
			credits.focus_set()
		else:
			credits.pack_forget()
			main.pack(fill='both',expand=True)
			toggle.configure(image=d.images[1],text='Credits & licences')
			toggle.focus_set()
	bar=tk.Frame(d,bg=BG)
	bar.pack(pady=(4,16))
	for title in ('Credits & licences','Back','Done'):
		im=gradient(170,40,(BG,BG)).copy()
		key(im,2,2,166,34,title,None,16,'b')
		d.images.append(ImageTk.PhotoImage(im))
		if title=='Back':continue
		b=tk.Button(bar,image=d.images[-1],text=title,command=d.destroy if title=='Done' else flip,
			bg=BG,bd=0,cursor='hand2',highlightthickness=1,highlightbackground=BG)
		b.pack(side='left',padx=5)
		b.bind('<Return>',lambda e:e.widget.invoke())
		if title!='Done':toggle=b
	d.update_idletasks()
	x=parent.winfo_rootx()+(parent.winfo_width()-d.winfo_reqwidth())//2
	y=parent.winfo_rooty()+(parent.winfo_height()-d.winfo_reqheight())//2
	d.geometry(f'+{x}+{y}')
	d.deiconify()
	b.focus_set()
	return d
