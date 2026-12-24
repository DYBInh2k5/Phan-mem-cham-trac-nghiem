import io

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

from app.omr.detector import load_template_config


def _norm_to_pdf_pt(
    nx: float,
    ny: float,
    margin_mm: float,
    span_w_mm: float,
    span_h_mm: float,
    page_h_pt: float,
):
    """Convert normalized [0..1] OMR coordinates into ReportLab PDF points."""
    x_pt = (margin_mm + nx * span_w_mm) * mm
    y_from_top_pt = (margin_mm + ny * span_h_mm) * mm
    return x_pt, page_h_pt - y_from_top_pt


def generate_omr_pdf(template_code: str, exam_title: str = "") -> bytes:
    """Generate an A4 printable OMR answer sheet matching the template JSON."""
    cfg = load_template_config(template_code)
    page_w_pt, page_h_pt = A4  # 210mm x 297mm

    margin_mm = float(cfg.get("anchor_margin_mm", 15.0))
    span_w_mm, span_h_mm = [float(v) for v in cfg.get("anchor_span_mm", [180.0, 267.0])]
    anchor_size_mm = float(cfg.get("anchor_size_mm", 8.0))
    half_anchor_pt = (anchor_size_mm / 2.0) * mm

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f"OMR Sheet - {template_code}")

    # 1. Draw 4 solid black corner fiducial markers centered at (0,0), (1,0), (0,1), (1,1)
    c.setFillColorRGB(0, 0, 0)
    for nx, ny in [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)]:
        cx, cy = _norm_to_pdf_pt(nx, ny, margin_mm, span_w_mm, span_h_mm, page_h_pt)
        c.rect(
            cx - half_anchor_pt,
            cy - half_anchor_pt,
            anchor_size_mm * mm,
            anchor_size_mm * mm,
            stroke=0,
            fill=1,
        )

    # 2. Header info on top-left
    hx, hy = _norm_to_pdf_pt(0.04, 0.04, margin_mm, span_w_mm, span_h_mm, page_h_pt)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(hx, hy, exam_title or "PHIEU TRA LOI TRAC NGHIEM")
    c.setFont("Helvetica", 9.5)
    c.drawString(hx, hy - 18, "Ho va ten: ...................................................................")
    c.drawString(hx, hy - 34, "Lop / Phong thi: ...........................................................")
    c.setFont("Helvetica-Oblique", 8)
    c.drawString(hx, hy - 52, "Luu y: To kin o tron bang but chi 2B hoac but muc den. Khong gap, nhau phieu.")

    # 3. Draw SBD (Student Code) & Paper Code digit grids
    def draw_digit_grid(label: str, grid_cfg: dict):
        gx_start = grid_cfg["x_start"]
        gy_start = grid_cfg["y_start"]
        dx = grid_cfg["dx"]
        dy = grid_cfg["dy"]
        digits = grid_cfg["digits"]
        r_pt = (grid_cfg["radius_ratio"] * span_w_mm) * mm

        lx, ly = _norm_to_pdf_pt(
            gx_start, gy_start - 0.028, margin_mm, span_w_mm, span_h_mm, page_h_pt
        )
        c.setFont("Helvetica-Bold", 9)
        c.drawString(lx - r_pt, ly, label)

        c.setLineWidth(0.7)
        c.setFont("Helvetica", 7)
        for col in range(digits):
            nx = gx_start + col * dx
            for row in range(10):
                ny = gy_start + row * dy
                cx, cy = _norm_to_pdf_pt(nx, ny, margin_mm, span_w_mm, span_h_mm, page_h_pt)
                c.setStrokeColorRGB(0.25, 0.25, 0.25)
                c.circle(cx, cy, r_pt, stroke=1, fill=0)
                c.setFillColorRGB(0.35, 0.35, 0.35)
                c.drawCentredString(cx, cy - 2.3, str(row))

    draw_digit_grid("SO BAO DANH", cfg["student_code"])
    draw_digit_grid("MA DE", cfg["paper_code"])

    # 4. Draw Question Bubbles
    q_cfg = cfg["questions"]
    options = q_cfg["options"]
    q_r_pt = (q_cfg["radius_ratio"] * span_w_mm) * mm

    for block in q_cfg["blocks"]:
        # Column headers A B C D
        for opt_idx, opt in enumerate(options):
            nx = block["x_start"] + opt_idx * block["dx"]
            hx_opt, hy_opt = _norm_to_pdf_pt(
                nx, block["y_start"] - 0.02, margin_mm, span_w_mm, span_h_mm, page_h_pt
            )
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 8.5)
            c.drawCentredString(hx_opt, hy_opt, opt)

        for idx, q_no in enumerate(range(block["start_q"], block["end_q"] + 1)):
            ny = block["y_start"] + idx * block["dy"]
            qx, qy = _norm_to_pdf_pt(
                block["x_start"] - 0.04, ny, margin_mm, span_w_mm, span_h_mm, page_h_pt
            )
            c.setFillColorRGB(0, 0, 0)
            c.setFont("Helvetica-Bold", 8.5)
            c.drawRightString(qx, qy - 2.5, f"{q_no}.")

            for opt_idx, opt in enumerate(options):
                nx = block["x_start"] + opt_idx * block["dx"]
                cx, cy = _norm_to_pdf_pt(nx, ny, margin_mm, span_w_mm, span_h_mm, page_h_pt)
                c.setStrokeColorRGB(0.25, 0.25, 0.25)
                c.circle(cx, cy, q_r_pt, stroke=1, fill=0)
                c.setFillColorRGB(0.4, 0.4, 0.4)
                c.setFont("Helvetica", 6.5)
                c.drawCentredString(cx, cy - 2.1, opt)

    c.showPage()
    c.save()
    return buf.getvalue()
