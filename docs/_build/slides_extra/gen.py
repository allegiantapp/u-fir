# -*- coding: utf-8 -*-
"""Three slide pictures (networks, Read an FIR, Case papers) in the deck's diagram style; 1376x768 CSS px."""
import json, math, pathlib, sys
import networkx as nx

HERE = pathlib.Path(__file__).parent
BIG = "<style>p,li{font-size:15.8px;line-height:1.45}.why{font-size:14.2px}.lvl .h{font-size:12px}.n{font-size:19.5px;margin-bottom:10px}.chip{font-size:14.2px;padding:3px 11px}.lvl{margin:10px 0}</style>"
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1376px;height:768px;overflow:hidden}
body{background:#F2EFDC;font-family:'Segoe UI',sans-serif;color:#292929;padding:34px 56px 0}
h1{font-size:33px;font-weight:700;color:#5D0F27;letter-spacing:-.2px}
.sub{font-size:15.5px;color:#6b6b6b;margin-top:8px;max-width:1180px;line-height:1.4}
.card{background:#fff;border:1.3px solid #cccbc7;border-radius:14px;padding:16px 20px}
.panel{background:#EBE8DB;border:1.6px solid #5D0F27}
.n{color:#5D0F27;font-weight:700;font-size:17px;margin-bottom:6px}
.n b{display:inline-block;width:26px}
p,li{font-size:13.6px;line-height:1.42}
ul{padding-left:17px} li{margin:2px 0}
.muted{color:#6b6b6b}
.band{position:absolute;left:56px;right:56px;background:#4E080F;color:#F2EFDC;border-radius:10px;padding:13px 22px;font-size:14.6px;font-weight:600;line-height:1.4}
.band b{letter-spacing:.4px;margin-right:10px}
.foot{position:absolute;left:56px;right:56px;font-size:12.6px;color:#6b6b6b}
.tag{display:inline-block;font-size:10.5px;font-weight:700;letter-spacing:.6px;border:1.2px solid #b37207;color:#8a5a05;background:#fbf3df;border-radius:4px;padding:1px 6px;vertical-align:2px}
.k{font-weight:700;color:#5D0F27}
.arrow{color:#5D0F27;font-size:30px;font-weight:700;display:flex;align-items:center;justify-content:center}
.chip{display:inline-block;border:1.2px solid #cccbc7;border-radius:999px;padding:2px 10px;font-size:12.6px;margin:2px 3px 2px 0;background:#fff}
.lvl{border-left:5px solid;padding:4px 0 4px 11px;margin:7px 0}
.red{border-color:#A31A1A}.amber{border-color:#B37207}.grey{border-color:#6b6b6b}.green{border-color:#126640}
.lvl .h{font-size:11px;font-weight:700;letter-spacing:.6px}
.red .h{color:#A31A1A}.amber .h{color:#8a5a05}.grey .h{color:#555}.green .h{color:#126640}
.why{color:#6b6b6b;font-size:12.6px}
"""

def page(body: str) -> str:
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


# ---------- 1. Networks -------------------------------------------------------------------------------------
def network_svg(w=800, h=300) -> str:
    g = json.loads((HERE / "net14.json").read_text(encoding="utf-8"))
    G = nx.Graph()
    for e in g["elements"]:
        d = e["data"]
        if "source" in d:
            G.add_edge(d["source"], d["target"], weight=d["weight"], kinds=d["kinds"])
        else:
            G.add_node(d["id"], label=d["label"], cases=d["cases"])
    pos = nx.kamada_kawai_layout(G, weight=None)
    xs = [p[0] for p in pos.values()]; ys = [p[1] for p in pos.values()]
    def sx(x): return 95 + (x - min(xs)) / (max(xs) - min(xs)) * (w - 190)
    def sy(y): return 40 + (y - min(ys)) / (max(ys) - min(ys)) * (h - 85)
    out = [f"<svg width='100%' height='{h}' viewBox='0 0 {w} {h}' xmlns='http://www.w3.org/2000/svg' font-family='Segoe UI'>"]
    for a, b, d in sorted(G.edges(data=True), key=lambda t: t[2]["weight"]):
        dash = "" if "co_accused" in d["kinds"] else " stroke-dasharray='6 5'"
        width = 0.8 + d["weight"] * 0.85
        op = 0.28 + min(d["weight"], 7) / 7 * 0.55
        out.append(f"<line x1='{sx(pos[a][0]):.1f}' y1='{sy(pos[a][1]):.1f}' x2='{sx(pos[b][0]):.1f}' y2='{sy(pos[b][1]):.1f}' "
                   f"stroke='#5D0F27' stroke-opacity='{op:.2f}' stroke-width='{width:.1f}'{dash}/>")
    for n, d in G.nodes(data=True):
        x, y = sx(pos[n][0]), sy(pos[n][1]); r = 9 + d["cases"] * 0.9
        key = d["label"] == "Boddu Mahesh"
        if key:
            out.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r+7:.1f}' fill='none' stroke='#B37207' stroke-width='3'/>")
        out.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='{r:.1f}' fill='{'#5D0F27' if key else '#7d3a4e'}' stroke='#fff' stroke-width='2.5'/>")
        out.append(f"<text x='{x:.1f}' y='{y+4.5:.1f}' text-anchor='middle' font-size='12.5' font-weight='700' fill='#fff'>{d['cases']}</text>")
        ty = y + r + 17 if y < h - 60 else y - r - 9
        out.append(f"<text x='{x:.1f}' y='{ty:.1f}' text-anchor='middle' font-size='13.4' font-weight='{700 if key else 600}' fill='#292929' "
                   f"paint-order='stroke' stroke='#fff' stroke-width='4'>{d['label']}</text>")
    out.append("</svg>")
    return "".join(out)


def networks() -> str:
    steps = """
    <div class='card'><div class='n'><b>1.</b>Link the people</div>
      <p class='muted' style='margin-bottom:5px'>The same person under different spellings is merged first. Then a link is added between two people:</p>
      <ul><li>accused in the <span class='k'>same case</span>: +1.0 for each case</li>
          <li>caught with the <span class='k'>same vehicle</span>: +0.7</li>
          <li>using the <span class='k'>same phone number</span>: +1.0</li></ul>
      <p class='muted' style='margin-top:4px'>The more they share, the stronger the link.</p></div>
    <div class='card panel'><div class='n'><b>2.</b>Find the tight groups</div>
      <p><span class='k'>Louvain community detection</span> finds groups who are linked far more to each other than to anyone else.
      A group is kept only if it has <b>4 or more people</b> and <b>1.2 or more links per person</b>.</p></div>
    <div class='card'><div class='n'><b>3.</b>Find the middlemen</div>
      <p><span class='k'>Betweenness centrality</span> marks who sits on the paths between the others: the person who holds
      the group together, not just the one with the most cases.</p></div>
    """
    right = f"""
    <div class='card' style='padding:14px 20px 12px'>
      <div style='display:flex;justify-content:space-between;align-items:baseline'>
        <div class='n' style='margin:0'>Network 14 &nbsp;<span class='tag'>SAMPLE · MADE UP</span></div>
        <div class='muted' style='font-size:13px'>Palasa and Narasannapeta · Aug 2021 to Jun 2026</div></div>
      <div style='display:flex;gap:22px;margin:8px 0 0;font-size:14px'>
        <div><b style='font-size:21px;color:#5D0F27'>10</b> people</div><div><b style='font-size:21px;color:#5D0F27'>40</b> cases, 36 of them ganja</div>
        <div><b style='font-size:21px;color:#5D0F27'>5</b> vehicles</div></div>
      {network_svg()}
      <div class='muted' style='font-size:12px;display:flex;gap:14px;flex-wrap:wrap'>
        <span>Number in circle: that person's cases</span><span>Thicker line: more shared</span>
        <span>Dashed: vehicle only</span><span style='color:#8a5a05;font-weight:600'>Gold ring: key person</span>
        <span>7 of the 10 members drawn</span></div>
    </div>
    <div class='card' style='margin-top:12px;padding:10px 20px;display:flex;gap:18px;align-items:baseline;white-space:nowrap;font-size:13.4px'>
      <span class='muted' style='font-weight:700'>Tested on 24 hidden networks:</span>
      <span><b style='font-size:20px;color:#126640'>24 of 24</b> found</span>
      <span><b style='font-size:20px;color:#126640'>82%</b> average overlap</span>
      <span><b style='font-size:20px;color:#5D0F27'>33</b> groups for an officer to check</span>
    </div>"""
    body = f"""
    <h1>How u-FIR finds a hidden network</h1>
    <div class='sub'>People caught together, with the same vehicle or the same phone are linked. Standard maths then finds the tight groups and the people who hold them together.</div>
    <div style='display:grid;grid-template-columns:455px minmax(0,1fr);gap:24px;margin-top:20px'>
      <div style='display:flex;flex-direction:column;gap:12px'>{steps}</div><div>{right}</div></div>
    <div class='band' style='top:664px'><b>NO AI MODEL</b> Plain maths on this computer: the same answer every time, and every link comes from cases in the records.</div>
    <div class='foot' style='top:726px'>Made-up sample data: the department's test data masks the names of the accused. Methods: weighted co-offending graph, Louvain communities, betweenness centrality (NetworkX).</div>
    """
    return page(body)


# ---------- 2. Read an FIR -----------------------------------------------------------------------------------
def read_fir() -> str:
    col = "display:flex;flex-direction:column;gap:10px"
    body = f"""
    {BIG}
    <h1>Read an FIR: a paper in, a checked case entry out</h1>
    <div class='sub'>Upload a scan, a phone photo or a PDF of an FIR. u-FIR reads it, picks out the facts, lists what is left blank and suggests what to do next, each with its reason.</div>
    <div style='display:grid;grid-template-columns:1fr 30px 1fr 30px 1fr 30px 1.12fr;gap:6px;margin-top:20px;height:440px'>
      <div style='{col}'>
        <div class='card' style='flex:1'><div class='n'><b>1.</b>Read the paper</div>
          <div class='lvl green'><div class='h'>PRINTED ENGLISH</div><p>Read on this computer by an offline text reader. <b>No AI, nothing sent out.</b> A few seconds a page.</p></div>
          <div class='lvl amber'><div class='h'>HANDWRITTEN OR TELUGU</div><p>The officer ticks a box. <b>Claude</b> reads the page line by line in its own script, with an English version. About half a minute and 10 cents a page.</p></div>
          <p class='muted' style='margin-top:8px'>The paper is kept exactly as received.</p></div></div>
      <div class='arrow'>&#10140;</div>
      <div style='{col}'>
        <div class='card' style='flex:1'><div class='n'><b>2.</b>Pick out the facts</div>
          <ul style='list-style:none;padding:0'>
            <li><span class='k'>A1</span> Sample Person One, S/o Sample Father, 42, Gadarada</li>
            <li><span class='k'>A2</span> Sample Person Two, S/o Another Father, 31, Burugupudi</li>
            <li style='margin-top:6px'><span class='k'>Seized</span> 30 L ID liquor, 200 L FJ wash</li>
            <li><span class='k'>Vehicle</span> AP05CD6789 <span class='muted'>(written "AP 05 CD 6789")</span></li>
            <li><span class='k'>Sections</span> 7-B and 8-A, AP Prohibition Act, 1995 <span style='color:#126640;font-weight:700'>&#10003; verified</span></li></ul>
          <p class='muted' style='margin-top:8px'>Each fact is highlighted on the text, where it was read from.</p></div></div>
      <div class='arrow'>&#10140;</div>
      <div style='{col}'>
        <div class='card' style='flex:1'><div class='n'><b>3.</b>Check what is blank</div>
          <p>The paper is in the department's <b>official FIR format</b>, so every item is checked.</p>
          <div class='lvl red'><div class='h'>ESSENTIAL ITEMS BLANK</div>
            <p>Item 1: district, station, year, FIR number and date</p><p>Item 3: date and time of occurrence, and of information received</p></div>
          <div class='lvl grey'><div class='h'>4 MORE ITEMS BLANK</div><p class='muted'>Not essential: listed for the officer.</p></div></div></div>
      <div class='arrow'>&#10140;</div>
      <div style='{col}'>
        <div class='card panel' style='flex:1'><div class='n'><b>4.</b>Next steps, each with why</div>
          <p><b>Get the RC and registered owner of AP05CD6789 from the RTO.</b></p>
          <p class='why'>Why: the vehicle was seized and no owner is recorded. The confiscation proposal cannot be sent without the owner.</p>
          <p style='margin-top:8px'><b>Name the two independent mediators who witnessed the seizure.</b></p>
          <p class='why'>Why: a seizure without independent witnesses is the first thing the defence attacks.</p>
          <p class='muted' style='margin-top:8px'>8 suggestions in all. One click makes them a to-do list with check boxes.</p></div></div>
    </div>
    <div class='band' style='top:664px'><b>START A CASE FROM THIS PAPER</b> The Register a case form is filled and the scan attached. The officer checks every field: nothing enters the records until the officer saves.</div>
    <div class='foot' style='top:726px'>Example: the made-up sample FIR in the app, read on this computer in 2.5 seconds with 99% reading confidence. Names are sample names.</div>
    """
    return page(body)


# ---------- 3. Case papers -----------------------------------------------------------------------------------
def case_papers() -> str:
    kinds = ["FIR", "Seizure mahazar", "Arrest memo", "Statement", "Chemical examiner's report", "Property sheet",
             "Remand report", "Vehicle RC", "Case diary", "Charge sheet"]
    chips = "".join(f"<span class='chip'>{k}</span>" for k in kinds)
    fmts = "".join(f"<span class='chip' style='background:#EBE8DB'>{k}</span>" for k in ["Scan", "Photo", "PDF", "Word", "Excel"])
    tl = [("06:15", "Offence found", 1), ("06:30", "Seizure mahazar drawn", 2), ("07:50", "A1 arrested", 3),
          ("07:55", "Grounds of arrest told", 3), ("08:10", "Relative informed", 3), ("09:00", "Medical examination", 3)]
    tl_html = "".join(f"<div style='display:flex;gap:10px;font-size:14.4px;line-height:1.55'><b style='width:46px;color:#5D0F27'>{t}</b><span style='flex:1'>{e}</span><span class='muted'>paper {p}</span></div>" for t, e, p in tl)
    body = f"""
    {BIG}
    <h1>Case papers: every paper of a case, read together</h1>
    <div class='sub'>Drop in a whole case folder. Each paper is read and recognised; then all of them are read together into one brief: the facts, who is who, a timeline, where the papers disagree and what is missing.</div>
    <div style='display:grid;grid-template-columns:330px 30px 1fr 30px 1.18fr;gap:6px;margin-top:20px;height:440px'>
      <div class='card' style='display:flex;flex-direction:column'><div class='n'><b>1.</b>Put in the folder</div>
        <p>Up to <b>25 papers</b>, in any of:</p><div style='margin:4px 0 10px'>{fmts}</div>
        <p>Each paper is recognised from its heading:</p><div style='margin-top:4px'>{chips}</div>
        <p class='muted' style='margin-top:auto'>Typed and printed papers are read on this computer. Handwritten or Telugu papers can be read by Claude when the officer ticks a box.</p></div>
      <div class='arrow'>&#10140;</div>
      <div class='card' style='display:flex;flex-direction:column'><div class='n'><b>2.</b>One brief</div>
        <ul><li><b>Facts of the case</b>, each with the papers it came from</li><li><b>Who is who</b>: accused, complainant, mediators, and whether each is arrested</li>
          <li><b>Property seized</b>, paper by paper</li><li><b>Chemical examiner's findings</b></li><li><b>Timeline</b>, from the dates and times in the papers</li>
          <li><b>Papers a charge sheet needs</b>, and which are missing</li><li><b>Next steps</b>, each with its reason</li></ul>
        <div style='margin-top:auto;border-top:1px solid #ddd;padding-top:8px'>{tl_html}</div></div>
      <div class='arrow'>&#10140;</div>
      <div class='card panel' style='display:flex;flex-direction:column'><div class='n'><b>3.</b>What it caught &nbsp;<span class='tag'>SAMPLE FOLDER · 7 PAPERS</span></div>
        <div class='lvl red'><div class='h'>THE PAPERS DISAGREE</div><p><b>ID liquor: paper 5 says 25 L, but papers 1, 2, 4 and 7 say 30 L.</b></p></div>
        <div class='lvl amber'><div class='h'>NOT IN THE FOLDER</div>
          <p>Remand report <span class='why'>(an arrested accused goes before the magistrate within 24 hours)</span></p>
          <p>Statement of mediator LW3 M. Satyam <span class='why'>(named in the mahazar)</span></p>
          <p>Vehicle owner details (RC) <span class='why'>(the confiscation proposal needs the owner)</span></p></div>
        <div class='lvl grey'><div class='h'>STILL PENDING</div><p>A2 escaped and is still to be arrested.</p></div>
        <p class='muted' style='margin-top:auto'>Read in seconds on this computer. "Keep as a case" saves every paper with the case.</p></div>
    </div>
    <div class='band' style='top:664px'><b>BEFORE THE CHARGE SHEET</b> Where the papers disagree and what is missing is found while it can still be fixed, and every point names the paper it came from.</div>
    <div class='foot' style='top:726px'>Example: the made-up sample case folder in the app (the 7 typed and scanned papers; the handwritten Telugu statement was left out to avoid an AI call). Names are sample names.</div>
    """
    return page(body)


for name, fn in [("05_networks", networks), ("06_read_an_fir", read_fir), ("07_case_papers", case_papers)]:
    (HERE / f"{name}.html").write_text(fn(), encoding="utf-8")
    print("wrote", name)
