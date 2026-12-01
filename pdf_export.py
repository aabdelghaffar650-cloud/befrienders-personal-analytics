"""On-demand in-memory PDF. Uses the same dashboard page renderer and data.
Static vector charts are drawn from Plotly traces; no Chromium or network needed.
"""
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
import math
import re
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont, features
from matplotlib import get_data_path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from dashboard_pages import render_page, PAGES, C

BG='#060a17'; PANEL='#0e1729'; LINE='#263750'; TXT='#f4f8ff'; MUTED='#94a4be'
FONT_DIR=Path(get_data_path())/'fonts'/'ttf'
FONTS={False:FONT_DIR/'DejaVuSans.ttf',True:FONT_DIR/'DejaVuSans-Bold.ttf'}
ARABIC=re.compile(r'[\u0590-\u08ff\ufb1d-\ufeff]')

def fmt(x):
    if x is None or pd.isna(x): return '—'
    if isinstance(x,(bool,np.bool_)): return 'Yes' if x else 'No'
    if isinstance(x,(float,np.floating)):
        return f'{x:,.0f}' if float(x).is_integer() else f'{x:,.2f}'
    if isinstance(x,(int,np.integer)): return f'{x:,}'
    return str(x)

def fontname(bold): return 'BF-Bold' if bold else 'BF-Regular'

def ensure_fonts():
    for bold, path in FONTS.items():
        if fontname(bold) not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(fontname(bold),str(path)))

def arabic_operation(text,size,bold,operation):
    """Try native shaping first; use portable shaping if RAQM is unavailable.

    Never fall back to reversing Arabic characters or drawing disconnected letters.
    """
    pixels=max(1,round(size*3))
    if features.check('raqm'):
        try:
            font=ImageFont.truetype(str(FONTS[bold]),pixels,layout_engine=ImageFont.Layout.RAQM)
            return operation(font,text)
        except (RuntimeError, ValueError, OSError):
            pass
    from arabic_reshaper import reshape
    from bidi.algorithm import get_display
    visual=get_display(reshape(text))
    font=ImageFont.truetype(str(FONTS[bold]),pixels,layout_engine=ImageFont.Layout.BASIC)
    return operation(font,visual)

def text_width(text,size,bold=False):
    s=str(text)
    if ARABIC.search(s):
        return arabic_operation(s,size,bold,lambda font,visual:font.getlength(visual))/3
    return pdfmetrics.stringWidth(s,fontname(bold),size)

def wrap(text,width,size,bold=False):
    lines=[]
    for para in str(text).splitlines() or ['']:
        line=''
        for word in para.split():
            candidate=(line+' '+word).strip()
            if text_width(candidate,size,bold)<=width: line=candidate; continue
            if line: lines.append(line); line=''
            while text_width(word,size,bold)>width and len(word)>1:
                end=1
                while end<len(word) and text_width(word[:end+1],size,bold)<=width: end+=1
                lines.append(word[:end]); word=word[end:]
            line=word
        lines.append(line)
    return lines

class Collector:
    def __init__(self): self.blocks=[]
    def title(self,x): self.blocks.append(('title',x))
    def subheader(self,x): self.blocks.append(('subheader',x))
    def caption(self,x): self.blocks.append(('note',x))
    def success(self,x): self.blocks.append(('success',x))
    def cards(self,x): self.blocks.append(('cards',x))
    def metric(self,label,value): self.blocks.append(('metric',(label,value)))
    def plotly_chart(self,fig,**kwargs): self.blocks.append(('chart',fig))
    def dataframe(self,data,hide_index=False,**kwargs):
        if isinstance(data,pd.Series): data=data.to_frame()
        self.blocks.append(('table',data.copy() if hide_index else data.reset_index()))
    def columns(self,n): return [nullcontext() for _ in range(n)]
    def expander(self,label): self.subheader(label); return nullcontext()

