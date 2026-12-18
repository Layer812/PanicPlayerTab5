#!/usr/bin/env python3
"""Publish Denko authoring assets from an extracted handoff ZIP into Git.

No force push, resets, firmware writes, or third-party software downloads.
Only denko_train/source is touched; conflicting existing files are rejected.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

HERE=Path(__file__).resolve().parent
VERSIONS={
    'DenkoR34_MaskedLayers_FIX1':'r34',
    'DenkoR35_ScheduleFix':'r35',
    'DenkoR31_LayeredExpressions':'r31',
    'DenkoR29_RealTransparentLayers':'r29',
    'DenkoR24_Crossing_NormalTempo':'r24',
    'DenkoR23_FIX1':'r23',
    'DenkoR21_TrainLoop_Crossing13':'r21',
}

def run(*cmd,cwd):
    print('$',' '.join(map(str,cmd)),flush=True)
    subprocess.run(list(map(str,cmd)),cwd=cwd,check=True)

def out(*cmd,cwd):
    return subprocess.check_output(list(map(str,cmd)),cwd=cwd,text=True).strip()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--repo',type=Path,required=True)
    ap.add_argument('--no-push',action='store_true')
    args=ap.parse_args()
    repo=args.repo.resolve()
    if not (repo/'.git').exists():raise RuntimeError('Git clone is missing: '+str(repo))
    if out('git','rev-parse','--abbrev-ref','HEAD',cwd=repo)!='main':
        raise RuntimeError('Expected checked-out main branch; no change made')
    if out('git','status','--porcelain',cwd=repo):
        raise RuntimeError('Working tree is dirty; no change made')
    run('git','pull','--ff-only','origin','main',cwd=repo)
    jobs=[]
    authoring=HERE/'authoring'
    for src in sorted(authoring.rglob('*')):
        if not src.is_file():continue
        rel=src.relative_to(authoring)
        if rel.parts[0] not in VERSIONS:raise RuntimeError('Unknown authoring archive: '+rel.parts[0])
        dest=repo/'denko_train'/'source'/VERSIONS[rel.parts[0]]/Path(*rel.parts[1:])
        jobs.append((src,dest))
    history=HERE/'history_sources'
    for src in sorted(history.rglob('*')):
        if not src.is_file():continue
        dest=repo/'denko_train'/'source'/'history'/src.relative_to(history)
        jobs.append((src,dest))
    pending=[]
    for src,dest in jobs:
        if not dest.resolve().is_relative_to(repo):raise RuntimeError('Unsafe target: '+str(dest))
        if dest.exists():
            if dest.read_bytes()!=src.read_bytes():
                raise RuntimeError('Conflicting file; refusing overwrite: '+str(dest))
            continue
        pending.append((src,dest))
    for src,dest in pending:
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(src,dest)
    run('git','add','--','denko_train/source',cwd=repo)
    staged=out('git','diff','--cached','--name-only',cwd=repo)
    if not staged:
        print('Source files already present. No commit needed.')
        return
    run('git','commit','-m','source: archive Denko Train authoring assets and historical scripts',cwd=repo)
    if not args.no_push:
        run('git','push','origin','main',cwd=repo)
    print('New source files:',len(pending),'— no force push or flash')

if __name__=='__main__':
    try:main()
    except Exception as exc:
        print('SOURCE PUBLISH ERROR:',exc,file=sys.stderr)
        sys.exit(2)
