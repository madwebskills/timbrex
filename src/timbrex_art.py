"""Original procedural artwork for the TimbreX desktop mixer."""
from functools import lru_cache
from pathlib import Path
from math import sin,cos,radians
import random,sys
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter

ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parents[1]))
INK='#13161b'
METAL=('#ffffff','#e6e7eb','#bec0c7','#e1e2e5','#fafafa')

@lru_cache(None)
def font(size,style='b'):
	name={'b':'Saira-Bold','s':'Saira-SemiBold','o':'Orbitron'}[style]
	f=ImageFont.truetype(str(ROOT/'assets/fonts'/(name+'.ttf')),size)
	if style=='o':f.set_variation_by_axes([800])
	return f

def text(img,x,y,s,size=18,colour=INK,style='b',align='m'):
	f=font(size,style)
	d=ImageDraw.Draw(img)
	a,b,c,e=f.getbbox(s)
	d.text((round(x-{'m':(a+c)/2,'l':a,'r':c}[align]),round(y-(b+e)/2)),s,font=f,fill=colour)

def tint(rgb,k):
	return tuple(max(0,min(255,round(i*k))) for i in rgb)

def colour(v):
	return tuple(bytes.fromhex(v.lstrip('#'))) if isinstance(v,str) else v

@lru_cache(160)
def gradient(w,h,stops,side=False):
	v=np.array([colour(s) for s in stops])
	a=np.linspace(0,len(v)-1,w if side else h)
	p=np.stack([np.interp(a,np.arange(len(v)),channel) for channel in v.T],1).astype('uint8')
	return Image.fromarray(p[None,:,:] if side else p[:,None,:]).resize((w,h))

def plate(img,box,stops=METAL,r=6,edge='#55575b',side=False):
	x,y,w,h=box
	mask=Image.new('L',(w,h))
	ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),r,255)
	img.paste(gradient(w,h,tuple(stops),side),(x,y),mask)
	if edge:ImageDraw.Draw(img).rounded_rectangle((x,y,x+w-1,y+h-1),r,outline=edge)

def seam(img,x,y,w):
	d=ImageDraw.Draw(img)
	d.line((x,y,x+w,y),'#93969c')
	d.line((x,y+1,x+w,y+1),'white')

@lru_cache(5)
def metal(w,h):
	rng=np.random.default_rng(98)
	y,x=np.mgrid[:h,:w]
	p=227+7*np.cos(x/63)+4*np.sin(y/21)+rng.normal(0,1.45,(h,1))+rng.normal(0,1.3,(h,w))
	return Image.fromarray((p[:,:,None]+[0,1,5]).astype('uint8'))

@lru_cache(1)
def lips():
	im=Image.new('RGBA',(300,210))
	d=ImageDraw.Draw(im)
	for x in range(6,295):
		z=abs(x-150)/144
		top=25+72*z**2.2-20*sin(z*4)*(1-z)
		bottom=100+94*(1-z**1.65)
		gap=28*(1-z**1.8)
		d.line((x,top,x,bottom),'#59001c',1)
		d.line((x,top+2,x,100-gap),'#e20037',2)
		d.line((x,top+8,x,top+14*(1-z)+8),'#ff6480',2)
		d.line((x,100-gap,x,100+gap),'#160d18',2)
		d.line((x,104+gap,x,bottom-9),'#b40025',2)
		d.line((x,109+gap,x,109+gap+30*(1-z)),'#fc1043',2)
		if .18<z<.45:d.line((x,top+6,x,top+10),'white',2)
	d.line([(36,100),(90,100),(104,87),(116,115),(131,75),(150,129),(166,80),(179,112),(194,93),(205,100),(265,100)],'white',6)
	return im

@lru_cache(1)
def logo():
	im=Image.new('RGBA',(1100,240))
	im.alpha_composite(lips().resize((260,182),Image.Resampling.LANCZOS),(0,24))
	text(im,290,115,'Timbre',154,INK,'o','l')
	d=ImageDraw.Draw(im)
	rng=random.Random(7)
	for _ in range(64):
		t=rng.uniform(-16,16)
		d.line((905+t,40+rng.uniform(-15,18),1038+t,195+rng.uniform(-12,18)),'#e4022a',rng.randrange(1,7))
		d.line((873+t,211+rng.uniform(-19,20),1060+t,23+rng.uniform(-15,18)),'#e4022a',rng.randrange(1,7))
	return im.resize((287,63),Image.Resampling.LANCZOS)

