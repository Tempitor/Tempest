# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""Verify Low Power Disp (display stays off on RX/TX) by CPU emulation of the stock backlight code.
usage: verify_screenoff.py STOCK.bin [MOD.bin]

The stock firmware turns the backlight on from two places only (every other bkCtrl caller is boot,
CPS cable mode, the Power OFF dialog or the brightness menu):
  - backlight tick 0x362e8..0x363e2: when sysEvent (radio+0x0d) is not idle it turns the light on
    ([BL_RX] path, 0x3635a) and reloads the timeout; when idle it counts bkTime (radio+0x158) down
    and turns the light off at the end ([BL_TIMER] path).  TX sets sysEvent 1 (0x3bd34), RX 2/3/4
    (0x3890e..0x389b0).
  - input event handler, event type 1 (keys and knob) 0x3606e..0x36096: turns the light on if off.
bkCtrl is 0xe52c (radio+0x8c vtable, entry +0x14); it keeps radio+8 bit 7 = light on.  The real
bkCtrl runs here, with its two hardware calls (0xc1ae on/off, 0xca88 PWM level) stubbed.

Without MOD.bin it checks the stock behaviour the patch relies on.  With MOD.bin it also runs every
scenario with Low Power Disp off (must match stock) and on (RX/TX must not wake, everything else must),
then runs the add-on's even-tick sweep (scope_tick_even) on a quiet channel and counts retunes: the scope
must keep sweeping while the display is lit, and stop while it is dark with Low Power Disp on.
"""
import sys,struct
from unicorn import *
from unicorn.arm_const import *
BASE=0x4000
RADIO=0x20020000; SETTINGS=0x20021000; SP=0x2002f000; RET=0x11110
OFF_FLAG,OFF_EVT,OFF_RF,OFF_22,OFF_BK=0x08,0x0d,0x1b,0x22,0x158
BRIGHT=0xA0                      # settings+0x55: brightness 10 in the high nibble
RELOAD=300                       # what the stubbed bkTime reload (0x35cf4) returns
TICK=(0x362e8,(0x363e2,)); KEY=(0x3606e,(0x36096,0x360a8))   # start, stop addresses (0x360a8 = key handled, no turn-on)
KEY12=(0x3602a,(0x36096,0x360a8))   # key event from the code test: raw 0x12 (PTT) has its own turn-on at 0x36032

def emu(img):
    mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    mu.mem_map(0,0x80000); mu.mem_write(BASE,img)
    mu.mem_map(0x1fff0000,0x40000)
    return mu

def run(img,span,light,evt=0,rf=0,f22=0,bk=0,key=None,setup=None):
    """Run one pass of a code span; return (bkCtrl levels called, light after, bkTime after)."""
    mu=emu(img); calls=[]
    mu.mem_write(RADIO,bytes(0x200)); mu.mem_write(SETTINGS,bytes(0x100))
    mu.mem_write(RADIO+OFF_FLAG,bytes([0x80 if light else 0]))
    mu.mem_write(RADIO+OFF_EVT,bytes([evt])); mu.mem_write(RADIO+OFF_RF,bytes([rf]))
    mu.mem_write(RADIO+OFF_22,bytes([f22])); mu.mem_write(RADIO+OFF_BK,struct.pack('<I',bk))
    mu.mem_write(RADIO+0x28,struct.pack('<I',SETTINGS)); mu.mem_write(SETTINGS+0x55,bytes([BRIGHT]))
    mu.mem_write(RADIO+0x8c,struct.pack('<I',0x59b58+0x98))   # stock vtable (set at 0xe926)
    if key is not None:                                         # input event at sp+0x10: [0] type 1, [1] code, [4] event
        mu.mem_write(SP+0x10,struct.pack('<BBHI',1,key[0],0,key[1]))
    if setup: setup(mu)
    def ret(uc,r0=None):
        if r0 is not None: uc.reg_write(UC_ARM_REG_R0,r0)
        uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
    def hook(uc,addr,size,ud):
        if addr==0xe52c: calls.append(uc.reg_read(UC_ARM_REG_R1))     # bkCtrl entry: record, run it
        elif addr in (0x932c,0xc1ae,0xca88): ret(uc,0)               # printf, backlight hardware
        elif addr==0x35cf4: ret(uc,RELOAD)                           # bkTime reload
        elif addr in (0x151c6,0x157ba): ret(uc,0)                    # UI state query / UI message post
    hs=[mu.hook_add(UC_HOOK_CODE,hook,begin=a,end=a) for a in (0xe52c,0x932c,0xc1ae,0xca88,0x35cf4,0x151c6,0x157ba)]
    hs+=[mu.hook_add(UC_HOOK_CODE,lambda uc,a,s,u: uc.emu_stop(),begin=e,end=e) for e in span[1][1:]]
    for r,v in ((UC_ARM_REG_R4,RADIO),(UC_ARM_REG_R7,1),(UC_ARM_REG_SB,0),(UC_ARM_REG_SP,SP),
                (UC_ARM_REG_R6,0x2002e000),(UC_ARM_REG_R8,0x2002e100),(UC_ARM_REG_LR,RET|1)):
        mu.reg_write(r,v)
    mu.emu_start(span[0]|1,span[1][0],count=5000)
    pc=mu.reg_read(UC_ARM_REG_PC)
    assert pc in span[1],f'emulation stopped at {pc:#x}, expected one of {[hex(e) for e in span[1]]}'
    for h in hs: mu.hook_del(h)
    return calls, bool(mu.mem_read(RADIO+OFF_FLAG,1)[0]&0x80), struct.unpack('<I',mu.mem_read(RADIO+OFF_BK,4))[0]

# name, span, kwargs, light on after: stock, Low Power Disp on
SCEN=[
 ('idle, light on, timeout ends',      TICK,dict(light=1,evt=0,bk=1),      False,False),
 ('idle, light off',                   TICK,dict(light=0,evt=0,bk=0),      False,False),
 ('TX  (sysEvent 1), light off',       TICK,dict(light=0,evt=1),           True, False),
 ('RX  (sysEvent 2), light off',       TICK,dict(light=0,evt=2),           True, False),
 ('RX  (sysEvent 3), light off',       TICK,dict(light=0,evt=3),           True, False),
 ('RX  (sysEvent 4), light off',       TICK,dict(light=0,evt=4),           True, False),
 ('other event (sysEvent 5), off',     TICK,dict(light=0,evt=5),           True, True),
 ('RX  (sysEvent 2), light on',        TICK,dict(light=1,evt=2,bk=50),     True, True),
 ('RX  light on, timeout ends',        TICK,dict(light=1,evt=2,bk=1),      True, False),
 ('TX  light on, timeout ends',        TICK,dict(light=1,evt=1,bk=1),      True, False),
 ('key (Up), light off',               KEY, dict(light=0,key=(0x07,1)),    True, True),
 ('knob, light off',                   KEY, dict(light=0,key=(0x09,5)),    True, True),
 ('PTT down (0xc), light off',         KEY, dict(light=0,key=(0x0c,1)),    True, False),
 ('PTT release (0xc), light off',      KEY, dict(light=0,key=(0x0c,3)),    True, False),
 ('PTT down (0xc), light on',          KEY, dict(light=1,key=(0x0c,1)),    True, True),
 ('PTT raw 0x12 down, light off',       KEY12,dict(light=0,key=(0x12,1)),   True, False),
 ('PTT raw 0x12 release, light off',    KEY12,dict(light=0,key=(0x12,3)),   True, False),
 ('PTT raw 0x12, light on',             KEY12,dict(light=1,key=(0x12,1)),   True, True),
 ('key (Up) via code test, light off',  KEY12,dict(light=0,key=(0x07,1)),   True, True),
]

def report(img,label,setup=None):
    out=[]
    print(f'--- {label} ---')
    for name,span,kw,_,_ in SCEN:
        calls,light,bk=run(img,span,setup=setup,**kw)
        out.append(light)
        print(f'  {name:34} bkCtrl{calls!s:8} light={"ON " if light else "off"} bkTime={bk}')
    return out

ok=True
def check(t,c):
    global ok; ok&=c; print(f'  {"OK  " if c else "FAIL"} {t}')

stock=open(sys.argv[1],'rb').read()
s=report(stock,'stock')
for (name,_,_,exp,_),got in zip(SCEN,s): check(f'stock: {name.strip()} -> light {"on" if exp else "off"}',got==exp)
# rf states that the stock [BL_RX] path skips (it reloads the timeout but leaves the light alone)
skip=[rf for rf in range(8) if not run(stock,TICK,light=0,evt=1,rf=rf)[1]]
print(f'  stock [BL_RX] path leaves the light off for rf in {skip}')
check('stock: rf skip set is {1,5,6,7} (0x36360..0x36370)',skip==[1,5,6,7])

if len(sys.argv)>2:
    mod=open(sys.argv[2],'rb').read()
    import os
    sym={l.split()[0]:int(l.split()[1],16) for l in open(os.path.join(os.path.dirname(__file__),'vfo3/scope/scope_cave.sym'))}
    # lpd_on[] in the add-on: S->lpd, S->magic, magic value, then S fields used by the sweep test
    flag,magic_at,magic,a_hw,a_home,a_center,a_quiet,a_off,a_mdue=struct.unpack_from('<9I',mod,sym['lpd_on']-BASE)
    def lpd(v): return lambda mu: (mu.mem_write(magic_at,struct.pack('<I',magic)), mu.mem_write(flag,bytes([v])))
    off=report(mod,'mod, Low Power Disp = Off',lpd(0))
    on =report(mod,'mod, Low Power Disp = On', lpd(1))
    check('Low Power Disp = Off behaves exactly like stock',off==s)
    c,_,bk=run(mod,TICK,light=1,evt=2,bk=50,setup=lpd(1))
    check('Low Power Disp = On: RX with the display lit does not reload the timeout (it keeps counting)',bk==50)
    for (name,_,_,_,want),got in zip(SCEN,on):
        check(f'Low Power Disp = On: {name.strip()} -> light {"on" if want else "off"}',got==want)

    # ---- scope pause: one even-tick sweep on a quiet channel, count bk_setfreq calls ----
    def sweep(lpd_v,light):
        mu=emu(mod); n=[0]
        mu.mem_map(0xe000e000,0x1000)
        mu.mem_write(0xe000e014,struct.pack('<I',0xffffff))        # SysTick LOAD
        tickv=[0xffffff]
        def systick(uc,acc,addr,size,val,ud):                        # SysTick VAL counts down on every read
            tickv[0]=(tickv[0]-5000)&0xffffff; uc.mem_write(0xe000e018,struct.pack('<I',tickv[0]))
        mu.hook_add(UC_HOOK_MEM_READ,systick,begin=0xe000e018,end=0xe000e01b)
        mu.mem_write(RADIO,bytes(0x200))
        mu.mem_write(RADIO+0x0c,b'\2')                              # sysStatus 2 = standby
        mu.mem_write(RADIO+OFF_FLAG,bytes([0x80 if light else 0]))
        mu.mem_write(0x1fff9260,bytes(0x20))                         # RXDRV: squelch closed
        mu.mem_write(0x1fffaacc,b'\1')                              # one VFO shown
        mu.mem_write(magic_at,struct.pack('<I',magic)); mu.mem_write(flag,bytes([lpd_v]))
        for a,v in ((a_hw,1),(a_home,145000000),(a_center,145000000),(a_quiet,10)): mu.mem_write(a,struct.pack('<I',v))
        mu.mem_write(a_off,b'\0'); mu.mem_write(a_mdue,b'\0')
        def hook(uc,addr,size,ud):
            if addr==0x9fda: n[0]+=1
            uc.reg_write(UC_ARM_REG_R0,0); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
        for a in (0x9fda,0x96bc,0x9716): mu.hook_add(UC_HOOK_CODE,hook,begin=a,end=a)
        mu.reg_write(UC_ARM_REG_R0,RADIO); mu.reg_write(UC_ARM_REG_SP,SP); mu.reg_write(UC_ARM_REG_LR,RET|1)
        mu.emu_start(sym['scope_tick_even']|1,RET,count=2000000)
        return n[0]
    print('--- mod, scope sweep on a quiet channel (retunes in one even tick) ---')
    r_lit_on, r_dark_on, r_dark_off = sweep(1,True), sweep(1,False), sweep(0,False)
    print(f'  display lit,  Low Power Disp On : {r_lit_on}')
    print(f'  display dark, Low Power Disp On : {r_dark_on}')
    print(f'  display dark, Low Power Disp Off: {r_dark_off}')
    check('scope sweeps while the display is lit',r_lit_on>0)
    check('scope stops while the display is dark with Low Power Disp on',r_dark_on==0)
    check('Low Power Disp off: scope sweeps with the display dark (unchanged)',r_dark_off>0)

print(); print('RESULT:','ALL CHECKS PASS' if ok else 'FAILURES PRESENT')
sys.exit(0 if ok else 1)
