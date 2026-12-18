r"""Before and after: every animation twice, side by side and in step. Nothing on screen, no sound.

    .venv\Scripts\python.exe tests\compare_sheet.py OUT.html              (all of them, against main)
    .venv\Scripts\python.exe tests\compare_sheet.py OUT.html main 5 14    (only those numbers)
    .venv\Scripts\python.exe tests\compare_sheet.py OUT.html main --who NAME    (another character)

It also prints which animations changed at all, so you can see that a fix touched nothing else.

Left is the character as he is in another commit or branch (main unless you name one), right is him
as he is in this folder. Both are filmed by tests\animation_sheet.py, so the numbers match its sheet.
Where an animation makes sound effects, buttons play the old and the new ones.
"""
import html
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def film(code: Path, out: Path, numbers: list[str], who: str) -> dict:
    env = dict(os.environ, MASCOT_CODE=str(code), PYTHONIOENCODING="utf-8")
    subprocess.run([sys.executable, str(ROOT / "tests" / "animation_sheet.py"), who, str(out), *numbers], check=True, env=env, cwd=ROOT)
    return json.loads(out.read_text(encoding="utf-8"))


PAGE = r"""<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>%(name)s: before and after</title>
<style>
body{margin:0;background:#20262d;color:#eef2f5;font:15px/1.45 "Segoe UI",sans-serif}
header{position:sticky;top:0;z-index:2;background:#161b20;padding:10px 20px;display:flex;gap:10px 18px;align-items:center;flex-wrap:wrap}
h1{font-size:19px;margin:0}h2{font-size:17px;margin:26px 20px 8px}
button{font:inherit;color:inherit;background:#35414d;border:0;border-radius:6px;padding:5px 12px;cursor:pointer}
button.on{background:#7a53d6}button:focus-visible{outline:2px solid #fff}
main{padding-bottom:40px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(480px,1fr));gap:14px;padding:0 20px}
figure{margin:0;background:#2b333c;border-radius:10px;overflow:hidden;min-width:0}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:2px;cursor:pointer}.pair div{position:relative}
.pair span{position:absolute;left:8px;top:6px;background:#161b20cc;border-radius:5px;padding:0 8px;font-size:13px}
canvas{display:block;width:100%%;background:#93a7b8}
figcaption{padding:8px 12px 10px}b.n{background:#7a53d6;border-radius:5px;padding:1px 8px;margin-right:7px}
small{color:#a9b6c1;display:block}input{width:100%%;margin:6px 0 0;accent-color:#a97bff}
.at{float:right;color:#a9b6c1;font-variant-numeric:tabular-nums}.snd{margin-top:8px;display:flex;gap:8px;flex-wrap:wrap}
</style>
<header><h1>%(name)s: before and after</h1>
<span>Speed</span><span id="speeds"><button data-s="1" class="on">Normal</button> <button data-s="0.5">Half</button> <button data-s="0.2">Slow</button></span>
<button id="all">Pause all</button><span>Left is %(ref)s, right is the new version. Click a pair to pause it, drag its slider to pick a frame.</span></header>
<main>%(body)s</main>
<script>
let speed=1;const FPS=%(fps)d,COLS=%(cols)d,items=[];
document.querySelectorAll('figure').forEach(f=>{const cs=[...f.querySelectorAll('canvas')],r=f.querySelector('input'),at=f.querySelector('.at'),
 o={f,n:+f.dataset.n,t:0,play:true,seen:true,last:-1},imgs=cs.map(c=>{const m=new Image();m.onload=()=>{o.last=-1;o.draw()};m.src=c.dataset.src;c.removeAttribute('data-src');return m});
 o.draw=()=>{const i=Math.min(o.n-1,Math.floor(o.t*FPS));if(i===o.last)return;o.last=i;
  cs.forEach((c,k)=>{if(imgs[k].naturalWidth)c.getContext('2d').drawImage(imgs[k],i%%COLS*c.width,Math.floor(i/COLS)*c.height,c.width,c.height,0,0,c.width,c.height)});
  r.value=i;at.textContent='frame '+i;};
 f.querySelector('.pair').onclick=()=>{o.play=!o.play;label()};r.oninput=()=>{o.play=false;o.t=(+r.value+.5)/FPS;o.draw();label()};
 f.querySelectorAll('[data-wav]').forEach(b=>b.onclick=()=>{new Audio('data:audio/wav;base64,'+b.dataset.wav).play();o.t=0;o.play=true;label()});
 items.push(o)});
const all=document.getElementById('all'),label=()=>{all.textContent=items.some(o=>o.play)?'Pause all':'Play all'};
all.onclick=()=>{const p=!items.some(o=>o.play);items.forEach(o=>o.play=p);label()};
document.querySelectorAll('[data-s]').forEach(b=>b.onclick=()=>{speed=+b.dataset.s;document.querySelectorAll('[data-s]').forEach(x=>x.classList.toggle('on',x===b))});
const io=new IntersectionObserver(es=>es.forEach(e=>{items.find(o=>o.f===e.target).seen=e.isIntersecting}));items.forEach(o=>io.observe(o.f));
let was=performance.now();setInterval(()=>{const now=performance.now(),dt=Math.min(.1,Math.max(0,(now-was)/1000));was=now;
 items.forEach(o=>{if(o.play&&o.seen){o.t+=dt*speed;if(o.t>=o.n/FPS+.35)o.t=0;o.draw()}});},33);
</script></html>"""


