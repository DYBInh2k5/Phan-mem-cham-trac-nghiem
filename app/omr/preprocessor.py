from dataclasses import dataclass

import cv2
import numpy as np


class AnchorNotFoundError(Exception):
    """Raised when the 4 corner fiducial markers cannot be reliably detected."""


@dataclass
class PreprocessResult:
    warped_bgr: np.ndarray
    warped_binary: np.ndarray
    anchors: np.ndarray


def _find_corner_anchors(gray: np.ndarray) -> np.ndarray:
    """Locate the 4 solid square fiducial markers at the four corners of the sheet."""
    h, w = gray.shape
    img_area = float(h * w)

    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(
        blurred,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        35,
        10,
    )

    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    candidates = []
    min_area = img_area * 0.00025
    max_area = img_area * 0.015

    for cnt in contours:
        area = cv2.contourArea(cnt)
        if not (min_area <= area <= max_area):
            continue

        peri = cv2.arcLength(cnt, True)
        approx = cv2.approxPolyDP(cnt, 0.04 * peri, True)
        if len(approx) != 4:
            continue

        x, y, bw, bh = cv2.boundingRect(cnt)
        if bh == 0 or bw == 0:
            continue
        aspect = bw / float(bh)
        if not (0.75 <= aspect <= 1.33):
            continue

        solidity = area / float(bw * bh)
        if solidity < 0.78:
            continue

        cx = x + bw / 2.0
        cy = y + bh / 2.0
        candidates.append((cx, cy, area))

    if len(candidates) < 4:
        raise AnchorNotFoundError(
            f"Chỉ tìm thấy {len(candidates)} điểm neo (cần đủ 4 điểm neo ở 4 góc phiếu)."
        )

    # Pick the best candidate in each quadrant (closest to the outer corners)
    quadrants = {
        "tl": [c for c in candidates if c[0] < w * 0.5 and c[1] < h * 0.5],
        "tr": [c for c in candidates if c[0] >= w * 0.5 and c[1] < h * 0.5],
        "bl": [c for c in candidates if c[0] < w * 0.5 and c[1] >= h * 0.5],
        "br": [c for c in candidates if c[0] >= w * 0.5 and c[1] >= h * 0.5],
    }

    missing = [k for k, v in quadrants.items() if not v]
    if missing:
        raise AnchorNotFoundError(
            f"Thiếu điểm neo ở góc: {', '.join(missing)}. Vui lòng kiểm tra ảnh chụp."
        )

    tl = min(quadrants["tl"], key=lambda c: c[0] ** 2 + c[1] ** 2)[:2]
    tr = min(quadrants["tr"], key=lambda c: (w - c[0]) ** 2 + c[1] ** 2)[:2]
    bl = min(quadrants["bl"], key=lambda c: c[0] ** 2 + (h - c[1]) ** 2)[:2]
    br = min(quadrants["br"], key=lambda c: (w - c[0]) ** 2 + (h - c[1]) ** 2)[:2]

    return np.array([tl, tr, br, bl], dtype=np.float32)


def preprocess_sheet(
    image_bgr: np.ndarray, warped_size: tuple[int, int]
) -> PreprocessResult:
    """Detect 4 corner markers, warp sheet to canonical size, and binarize bubbles."""
    if image_bgr is None or image_bgr.size == 0:
        raise ValueError("Ảnh đầu vào rỗng hoặc không đọc được.")

    # Resize very large images for consistent contour detection speed
    max_dim = 2400
    h, w = image_bgr.shape[:2]
    if max(h, w) > max_dim:
        scale = max_dim / float(max(h, w))
        image_bgr = cv2.resize(
            image_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA
        )

    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    anchors = _find_corner_anchors(gray)

    target_w, target_h = warped_size
    dst_pts = np.array(
        [
            [0, 0],
            [target_w - 1, 0],
            [target_w - 1, target_h - 1],
            [0, target_h - 1],
        ],
        dtype=np.float32,
    )

    matrix = cv2.getPerspectiveTransform(anchors, dst_pts)
    warped_bgr = cv2.warpPerspective(image_bgr, matrix, (target_w, target_h))
    warped_gray = cv2.cvtColor(warped_bgr, cv2.COLOR_BGR2GRAY)

    # CLAHE illumination normalization to reduce shadows/uneven lighting
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    warped_norm = clahe.apply(warped_gray)
    warped_blur = cv2.GaussianBlur(warped_norm, (5, 5), 0)

    _, warped_binary = cv2.threshold(
        warped_blur, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU
    )

    return PreprocessResult(
        warped_bgr=warped_bgr, warped_binary=warped_binary, anchors=anchors
    )
