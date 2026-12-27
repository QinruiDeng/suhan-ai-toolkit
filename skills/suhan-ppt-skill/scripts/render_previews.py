#!/usr/bin/env python3
"""Render the saved PPTX, never a reconstruction from its input specification."""
import argparse
import base64
import html
import json
import math
import mimetypes
import posixpath
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
RID = "{"+NS["r"]+"}"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
OFFICE = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
CSS = """
*{box-sizing:border-box}
body,p{padding:0;margin:0}
section{position:relative;background:white;overflow:hidden}
div,svg,img{position:absolute;display:block}
div{display:flex;flex-direction:column;justify-content:center;overflow:visible}
p{line-height:1.15;white-space:pre-wrap;overflow-wrap:anywhere;flex:none;font-size:0}
span{vertical-align:baseline}
"""
# Ask Chrome which local faces it can load. Measure text after layout, before capture.
PROBE = """
<script>
const faces = ['Times New Roman','Microsoft YaHei','KaiTi','Kaiti SC','STKaiti','PingFang SC'];
Promise.all(faces.map(async name=>{
 try{await new FontFace("probe",'local("'+name+'")').load();return name}
 catch(e){return null}
})).then(async found=>{
 await document.fonts.ready;
 const overflow=[];
 document.querySelectorAll("section").forEach((s,i)=>{
  s.querySelectorAll("div").forEach(d=>{
   const h=[...d.children].reduce((v,p)=>v+p.getBoundingClientRect().height,0);
   if(h>d.clientHeight+3 || d.scrollWidth>d.clientWidth+3)
     overflow.push([i+1,d.innerText,Math.round(h),d.clientHeight]);
  });
 });
 document.body.innerHTML='<pre></pre>';
 document.querySelector("pre").textContent=JSON.stringify({available_fonts:found.filter(Boolean),overflow});
});
</script>
"""


def attr(node, path, key, default=""):
    target = node.find(path, NS)
    return target.get(key, default) if target is not None else default


def rels(z, part):
    folder, name = posixpath.split(part)
    relfile = posixpath.join(folder, "_rels", name+".rels")
    if relfile not in z.namelist():
        return {}
    return {r.get("Id"): posixpath.normpath(posixpath.join(folder, r.get("Target"))).lstrip("/")
            for r in ET.fromstring(z.read(relfile)) if r.get("TargetMode") != "External"}


def color(node, default="none"):
    if node is None:
        return default
    rgb = attr(node, "a:solidFill/a:srgbClr", "val")
    return "#"+rgb if re.fullmatch("[0-9a-fA-F]{6}", rgb) else default


def font_name(value):
    return html.escape(re.sub(r"[^\w .-]", "", value), quote=True)


def position(box):
    x, y, w, h = box
    return f"left:{x}px;top:{y}px;width:{w}px;height:{h}px;"


