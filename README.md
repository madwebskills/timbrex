<p align="center">
  <img src="docs/timbrex.png" width="287" alt="TimbreX">
</p>

<p align="center"><strong>Use your Xbox 360 wireless microphones on Windows 11.</strong><br>
Sing through your speakers, record a duet or send your voice to a karaoke app. No console required.</p>

<p align="center"><strong>Windows x64 · v1.0.0 download coming soon</strong><br>
<a href="docs/BUILD.md">Build from source</a></p>

<!-- At release, link the download above to https://github.com/madwebskills/timbrex/releases/download/v1.0.0/TimbreX-1.0.0-windows-x64.zip -->

![TimbreX running with two microphones connected, one teal and one pink, with separate gain, effects and lighting controls](docs/mixer.jpg)

## What can it do?

- **Mix two voices.** Give each singer their own gain, reverb and echo. One of you can sing in an arena while the other stays dry.
- **Hear yourself or record.** Send either mic to your speakers, another app as an audio input, or both. Mix the voices together or use your recording software to lay down one on each side of a stereo track.
- **Put on a light show.** Pick a colour or try Rainbow, Disco, VU or Tilt. Tilt mode lets you lean back and raise the mic back for an epic power note and watch it go from cool blue to fiery red.

## Why I made it

I found my old *Lips* microphones in a box during a spring clean. I’d sent most of my old plastic music game instruments off to e-waste years ago (RIP my Rock Band drums), but I remembered why I’d kept these two; they were just too good to throw away. They have a quality build, flashing coloured lights, and while they're not for studio-quality audio, they're perfectly good for some karaoke.

I recalled other projects which had given old hardware a second life, so I went looking for someone who surely must have done the same for these mics. A few people had come tantalisingly close. Windows could see a microphone, and you could even record it. However, all you got was static.

I couldn’t find anyone who’d got past that point. So I dug out my Xbox 360 receiver and started making weird noises into a microphone.

Twelve days later, I was still making weird noises, but this time there was a ridiculously fun amount of reverb. :)

## What you need

- One or two Xbox 360 wireless microphones (model 1380) with AA batteries
- An Xbox 360 Wireless Receiver for Windows. We've tested the USB receiver with ID `045E:0291`. Hopefully others should work too.
- Windows 11 on a 64-bit x86 PC

TimbreX uses Microsoft's WinUSB driver. Microphone mode takes over the whole receiver, which unfortunately stops Xbox 360 gamepads from working. To use gamepads again, choose **Settings → Controller mode**.

## Installation

1. Extract the Windows ZIP, open **TimbreX.exe** and plug in the receiver. Choose **Enable microphone mode** if prompted and approve the Windows driver change.
2. Turn on a paired mic. (To pair, hold the mic's bottom power button for 5 seconds, then press the sync button on your receiver.) Speak into it and watch the **Input level** meter. Both outputs start muted.
3. Start with your speaker volume low, then click **Monitor** under your mic. Keep the mic away from the speakers. Adjust the gain (volume) slider to your preference for how you comfortably hold the mic. **Esc** mutes both singers.
4. Try **Club**, **Stage** or **Arena**, or drag the **Reverb** and **Echo** dials up and down. **Dry** turns both effects off.

The mixer follows the receiver’s slot order. If the white mic appears as the black one, click the little arrows beside the illustration. Only the picture changes.

### Recording, karaoke and other audio apps

Choose **Also send my voice to other apps** during setup or **Set up Apps** later inside the app. The excellent [VB-CABLE by VB-Audio](https://vb-audio.com/Cable/) is what makes the magic happen. Install VB-CABLE when prompted, restart Windows and reopen TimbreX. You can skip this if you only want to hear yourself through the speakers.

Enable **Apps** for each singer. In your recording or karaoke app, select **TimbreX Virtual Mic** or the input name shown in TimbreX Settings. Leave Monitor off if your karaoke app already plays your voice back.

Click the **cog** in the top right to open Settings.

[![Settings guide. Monitor through selects your speakers. Shared lets music play alongside your voice. Apps audio selects Mix or Split stereo. Auto mute silences quiet mics. Reconnect restarts the mixer muted.](docs/settings-guide.svg)](docs/settings.jpg)

**Mix** sends both singers together. **Split stereo** puts Mic 1 on the left and Mic 2 on the right of one recording device. Choose stereo in the receiving app to keep the voices separate.

For some real fun, visit [vizz.fm](https://vizz.fm/) in your browser and watch some trippy visualisations while you make your own bleepy-bloopy noises into the mic. :)

## Troubleshooting

| What’s happening? | Try this |
| --- | --- |
| The mic flashes green but the meter stays still | Check that the mic is paired with this receiver. Try **Settings → Reconnect**, then unplug and reconnect the receiver if needed. |
| My PC went quiet after installing VB-CABLE | Open **Windows Settings → System → Sound → Output** and reselect your TV, speakers or headphones. |
| I hear my voice twice | Switch off **Monitor** in TimbreX or turn off monitoring in the other app. |
| I hear occasional clicks or gaps | Move closer to the receiver. Check the receiver counters in Settings. Some dropouts are still possible. |
| The mic keeps flashing amber | Try fresh batteries. I spent a while figuring that one out. |

## How it works

The static recordings was the clue. The receiver was delivering compressed microphone data. Playing those bytes as ordinary audio samples gave us noise. I recorded the same sounds through a regular wired mic (my old Guitar Hero mic, actually) and a wireless one, then compared the recordings with the packets arriving over USB.

Early attempts to brute-force a re-engineering of the codec resulted in recognisable speech, but it sounded like a robot gargling some custard.

Eventually I discovered that the format looks a lot like Nellymoser ASAO, with a twist. A standard frame takes 64 bytes. These mics use 60. The clever bit is how it describes 22 frequency bands using just 11 bytes. Each byte points to a **pair** of values in a lookup table. Get that lookup wrong and the rest of the frame can turn to noise.

TimbreX reads the packets through WinUSB and decodes them on your PC. The receiver also carries motion readings and lighting commands. That’s how the Tilt lighting mode knows when you’re going for the big finish.

### Decoder data disclosure

TimbreX includes 1,280 bytes of lookup values from *Lips* to decode the audio sent by the microphone firmware. These values are outside the MIT licence. [Read why we include them and how to request removal](data/README.md).

## What else could we do?

Gamepad and Chatpad controls for the karaoke queue? Separate recording devices for each singer? Support for other forgotten microphones? [Tell me what you’d use](https://github.com/madwebskills/timbrex/issues). Community feedback could help decide what comes next.

## A note on AI

GPT-6.3 Astra wrote most of the code. Over the 12 days of initial development for version 1.0.0, I designed the interface, tested the mixer on as much real hardware as I could, and refined the sound by ear. For me, the most exciting use of AI here is giving perfectly good hardware a chance to stay out of the e-waste bin and into the control of the owners. This project likely wouldn't exist without AI's assistance.

## Credits, licence and support

Created by [Mikey McCorry, Mad Web Skills](https://madwebskills.com/). Thanks to the FFmpeg contributors for their Nellymoser work, VB-Audio for VB-CABLE and the designers of the excellent Orbitron and Saira Semi Condensed typefaces (Yes, the cheesy early-2000s aesthetic is intentional).

The MIT [licence](LICENSE) covers the original TimbreX code. See [third-party notices](NOTICE.md) for other components.

[Report a bug or request a feature](https://github.com/madwebskills/timbrex/issues) · [Like this app? Buy me a beer!](https://ko-fi.com/madwebskills) · [Support VB-Audio](https://vb-audio.com/Cable/)
