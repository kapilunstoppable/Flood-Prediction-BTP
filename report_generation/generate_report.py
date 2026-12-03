#!/usr/bin/env python3
"""Build the editable RiverGuard BTP report from report_source.md."""
from __future__ import annotations
import re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
from PIL import Image
from docx import Document
from docx.enum.section import WD_SECTION_START
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / "report_generation"
ASSETS = ROOT / "report_assets"
SOURCE = GEN / "report_source.md"
OUT = ROOT / "BTP_Final_Report.docx"
NAVY, BLUE, TEAL, GOLD = "#16324F", "#2E6F95", "#3C8D8A", "#D99B35"
PALE, INK, MID, GRID = "#EAF1F5", "#202B36", "#687785", "#D7E0E6"

def box(ax, xy, wh, text, fc=PALE, ec=BLUE, fontsize=9.5, weight="normal"):
    x, y = xy
    w, h = wh
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.025",
                                linewidth=1.2, edgecolor=ec, facecolor=fc))
    ax.text(x+w/2, y+h/2, text, ha="center", va="center", fontsize=fontsize,
            color=INK, weight=weight, wrap=True)

def arrow(ax, start, end, color=BLUE, rad=0):
    ax.add_patch(FancyArrowPatch(start, end, arrowstyle="-|>", mutation_scale=12,
                                 linewidth=1.3, color=color, connectionstyle=f"arc3,rad={rad}"))