class SlideHTML:
    def __init__(self, z, width):
        self.z = z
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        self.width = width
        self.scale = width/int(attr(pres, "p:sldSz", "cx"))
        self.height = round(int(attr(pres, "p:sldSz", "cy"))*self.scale)
        mapping = rels(z, "ppt/presentation.xml")
        self.parts = [mapping[s.get(RID+"id")] for s in pres.findall("p:sldIdLst/p:sldId", NS)]
        self.pt = self.scale*12700
        self.used_fonts = set()

    def text(self, body, box, props=None):
        if body is None or body.find(".//a:t", NS) is None:
            return ""
        if props is None:
            props = body.find("a:bodyPr", NS)
        attrs = props.attrib if props is not None else {}
        anchor = {"t":"flex-start", "b":"flex-end", "ctr":"center"}.get(attrs.get("anchor"), "center")
        x, y, w, h = box
        l, r, t, b = [int(attrs.get(k, 0))*self.scale for k in
                      (("marL","marR","marT","marB") if "marL" in attrs else ("lIns","rIns","tIns","bIns"))]
        style = position((x+l, y+t, w-l-r, h-t-b))+f"justify-content:{anchor};"
        content = []
        for p in body.findall("a:p", NS):
            align = {"l":"left", "r":"right", "ctr":"center", "just":"justify"}.get(attr(p, "a:pPr", "algn"), "left")
            spacing = int(attr(p, "a:pPr/a:lnSpc/a:spcPct", "val", 100000))/100000
            before, after = [int(attr(p, f"a:pPr/a:spc{k}/a:spcPts", "val", 0))*self.pt/100 for k in ("Bef", "Aft")]
            content.append(f'<p style="text-align:{align};line-height:{1.15*spacing};padding:{before}px 0 {after}px">')
            for run in p:
                if run.tag == "{"+NS["a"]+"}br":
                    content.append("<br>")
                    continue
                value = run.findtext("a:t", "", NS)
                if not value:
                    continue
                props = run.find("a:rPr", NS)
                if props is None:
                    props = ET.Element("rPr")
                size = int(props.get("sz", 1800))*self.pt/100
                bold = 700 if props.get("b") in ("true", "1") else 400
                italic = "italic" if props.get("i") in ("true", "1") else "normal"
                ea = font_name(attr(props, "a:ea", "typeface", "PingFang SC"))
                latin = font_name(attr(props, "a:latin", "typeface", "Times New Roman"))
                self.used_fonts.update((ea, latin))
                fallback = "'Kaiti SC','STKaiti'," if ea in ("KaiTi","楷体") else ("'Songti SC','STSong'," if ea in ("SimSun","宋体") else "'PingFang SC','Hiragino Sans GB',")
                fonts = f"'{latin}','{ea}',{fallback}sans-serif"
                css = f"font-family:{fonts};font-size:{size}px;font-weight:{bold};font-style:{italic};color:{color(props,'#000000')}"
                content.append(f'<span style="{css}">{html.escape(value)}</span>')
            content.append("</p>")
        return f'<div style="{style}">{"".join(content)}</div>'

    def geometry(self, props, box):
        _, _, w, h = box
        geom = attr(props, "a:prstGeom", "prst", "rect")
        line = props.find("a:ln", NS)
        stroke = color(line)
        fill = color(props)
        if stroke == fill == "none":
            return ""
        sw = int(line.get("w", 12700))*self.scale if line is not None else 0
        dash = attr(props, "a:ln/a:prstDash", "val", "solid")
        dasharray = f"{4*sw} {3*sw}" if dash != "solid" else "none"
        if geom == "ellipse":
            element = f'<ellipse cx="{w/2}" cy="{h/2}" rx="{w/2}" ry="{h/2}"/>'
        elif geom in ("rightArrow", "leftArrow"):
            head = min(w, h)/2
            points = [(0,h/4),(w-head,h/4),(w-head,0),(w,h/2),(w-head,h),(w-head,3*h/4),(0,3*h/4)]
            coords = " ".join(f"{x if geom=='rightArrow' else w-x},{y}" for x,y in points)
            element = f'<polygon points="{coords}"/>'
        elif geom in ("line", "straightConnector1"):
            xf = props.find("a:xfrm", NS)
            fh = xf is not None and xf.get("flipH") in ("1", "true")
            fv = xf is not None and xf.get("flipV") in ("1", "true")
            x1, x2 = (w, 0) if fh else (0, w)
            y1, y2 = (h, 0) if fv else (0, h)
            element = f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"/>'
        else:
            radius = 0
            if geom == "roundRect":
                formula = attr(props, "a:prstGeom/a:avLst/a:gd", "fmla", "val 16667")
                radius = min(w,h)*float(formula.split()[-1])/100000
            element = f'<rect width="{w}" height="{h}" rx="{radius}"/>'
        return (f'<svg style="{position(box)}overflow:visible" fill="{fill}" stroke="{stroke}" '
                f'stroke-width="{sw}" stroke-dasharray="{dasharray}">{element}</svg>')

    def table(self, table, box):
        x0, y, w, h = box
        widths = [int(e.get("w")) for e in table.findall("a:tblGrid/a:gridCol", NS)]
        rows = table.findall("a:tr", NS)
        total = sum(int(row.get("h")) for row in rows)
        parts = []
        for row in rows:
            x = x0
            rh = h*int(row.get("h"))/total
            for tc, cw in zip(row.findall("a:tc", NS), widths):
                width = w*cw/sum(widths)
                pr = tc.find("a:tcPr", NS)
                bounds = (x, y, width, rh)
                border = color(pr.find("a:lnL", NS), "#D0DCE8")
                sw = int(attr(pr, "a:lnL", "w", 10000))*self.scale
                parts.append(f'<div style="{position(bounds)}background:{color(pr,"white")};border:{sw/2}px solid {border}"></div>')
                parts.append(self.text(tc.find("a:txBody", NS), bounds, pr))
                x += width
            y += rh
        return "".join(parts)

    def shapes(self, tree, mapping, transform):
        tx, ty, sx, sy = transform
        parts = []
        for s in tree:
            tag = s.tag.split("}")[-1]
            if tag not in ("sp", "pic", "cxnSp", "graphicFrame", "grpSp"):
                continue
            props = s.find("p:grpSpPr" if tag == "grpSp" else "p:spPr", NS)
            xf = s.find("p:xfrm", NS) if tag == "graphicFrame" else props.find("a:xfrm", NS)
            if xf is None:
                continue
            x = tx+sx*int(attr(xf, "a:off", "x"))
            y = ty+sy*int(attr(xf, "a:off", "y"))
            w = sx*int(attr(xf, "a:ext", "cx"))
            h = sy*int(attr(xf, "a:ext", "cy"))
            box = (x, y, w, h)
            if tag == "grpSp":
                dx = w/max(1,int(attr(xf, "a:chExt", "cx")))
                dy = h/max(1,int(attr(xf, "a:chExt", "cy")))
                ox = x-dx*int(attr(xf, "a:chOff", "x"))
                oy = y-dy*int(attr(xf, "a:chOff", "y"))
                parts.append(self.shapes(s, mapping, (ox, oy, dx, dy)))
            elif tag == "pic":
                path = mapping[attr(s, "p:blipFill/a:blip", RID+"embed")]
                data = base64.b64encode(self.z.read(path)).decode()
                mime = mimetypes.guess_type(path)[0] or "image/png"
                parts.append(f'<img style="{position(box)}object-fit:contain" src="data:{mime};base64,{data}">')
            elif tag == "graphicFrame":
                table = s.find(".//a:tbl", NS)
                if table is None:
                    raise ValueError("此 HTML 后端仅支持原生表格图文框")
                parts.append(self.table(table, box))
            else:
                parts.append(self.geometry(props, box))
                parts.append(self.text(s.find("p:txBody", NS), box))
        return "".join(parts)

    def page(self, path):
        xml = ET.fromstring(self.z.read(path))
        body = self.shapes(xml.find("p:cSld/p:spTree", NS), rels(self.z, path), (0,0,self.scale,self.scale))
        return f'<section style="width:{self.width}px;height:{self.height}px">{body}</section>'


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, timeout=120)
    if p.returncode:
        raise RuntimeError(f"{cmd[0]} exit {p.returncode}: {p.stderr.decode(errors='replace')}")
    return p.stdout.decode(errors="replace")


