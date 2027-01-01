"""Read-only memoir screening. Findings are review cues, never edit decisions."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
sys.dont_write_bytecode = True
from project import check, stamp

EVENT = re.compile(r'\b(black|silence|freeze)_(start|end):\s*(-?\d+(?:\.\d+)?(?:e[+-]?\d+)?)', re.I)
LABEL = {'black':'黑场', 'silence':'静音', 'freeze':'近静止（可能是照片）'}


def screen(movie):
    movie = movie.absolute()
    report = check(movie)
    total = report['seconds']
    cues = []

    def note(kind, start, end):
        cues.append(dict(kind=kind, start_s=round(start, 3), end_s=round(end, 3)))

    srt = movie.with_suffix('.srt')
    if srt.is_file():
        for block in re.split(r'\n\s*\n', srt.read_text('utf-8-sig').strip()):
            lines = block.splitlines()
            a, b = [stamp(x.strip()) / 1000 for x in lines[1].split('-->')]
            if len(''.join(''.join(lines[2:]).split())) > (b-a)*10:
                note('字幕超过每秒10个非空字符', a, b)

    cmd = ['ffmpeg','-nostdin','-hide_banner','-nostats','-loglevel','info','-xerror',
           '-i',str(movie),'-map','0:V:0','-map','0:a:0',
           '-vf','setpts=PTS-STARTPTS,scale=480:-2,blackdetect=d=0.6,freezedetect=n=-55dB:d=3',
           '-af','asetpts=PTS-STARTPTS,silencedetect=n=-45dB:d=1.5','-f','null','-']
    pending = {}
    with subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True, encoding='utf8', errors='replace') as proc:
        for line in proc.stderr:
            if not line.startswith(('[Parsed_', '[blackdetect', '[silencedetect', '[freezedetect')):
                continue
            for kind, edge, value in EVENT.findall(line):
                point = min(total, max(0, float(value)))
                if edge == 'start':
                    pending[kind] = point
                elif kind in pending:
                    note(LABEL[kind], pending.pop(kind), point)
        if proc.wait():
            raise RuntimeError('审片扫描未完成，请核对音视频、解码器和 FFmpeg 滤镜')
    for kind, start in pending.items():
        note(LABEL[kind], start, total)
    report['review_cues'] = sorted(cues, key=lambda c:c['start_s'])
    report['decision'] = '待回看，提示不等于错误；人物、场景、事实和情绪须另核'
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('movie', type=Path)
    try:
        print(json.dumps(screen(parser.parse_args().movie), ensure_ascii=False, indent=2))
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        sys.exit('检查未完成：' + str(exc))