def save_diagram(name, title, draw, figsize=(10, 3.8)):
    fig, ax = plt.subplots(figsize=figsize)
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    draw(ax)
    fig.suptitle(title, fontsize=14, color=NAVY, fontweight="bold", y=.98)
    fig.tight_layout(rect=(.02, .02, .98, .92))
    fig.savefig(ASSETS/name, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

def build_visuals():
    ASSETS.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8.2, 5))
    ax.set_xlim(94.12, 94.39); ax.set_ylim(26.75, 26.97)
    ax.set_xlabel("Longitude (degrees east)"); ax.set_ylabel("Latitude (degrees north)")
    ax.set_xticks([94.15, 94.20, 94.25, 94.30, 94.35])
    ax.set_yticks([26.76, 26.80, 26.84, 26.88, 26.92, 26.96])
    ax.grid(color=GRID, linewidth=.8)
    ax.scatter([94.2517], [26.8606], s=150, marker="*", color=GOLD, edgecolor=NAVY, zorder=3)
    ax.annotate("Neamatighat" + chr(10) + "26.8606 N, 94.2517 E" + chr(10) + "Brahmaputra",
                (94.2517, 26.8606), xytext=(94.275, 26.89),
                arrowprops={"arrowstyle":"->","color":NAVY}, fontsize=10, color=NAVY)
    ax.text(.02, .02, "Coordinate locator only; no channel or boundary is inferred.",
            transform=ax.transAxes, fontsize=8, color=MID)
    ax.set_title("CWC FFS station coordinates", color=NAVY)
    fig.tight_layout()
    fig.savefig(ASSETS/"station_locator.png", dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    def system(ax):
        specs = [
            ("CWC FFS API" + chr(10) + "stage observations",.02,.64,.18,.20,PALE,BLUE),
            ("Source audit" + chr(10) + "station + thresholds",.25,.64,.18,.20,PALE,BLUE),
            ("Preprocessing" + chr(10) + "hourly bins + gaps",.48,.64,.18,.20,PALE,BLUE),
            ("Features + targets" + chr(10) + "1–24 h leads",.71,.64,.24,.20,PALE,BLUE),
            ("Model evaluation" + chr(10) + "Persistence, LR, RF," + chr(10) + "XGBoost, LSTM",.22,.17,.22,.25,"#E8F3F0",TEAL),
            ("SQLite" + chr(10) + "sources, stations," + chr(10) + "observations, runs",.51,.17,.19,.25,PALE,BLUE),
            ("Streamlit dashboard" + chr(10) + "history, forecasts," + chr(10) + "threshold status",.76,.17,.20,.25,"#FFF4E1",GOLD)]
        for t,x,y,w,h,fc,ec in specs: box(ax,(x,y),(w,h),t,fc,ec,9,"bold")
        for a,b in [((.20,.74),(.25,.74)),((.43,.74),(.48,.74)),((.66,.74),(.71,.74)),
                    ((.82,.64),(.44,.42)),((.44,.30),(.51,.30)),((.70,.30),(.76,.30))]: arrow(ax,a,b)
        ax.text(.02,.42,"Raw data are preserved; missing hours remain missing.",fontsize=8.5,color=MID)
    save_diagram("system_architecture.png","RiverGuard AI system architecture",system)

    def workflow(ax):
        specs=[
            ("CWC FFS" + chr(10) + "raw feed",.02,.64,.16,.20,PALE,BLUE),
            ("Check station," + chr(10) + "clock, values",.21,.64,.17,.20,PALE,BLUE),
            ("Deduplicate + " + chr(10) + "hourly median",.41,.64,.17,.20,PALE,BLUE),
            ("Retain missing" + chr(10) + "hours as gaps",.61,.64,.17,.20,PALE,BLUE),
            ("Origin features + " + chr(10) + "exact targets",.81,.64,.17,.20,PALE,BLUE),
            ("Train 70%",.19,.17,.18,.20,"#E8F3F0",TEAL),
            ("Validation 15%" + chr(10) + "select by MAE",.42,.17,.20,.20,"#FFF4E1",GOLD),
            ("Test 15%" + chr(10) + "final score",.68,.17,.18,.20,"#FFF4E1",GOLD)]
        for t,x,y,w,h,fc,ec in specs: box(ax,(x,y),(w,h),t,fc,ec,9,"bold")
        for a,b in [((.18,.74),(.21,.74)),((.38,.74),(.41,.74)),((.58,.74),(.61,.74)),
                    ((.78,.74),(.81,.74)),((.87,.64),(.60,.37)),((.37,.27),(.42,.27)),((.62,.27),(.68,.27))]:
            arrow(ax,a,b)
        ax.text(.02,.40,"No rainfall or discharge enters the reported fit.",fontsize=8.5,color=MID)
    save_diagram("model_workflow.png","Data preparation and model evaluation workflow",workflow)

    def features(ax):
        box(ax,(.02,.52),(.22,.24),"Observed stage up to origin t",PALE,BLUE,10,"bold")
        box(ax,(.30,.68),(.25,.19),"Lags: 0, 1, 3, 6, 12, 24 h","#E8F3F0",TEAL,9)
        box(ax,(.30,.40),(.25,.19),"Rolling mean, std, min, max","#E8F3F0",TEAL,9)
        box(ax,(.30,.12),(.25,.19),"Stage changes + calendar","#E8F3F0",TEAL,9)
        box(ax,(.66,.52),(.29,.24),"Feature vector x(t)" + chr(10) + "known at origin",PALE,BLUE,10,"bold")
        box(ax,(.66,.14),(.29,.20),"Exact targets: stage(t+h)" + chr(10) + "h = 1, 3, 6, 12, 24 h","#FFF4E1",GOLD,9,"bold")
        for y in [.77,.495,.215]: arrow(ax,(.24,.64),(.30,y))
        arrow(ax,(.55,.55),(.66,.64)); arrow(ax,(.81,.52),(.81,.34))
        ax.text(.30,.02,"Optional rainfall fields are absent from the reported model run.",fontsize=8,color=MID)
    save_diagram("feature_engineering.png","Origin-time feature construction",features)

    def xgb(ax):
        box(ax,(.02,.40),(.17,.23),"Training rows" + chr(10) + "and residuals",PALE,BLUE,9,"bold")
        box(ax,(.27,.68),(.19,.18),"Tree 1" + chr(10) + "initial fit","#E8F3F0",TEAL,9)
        box(ax,(.27,.40),(.19,.18),"Tree 2" + chr(10) + "residual update","#E8F3F0",TEAL,9)
        box(ax,(.27,.12),(.19,.18),"Tree k" + chr(10) + "regularized update","#E8F3F0",TEAL,9)
        box(ax,(.59,.40),(.19,.23),"Additive tree" + chr(10) + "ensemble",PALE,BLUE,9.5,"bold")
        box(ax,(.84,.40),(.14,.23),"Stage" + chr(10) + "forecast","#FFF4E1",GOLD,9.5,"bold")
        arrow(ax,(.19,.515),(.27,.77),rad=-.15); arrow(ax,(.19,.515),(.27,.49))
        arrow(ax,(.19,.515),(.27,.21),rad=.15); arrow(ax,(.46,.77),(.59,.57),rad=.1)
        arrow(ax,(.46,.49),(.59,.51)); arrow(ax,(.46,.21),(.59,.45),rad=-.1)
        arrow(ax,(.78,.515),(.84,.515))
        ax.text(.27,.02,"Conceptual diagram of sequential tree boosting.",fontsize=8,color=MID)
    save_diagram("xgboost_concept.png","Gradient-boosted tree concept",xgb)

    def lstm(ax):
        specs=[("24 hourly" + chr(10) + "feature rows",.02,.39,.16,.24,PALE,BLUE),
               ("LSTM" + chr(10) + "16 units",.24,.39,.16,.24,"#E8F3F0",TEAL),
               ("Dropout" + chr(10) + "0.1",.46,.39,.13,.24,PALE,BLUE),
               ("Dense" + chr(10) + "8 ReLU",.65,.39,.14,.24,PALE,BLUE),
               ("Linear" + chr(10) + "1 output",.84,.39,.14,.24,"#FFF4E1",GOLD)]
        for t,x,y,w,h,fc,ec in specs: box(ax,(x,y),(w,h),t,fc,ec,9.5,"bold")
        for a,b in [((.18,.51),(.24,.51)),((.40,.51),(.46,.51)),((.59,.51),(.65,.51)),((.79,.51),(.84,.51))]:
            arrow(ax,a,b)
        ax.text(.02,.17,"Output is stage change from origin, restored to metres for scoring.",fontsize=8.5,color=MID)
    save_diagram("lstm_architecture.png","Implemented LSTM model architecture",lstm)

    def risk(ax):
        box(ax,(.02,.57),(.18,.22),"Observed or" + chr(10) + "predicted stage",PALE,BLUE,9.5,"bold")
        box(ax,(.29,.57),(.22,.22),"Verified station" + chr(10) + "+ thresholds",PALE,BLUE,9)
        box(ax,(.60,.72),(.18,.17),"≥ 85.54 m" + chr(10) + "DANGER","#FBE5E2","#B64B45",9,"bold")
        box(ax,(.60,.47),(.18,.17),"≥ 84.54 m" + chr(10) + "WARNING","#FFF4E1",GOLD,9,"bold")
        box(ax,(.60,.22),(.18,.17),"< 84.54 m" + chr(10) + "NORMAL","#E8F3F0",TEAL,9,"bold")
        box(ax,(.83,.46),(.15,.20),"Show margin" + chr(10) + "or first crossing",PALE,BLUE,8.5)
        arrow(ax,(.20,.68),(.29,.68)); arrow(ax,(.51,.68),(.60,.80),rad=-.1)
        arrow(ax,(.51,.65),(.60,.55)); arrow(ax,(.51,.62),(.60,.30),rad=.1)
        for y in [.80,.55,.30]: arrow(ax,(.78,y),(.83,.56))
        ax.text(.02,.07,"Point-threshold comparison; no probability or inundation extent is estimated.",fontsize=8,color=MID)
    save_diagram("risk_workflow.png","Station threshold comparison workflow",risk)

    def db(ax):
        specs=[("data_sources" + chr(10) + "agency, URL",.02,.66,.21,.19,PALE,BLUE),
               ("stations" + chr(10) + "identity, thresholds",.29,.66,.22,.19,PALE,BLUE),
               ("observations" + chr(10) + "station, time, level",.58,.66,.22,.19,"#E8F3F0",TEAL),
               ("model_runs" + chr(10) + "model, lead, metrics",.29,.20,.22,.19,PALE,BLUE),
               ("forecasts + risk" + chr(10) + "origin, target, stage",.65,.20,.27,.19,"#FFF4E1",GOLD)]
        for t,x,y,w,h,fc,ec in specs: box(ax,(x,y),(w,h),t,fc,ec,9,"bold")
        arrow(ax,(.23,.75),(.29,.75)); arrow(ax,(.51,.75),(.58,.75))
        arrow(ax,(.40,.66),(.40,.39)); arrow(ax,(.51,.30),(.65,.30))
        arrow(ax,(.70,.66),(.78,.39))
        ax.text(.02,.05,"Entity sketch based on the project SQLite schema.",fontsize=8,color=MID)
    save_diagram("database_flow.png","SQLite entities used in RiverGuard AI",db)

    def split(ax):
        for a,b,c,label in [(.04,.67,BLUE,"Train 70%" + chr(10) + "fit model"),
                            (.67,.82,TEAL,"Validation 15%" + chr(10) + "select by MAE"),
                            (.82,.96,GOLD,"Test 15%" + chr(10) + "final score")]:
            ax.plot([a,b],[.52,.52],color=c,linewidth=14,solid_capstyle="butt")
            ax.text((a+b)/2,.73,label,ha="center",va="center",fontsize=9,color=INK,weight="bold")
        ax.annotate("Chronological target-time order",xy=(.96,.52),xytext=(.96,.23),ha="right",
                    arrowprops={"arrowstyle":"->","color":NAVY},fontsize=8.5,color=MID)
        ax.set_xlim(0,1); ax.set_ylim(0,1); ax.axis("off")
    save_diagram("chronological_split.png","Chronological training, validation, and test design",split,(10,2.8))

    metrics = pd.read_csv(ROOT/"reports"/"model_results"/"metrics.csv")
    order = ["Persistence","Linear Regression","Random Forest","XGBoost","LSTM"]
    pivot = metrics.pivot(index="horizon_hours",columns="model",values="mae")[order]
    ax = pivot.plot(kind="bar",figsize=(9.2,4.7),width=.82,
                    color=[NAVY,BLUE,TEAL,GOLD,"#8C6BB1"])
    ax.set_xlabel("Forecast horizon (hours)"); ax.set_ylabel("Held-out MAE (m)")
    ax.set_title("Test MAE by candidate model",color=NAVY,fontweight="bold")
    ax.grid(axis="y",color=GRID,linewidth=.7); ax.set_axisbelow(True)
    ax.legend(frameon=False,ncol=3,fontsize=8); ax.spines[["top","right"]].set_visible(False)
    plt.tight_layout()
    plt.savefig(ASSETS/"model_test_mae_by_horizon.png",dpi=220,bbox_inches="tight",facecolor="white")
    plt.close()
    for horizon in [3,6]:
        imp = pd.read_csv(ROOT/"reports"/"model_results"/f"feature_importance_{horizon}h.csv").head(10).sort_values("importance")
        fig, ax = plt.subplots(figsize=(8,4.2))
        ax.barh(imp["feature"],imp["importance"],color=BLUE)
        ax.set_xlabel("XGBoost split importance")
        ax.set_title(f"XGBoost feature importance, {horizon} h",color=NAVY,fontweight="bold")
        ax.grid(axis="x",color=GRID,linewidth=.7); ax.set_axisbelow(True)
        ax.spines[["top","right"]].set_visible(False); fig.tight_layout()
        fig.savefig(ASSETS/f"xgb_feature_importance_{horizon}h.png",dpi=220,bbox_inches="tight",facecolor="white")
        plt.close(fig)

def set_cell_shading(cell, fill):
    shd=OxmlElement("w:shd"); shd.set(qn("w:fill"),fill); cell._tc.get_or_add_tcPr().append(shd)

def repeat_header(row):
    el=OxmlElement("w:tblHeader"); el.set(qn("w:val"),"true"); row._tr.get_or_add_trPr().append(el)

def keep_row(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

def keep_row_with_next(row):
    for cell in row.cells:
        for paragraph in cell.paragraphs:
            paragraph.paragraph_format.keep_with_next=True

def add_field(paragraph, instruction, result="1", hidden=False):
    begin=OxmlElement("w:fldChar"); begin.set(qn("w:fldCharType"),"begin")
    instr=OxmlElement("w:instrText"); instr.set(qn("xml:space"),"preserve"); instr.text=f" {instruction} "
    separate=OxmlElement("w:fldChar"); separate.set(qn("w:fldCharType"),"separate")
    text=OxmlElement("w:t"); text.text=result
    end=OxmlElement("w:fldChar"); end.set(qn("w:fldCharType"),"end")
    paragraph.add_run()._r.append(begin)
    ir=OxmlElement("w:r"); ir.append(instr); paragraph._p.append(ir)
    sr=OxmlElement("w:r"); sr.append(separate); paragraph._p.append(sr)
    rr=OxmlElement("w:r")
    if hidden:
        rpr=OxmlElement("w:rPr"); rpr.append(OxmlElement("w:vanish")); rr.append(rpr)
    rr.append(text); paragraph._p.append(rr)
    er=OxmlElement("w:r"); er.append(end); paragraph._p.append(er)

def add_simple_field(paragraph,instruction,result="1"):
    field=OxmlElement("w:fldSimple")
    field.set(qn("w:instr"),f" {instruction} ")
    run=OxmlElement("w:r"); text=OxmlElement("w:t"); text.text=str(result)
    run.append(text); field.append(run); paragraph._p.append(field)

def set_pgnum(section,fmt=None,start=None):
    el=section._sectPr.find(qn("w:pgNumType"))
    if el is None:
        el=OxmlElement("w:pgNumType"); section._sectPr.append(el)
    if fmt: el.set(qn("w:fmt"),fmt)
    if start is not None: el.set(qn("w:start"),str(start))

def page_field(section,fmt=None,start=None):
    section.footer.is_linked_to_previous=False
    p=section.footer.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before=Pt(0); p.paragraph_format.space_after=Pt(0); p.paragraph_format.line_spacing=1
    add_field(p,"PAGE")
    for r in p.runs: r.font.name="Times New Roman"; r.font.size=Pt(10)
    if fmt: set_pgnum(section,fmt,start)

def configure(doc):
    s=doc.sections[0]
    s.page_width=Inches(8.27); s.page_height=Inches(11.69)
    s.left_margin=Inches(1.5); s.right_margin=Inches(1); s.top_margin=Inches(1); s.bottom_margin=Inches(1)
    s.header_distance=Inches(.45); s.footer_distance=Inches(.45)
    n=doc.styles["Normal"]; n.font.name="Times New Roman"; n.font.size=Pt(12); n.font.color.rgb=RGBColor(32,43,54)
    n.paragraph_format.line_spacing=1.5; n.paragraph_format.space_after=Pt(6); n.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
    for name,size,bold,italic,align,before,after in [
        ("Heading 1",18,True,False,WD_ALIGN_PARAGRAPH.CENTER,0,36),
        ("Heading 2",14,True,False,WD_ALIGN_PARAGRAPH.LEFT,12,5),
        ("Heading 3",12,True,False,WD_ALIGN_PARAGRAPH.LEFT,8,3),
        ("Heading 4",12,True,True,WD_ALIGN_PARAGRAPH.LEFT,7,3)]:
        st=doc.styles[name]; st.font.name="Times New Roman"; st.font.size=Pt(size); st.font.bold=bold
        st.font.italic=italic; st.font.color.rgb=RGBColor(22,50,79); st.paragraph_format.alignment=align
        st.paragraph_format.space_before=Pt(before); st.paragraph_format.space_after=Pt(after)
        st.paragraph_format.keep_with_next=True; st.paragraph_format.line_spacing=1.15
    cap=doc.styles["Caption"]; cap.font.name="Times New Roman"; cap.font.size=Pt(10)
    cap.font.color.rgb=RGBColor(58,73,85); cap.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_before=Pt(3); cap.paragraph_format.space_after=Pt(9)
    cap.paragraph_format.line_spacing=1.1
    upd=doc.settings.element.find(qn("w:updateFields"))
    if upd is None: upd=OxmlElement("w:updateFields"); doc.settings.element.append(upd)
    upd.set(qn("w:val"),"true")
    # Set an explicit right tab within the A4 text block so generated Word
    # contents and figure/table lists retain their page-number column.
    for name,indent in [("TOC 1",0),("TOC 2",.25),("TOC 3",.5),("Table of Figures",0)]:
        try: st=doc.styles[name]
        except KeyError: st=doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        st.font.name="Times New Roman"; st.font.size=Pt(10.5)
        st.paragraph_format.left_indent=Inches(indent)
        st.paragraph_format.first_line_indent=Inches(0)
        st.paragraph_format.space_before=Pt(0); st.paragraph_format.space_after=Pt(3)
        st.paragraph_format.line_spacing=1.05
        st.paragraph_format.tab_stops.add_tab_stop(Inches(5.77),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)

def next_odd(doc,roman=False,arabic=False,preliminary=False):
    s=doc.add_section(WD_SECTION_START.ODD_PAGE)
    s.page_width=Inches(8.27); s.page_height=Inches(11.69)
    s.left_margin=Inches(1.5); s.right_margin=Inches(1); s.top_margin=Inches(1); s.bottom_margin=Inches(1)
    s.header_distance=Inches(.45); s.footer_distance=Inches(.45)
    if roman: page_field(s,"lowerRoman",1)
    elif arabic: page_field(s,"decimal",1)
    elif preliminary: page_field(s,"lowerRoman")
    else:
        # add_section() copies the preceding section's pgNumType. Remove that
        # copied restart so chapter/appendix section breaks continue counting.
        inherited= s._sectPr.find(qn("w:pgNumType"))
        if inherited is not None: s._sectPr.remove(inherited)
        s.footer.is_linked_to_previous=True
    return s

def inline(p,text):
    pat=re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|_[^_]+_)"); pos=0
    for m in pat.finditer(text):
        if m.start()>pos: p.add_run(text[pos:m.start()])
        token=m.group(0)
        if token.startswith("**"): r=p.add_run(token[2:-2]); r.bold=True
        else: r=p.add_run(token[1:-1]); r.italic=True
        pos=m.end()
    if pos<len(text): p.add_run(text[pos:])
    for r in p.runs: r.font.name="Times New Roman"

def title_case(text):
    acr={"CWC","NWIC","IMD","LSTM","XGBoost","RF","SQLite","API","HFL","HHS","MAE","RMSE","R²","AI","ML"}
    out=[]
    for w in text.split():
        clean=re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9²]+$","",w)
        if clean in acr: out.append(w)
        elif re.fullmatch(r"\d+(\.\d+)*",clean or ""): out.append(w)
        elif clean: out.append(w[0].upper()+w[1:])
        else: out.append(w)
    return " ".join(out)

