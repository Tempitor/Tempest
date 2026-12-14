# Tempest HA2 source code

This folder is the complete source of **Tempest HA2 v1.2.0**: the add-on code that runs on the
radio, and the scripts that hook it into the stock firmware. It builds the exact file the
[web flasher](https://tempitor.github.io/Tempest/flasher/) produces, byte for byte.

There is no manufacturer firmware here. You supply your own stock file, the same one the flasher asks for:
**`HA2_appV1.00.07.007_1111.bin`** (V1.00.07.007) from the
[Ailunce HA2 software page](https://www.ailunce.com/Supports/HA2/Software). Every script checks the sha256 of its
input and refuses anything else.

## Build

You need Linux, macOS or WSL with:

- Python 3.9 or newer, and `pip install keystone-engine capstone unicorn pillow`
- clang, ld.lld, llvm-objcopy and llvm-nm from **LLVM 18** (on Debian/Ubuntu `apt install clang-18 lld-18 llvm-18`;
  the scripts look in `/usr/lib/llvm-18/bin` and Homebrew's `llvm@18` themselves). Another LLVM version can give a
  different file.

Then:

```sh
cd ha2/src
./build.sh /path/to/HA2_appV1.00.07.007_1111.bin          # writes out/HA2_appV1.00.07.007_Tempest-v1.2.0.bin
./build.sh /path/to/HA2_appV1.00.07.007_1111.bin out --test   # also runs the emulator checks
```

The script compiles the add-on, patches your stock file and stops unless the result has the released sha256
`cbedfdf2576da97b5d9f35f7ff4fdbc0c038c3d810869713568a210043e4aac1`. With `--test` it also runs `tools/verify_ha2.py`, which executes the patched code in the Unicorn
CPU emulator.

The built `.bin` contains Retevis firmware, so keep it to yourself; share the source or a patch instead. To flash
it, use the web flasher on the stock file (it builds the same image), with the radio in update mode (radio off,
hold PTT + PF1, power on: the LED turns red).

## How it fits together

| Files | What it does |
|---|---|
| `addon/tempest.c`, `addon/meter.c`, `link.ld`, `make_addon.sh` | The add-on: S-meter, band scope, waterfall, 3-VFO screens, tone tag, Side Key PTT, PTT Delay, Band Scope, Theme and Soft Key Bar pages, themes, boot logo. Placed after the end of the stock image |
| `common/` | Code shared with Tempest HA1G and HA1UV (sweep, waterfall marker, themes, drawing, tone decode, keys), included by `tempest.c` |
| `ha2_stock.h` | The stock firmware's functions and RAM the add-on calls (addresses only) |
| `tools/build_ha2.py` (with `build_m01.py`, `build_m04.py`) | Appends the compiled add-on and points the stock code at it; version text `Tempest v1.2.0` |
| `tools/gen_logo.py` | The boot logo tables (`addon/logo_data.h`) |
| `tools/verify_ha2.py` | Emulator checks |
| `tools/ha2_patch.py` | Makes the patch file the web flasher uses (only the bytes Tempest changes or adds), and applies one |

Each patch script lists its patch sites and checks the original bytes at every site before writing, so a wrong input
file fails loudly.

## Making changes

Edit the add-on (or a patch script) and run `build.sh` with your own label, e.g. `TEMPEST_REV=D100 ./build.sh ...`
(a test build: Radio Information shows "V 1.00.07 D100"). To share your build, make a patch for it:

```sh
python3 tools/ha2_patch.py make STOCK.bin MY_BUILD.bin --name MYBUILD -o MYBUILD.ha2patch.json
python3 tools/ha2_patch.py apply STOCK.bin MYBUILD.ha2patch.json OUT.bin
```

If you share a changed version, the GPL asks you to share its source too. Contributions are welcome,
see [CONTRIBUTING.md](https://github.com/Tempitor/Tempest/blob/main/CONTRIBUTING.md).

## License

GPL-3.0-or-later, copyright Tempitor. See
[LICENSE](https://github.com/Tempitor/Tempest/blob/main/LICENSE) and
[NOTICE](https://github.com/Tempitor/Tempest/blob/main/NOTICE).
