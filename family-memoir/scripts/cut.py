"""Render a simple local memoir timeline. Does not call any cloud service."""
import sys
sys.dont_write_bytecode=True
import argparse
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote
from project import EDIT, DOC, require, probe, digest, local, check
from memoir_trace import inspect, load_plan

def run(folder,*args):
    subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-n',*map(str,args)],cwd=folder,check=True)

def clock(ms):
    sec,ms=divmod(ms,1000)
    h,sec=divmod(sec,3600)
    m,s=divmod(sec,60)
    return f'{h:02}:{m:02}:{s:02},{ms:03}'

def page(movie,title,chapters):
    buttons=''.join(f'<button data-t="{t/1000}">{clock(t)[:8]}　{html.escape(label)}</button>' for t,label in chapters)
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title>
<style>body{{margin:4vw auto;width:min(94%,1250px);background:#171611;color:#f7eedc;font:17px/1.6 system-ui}}
h1{{font:600 2em serif}}main{{display:grid;grid-template-columns:3fr 1fr;gap:1em}}video{{width:100%;background:black}}
nav{{max-height:62vh;overflow:auto}}button{{display:block;text-align:left;border:0;background:none;padding:1em;color:#ebd1a3;width:100%;font:inherit;cursor:pointer}}
button:hover,button.on{{background:#483825}}@media(max-width:820px){{main{{display:block}}}}</style>
<h1>{html.escape(title)}</h1><main><video aria-label="审阅视频" playsinline controls preload="metadata" src="{quote(movie.name)}"></video><nav aria-label="章节跳转">{buttons}</nav></main>
<p role="status" id="notice"></p>
<script>const v=document.querySelector('video'),list=[...document.querySelectorAll('button')];
const note=document.querySelector('#notice');
function unavailable(){{note.textContent='视频暂时无法播放。请确认同名 MP4 和本页放在一起，或使用本地播放器打开。'}}
v.onerror=unavailable;if(v.error)unavailable();
for(const el of list)el.onclick=()=>{{v.currentTime=Number(el.dataset.t);v.play().catch(unavailable)}};
v.ontimeupdate=()=>{{const active=list.filter(x=>+x.dataset.t<=v.currentTime+.01).pop();for(const x of list)x.classList.toggle('on',x===active)}};</script></html>"""

def render(root,plan):
    require(isinstance(plan,dict) and isinstance(plan.get('name'),str),'时间线必须提供带版本号的 name')
    require(isinstance(plan.get('shots'),list) and plan['shots'],'shots 必须是非空镜头列表')
    if 'people' in plan or 'facts' in plan:
        for warning in inspect(plan)['全表提醒']:
            print('审片提醒：' + warning, file=sys.stderr)
    out=local(root,EDIT)
    require(out.is_dir() and (root/DOC).is_dir(),'请先初始化工程')
    name=plan['name']
    require(re.fullmatch(r'[^\\/:*?"<>|\x00-\x1f]+_v[1-9]\d*',name),'成片名需以 _v1 等版本号结束，不含路径')
    outputs=[local(out,name+s) for s in ('.mp4','.srt','.html','.sources.json')]
    for p in outputs:
        require(not p.exists(),f'目标已存在，请换版本号 {p.name}')
    title=plan.get('title',name)
    require(plan.get('shots'),'缺少 shots')
    material={}
    def media(rel):
        p=local(root,rel)
        require(p.is_file(),p)
        require(p.suffix.lower() in '.png .jpg .jpeg .webp .mp4 .mov .mkv .m4v .webm .wav .mp3 .m4a .flac .aac'.split(),p)
        if p not in material:
            material[p]=digest(p)
        return p
    cues,chapters,parts=[],[],[]
    total=0
    with tempfile.TemporaryDirectory(prefix='memoir_',dir=out) as folder:
        tmp=Path(folder)
        for i,shot in enumerate(plan['shots']):
            require(isinstance(shot,dict) and shot.get('file') and 'seconds' in shot,
                    f'第 {i+1} 镜需要 file 和 seconds。访谈及审查示例不能直接出片')
            src=media(shot['file'])
            frames=round(25*float(shot['seconds']))
            require(frames>0,'镜头秒数须大于零')
            ms=frames*40
            duration=ms/1000
            start=float(shot.get('in',0))
            require(start>=0,'负入点')
            label=shot.get('chapter') or (title if not i else None)
            if label:
                require(isinstance(label,str) and '\n' not in label and '\r' not in label,'章节标题需单行')
                chapters.append((total,label))
            for a,b,text in shot.get('captions',[]):
                lo,hi=round(float(a)*1000),round(float(b)*1000)
                require(0<=lo<hi<=ms and (not cues or total+lo>=cues[-1][1]),f'第 {i+1} 镜字幕越界或重叠')
                require(text.strip() and '\n\n' not in text and '\r' not in text,'字幕内容错误')
                cues.append((total+lo,total+hi,text.strip()))
            still=src.suffix.lower() in {'.png','.jpg','.jpeg','.webp'}
            require(not still or not start,'静图无入点')
            args=['-loop','1','-framerate','25'] if still else ['-ss',start]
            args+=['-i',src]
            info=probe(src)
            require(any(t['codec_type']=='video' for t in info['streams']),src)
            if not still:
                length=float(info['format']['duration'])
                require(start+duration<=length+.021,f'第 {i+1} 镜素材不足，请补镜或调整长度')
            voice=shot.get('voice')
            if not voice and not shot.get('live') and (shot.get('narration') or
                    any('旁白' in parts for parts in shot.get('uses',{}).values())):
                print(f'审片提醒：第 {i+1} 镜有旁白标注但未提供 voice，此镜不会合成人声',file=sys.stderr)
            require(not (voice and shot.get('live')), '简单模式每镜只选原声或旁白，复杂混音请先制成单独音轨')
            if voice:
                wav=media(voice)
                delay=round(1000*float(shot.get('lead',0)))
                length=float(probe(wav)['format']['duration'])
                require(delay>=0 and length*1000+delay<=ms+1,f'第 {i+1} 镜旁白过长，禁止截尾')
                args+=['-i',wav]
                track='1:a:0'
            elif shot.get('live'):
                require(not still and any(t['codec_type']=='audio' for t in info['streams']),'所选原片缺音轨')
                track='0:a:0'
                delay=0
            else:
                args+=['-f','lavfi','-i','anullsrc=r=48000:cl=stereo']
                track='1:a:0'
                delay=0
            vf=('fps=25,scale=1920:1080:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1:flags=lanczos,'
                'pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x161410,format=yuv420p,setsar=1')
            af=f'aresample=48000,asetpts=PTS-STARTPTS,adelay={delay}:all=1,apad,atrim=duration={duration}'
            piece=f'clip{i:05}.mkv'
            run(tmp,*args,'-map','0:V:0','-map',track,'-vf',vf,'-af',af,'-t',duration,
                '-c:v','libx264','-preset','veryfast','-crf','15','-c:a','pcm_s16le','-ac','2','-ar','48000',piece)
            actual=int(subprocess.check_output(['ffprobe','-v','error','-count_packets','-select_streams','v:0',
                '-show_entries','stream=nb_read_packets','-of','csv=p=0',str(tmp/piece)]))
            require(actual==frames,f'第 {i+1} 镜实际帧数不足，调整入点或时长后重试')
            parts.append(f"file '{piece}'\nduration {duration:.3f}\n")
            total+=ms
        require(cues,'该模板用于带字幕的成片，请提供 captions')
        (tmp/'clips.txt').write_text(''.join(parts),'utf8')
        (tmp/'words.srt').write_text(''.join(f'{n}\n{clock(lo)} --> {clock(hi)}\n{txt}\n\n'
            for n,(lo,hi,txt) in enumerate(cues,1)),'utf8')
        meta=';FFMETADATA1\n'
        for (t,label),(end,_) in zip(chapters,chapters[1:]+[(total,'')]):
            escaped=re.sub(r'([\\;=#])',r'\\\1',label)
            meta+=f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={t}\nEND={end}\ntitle={escaped}\n'
        (tmp/'chapters.txt').write_text(meta,'utf8')
        args=['-f','concat','-safe','1','-i','clips.txt','-f','ffmetadata','-i','chapters.txt']
        mix='[0:a]aresample=48000'
        if plan.get('music'):
            bed=media(plan['music'])
            args+=['-i',bed]
            dur=min(float(probe(bed)['format']['duration']),total/1000)
            fade=min(1.5,dur/3)
            gain=float(plan.get('music_db',-20))
            mix=(f'[2:a]volume={gain}dB,afade=t=in:d={fade},afade=t=out:st={dur-fade}:d={fade}[bg];'
                 '[0:a][bg]amix=inputs=2:duration=first:normalize=0')
        mix+=',alimiter=limit=0.85:level=0:latency=1,aresample=48000[a]'
        font='Microsoft YaHei' if sys.platform=='win32' else 'Noto Sans CJK SC'
        vf=f"subtitles=words.srt:force_style='FontName={font},FontSize=14,MarginV=18,Outline=1,Shadow=0'"
        movie=tmp/outputs[0].name
        run(tmp,*args,'-filter_complex',mix,'-map','0:V:0','-map','[a]','-map_chapters','1',
            '-vf',vf,'-t',total/1000,'-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','17',
            '-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart','./'+movie.name)
        (tmp/'words.srt').rename(movie.with_suffix('.srt'))
        movie.with_suffix('.html').write_text(page(movie,title,chapters),'utf8')
        report=check(movie,True)
        require(abs(report['seconds']-total/1000)<.10 and report['chapters']==len(chapters),'合片时长或章节异常')
        manifest={'plan':plan,'inputs':{p.relative_to(root).as_posix():h for p,h in material.items()},
                  'sha256':digest(movie),'check':report}
        movie.with_suffix('.sources.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
        for dst in outputs:
            with (tmp/dst.name).open('rb') as src, dst.open('xb') as target:
                import shutil
                shutil.copyfileobj(src,target)
        print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('plan',help='relative JSON path inside root')
    args=parser.parse_args()
    root=args.root.resolve()
    try:
        render(root,load_plan(local(root,args.plan)))
    except (ValueError, TypeError, KeyError, OSError, OverflowError, subprocess.CalledProcessError) as exc:
        parser.error(f'合成未完成：{exc}')