@lru_cache(1)
def dial():
	y,x=np.mgrid[-40:41,-40:41]
	a=np.arctan2(y,x)
	r=np.hypot(x,y)
	v=172+42*np.sin(4*a+1)+18*np.cos(8*a)+9*np.sin(6*r)
	v=np.where(r>35,160-68*np.sin(a)+24*np.cos(4*a),v)
	v=np.where((r>38)|(abs(r-35)<.5),55,v)
	return Image.fromarray(np.dstack((v,v+1,v+4,np.clip(40-r,0,1)*255)).clip(0,255).astype('uint8'))

@lru_cache(2)
def shell(white):
	# Draw in local coordinates at triple resolution, then incline the handle.
	im=Image.new('RGBA',(360,960))
	d=ImageDraw.Draw(im)
	d.rounded_rectangle((56,8,304,220),113,fill='#101015')
	for y in range(12,157,9):
		for x in range(58+(y//9%2)*5,305,10):
			if ((x-180)/119)**2+(max(0,118-y)/104)**2>1:continue
			k=max(.1,1-abs(x-134)/180)
			d.arc((x-4,y-4,x+4,y+5),175,340,tint((190,194,200),k),3)
			d.line((x-3,y,x+2,y+5),'#26272c',2)
	for y in range(145,941):
		collar=y<302
		r=125-18*(y-145)/157 if collar else 86+21*(1-(y-302)/639)**3
		if y>922:r-=.028*(y-922)**2
		shades=('454749','999a9c','dedddd','9d9ea1','76787b','a4a5a6','424348') if collar else (('96969a','d8d8d6','ffffff','e8e8e5','c7c7c7','a2a2a5') if white else ('08090a','242527','3c3e41','222326','15161a','08090b'))
		if y in (145,146,300,301) or y>935:d.line((180-r,y,180+r,y),'#27272a',2)
		else:im.paste(gradient(int(2*r),1,shades,True),(int(180-r),y))
	mask=Image.new('L',im.size)
	m=ImageDraw.Draw(mask)
	for j in range(11):
		for i in range(-3,4):
			if j>5 and (i+j)%3==1:continue
			t=(i+(j%2)*.5)*.4
			x=180+83*sin(t)
			y=913-j*17-j*j*1.6-8*abs(t)
			r=(7-.45*j)
			rx=r*cos(t)
			b=(x-rx,y-r,x+rx,y+r)
			d.ellipse(b,'#303138')
			m.ellipse(b,int(255*cos(t*.68)))
	for target,col in ((im,'#303034'),(mask,255)):
		text(target,180,194,'TimbreX',35,col,'o')
	def orient(a):
		return a.rotate(14,expand=True,resample=Image.Resampling.BICUBIC).resize((176,300),Image.Resampling.LANCZOS)
	obj=orient(im)
	alpha=orient(mask)
	shadow=Image.new('RGBA',obj.size)
	shadow.putalpha(obj.getchannel('A').filter(ImageFilter.GaussianBlur(6)).point(lambda v:v*.42))
	return obj,alpha,alpha.filter(ImageFilter.GaussianBlur(2.4)).point(lambda v:min(170,v*2)),shadow

def mic(img,x,y,white,rgb):
	obj,mask,halo,shadow=shell(white)
	img.paste(shadow,(x+5,y+8),shadow)
	img.paste(obj,(x,y),obj)
	if max(rgb):
		img.paste(rgb,(x,y,x+176,y+300),halo)
		img.paste(tuple(min(255,v+int(max(rgb)*.19)) for v in rgb),(x,y,x+176,y+300),mask)

def key(im,x,y,w,h,label='',lit=None,size=18,style='b'):
	d=ImageDraw.Draw(im)
	d.rounded_rectangle((x-1,y-1,x+w,y+h+2),8,'#74757c',outline='#a6a6a8')
	d.rounded_rectangle((x,y,x+w-1,y+h),7,'#383940')
	stops=METAL if lit is None else [(255,255,255),tuple((v+255)//2 for v in lit),lit,tint(lit,.9),lit]
	plate(im,(x+1,y+1,w-2,h-2),stops,6,'#fffefe')
	text(im,x+w//2,y+h//2,label,size,INK,style)

def knob(im,x,y,value):
	d=ImageDraw.Draw(im)
	for n in range(13):
		a=radians(135+n*22.5)
		d.line((x+44*cos(a),y+44*sin(a),x+50*cos(a),y+50*sin(a)),INK,2)
	d.ellipse((x-39,y-37,x+40,y+43),'#959698')
	im.paste(dial(),(x-40,y-40),dial())
	a=radians(135+value*2.7)
	d.line((x+11*cos(a),y+11*sin(a),x+34*cos(a),y+34*sin(a)),INK,4)

def slider(im,x,y,w,v,accent):
	plate(im,(x,y-5,w,11),['#484a50','#9b9da2','#f4f6f8'],5)
	p=int((w-22)*v)
	if p>2:plate(im,(x+2,y-3,p+6,7),[tint(accent,.65),accent,accent],3,None)
	plate(im,(x+p,y-13,22,28),METAL,4)
	for i in range(5,19,3):
		ImageDraw.Draw(im).line((x+p+i,y-10,x+p+i,y+10),'#727479')

def header(im,colours,connected,settings=True):
	w=im.width
	d=ImageDraw.Draw(im)
	plate(im,(0,0,w,79),['#fafafa','#dcdee1','#f2f2f5'],0,None)
	im.paste(logo(),(17,8),logo())
	for i,c in enumerate(colours):
		y=29+i*13
		d.polygon([(320,y),(w-232,y),(w-240,y+9),(312,y+9)],c)
		d.line((315,y+10,w-240,y+10),'white')
	d.line((w-224,47,w-197,37,w-166,37),'#9c9da0',8)
	d.line((w-224,44,w-197,34,w-166,34),'white',5)
	plate(im,(w-181,20,94,42),['#ffffff','#f1f1f2','#bbbbbd'],21,'#9b9b9d')
	d.ellipse((w-151,29,w-129,51),'#e4e4e6','#606267',2)
	d.ellipse((w-116,35,w-108,43),'#7cff16' if connected else '#aaa','#5a6058')
	if settings:gear(im,w-40,40)
	seam(im,0,78,w)

def gear(im,x,y):
	d=ImageDraw.Draw(im)
	for i in range(8):
		a=i*np.pi/4
		d.line((x,y,x+16*cos(a),y+16*sin(a)),'#393b40',6)
	d.ellipse((x-12,y-12,x+12,y+12),'#393b40')
	d.ellipse((x-5,y-5,x+5,y+5),'#ececef')

def meter(im,x,y,w,slot,accent,angle,level):
	plate(im,(x,y,w,99),['#25282c','#fdfdff','#71757a'],10)
	plate(im,(x+4,y+4,w-8,91),['#03151a','#143339','#06151c'],7,'#090b0c')
	text(im,x+16,y+24,f'MIC {slot+1}',17,accent,'o','l')
	text(im,x+94,y+24,'Input level',16,'#dcebea','s','l')
	text(im,x+w-17,y+24,'Live' if angle is None else f'{angle:.0f}°',16,accent,'o','r')
	d=ImageDraw.Draw(im)
	step=(w-34)/30
	amount=30+10*np.log10(max(1e-4,level))
	for j in range(30):
		l=x+17+round(j*step)
		d.rectangle((l,y+43,l+int(step)-3,y+65),accent if j<amount else '#325055')
	for j in range(6):
		text(im,x+22+(w-44)*j/5,y+80,str((j-5)*12),13,'#d8ecea','s')

def face(data,swap=False,connected=True,cable=True,speakers=True,lights=True,custom=False):
	# Each hit target is returned with the same geometry as its artwork.
	slots=[i for i,s in enumerate(data) if s['active']]
	duet=len(slots)==2
	w=1040 if duet else 760
	im=metal(w,660).copy()
	d=ImageDraw.Draw(im)
	hits=[]
	def hit(x,y,width,height,action,i=None):
		hits.append((x,y,width,height,action,i))
	def accent(rgb):
		# Retain legibility with black, deep blue or dim LEDs.
		return tuple(round(96+v*159/max(1,max(rgb))) for v in rgb) if max(rgb)>4 else (199,211,223)
	colours=[accent(data[i]['rgb']) for i in slots]
	header(im,(colours+[(117,129,144)]*2)[:2],connected)
	hit(w-72,10,62,60,'settings')
	if not slots:
		for i in range(2):mic(im,187+i*210,108,bool(i)^swap,(0,0,0))
		text(im,w/2,465,'Turn on a paired microphone' if connected else 'Connect your receiver',26,INK,'o')
		text(im,w/2,508,'The mixer opens automatically when a microphone connects.',19,'#424852','s')
		key(im,300,538,160,37,'Reconnect')
		hit(300,538,160,37,'reconnect')
	if duet:
		d.line((519,80,519,581),'#85888d')
		d.line((520,80,520,581),'white')
	for i in slots:
		s=data[i]
		base,brightness,gain,wet,echo,mode=s['values'][:6]
		rgb=s['rgb']
		ac=accent(rgb)
		x=i*520 if duet else 0
		width=520 if duet else w
		right=x+width-20
		start=x+155 if duet else 210
		mic(im,x-7 if duet else 9,94,bool(i)^swap,rgb)
		meter(im,start,99,right-start,i,ac,s['tilt'],s['peak'])
		key(im,x+17,342,44,34)
		for sign in (-1,1):
			u=x+39+10*sign
			v=359-4*sign
			d.line((u-20*sign,v,u,v),INK,2)
			d.polygon([(u,v-1),(u-6*sign,v-6),(u-6*sign,v+5)],INK)
		hit(x+17,342,44,34,'swap',i)
		text(im,start+3,226,'GAIN',15,INK,'o','l')
		slider(im,start+65,226,right-start-125,gain/16,ac)
		hit(start+65,209,right-start-125,34,'gain',i)
		text(im,right-2,226,f'{gain}×',21,INK,'o','r')
		seam(im,start,249,right-start)
		for j,(title,pair) in enumerate(zip(('Dry','Club','Stage','Arena'),((0,0),(15,8),(30,18),(55,38)))):
			size=(right-start+6)//4
			u=start+j*size
			key(im,u,263,size-6,35,title,ac if pair==(wet,echo) else None)
			hit(u,263,size-6,35,title,i)
		for j,(title,val) in enumerate((('Reverb',wet),('Echo',echo))):
			u=start+51+j*((right-start)//2)
			knob(im,u,359,val)
			text(im,u+54,346,title,16,INK,'b','l')
			text(im,u+54,370,f'{val}%',19,INK,'b','l')
			hit(u-50,308,151,96,title,i)
		seam(im,x+17,411,width-34)
		if lights:
			text(im,x+23,439,'LIGHT',15,INK,'o','l')
			plate(im,(x+140,422,80,33),[tuple((v+255)//2 for v in rgb),rgb,rgb],6)
			hit(x+140,422,80,33,'colour',i)
			key(im,x+244,422,width-264,34,mode)
			d.polygon([(right-28,436),(right-16,436),(right-22,443)],INK)
			hit(x+244,422,width-264,34,'mode',i)
			seam(im,x+17,467,width-34)
			text(im,x+23,492,'Brightness',18,INK,'b','l')
			slider(im,x+140,492,width-232,brightness/100,ac)
			hit(x+140,475,width-232,34,'brightness',i)
			text(im,right-2,492,f'{brightness}%',19,INK,'b','r')
		else:text(im,x+width//2,460,'Lighting unavailable on this connection',18)
		seam(im,x+17,516,width-34)
		for j,name in enumerate(('Monitor','Apps')):
			u=x+19+j*(width//2-10)
			bwidth=width//2-29
			on=s[name]
			available=cable if j else speakers
			key(im,u,529,bwidth,43,name+('  ON' if on else '  OFF') if available else ('Set up Apps' if j else 'No speakers'),ac if on else None,17,'o')
			hit(u,529,bwidth,43,name,i)
		if not duet:
			text(im,103,402,'+  Turn on a second mic',15,'#414953','s')
	seam(im,0,585,w)
	plate(im,(0,587,w,73),['#fafafb','#d9dadd','#e6e6ea'],0,None)
	text(im,24,622,('Selected output' if custom else 'Default speakers') if speakers else 'No speakers',18,INK,'b','l')
	if cable:
		name=cable if isinstance(cable,str) else 'TimbreX Virtual Mic'
		if font(18).getlength(name)>w*.66-270:
			while name and font(18).getlength(name+'…')>w*.66-270:name=name[:-1]
			name+='…'
		text(im,w*.34,611,'Microphone in apps',14,'#414953','s','l')
		text(im,w*.34,633,name,18,INK,'b','l')
	else:text(im,w*.34,622,'Apps unavailable',18,INK,'b','l')
	key(im,w-245,599,224,46,'Mute all    [Esc]',None,17,'o')
	hit(w-245,599,224,46,'mute')
	return im,hits
