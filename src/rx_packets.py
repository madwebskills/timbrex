"""Read complete RX-A interrupt transfers from a growing USBPcap file."""
import struct
import numpy as np

class Reader:
	def __init__(self,device=1,endpoint=0x88):
		self.device=device
		self.endpoint=endpoint
		self.pending = b''
		self.header = False
		self.origin = None

	def feed(self, chunk):
		data = self.pending + chunk
		if not self.header:
			if len(data)<24:
				self.pending = data
				return
			if data[:4]!=bytes.fromhex('d4c3b2a1') or struct.unpack_from('<I',data,20)[0]!=249:
				raise ValueError('Expected a little endian USBPcap file')
			self.header = True
			data = data[24:]
		pos = 0
		while pos+16<=len(data):
			sec,us,size,_ = struct.unpack_from('<4I',data,pos)
			if size>65535:
				raise ValueError('Invalid record length')
			end = pos+16+size
			if end>len(data):
				break
			packet = data[pos+16:end]
			pos = end
			if size<27:
				continue
			header = struct.unpack_from('<H',packet)[0]
			device,ep,kind,length = struct.unpack_from('<HBBI',packet,19)
			if (device,ep,kind,length)!=(self.device,self.endpoint,1,64) or header+length!=size:
				continue
			stamp = sec*1000000+us
			if self.origin is None:
				self.origin = stamp
			yield (stamp-self.origin)/1e6, packet[header:]
		self.pending = data[pos:]

def load(path):
	r = Reader()
	with path.open('rb') as f:
		rows = [item for chunk in iter(lambda:f.read(4096),b'') for item in r.feed(chunk)]
	if r.pending:
		raise ValueError('Incomplete PCAP record')
	t,packets = zip(*rows)
	return np.array(t),np.frombuffer(b''.join(packets),dtype=np.uint8).reshape(-1,64)
