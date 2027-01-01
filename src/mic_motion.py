"""Read three-axis samples from the two 15-bit microphone headers."""
from math import atan2,degrees,hypot

def tilt(sample):
	"""Approximate degrees from grille up. MIC-A calibration, steady poses only."""
	x,y,z=(v-c for v,c in zip(sample,(492,502,486)))
	side=hypot(x,z)
	if not 160<=hypot(side,y)<=240:
		return None
	return degrees(atan2(side,y))

class Motion:
	def __init__(self):
		self.pending=None

	def feed(self,t,row):
		if len(row)!=64:
			raise ValueError('Expected one 64-byte microphone transfer')
		sample=None
		for pos in (0,32):
			word=int.from_bytes(row[pos:pos+2],'big')
			if not word&0x8000:
				self.pending=(t,word)
			elif self.pending is not None:
				start,first=self.pending
				self.pending=None
				if 0<=t-start<=.011:
					sample=(first>>5,((first&31)<<5)|((word>>10)&31),word&1023)
		return sample
