"""Streaming coefficient decoder. One instance per microphone."""
import numpy as np
from lips_alloc import allocation
from asao_constants import LENGTHS,QUANT

class Decoder:
	def __init__(self,path):
		with np.load(path,allow_pickle=False) as data:
			if set(data.files)=={'single','pairs'}:
				single=data['single'].astype(np.int64)
				pairs=data['pairs'].astype(np.int64)
				if single.shape!=(64,) or pairs.shape!=(256,2):
					raise ValueError('Unexpected codebook dimensions')
				self.lookup=(np.array(LENGTHS),single,pairs)
				self.first=np.rint(np.exp2(single/2**21-1)).astype(int).tolist()
				shift=14-pairs//2048
				m=np.rint(np.exp2(pairs/2048+shift)).astype(int)
				self.pairs=np.stack((m,shift),axis=-1).ravel().tolist()
				self.quant=QUANT
			else:
				# Original six arrays remain available for offline comparisons.
				self.lookup=tuple(data[k] for k in ('lengths','single','pairs'))
				self.first=data['first'].tolist()
				self.pairs=data['scales'].tolist()
				self.quant=data['quant'].tolist()
		self.seed=1
		self.history=np.zeros(64)
		k=np.arange(128)+.5
		self.transform=np.cos(np.outer(k,k)*np.pi/128)
		self.window=np.sin(k*np.pi/256)/8192

	def coefficients(self,frame):
		widths=allocation(frame,self.lookup)
		raw=int.from_bytes(frame,'little')
		scales=[(self.first[raw&63],2)]
		raw>>=6
		for _ in range(11):
			i=4*(raw&255)
			raw>>=8
			for j in (i,i+2):
				scales.append((self.pairs[j],self.pairs[j+1]+3))
		result=np.zeros((2,128),dtype=np.int32)
		for out in result:
			pos=0
			left=193
			for (scale,shift),width,count in zip(scales,widths,self.lookup[0]):
				for _ in range(count):
					n=min(left,int(width))
					if n:
						index=(1<<n)-1+(raw&((1<<n)-1))
						q=self.quant[index]
						raw>>=n
						left-=n
					else:
						self.seed=(1664525*self.seed+32767)&0xffffffff
						q=5792 if self.seed>0x80000000 else -5792
					v=q*scale
					out[pos]=v>>shift if shift>=0 else v<<(-shift)
					pos+=1
			if left:
				raise ValueError('Incomplete frame')
		return result
	def synthesise(self,coefficients):
		"""DCT-IV and overlapping sine windows. Return native mono samples."""
		blocks=coefficients@self.transform
		out=np.empty((2,128))
		lo=self.window[:64]
		hi=self.window[:63:-1]
		for block,y in zip(blocks,out):
			y[:64]=block[64:]*lo+self.history*hi
			y[:63:-1]=self.history*lo-block[64:]*hi
			self.history=-block[63::-1]
		return np.clip(np.rint(out),-32768,32767).astype('<i2').ravel()

	def decode(self,frame):
		return self.synthesise(self.coefficients(frame))