def chrome_render(deck, out, tmp, width):
    chrome = CHROME if Path(CHROME).exists() else shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise RuntimeError("找不到 Chrome")
    with ZipFile(deck) as z:
        renderer = SlideHTML(z, width)
        height = renderer.height
        pages = [renderer.page(p) for p in renderer.parts]
    prefix = f'<!doctype html><html lang="zh-CN"><meta charset="utf-8"><style>{CSS}</style><body>'
    base = [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-background-networking", "--force-device-scale-factor=1", "--hide-scrollbars",
            f"--user-data-dir={tmp/'profile'}"]
    path = tmp/"slides.html"
    path.write_text(prefix+"".join(pages)+PROBE, encoding="utf-8")
    dom = run(base+["--dump-dom", "--virtual-time-budget=3000", path.as_uri()])
    match = re.search(r"<pre>(.*?)</pre>", dom, re.S)
    if not match:
        raise RuntimeError("Chrome 未返回字体与文字布局检查结果")
    checks = json.loads(html.unescape(match[1]))
    checks["unavailable_fonts"] = sorted(renderer.used_fonts-set(checks["available_fonts"]))
    # Capture integral, unscaled pages in batches below Chrome's bitmap size limit.
    batch = max(1, min(7, 8000//height))
    for start in range(0, len(pages), batch):
        chunk = pages[start:start+batch]
        shot = tmp/f"capture-{start}.png"
        path = tmp/f"slides-{start}.html"
        path.write_text(prefix+"".join(chunk)+"</body></html>", encoding="utf-8")
        size = width, height*len(chunk)
        run(base+[f"--window-size={width},{size[1]}", f"--screenshot={shot}", path.as_uri()])
        with Image.open(shot) as img:
            if img.size != size:
                raise RuntimeError(f"Chrome 截图尺寸 {img.size}，预期 {size}")
            for j in range(len(chunk)):
                page = img.crop((0,j*height,width,(j+1)*height))
                page.save(out/f"{start+j+1:02}.png")
    return dict(renderer="ooxml-html-headless-chrome", page_count=len(pages), width=width, height=height, **checks)


def office_render(office, deck, out, tmp, width):
    run([office, "--headless", f"-env:UserInstallation={(tmp/'office').as_uri()}",
         "--convert-to", "pdf", "--outdir", str(tmp), str(deck)])
    run(["pdftoppm","-png","-scale-to-x",str(width),"-scale-to-y","-1",str(tmp/(deck.stem+".pdf")),str(tmp/"page")])
    files = sorted(tmp.glob("page-*.png"), key=lambda f:int(f.stem.split("-")[-1]))
    if not files:
        raise RuntimeError("PDF 转换未生成预览")
    for i, path in enumerate(files, 1):
        shutil.copyfile(path, out/f"{i:02}.png")
    with Image.open(files[0]) as page:
        return dict(renderer="soffice-pdftoppm", page_count=len(files), width=page.width, height=page.height)


def overview(out, meta):
    count = meta["page_count"]
    tw = min(512, meta["width"])
    th = round(tw*meta["height"]/meta["width"])
    grid = Image.new("RGB", (3*(tw+18)+18, math.ceil(count/3)*(th+44)+12), "#E6EBF1")
    draw = ImageDraw.Draw(grid)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 16)
    except OSError:
        font = ImageFont.load_default()
    for i in range(count):
        x, y = 18+(i%3)*(tw+18), 14+(i//3)*(th+44)
        with Image.open(out/f"{i+1:02}.png") as img:
            if img.size != (meta["width"], meta["height"]) or img.convert("L").getextrema() == (255,255):
                raise RuntimeError(f"第 {i+1} 页空白或尺寸错误")
            grid.paste(img.resize((tw,th), Image.Resampling.LANCZOS), (x,y))
        draw.text((x+1, y+th+6), f"{i+1:02}", fill="#34475D", font=font)
    grid.save(out/"overview.png")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("deck", type=Path)
    p.add_argument("out_dir", type=Path)
    p.add_argument("--spec", type=Path, help="兼容工作流，渲染内容只取自 PPTX")
    p.add_argument("--width", type=int, default=1600)
    args = p.parse_args()
    out = args.out_dir
    out.mkdir(parents=True, exist_ok=True)
    office = shutil.which("soffice") or (OFFICE if Path(OFFICE).exists() else None)
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work).resolve()
        if office and shutil.which("pdftoppm"):
            meta = office_render(office, args.deck.resolve(), out, tmp, args.width)
        else:
            meta = chrome_render(args.deck, out, tmp, args.width)
    overview(out, meta)
    result = json.dumps(meta, ensure_ascii=False, indent=2)
    (out/"render_meta.json").write_text(result+"\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