def main() -> None:
    args, who = sys.argv[1:], "claude"
    if "--who" in args:
        i = args.index("--who")
        who = args[i + 1]
        del args[i:i + 2]
    out = Path(args[0]).resolve()
    ref = args[1] if len(args) > 1 and not args[1].isdigit() else "main"
    numbers = [a for a in args[1:] if a.isdigit()]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        packed = subprocess.run(["git", "archive", ref, "mascot", "sounds", "voices"], check=True, capture_output=True, cwd=ROOT).stdout
        (tmp / "old.tar").write_bytes(packed)
        with tarfile.open(tmp / "old.tar") as tar:
            tar.extractall(tmp / "old", filter="data")
        print(f"--- before ({ref})", flush=True)
        old = film(tmp / "old", tmp / "old.json", numbers, who)
        print("--- after (this folder)", flush=True)
        new = film(ROOT, tmp / "new.json", numbers, who)
    body, group = "", None
    before = {a["num"]: a for a in old["animations"]}
    added = [b["num"] for b in new["animations"] if b["num"] not in before]
    changed = [b["num"] for b in new["animations"] if b["num"] in before and b["strip"] != before[b["num"]]["strip"]]
    print(f"changed: {changed or 'nothing'}" + (f"; new, so not on the page: {added}" if added else ""), flush=True)
    for a, b in ((before[b["num"]], b) for b in new["animations"] if b["num"] in before):
        if a["group"] != group:
            group = a["group"]
            body += ("</div>" if body else "") + f'<h2>{html.escape(group)}</h2><div class="grid">'
        name, frames = html.escape(b["name"]), min(a["frames"], b["frames"])
        both = "".join(f'<div><span>{label}</span><canvas width="{x["width"]}" height="{x["height"]}" '
                       f'data-src="data:image/webp;base64,{x["strip"]}"></canvas></div>' for label, x in (("before", a), ("after", b)))
        sound = "".join(f'<button data-wav="{x["sound"]}">&#9654; {label} sound ({html.escape(", ".join(x["heard"]))})</button>'
                        for label, x in (("Before:", a), ("After:", b)) if x["sound"])
        body += (f'<figure data-n="{frames}"><div class="pair">{both}</div><figcaption><span class="at"></span><b class="n">{b["num"]}</b>'
                 f'<b>{name}</b><small>{html.escape(b["when"])}</small>'
                 f'<input type="range" min="0" max="{frames - 1}" value="0" aria-label="frame of {name}">'
                 + (f'<div class="snd">{sound}</div>' if sound else "") + '</figcaption></figure>')
    out.write_text(PAGE % dict(body=body + "</div>", ref=html.escape(ref), name=html.escape(who.capitalize()), fps=new["fps"], cols=new["cols"]), encoding="utf-8", newline="\n")
    print(f"saved {out} ({out.stat().st_size / 1e6:.1f} MB)")


main()
