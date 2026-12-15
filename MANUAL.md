# Tempest manual: Retevis / Ailunce HA1G, HA1UV and HA2

Custom firmware for the Retevis / Ailunce **HA1G**, **HA1UV** and **HA2**, flashed straight from your browser.
All three radios get the same features. Where they differ, this manual says so (the HA2 notes are in
[HA2](#ha2)).

**Open the flasher: https://tempitor.github.io/Tempest/flasher/** (works for all three radios; it
recognizes which stock file you chose)

**Video: [HA1G Tempest firmware walkthrough](https://youtu.be/S8D3sTKIlws)** (waterfall, band scope, multi-VFO).
The HA1UV and HA2 look and work the same.

This repository contains no proprietary firmware, you supply the firmware for your radio. The page
checks that it is the exact stock file, adds the mod to it on your computer, checks the result,
and flashes it to your radio. Nothing is uploaded anywhere.

## Current releases

| Radio | Release | Radio Information shows |
|---|---|---|
| HA1G | Tempest HA1G v1.2.0 | FW Ver `Tempest v1.2.0` |
| HA1UV | Tempest HA1UV v1.2.0 | FW Ver `Tempest v1.2.0` |
| HA2 | Tempest HA2 v1.2.1 | `Tempest v1.2.1` |

Each radio has its own version: a fix for one radio raises only that radio's version. The boot screen also shows
the release: `v1.2.0 (stock V1.01.14.002)` on the HA1G and HA1UV, `v1.2.1 (V1.00.07.007)` on the HA2.
Your channels and settings are kept, and CHIRP and the Retevis CPS still recognize the radio.

## What you need

- A Windows, Mac, Linux or ChromeOS computer with **Chrome or Edge** (or Chromium). Firefox,
  Safari and phones do not work, because they have no Web Serial.
- The normal programming cable for your radio.
- The stock firmware for your radio, in exactly the version below. Newer or older versions do
  not work and are refused. Unzip it first.

| Radio | Stock file | Download from |
|---|---|---|
| HA1G | `HA1G_V1.01.14.002_20260422.bin` (V1.01.14.002) | [Ailunce HA1G software page](https://www.ailunce.com/supports-ha1g-software) |
| HA1UV | `HA1UV_V1.01.14.002_20260422.bin` (V1.01.14.002) | [Ailunce HA1UV software page](https://www.ailunce.com/Supports/HA1UV/Software) |
| HA2 | `HA2_appV1.00.07.007_1111.bin` (V1.00.07.007) | [Ailunce HA2 software page](https://www.ailunce.com/Supports/HA2/Software) |

Use the file for your own radio. The files are all different.

## How to flash

1. Back up your codeplug with CHIRP or the Retevis CPS.
2. Open the flasher link above.
3. Choose your radio's stock `.bin` (see the table above). You should see the green ticks:
   stock file confirmed, and the patched file with its name and sha256 (checked against the release).
4. Under **Flash**, keep the newest version (**Tempest v1.2.0** on the HA1G and HA1UV, **Tempest v1.2.1** on the HA2).
5. Click **Select COM port** and choose the cable.
6. Turn the radio off. Hold **PTT + SK1** (HA1G, HA1UV) or **PTT + PF1** (HA2, the LED turns red) while
   turning it on (update mode).
7. Click **Flash Tempest v1.2.0** (HA2: **Flash Tempest v1.2.1**) and wait for "done" (about a minute; the HA2 takes about two).
8. Check Menu → Radio Information.

If something fails, click **Save log**. The radio stays in update mode, so you can just flash again.
The flasher also checks that the radio in update mode is of the kind your stock file is for (HA1G / HA1UV or
HA2) and stops before writing if not.

## Go back to the previous version

If the new version gives you trouble, choose your stock file again and pick the previous version under
**Flash** (marked "previous version, to go back"): **Tempest v1.1.0** on the HA1G and HA1UV, **Tempest v1.2.0**
on the HA2. Then flash as above.

## Return to stock

1. Open the flasher and choose the same stock `.bin` as above.
2. Under **Flash**, pick **Stock (your file as is, return to stock)**.
3. Select the COM port, put the radio in update mode (as above), and click **Flash stock**.

The flasher only re-flashes the verified stock file you chose, exactly as it is. The Retevis / Ailunce firmware update tool works too.

After flashing, the red LED may stay on until you transmit, receive or power cycle. That is the
bootloader, not a fault.

**Offline:** download this repository (Code → Download ZIP) and open `flasher/index.html` in Chrome or Edge.

## Features

**S-meter / S-Bar.** A signal bar from S1 to S9+40 with a reading such as `S7` or `S9+12`. It shows a
green **RX** badge while receiving. While transmitting, it shows a red bar for the power level,
the battery voltage and a red **TX** badge.

**Band scope.** A row of bars showing activity around your frequency. The middle bar is your channel.
- A long press on `0`, or a key set to **Scope/Waterfall** in Key Function Select, cycles Bars → Waterfall → Off (Bars → Off in the dual and triple views).
- `0` is also the stock squelch key: a long press on `0` also opens the Squelch window, on the main screen in every view, as in stock. Press **Exit** to close it. With the keypad locked, a long press on `0` does nothing.
- Set the width in Menu → Radio Setting → **15 Band Scope**: Off, ±90, ±112.5, ±180, ±225 or ±450 kHz. A tick marks the saved span, and the Step column shows the gap between bars (5 to 25 kHz).
- It is off after a fresh install. Your on/off choice and width are remembered.
- It only sweeps while your channel is quiet. It pauses while you receive, transmit, scan, use Monitor or listen to FM radio.

**Waterfall.** A full-screen spectrum history of the band scope, with the newest sweep on top.
- It is shown in the single-VFO view only.
- **It's a radio first.** When a signal opens the squelch on the frequency you're tuned to, the waterfall (and the scope) stops so you can hear that signal, and starts sweeping again once your channel goes quiet. The channel you're tuned to always comes first.
- **To watch one frequency on the waterfall,** tune your centre frequency off it, outside your receive bandwidth (for example 146.550 to watch 146.520). The radio then isn't receiving on that frequency, so the waterfall keeps sweeping, shows its activity, and the marker locks onto it when it's the strongest signal. To listen, move the marker to it and press **Menu**.
- A red marker locks onto the strongest signal by itself. On a strong signal that stands well above the noise it stays put, and holds for about 6 seconds after the signal ends (about 7 on the HA2); it ignores momentary spikes. Like the scope, it only sees signals while your own squelch is closed.
- **Tuning with the marker** (a VFO in frequency mode): turn the top knob (or press Up/Down) to move the marker by hand. It stays where you put it for about 5 seconds after your last step, then goes back to following the strongest signal. Press **Menu** to tune the VFO to the marker's frequency, whether you moved it there or it locked on by itself.
- Light see-through bars in the live scope strip at the top of the waterfall: one on your tuned frequency (the centre), hidden while the frequency changes (scanning, seeking, tuning) and back about 1.5 seconds after it stops; and one on the red marker while you move it by hand (knob or Up/Down), gone about 5 seconds after your last step. The waterfall history below has no line.
- One thin info line shows your tuned frequency on the left and the marker frequency on the right. While you receive, the tone tag sits between them.
- In the single-VFO view you can also type a frequency and press **Menu**.

**Tone tag.** While you receive, the receiving VFO shows the CTCSS or DCS tone it hears, for example
`CTC 141.3` or `DCS 023N`. The tag is green when the tone matches the channel's RX tone and yellow when
it does not (or when there is no tone). Channels with no RX tone stay green whatever is heard.
- Tones up to 218.1 Hz are decoded. Tones from 225.7 Hz up are not decoded and show "No tone".
- Some DCS codes are twins: an inverted code is exactly the same signal as another normal code (131I = 364N, 245I = 072N). No radio can tell them apart, so Tempest always shows the N form. Either form of a twin opens the squelch, and the tag stays green. Common pairs: 023N = 047I, 025N = 244I, 026N = 464I, 031N = 627I, 032N = 051I, 043N = 445I, 054N = 413I, 065N = 271I, 071N = 306I, 072N = 245I, 073N = 506I, 074N = 174I, 114N = 712I, 115N = 152I, 116N = 754I, 125N = 365I, 131N = 364I, 132N = 546I, 134N = 223I, 143N = 412I, 156N = 653I.

**Themes.** Menu → Radio Setting → **16 Theme**: Stock (blue/white), Dark, or Tactical (dark olive/brown).
The whole screen follows the theme, including the menus. It is saved across power-off, and Stock is the default.

**Display.** Frequencies show 4 decimal places. The S-meter is at the top in every view, and the VFO cards
sit below it and grow to fill the screen while the scope is off. Screens have no left and right borders.
A Tempest logo replaces the factory boot picture (on the HA2 a picture you upload with the CPS is still shown; see
[HA2](#ha2)).

**Soft Key Bar.** Menu → Radio Setting → Key Function → **6 Soft Key Bar**: Show (default) or Hide.
Hide removes the Menu/Exit bar at the bottom of every screen and gives the space to what is above it.
The keys work the same.

**Three VFOs.** Band C is now available.
- `*` selects the next VFO (A → B → C).
- `#` switches the display between single, dual and triple VFO. The dual view always shows A and B.
- Band C appears in Menu → Band Setting, and the channel list shows VFO-A, VFO-B and VFO-C rows.
- In the dual and triple views, the receiving VFO's panel turns green and the transmitting VFO's panel turns red.

**Side Key PTT.** Turn it on in Menu → Radio Setting → Key Function → **4 Side Key PTT** (Off after install).
- Single view: nothing changes. PTT transmits on the selected VFO, and the side keys keep their functions.
- Dual view: PTT transmits on the top VFO and SK1 on the bottom one. SK2 keeps its functions.
- Triple view: PTT transmits on the top VFO, SK1 on the middle one and SK2 on the bottom one.
- A side key used as PTT transmits as soon as you press it, without changing the selected VFO, in channel and frequency mode.
- It also works with the screen dark: the first press transmits and turns the screen on.
- Releasing a side key always ends TX. With the keypad locked, side keys still transmit, like the main PTT.
- Side keys never transmit from a menu or a Tempest settings page, only from the main screen.

**PTT Delay.** Menu → Radio Setting → Key Function → **5 PTT Delay**: Off (default), 100 to 500 ms.
A PTT press shorter than the delay does not transmit, so a brushed key stays quiet. It applies to the
main PTT and to side keys used as PTT.

## Fixes

- **No false DCS tag** (all radios): a carrier without a tone no longer shows a random DCS code; a DCS code is shown
  once it has been read the same way for about 0.3 seconds.
- **Monitor** (HA1G, HA1UV) now opens the squelch on every channel, including tone and reverse channels.
- **Talk Around / Freq Reversal** (HA1G, HA1UV) now shows the correct frequency on screen. Stock showed them swapped.

The HA2 fixes are listed under [HA2](#ha2).

## Keys

| Key | Function |
|---|---|
| Long press `0` | Band scope: Bars → Waterfall → Off |
| Key set to Scope/Waterfall | Band scope: Bars → Waterfall → Off |
| Top knob (waterfall, frequency mode) | Move the marker; **Menu** tunes to it |
| `*` | Next VFO (A → B → C) |
| `#` | Single → dual → triple display (ignored while the waterfall is shown) |
| SK2 long press | Monitor (single and dual views, or with Side Key PTT off) |
| SK1 (Side Key PTT on) | PTT for the 2nd VFO in dual and triple views |
| SK2 (Side Key PTT on) | PTT for the 3rd VFO in the triple view |

## Things to know

- **Boot picture (HA1G, HA1UV):** uploading one with the CPS does nothing on this firmware (the CPS reports success). The radio shows the Tempest logo instead. On the HA2 a picture uploaded with the CPS is shown as on stock (see [HA2](#ha2)).
- **CHIRP and the Scope/Waterfall key:** CHIRP doesn't know this key function and may reset that key to OFF when you upload settings. Set the key again on the radio afterwards.
- With Power Save on, scope bars can read low or jumpy.

## HA2

The HA2 gets the same features. What differs:
- **Update mode:** radio off, hold **PTT + PF1**, turn it on; the LED turns red. A flash takes about two minutes.
- **Menus:** the Tempest settings sit where the HA2's own menus put them: Band Scope and Theme in Radio Setting,
  Side Key PTT and PTT Delay in Radio Setting → SideKey Setting. Menu numbers differ from the HA1G.
- **Side keys:** the HA2's side key sends the stock Prog PTT; with Side Key PTT on it keys the other VFO as above.
- **PTT Delay** also covers the main PTT with Side Key PTT off. Bluetooth PTT accessories keep working with PTT Delay on.
- **Battery Display = Voltage** shows the voltage (for example `7.6V`) inside the battery box in the status bar;
  **Battery Display = Icon** shows the battery symbol as on stock, without the box.
- **Main screen:** in the single and dual views the indicators (talk around, reverse, CTC/DCS, offset, VOX, power,
  W/N, channel) sit at the same places as on the HA1G / HA1UV, with CTC/DCS on the top row; the zone name is shown
  in a small font and the channel label reads `CH-29`. The HA2 keeps its own fonts for names and frequencies.
- **Triple view:** the cards are laid out as on the HA1G / HA1UV, in a rounded small font of their own (also used for
  the tone tag, the meter labels and the battery voltage).
- **Boot screen:** the Tempest logo replaces the factory picture; a boot picture you upload with the CPS is shown as
  on stock.
- **Radio Information** shows `Tempest v1.2.1`; the boot screen `v1.2.1 (V1.00.07.007)`.
- **Return to stock** works the same; the stock file is `HA2_appV1.00.07.007_1111.bin`.

HA2 fixes:
- **Shorter squelch tail:** with Tail Elimination on, the receiver no longer waits for a tail code after the signal
  ends, so the squelch closes quickly instead of playing a burst of noise.
- **TX tone tag with reverse:** with reverse on, the transmitting card's tag shows the tone the radio actually sends
  (the channel's RX tone).
- **TX power bar** (v1.2.1): while you transmit, the bar shows the power level set for the channel or VFO. In
  v1.2.0 it showed Low at every setting; that was the display only, the radio always transmitted at the set power.

## Source code

The source for each radio, with a script that rebuilds the release from your stock file, is in
[ha1g/src](https://github.com/Tempitor/Tempest/tree/main/ha1g/src) (HA1G),
[ha1uv/src](https://github.com/Tempitor/Tempest/tree/main/ha1uv/src) (HA1UV) and
[ha2/src](https://github.com/Tempitor/Tempest/tree/main/ha2/src) (HA2).

## Use at your own risk

This is an unofficial modification, not supported by Retevis or Ailunce, and it may void your
warranty. Flashing always carries some risk. Transmit only within your license and local rules.
