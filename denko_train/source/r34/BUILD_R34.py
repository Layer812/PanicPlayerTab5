#!/usr/bin/env python3
"""Denko Train R34: actual masked CEL writes using a_enc R-mode.

G0: scenery, pole, crossing, foreground CELs composited in that order into the hidden page.
G1: unused, because the R31 browser screenshot showed no G1 background.
All graphics drawn to the currently hidden 256x256 page then scroll swapped.
Background position advances during the crossing, so poles do not rewind.
R24 FM music and effect are copied byte-for-byte, not edited or recompiled.
Actual sound and graphics behavior require execution under PANIC.X.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image
import numpy as np

NAME='denkotrn'
ASSETS=Path(__file__).resolve().parent.parent/'assets'


def payload_palette(images: dict[str,Image.Image]):
    """Use ONE X68000 graphics palette, including transparency index 0."""
    thumbs=[]
    for im in images.values():
        rgba=im.convert('RGBA')
        rgba_bg=Image.new('RGBA',rgba.size,(0,0,0,255))
        rgba_bg.alpha_composite(rgba)
        thumbs.append(rgba_bg.convert('RGB').resize((128,128)))
    cols=5;rows=(len(thumbs)+cols-1)//cols
    sheet=Image.new('RGB',(cols*128,rows*128))
    for i,thumb in enumerate(thumbs):sheet.paste(thumb,((i%cols)*128,(i//cols)*128))
    quantized=sheet.quantize(colors=254,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    raw=quantized.getpalette()[:254*3]
    raw += [0]*max(0,254*3-len(raw))
    words=[1,0]
    for i in range(254):
        r,g,b=raw[3*i:3*i+3]
        rr=(r*31+127)//255;gg=(g*31+127)//255;bb=(b*31+127)//255
        words.append((gg<<11)|(rr<<6)|(bb<<1))
    pal_bytes=np.asarray([255]+words,dtype='>u2').tobytes()
    out={}
    for label,im in images.items():
        rgba=np.array(im.convert('RGBA'))
        rgb=Image.fromarray(rgba[:,:,:3],'RGB')
        qr=rgb.quantize(palette=quantized,dither=Image.Dither.NONE)
        arr=np.asarray(qr,dtype=np.uint8).copy()+2
        arr[rgba[:,:,3]<128]=0
        out[label]=arr
    return pal_bytes,out


def read_assets():
    def load(name):
        p=ASSETS/name
        if not p.is_file(): raise RuntimeError('R34 source PNG missing: '+str(p))
        im=Image.open(p).convert('RGBA')
        if im.size != (256,256): raise RuntimeError('Expected 256x256: '+name)
        return im
    interior=load('INTERIOR.png')
    images={}
    for k in ('open','blink','smile','raise'):
        images['fg_'+k]=Image.alpha_composite(interior,load('DENKO_'+k.upper()+'.png'))
    for k in range(15):
        images[f'bg_{k:02d}']=load(f'SCENERY_{k:02d}.png')
        images[f'pole_{k:02d}']=load(f'NEAR_POLE_{k:02d}.png')
    for k in range(13):images[f'cross_{k:02d}']=load(f'CROSSING_{k:02d}.png')
    return images


def drivers():
    return '''
* --- R31 pseudorandom counters: first crossing ~1..60s, later ~1..5min ---
rg_init:
\tmovem.l\td0,-(sp)
\tmove.l\t#$4fc2a197,rg_state
\tmoveq\t#0,d0
\tmove.w\t$2c8(a6),d0
\teor.l\td0,rg_state
\tbsr\trg_rng
\tandi.l\t#$0000ffff,d0
\tdivu\t#236,d0
\tswap\td0
\taddi.w\t#4,d0
\tmove.w\td0,rg_count
\tmovem.l\t(sp)+,d0
\trts
rg_reset:
\tmovem.l\td0,-(sp)
\tbsr\trg_rng
\tandi.l\t#$0000ffff,d0
\tdivu\t#961,d0
\tswap\td0
\taddi.w\t#240,d0
\tmove.w\td0,rg_count
\tmovem.l\t(sp)+,d0
\trts
rg_tick:
\tsubq.w\t#1,rg_count
\tbne.s\trg_none
\tmoveq\t#1,d7
\trts
rg_none:
\tmoveq\t#0,d7
\trts
rg_rng:
\tmove.l\trg_state,d0
\tlsr.l\t#1,d0
\tbcc.s\trg_no_xor
\teori.l\t#$80200003,d0
rg_no_xor:
\tmove.l\td0,rg_state
\trts

* --- R31 scenery motion state: continuous across a crossing ---
bg_next:
\tmoveq\t#0,d7
\tmove.w\tbg_phase,d7
\taddq.w\t#1,bg_phase
\tcmpi.w\t#15,bg_phase
\tblo.s\tbg_return
\tclr.w\tbg_phase
bg_return:
\trts

* --- R31 expressive character state ---
* D7 return: 0 no change; 1 open; 2 blink; 3 smile; 4 raise hand.
act_init:
\tmovem.l\td0,-(sp)
\tmove.l\t#$65a21bad,bk_state
\tmove.l\t#$38e3f147,pose_state
\tmoveq\t#0,d0
\tmove.w\t$2c8(a6),d0
\teor.l\td0,bk_state
\teor.l\td0,pose_state
\tbsr\tbk_new
\tmove.w\t#30,pose_count
\tclr.w\tpose_left
\tmovem.l\t(sp)+,d0
\trts
act_tick:
\tmovem.l\td0,-(sp)
\ttst.w\tpose_left
\tbeq.s\tact_idle
\tsubq.w\t#1,pose_left
\tbne.s\tact_none
\tmoveq\t#1,d7
\tbra.s\tact_done
act_idle:
\tsubq.w\t#1,bk_count
\tbne.s\tact_check_pose
\tbsr\tbk_new
\tmoveq\t#2,d7
\tbra.s\tact_done
act_check_pose:
\tsubq.w\t#1,pose_count
\tbne.s\tact_none
\tbsr\tpose_new
\tbsr\tpose_rng
\tbtst\t#0,d0
\tbeq.s\tact_smile
\tmove.w\t#6,pose_left
\tmoveq\t#4,d7
\tbra.s\tact_done
act_smile:
\tmove.w\t#48,pose_left
\tmoveq\t#3,d7
\tbra.s\tact_done
act_none:
\tmoveq\t#0,d7
act_done:
\tmovem.l\t(sp)+,d0
\trts
bk_new:
\tmove.l\tbk_state,d0
\tlsr.l\t#1,d0
\tbcc.s\tbk_noxor
\teori.l\t#$80200003,d0
bk_noxor:
\tmove.l\td0,bk_state
\tandi.l\t#$0000ffff,d0
\tdivu\t#21,d0
\tswap\td0
\taddi.w\t#12,d0
\tmove.w\td0,bk_count
\trts
pose_rng:
\tmove.l\tpose_state,d0
\tlsr.l\t#1,d0
\tbcc.s\tpose_no_xor
\teori.l\t#$80200003,d0
pose_no_xor:
\tmove.l\td0,pose_state
\trts
pose_new:
\tbsr\tpose_rng
\tandi.l\t#$0000ffff,d0
\tdivu\t#73,d0
\tswap\td0
\taddi.w\t#48,d0
\tmove.w\td0,pose_count
\trts
\t.even
rg_state:\t.dc.l\t$4fc2a197
rg_count:\t.dc.w\t120
bg_phase:\t.dc.w\t1
bk_state:\t.dc.l\t$65a21bad
bk_count:\t.dc.w\t16
pose_state:\t.dc.l\t$38e3f147
pose_count:\t.dc.w\t30
pose_left:\t.dc.w\t0
'''


def schedule():
    """R34: single logical G0 8-bit graphics page, two draw buffers.

    R31 exposed the foreground in G0 but the scenery painted in G1 did not
    appear in the reported browser output. Never require simultaneous G0/G1.
    Each visible frame is assembled from distinct CELs in hidden G0 buffer:
    scenery (opaque) -> independent pole -> independent crossing -> foreground.
    Transparency is *palette index zero*, not RGB black.
    """
    L=['* DENKO R34 / masked CEL FIX: overlay indexes never clear background',
       '* G0 hidden 256x256 viewport, draw independent assets then flip SCL0',
       '* R31 expressions and R32 smile duration (~12 seconds) retained',
       '\t.include\tsch.h','\t.include\tvwait.h','\t.include\tzmusic.h','',
       '\tTMON','\tGPAL\tpal','\tTMWA\t1',
       '\tBSUB\trg_init','\tBSUB\tact_init','\tVWINIT',
       '\tZMVS\tsv_passingv','\tZMPL\tzm_train',
       # first frame must be complete BEFORE scroll/visibility switch
       '\tDRW0\t0,0,c_bg_00','\tDRW0\t0,0,c_pole_00',
       '\tDRW0\t0,0,c_fg_open','\tSCL0\t0,0',
       '\tGOTO\tmain_0','']
    for visible,hidden in [(0,256),(256,0)]:
        L += [f'main_{visible}:',
              # expression control on each quarter-second frame
              '\tBSUB\tact_tick',
              f'\tIFEQ\t1,act_open_{hidden}',
              f'\tIFEQ\t2,act_blink_{hidden}',
              f'\tIFEQ\t3,act_smile_{hidden}',
              f'\tIFEQ\t4,act_raise_{hidden}',
              f'\tGOTO\tact_ready_{hidden}',
              f'act_open_{hidden}:',
              '\tmove.w\t#0,fg_state',
              f'\tGOTO\tact_ready_{hidden}',
              f'act_blink_{hidden}:',
              '\tmove.w\t#1,fg_state',
              f'\tGOTO\tact_ready_{hidden}',
              f'act_smile_{hidden}:',
              '\tmove.w\t#2,fg_state',
              f'\tGOTO\tact_ready_{hidden}',
              f'act_raise_{hidden}:',
              '\tmove.w\t#3,fg_state',
              f'act_ready_{hidden}:',
              '\tBSUB\tbg_next',
              f'\tGSUB\tdraw_bg_{hidden}',
              f'\tGSUB\tdraw_fg_{hidden}',
              f'\tSCL0\t{hidden},0',
              # separate blink span: 5 ticks closed, then 9 ticks open
              '\tBSUB\tfg_get',
              f'\tIFEQ\t1,blink_restore_{hidden}',
              '\tVWAIT\t14',
              f'\tGOTO\tframe_done_{hidden}',
              f'blink_restore_{hidden}:',
              '\tVWAIT\t5',
              f'\tDRW0\t{hidden},0,c_fg_open',
              '\tmove.w\t#0,fg_state',
              '\tVWAIT\t9',
              f'frame_done_{hidden}:',
              '\tBSUB\trg_tick',
              f'\tIFEQ\t1,pass_from_{hidden}',
              f'\tGOTO\tmain_{hidden}','']
    # Draw background and near pole INDEPENDENTLY. The panorama clears the
    # previous contents, so any disappearing pole/crossing cannot leave ghosts.
    for page in (0,256):
        L.append(f'draw_bg_{page}:')
        for i in range(15): L.append(f'\tIFEQ\t{i},bg_{page}_{i:02d}')
        L.append('\tRTSB')
        for i in range(15):
            L += [f'bg_{page}_{i:02d}:',
                  f'\tDRW0\t{page},0,c_bg_{i:02d}',
                  f'\tDRW0\t{page},0,c_pole_{i:02d}',
                  '\tRTSB']
        L.append('')
        L += [f'draw_fg_{page}:',
              '\tBSUB\tfg_get',
              f'\tIFEQ\t0,fg_open_{page}',
              f'\tIFEQ\t1,fg_blink_{page}',
              f'\tIFEQ\t2,fg_smile_{page}',
              f'\tIFEQ\t3,fg_raise_{page}',
              f'fg_open_{page}:',
              f'\tDRW0\t{page},0,c_fg_open', '\tRTSB',
              f'fg_blink_{page}:',
              f'\tDRW0\t{page},0,c_fg_blink', '\tRTSB',
              f'fg_smile_{page}:',
              f'\tDRW0\t{page},0,c_fg_smile', '\tRTSB',
              f'fg_raise_{page}:',
              f'\tDRW0\t{page},0,c_fg_raise', '\tRTSB','']
    # Crossing: don't reset scenery phase. On every frame, redraw the
    # background, overlay just crossing/pole, then the independent foreground.
    for visible in (0,256):
        hidden=256-visible
        L += [f'pass_from_{visible}:','\tZSEP\tse_passing,4']
        for i in range(13):
            page=hidden if i%2==0 else visible
            L += ['\tBSUB\tbg_next',f'\tGSUB\tdraw_bg_{page}',
                  f'\tDRW0\t{page},0,c_cross_{i:02d}',
                  f'\tGSUB\tdraw_fg_{page}',
                  f'\tSCL0\t{page},0','\tVWAIT\t14']
        L += ['\tBSUB\tbg_next',f'\tGSUB\tdraw_bg_{visible}',
              f'\tGSUB\tdraw_fg_{visible}',
              f'\tSCL0\t{visible},0','\tVWAIT\t14',
              '\tBSUB\trg_reset',f'\tGOTO\tmain_{visible}','']
    L += ['end_player:','\tZMST','\tDEND','\tEXIT','',drivers(),
          # own foreground state; no G1 frame registration at all
          'fg_get:', '\tmoveq\t#0,d7', '\tmove.w\tfg_state,d7', '\trts',
          '\t.even','fg_state:\t.dc.w\t0','',
          '\t.include\tvwait.s','\t.include\tzmusic.s',
          '\t.include\tdenkotrn_d.h','\t.end','']
    source='\r\n'.join(L).encode('cp932')
    assert source.count(b'ZSEP\tse_passing,4')==2
    assert b'SCL1' not in source and b'DRW1' not in source
    assert b'move.w\t#48,pose_left' in source
    assert source.count(b'c_fg_smile')>=2
    return source



def masked_cel(image: np.ndarray) -> bytes:
    """Encode a universal masked CEL using a_enc/PANIC.X GDRW semantics.

    Fully-transparent rows: $1E/$20 (skip without touching destination).
    Mixed rows: $22 (in-place modification of nontransparent positions only).
    Fully-opaque rows: $02/$18/$1A/$1C (normal compressed write).
    Thus 0 never overwrites the existing background, while the many solid
    seat/interior rows are encoded efficiently. All other scenery is dynamic.
    """
    if image.shape!=(256,256) or image.dtype!=np.uint8:
        raise RuntimeError('Masked CEL expects 256x256 uint8 palette indices')
    out=bytearray(b'\x00\x04')
    y=0
    while y<256:
        row=image[y]
        count=int(np.count_nonzero(row))
        if count==0:
            n=1
            while y+n<256 and not np.any(image[y+n]) and n<256:n+=1
            if n==1:out.append(0x1e)
            else:out.extend((0x20,n-1))
            y+=n
            continue
        if count==256:
            if np.all(row==row[0]):
                out.extend((0x02,int(row[0])))
            else:
                # Standard a_enc RLE ($18) is much smaller than $22 for
                # solid areas. A long run is chunked to max 112 pixels.
                rle=bytearray()
                x=0
                while x<256:
                    c=int(row[x]);e=x+1
                    while e<256 and int(row[e])==c:e+=1
                    n=e-x
                    while n>0x71:
                        rle.extend((c,0))
                        n-=0x70
                    code=((-(n+15))&255) if n&1 else (0x70-n)
                    rle.extend((c,code))
                    x=e
                rle.extend((0,0x7e))
                if len(rle)<256:
                    out.append(0x18)
                    out.extend(rle)
                else:
                    # Row literal parity: the pixel bytes must start even.
                    # $1A is one-byte prefix, $1C is a two-byte prefix.
                    if len(out)&1:out.append(0x1a)
                    else:out.extend((0x1c,0))
                    out.extend(row.tobytes())
            y+=1
            continue
        # Mixed: emit only non-zero pixel updates, not a full CEL row.
        out.append(0x22)
        for offset in (0,128):
            pos=np.flatnonzero(row[offset:offset+128])
            n=len(pos)
            if n==0:out.append(0)
            else:
                out.append(2*(128-n)+1)
                for x in pos:
                    out.extend((int(x)*2,int(row[offset+int(x)])))
        y+=1
    out.append(0)
    if len(out)&1:out.append(0)
    return bytes(out)


def verify_masked_cel(a_enc, blob:bytes, overlay:np.ndarray, name:str):
    """Check actual a_enc decoding over DIFFERENT existing page contents."""
    rows=np.arange(256*256,dtype=np.uint32).reshape(256,256)
    for seed in (17,113,239):
        baseline=((rows*73+seed*97)%255+1).astype('uint8')
        expect=baseline.copy();expect[overlay!=0]=overlay[overlay!=0]
        target=baseline.copy()
        decoded, modes, end, count=a_enc.decode_rows(blob,target,0,baseline.copy())
        if count!=256 or not np.array_equal(decoded,expect):
            mismatches=np.count_nonzero(decoded!=expect)
            raise RuntimeError(f'R34 masked CEL failed {name} / seed={seed} / mismatches={mismatches}')
    if blob[0:2]!=b'\x00\x04':raise RuntimeError(name+' header invalid')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',required=True,type=Path)
    ap.add_argument('--kit',required=True,type=Path)
    ap.add_argument('--python',required=True)
    args=ap.parse_args()
    root=args.root.resolve(); kit=args.kit.resolve();pt=kit/'tools'/'pt.py'
    if not pt.is_file():raise RuntimeError('panicCreationKit missing: '+str(pt))
    src=next((p for p in (root/'PAN_OUTPUT_R24',root/'PAN_OUTPUT_R24'/'build') if (p/'denkotrn.json').is_file() and (p/'train.zmd').is_file()),None)
    if src is None:raise RuntimeError('Existing R24 assets needed: PAN_OUTPUT_R24 with train.zmd / passing.zse / passingv.zmv')
    sys.path.insert(0,str(kit/'tools'))
    import a_enc
    imgs=read_assets()
    pal,indices=payload_palette(imgs)
    out=root/'PAN_OUTPUT_R34';out.mkdir(parents=True,exist_ok=True)
    (out/'denkotrn.pal').write_bytes(pal)
    parts=[['pal','denkotrn.pal']]
    for label,img in indices.items():
        fn=label+'.cel'
        if label.startswith(('fg_','pole_','cross_')):
            data=masked_cel(img)
            verify_masked_cel(a_enc,data,img,label)
        else:
            data=a_enc.encode(img)
            if len(data)%2:data+=b'\0'
            actual,_,_=a_enc.decode(data)
            if not np.array_equal(actual,img):raise RuntimeError('CEL roundtrip failed: '+label)
        (out/fn).write_bytes(data)
        parts.append(['c_'+label,fn])
    for lab,f in [('zm_train','train.zmd'),('se_passing','passing.zse'),('sv_passingv','passingv.zmv')]:
        p=src/f
        if not p.is_file():raise RuntimeError('Missing R24 FM asset: '+str(p))
        shutil.copyfile(p,out/f)
        parts.append([lab,f])
    (out/'denkotrn.json').write_text(json.dumps({'name':NAME,'parts':parts},indent=2)+'\n',encoding='utf-8')
    (out/'denkotrn.s').write_bytes(schedule())
    print('R34: 4 character states / 15 scenery / 15 MASKED poles / 13 MASKED crossings',flush=True)
    print('R34: R24 FM track/effect copied unchanged; not an audio fix',flush=True)
    subprocess.run([str(args.python),str(pt),'buildPan',str(out)],check=True)
    pan=out/'denkotrn.pan'
    if not pan.is_file() or pan.read_bytes()[:6]!=b'PANIC\x1a':raise RuntimeError('PAN build missing')
    print('R34 PAN:',pan,'bytes',pan.stat().st_size,'SHA256',hashlib.sha256(pan.read_bytes()).hexdigest(),flush=True)
    print('PASS: masked CEL decoded correctly over 3 different page contents for every overlay')
    print('NOTE: PANIC.X real-time output and FM sound remain unverified')

if __name__=='__main__':
    try:main()
    except Exception as e:
        print('R34 ERROR:',str(e),file=sys.stderr)
        sys.exit(2)
