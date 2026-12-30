"""Draws the architecture diagrams as SVG into docs/images/ (PNG copies are made with rsvg-convert when it is installed).

    python scripts/make_diagrams.py
"""
from __future__ import annotations

import shutil
import subprocess
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "images"
INK, SOFT, LINE, RED, BLUE = "#191919", "#5f6368", "#c9cdd2", "#c7000b", "#257de0"


class Canvas:
    def __init__(self, w: int, h: int):
        self.w, self.h, self.items = w, h, []

    def box(self, x, y, w, h, fill="#ffffff", stroke=LINE, r=10, dash="", sw=1.5):
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{f" stroke-dasharray={chr(34)}{dash}{chr(34)}" if dash else ""}/>')

    def text(self, x, y, value, size=15, color=INK, weight=400, anchor="start"):
        self.items.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')

    def card(self, x, y, w, h, title, lines=(), service="", fill="#ffffff", stroke=LINE):
        self.box(x, y, w, h, fill, stroke)
        ty = y + 27
        if service:
            self.text(x + 16, ty, service, 12.5, RED, 700)
            ty += 22
        self.text(x + 16, ty, title, 16, INK, 700)
        for n, line in enumerate(lines):
            self.text(x + 16, ty + 22 + 19 * n, line, 13, SOFT)

    def arrow(self, *points, color="#7a7f87", label="", at=None, both=False, dash=""):
        d = "M" + " L".join(f"{x},{y}" for x, y in points)
        start = ' marker-start="url(#b)"' if both else ""
        self.items.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2" marker-end="url(#a)"{start}{f" stroke-dasharray={chr(34)}{dash}{chr(34)}" if dash else ""}/>')
        if label:
            for n, line in enumerate(label.split("|")):
                self.text(at[0], at[1] + 17 * n, line, 12.5, SOFT, 400, "middle")

    def save(self, name: str, label: str) -> None:
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" role="img" aria-label="{escape(label)}" '
               'font-family="Inter, Segoe UI, Arial, sans-serif"><defs>'
               '<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#7a7f87"/></marker>'
               '<marker id="b" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="#7a7f87"/></marker>'
               f'</defs><rect width="{self.w}" height="{self.h}" fill="#ffffff"/>' + "".join(self.items) + "</svg>")
        path = OUT / f"{name}.svg"
        path.write_text(svg, encoding="utf-8")
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-z", "2", str(path), "-o", str(path.with_suffix(".png"))], check=True)


