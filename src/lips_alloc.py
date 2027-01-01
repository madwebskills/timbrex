"""Allocation for a 60-byte Lips frame. Read lookup tables locally."""
import numpy as np

def tables(path):
	b=path.read_bytes()
	def u(i):
		return int.from_bytes(b[i:i+4],'big')
	h={u(i):u(i+4) for i in range(24,24+8*u(20),8)}
	if b[u(8):u(8)+2]!=b'MZ' or h[0x10100]!=0x828108c0:
		raise ValueError('Expected plaintext Lips 4D530888 executable')
	def read(addr,dtype,count):
		return np.frombuffer(b,dtype,count,addr-h[0x10201]+u(8)).astype(np.int64)
	lengths=read(0x8204ce58,'>i2',23)
	if not np.array_equal(np.cumsum(lengths),read(0x8204ce8a,'>i2',23)):
		raise ValueError('Invalid band boundaries')
	return lengths,read(0x8204cfc8,'>i4',64),read(0x8204d210,'>i2',512).reshape(256,2)

def allocation(frame,lookup):
	if len(frame)!=60:
		raise ValueError('Expected 60 bytes')
	lengths,single,pairs=lookup
	raw=int.from_bytes(frame,'little')
	fields=[(raw>>(6+8*i))&255 for i in range(11)]
	values=np.r_[single[raw&63],pairs[fields].ravel()<<10]
	levels=(values*3)>>3
	def evaluate(offset):
		widths=np.clip((levels+(1<<19)-offset)>>20,0,6)
		return widths,int(widths@lengths)-193
	offset=((int(levels@lengths)-(193<<20))*528)>>16
	widths,error=evaluate(offset)
	step=error*528*16
	count=1
	while error and count<20:
		last,prev=offset,error
		offset+=step
		widths,error=evaluate(offset)
		count+=1
		if prev*error<=0:
			break
	if error:
		over,under=sorted([(last,prev),(offset,error)],key=lambda x:-x[1])
		while True:
			mid=(over[0]+under[0])>>1
			_,diff=evaluate(mid)
			count+=1
			if not diff:
				break
			stalled=diff in (over[1],under[1])
			if diff>0:
				over=mid,diff
			else:
				under=mid,diff
			if stalled or count>=20:
				break
		widths,error=evaluate(over[0] if abs(over[1])<abs(under[1]) else under[0])
	for i,size in enumerate(lengths):
		if error>=0:
			break
		if widths[i]<6:
			widths[i]+=1
			error+=int(size)
	if error<0:
		raise ValueError('Allocation underflow')
	return widths
