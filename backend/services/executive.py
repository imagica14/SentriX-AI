"""In-memory case brief. No external references, template code or raw payloads."""
from datetime import datetime, timezone
from io import BytesIO
from textwrap import wrap
from pypdf import PdfWriter
from pypdf.generic import NameObject as Name, DictionaryObject, DecodedStreamObject


def document(blocks, incident, generated, synthetic):
    """A4, standard PDF fonts and literal hex strings only. No image pipeline."""
    writer=PdfWriter()
    writer.add_metadata({"/Title":f"SentriX incident {incident}", "/Author":"SentriX"})
    fonts=DictionaryObject()
    for key,font in (("/H","Helvetica-Bold"),("/B","Courier")):
        fonts[Name(key)]=DictionaryObject({Name("/Type"):Name("/Font"),Name("/Subtype"):Name("/Type1"),
            Name("/BaseFont"):Name("/"+font),Name("/Encoding"):Name("/WinAnsiEncoding")})

    def line(value,x,y,size,font="B",color=".09 .22 .29"):
        encoded=value.encode("cp1252","replace").hex()
        commands.append(f"BT {color} rg /{font} {size} Tf {x} {y} Td <{encoded}> Tj ET")

    def flush():
        page=writer.add_blank_page(width=595,height=842)
        page[Name("/Resources")]=DictionaryObject({Name("/Font"):fonts})
        stream=DecodedStreamObject()
        stream.set_data("\n".join(commands).encode("ascii"))
        page.replace_contents(stream)

    styles={"hero":(20,26,25,"H",".08 .2 .27"),"tag":(10,16,48,"H","0 .42 .35"),
            "body":(10,15,83,"B",".09 .22 .29"),"note":(9,13,93,"B",".26 .35 .41")}
    commands=[]
    y=0
    for value,style in blocks:
        size,step,width,font,color=styles[style]
        if style=="tag":
            y-=10
        for part in wrap(value,width=width,break_on_hyphens=False):
            if y < (92 if style=="tag" else 62):
                if commands:
                    flush()
                commands=[".067 .17 .23 rg 0 784 595 58 re f"]
                line("SentriX  /  Case brief",44,806,14,"H",".54 .94 .85")
                line("SYNTHETIC REPLAY" if synthetic else "PRIVATE  /  ANALYST USE",413,807,10,"B","1 1 1")
                line(f"Incident #{incident}   /   {generated} UTC",44,32,9)
                line(f"Page {len(writer.pages)+1}",490,32,9)
                y=745
            line(part,44,y,size,font,color)
            y-=step
        y-=5
    flush()
    stream=BytesIO()
    writer.write(stream)
    return stream.getvalue()


def render(case, synthetic=False):
    blocks=[]
    def add(text,style="body"):
        blocks.append((" ".join(str(text).split()),style))

    generated=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    risk=case["triage"]
    add(f"#{case['incident_id']}   {case['prediction']['predicted_attack']}","hero")
    add(case["executive_summary"])
    add("RECOMMENDED REVIEW","tag")
    add(case["recommendation"])
    add("DECISION BASIS","tag")
    conf=risk["initial_confidence"]
    score="unavailable" if conf is None else f"{conf:.1%}"
    add(f"Model confidence {score}   /   Priority {risk['score']}/100   /   {risk['policy']}")
    add("   |   ".join(f"{k.replace('_',' ')} +{v}" for k,v in risk["points"].items() if v),"note")
    if case["model_evidence"]:
        item=case["model_evidence"]
        add(f"Alternative family {item['alternative']} ({item['alternative_score']:.1%}). "
            f"Method {item['method']}. Inputs: "+", ".join(f["feature"] for f in item["features"]),"note")
        if item.get("verified"):
            if item.get("limitation"):
                add(item["limitation"],"note")
            if item.get("reference"):
                add(f"Grouped probability effects relative to {item['reference']}. Mean coalition error {item['coalition_mae']:.2%}.","note")
            add(f"{item['scope'].title()} only ({item['units']}). Base {item['base']:.4g}, total {item['total']:.4g}. "
                +", ".join(f"{f['feature']} {f['contribution']:+.4g}" for f in item["features"])
                +f". Remaining effects {item['remainder']:+.4g}. These are model associations.","note")
    add("ATT&CK HYPOTHESES","tag")
    add(" / ".join(t["id"]+" "+t["name"]+" v"+t["version"] for t in case["attack_candidates"]) or "No supported mapping.")
    add(case["story"]["limitation"],"note")
    add("LINKED CONTEXT","tag")
    add(f"{len(case['timeline'])} ordered observations, {len(case['unresolved_time'])} unresolved timestamps. Latest eight below.","note")
    for event in case["timeline"][-8:]:
        stamp=datetime.fromtimestamp(event["observed"],timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        add(f"{stamp} UTC   /   {event['source']}   /   {event['kind'] or 'unspecified'}   /   {event['ref'][:16]}","note")
    for indicator in case["indicators"][:5]:
        add(f"{indicator.get('kind','Indicator')}   /   {indicator['verdict']}   /   {indicator.get('source',indicator['state'])}","note")
    if case.get("assessment_changes"):
        add("LATEST ASSESSMENT CHANGE","tag")
        add(case["assessment_changes"][-1]["summary"].replace("→","to")+" Model confidence remains fixed.","note")
    add("ANALYST HISTORY","tag")
    if not case["history"]:
        add("No activity recorded.")
    for entry in case["history"][-8:]:
        details=entry.get("notes") or entry.get("assessment",{}).get("summary") or (entry.get("evidence_ref") or "")[:16]
        add(f"{entry['created_at']} UTC   /   {entry.get('actor') or 'unknown'}   /   {entry['action']} "
            f"{entry.get('next_status') or ''}   {details[:400]}","note")
    add("Summary only. Full references, Unicode notes and unabridged history are in the JSON export.","note")
    return document(blocks,case["incident_id"],generated,synthetic)
