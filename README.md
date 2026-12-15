<p align="center">
  <img src="docs/img/tempest_logo.png" alt="Tempest boot logo: spectrum bars over the word TEMPEST" width="400">
</p>

<h1 align="center">Tempest</h1>

<p align="center"><b>Firmware modifications for popular handheld radios.</b><br>
S-meter / S-Bar, band scope, waterfall, a third VFO, themes and more, flashed straight from your browser.</p>

<p align="center"><a href="https://tempitor.github.io/Tempest/flasher/"><b>Open the flasher</b></a> · <a href="https://github.com/Tempitor/Tempest/blob/main/MANUAL.md">Manual (HA1G, HA1UV and HA2)</a></p>

Each mod is applied in your browser to the radio's **stock firmware file, which you download
from the manufacturer**. This repository contains no manufacturer firmware.

| Radio | Current release | Flasher | Guide | Video |
|---|---|---|---|---|
| Retevis / Ailunce HA1G | HA1G v1.2.0 | [Open the flasher](https://tempitor.github.io/Tempest/flasher/) | [Manual](https://github.com/Tempitor/Tempest/blob/main/MANUAL.md) | [Watch on YouTube](https://youtu.be/S8D3sTKIlws) |
| Retevis / Ailunce HA1UV | HA1UV v1.2.0 | [Open the flasher](https://tempitor.github.io/Tempest/flasher/) | [Manual](https://github.com/Tempitor/Tempest/blob/main/MANUAL.md) | [Watch on YouTube](https://youtu.be/i2Z6U9sdKzE) |
| Retevis / Ailunce HA2 | HA2 v1.2.1 | [Open the flasher](https://tempitor.github.io/Tempest/flasher/) | [Manual](https://github.com/Tempitor/Tempest/blob/main/MANUAL.md#ha2) | |

You need Chrome or Edge on a computer (Web Serial) and the radio's programming cable.

**Versions.** Each radio has its own release line, tagged like `ha1g-v1.0.0`: the major number
changes with a new stock base firmware or a breaking change, the minor number with new features,
and the patch number with fixes only. The radio's Radio Information screen shows the release
(for example `Tempest v1.2.0`), the same version as the release you flashed. Each radio's version
moves on its own: a fix for one radio raises only that radio's version (HA2 v1.2.1 while the HA1G
and HA1UV stay on v1.2.0). The flasher can also put the previous release back.

## Features (HA1G, HA1UV and HA2)

The pictures are from the HA1G. The HA1UV and HA2 have the same features.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/img/ha1g_single.png" alt="Single VFO with S-meter / S-Bar and band scope" width="100%"><br>
<b>S-meter / S-Bar and band scope.</b> A signal bar from S1 to S9+40 with a reading such as <code>S6.3</code>, and a row of bars showing activity around your frequency. The scope only sweeps while your channel is quiet.</td>
<td width="50%" valign="top"><img src="docs/img/ha1g_waterfall.png" alt="Waterfall view with marker and tone tag" width="100%"><br>
<b>Waterfall.</b> A scrolling spectrum history with a marker that follows the strongest signal. The top line shows your frequency, the tone you receive and the marker frequency. In frequency mode, the knob moves the marker and <b>Menu</b> tunes to it. A long press on <code>0</code> cycles Bars, Waterfall and Off.</td>
</tr>
<tr>
<td valign="top"><img src="docs/img/ha1g_dual_rx.png" alt="Dual VFO view, receiving VFO in green" width="100%"><br>
<b>Dual and triple VFO.</b> Band C is added, and <code>#</code> switches between single, dual and triple views. The VFO cards sit below the S-meter and fill the screen. The receiving VFO's card turns green.</td>
<td valign="top"><img src="docs/img/ha1g_triple_tx.png" alt="Triple VFO view, transmitting VFO in red" width="100%"><br>
<b>Side Key PTT.</b> In the dual and triple views, the side keys can transmit on the other VFOs without changing your selection. The transmitting card turns red and the meter shows power and battery.</td>
</tr>
<tr>
<td valign="top"><img src="docs/img/ha1g_tone_tag.png" alt="Dual VFO view with a yellow tone tag on the receiving VFO" width="100%"><br>
<b>Tone tag.</b> While you receive, the VFO shows the CTCSS or DCS tone it hears. The tag is green when it matches the channel's RX tone and yellow when it does not.</td>
<td valign="top"><img src="docs/img/ha1g_ptt_delay.png" alt="PTT Delay settings page" width="100%"><br>
<b>PTT Delay.</b> Radio Setting → Key Function → PTT Delay, from 100 to 500 ms. A brushed PTT key does not transmit.</td>
</tr>
<tr>
<td valign="top"><img src="docs/img/ha1g_soft_key_bar.png" alt="Dual VFO view with the soft key bar hidden" width="100%"><br>
<b>Soft Key Bar.</b> Radio Setting → Key Function → Soft Key Bar can hide the Menu/Exit bar and give the space to the VFO cards. The keys work the same.</td>
<td valign="top"><img src="docs/img/ha1g_vfo_rows.png" alt="Channel list with VFO-A, VFO-B and VFO-C rows" width="100%"><br>
<b>VFO rows.</b> The channel list shows VFO-A, VFO-B and VFO-C rows.</td>
</tr>
<tr>
<td valign="top"><img src="docs/img/ha1g_band_scope_page.png" alt="Band Scope settings page" width="100%"><br>
<b>Scope width.</b> Choose ±90 to ±450 kHz in Radio Setting → Band Scope. The page shows the step between bars, and your choice is remembered.</td>
<td valign="top"><img src="docs/img/ha1g_theme_page.png" alt="Theme page in the Dark theme" width="100%"><br>
<b>Themes.</b> Radio Setting → Theme picks Stock, Dark or Tactical. Your choice is saved across power-off. The radio also boots with the Tempest logo shown at the top of this page.</td>
</tr>
</table>

<p><img src="docs/img/ha1g_themes.png" alt="The same dual VFO screen in Stock, Dark and Tactical themes" width="100%"></p>

**Themes.** Stock, Dark and Tactical (shown left to right). The whole screen follows the theme,
including the stock menus. Choose it in Radio Setting → Theme.

**Fixes.** No more false DCS tags on a carrier without a tone. On the HA1G and HA1UV, Monitor opens the
squelch on every channel and Talk Around / Freq Reversal show the right frequency; on the HA2 the squelch
tail is shorter with Tail Elimination on. Your channels and settings are kept, and CHIRP and the Retevis CPS still
recognize the radio. The [manual](https://github.com/Tempitor/Tempest/blob/main/MANUAL.md) has the full list, keys and flashing steps.

<sub>Screens are renderings of the 160×128 display using the radio's own fonts and the firmware's
theme colors, with test data. They are not photos of a live radio.</sub>

Use at your own risk: these are unofficial modifications, not supported by the radio makers,
and may void your warranty. Transmit only within your license and local rules.

## License

Tempest is free software, licensed under the **GNU General Public License v3.0 or later**
([LICENSE](LICENSE)). You can use, study, share and change it, and if you share a changed
version you must share its source under the same license.

**Source code:** the HA1G source, with a script that rebuilds the release from your stock file, is
in [ha1g/src](https://github.com/Tempitor/Tempest/tree/main/ha1g/src).

**Other licensing:** the author also offers Tempest under separate terms, for example to radio
manufacturers who want to build it into their products. To ask, open an issue or contact
[@Tempitor](https://github.com/Tempitor).

Want to contribute? See [CONTRIBUTING.md](CONTRIBUTING.md). Contributions need a sign-off that
keeps this dual licensing possible.

This repository contains no manufacturer firmware. Tempest is not affiliated with or endorsed by
Retevis, Ailunce or any radio maker. See [NOTICE](NOTICE).

## Support Tempest

Tempest is free and will stay free. If you find it useful and want to help, you can support
development on [Patreon](https://www.patreon.com/17195448/join). It is completely optional.
