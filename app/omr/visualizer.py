from typing import Dict, List

import cv2
import numpy as np

from app.omr.detector import BubbleDetection


COLOR_GREEN = (34, 197, 94)    # BGR
COLOR_RED = (68, 68, 239)      # BGR
COLOR_AMBER = (11, 158, 245)   # BGR


def draw_debug_overlay(
    warped_bgr: np.ndarray,
    template_cfg: dict,
    detections: List[BubbleDetection],
    answer_key: Dict[str, str],
) -> np.ndarray:
    """Draw color-coded grading feedback circles on the warped OMR sheet."""
    overlay = warped_bgr.copy()
    w, h = int(template_cfg["warped_size"][0]), int(template_cfg["warped_size"][1])
    q_cfg = template_cfg["questions"]
    options = q_cfg["options"]
    radius = int(round(q_cfg["radius_ratio"] * w)) + 4

    det_map = {d.question_no: d for d in detections}

    for block in q_cfg["blocks"]:
        for idx, q_no in enumerate(range(block["start_q"], block["end_q"] + 1)):
            det = det_map.get(q_no)
            if not det:
                continue

            ny = block["y_start"] + idx * block["dy"]
            cy = int(round(ny * h))
            correct_opt = str(answer_key.get(str(q_no), "")).upper()

            for opt_idx, opt in enumerate(options):
                nx = block["x_start"] + opt_idx * block["dx"]
                cx = int(round(nx * w))

                if det.confidence_status in ("MULTI", "FAINT") and opt == det.selected_option:
                    cv2.circle(overlay, (cx, cy), radius, COLOR_AMBER, 3)
                elif opt == det.selected_option:
                    if opt == correct_opt:
                        cv2.circle(overlay, (cx, cy), radius, COLOR_GREEN, 3)
                    else:
                        cv2.circle(overlay, (cx, cy), radius, COLOR_RED, 3)
                elif opt == correct_opt and det.selected_option != correct_opt:
                    # Highlight the true answer with a thinner green ring
                    cv2.circle(overlay, (cx, cy), radius - 2, COLOR_GREEN, 2)

    return overlay
