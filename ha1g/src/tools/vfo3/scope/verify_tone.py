# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""D057 checks (Unicorn): live CTCSS/DCS decode while receiving, common/tone.c (the HA2 D031-D035 decoder:
REG_68 / REG_69+6A read separately, ms timing, 600 ms squelch gaps, "No tone" after 1.5 s), on the HA1G.
usage: verify_tone.py IMG.bin   (stock helpers 0xb39e / 0x35488 / 0x3546c run for real; BK4819 registers faked)"""
import sys,struct
from unicorn import *
from unicorn.arm_const import *
img=open(sys.argv[1],'rb').read(); B=0x4000
SYM={k:int(v,16) for k,v in (l.split() for l in open(__file__.replace('verify_tone.py','scope_cave.sym')))}
S=0x2001B000; STOP=0x7fff0; SP0=0x2001a000
# st_t offsets (scope.c, D057)
O=dict(rx=156,layout=138,txon=141,hdlg=148,hw_meter=12,hw_wf=208,rxslot=179,hlcol=203,hw_tag=236,tn_slot=240,tag_slot=241,
       tag_sig=242,tn_kind=224,tn_scan=225,tn_none=226,tn_val=228,tn_rxval=230,tn_save=232,tn_stock=234,tn_warn=245,tn_dcs=246,
       tn_rxtone=247,tn_on=500,tn_t0=504,tn_hold=508,tn_gap=512,tn_hz=516,tn_ts=520,tn_aw=524)
ok=True
def check(n,c):
    global ok; ok&=bool(c); print(f'  {"OK  " if c else "FAIL"} {n}')
mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB); mu.mem_map(0,0x80000); mu.mem_write(B,img); mu.mem_map(0x1fff8000,0x38000)
mu.mem_map(0xE000E000,0x1000)
# RTOS tick = 1 ms: SysTick on the core clock (CTRL bit 2), SYSCLK 200 MHz, LOAD 199999
mu.mem_write(0x1fff925c,struct.pack('<I',200000000)); mu.mem_write(0xE000E010,struct.pack('<I',7)); mu.mem_write(0xE000E014,struct.pack('<I',199999))
NOW=[1000]
def setnow(): mu.mem_write(0x1fff94a0,struct.pack('<I',NOW[0]))
RAD=0x20004100; REC=0x20004400          # radio struct (ctx): +0x144 -> the receiving channel record
REG={}; W=[]
def ret(uc,v=None):
    if v is not None: uc.reg_write(UC_ARM_REG_R0,v&0xffffffff)
    uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
def h_w(uc,a,s,u): r=uc.reg_read(UC_ARM_REG_R0); v=uc.reg_read(UC_ARM_REG_R1)&0xffff; REG[r]=v; W.append((r,v)); ret(uc)
def h_r(uc,a,s,u): ret(uc,REG.get(uc.reg_read(UC_ARM_REG_R0),0))
mu.hook_add(UC_HOOK_CODE,h_w,begin=0x96bc,end=0x96bc); mu.hook_add(UC_HOOK_CODE,h_r,begin=0x9716,end=0x9716)
def run(fn,args=()):
    for i,a in enumerate(args): mu.reg_write(UC_ARM_REG_R0+i,a)
    mu.reg_write(UC_ARM_REG_SP,SP0); mu.reg_write(UC_ARM_REG_LR,STOP|1); mu.emu_start(fn|1,STOP,count=200000)
    return mu.reg_read(UC_ARM_REG_R0)
def g8(k): return mu.mem_read(S+O[k],1)[0]
def g16(k): return struct.unpack('<H',mu.mem_read(S+O[k],2))[0]
def g32(k): return struct.unpack('<I',mu.mem_read(S+O[k],4))[0]
def s32(k,v): mu.mem_write(S+O[k],struct.pack('<I',v))
def s8(k,v): mu.mem_write(S+O[k],bytes([v]))
def label():
    buf=0x20003000; mu.mem_write(buf,bytes(32)); n=run(SYM['tone_label'],(buf,))
    return bytes(mu.mem_read(buf,32)).split(b'\0')[0].decode() if n else None
cfg=SYM['CFG']; base=struct.unpack_from('<22I',img,cfg-B)
check('CFG: tone_decode on, tone_diag off (raw readout dropped with the panel tag)',struct.unpack_from('<II',img,cfg-B+88)==(1,0))
run(SYM['hf_hook'],(145000000,))          # st_init
mu.mem_write(RAD+0x144,struct.pack('<I',REC)); mu.mem_write(REC,bytes(0x28))
def rec(t,v): mu.mem_write(REC+0x18,bytes([(t<<6)|((v>>8)&0xf),v&0xff]))
TICK=40                                  # ms per call (the HA1 radio tick runs tone_tick on odd ticks, ~40 ms)
def tk(n=1,rx=None,tx=0):
    for _ in range(n):
        NOW[0]+=TICK; setnow()
        if rx is not None: s8('rx',rx)
        run(SYM['tone_tick'],(RAD,tx,g8('rx') if not tx else 0))
def ms(t,rx=None):                       # let t ms pass in ticks
    tk(-(-t//TICK),rx)
def ctc(hz10): return round(hz10*10000/4843)
dtab=struct.unpack_from('<105H',img,0x67938-B)
def dcsreg(code,inv=False):
    idx=dtab.index(code); w=run(0x3546c,(3 if inv else 2,idx))&0xffffff; return {0x68:0x8000,0x69:(w>>12)&0xfff,0x6a:w&0xfff}
def squelch_close():                     # squelch shut past the 600 ms gap and the 3 s label hold
    ms(700,rx=0); ms(3100,rx=0)
setnow()
print('--- 1. squelch open on a no-tone channel: REG_51 goes to scan mode ---')
rec(0,0); REG.update({0x51:0x0000,0x68:0x8000,0x69:0x8000}); W.clear(); tk(1,rx=1)
check('first RX tick: REG_51 0x0000 saved, scan mode 0x300 written',W==[(0x51,0x300)] and g8('tn_scan')==1 and g16('tn_save')==0 and g16('tn_on')==1)
check('nothing decoded yet: no label',label() is None)
REG[0x68]=ctc(1413); W.clear(); tk()
check('REG_68 141.3 Hz: kind CTCSS, value 1413, no register writes',g8('tn_kind')==1 and g16('tn_val')==1413 and W==[])
lb=label(); print('   label:',lb); check('label is exactly "CTC 141.3"',lb=='CTC 141.3')
REG[0x68]=ctc(1418); tk(); check('141.8 Hz measured snaps to the standard 141.3 (within 1 %)',g16('tn_val')==1413)
REG[0x68]=ctc(2590); tk(); check('259.0 Hz (no standard tone within 1 %) shows as measured',g16('tn_val') in (2589,2590))
REG[0x68]=ctc(1612); tk(); check('161.2 Hz: nearest of 159.8 / 162.2 wins (162.2)',g16('tn_val')==1622)
print('--- 2. DCS (REG_69/6A decoded on their own) ---')
DT=9                                     # false DCS: a code counts after 3 reads over 300 ms (9 ticks of 40 ms)
REG.update(dcsreg(0o131)); tk(); REG.update({0x69:0x8000}); tk(2); REG.update(dcsreg(0o131)); tk(); REG.update({0x69:0x8000}); tk()
check('one or two lone DCS 131N reads (noise, HA2 D078 on air): not shown, label stays CTC',g8('tn_kind')==1 and g16('tn_val')==1622)
for idx in (0,57):
    REG.update(dcsreg(dtab[idx])); tk(DT)
    lb=label(); want=f'DCS {dtab[idx]:03o}N'
    check(f'DCS word for {want} decoded',g8('tn_kind')==2 and g16('tn_val')==dtab[idx] and lb==want)
for idx,alias in ((0,0o47),(57,0o532)):
    REG.update(dcsreg(dtab[idx],True)); tk(DT)
    check(f'DCS {dtab[idx]:03o}I shows as its twin {alias:03o}N',g8('tn_kind')==2 and g16('tn_val')==alias)
REG.update({0x69:0x8000,0x68:ctc(1344)}); tk()
check('after a DCS code, a "CTCSS" in the same RX is its 134.4 Hz turn-off tail: ignored',g8('tn_kind')==2)
w=0xaaaaaa; REG.update({0x69:(w>>12)&0xfff,0x6a:w&0xfff,0x68:ctc(1000)}); s8('tn_dcs',0); s8('tn_kind',0); tk()
check('invalid DCS word 0xaaaaaa (a CTCSS signal) does not hide the CTCSS (HA2 D034)',g8('tn_kind')==1 and g16('tn_val')==1000)
REG.update({0x69:0x8000})
print('--- 3. squelch closes: 600 ms gap, then REG_51 restored, label held ~3 s ---')
W.clear(); REG[0x51]=0x300; tk(1,rx=0)
check('squelch drop: nothing restored yet (could be dual watch, same RX)',W==[] and g8('tn_scan')==1 and g32('tn_gap')!=0)
tk(1,rx=1); check('back within 600 ms: same RX (gap cleared, label kept)',g32('tn_gap')==0 and label()=='CTC 100.0')
tk(1,rx=0); ms(600,rx=0)
check('closed past 600 ms: REG_51 written back to the saved 0x0000, scan flag cleared',(0x51,0) in W and g8('tn_scan')==0)
check('label kept after RX ends',label()=='CTC 100.0' and g32('tn_hold')!=0)
ms(2800,rx=0); check('still shown 2.8 s later',g8('tn_kind')!=0)
ms(300,rx=0); check('gone after ~3 s',g8('tn_kind')==0 and label() is None)
print('--- 4. tone squelch channels and transmit ---')
REG[0x51]=0x9000|0x1000; W.clear(); tk(2,rx=1)
check('REG_51 bit15 set (tone squelch on), no RX tone in the record: REG_51 never written',all(r!=0x51 for r,v in W))
W.clear(); squelch_close(); check('squelch closes: no write',W==[])
REG[0x51]=0; tk(1,rx=1); check('no-tone channel again: scan mode on',REG[0x51]==0x300)
W.clear(); tk(1,tx=1)
check('PTT while scanning: no REG_51 write (stock TX set-up owns it), scan flag dropped',W==[] and g8('tn_scan')==0 and g16('tn_on')==0)
W.clear(); tk(1,rx=0); check('after TX: still no write',W==[])
REG[0x51]=0x0000; tk(1,rx=1); W.clear(); REG[0x51]=0x1234&0x7fff; tk()
check('stock rewrote REG_51 during RX (e.g. retune): scan mode re-applied',W==[(0x51,0x300)])
REG[0x51]=0x300; W.clear(); squelch_close(); check('restores the latest saved value',(0x51,0x1234&0x7fff) in W)
print('--- 5. tag window on the receiving panel top row ---')
HD=0x5000; HP={0x81b:0x5101,0x81c:0x5102,0x81d:0x5103}; OBJ=0x20008000
RECT={HD:(0,16,159,127),0x5101:(146,32,165,47)}
WM=[]
def lock(uc,a,s,u):
    h=uc.reg_read(UC_ARM_REG_R0); o=OBJ+(h&0xff)*16
    if h not in RECT and h<0x6000: ret(uc,0); return
    mu.mem_write(o,struct.pack('<4h',*RECT.get(h,(0,0,0,0)))); ret(uc,o)
def gdi(uc,a,s,u): ret(uc,HP.get(uc.reg_read(UC_ARM_REG_R1),0) if uc.reg_read(UC_ARM_REG_R0)==HD else 0)
def cc(uc,a,s,u):
    sp=uc.reg_read(UC_ARM_REG_SP); x=[uc.reg_read(UC_ARM_REG_R0+i) for i in range(4)]+list(struct.unpack('<4I',mu.mem_read(sp,16)))
    WM.append(('create',)+tuple(x[:7])); ret(uc,0x6000+len(WM))      # x[6]: the window callback (section 7 paints the tag)
for a,f in ((0x406e0,lock),(0x4078c,lambda uc,a,s,u:ret(uc)),(0x493bc,gdi),(0x48f88,cc),
            (0x4a14c,lambda uc,a,s,u:(WM.append(('del',uc.reg_read(UC_ARM_REG_R0))),ret(uc))),
            (0x498b0,lambda uc,a,s,u:(WM.append(('inv',uc.reg_read(UC_ARM_REG_R0))),ret(uc)))):
    mu.hook_add(UC_HOOK_CODE,f,begin=a,end=a)
s8('layout',1); s32('hdlg',HD); s32('hw_meter',0x7000); s32('hw_wf',0); s8('txon',0); s32('hw_tag',0); s8('tag_slot',0xff)
REG.update({0x51:0,0x68:ctc(1413),0x69:0x8000}); tk(2,rx=1); WM.clear(); run(SYM['tag_update'])
c=[w for w in WM if w[0]=='create']
check('single VFO: tag created at x92, y16, 54x16, child of the main dialog, SHOW|HASTRANS',
      len(c)==1 and c[0][1:6]==(92,16,54,16,HD) and c[0][6]==3 if c else False)
WM.clear(); run(SYM['tag_update']); check('same text next tick: nothing created or repainted',WM==[])
REG[0x68]=ctc(1000); tk(); WM.clear(); run(SYM['tag_update'])
check('tone changes: tag repainted, not re-created',[w[0] for w in WM]==['inv'])
s8('txon',1); WM.clear(); run(SYM['tag_update']); check('transmitting: tag deleted',[w[0] for w in WM]==['del'] and g32('hw_tag')==0)
s8('txon',0); run(SYM['tag_update'])
RECT[0x5103]=(148,79,157,88); s8('layout',3); s8('rxslot',2); s8('hlcol',1); WM.clear(); run(SYM['tag_update'])
c=[w for w in WM if w[0]=='create']
check('3 VFOs, C receiving: old tag deleted, new one at y63 h10 on panel C',[w[0] for w in WM]==['del','create'] and c[0][1:5]==(92,63,54,10))
REG[0x51]=0x300; ms(700,rx=0); s8('rxslot',0xff); WM.clear(); run(SYM['tag_update'])
check('squelch closed: tag stays on panel C during the 3 s hold',WM==[] or all(w[0]=='inv' for w in WM))
ms(3100,rx=0); WM.clear(); run(SYM['tag_update']); check('hold over: tag deleted',[w[0] for w in WM]==['del'])
print('--- 6. yellow tag when the tone is not the channel RX tone (compared with the record) ---')
s8('layout',1); s8('rxslot',0xff)
rec(1,1413); REG.update({0x51:0x9000,0x0c:0,0x68:ctc(1413),0x69:0x8000}); W.clear(); tk(1,rx=1)
check('RX tone 141.3, 141.3 heard: green on the first tick, "CTC 141.3", REG_51 untouched',g8('tn_warn')==1 and label()=='CTC 141.3' and W==[])
ms(1200); check('stays green, never scans',g8('tn_warn')==1 and W==[] and g8('tn_scan')==0)
REG[0x68]=ctc(1418); tk(); check('141.8 measured on a 141.3 channel: still green',g8('tn_warn')==1)
squelch_close()
REG.update({0x68:ctc(1462)}); W.clear(); tk(1,rx=1)
check('146.2 heard on a 141.3 channel: yellow "CTC 146.2" at once, no scan mode',g8('tn_warn')==2 and label()=='CTC 146.2' and W==[])
s32('hw_tag',0); s8('tag_slot',0xff); s32('hw_wf',0); WM.clear(); run(SYM['tag_update']); sig_y=g8('tag_sig')
check('tag created for the yellow label',[w[0] for w in WM]==['create'])
squelch_close()
REG.update({0x51:0x9000,0x68:0x8000}); W.clear(); tk(1,rx=1); ms(560)
check('nothing decoded for 0.56 s: no label (no green flash), REG_51 untouched',g8('tn_warn')==0 and label() is None and W==[])
ms(80); check('0.6 s: scan mode (0x9000 saved, 0x300 written)',W==[(0x51,0x300)] and g16('tn_save')==0x9000 and g8('tn_scan')==1)
REG[0x68]=ctc(1000); tk(); check('scan finds 100.0: yellow "CTC 100.0"',label()=='CTC 100.0' and g8('tn_warn')==2)
W.clear(); ms(700,rx=0)
check('squelch closes: REG_51 back to 0x9000, yellow label held',W==[(0x51,0x9000)] and label()=='CTC 100.0' and g8('tn_warn')==2)
ms(3100,rx=0); check('hold over: label gone',label() is None)
REG.update({0x51:0x9000,0x68:0x8000}); tk(1,rx=1); ms(640); REG[0x68]=ctc(1413); tk()
check('scan mode then 141.3 found: green',g8('tn_warn')==1 and label()=='CTC 141.3')
squelch_close()
rec(1,1000); REG.update({0x51:0x9000,0x68:ctc(1000)}); tk(1,rx=1); WM.clear(); run(SYM['tag_update'])
check('"CTC 100.0" on a 100.0 channel: green, tag repainted (colour is in the signature)',g8('tn_warn')==1 and g8('tag_sig')!=sig_y and 'inv' in [w[0] for w in WM])
squelch_close()
rec(2,0o23); REG.update({0x51:0x8000}); REG.update(dcsreg(0o23)); tk(DT,rx=1)
check('DCS 023N channel, 023N heard: green',g8('tn_warn')==1 and label()=='DCS 023N'); squelch_close()
REG.update(dcsreg(0o754)); tk(DT,rx=1)
check('DCS 023N channel, 754N heard: yellow "DCS 754N"',g8('tn_warn')==2 and label()=='DCS 754N'); squelch_close()
rec(3,0o23); REG.update(dcsreg(0o23,True)); tk(DT,rx=1)
check('DCS 023I channel, 023I heard (shown as twin 047N): green',g8('tn_warn')==1 and label()=='DCS 047N'); squelch_close()
rec(2,0o47); REG.update(dcsreg(0o23,True)); tk(DT,rx=1)
check('DCS 047N channel, 023I heard (same bit stream): green',g8('tn_warn')==1); squelch_close()
ok_all=True
for c in dtab:
    rec(2,c); REG.update(dcsreg(c)); tk(DT,rx=1); ok_all&= g8('tn_warn')==1; squelch_close()
    rec(3,c); REG.update(dcsreg(c,True)); tk(DT,rx=1); ok_all&= g8('tn_warn')==1; squelch_close()
check('all 105 DCS codes, N and I: own code heard = green',ok_all)
rec(2,0o23); REG.update({0x51:0x8000,0x68:0x8000,0x69:0x8000}); tk(1,rx=1); ms(640)
check('DCS channel, carrier only: scan mode after ~0.6 s, no label yet',REG[0x51]==0x300 and label() is None)
ms(1300); check('"No tone" in yellow after the scanner ran 1.2 s (~1.8 s of RX)',label()=='No tone' and g8('tn_warn')==2)
squelch_close()
rec(0,0); REG.update({0x51:0x0000,0x68:ctc(1000)}); tk(1,rx=1); ms(1200)
check('no RX tone on the channel: tone shown green, never yellow',g8('tn_warn')==1 and label()=='CTC 100.0')
squelch_close()
rec(1,1413); REG.update({0x51:0x9000,0x68:ctc(1000)}); tk(1,rx=1); tk(1,tx=1)
REG.update({0x51:0x9000,0x68:ctc(1413)}); tk(1,rx=1)
check('after TX, next RX re-judged from scratch',g8('tn_warn')==1)
print('--- 7. cards-txlabel: TX tone tag on the transmitting card (core tone.c txl_set / tx_tone_label, scope.c tag) ---')
O.update(txl=227)
CTXA=0x20004000; SETS=0x20005000; F8_=0x68918; F10_=0x6a570
mu.mem_write(0x1fff9518+8,struct.pack('<I',CTXA)); mu.mem_write(CTXA+4,struct.pack('<I',RAD)); mu.mem_write(RAD+0x28,struct.pack('<I',SETS))
mu.mem_write(SETS+0x49,b'\x00'); mu.mem_write(0x1fffaacc,bytes([3,0,0,0,1,2]))   # 3 VFOs, cards A B C
HP.update({0x818:0x5201,0x819:0x5202,0x81a:0x5203}); TX=[]
RECT.update({0x5102:(148,55,157,64),0x5103:(148,79,157,88)})
mu.hook_add(UC_HOOK_CODE,lambda uc,a,s,u:(TX.append(('t',uc.reg_read(UC_ARM_REG_R0))),ret(uc)),begin=0x48716,end=0x48716)   # stock label text
mu.hook_add(UC_HOOK_CODE,lambda uc,a,s,u:(TX.append(('f',uc.reg_read(UC_ARM_REG_R0))),ret(uc)),begin=0x486e8,end=0x486e8)   # stock label font
def txl(slot): run(SYM['txl_set'],(slot&0xffffffff,)); return g8('txl')
def txtext():
    buf=0x20003000; mu.mem_write(buf,bytes(32)); n=run(SYM['tx_tone_label'],(buf,))
    return bytes(mu.mem_read(buf,16)).split(b'\0')[0].decode() if n else None
def txrec(b18,b1b,fl=0): mu.mem_write(REC+0x18,bytes(b18)); mu.mem_write(REC+0x1b,bytes(b1b)); mu.mem_write(REC+0x1e,bytes([fl]))
def tagupd(): WM.clear(); run(SYM['tag_update']); return list(WM)
CT=struct.unpack_from('<50H',img,0x678d4-B)
mu.mem_write(S+O['tn_on'],bytes(2)); s8('tn_kind',0); s8('tn_none',0); s8('rx',0); s8('rxslot',0xff); s8('hlcol',0)
s8('layout',3); s32('hdlg',HD); s32('hw_meter',0x7000); s32('hw_wf',0); s8('txl',0); s8('txon',1)
if g32('hw_tag'): tagupd()
txrec((0,0),(0x43,0xe8)); TX.clear()
check(f'3 VFOs, card A transmits CTCSS 100.0: txl = 1, text "CTC 100.0" ({txl(0)}, {txtext()!r})',g8('txl')==1 and txtext()=='CTC 100.0')
s8('rxslot',0); s8('hlcol',2); w=tagupd()
c=[x for x in w if x[0]=='create']
check(f'... the tone tag (RX tag window) is created on card A\'s top row x92 y16 w54 h16, SHOW|HASTRANS ({w})',len(c)==1 and c[0][1:7]==(92,16,54,16,HD,3))
w=tagupd(); check(f'next tick, same TX: nothing created or repainted ({w})',w==[])
txrec((0,0),(0x80,0x13)); txl(0); w=tagupd()
check(f'TX tone changes to DCS 023N: "{txtext()}", tag repainted, not re-created ({w})',txtext()=='DCS 023N' and [x[0] for x in w]==['inv'])
for b1b,want in (((0xc1,0xec),'DCS 754I'),((0x40,12),'CTC %d.%d'%(CT[12]//10,CT[12]%10)),((0x43,0xe8),'CTC 100.0')):
    txrec((0,0),b1b); check(f'TX tone {b1b[0]:02x} {b1b[1]:02x}: "{want}" ({txtext()!r})',txtext()==want)
txrec((0x80,0x13),(0x43,0xe8),0x10); check(f'Talk Around (record +0x1e bit 4): the RX tone is sent (build_tafr.py): "DCS 023N" ({txtext()!r})',txtext()=='DCS 023N')
txrec((0x80,0x13),(0x43,0xe8),0x08); check(f'Freq Reversal (bit 3): "DCS 023N" too ({txtext()!r})',txtext()=='DCS 023N')
txrec((0,0),(0x43,0xe8))
s8('txon',0); txl(-1); w=tagupd(); check(f'TX over: txl 0, the tag deleted (no RX tone to show) ({w})',g8('txl')==0 and [x[0] for x in w]==['del'])
s8('txon',1); txrec((0x80,0x13),(0,0)); txl(0); w=tagupd(); check(f'no TX tone: txl 0, no tag ({w})',g8('txl')==0 and w==[])
txrec((0,0),(0x43,0xe8)); s8('rxslot',2); txl(2); w=tagupd(); c=[x for x in w if x[0]=='create']
check(f'card C transmits: the tag on C\'s top row x92 y63 w54 h10 ({w})',len(c)==1 and c[0][1:5]==(92,63,54,10))
s8('rxslot',1); txl(1); w=tagupd(); c=[x for x in w if x[0]=='create']
check(f'TX moves from C to B: C\'s tag deleted, B\'s at y39 h10 ({w})',[x[0] for x in w]==['del','create'] and c[0][1:5]==(92,39,54,10))
s8('txon',0); txl(-1); tagupd()
s8('layout',1); s8('rxslot',0xff); s8('hlcol',0); s8('txon',1); txl(0); w=tagupd(); c=[x for x in w if x[0]=='create']
check(f'single view: the tag at x92 y16 w54 h16 as the RX tag ({w})',len(c)==1 and c[0][1:5]==(92,16,54,16))
s32('hw_wf',0x7100); w=tagupd(); check(f'waterfall page: no card tag, as RX ({w})',[x[0] for x in w]==['del']); s32('hw_wf',0)
s8('txon',0); txl(-1); tagupd()
check(f'the stock CTC/DCS label (0x818..0x81a) is never written or re-fonted ({TX})',TX==[])
s32('hdlg',0); s8('txon',1); txl(0); w=tagupd(); check(f'no main dialog: no tag ({w})',w==[]); s8('txon',0); txl(-1); s32('hdlg',HD)
def tw(f,s):
    t=0
    for ch in s:
        p=struct.unpack_from('<I',img,f+28-B)[0]
        while p:
            a,b_,ci,nx=struct.unpack_from('<HHII',img,p-B)
            if a<=ord(ch)<=b_: t+=img[ci-B+(ord(ch)-a)*8+1]; break
            p=nx
    return t
alltx=['CTC %d.%d'%(c//10,c%10) for c in CT]+['DCS %03o%s'%(d,k) for d in dtab for k in 'NI']
wid=max(alltx,key=lambda s:tw(F10_,s))
check(f'every CTCSS / DCS TX text fits the 54-px tag (widest "{wid}": {tw(F10_,wid)} px in the 1/2-VFO tag font, {max(tw(F8_,s) for s in alltx)} in the 3-VFO one)',
      max(tw(F10_,s) for s in alltx)-1<=54 and max(tw(F8_,s) for s in alltx)-1<=54)
# the tag's own paint (tag_cb through the GUI calls), RX and TX per view: rect, colours, font, text rect; ink margins
def glyphs(f,s):                                     # (x offset, rows of ink columns) per char; emWin prop font, 1 bpp
    out=[]; x=0
    for ch in s:
        p=struct.unpack_from('<I',img,f+28-B)[0]
        while p:
            a,b_,ci,nx=struct.unpack_from('<HHII',img,p-B)
            if a<=ord(ch)<=b_:
                xs,xd,bpl,_,da=struct.unpack_from('<BBBBI',img,ci-B+(ord(ch)-a)*8)
                out+=[(x+k,r) for r in range(img[f+24-B]) for k in range(xs) if da and img[da-B+r*bpl+k//8]>>(7-k%8)&1]
                x+=xd; break
            p=nx
    return out,x
def ink(f,s,x0,x1,y0,y1):                            # GUI_DispStrRect, centred both ways, clipped to the rect
    px,adv=glyphs(f,s); ox=x0+((x1-x0+1)-adv)//2; oy=y0+((y1-y0+1)-img[f+24-B])//2
    return {(ox+a,oy+b) for a,b in px if x0<=ox+a<=x1 and y0<=oy+b<=y1}
PT=[]
for a_,nm in ((0x42b96,'col'),(0x42bd0,'font'),(0x42cc4,'mode'),(0x41ad8,'fill'),(0x411b8,'text')):
    def hk(uc,a,s,u,nm=nm):
        r=[uc.reg_read(UC_ARM_REG_R0+i) for i in range(4)]
        if nm=='fill': r=[v-(1<<32) if v>>31 else v for v in r]
        if nm=='text': r=[bytes(mu.mem_read(r[0],16)).split(b'\0')[0].decode(),list(struct.unpack('<4h',mu.mem_read(r[1],8))),r[2]]
        PT.append((nm,r)); ret(uc,0)
    mu.hook_add(UC_HOOK_CODE,hk,begin=a_,end=a_)
MSGA=0x20003100
def tagpaint(kind,lay):
    s8('layout',lay); s8('txl',0); s8('txon',0); mu.mem_write(S+O['tn_on'],bytes(2)); s8('tn_kind',0); s8('rx',0); s8('rxslot',0xff); s8('hlcol',0)
    tagupd(); RECT[0x5101]=(146,32,165,47) if lay==1 else (148,33,157,42)   # card A's power widget: single h16, 2/3 VFOs h10
    if kind=='RX': s8('rx',1); s8('tn_kind',1); mu.mem_write(S+O['tn_val'],struct.pack('<H',1413)); s8('tn_rxtone',0); s8('tn_warn',1); s8('rxslot',0 if lay>=2 else 0xff); s8('hlcol',1 if lay>=2 else 0)
    else: txrec((0,0),(0x43,0xe8)); s8('txon',1); s8('rxslot',0 if lay>=2 else 0xff); s8('hlcol',2 if lay>=2 else 0); txl(0)
    wl=tagupd(); ci=[j for j,x in enumerate(wl) if x[0]=='create' and x[1]==92]
    if not ci: return None
    c=wl[ci[-1]]; h=0x6000+ci[-1]+1; RECT[h]=(c[1],c[2]+16,c[1]+c[3]-1,c[2]+16+c[4]-1)
    mu.mem_write(MSGA,struct.pack('<iIII',0x0f,h,0,0)); PT.clear(); run(c[7],(MSGA,))
    fl=[r for n,r in PT if n=='fill']; tx=[r for n,r in PT if n=='text']; cols=[r[0] for n,r in PT if n=='col']; fo=[r[0] for n,r in PT if n=='font']
    d=dict(rect=list(c[1:5]),fill=fl[0] if fl else None,bg=cols[0] if cols else None,fg=cols[-1] if cols else None,font=fo[-1] if fo else None,text=tx[-1] if tx else None)
    s8('rx',0); s8('tn_kind',0); s8('txon',0); txl(-1); tagupd(); return d
DUMP={(k,l):tagpaint(k,l) for k in ('RX','TX') for l in (1,2,3)}
want={1:F10_,2:F10_,3:F8_}
good=all(DUMP[(k,l)] and DUMP[(k,l)]['text'][0]==('CTC 141.3' if k=='RX' else 'CTC 100.0') and DUMP[(k,l)]['font']==want[l] and DUMP[(k,l)]['rect'][2]==54 for k in ('RX','TX') for l in (1,2,3))
check(f'the tag paints itself: RX "CTC 141.3" / TX "CTC 100.0", 54 px, 10 px font in views 1/2, small font in view 3 '
      f'({[(k,l,DUMP[(k,l)] and (DUMP[(k,l)]["text"],hex(DUMP[(k,l)]["font"] or 0))) for k in ("RX","TX") for l in (1,2,3)]})',good)
txc=[(l,hex(DUMP[('TX',l)]['bg']),hex(DUMP[('TX',l)]['fg'])) for l in (1,2,3)] if good else []
check(f'TX tag colours: red card (views 2/3) white tag + red text, single view red tag + white text ({txc})',
      good and all((DUMP[('TX',l)]['bg'],DUMP[('TX',l)]['fg'])==((0xFFFFFFFF,0xFFC80000) if l>=2 else (0xFFC80000,0xFFFFFFFF)) for l in (1,2,3)))
def marg(f,s,tr,w=54):
    px=ink(f,s,tr[0],tr[2],0,40); return (min(a for a,_ in px), w-1-max(a for a,_ in px)) if px else (w,w)
badm=[]
if good:
    for l in (1,2,3):
        tr=DUMP[('TX',l)]['text'][1]
        for s_ in alltx+['CTC 141.3','No tone']:
            m=marg(want[l],s_,tr)
            if min(m)<1: badm.append((l,s_,m))
check(f'HA1 tags: every RX / TX text keeps >= 1 px of tag colour both sides (view 3 "CTC 100.0" {good and marg(F8_,"CTC 100.0",DUMP[("TX",3)]["text"][1])}, '
      f'views 1/2 {good and marg(F10_,"CTC 100.0",DUMP[("TX",1)]["text"][1])}) {badm[:4] or ""}',good and not badm)
import os
if os.environ.get('TEMPEST_TXDUMP') and good:        # PNG: RX and TX tag on card A's top row per view (x4)
    from PIL import Image, ImageDraw
    rgb=lambda c:((c>>16)&255,(c>>8)&255,c&255)
    sheet=Image.new('RGB',(2*160*4+16,3*104),(40,40,40))
    for col,k in enumerate(('RX','TX')):
        for i,l in enumerate((1,2,3)):
            d=DUMP[(k,l)]; x,y,w,h=d['rect']; card=0xFFFFFFFF if l==1 else (0xFF00A000 if k=='RX' else 0xFFC80000)
            im=Image.new('RGB',(160,22),rgb(card)); dr=ImageDraw.Draw(im); oy=3
            dr.rectangle((x,oy,x+w-1,oy+h-1),fill=rgb(d['bg'])); tr=d['text'][1]
            for X,Y in ink(d['font'],d['text'][0],tr[0],tr[2],tr[1],tr[3]):
                if 0<=X<w and 0<=Y<h: im.putpixel((x+X,oy+Y),rgb(d['fg']))
            sheet.paste(im.resize((640,88),Image.NEAREST),(col*656,i*104+8))
    sheet.save(os.environ['TEMPEST_TXDUMP'])
print('RESULT:','ALL CHECKS PASS' if ok else 'FAILURES PRESENT')
sys.exit(0 if ok else 1)
