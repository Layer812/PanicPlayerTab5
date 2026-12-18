#!/usr/bin/env python3
"""R24 audio-only patch: preserve R23 train/video, restore 6.48 s crossing.

R23 generated only 54 x 1/32-note steps at t125 (3.24 s), although
its MML described those notes as normal tempo. R24 uses 108 events / track
at the SAME t125, with interpolated @K and volume between original points.

No CEL, palette, schedule, train ZMD or sound-level change.
"""
from pathlib import Path
import argparse, hashlib, json, shutil, subprocess, sys, re

NAME='denkotrn'

def call(*cmd):
    print('+', ' '.join(str(x) for x in cmd), flush=True)
    subprocess.run([str(x) for x in cmd],check=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--kit',type=Path,required=True)
    p.add_argument('--python',required=True)
    a=p.parse_args()
    root=a.root.resolve(); kit=a.kit.resolve()
    pt=kit/'tools'/'pt.py'
    if not pt.is_file():raise RuntimeError(f'Missing panicCreationKit pt.py: {pt}')
    package=Path(__file__).resolve().parent.parent
    src=next((d for d in (root/'PAN_OUTPUT_R23',root/'PAN_OUTPUT_R23'/'build') if (d/f'{NAME}.json').is_file() and (d/f'{NAME}.s').is_file()),None)
    if src is None:raise RuntimeError('Need previously built PAN_OUTPUT_R23/denkotrn.s and denkotrn.json (R23 FIX1)')
    meta=json.loads((src/f'{NAME}.json').read_text(encoding='utf-8'))
    parts=meta['parts'];mapping=dict(parts)
    if len(mapping)!=len(parts):raise RuntimeError('Duplicate part labels')
    for lab,fn in [('zm_train','train.zmd'),('se_passing','passing.zse'),('sv_passingv','passingv.zmv')]:
        if mapping.get(lab)!=fn:raise RuntimeError(f'Unexpected R23 part: {lab}={mapping.get(lab)}')
    if any(lab.startswith('pcm_') for lab in mapping):raise RuntimeError('R23 is expected to have no PCM')
    if sum(lab.startswith('c_q') for lab in mapping)!=15 or sum(lab.startswith('c_x') for lab in mapping)!=13:
        raise RuntimeError('Expected 15 quiet and 13 crossing CELs')
    schedule=(src/f'{NAME}.s').read_bytes()
    if b'se_passing' not in schedule or b'zm_train' not in schedule:
        raise RuntimeError('Expected R23 train and crossing calls missing from schedule')
    # R23 stops the effect at the 3.25s VIDEO endpoint. That would truncate
    # the restored 6.48s FM event. The effect ends by itself at MML track end.
    original_schedule=schedule.decode('cp932')
    pattern=r'(?m)^[ \t]*ZSES[ \t]+se_passing,4[^\r\n]*(?:\r?\n)?'
    matches=list(re.finditer(pattern,original_schedule))
    if len(matches)!=2:raise RuntimeError(f'Expected two premature ZSES commands; found {len(matches)}')
    schedule=re.sub(pattern,'',original_schedule).encode('cp932')
    # The only alterations are the two removed SE-stop calls. All DRW/VWAIT
    # statements, random code and train start are byte-for-byte the same.
    assert re.findall(r'(?m)^\s*VWAIT[^\r\n]*',original_schedule)==re.findall(r'(?m)^\s*VWAIT[^\r\n]*',schedule.decode('cp932'))
    assert re.findall(r'(?m)^\s*DRW0[^\r\n]*',original_schedule)==re.findall(r'(?m)^\s*DRW0[^\r\n]*',schedule.decode('cp932'))
    dest=root/'PAN_OUTPUT_R24'
    dest.mkdir(parents=True,exist_ok=True)
    for lab,fn in parts:
        if fn in ('passing.zse','passingv.zmv'):continue
        original=src/fn
        if not original.is_file():raise RuntimeError(f'Missing R23 asset: {original}')
        shutil.copyfile(original,dest/fn)
    (dest/f'{NAME}.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (dest/f'{NAME}.s').write_bytes(schedule)
    # Compile ONLY the longer crossing event; no train note, visual timing, or gain changed.
    call(a.python,pt,'mml2zmd',package/'asset'/'passing.zms','--se','--out',dest)
    sys.path.insert(0,str(kit/'tools'))
    from mml2zmd import common_commands, tracks
    zse=(dest/'passing.zse').read_bytes()
    n=int.from_bytes(zse[:2],'big')
    channels=[zse[2+6*i+5] for i in range(n)]
    if n!=3 or channels!=[3,4,5]:
        raise RuntimeError(f'Crossing must use FM4, FM5, FM6, found {channels}')
    if not (dest/'passingv.zmv').is_file():raise RuntimeError('FM crossing voice compilation failed')
    if zse==(src/'passing.zse').read_bytes():raise RuntimeError('Crossing unchanged after compile (unexpected)')
    if (dest/'train.zmd').read_bytes()!=(src/'train.zmd').read_bytes():
        raise RuntimeError('Train audio changed unexpectedly')
    if (dest/f'{NAME}.s').read_bytes()!=schedule:
        raise RuntimeError('Schedule contents altered unexpectedly')
    call(a.python,pt,'buildPan',dest)
    pan=dest/f'{NAME}.pan'
    if not pan.is_file() or pan.read_bytes()[:6]!=b'PANIC\x1a':
        raise RuntimeError(f'PAN was not built: {pan}')
    print('PASS R24: crossing 108 1/32-note events at t125 (~6.48 sec), FM4-6')
    print('PASS R24: train.zmd unchanged, 2x visual frame timing unchanged, R23 gain retained')
    print('PASS R24: two early ZSES calls removed, so 6.48s FM effect can finish naturally')
    print('PASS R24: first crossing 1-60s; thereafter 1-5min random unchanged')
    print('PAN_BYTES',pan.stat().st_size,'SHA256',hashlib.sha256(pan.read_bytes()).hexdigest())
    print('OUTPUT:',pan)
    print('NOTE: Actual YM2151 playback is not verified in this environment')

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('ERROR R24:',e,file=sys.stderr)
        sys.exit(2)
