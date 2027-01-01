# Why TimbreX includes two decoder tables

The microphone sends numbers that refer to entries in two lookup tables. Each 60-byte audio frame starts with an index for one energy value and eleven indices for pairs of values. Together these describe 23 frequency bands. The decoder uses them to work out how many bits to read for each band. A wrong value can shift where the decoder reads the rest of that frame.

The only numeric data from the game that we ship for decoding is in [lips-minimal.npz](lips-minimal.npz).

| Array | Contents | Bytes |
|---|---|---:|
| `single` | 64 signed 32-bit values | 256 |
| `pairs` | 256 pairs of signed 16-bit values | 1,024 |
| **Total** | **576 numbers** | **1,280** |

The file is 1,788 bytes including NumPy archive headers and metadata. TimbreX calculates the amplitude and scale tables at startup and uses separately credited FFmpeg constants for band widths and quantisation. In a test of 224,647 recorded frames, a lower precision alternative for the first table changed the bit allocation in one frame. We found no equivalent public replacement for the paired values.

## Our interoperability rationale

I used my own lawfully purchased copy of *Lips* for Xbox 360 to identify the values needed for an independently written decoder. I could not readily obtain the exact values from a published specification or another source.

My reading of [section 47D of Australia's Copyright Act 1968](https://www.legislation.gov.au/C1968A00063/latest/text) is that it allows limited copying where necessary to develop an independent program that interoperates with another program. I consider the microphone firmware to be that other program. TimbreX needs the same lookup values as the firmware to interpret its audio stream. This is why I have included these two tables for that purpose alone. No game executable, songs or recordings are included.

Section 47G limits how copies and information obtained under the exception may be used or supplied. This is my interpretation of Australian law, not a claim of worldwide permission to redistribute the tables. The project's MIT licence does not cover these values.

If you own or represent the rights to these tables and would like them removed from the project or its releases, please [contact Mikey McCorry at Mad Web Skills](https://madwebskills.com/contact). Please identify the data and your connection to it so I can review your request.

Mikey McCorry