def chapter_open(doc,num,title):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    p.paragraph_format.space_after=Pt(18); p.paragraph_format.line_spacing=1
    r=p.add_run(f"Chapter {num}"); r.font.name="Times New Roman"; r.font.size=Pt(14); r.bold=True; r.font.color.rgb=RGBColor(22,50,79)
    h=doc.add_paragraph(style="Heading 1"); h.paragraph_format.space_after=Pt(36); inline(h,title.upper())

def appendix_open(doc,letter,title):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.RIGHT; p.paragraph_format.space_after=Pt(18)
    r=p.add_run(f"Appendix {letter}"); r.font.name="Times New Roman"; r.font.size=Pt(14); r.bold=True
    h=doc.add_paragraph(style="Heading 1"); h.paragraph_format.space_after=Pt(30); inline(h,title.upper())

def figure(doc,key,caption,chapter,counts):
    path=ASSETS/key
    if not path.exists():
        p=doc.add_paragraph(f"[Missing figure asset: {key}]"); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; return
    with Image.open(path) as im: wpx,hpx=im.size
    scale=min(Inches(5.7)/wpx,Inches(4.35)/hpx)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next=True
    p.add_run().add_picture(str(path),width=int(wpx*scale),height=int(hpx*scale))
    counts[chapter]=counts.get(chapter,0)+1; num=counts[chapter]
    cap=doc.add_paragraph(style="Caption"); cap.paragraph_format.keep_together=True
    inline(cap,f"Fig. {chapter}.")
    add_simple_field(cap,"SEQ Figure \\* ARABIC \\s 1",str(num))
    inline(cap,f": {caption}")