class Report:
    def __init__(self,meta,filters):
        ensure_fonts(); self.buf=BytesIO(); self.w,self.h=landscape(A4); self.c=canvas.Canvas(self.buf,pagesize=(self.w,self.h)); self.c.setTitle('Befrienders Personal Analytics'); self.c.setAuthor('BEFRIENDERS'); self.meta=meta; self.filters=filters; self.num=0; self.section=''; self.m=30; self.inner=self.w-2*self.m; self.y=0
    def rect(self,x,y,w,h,fill=PANEL,stroke=None,r=8):
        self.c.setFillColor(HexColor(fill)); self.c.setStrokeColor(HexColor(stroke or fill)); self.c.roundRect(x,y,w,h,r,fill=1,stroke=bool(stroke))
    def text(self,s,x,y,size=10,color=TXT,bold=False,align='left'):
        s=str(s); w=text_width(s,size,bold)
        if align=='center': x-=w/2
        if align=='right': x-=w
        if ARABIC.search(s):
            scale=3
            def raster(ft,visual):
                box=ft.getbbox(visual,anchor='ls')
                im=Image.new('RGBA',(max(1,box[2]-box[0]+4),max(1,box[3]-box[1]+4)),(0,0,0,0))
                ImageDraw.Draw(im).text((2-box[0],2-box[1]),visual,font=ft,fill=color,anchor='ls')
                return box,im
            box,im=arabic_operation(s,size,bold,raster)
            self.c.drawImage(ImageReader(im),x+(box[0]-2)/scale,y-(box[3]+2)/scale,width=im.width/scale,height=im.height/scale,mask='auto'); return
        self.c.setFillColor(HexColor(color)); self.c.setFont(fontname(bold),size); self.c.drawString(x,y,s)
    def new_page(self,section=None):
        if self.num: self.c.showPage()
        if section is not None: self.section=section
        self.num+=1; self.c.setFillColor(HexColor(BG)); self.c.rect(0,0,self.w,self.h,stroke=0,fill=1)
        self.c.saveState(); self.c.translate(49,self.h-38); self.c.rotate(45); self.rect(-13,-13,26,26,PANEL,C[0],5); self.c.restoreState(); self.text('BF',49,self.h-42,11,C[0],True,'center'); self.text('BEFRIENDERS',75,self.h-34,15,TXT,True); self.text('PERSONAL ANALYTICS  /  PDF EXPORT',75,self.h-48,8,MUTED)
        self.text(self.section,self.w-30,self.h-35,13,C[0],True,'right'); self.text(self.meta,self.w-30,self.h-49,8,MUTED,False,'right')
        self.c.setStrokeColor(HexColor(LINE)); self.c.line(30,self.h-61,self.w-30,self.h-61); self.c.line(30,34,self.w-30,34)
        self.text('BEFRIENDERS  •  Read-only snapshot',30,19,8,MUTED); self.text(f'{self.num:02d}',self.w-30,19,9,C[0],True,'right'); self.y=self.h-77
    def need(self,h):
        if self.y-h<45: self.new_page()
    def lines(self,txt,size=10,color=MUTED,bold=False):
        for ln in wrap(txt,self.inner-4,size,bold):
            self.need(size+7); self.text(ln,self.m,self.y-size,size,color,bold); self.y-=size+4
        self.y-=5
    def start(self,name):
        self.new_page(name); self.lines(self.filters,9); self.y-=3
    def cards(self,items):
        h=70; self.need(h+8); gap=10; w=(self.inner-gap*(len(items)-1))/len(items)
        for i,(label,value,color) in enumerate(items):
            x=self.m+i*(w+gap); bottom=self.y-h; self.rect(x,bottom,w,h,PANEL,LINE); self.c.setStrokeColor(HexColor(color)); self.c.line(x+12,self.y-1,x+w-12,self.y-1)
            for j,ln in enumerate(wrap(label,w-22,9)[:3]): self.text(ln,x+11,self.y-15-j*11,9,MUTED)
            v=f'{value:,.0f}' if isinstance(value,(int,float,np.number)) else fmt(value); sz=25
            while text_width(v,sz,True)>w-20 and sz>9: sz-=1
            self.text(v,x+11,bottom+12,sz,color,True)
        self.y-=h+10
    def metric(self,label,value):
        val=fmt(value); ls=wrap(label,self.inner-160,10); h=max(44,20+12*len(ls)); self.need(h+8); self.rect(self.m,self.y-h,self.inner,h,PANEL,LINE)
        for i,s in enumerate(ls): self.text(s,self.m+12,self.y-15-i*12,10,MUTED)
        self.text(val,self.w-42,self.y-h/2-6,19,C[0],True,'right'); self.y-=h+8
    def table(self,data):
        if data.empty: self.lines('No records.'); return
        headers=[str(k) for k in data.columns]; n=len(headers)
        weights=[2.3 if x.lower() in {'issue','original value','worker','area','referral_type','service','index'} else 1 for x in headers]; total=sum(weights); widths=[self.inner*v/total for v in weights]; xs=[self.m]
        for w in widths: xs.append(xs[-1]+w)
        size=8 if n<=8 else 7.4; lineh=size+3
        head=[wrap(k,w-10,size,True) for k,w in zip(headers,widths)]; hh=max(len(v) for v in head)*lineh+12
        def header():
            self.rect(self.m,self.y-hh,self.inner,hh,'#152239',LINE,3)
            for x,ls in zip(xs,head):
                for j,s in enumerate(ls): self.text(s,x+5,self.y-11-j*lineh,size,C[0],True)
            self.y-=hh
        self.need(hh+26); header()
        for idx,row in enumerate(data.itertuples(index=False,name=None)):
            values=[wrap(fmt(v),w-10,size) for v,w in zip(row,widths)]; maxlines=max(map(len,values)); offset=0
            while offset<maxlines:
                cap=max(1,int((self.h-125-hh)/lineh)); count=min(cap,maxlines-offset); rh=count*lineh+10
                if self.y-rh<45: self.new_page(); header()
                self.rect(self.m,self.y-rh,self.inner,rh,PANEL if idx%2==0 else '#121c31',None,0)
                for x,ls in zip(xs,values):
                    for j,s in enumerate(ls[offset:offset+count]): self.text(s,x+5,self.y-10-j*lineh,size,TXT)
                self.y-=rh; offset+=count
        self.y-=10
    def chart_box(self,title,h):
        self.need(h+8); top=self.y; self.rect(self.m,top-h,self.inner,h,PANEL,LINE); self.text(title,self.m+14,top-21,12,TXT,True); self.y-=h+10; return top,top-h
    def chart(self,fig):
        title=fig.layout.title.text or 'Chart'; traces=list(fig.data)
        if not traces: self.lines(title+' — No data'); return
        t=traces[0]; typ=t.type
        if typ=='pie':
            labels=list(t.labels); vals=[float(v) for v in t.values]; colors=list(t.marker.colors or C); top,bottom=self.chart_box(title,205); cx=self.m+165; cy=bottom+90; r=66; total=sum(vals); start=90
            if total>0:
                for i,v in enumerate(vals):
                    if v<=0: continue
                    angle=v/total*360; self.c.setFillColor(HexColor(colors[i%len(colors)])); self.c.wedge(cx-r,cy-r,cx+r,cy+r,start,-angle,fill=1,stroke=0); start-=angle
                self.c.setFillColor(HexColor(PANEL)); self.c.circle(cx,cy,r*float(t.hole or 0),stroke=0,fill=1)
            self.text(fmt(total),cx,cy-6,22,TXT,True,'center')
            for i,(label,v) in enumerate(zip(labels,vals)):
                y=top-55-i*23; self.rect(self.m+285,y-2,9,9,colors[i%len(colors)],None,2); self.text(f'{label}  ·  {fmt(v)}  ({v/total:.1%})' if total else f'{label}  ·  {fmt(v)}',self.m+302,y,10)
            return
        if typ=='histogram':
            a=pd.to_numeric(pd.Series(list(t.x)),errors='coerce').dropna().to_numpy(); a=a[np.isfinite(a)]
            if not len(a): self.lines(title+' — No data'); return
            # Plotly auto-binning is browser-dependent; PDF uses a deterministic histogram.
            q25,q75=np.percentile(a,[25,75]); spread=float(np.max(a)-np.min(a)); width=2*float(q75-q25)/np.cbrt(len(a)); bins='auto'
            if width>0 and spread/width>60: bins=60
            counts,edges=np.histogram(a,bins=bins); labels=[f'{edges[i]:.1f}–{edges[i+1]:.1f}' for i in range(len(counts))]; series=[('Count',dict(zip(labels,counts)),C[0])]; title+=' • PDF bins'
        elif typ=='bar' and t.orientation=='h':
            pairs=list(zip(t.y,t.x)); raw_colors=t.marker.color; colors=list(raw_colors) if not isinstance(raw_colors,str) and raw_colors is not None else [raw_colors or C[0]]; peak=max([float(v) for _,v in pairs]+[1]);
            if not pairs: self.lines(title+' — No data'); return
            for offset in range(0,len(pairs),17):
                part=pairs[offset:offset+17]; h=50+len(part)*21; top,bottom=self.chart_box(title+(' (continued)' if offset else ''),h); left=self.m+245; width=self.inner-325
                for j,(label,v) in enumerate(part):
                    y=top-43-j*21; ls=wrap(str(label),205,8.2); self.text(ls[0],left-9,y+2,8.2,MUTED,False,'right');
                    if len(ls)>1: self.text(ls[1] if len(ls)==2 else ls[1]+'…',left-9,y-7,7.2,MUTED,False,'right')
                    self.rect(left,y-3,max(.5,width*float(v)/peak),10,colors[(offset+j)%len(colors)],None,3); self.text(fmt(v),left+width+9,y,8.5,TXT)
            if any(len(wrap(str(label),205,8.2))>2 for label,_ in pairs):
                self.table(pd.DataFrame(pairs,columns=['Full category label','Count']))
            return
        elif typ=='bar':
            labels=list(dict.fromkeys(str(v) for tr in traces for v in tr.x)); series=[]
            for i,tr in enumerate(traces):
                color=tr.marker.color if isinstance(tr.marker.color,str) else C[i%len(C)]; series.append((tr.name or 'Count',{str(k):float(v) for k,v in zip(tr.x,tr.y)},color))
        else: raise ValueError('Unsupported chart trace: '+typ)
        if not labels: self.lines(title+' — No data'); return
        peak=max([float(v) for _,d,_ in series for v in d.values()]+[1]); peak=math.ceil(peak/4)*4 or 1
        for offset in range(0,len(labels),12):
            part=labels[offset:offset+12]; top,bottom=self.chart_box(title+(' (continued)' if offset else ''),225); left=self.m+53; right=self.w-self.m-20; base=bottom+49; charttop=top-53; ht=charttop-base; gw=(right-left)/len(part); bw=min(36,gw*.77/max(1,len(series)))
            for i in range(5):
                y=base+ht*i/4; self.c.setStrokeColor(HexColor(LINE)); self.c.line(left,y,right,y); self.text(fmt(peak*i/4),left-6,y-2,7.2,MUTED,False,'right')
            for j,k in enumerate(part):
                x=left+gw*(j+.5); ls=wrap(k,gw-3,7.2)
                for z,s in enumerate(ls[:3]): self.text(s,x,base-12-z*9,7.2,MUTED,False,'center')
                for i,(name,vals,color) in enumerate(series):
                    v=vals.get(k,0); bh=ht*v/peak; xx=x+(i-len(series)/2)*bw; self.c.setFillColor(HexColor(color)); self.c.rect(xx,base,max(1,bw-2),max(0,bh),stroke=0,fill=1)
            if len(series)>1:
                x=left
                for name,_,color in series:
                    self.rect(x,top-38,8,8,color,None,2); self.text(name,x+12,top-37,8,MUTED); x+=text_width(name,8)+26
        if any(len(wrap(k,(self.inner-43)/min(12,len(labels))-3,7.2))>3 for k in labels):
            self.table(pd.DataFrame({'Full category label':labels,**{name:[vals.get(k,0) for k in labels] for name,vals,_ in series}}))
    def draw(self,blocks):
        for kind,val in blocks:
            if kind=='title': continue
            if kind=='cards': self.cards(val)
            elif kind=='chart': self.chart(val)
            elif kind=='table': self.table(val)
            elif kind=='metric': self.metric(*val)
            elif kind=='subheader': self.need(55); self.lines(val,13,TXT,True)
            else: self.lines(val,9,C[2] if kind=='success' else MUTED)
    def finish(self): self.c.showPage(); self.c.save(); return self.buf.getvalue()

