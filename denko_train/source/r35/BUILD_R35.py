#!/usr/bin/env python3
"""R35: repair illegal 68000 instructions embedded inside R34 PANIC schedule.

No re-encoding, no MML changes, no modification of any earlier PAN output.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

NAME = 'denkotrn'


def patch_asm(src: bytes) -> bytes:
    # Assert source identity: never silently patch a different revision.
    raw = src.decode('cp932')
    newline = '\r\n' if '\r\n' in raw else '\n'
    s = raw.replace('\r\n', '\n')
    if '* DENKO R34 / masked CEL FIX' not in s:
        raise RuntimeError('Not an R34 schedule: refusing to patch another version')
    if s.count('\nend_player:\n') != 1 or s.count('\nfg_get:\n') != 1:
        raise RuntimeError('R34 scheduling labels changed; refusing patch')
    if s.count('\tEXIT\n') != 1:
        raise RuntimeError('Unexpected EXIT count; refusing patch')
    before, after = s.split('\nend_player:\n', 1)
    # Only the 10 unguarded CPU instructions in the PANIC command stream.
    expected_counts = {0: 4, 1: 2, 2: 2, 3: 2}
    changed = 0
    for state, count in expected_counts.items():
        old = f'\tmove.w\t#{state},fg_state'
        actual = before.count(old)
        if actual != count:
            raise RuntimeError(f'R34 state #{state} has {actual} inline assignments; expected {count}')
        before = before.replace(old, f'\tBSUB\tfg_set_{state}')
        changed += count
    if re.search(r'(?m)^[ \t]*(?:move|movem|rts|bsr|beq|bne|clr|swap|divu|tst)\b', before, re.I):
        raise RuntimeError('Raw 68000 instruction still appears in PANIC command stream')
    if 'fg_set_0:' in after:
        raise RuntimeError('R35 patch already present: refusing to apply twice')
    setters = '\n'.join(
        f'fg_set_{state}:\n\tmove.w\t#{state},fg_state\n\trts\n'
        for state in expected_counts
    )
    # CPU code belongs AFTER the PANIC schedule's EXIT command, with the
    # other BSUB routines. These use real 68000 RTS (not PANIC's RTSB).
    after = after.replace('\nfg_get:\n', '\n' + setters + '\nfg_get:\n', 1)
    fixed = before + '\nend_player:\n' + after
    command_stream = fixed.split('\nend_player:\n', 1)[0]
    assert 'move.w\t#0,fg_state' not in command_stream
    assert command_stream.count('\tBSUB\tfg_set_') == changed == 10
    assert fixed.count('ZSEP\tse_passing,4') == 2
    assert fixed.count('ZMPL\tzm_train') == 1
    assert fixed.count('move.w\t#48,pose_left') == 1
    assert fixed.count('SCL1') == fixed.count('DRW1') == 0
    # Preserve original encoding and line endings.
    return fixed.replace('\n', newline).encode('cp932')


def sha(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--kit', required=True, type=Path)
    p.add_argument('--python', required=True)
    args=p.parse_args()
    root=args.root.resolve()
    kit=args.kit.resolve()
    pt=kit/'tools'/'pt.py'
    if not pt.is_file():raise RuntimeError('panicCreationKit tools/pt.py missing: '+str(pt))
    source=root/'PAN_OUTPUT_R34'
    if not (source/(NAME+'.s')).is_file() and (source/'build'/(NAME+'.s')).is_file():
        source=source/'build'
    for fn in (NAME+'.s',NAME+'.json'):
        if not (source/fn).is_file():raise RuntimeError('R34 input missing: '+str(source/fn))
    schedule=patch_asm((source/(NAME+'.s')).read_bytes())
    meta=json.loads((source/(NAME+'.json')).read_text('utf-8'))
    parts=meta['parts']
    labels=[item[0] for item in parts]
    if len(labels)!=len(set(labels)):raise RuntimeError('Duplicate R34 part labels')
    required=['pal','zm_train','se_passing','sv_passingv','c_fg_open','c_fg_blink','c_fg_smile','c_fg_raise']
    for label in required:
        if label not in labels:raise RuntimeError('Missing R34 part: '+label)
    for label,fn in parts:
        if not (source/fn).is_file():raise RuntimeError('Missing R34 asset: '+str(source/fn))
    target=root/'PAN_OUTPUT_R35'
    target.mkdir(parents=True,exist_ok=True)
    # Only files listed by the actual manifest; don't copy generated executable.
    for label,fn in parts:
        shutil.copyfile(source/fn,target/fn)
    shutil.copyfile(source/(NAME+'.json'),target/(NAME+'.json'))
    (target/(NAME+'.s')).write_bytes(schedule)
    for label,fn in parts:
        if sha(source/fn)!=sha(target/fn):raise RuntimeError('Asset changed unexpectedly: '+label)
    print('PASS: replaced 10 inline CPU instructions with BSUB fg_set_N',flush=True)
    print('PASS: preserved R34 CEL/FM bytes; no MML conversion',flush=True)
    cmd=[str(args.python),str(pt),'buildPan',str(target)]
    print('+',' '.join(cmd),flush=True)
    subprocess.run(cmd,check=True)
    pan=target/(NAME+'.pan')
    if not pan.is_file() or pan.read_bytes()[:6]!=b'PANIC\x1a':
        raise RuntimeError('R35 PAN not generated')
    print('PASS R35:',pan)
    print('BYTES:',pan.stat().st_size)
    print('SHA256:',sha(pan))
    print('NOTE: Guest execution and FM audio are not verified here.')

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('R35 ERROR:',e,file=sys.stderr)
        sys.exit(2)