def table(doc,rows,caption,chapter,counts):
    if not rows: return
    counts[chapter]=counts.get(chapter,0)+1; num=counts[chapter]
    cap=doc.add_paragraph(style="Caption"); cap.alignment=WD_ALIGN_PARAGRAPH.LEFT; cap.paragraph_format.keep_with_next=True
    inline(cap,f"Table {chapter}.")
    add_simple_field(cap,"SEQ Table \\* ARABIC \\s 1",str(num))
    inline(cap,f": {caption}")
    ncols=max(len(r) for r in rows); t=doc.add_table(rows=1,cols=ncols); t.style="Table Grid"; t.autofit=False
    width=Inches(5.72)/ncols
    for c,v in enumerate(rows[0]):
        cell=t.rows[0].cells[c]; cell.width=width; cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER; set_cell_shading(cell,"DCE8EF")
        p=cell.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(1); p.paragraph_format.line_spacing=1
        r=p.add_run(v); r.bold=True; r.font.name="Times New Roman"; r.font.size=Pt(7.8 if ncols>5 else 9); r.font.color.rgb=RGBColor(22,50,79)
    repeat_header(t.rows[0]); keep_row(t.rows[0]); keep_row_with_next(t.rows[0])
    for data in rows[1:]:
        row=t.add_row(); keep_row(row)
        for c in range(ncols):
            cell=row.cells[c]; cell.width=width; cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p=cell.paragraphs[0]; p.alignment=WD_ALIGN_PARAGRAPH.LEFT if c<2 else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after=Pt(1); p.paragraph_format.space_before=Pt(1); p.paragraph_format.line_spacing=1
            r=p.add_run(data[c] if c<len(data) else ""); r.font.name="Times New Roman"; r.font.size=Pt(7.7 if ncols>5 else 8.8)
    doc.add_paragraph().paragraph_format.space_after=Pt(2)

