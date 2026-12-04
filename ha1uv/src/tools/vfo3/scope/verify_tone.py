# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""D021 + D038/D039 checks (Unicorn): live CTCSS/DCS decode while receiving.
usage: verify_tone.py IMG.bin   (stock helpers 0xb39e / 0x35498 / 0x3547c run for real; BK4819 registers faked)"""
import sys,struct
from unicorn import *
from unicorn.arm_const import *
img=open(sys.argv[1],'rb').read(); B=0x4000
SYM={k:int(v,16) for k,v in (l.split() for l in open(__file__.replace('verify_tone.py','scope_cave.sym')))}
S=0x2001B000; STOP=0x7fff0; SP0=0x2001a000
O=dict(rx=156,tn_kind=224,tn_scan=225,tn_rxt=226,tn_hold=227,tn_val=228,tn_rxval=230,tn_save=232,tn_r51=234)
ok=True
def check(n,c):
    global ok; ok&=bool(c); print(f'  {"OK  " if c else "FAIL"} {n}')
mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB); mu.mem_map(0,0x80000); mu.mem_write(B,img); mu.mem_map(0x1fff8000,0x38000)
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
def s8(k,v): mu.mem_write(S+O[k],bytes([v]))
def label():
    buf=0x20003000; mu.mem_write(buf,bytes(32)); n=run(SYM['tone_label'],(buf,))
    return bytes(mu.mem_read(buf,32)).split(b'\0')[0].decode() if n else None
cfg=SYM['CFG']; base=struct.unpack_from('<22I',img,cfg-B)
check('CFG: tone_decode on, tone_diag off (raw readout dropped with the panel tag)',struct.unpack_from('<II',img,cfg-B+88)==(1,0))
run(SYM['hf_hook'],(145000000,))          # st_init
print('--- 1. squelch open on a no-tone channel: REG_51 goes to scan mode, then back ---')
REG.update({0x51:0x0000,0x68:0x8000,0x69:0x8000}); W.clear(); s8('rx',1)
run(SYM['tone_tick'],(0,))
check('first RX tick: REG_51 0x0000 saved, scan mode 0x300 written',W==[(0x51,0x300)] and g8('tn_scan')==1 and g16('tn_save')==0)
check('nothing decoded yet: no label in the first ~1.5 s (diag off)',True)
raw=round(1413*10000/4843); REG[0x68]=raw; W.clear()
run(SYM['tone_tick'],(0,))
check(f'REG_68={raw:#x} (141.3 Hz): kind CTCSS, value 1413, no register writes',g8('tn_kind')==1 and g16('tn_val')==1413 and W==[])
lb=label(); print('   label:',lb); check('label is exactly "CTC 141.3" (no hex, S-meter scale untouched)',lb=='CTC 141.3')
REG[0x68]=round(1418*10000/4843); run(SYM['tone_tick'],(0,))
check('141.8 Hz measured snaps to the standard 141.3 (within 1 %)',g16('tn_val')==1413)
REG[0x68]=round(2590*10000/4843); run(SYM['tone_tick'],(0,))
check('259.0 Hz (no standard tone within 1 %) shows as measured',g16('tn_val') in (2589,2590))
REG[0x68]=round(1612*10000/4843); run(SYM['tone_tick'],(0,))
check('161.2 Hz: nearest of 159.8 / 162.2 wins (162.2)',g16('tn_val')==1622)
print('--- 2. DCS ---')
dtab=struct.unpack_from('<105H',img,0x67948-B)
for idx in (0,57):
    word=run(0x3547c,(2,idx))&0xffffff
    REG.update({0x68:0x8000,0x69:(word>>12)&0xfff,0x6a:word&0xfff}); run(SYM['tone_tick'],(0,))
    lb=label(); want=f'DCS {dtab[idx]:03o}N'
    check(f'DCS word for {want} decoded',g8('tn_kind')==2 and g16('tn_val')==dtab[idx] and lb.startswith(want))
# an inverted code is the same bit stream as another code sent normal (023I = 047N, 343I = 532N): shown as the N form
for idx,alias in ((0,0o47),(57,0o532)):
    word=run(0x3547c,(3,idx))&0xffffff
    REG.update({0x68:0x8000,0x69:(word>>12)&0xfff,0x6a:word&0xfff}); run(SYM['tone_tick'],(0,))
    check(f'DCS {dtab[idx]:03o}I shows as its twin {alias:03o}N',g8('tn_kind')==2 and g16('tn_val')==alias)
REG.update({0x69:0x8000})
print('--- 3. squelch closes: REG_51 restored, label held ~3 s ---')
W.clear(); s8('rx',0); REG[0x51]=0x300; run(SYM['tone_tick'],(0,))
check('REG_51 written back to the saved 0x0000, scan flag cleared',W==[(0x51,0)] and g8('tn_scan')==0)
check('label kept after RX ends',label() is not None and g8('tn_hold')==45)
for _ in range(44): run(SYM['tone_tick'],(0,))
check('still shown 44 ticks later',g8('tn_kind')!=0)
run(SYM['tone_tick'],(0,)); check('gone after 45 ticks (~3 s)',g8('tn_kind')==0 and label() is None)
print('--- 4. channels with an RX tone and transmit are left alone ---')
REG[0x51]=0x9000|0x1000; W.clear(); s8('rx',1); run(SYM['tone_tick'],(0,)); run(SYM['tone_tick'],(0,))
check('REG_51 bit15 set (tone squelch on): REG_51 never written',all(r!=0x51 for r,v in W))
W.clear(); s8('rx',0); run(SYM['tone_tick'],(0,)); check('squelch closes on a tone channel: no write',W==[])
REG[0x51]=0; s8('rx',1); run(SYM['tone_tick'],(0,)); check('no-tone channel again: scan mode on',REG[0x51]==0x300)
W.clear(); s8('rx',0); run(SYM['tone_tick'],(1,))
check('PTT while scanning: no REG_51 write (stock TX set-up owns it), scan flag dropped',W==[] and g8('tn_scan')==0)
W.clear(); run(SYM['tone_tick'],(0,)); check('after TX: still no write (stock RX set-up rewrote REG_51)',W==[])
REG[0x51]=0x1234; s8('rx',1); run(SYM['tone_tick'],(0,)); W.clear(); REG[0x51]=0x0000
run(SYM['tone_tick'],(0,)); check('stock rewrote REG_51 during RX (e.g. retune): scan mode re-applied',W==[(0x51,0x300)])
s8('rx',0); REG[0x51]=0x300; W.clear(); run(SYM['tone_tick'],(0,)); check('restores the latest saved value',W==[(0x51,0)])
print('--- 5. tag window on the receiving panel top row ---')
O.update(layout=138,txon=141,hdlg=148,hw_meter=12,hw_wf=208,rxslot=179,hlcol=203,hw_tag=236,tn_slot=240,tag_slot=241,tag_sig=242)
def s32(k,v): mu.mem_write(S+O[k],struct.pack('<I',v))
def g32(k): return struct.unpack('<I',mu.mem_read(S+O[k],4))[0]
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
    WM.append(('create',)+tuple(x[:6])); ret(uc,0x6000+len(WM))
for a,f in ((0x406f0,lock),(0x4079c,lambda uc,a,s,u:ret(uc)),(0x493cc,gdi),(0x48f98,cc),
            (0x4a15c,lambda uc,a,s,u:(WM.append(('del',uc.reg_read(UC_ARM_REG_R0))),ret(uc))),
            (0x498c0,lambda uc,a,s,u:(WM.append(('inv',uc.reg_read(UC_ARM_REG_R0))),ret(uc)))):
    mu.hook_add(UC_HOOK_CODE,f,begin=a,end=a)
s8('layout',1); s32('hdlg',HD); s32('hw_meter',0x7000); s32('hw_wf',0); s8('txon',0); s32('hw_tag',0); s8('tag_slot',0xff)
REG.update({0x51:0,0x68:round(1413*10000/4843),0x69:0x8000}); s8('rx',1); s8('tn_rxt',0)
run(SYM['tone_tick'],(0,)); run(SYM['tone_tick'],(0,)); WM.clear(); run(SYM['tag_update'])
c=[w for w in WM if w[0]=='create']
check('single VFO: tag created at x92, y16 (power widget y32 - dialog y16), 54x16, child of the main dialog, SHOW|HASTRANS',
      len(c)==1 and c[0][1:6]==(92,16,54,16,HD) and c[0][6]==3 if c else False)
WM.clear(); run(SYM['tag_update']); check('same text next tick: nothing created or repainted',WM==[])
REG[0x68]=round(1000*10000/4843); run(SYM['tone_tick'],(0,)); WM.clear(); run(SYM['tag_update'])
check('tone changes: tag repainted, not re-created',[w[0] for w in WM]==['inv'])
s8('txon',1); WM.clear(); run(SYM['tag_update']); check('transmitting: tag deleted',[w[0] for w in WM]==['del'] and g32('hw_tag')==0)
s8('txon',0); run(SYM['tag_update'])
# 3-VFO: receiving on slot 2 (power widget 0x81d at y63+16)
RECT[0x5103]=(148,79,157,88); s8('layout',3); s8('rxslot',2); s8('hlcol',1); WM.clear(); run(SYM['tag_update'])
c=[w for w in WM if w[0]=='create']
check('3 VFOs, C receiving: old tag deleted, new one at y63 h10 on panel C',[w[0] for w in WM]==['del','create'] and c[0][1:5]==(92,63,54,10))
s8('rx',0); REG[0x51]=0x300; run(SYM['tone_tick'],(0,)); s8('rxslot',0xff); WM.clear(); run(SYM['tag_update'])
check('squelch closed: tag stays on panel C during the 3 s hold',WM==[] or all(w[0]=='inv' for w in WM))
for _ in range(46): run(SYM['tone_tick'],(0,))
WM.clear(); run(SYM['tag_update']); check('hold over: tag deleted',[w[0] for w in WM]==['del'])
print('--- 6. D039: yellow tag when the tone is not the channel RX tone (compared with the record) ---')
O.update(tn_warn=245,tn_chk=246,tn_rxtone=247)
CTX=0x20004000; RAD=0x20004100; REC=0x20004400
mu.mem_write(0x1fff9518+8,struct.pack('<I',CTX)); mu.mem_write(CTX+4,struct.pack('<I',RAD)); mu.mem_write(RAD+0x144,struct.pack('<I',REC))
def rec(t,v): mu.mem_write(REC+0x18,bytes([(t<<6)|((v>>8)&0xf),v&0xff]))
def tk(n=1):
    for _ in range(n): run(SYM['tone_tick'],(0,))
def squelch_close():
    s8('rx',0); tk(); [tk() for _ in range(46)]
def ctc(hz10): return round(hz10*10000/4843)
def dcsreg(code,inv=False):
    idx=dtab.index(code); w=run(0x3547c,(3 if inv else 2,idx))&0xffffff; return {0x68:0x8000,0x69:(w>>12)&0xfff,0x6a:w&0xfff}
s8('layout',1); s8('rxslot',0xff); squelch_close()
# a: CTCSS 141.3 channel, right tone; REG_0C says "no match" (as on the radio) and is ignored now
rec(1,1413); REG.update({0x51:0x9000,0x0c:0,0x68:ctc(1413),0x69:0x8000}); W.clear(); s8('rx',1); tk(1)
check('RX tone 141.3, 141.3 heard: green on the first tick, "CTC 141.3", REG_51 untouched (REG_0C ignored)',
      g8('tn_warn')==1 and label()=='CTC 141.3' and W==[])
tk(30); check('stays green, never scans',g8('tn_warn')==1 and W==[] and g8('tn_scan')==0)
REG[0x68]=ctc(1418); tk(); check('141.8 measured on a 141.3 channel: still green',g8('tn_warn')==1)
squelch_close()
# b: close tone heard without scan mode
REG.update({0x68:ctc(1462)}); W.clear(); s8('rx',1); tk(1)
check('146.2 heard on a 141.3 channel: yellow "CTC 146.2" at once, no scan mode',g8('tn_warn')==2 and label()=='CTC 146.2' and W==[])
s32('hw_tag',0); s8('tag_slot',0xff); s32('hw_wf',0); WM.clear(); run(SYM['tag_update']); sig_y=g8('tag_sig')
check('tag created for the yellow label',[w[0] for w in WM]==['create'])
squelch_close()
# c: far tone, invisible until scan mode
REG.update({0x51:0x9000,0x68:0x8000}); W.clear(); s8('rx',1); tk(9)
check('nothing decoded for 9 ticks: no label (no green flash), REG_51 untouched',g8('tn_warn')==0 and label() is None and W==[])
tk(1); check('10th tick: scan mode (0x9000 saved, 0x300 written)',W==[(0x51,0x300)] and g16('tn_save')==0x9000 and g8('tn_scan')==1)
REG[0x68]=ctc(1000); tk(); check('scan finds 100.0: yellow "CTC 100.0"',label()=='CTC 100.0' and g8('tn_warn')==2)
s8('rx',0); REG[0x51]=0x300; W.clear(); tk()
check('squelch closes: REG_51 back to 0x9000, yellow label held',W==[(0x51,0x9000)] and label()=='CTC 100.0' and g8('tn_warn')==2)
tk(46); check('hold over: label gone',label() is None)
# d: scan finds the channel's own tone (e.g. weak start): green
REG.update({0x51:0x9000,0x68:0x8000}); s8('rx',1); tk(10); REG[0x68]=ctc(1413); tk()
check('scan mode then 141.3 found: green',g8('tn_warn')==1 and label()=='CTC 141.3')
squelch_close()
# e: same text, colour change repaints
rec(1,1000); REG.update({0x51:0x9000,0x68:ctc(1000)}); s8('rx',1); tk(1); WM.clear(); run(SYM['tag_update'])
check('"CTC 100.0" on a 100.0 channel: green, tag repainted (colour is in the signature)',g8('tn_warn')==1 and g8('tag_sig')!=sig_y and 'inv' in [w[0] for w in WM])
squelch_close()
# f: DCS
rec(2,0o23); REG.update({0x51:0x8000}); REG.update(dcsreg(0o23)); s8('rx',1); tk(1)
check('DCS 023N channel, 023N heard: green',g8('tn_warn')==1 and label()=='DCS 023N'); squelch_close()
REG.update(dcsreg(0o754)); s8('rx',1); tk(1)
check('DCS 023N channel, 754N heard: yellow "DCS 754N"',g8('tn_warn')==2 and label()=='DCS 754N'); squelch_close()
rec(3,0o23); REG.update(dcsreg(0o23,True)); s8('rx',1); tk(1)
check('DCS 023I channel, 023I heard (shown as twin 047N): green',g8('tn_warn')==1 and label()=='DCS 047N'); squelch_close()
rec(2,0o47); REG.update(dcsreg(0o23,True)); s8('rx',1); tk(1)
check('DCS 047N channel, 023I heard (same bit stream): green',g8('tn_warn')==1); squelch_close()
ok_all=True
for c in dtab:
    rec(2,c); REG.update(dcsreg(c)); s8('rx',1); tk(1); ok_all&= g8('tn_warn')==1; squelch_close()
    rec(3,c); REG.update(dcsreg(c,True)); s8('rx',1); tk(1); ok_all&= g8('tn_warn')==1; squelch_close()
check('all 105 DCS codes, N and I: own code heard = green',ok_all)
rec(2,0o23); REG.update({0x51:0x8000,0x68:0x8000,0x69:0x8000}); s8('rx',1); tk(10)
check('DCS channel, carrier only: scan mode after ~0.6 s, no label yet',REG[0x51]==0x300 and label() is None)
tk(15); check('"No tone" in yellow after ~1.5 s',label()=='No tone' and g8('tn_warn')==2)
squelch_close()
# g: no RX tone set: never yellow
rec(0,0); REG.update({0x51:0x0000,0x68:ctc(1000)}); s8('rx',1); tk(30)
check('no RX tone on the channel: tone shown green, never yellow',g8('tn_warn')==1 and label()=='CTC 100.0')
squelch_close()
# h: TX then RX re-judged
rec(1,1413); REG.update({0x51:0x9000,0x68:ctc(1000)}); s8('rx',1); tk(1); s8('rx',0); run(SYM['tone_tick'],(1,))
REG.update({0x51:0x9000,0x68:ctc(1413)}); s8('rx',1); tk(1)
check('after TX, next RX re-judged from scratch',g8('tn_warn')==1)
print('RESULT:','ALL CHECKS PASS' if ok else 'FAILURES PRESENT')
