"""Local memoir project setup, media verification and read-only archive audit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

DOC = '00_剧本与分镜'
EDIT = '05_成片剪辑'
DIRS = [DOC, '00_新资料投递箱', '01_AI定妆照', '02_老照片高清修复与裁剪',
        '03_16比9分镜首帧图', '04_AI动态视频', EDIT, '待替换草稿']
DOCS = {
    '访谈记录.json': '{"状态":"进行中","轮次":[]}\n',
    '流水线进度看板.md': '# 家庭回忆录\n\n当前阶段　待整理口述\n\n已确认成片　无\n\n|幕号|内容|阶段|依据与产物|家人意见|下一步|\n|---|---|---|---|---|---|\n\n## 审片记录\n\n|版本或文件|反馈原话|已认可|待处理|本版状态|下一步|\n|---|---|---|---|---|---|\n',
    '分幕剧本.md': '# 事件与口述\n\n|时间范围|地点|人物与当时年龄|来源|待核事实|幕号|\n|---|---|---|---|---|---|\n\n## 分镜\n\n|幕号|旁白或原声|画面与动作|真实或复原|参考文件|前后衔接|秒数|\n|---|---|---|---|---|---|---|\n',
    '图生视频提示词.md': '# 动态镜头\n\n按幕记录首帧、主体动作、运镜、环境声、禁改内容、授权范围、任务状态、原片位置和可用时间段。\n',
}
DOCS.update({
    '接力记录.md': '# 接力记录（当前状态在最前）\n\n当前阶段与版本：待整理，尚无家人确认\n下一步：核对已有口述和来源\n待核事实与阻塞：待盘点\n\n|日期|范围与版本|决定或偏好|依据和确认者|取代哪条|\n|---|---|---|---|---|\n',
    '人物与场景.md': '# 只记录本工程的必要信息，未知留待核实\n\n|编号与年代|人物或地点|可见特征与左右方位|参考文件和时间码|禁改项|已确认范围与依据|\n|---|---|---|---|---|---|\n',
    '复盘.md': '# 本项目经验，非通用事实\n\n|适用情形|问题与证据|已验证修法|下次检查|例外或失效条件|\n|---|---|---|---|---|\n',
})

def require(condition, msg):
    if not condition:
        raise ValueError(str(msg))

def link(p):
    return p.is_symlink() or bool(getattr(p.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)

def local(base, rel):
    require(isinstance(rel,(str,Path)), '文件路径应为文本')
    rel = Path(str(rel).replace('\\','/'))
    require(rel.parts and not rel.anchor and '..' not in rel.parts, '需要工程内相对路径')
    p = base
    for part in rel.parts:
        p = p / part
        if p.exists() or p.is_symlink():
            require(not link(p), f'跳过链接或重解析点 {p}')
    require(base in p.resolve().parents, '超出工程范围')
    return p

def init(root):
    require(root.parent != root and not root.is_file(), '请选择独立工程目录')
    created = []
    for sub in DIRS:
        subdir = local(root, sub)
        if not subdir.exists():
            subdir.mkdir(parents=True)
            created.append(sub)
        require(subdir.is_dir(), subdir)
    for name, body in DOCS.items():
        p = local(root, Path(DOC)/name)
        if not p.exists():
            with p.open('x', encoding='utf8') as f:
                f.write(body)
            created.append(name)
    return {'root':str(root), 'created':created}

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for buf in iter(lambda:stream.read(1024*1024), b''):
            h.update(buf)
    return h.hexdigest()

def probe(path):
    require(path.is_file(), path)
    return json.loads(subprocess.check_output(
        ['ffprobe','-v','error','-show_streams','-show_format','-show_chapters','-of','json',str(path)]))

def stamp(t):
    m=re.fullmatch(r'(\d+):([0-5]\d):([0-5]\d)[.,](\d{3})',t)
    require(m, '时间码错误 '+t)
    h,mi,s,ms=map(int,m.groups())
    return (h*3600+mi*60+s)*1000+ms

def check(movie, decode=False):
    meta=probe(movie)
    video=next((x for x in meta['streams'] if x['codec_type']=='video' and not x.get('disposition',{}).get('attached_pic')),None)
    audio=next((x for x in meta['streams'] if x['codec_type']=='audio'),None)
    require(video and audio, '未找到完整的音视频轨道')
    duration=float(meta['format']['duration'])
    require(duration>0,'视频时长异常')
    report={'movie':movie.name,'seconds':duration,'video':[video[k] for k in ('codec_name','width','height','avg_frame_rate')],
            'audio':[audio.get(k) for k in ('codec_name','sample_rate','channels')],
            'chapters':len(meta.get('chapters',[])), 'warnings':[], 'full_decode':False}
    if all(x.get('duration') for x in [audio,video]) and abs(float(audio['duration'])-float(video['duration']))>.15:
        report['warnings'].append('音视频轨道时长相差超过 150 毫秒')
    srt=movie.with_suffix('.srt')
    if srt.exists():
        blocks=re.split(r'\n\s*\n',srt.read_text('utf-8-sig').strip())
        prev=0
        for n,block in enumerate(blocks,1):
            lines=block.splitlines()
            require(len(lines)>=3 and lines[0].strip()==str(n), f'字幕序号或内容异常 {n}')
            start,end=map(stamp,re.split(r'\s*-->\s*',lines[1].strip()))
            require(prev<=start<end<=duration*1000+50, f'字幕重叠、倒序或超出成片 {n}')
            prev=end
        report['captions']=len(blocks)
    else:
        report['warnings'].append('无同名 SRT，需另查内嵌字幕或确认无需字幕')
    page=movie.with_suffix('.html')
    if page.exists():
        from urllib.parse import unquote
        from html import unescape
        if movie.name not in unquote(unescape(page.read_text('utf-8-sig'))):
            report['warnings'].append('审片页未找到同名视频引用')
    else:
        report['warnings'].append('无同名审片页')
    if decode:
        subprocess.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(movie),
                        '-map','0:V:0','-map','0:a:0','-f','null','-'],check=True)
        report['full_decode']=True
    return report

def audit(movie, hashes=None):
    edit=movie.parent
    root=edit.parent
    require(edit.name==EDIT and (root/DOC).is_dir(),'请指定项目 05_成片剪辑 中已确认的成片')
    require(local(root, movie.relative_to(root))==movie,'定稿路径异常')
    for suf in ('.srt','.html','.sources.json'):
        local(root,movie.with_suffix(suf).relative_to(root))
    report=check(movie)
    report.update(mode='只读，所有候选均须查依赖', final_sha256=digest(movie), groups={}, skipped=[], references=[])
    held={movie.with_suffix(s) for s in (movie.suffix,'.html','.srt','.sources.json')}
    if hashes:
        hashes=local(root,hashes)
        refs=json.loads(hashes.read_text('utf-8-sig'))
        require(isinstance(refs,dict) and refs,'校验清单为空或格式有误')
        for rel, sha in refs.items():
            ref=local(root,rel)
            require(digest(ref)==sha,'校验失败 '+rel)
            held.add(ref)
        report['verified_files']=len(refs)
    version=re.search(r'_v(\d+)$',movie.stem,re.I)
    def walk(folder):
        for p in sorted(folder.iterdir()):
            if link(p):
                report['skipped'].append(str(p.relative_to(root)))
            elif p.is_dir():
                yield from walk(p)
            elif p.is_file():
                yield p
    sources=movie.with_suffix('.sources.json')
    if sources.exists():
        manifest=json.loads(sources.read_text('utf-8-sig'))
        require(manifest['sha256']==report['final_sha256'],'成片与导出清单校验不符')
        for rel,h in manifest['inputs'].items():
            path=local(root,rel)
            require(digest(path)==h,'工程素材缺失或更改 '+rel)
            held.add(path)
        report['verified_inputs']=len(manifest['inputs'])
    for p in walk(edit):
        rel=p.relative_to(edit)
        group='保留或待核'
        if p in held or '工程素材' in rel.parts[0] or any(t in p.name for t in ['定版','精准版']):
            group='保护'
        elif rel.parts[0] in ('_cache','__pycache__'):
            group='缓存待查依赖'
        elif p.parent==edit and version and p.suffix.lower() in ('.mp4','.html','.srt'):
            ver=re.search(r'_v(\d+)$',p.stem,re.I)
            if (ver and p.stem[:ver.start()] == movie.stem[:version.start()]
                    and int(ver[1])<int(version[1])):
                group='较早版本待核'
        rec=report['groups'].setdefault(group,{'count':0,'bytes':0,'examples':[]})
        rec['count']+=1
        rec['bytes']+=p.stat().st_size
        if len(rec['examples'])<6:
            rec['examples'].append(rel.as_posix())
        if p.suffix.lower() in ('.py','.json','.ffconcat','.txt','.html') and p.stat().st_size<4000000:
            content=p.read_text('utf-8-sig',errors='replace')
            if re.search(r'_cache|_v\d+\.(mp4|wav|m4a)',content,re.I):
                report['references'].append(rel.as_posix())
    return report

def main():
    parser=argparse.ArgumentParser()
    sub=parser.add_subparsers(dest='cmd',required=True)
    sub.add_parser('init').add_argument('root',type=Path)
    for cmd in ['check','audit']:
        p=sub.add_parser(cmd)
        p.add_argument('movie',type=Path)
        if cmd=='check':
            p.add_argument('--decode',action='store_true')
        else:
            p.add_argument('--hashes',help='相对于工程根目录的原件校验 JSON')
    args=parser.parse_args()
    if args.cmd=='init':
        result=init(args.root.resolve())
    else:
        m=args.movie.absolute()
        result=check(m,args.decode) if args.cmd=='check' else audit(m,args.hashes)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    try:
        main()
    except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