def parse_table(lines):
    rows=[]
    for line in lines:
        cells=[c.strip() for c in line.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?",c.replace(" ","")) for c in cells): continue
        rows.append(cells)
    return rows

def toc_field(doc,instruction):
    p=doc.add_paragraph(); p.paragraph_format.line_spacing=1.1
    add_field(p,instruction,"Update field in Word to populate page numbers")

def cover(doc):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_before=Pt(10); p.paragraph_format.space_after=Pt(20)
    r=p.add_run("Report for end-semester evaluation of CE4198P course"); r.font.name="Times New Roman"; r.font.size=Pt(14); r.bold=True
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(13)
    r=p.add_run("Machine Learning-Based River Water Level Forecasting" + chr(10) + "for Flood Prediction and Early Warning")
    r.font.name="Times New Roman"; r.font.size=Pt(20); r.bold=True; r.font.color.rgb=RGBColor(22,50,79)
    for text,size,bold,after in [
        ("Submitted by",12,False,4),("Kapil Kumar",14,True,3),("Roll Number: [Insert Roll Number]",12,False,14),
        ("Under the supervision of",12,False,4),("Prof. (Dr.) Rajib Kumar Bhattacharyjya",13,True,12)]:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(after)
        r=p.add_run(text); r.font.name="Times New Roman"; r.font.size=Pt(size); r.bold=bold
    logo=ASSETS/"iitg_logo.png"
    if logo.exists():
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(8)
        p.add_run().add_picture(str(logo),width=Inches(1.15))
    for text in ["Department of Civil Engineering","Indian Institute of Technology Guwahati","November 2026"]:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(2)
        r=p.add_run(text); r.font.name="Times New Roman"; r.font.size=Pt(12); r.bold=("Institute" in text)

def front_matter(doc,tables):
    cover(doc); next_odd(doc,roman=True)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(24)
    r=p.add_run("CERTIFICATE"); r.font.name="Times New Roman"; r.font.size=Pt(18); r.bold=True
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.first_line_indent=Inches(.4)
    p.add_run("This is to certify that the project report entitled “Machine Learning-Based River Water Level Forecasting for Flood Prediction and Early Warning” submitted by Kapil Kumar (Roll Number: [Insert Roll Number]) for the end-semester evaluation of CE4198P has been carried out under the supervision of Prof. (Dr.) Rajib Kumar Bhattacharyjya, Department of Civil Engineering, Indian Institute of Technology Guwahati. The report describes work completed in the RiverGuard AI project repository and is presented for academic evaluation.")
    doc.add_paragraph(); doc.add_paragraph()
    for text in ["Date: November 2026","Supervisor signature: ______________________________","Prof. (Dr.) Rajib Kumar Bhattacharyjya","Department of Civil Engineering","Indian Institute of Technology Guwahati"]:
        p=doc.add_paragraph(); p.paragraph_format.space_after=Pt(4); p.add_run(text)
    next_odd(doc,preliminary=True)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(18)
    r=p.add_run("ABSTRACT"); r.font.name="Times New Roman"; r.font.size=Pt(18); r.bold=True
    abstract=("River flooding in Assam is influenced by monsoon rainfall, upstream runoff, tributary inflows, channel conditions, and the dynamics of the Brahmaputra floodplain. This project develops and evaluates a research prototype for short-horizon river stage forecasting at Neamatighat, station 019-UBDDIB, using the Central Water Commission (CWC) Flood Forecast System public API. The refreshed raw extract contains 114,138 stage readings from 30 December 1978 to 12 November 2026. The 2021–2025 model window has 24,520 observed hourly bins out of 43,811 expected bins, or 55.97% coverage; gaps are preserved. One CWC bulletin observation on 20 June 2024 at 14:00, 85.19 m, matches the API. The nearest CWC rainfall extract has 24,274 rows but no numeric measurements, so rainfall was excluded; the model is stage-only. The study builds lag, rolling-statistic, stage-change, and calendar features and compares persistence, linear regression, random forest, XGBoost, and LSTM models at direct leads of 1, 3, 6, 12, and 24 hours. Samples are split chronologically into 70% training, 15% validation, and 15% testing; validation MAE selects a separate model for each horizon. Persistence is selected at 1 hour, XGBoost at 3 and 6 hours, and LSTM at 12 and 24 hours. Held-out MAE ranges from 0.00820 m at 1 hour to 0.12684 m at 24 hours. Selected models improve on persistence at 3–24 hours in this holdout and tie it at 1 hour. The dashboard compares observations and forecasts with CWC warning and danger levels of 84.54 m and 85.54 m. The work contributes a documented source audit, aligned model comparisons, and an interactive research interface. Its evidence is limited by sparse sampling, unavailable rainfall, an unspecified source timezone, threshold differences between CWC and Assam WRD, and the absence of calibrated uncertainty and inundation modelling.")
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.first_line_indent=Inches(.35); inline(p,abstract)
    next_odd(doc,preliminary=True)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(18)
    r=p.add_run("ACKNOWLEDGEMENT"); r.font.name="Times New Roman"; r.font.size=Pt(18); r.bold=True
    ack=("I express my sincere gratitude to my project supervisor, Prof. (Dr.) Rajib Kumar Bhattacharyjya, for guidance and academic supervision during the development and evaluation of this project. I thank the Department of Civil Engineering and the Water Resource Engineering and Management Division at the Indian Institute of Technology Guwahati for the academic setting in which this work was completed. I also acknowledge the public hydrological records and documentation made available by the Central Water Commission, the National Water Informatics Centre, and the Assam Water Resources Department, which enabled the source review and station-level analysis. The report describes the datasets and their limitations as inspected in the project repository. Responsibility for the analysis and any remaining errors rests with the author.")
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY; p.paragraph_format.first_line_indent=Inches(.35); inline(p,ack)
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.RIGHT; p.paragraph_format.space_before=Pt(18); p.add_run("Kapil Kumar")
    next_odd(doc,preliminary=True)
    for title,field in [("TABLE OF CONTENTS",'TOC \\o "1-3" \\h \\u'),("LIST OF SYMBOLS AND ABBREVIATIONS",None)]:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(15)
        r=p.add_run(title); r.font.name="Times New Roman"; r.font.size=Pt(16 if "SYMBOLS" in title else 18); r.bold=True
        if field: toc_field(doc,field)
        else:
            symbols=[["Symbol / term","Meaning"],["AI","Artificial Intelligence"],["ASDMA","Assam State Disaster Management Authority"],
                     ["CWC","Central Water Commission"],["HFL","Highest Flood Level"],["HHS","Source datatype code returned in CWC FFS feed"],
                     ["IMD","India Meteorological Department"],["LSTM","Long Short-Term Memory"],["MAE","Mean Absolute Error"],
                     ["ML","Machine Learning"],["NWIC","National Water Informatics Centre"],["R²","Coefficient of determination"],
                     ["RF","Random Forest"],["RMSE","Root Mean Squared Error"],["t","Forecast origin time"],
                     ["h","Forecast horizon in hours"],["y","Observed stage in metres"],["ŷ","Predicted stage in metres"]]
            table(doc,symbols,"Symbols and abbreviations","P",tables)
        next_odd(doc,preliminary=True)
    for title,field in [("LIST OF TABLES",'TOC \\h \\c "Table"'),("LIST OF FIGURES",'TOC \\h \\c "Figure"')]:
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(15)
        r=p.add_run(title); r.font.name="Times New Roman"; r.font.size=Pt(18); r.bold=True
        toc_field(doc,field); next_odd(doc,preliminary=True)
def source_to_doc(doc):
    raw=SOURCE.read_text(encoding="utf-8-sig").splitlines()
    figs,tables={},{}; chapter="0"; i=0; refs=False
    while i<len(raw):
        line=raw[i].strip()
        if not line: i+=1; continue
        if line.startswith("# CHAPTER "):
            m=re.match(r"# CHAPTER (\d+):\s*(.+)",line); number,title=m.group(1),m.group(2)
            next_odd(doc,arabic=(number=="1")); chapter=number; chapter_open(doc,number,title); refs=False; i+=1; continue
        if line.startswith("# APPENDIX "):
            m=re.match(r"# APPENDIX ([A-F]):\s*(.+)",line); letter,title=m.group(1),m.group(2)
            next_odd(doc); chapter=letter; appendix_open(doc,letter,title); refs=False; i+=1; continue
        if line=="# REFERENCES":
            next_odd(doc); chapter="R"; refs=True
            p=doc.add_paragraph(style="Heading 1"); p.add_run("REFERENCES"); i+=1; continue
        if line.startswith("## "):
            p=doc.add_paragraph(style="Heading 2"); inline(p,title_case(line[3:].strip())); i+=1; continue
        if line.startswith("### "):
            p=doc.add_paragraph(style="Heading 3"); inline(p,line[4:].strip()); i+=1; continue
        if line.startswith("#### "):
            p=doc.add_paragraph(style="Heading 4"); inline(p,line[5:].strip()); i+=1; continue
        if line.startswith("[[FIG:"):
            m=re.match(r"\[\[FIG:([^|]+)\|(.+)\]\]",line)
            if m: figure(doc,m.group(1).strip(),m.group(2).strip(),chapter,figs)
            i+=1; continue
        if line.startswith("[[TABLE:"):
            caption=re.match(r"\[\[TABLE:(.+)\]\]",line).group(1).strip(); i+=1; lines=[]
            while i<len(raw) and raw[i].strip().startswith("|"): lines.append(raw[i].strip()); i+=1
            table(doc,parse_table(lines),caption,chapter,tables); continue
        if line.startswith("[[EQ:"):
            eq=re.match(r"\[\[EQ:(.+)\]\]",line).group(1).strip()
            p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.space_after=Pt(8)
            r=p.add_run(eq); r.font.name="Times New Roman"; r.italic=True; i+=1; continue
        if line.startswith("|"):
            lines=[]
            while i<len(raw) and raw[i].strip().startswith("|"): lines.append(raw[i].strip()); i+=1
            table(doc,parse_table(lines),"Additional report table",chapter,tables); continue
        if line.startswith("- "):
            p=doc.add_paragraph(style="List Bullet"); p.paragraph_format.left_indent=Inches(.25); inline(p,line[2:]); i+=1; continue
        if re.match(r"^\d+\.\s",line):
            p=doc.add_paragraph(style="List Number"); p.paragraph_format.left_indent=Inches(.25)
            inline(p,re.sub(r"^\d+\.\s","",line)); i+=1; continue
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.widow_control=True
        if refs:
            p.paragraph_format.left_indent=Inches(.28); p.paragraph_format.first_line_indent=Inches(-.28)
            p.paragraph_format.space_after=Pt(8); p.paragraph_format.line_spacing=1.15
        else: p.paragraph_format.first_line_indent=Inches(.32)
        inline(p,line); i+=1
    return figs,tables

def main():
    build_visuals()
    doc=Document(); configure(doc)
    props=doc.core_properties; props.title="Machine Learning-Based River Water Level Forecasting for Flood Prediction and Early Warning"
    props.subject="CE4198P end-semester B.Tech project report"; props.author="Kapil Kumar"
    props.keywords="Neamatighat; Brahmaputra; river stage; flood forecasting; RiverGuard AI"
    tabs={}
    front_matter(doc,tabs)
    figs,tables=source_to_doc(doc)
    doc.save(OUT)
    print(f"Created {OUT}")
    print(f"Chapters: 9; figures: {sum(figs.values())}; tables: {sum(tables.values()) + tabs.get('P',0)}")
    print(f"Figure counts: {figs}")
    print(f"Table counts: {tables}")

if __name__=="__main__":
    main()
