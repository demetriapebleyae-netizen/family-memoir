"""Make a fictional silent captioned film in a new directory. No private inputs."""
import sys
sys.dont_write_bytecode = True
import argparse
import json
import math
from pathlib import Path
import shutil
import subprocess

from project import DOC, EDIT, audit, init, require
from cut import render


def doctor():
    for binary in ("ffmpeg", "ffprobe"):
        require(shutil.which(binary), f"缺少 {binary}，请先安装 FFmpeg 并加入 PATH")
        result = subprocess.check_output([binary, "-version"])
        print(result.splitlines()[0].decode(errors="replace"))
    for flags, features in [(("-encoders",), ["libx264", "aac", "png"]),
                            (("-filters",), ["subtitles"]),
                            (("-h", "filter=scale"), ["reset_sar"])]:
        result = subprocess.check_output(["ffmpeg", "-hide_banner", *flags]).decode(errors="replace")
        for feature in features:
            require(feature in result, f"当前 FFmpeg 缺少 {feature}，请换用包含该能力的版本")
    print("出片依赖检查通过。请在成片中确认中文字体。")


def illustration(path, index):
    """Original landscape backgrounds built from scan lines."""
    w, h = 960, 540
    palettes = [
        ("839fa7", "ffdfad", "a49177", "526b64", "193e43"),
        ("efd1a5", "faab73", "b66a44", "774748", "352e3c"),
        ("475679", "ffba91", "805e71", "4a465e", "1c273d"),
    ]
    top, bottom, far, mid, near = map(bytes.fromhex, palettes[index])
    pixels = bytearray()
    sun = [255, 684, 462][index]
    for y in range(h):
        sky = bytes(round(a+(b-a)*min(1,y/340)) for a,b in zip(top,bottom))
        pixels.extend(sky*w)
        def stroke(left,right,color):
            a,b=max(0,int(left)),min(w,int(right))
            if b>a:
                pixels[(y*w+a)*3:(y*w+b)*3]=color*(b-a)
        if abs(y-167)<62:
            dx=math.sqrt(62**2-(y-167)**2)
            stroke(sun-dx,sun+dx,b'\xff\xf3\xcf')
        for layer, color in enumerate((far, mid, near)):
            for x in range(0,w,3):
                base=243+layer*70
                t=x/95+index*2+layer*3
                if y>base+24*math.sin(t)+14*math.cos(t*2.8)+6*math.sin(t*6.3):
                    stroke(x,x+3,color)
        # Gabled roofs, chimney, windows and a slender garden gate.
        cx=[623,310,695][index]
        if 195<=y<=263:
            stroke(cx-63,cx-44,near)
        if 202<=y<265:
            span=(y-202)*1.86
            stroke(cx-span,cx+span,near)
        if 265<=y<450:
            stroke(cx-96,cx+96,near)
            if 289<=y<340 and y not in range(311,316):
                for offset in (-69,-45,25,49):
                    stroke(cx+offset,cx+offset+18,b'\xff\xd3\x82')
        if 320<=y<411:
            for offset in range(-230,-98,20):
                stroke(cx+offset,cx+offset+6,near)
            if y in range(338,345):
                stroke(cx-230,cx-94,near)
        if 370<=y<455:
            stroke(cx-238-(y-370)*1.7,cx+108+(y-370)*1.8,near)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-f","rawvideo","-pix_fmt","rgb24",
                    "-s","960x540","-i","pipe:0","-frames:v","1",str(path)],input=pixels,check=True)


def demo(root):
    require(not root.exists(), "演示只使用新目录，请指定另一个路径")
    root.mkdir(parents=True)
    init(root)
    plan = {"name":"院灯_v1","title":"院灯 · 虚构示例","shots":[]}
    for i,(title,line) in enumerate([("清晨","从前，院门总是比我醒得早。"),
                                     ("黄昏","太阳落下去，窗子一格一格亮起来。"),
                                     ("回家","我就知道，该回家了。")]):
        name=f"scene-{i+1}.png"
        illustration(root/name,i)
        plan["shots"].append({"file":name,"chapter":title,"seconds":3,"captions":[[0.16,2.88,line]]})
    (root/DOC/"demo.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2),encoding="utf8")
    render(root,plan)
    movie=root/EDIT/(plan["name"]+".mp4")
    report=audit(movie)
    require(report["verified_inputs"]==3 and report["captions"]==3 and not report["warnings"],"演示输出异常")
    print("打开审片页",movie.with_suffix(".html"))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output",nargs="?",type=Path)
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    if not args.check and args.output is None:
        cli.error("请提供新目录或使用 --check")
    try:
        doctor()
        if not args.check:
            demo(args.output.resolve())
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        cli.error(str(exc))