class PDFExportError(RuntimeError):
    def __init__(self,section,stage,cause):
        # Safe diagnostics: no original values, paths or Google credentials.
        self.section=section
        self.stage=stage
        self.cause_type=type(cause).__name__
        super().__init__(f'{section} / {stage} ({self.cause_type})')

def build_pdf(scope,page,df,quality,f,dates,workers,areas,visits,stamp,mode,tab):
    if scope not in ('current','all') or page not in PAGES: raise ValueError('Invalid export scope')
    period=' – '.join(str(d) for d in dates) if len(dates)==2 else 'All loaded dates (incomplete selection)'
    filters=f'Dates: {period} | Workers: {", ".join(workers) or "All"} | Areas: {", ".join(areas) or "All"} | Visits: {", ".join("First visit" if n==0 else f"Follow-up {n}" for n in visits) or "All"}'
    try:
        report=Report(f'{mode} / {tab} / {stamp:%Y-%m-%d %H:%M}',filters)
    except Exception as exc:
        raise PDFExportError('PDF','Initialization',exc) from exc
    for name in (PAGES if scope=='all' else (page,)):
        try:
            sink=Collector()
            render_page(sink,name,df,quality,f,dates,workers,areas,visits)
        except Exception as exc:
            raise PDFExportError(name,'Dashboard data',exc) from exc
        try:
            report.start(name)
            for block in sink.blocks:
                try:
                    report.draw([block])
                except Exception as exc:
                    raise PDFExportError(name,'Rendering '+block[0],exc) from exc
        except PDFExportError:
            raise
        except Exception as exc:
            raise PDFExportError(name,'Page layout',exc) from exc
    try:
        return report.finish()
    except Exception as exc:
        raise PDFExportError('PDF','Finalization',exc) from exc

def export_dialog(*args):
    import streamlit as st
    @st.dialog('Export PDF')
    def show():
        choice=st.radio('Select export scope', ['Export Current Page','Export All Pages'],key='bf_pdf_scope')
        st.caption('Current filters and the last successfully loaded snapshot will be used.')
        if st.button('Generate PDF',type='primary',key='bf_pdf_generate'):
            try:
                scope='current' if choice=='Export Current Page' else 'all'
                with st.spinner('Generating PDF...'):
                    data=build_pdf(scope,*args)
                st.download_button('Download PDF',data,file_name=f'Befrienders_{args[0].replace(" ","_") if scope=="current" else "All_Pages"}_{args[8]:%Y%m%d_%H%M}.pdf',mime='application/pdf',key='bf_pdf_download')
            except PDFExportError as exc:
                st.error(f'PDF export failed: {exc}. No incomplete PDF was downloaded.')
            except Exception as exc:
                st.error(f'PDF export failed ({type(exc).__name__}).')
    show()
