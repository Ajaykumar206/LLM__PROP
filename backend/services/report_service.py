import io
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional, Tuple
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from backend.utils.config import settings


class ReportService:
    """Generates downloadable scientific material reports in Markdown, JSON, and PDF."""

    def build_markdown(self, material: Dict[str, Any], ai_narrative: Optional[str] = None) -> str:
        formula = material.get("formula", "Unknown")
        mid = material.get("material_id", "Unknown")
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"# CrystalGPT Scientific Material Report: {formula} ({mid})",
            f"*Generated: {now}*",
            "",
            "## 1. Identity & Crystallography",
            f"- **Formula:** {formula} (Reduced: {material.get('reduced_formula', formula)})",
            f"- **Chemical System:** {material.get('chemical_system', 'N/A')}",
            f"- **Crystal System:** {material.get('crystal_system', 'Unknown')}",
            f"- **Space Group:** {material.get('space_group', 'Unknown')} (#{material.get('space_group_number', 0)})",
            f"- **Primary Data Source:** {material.get('source', 'Unknown')}",
            "",
            "## 2. Provenance-Tagged Properties",
            "| Property | Value | Unit | Method | Source | Uncertainty / Conditions |",
            "|---|---|---|---|---|---|",
        ]
        for k, p in (material.get("properties") or {}).items():
            lines.append(
                f"| {p.get('name', k)} | {p.get('formatted_value', 'N/A')} | {p.get('unit', '')} | "
                f"{p.get('method', '')} | {p.get('source', '')} | {p.get('uncertainty') or p.get('conditions') or '—'} |"
            )

        lat = material.get("lattice")
        if lat:
            lines.extend([
                "",
                "## 3. Unit Cell Lattice Parameters",
                f"- $a = {lat.get('a')}\\ \\text{{Å}},\\ b = {lat.get('b')}\\ \\text{{Å}},\\ c = {lat.get('c')}\\ \\text{{Å}}$",
                f"- $\\alpha = {lat.get('alpha')}^\\circ,\\ \\beta = {lat.get('beta')}^\\circ,\\ \\gamma = {lat.get('gamma')}^\\circ$",
                f"- Volume: {lat.get('volume')} Å³",
            ])

        if ai_narrative:
            lines.extend(["", "## 4. CrystalGPT AI Scientific Analysis", ai_narrative])

        return "\n".join(lines)

    def build_pdf(self, material: Dict[str, Any], ai_narrative: Optional[str] = None) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=letter, title=f"CrystalGPT Report - {material.get('formula', '')}")
        styles = getSampleStyleSheet()
        story = []

        formula = material.get("formula", "Unknown")
        mid = material.get("material_id", "Unknown")
        story.append(Paragraph(f"CrystalGPT Scientific Material Report: {formula} ({mid})", styles["Title"]))
        story.append(Paragraph(f"Source: {material.get('source', 'Unknown')} | Crystal System: {material.get('crystal_system', 'Unknown')} | Space Group: {material.get('space_group', 'Unknown')}", styles["Normal"]))
        story.append(Spacer(1, 14))

        # Properties Table
        rows = [["Property", "Value", "Method", "Source"]]
        for k, p in (material.get("properties") or {}).items():
            rows.append([
                str(p.get("name", k))[:32],
                str(p.get("formatted_value", "N/A"))[:22],
                str(p.get("method", ""))[:16],
                str(p.get("source", ""))[:28],
            ])
        tbl = Table(rows, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 16))

        if ai_narrative:
            story.append(Paragraph("Scientific Analysis", styles["Heading2"]))
            for para in ai_narrative.split("\n\n"):
                clean = para.replace("#", "").replace("*", "").strip()
                if clean:
                    story.append(Paragraph(clean[:1800].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), styles["Normal"]))
                    story.append(Spacer(1, 6))

        doc.build(story)
        return buf.getvalue()

    def export_report(self, material: Dict[str, Any], fmt: str = "md", ai_narrative: Optional[str] = None) -> Tuple[bytes, str, str]:
        fmt_l = fmt.lower().strip()
        safe_f = "".join(c for c in material.get("formula", "material") if c.isalnum()) or "material"
        if fmt_l == "pdf":
            return self.build_pdf(material, ai_narrative), "application/pdf", f"CrystalGPT_{safe_f}.pdf"
        if fmt_l == "json":
            payload = {"material": material, "ai_narrative": ai_narrative}
            return json.dumps(payload, indent=2).encode("utf-8"), "application/json", f"CrystalGPT_{safe_f}.json"
        md = self.build_markdown(material, ai_narrative)
        return md.encode("utf-8"), "text/markdown; charset=utf-8", f"CrystalGPT_{safe_f}.md"


report_service = ReportService()
