import json
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from app.omr.preprocessor import preprocess_sheet

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates_cfg"


@dataclass
class BubbleDetection:
    question_no: int
    selected_option: str
    confidence_status: str  # CLEAR | FAINT | MULTI | BLANK
    fill_ratio: float
    all_ratios: dict[str, float] = field(default_factory=dict)


@dataclass
class OMRDetectionResult:
    student_code: str
    paper_code: str
    answers: list[BubbleDetection]
    flags: list[str]
    warped_bgr: np.ndarray
    template_cfg: dict


def load_template_config(template_code: str) -> dict:
    cfg_path = TEMPLATES_DIR / f"{template_code}.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Không tìm thấy cấu hình mẫu phiếu: {template_code}")
    with cfg_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def list_available_templates() -> list[dict]:
    templates = []
    for path in sorted(TEMPLATES_DIR.glob("*.json")):
        with path.open("r", encoding="utf-8") as f:
            cfg = json.load(f)
            templates.append(
                {
                    "template_code": cfg["template_code"],
                    "name": cfg.get("name", cfg["template_code"]),
                    "total_questions": cfg["questions"]["total"],
                }
            )
    return templates


def _measure_circle_fill(
    binary_img: np.ndarray, cx: int, cy: int, radius: int
) -> float:
    """Measure the ratio of filled (white) pixels inside the inner circle."""
    h, w = binary_img.shape
    inner_r = max(2, int(round(radius * 0.80)))

    x1 = max(0, cx - inner_r)
    y1 = max(0, cy - inner_r)
    x2 = min(w, cx + inner_r + 1)
    y2 = min(h, cy + inner_r + 1)

    if x2 <= x1 or y2 <= y1:
        return 0.0

    roi = binary_img[y1:y2, x1:x2]
    mask = np.zeros_like(roi, dtype=np.uint8)
    cv2.circle(mask, (cx - x1, cy - y1), inner_r, 255, -1)

    mask_area = cv2.countNonZero(mask)
    if mask_area == 0:
        return 0.0

    filled = cv2.countNonZero(cv2.bitwise_and(roi, roi, mask=mask))
    return filled / float(mask_area)


def _read_digit_grid(
    binary_img: np.ndarray,
    grid_cfg: dict,
    warped_size: tuple[int, int],
    code_threshold: float,
) -> tuple[str, bool]:
    """Read a multi-digit column grid (0-9 per column) such as SBD or Paper Code."""
    w, h = warped_size
    digits = grid_cfg["digits"]
    radius = int(round(grid_cfg["radius_ratio"] * w))

    result_chars = []
    has_issue = False

    for col in range(digits):
        nx = grid_cfg["x_start"] + col * grid_cfg["dx"]
        cx = int(round(nx * w))

        ratios = []
        for row in range(10):
            ny = grid_cfg["y_start"] + row * grid_cfg["dy"]
            cy = int(round(ny * h))
            ratios.append(_measure_circle_fill(binary_img, cx, cy, radius))

        best_digit = int(np.argmax(ratios))
        best_ratio = ratios[best_digit]
        high_count = sum(1 for r in ratios if r >= code_threshold)

        if high_count == 1 and best_ratio >= code_threshold:
            result_chars.append(str(best_digit))
        else:
            result_chars.append("?")
            has_issue = True

    return "".join(result_chars), has_issue


def detect_omr_sheet(
    image_bgr: np.ndarray,
    template_code: str,
    fill_high: float = 0.48,
    fill_low: float = 0.25,
    code_threshold: float = 0.45,
) -> OMRDetectionResult:
    """Run the full OMR detection pipeline on a single sheet image."""
    cfg = load_template_config(template_code)
    warped_size = (int(cfg["warped_size"][0]), int(cfg["warped_size"][1]))
    w, h = warped_size

    prep = preprocess_sheet(image_bgr, warped_size)
    binary = prep.warped_binary
    flags: list[str] = []

    student_code, sbd_issue = _read_digit_grid(
        binary, cfg["student_code"], warped_size, code_threshold
    )
    if sbd_issue:
        flags.append(f"SBD không rõ ràng ({student_code})")

    paper_code, paper_issue = _read_digit_grid(
        binary, cfg["paper_code"], warped_size, code_threshold
    )
    if paper_issue:
        flags.append(f"Mã đề không rõ ràng ({paper_code})")

    q_cfg = cfg["questions"]
    options = q_cfg["options"]
    q_radius = int(round(q_cfg["radius_ratio"] * w))
    detections: list[BubbleDetection] = []

    multi_qs = []
    faint_qs = []

    for block in q_cfg["blocks"]:
        for idx, q_no in enumerate(range(block["start_q"], block["end_q"] + 1)):
            ny = block["y_start"] + idx * block["dy"]
            cy = int(round(ny * h))

            ratios: dict[str, float] = {}
            for opt_idx, opt in enumerate(options):
                nx = block["x_start"] + opt_idx * block["dx"]
                cx = int(round(nx * w))
                ratios[opt] = _measure_circle_fill(binary, cx, cy, q_radius)

            sorted_opts = sorted(ratios.items(), key=lambda x: x[1], reverse=True)
            best_opt, best_ratio = sorted_opts[0]
            second_ratio = sorted_opts[1][1] if len(sorted_opts) > 1 else 0.0
            delta = best_ratio - second_ratio

            high_opts = [opt for opt, r in ratios.items() if r >= fill_high]
            faint_opts = [opt for opt, r in ratios.items() if fill_low <= r < fill_high]

            if len(high_opts) > 1 and delta < 0.18:
                selected = "MULTI"
                status = "MULTI"
                multi_qs.append(q_no)
            elif len(high_opts) >= 1 and (len(high_opts) == 1 or delta >= 0.18):
                if faint_opts and delta < 0.20:
                    selected = best_opt
                    status = "FAINT"
                    faint_qs.append(q_no)
                else:
                    selected = best_opt
                    status = "CLEAR"
            elif faint_opts:
                selected = best_opt
                status = "FAINT"
                faint_qs.append(q_no)
            else:
                selected = "BLANK"
                status = "BLANK"

            detections.append(
                BubbleDetection(
                    question_no=q_no,
                    selected_option=selected,
                    confidence_status=status,
                    fill_ratio=best_ratio,
                    all_ratios=ratios,
                )
            )

    if multi_qs:
        flags.append(f"Tô đúp ở câu: {', '.join(map(str, multi_qs))}")
    if faint_qs:
        flags.append(f"Tô mờ/nghi ngờ ở câu: {', '.join(map(str, faint_qs))}")

    return OMRDetectionResult(
        student_code=student_code,
        paper_code=paper_code,
        answers=detections,
        flags=flags,
        warped_bgr=prep.warped_bgr,
        template_cfg=cfg,
    )
