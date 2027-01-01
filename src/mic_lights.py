"""Game RGB and Xbox 360 kernel 7363/7371 microphone lighting request."""
def colour_field(rgb,brightness=100):
	if len(rgb)!=3 or not all(isinstance(v,int) and 0<=v<=255 for v in rgb):
		raise ValueError('Expected three RGB bytes')
	if not 0<=brightness<=100:
		raise ValueError('Brightness must be between 0 and 100')
	return bytes(min(255,int(v*brightness*256/25500)) for v in rgb)

def light_packet(rgb,brightness=100):
	"""Use zeroes for two trailing game bytes and the unused USB padding byte."""
	return bytes.fromhex('01 01 00 00 03 0c')+colour_field(rgb,brightness)+bytes(3)
