# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Tempitor. Part of Tempest, see LICENSE and NOTICE at the repository root.
"""D040 checks (Unicorn): channel list shows V1 V2 V3 then channels, and maps rows <-> radio selection code
(radio+0x142: 0/1/2 = VFO A/B/C, 3+ = channel+3).  usage: verify_v3list.py IMG.bin"""
import sys, struct
from unicorn import *
from unicorn.arm_const import *
img=open(sys.argv[1],'rb').read(); B=0x4000
L=0x1fff97e4; RADIO=0x20001000; DLG=0x20002000; STK=0x2001f000; RET=0x20003000
ok=True
def check(n,c):
    global ok; ok&=bool(c); print(('  OK   ' if c else '  FAIL ')+n)
def emu():
    mu=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
    mu.mem_map(0,0x80000); mu.mem_write(B,img)
    mu.mem_map(0x1fff0000,0x10000); mu.mem_map(0x20000000,0x20000)
    mu.mem_write(RET,b'\xfe\xe7')
    return mu
def ret(mu,v=0):
    mu.reg_write(UC_ARM_REG_R0,v); mu.reg_write(UC_ARM_REG_PC,mu.reg_read(UC_ARM_REG_LR)|1)
def stubs(mu,tab):
    def h(mu,a,s,u):
        if a in tab: tab[a](mu)
    mu.hook_add(UC_HOOK_CODE,h)
def run(mu,start,until,**r):
    for k,v in r.items(): mu.reg_write(getattr(arm_const,'UC_ARM_REG_'+k.upper()),v)
    mu.reg_write(UC_ARM_REG_LR,RET|1)
    mu.emu_start(start|1,until,count=20000)
from unicorn import arm_const
print('--- 1. list opens (0x16fba mode 1): 3 VFO rows, cursor row from radio+0x142 ---')
for code,row in ((0,0),(1,1),(2,2),(3,3),(4,4),(130,130)):
    mu=emu(); stubs(mu,{0x932c:lambda m:ret(m),0x16f74:lambda m:ret(m)})
    mu.mem_write(RADIO+0x142,struct.pack('<H',code)); mu.mem_write(DLG+4,struct.pack('<I',RADIO))
    run(mu,0x16fba,RET,r0=DLG,r1=0,r2=1,sp=STK)
    n,sel=struct.unpack('<HH',mu.mem_read(L+6,4))
    check(f'code {code} -> {n} VFO rows, cursor row {sel} (want 3, {row})',n==3 and sel==row)
print('--- 2. row picked (0x1728e): passed on as selection code ---')
for row,code in ((0,0),(1,1),(2,2),(3,3),(10,10)):
    mu=emu(); mu.mem_write(L+6,struct.pack('<HH',3,row))
    run(mu,0x1728e,0x1729a,r4=L,sp=STK,r3=0)
    r3=mu.reg_read(UC_ARM_REG_R3)
    check(f'row {row} -> code {r3} (want {code})',r3==code)
print('--- 3. row labels (0x16d14): V1 V2 V3 then channel 1, 2 ---')
labels=[]
def spr(m):
    a=m.reg_read(UC_ARM_REG_R1); f=bytes(m.mem_read(a,8)).split(b'\0')[0].decode()
    labels.append(f.replace('%4d','%d').replace('%4d  ','%d').strip() % m.reg_read(UC_ARM_REG_R2) if '%' in f else f); ret(m)
mu=emu(); mu.mem_write(L+6,struct.pack('<H',3))
stubs(mu,{0x565d0:spr,0x493cc:lambda m:ret(m,0x20004000),0x46750:lambda m:ret(m),0x46d1e:lambda m:ret(m,0),0x4718e:lambda m:ret(m)})
sp=STK; mu.mem_write(sp,struct.pack('<II',5,0))
run(mu,0x16d14,RET,r0=DLG,r1=1,r2=0,r3=0,sp=sp)
check(f'labels {labels} == V1 V2 V3 1 2',[l.strip() for l in labels]==['V1','V2','V3','1','2'])
print('RESULT:','ALL CHECKS PASS' if ok else 'FAILURES PRESENT')
