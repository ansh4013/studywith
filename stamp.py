import io
from pypdf import PdfReader,PdfWriter
from pypdf.annotations import Link
from reportlab.pdfgen import canvas
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib.utils import simpleSplit

def draw(w,h,paint):
    b=io.BytesIO();c=canvas.Canvas(b,pagesize=(w,h));paint(c);c.save()
    return PdfReader(io.BytesIO(b.getvalue())).pages[0]

def stamp(data,meta,url,full=True):
    r=PdfReader(io.BytesIO(data));out=PdfWriter()
    def cover(c):
        y=600;c.setFillColorRGB(.09,.29,.23);c.rect(0,760,595,82,fill=1,stroke=0)
        c.setFillColorRGB(1,1,1);c.setFont("Helvetica-Bold",22);c.drawCentredString(297,793,"Study Shelf")
        c.setFillColorRGB(0,0,0);c.setFont("Helvetica-Bold",28)
        for line in simpleSplit(meta.get("title",""),"Helvetica-Bold",28,500): c.drawCentredString(297,y,line);y-=36
        c.setFont("Helvetica",15)
        for t in [meta.get("cls"),meta.get("board"),meta.get("subject")]+["Approved by "+n for n in meta.get("approved",[])]:
            if t: y-=26;c.drawCentredString(297,y,t)
        c.drawCentredString(297,100,"Tap anywhere to open the study portal");c.setFont("Helvetica",11);c.drawCentredString(297,80,url)
    out.add_page(draw(595,842,cover))
    for p in r.pages:
        p=out.add_page(p)
        if p.rotation: p.transfer_rotation_to_content()
        box=p.mediabox;x0,y0,x1,y1=map(float,(box.left,box.bottom,box.right,box.top))
        def foot(c):
            t="Study portal: "+url;size=min(9,9*(x1-x0-20)/stringWidth(t,"Helvetica",9))
            c.setFillColorRGB(.23,.25,.66);c.setFont("Helvetica",size);c.drawString(x0+10,y0+6,t)
        p.merge_page(draw(x1,y1,foot))
    for i,p in enumerate(out.pages):
        x0,y0,x1,y1=map(float,p.mediabox)
        out.add_annotation(i,Link(rect=(x0,y0,x1,y1 if full or i==0 else y0+20),url=url))
    b=io.BytesIO();out.write(b);return b.getvalue()
