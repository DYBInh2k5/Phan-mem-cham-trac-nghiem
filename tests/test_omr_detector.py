import cv2
import fitz
import numpy as np

from app.omr import detect_omr_sheet, load_template_config
from app.services.template_service import generate_omr_pdf


def _render_filled_sheet(
    template_code: str,
    sbd: str,
    paper_code: str,
    answers: dict,
    rotate_deg: float = 0.0,
) -> np.ndarray:
    """Generate a PDF OMR sheet, render to image, and fill bubbles programmatically."""
    pdf_bytes = generate_omr_pdf(template_code, "Test OMR Sheet")
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pix = doc[0].get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
        pix.height, pix.width, pix.n
    )
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    doc.close()

    cfg = load_template_config(template_code)
    h, w = bgr.shape[:2]

    # Map normalized [0..1] inside anchor span to pixel coordinates on the rendered A4 page
    # A4 is 210x297mm; anchor margin is 15mm, span is 180x267mm
    margin_mm = float(cfg["anchor_margin_mm"])
    span_w_mm, span_h_mm = [float(v) for v in cfg["anchor_span_mm"]]

    def to_px(nx: float, ny: float):
        x_mm = margin_mm + nx * span_w_mm
        y_mm = margin_mm + ny * span_h_mm
        return int(round((x_mm / 210.0) * w)), int(round((y_mm / 297.0) * h))

    def fill_bubble(nx: float, ny: float, r_ratio: float):
        cx, cy = to_px(nx, ny)
        r_px = max(4, int(round((r_ratio * span_w_mm / 210.0) * w * 0.85)))
        cv2.circle(bgr, (cx, cy), r_px, (15, 15, 15), -1)

    # Fill SBD
    sc = cfg["student_code"]
    for col, ch in enumerate(sbd):
        fill_bubble(
            sc["x_start"] + col * sc["dx"],
            sc["y_start"] + int(ch) * sc["dy"],
            sc["radius_ratio"],
        )

    # Fill Paper Code
    pc = cfg["paper_code"]
    for col, ch in enumerate(paper_code):
        fill_bubble(
            pc["x_start"] + col * pc["dx"],
            pc["y_start"] + int(ch) * pc["dy"],
            pc["radius_ratio"],
        )

    # Fill Answers
    qc = cfg["questions"]
    options = qc["options"]
    for block in qc["blocks"]:
        for idx, q_no in enumerate(range(block["start_q"], block["end_q"] + 1)):
            ny = block["y_start"] + idx * block["dy"]
            choice = answers.get(q_no)
            if not choice:
                continue
            for opt_char in choice:
                if opt_char in options:
                    opt_idx = options.index(opt_char)
                    nx = block["x_start"] + opt_idx * block["dx"]
                    fill_bubble(nx, ny, qc["radius_ratio"])

    if rotate_deg != 0.0:
        center = (w / 2.0, h / 2.0)
        rot_mat = cv2.getRotationMatrix2D(center, rotate_deg, 0.96)
        bgr = cv2.warpAffine(
            bgr, rot_mat, (w, h), borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255)
        )

    return bgr


def test_omr_detect_50q_with_tilt_and_edge_cases():
    answers = {q: ["A", "B", "C", "D"][(q - 1) % 4] for q in range(1, 51)}
    answers[5] = "AB"   # Double mark (MULTI)
    answers[12] = ""    # Blank (BLANK)

    img = _render_filled_sheet(
        "sheet_50q", sbd="042819", paper_code="102", answers=answers, rotate_deg=2.5
    )

    result = detect_omr_sheet(img, "sheet_50q")

    assert result.student_code == "042819"
    assert result.paper_code == "102"
    assert len(result.answers) == 50

    ans_map = {a.question_no: a for a in result.answers}
    assert ans_map[1].selected_option == "A"
    assert ans_map[1].confidence_status == "CLEAR"

    assert ans_map[5].selected_option == "MULTI"
    assert ans_map[5].confidence_status == "MULTI"

    assert ans_map[12].selected_option == "BLANK"
    assert ans_map[12].confidence_status == "BLANK"

    assert ans_map[50].selected_option == "B"
    assert ans_map[50].confidence_status == "CLEAR"


def test_omr_detect_100q_sheet():
    answers = {q: ["A", "B", "C", "D"][(q - 1) % 4] for q in range(1, 101)}
    img = _render_filled_sheet(
        "sheet_100q", sbd="123456", paper_code="204", answers=answers
    )
    result = detect_omr_sheet(img, "sheet_100q")

    assert result.student_code == "123456"
    assert result.paper_code == "204"
    assert len(result.answers) == 100
    assert all(a.confidence_status == "CLEAR" for a in result.answers)
