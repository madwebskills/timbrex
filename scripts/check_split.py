"""Exercise real playback queues offline, without audio devices or a receiver."""
import numpy as np
from lips_live import Input, Playback, mixer

def check():
	sources=[Input(),Input()]
	layout=[False]
	render=mixer([Playback(s) for s in sources],layout)
	def block(left,right):
		out=np.full((384,4),np.nan,dtype='f')
		render(out,len(out),None,None)
		assert np.all(out[96:,:2]==[left,right])
		assert np.all(out[:,2:]==0)
		if left==0:assert np.all(out[:,0]==0)
		if right==0:assert np.all(out[:,1]==0)
	def feed(i,value):
		sources[i].set_muted(False)
		for _ in range(8):sources[i].audio.append((np.full(384,value,'f'),False))
	feed(0,.75)
	feed(1,.5)
	block(1,1)
	layout[0]=True
	block(.75,.5)
	sources[0].set_muted(True)
	block(0,.5)
	feed(0,-.25)
	sources[1].set_muted(True)
	block(-.25,0)
	layout[0]=False
	block(-.25,-.25)
	sources[0].set_muted(True)
	block(0,0)
	print('Mix, clipping, live split, mute isolation and return to mix passed')

if __name__=='__main__':check()