def huawei() -> None:
    c = Canvas(1400, 800)
    c.text(40, 48, "MicroFlow AI on Huawei Cloud", 26, INK, 700)
    c.text(40, 76, "Target deployment. Today the product runs locally. The adapters, Terraform files and skills for it are in this repository.", 14.5, SOFT)
    # sources
    c.text(40, 128, "Egyptian data sources", 15, SOFT, 700)
    for n, (t, s) in enumerate([("ETA e-invoices", "JSON from the tax portal"), ("Bank statements", "PDF, CSV, SMS, InstaPay"), ("Paymob", "Signed payment callbacks"), ("Excel and WhatsApp", "Arabic ledgers and chats")]):
        c.card(40, 144 + 92 * n, 220, 78, t, [s])
    c.text(40, 552, "People", 15, SOFT, 700)
    c.card(40, 568, 220, 78, "Business owner", ["Approves every action"])
    c.card(40, 660, 220, 78, "Advisor, bank auditor", ["Review and verify only"])
    # region
    c.box(330, 108, 740, 652, "#fafafa", RED, 16, "", 2)
    c.text(352, 140, "Huawei Cloud region AF-Cairo", 16, RED, 700)
    c.text(1048, 140, "Database and files stay in Egypt", 13.5, SOFT, 400, "end")
    c.box(352, 160, 696, 426, "#ffffff", LINE, 12, "6 5")
    c.text(370, 186, "VPC: private network, only port 443 is public", 13.5, SOFT, 600)
    c.box(372, 204, 656, 212, "#fff5f5", "#efb8bb", 12)
    c.text(390, 232, "Elastic Cloud Server (ECS)", 12.5, RED, 700)
    c.card(390, 246, 186, 152, "Web and API", ["Dashboard, FastAPI", "Login, roles, tenants", "Approval inbox", "Tamper-evident audit log"])
    c.card(607, 246, 186, 152, "AI agent", ["Plans and picks tools", "Checks every number", "Hides customer names", "Can only draft"], stroke=BLUE)
    c.card(824, 246, 186, 152, "Tested tools", ["Late-payment model", "13-week forecast", "Cash Rescue Plan", "Readiness score"])
    c.arrow((578, 322), (605, 322), both=True)
    c.arrow((795, 322), (822, 322), both=True)
    c.card(372, 452, 318, 112, "Encrypted business data", ["PostgreSQL, one key per field", "Daily backup, no public address"], "RDS for PostgreSQL")
    c.card(710, 452, 318, 112, "Encrypted cache", ["Redis holds only sealed values", "Expires after 5 minutes"], "Distributed Cache Service (DCS)")
    c.arrow((531, 418), (531, 450), both=True)
    c.arrow((869, 418), (869, 450), both=True)
    c.card(352, 616, 220, 120, "Master key", ["Unlocks all field keys", "Read once at start-up"], "DEW (KMS)")
    c.card(590, 616, 220, 120, "Original files", ["Encrypted before upload", "Private, versioned bucket"], "Object Storage (OBS)")
    c.card(828, 616, 220, 120, "Logs and alarms", ["No customer data in logs", "Next phase"], "LTS and Cloud Eye")
    c.arrow((262, 330), (328, 330))
    c.arrow((262, 607), (328, 607), both=True, label="HTTPS", at=(295, 595))
    # maas
    c.card(1140, 144, 220, 160, "Language model", ["glm-5.3, tool calling", "Region: CN-Hong Kong", "Receives labels such as", "\"Customer 3\", never names"], "ModelArts Studio (MaaS)", "#fff5f5", "#efb8bb")
    c.arrow((700, 246), (700, 218), (1138, 218), both=True)
    c.card(1140, 330, 220, 106, "Offline planner", ["Same tools, no model", "Used if MaaS is down"], "", "#ffffff", LINE)
    c.arrow((1250, 306), (1250, 328), dash="5 4")
    c.card(1140, 486, 220, 250, "Build and operate", ["Four skills in this repo:", "provision-stack", "deploy-app", "troubleshoot", "guardrails", "", "MCP server: the agent's", "read-only tools"], "CodeArts Agent", "#fff5f5", "#efb8bb")
    c.arrow((1138, 676), (1050, 676))
    c.save("architecture_huawei", "Target architecture on Huawei Cloud: ECS, RDS, DCS, DEW and OBS in AF-Cairo, MaaS for the language model, CodeArts Agent for operations")


def agent() -> None:
    c = Canvas(1400, 560)
    c.text(40, 48, "How the agent works", 26, INK, 700)
    c.text(40, 76, "The language model plans. Tested code calculates and writes every sentence. People decide.", 14.5, SOFT)
    c.card(40, 130, 210, 120, "Goal or question", ["\"Do not run out of cash\"", "أعمل إيه؟", "Arabic or English"])
    c.card(320, 130, 230, 120, "Hide private details", ["Nile View Hotel becomes", "Customer 1. Unknown", "words are hidden"], stroke=BLUE)
    c.card(620, 130, 230, 120, "Planner", ["MaaS, then Gemini,", "then offline rules"], fill="#fff5f5", stroke="#efb8bb")
    c.card(920, 130, 200, 120, "Check arguments", ["Known tool, valid range,", "existing invoice"], stroke=BLUE)
    c.card(1180, 130, 180, 120, "Run the tool", ["Eight read or calculate,", "four write drafts"])
    c.arrow((252, 190), (318, 190))
    c.arrow((552, 190), (618, 190))
    c.arrow((852, 190), (918, 190))
    c.arrow((1122, 190), (1178, 190))
    c.arrow((1270, 252), (1270, 290), (780, 290), (780, 252), label="Result goes back, up to 10 rounds", at=(1025, 282))
    c.card(620, 340, 230, 130, "Pick the facts", ["The model chooses facts by", "id. Code writes each one,", "in Arabic or English."], stroke=BLUE)
    c.arrow((690, 252), (690, 338))
    c.card(320, 340, 230, 130, "Answer and inbox", ["Messages in Egyptian Arabic", "Financing application", "Written to the audit log"])
    c.arrow((618, 405), (552, 405))
    c.card(40, 340, 210, 130, "People decide", ["Advisor reviews if the", "score is below 60", "Owner approves or rejects"], fill="#f4f8fe", stroke=BLUE)
    c.arrow((318, 405), (252, 405))
    c.card(920, 340, 440, 130, "What the agent cannot do", ["There is no tool to approve, send, pay or delete.", "A question can never create a draft.", "The model's own words are never shown to the owner."])
    c.text(40, 520, "Blue outline: safety controls written and tested by the team.", 13, SOFT)
    c.save("agent_loop", "The agent loop: hide names, plan, check arguments, run the tool, check the numbers, then people decide")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    huawei()
    agent()
    print("Diagrams written to docs/images")
