# Tempest HA1UV source code

This folder is the complete source of **Tempest HA1UV v1.2.0** (the HA1UV port of Tempest HA1G v1.2.0): the add-on code that
runs on the radio, and the scripts that hook it into the stock firmware. It builds the exact file the
[web flasher](https://tempitor.github.io/Tempest/flasher/) produces, byte for byte.

There is no manufacturer firmware here. You supply your own stock file, the same one the flasher
asks for: **`HA1UV_V1.01.14.002_20260422.bin`** (V1.01.14.002) from the
[Ailunce HA1UV software page](https://www.ailunce.com/Supports/HA1UV/Software). Every script checks the
sha256 of its input and refuses anything else.

## Build

You need Linux, macOS or WSL with:

- Python 3.9 or newer, and `pip install keystone-engine pillow capstone unicorn`
- clang, ld.lld and llvm-objcopy (LLVM 14 or newer; on Debian/Ubuntu `apt install clang lld llvm`)

Then:

```sh
cd ha1uv/src
./build.sh /path/to/HA1UV_V1.01.14.002_20260422.bin          # writes out/HA1UV_V1.01.14.002_Tempest-v1.2.0.bin
./build.sh /path/to/HA1UV_V1.01.14.002_20260422.bin out --test   # also runs the emulator checks
```

The script checks the stock file, builds each stage, and stops unless the result has the released
sha256 `bc8d541c4d9a2d9886a3101367d73379867b5cafb4d344c37f46b5c36b340fa5`. With `--test` it also runs
the checks in `verify_*.py`, which execute the patched code in the Unicorn CPU emulator (about a minute).

The built `.bin` contains Retevis firmware, so keep it to yourself; share the source or a patch instead.
To flash it, use the web flasher on the stock file (it builds the same image), or any YMODEM tool
with the radio in update mode (hold PTT + SK1 at power on).

Code shared with the Tempest HA2 port (sweep, waterfall marker, themes, drawing, tone decode, keys) is in `common/`, included by `scope.c`.

## How it fits together

| Stage | Files | What it does |
|---|---|---|
| 1 | `tools/build_mon.py` | Monitor opens the squelch on every channel (hook in the RX status poll) |
| 1 | `tools/build_tafr.py` | Talk Around / Freq Reversal show the right frequency (display only) |
| 2 | `tools/vfo3/scope/scope.c`, `glue.S`, `link.ld`, `make_cave_clang.sh` | The add-on: S-meter, band scope, waterfall, 3-VFO screens, Side Key PTT, PTT Delay, Soft Key Bar, live tone tag, Band Scope and Theme pages, themes. Compiled for address 0x73364, after the end of the stock image |
| 3 | `tools/vfo3/scope/build_scope.py` | Appends the compiled add-on and points the stock code at it (radio tick, key handling, main screen, menus) |
| 4 | `tools/vfo3/build_vfo3.py` | Turns on the stock but disabled third VFO (Band C), 4-decimal frequencies, VFO C audio fix, V3 row in the channel list, version string (`Tempest v1.2.0`) |
| 5 | `tools/vfo3/logo/build_logo.py`, `logo.c` | Draws the Tempest boot logo in place of the boot picture and blocks CPS boot-picture uploads into that area. The logo shapes come from `tools/vfo3/mock_bootlogo.py` |
| 6 | `tools/vfo3/uv_vfo_count.py` | HA1UV only: sets the VFO count to 3 on an HA1UV radio too (the stage 4 patch only runs when the radio's stored model is HA1G), so the 3-VFO view and Band C work. Radio Information shows `Tempest v1.2.0` (set in stage 4) and the boot logo `v1.2.0 (stock V1.01.14.002)` (stage 5), as on the HA1G |
| | `tools/ha1g_patch.py` | Makes the patch file the web flasher uses (only the bytes Tempest changes or adds), and applies one |

Each patch script lists its patch sites and explains the stock behaviour it changes in its header.
Before writing, it checks a few original bytes at every site, so a wrong input file fails loudly.

`tools/vfo3/font.py` reads the radio's own font tables from your stock file (`HA1UV_IMG`, set by
`build.sh`), so the logo can measure text.

## How it differs from the HA1G source

The HA1G and HA1UV V1.01.14.002 firmwares are the same code apart from one model-specific function
at 0x2bbe0 and a few per-model defaults. Everything after that function sits 16 bytes higher in the
HA1UV, so every flash address in 0x2bbe0-0x73000 used here is the HA1G one plus 0x10, and the add-on
is compiled for 0x73364 instead of 0x73350. Stage 6 is the only HA1UV-only patch.

## Making changes

Edit `scope.c` (or a patch script), then run the stages by hand in the order above; `build.sh`
shows the exact commands. `build.sh` itself stops at the end because a changed build no longer
matches the release hash, which is expected. To share your build, make a patch for it:

```sh
python3 tools/ha1g_patch.py make STOCK.bin MY_BUILD.bin --name MYBUILD -o MYBUILD.ha1gpatch.json
python3 tools/ha1g_patch.py apply STOCK.bin MYBUILD.ha1gpatch.json OUT.bin
```

If you share a changed version, the GPL asks you to share its source too. Contributions are welcome,
see [CONTRIBUTING.md](https://github.com/Tempitor/Tempest/blob/main/CONTRIBUTING.md).

## License

GPL-3.0-or-later, copyright Tempitor. See
[LICENSE](https://github.com/Tempitor/Tempest/blob/main/LICENSE) and
[NOTICE](https://github.com/Tempitor/Tempest/blob/main/NOTICE).
