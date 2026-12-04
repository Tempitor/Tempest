# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""Emulate the '#' display-cycle handler 0x16c28 with 1/2/3 VFOs shown (VFO count 3), twice each;
print the group-5 action it sends (2 = show two, 3 = show all three, 4 = back to one).  usage: verify_hash.py IMG"""
import sys
from unicorn import *
from unicorn.arm_const import *
img=open(sys.argv[1],'rb').read()
mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB); mu.mem_map(0,0x80000); mu.mem_write(0x4000,img); mu.mem_map(0x1fff8000,0x30000)
ctx=0x20011000; radio=0x20012000; st=0x20013000
mu.mem_write(ctx+4,radio.to_bytes(4,'little')); mu.mem_write(radio+0x28,st.to_bytes(4,'little')); mu.mem_write(radio+0x9c,b'\x03')
sent=[]
def hk(uc,a,s,u):
    if a==0x157ba:
        sp=uc.reg_read(UC_ARM_REG_SP); sent.append((uc.reg_read(UC_ARM_REG_R1),uc.reg_read(UC_ARM_REG_R3),int.from_bytes(uc.mem_read(sp,4),'little')))
        uc.reg_write(UC_ARM_REG_R0,0); uc.reg_write(UC_ARM_REG_PC,uc.reg_read(UC_ARM_REG_LR))
mu.hook_add(UC_HOOK_CODE,hk)
for shown in (1,2,2,3):
    mu.mem_write(0x1fffaacc,bytes([shown,0,0]))   # VFO list: [0] = number shown
    mu.mem_write(st+0x49,bytes([0x10]))
    sent.clear()
    for r,v in ((UC_ARM_REG_R0,ctx),(UC_ARM_REG_R1,0),(UC_ARM_REG_SP,0x2001f000),(UC_ARM_REG_LR,0x11111|1)): mu.reg_write(r,v)
    mu.emu_start(0x16c28|1,0x11110,count=200000)   # D034: goes through hash_glue/st_init first
    print('shown',shown,'-> group/action/arg',[s for s in sent if s[0]==5])

# D034: with the waterfall window up (S->hw_wf != 0, state already initialised) '#' does nothing and returns 1
S=0x2001B000
import struct
mu.mem_write(0x1fffaacc,bytes([1,0,0])); sent.clear()
mu.mem_write(S+208,struct.pack('<I',0x777))
# D036: the caller's done callback (r1) must be stored at [0x1fff97d4+4] and called (ctx,0,3,0), as stock does
CB=0x2001E001; cbcalls=[]
mu.mem_write(0x2001E000,bytes.fromhex('7047'))   # bx lr
def hcb(uc,a,sz,u):
    if a==0x2001E000: cbcalls.append(tuple(uc.reg_read(r) for r in (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3)))
mu.hook_add(UC_HOOK_CODE,hcb)
mu.mem_write(0x1fff97d8,b'\0\0\0\0')
for r,v in ((UC_ARM_REG_R0,ctx),(UC_ARM_REG_R1,CB),(UC_ARM_REG_SP,0x2001f000),(UC_ARM_REG_LR,0x11111|1)): mu.reg_write(r,v)
mu.emu_start(0x16c28|1,0x11110,count=200000)
r0=mu.reg_read(UC_ARM_REG_R0)
stored=int.from_bytes(mu.mem_read(0x1fff97d8,4),'little')
print('waterfall shown, shown 1 -> group/action/arg',[s for s in sent if s[0]==5],'r0',r0,'sp ok',mu.reg_read(UC_ARM_REG_SP)==0x2001f000,
      'callback stored',hex(stored),'called',cbcalls)
ok_block = not [s for s in sent if s[0]==5] and r0==1 and mu.reg_read(UC_ARM_REG_SP)==0x2001f000 and stored==CB and cbcalls==[(ctx,0,3,0)]
print('D036 # swallowed the stock way:', 'OK' if ok_block else 'FAIL')
mu.mem_write(S+208,struct.pack('<I',0)); sent.clear()
for r,v in ((UC_ARM_REG_R0,ctx),(UC_ARM_REG_R1,0),(UC_ARM_REG_SP,0x2001f000),(UC_ARM_REG_LR,0x11111|1)): mu.reg_write(r,v)
mu.emu_start(0x16c28|1,0x11110,count=200000)
print('waterfall off again, shown 1 -> group/action/arg',[s for s in sent if s[0]==5],'sp ok',mu.reg_read(UC_ARM_REG_SP)==0x2001f000)
