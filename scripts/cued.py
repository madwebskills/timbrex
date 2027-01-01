from pathlib import Path
from datetime import datetime
from time import perf_counter
import tkinter as tk
import wave
import sys
import sounddevice as sd

# Each cue lasts four seconds. Compare repeated trials against quiet intervals.
cues = ('Quiet', 'Whistle', 'Quiet', 'Whistle', 'Quiet')
name = 'Headset Microphone (XBOX_360_DEVICE_00:07)'
rate = 16000

def settings():
	matches = [i for i, d in enumerate(sd.query_devices())
		if d['name'] == name and d['max_input_channels']
		and sd.query_hostapis(d['hostapi'])['name'] == 'Windows WASAPI']
	if len(matches) != 1:
		raise RuntimeError('Cannot identify MIC-A. Reconnect and reopen this test.')
	return dict(device=matches[0], channels=1, dtype='int16', samplerate=rate,
		extra_settings=sd.WasapiSettings(exclusive=True))

def record():
	button.pack_forget()
	start = perf_counter()
	path = Path(__file__).resolve().parents[1]/'captures'/datetime.now().strftime('%Y%m%d-%H%M%S-MIC-A-cued.wav')
	try:
		with sd.RawInputStream(**settings()) as stream, path.open('xb') as f, wave.open(f,'wb') as w, path.with_suffix('.csv').open('x') as log:
			w.setparams((1,2,rate,0,'NONE','NONE'))
			log.write('cue,frame,display_seconds,read_seconds,overflow\n')
			start = perf_counter()
			for i in range(200):
				cue = cues[i//40]
				if i % 10 == 0:
					label.config(text=f'{cue}   {4-i//10%4}', fg='#008444' if cue=='Whistle' else '#244679')
					root.update()
					shown = perf_counter()-start
				data, overflow = stream.read(rate//10)
				elapsed = perf_counter()-start
				w.writeframesraw(data)
				log.write(f'{cue},{i*1600},{shown:.5f},{elapsed:.5f},{int(overflow)}\n')
				if elapsed > 26:
					raise RuntimeError('Audio stalled')
		print(path, flush=True)
		label.config(text='Finished', fg='#244679')
		root.after(1500, root.destroy)
	except Exception as error:
		print(error, flush=True)
		label.config(text='Capture stopped', fg='red')
		root.after(2000, root.destroy)

if __name__ == '__main__':
	sd.check_input_settings(**settings())
	if '--check' in sys.argv:
		print('MIC-A format available')
		sys.exit()
	root = tk.Tk()
	root.title('Lips Revival | MIC-A')
	root.attributes('-topmost', True)
	root.geometry('460x215+120+120')
	label = tk.Label(root, text='MIC-A whistle test', font=('Segoe UI',24,'bold'))
	label.pack(pady=12)
	tk.Label(root, text='Follow the cues for 20 seconds. Two short whistles, with rests.').pack()
	button = tk.Button(root, text='Start recording', command=record, font=('Segoe UI',14))
	button.pack(pady=12)
	root.mainloop()
