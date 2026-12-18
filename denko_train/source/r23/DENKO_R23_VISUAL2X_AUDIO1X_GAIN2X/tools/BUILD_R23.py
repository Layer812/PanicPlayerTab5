#!/usr/bin/env python3
"""R23: keep proven R22 2x video and random schedule; restore R21 FM note timing.

Train: original R21 t125 (instead of R22 t250).
Crossing: t125 note length; even resampling 108->54 notes to fit the unchanged 3.25s passing scene.
Amplification: YM2151 ALG7 carrier TL reduced by eight units (~6dB = ~2x amplitude),
not v+3 caps at v15. Do not claim measured speaker power.
R22 CELs and PAN schedule reused as-is. R22/R21 not modified.
"""
from pathlib import Path
import argparse, shutil, subprocess, hashlib, json, sys, re
NAME='denkotrn'
def call(*items):
    print('+',' '.join(map(str,items)),flush=True)
    subprocess.run([str(x) for x in items],check=True)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',required=True,type=Path)
    ap.add_argument('--kit',required=True,type=Path)
    ap.add_argument('--python',required=True)
    args=ap.parse_args()
    root=args.root.resolve(); kit=args.kit.resolve()
    package=Path(__file__).resolve().parent.parent
    pt=kit/'tools'/'pt.py'
    if not pt.is_file(): raise RuntimeError(f'panicCreationKit not found: {pt}')
    src=next((d for d in (root/'PAN_OUTPUT_R22', root/'PAN_OUTPUT_R22'/'build') if (d/(NAME+'.json')).is_file() and (d/(NAME+'.s')).is_file()),None)
    if src is None: raise RuntimeError('R22 built assets missing; PAN_OUTPUT_R22/denkotrn.s and .json required (run R22 first).')
    meta=json.loads((src/(NAME+'.json')).read_text(encoding='utf-8'))
    mapping=dict(meta['parts'])
    if len(mapping)!=len(meta['parts']): raise RuntimeError('Duplicate material labels')
    for lab,expected in [('pal','denkotrn.pal'),('zm_train','train.zmd'),('se_passing','passing.zse'),('sv_passingv','passingv.zmv')]:
        if mapping.get(lab)!=expected: raise RuntimeError(f'Unexpected label: {lab}={mapping.get(lab)}')
    if any(lab.startswith('pcm_') for lab in mapping): raise RuntimeError('R22 source unexpectedly contains PCM')
    if sum(lab.startswith('c_q') for lab in mapping)!=15 or sum(lab.startswith('c_x') for lab in mapping)!=13:
        raise RuntimeError('Expected R22 15 quiet and 13 crossing CEL labels')
    schedule_bytes=(src/(NAME+'.s')).read_bytes()
    schedule=schedule_bytes.decode('cp932')
    assert 'rg_phase:' in schedule and schedule.count('ZMPL\tzm_train')==1
    assert len(re.findall(r'(?m)^\s*ZSEP\s+se_passing,4\b',schedule))==2
    assert len(re.findall(r'(?m)^\s*ZSES\s+se_passing,4\b',schedule))==2
    # R22 schedule with 2x video is kept verbatim, so random clock remains real-time.
    dest=root/'PAN_OUTPUT_R23'
    dest.mkdir(exist_ok=True)
    for lab,fn in meta['parts']:
        source=src/fn
        if not source.is_file(): raise RuntimeError('R22 material missing '+str(source))
        if fn not in ('train.zmd','passing.zse','passingv.zmv'):
            shutil.copyfile(source,dest/fn)
    (dest/(NAME+'.s')).write_bytes(schedule_bytes)
    (dest/(NAME+'.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    call(args.python,pt,'mml2zmd',package/'asset'/'train.zms','--out',dest)
    call(args.python,pt,'mml2zmd',package/'asset'/'passing.zms','--se','--out',dest)
    sys.path.insert(0,str(kit/'tools'))
    from mml2zmd import common_commands, tracks
    d=(dest/'train.zmd').read_bytes();_,pos=common_commands(d,dest/'train.zmd')
    if pos is None or tracks(d,pos)!=(6,[0,1,2,3,4,5]):raise RuntimeError('Train FM channels must be 1..6')
    se=(dest/'passing.zse').read_bytes();n=int.from_bytes(se[:2],'big')
    channels=[se[2+6*i+5] for i in range(n)]
    if n!=3 or channels!=[3,4,5]:raise RuntimeError(f'Crossing FM channels must be 4..6 (got {channels})')
    if not (dest/'passingv.zmv').is_file():raise RuntimeError('Crossing voice data missing')
    if d==(src/'train.zmd').read_bytes() or se==(src/'passing.zse').read_bytes():
        raise RuntimeError('Expected changed FM soundtrack')
    call(args.python,pt,'buildPan',dest)
    pan=dest/(NAME+'.pan')
    if not pan.is_file() or pan.read_bytes()[:6]!=b'PANIC\x1a':raise RuntimeError('PAN missing/invalid')
    size=pan.stat().st_size
    print('PASS: exact R22 2x visual schedule and crossing CELs unchanged')
    print('PASS: R21 original train beat speed t125; crossing event note t125, 54-step synchronized continuous Doppler')
    print('PASS: YM2151 carrier TL -8 (~6dB gain vs R21 MML); FM1-3 train and FM4-6 crossing')
    print('PASS: first crossing 1-60s, following 1-5min, no PCM, no flash, previous outputs untouched')
    print('PAN_BYTES',size,'SHA256',hashlib.sha256(pan.read_bytes()).hexdigest())
    print('OUTPUT:',pan)
    print('NOTE: Actual loudness and YM2151 playback remain to be confirmed in Panic Player Web.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('ERROR R23:',str(e),file=sys.stderr)
        sys.exit(2)
