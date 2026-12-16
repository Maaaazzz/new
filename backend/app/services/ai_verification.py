import base64
import hashlib
import json
from pathlib import Path
from typing import Any, Optional

import cv2
import httpx
import numpy as np
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.entities import AIVerificationResult, EvidenceFile, WorkCategory, WorkOrder


def compute_sha256(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def compute_dhash(image_bgr: np.ndarray, hash_size: int = 8) -> str:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    bits = "".join("1" if v else "0" for v in diff.flatten())
    return f"{int(bits, 2):016x}"


def hamming_distance_hex(h1: Optional[str], h2: Optional[str]) -> int:
    if not h1 or not h2 or len(h1) != len(h2):
        return 64
    return bin(int(h1, 16) ^ int(h2, 16)).count("1")


def analyze_image_opencv(file_path: Path) -> dict[str, Any]:
    img = cv2.imread(str(file_path))
    if img is None:
        return {
            "readable": False,
            "clarity_score": 0.0,
            "blur_metric": 0.0,
            "brightness_metric": 0.0,
            "contrast_metric": 0.0,
            "edge_density": 0.0,
            "anomaly_regions": 0,
            "dhash": None,
            "width": 0,
            "height": 0,
            "observations": ["Image file could not be decoded by OpenCV."],
            "potential_defects": ["Unreadable or corrupted image file."],
        }

    height, width = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(np.mean(gray))
    contrast = float(np.std(gray))

    edges = cv2.Canny(gray, 80, 180)
    edge_density = float(np.count_nonzero(edges)) / float(edges.size)

    # Clarity score heuristic combining sharpness (Laplacian variance), contrast, and exposure
    sharpness_component = min(100.0, (blur_var / 150.0) * 100.0)
    exposure_penalty = 0.0
    if brightness < 35.0:
        exposure_penalty = 30.0
    elif brightness > 230.0:
        exposure_penalty = 25.0
    contrast_component = min(100.0, (contrast / 55.0) * 100.0)
    clarity_score = max(0.0, min(100.0, 0.65 * sharpness_component + 0.35 * contrast_component - exposure_penalty))

    is_low_detail = contrast < 6.0 or edge_density < 0.001

    # Surface anomaly / dark-patch contour heuristic (advisory only)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    thresh = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 25, 12)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    min_area = (width * height) * 0.008
    significant_anomalies = [c for c in contours if cv2.contourArea(c) > min_area]

    observations = [
        f"Image resolution {width}x{height}px decoded successfully.",
        f"Sharpness metric (Laplacian variance): {blur_var:.1f}.",
        f"Mean brightness: {brightness:.1f}/255, contrast std-dev: {contrast:.1f}, edge density: {edge_density:.4f}.",
    ]
    potential_defects: list[str] = []

    if is_low_detail:
        potential_defects.append("Image appears blank, uniform, or lacks visual scene detail; capture actual work evidence.")
    if blur_var < 35.0:
        potential_defects.append("Image appears blurry or out of focus; recapture recommended.")
    if brightness < 35.0:
        potential_defects.append("Image is severely underexposed (too dark) for reliable inspection.")
    elif brightness > 230.0:
        potential_defects.append("Image is overexposed (washed out); details may be obscured.")
    if len(significant_anomalies) > 12:
        observations.append(
            f"Detected {len(significant_anomalies)} high-contrast surface regions; supervisor visual check advised."
        )

    return {
        "readable": True,
        "clarity_score": round(clarity_score, 2),
        "blur_metric": round(blur_var, 2),
        "brightness_metric": round(brightness, 2),
        "contrast_metric": round(contrast, 2),
        "edge_density": round(edge_density, 4),
        "is_low_detail": is_low_detail,
        "anomaly_regions": len(significant_anomalies),
        "dhash": compute_dhash(img),
        "width": width,
        "height": height,
        "observations": observations,
        "potential_defects": potential_defects,
    }


def compare_before_after_opencv(before_path: Path, after_path: Path) -> Optional[dict[str, Any]]:
    b_img = cv2.imread(str(before_path))
    a_img = cv2.imread(str(after_path))
    if b_img is None or a_img is None:
        return None

    target_size = (512, 512)
    b_resized = cv2.resize(b_img, target_size)
    a_resized = cv2.resize(a_img, target_size)

    b_gray = cv2.cvtColor(b_resized, cv2.COLOR_BGR2GRAY)
    a_gray = cv2.cvtColor(a_resized, cv2.COLOR_BGR2GRAY)

    diff = cv2.absdiff(b_gray, a_gray)
    changed_ratio = float(np.count_nonzero(diff > 25)) / float(diff.size)
    mean_abs_diff = float(np.mean(diff))

    # Histogram correlation
    b_hist = cv2.calcHist([b_resized], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    a_hist = cv2.calcHist([a_resized], [0, 1, 2], None, [8, 8, 8], [0, 256, 0, 256, 0, 256])
    cv2.normalize(b_hist, b_hist)
    cv2.normalize(a_hist, a_hist)
    hist_corr = float(cv2.compareHist(b_hist, a_hist, cv2.HISTCMP_CORREL))

    brightness_delta = float(np.mean(a_gray) - np.mean(b_gray))
    diff_score = min(100.0, round(changed_ratio * 100.0 * 1.4, 2))

    return {
        "changed_pixel_ratio": round(changed_ratio, 4),
        "mean_abs_diff": round(mean_abs_diff, 2),
        "histogram_correlation": round(hist_corr, 4),
        "brightness_delta": round(brightness_delta, 2),
        "before_after_diff_score": diff_score,
    }


def _parse_json_response(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


def _call_external_vision_api(
    image_path: Path,
    work_order: WorkOrder,
    category: Optional[WorkCategory],
    evidence_type: str,
) -> Optional[dict[str, Any]]:
    settings = get_settings()
    provider = (settings.AI_VISION_PROVIDER or "none").lower()
    api_key = settings.AI_VISION_API_KEY
    if provider == "none" or not api_key:
        return None

    img_bytes = image_path.read_bytes()
    b64_img = base64.b64encode(img_bytes).decode("utf-8")
    ext = image_path.suffix.lower().lstrip(".")
    mime = "image/png" if ext == "png" else "image/jpeg"

    cat_name = category.name if category else "General Maintenance"
    industry = category.industry if category else "General"
    expected = category.expected_results if category else "Clean, safe, complete work"
    prompt = (
        f"You are an assistive industrial & field work quality verification vision inspector for ProofOps AI.\n"
        f"Work Order: {work_order.title}\n"
        f"Industry: {industry}\n"
        f"Category: {cat_name}\n"
        f"Evidence Stage: {evidence_type}\n"
        f"Expected Results: {expected}\n"
        "Analyze ONLY what is visibly observable in this image. Never claim hidden internal defects or confirm full "
        "functional operation from a photo alone; frame findings as visual observations for supervisor review.\n"
        "Respond strictly as JSON with keys: "
        "is_relevant (bool), relevance_score (0-100), visual_observations (list of strings), "
        "potential_defects (list of strings), missing_components (list of strings), confidence (0-100), "
        "recommended_action (string)."
    )

    try:
        if provider == "gemini":
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.AI_VISION_MODEL}:generateContent?key={api_key}"
            )
            payload = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {"inline_data": {"mime_type": mime, "data": b64_img}},
                        ]
                    }
                ],
                "generationConfig": {"responseMimeType": "application/json"},
            }
            resp = httpx.post(url, json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _parse_json_response(text)
            parsed["_raw"] = text
            return parsed

        if provider == "openai_compatible":
            base_url = settings.AI_VISION_BASE_URL.rstrip("/") or "https://api.openai.com/v1"
            url = f"{base_url}/chat/completions"
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            payload = {
                "model": settings.AI_VISION_MODEL,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64_img}"}},
                        ],
                    }
                ],
                "response_format": {"type": "json_object"},
            }
            resp = httpx.post(url, headers=headers, json=payload, timeout=30.0)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            parsed = _parse_json_response(text)
            parsed["_raw"] = text
            return parsed
    except Exception as exc:
        return {"_error": str(exc)}

    return None


def _select_active_round_files(
    non_archived_files: list[EvidenceFile],
    current_round: int,
) -> tuple[list[EvidenceFile], set[int]]:
    """
    Preserve all historical evidence in DB while selecting the active set for verification:
    - All files uploaded in `current_round`.
    - For any evidence_type not re-uploaded in `current_round`, carry forward the latest round's files of that type.
    Returns (selected_files, superseded_same_wo_ids).
    """
    if current_round <= 1:
        return non_archived_files, set()

    current_round_files = [ef for ef in non_archived_files if ef.submission_round == current_round]
    types_in_current = {ef.evidence_type for ef in current_round_files}

    carried_forward: list[EvidenceFile] = []
    earlier_by_type: dict[str, list[EvidenceFile]] = {}
    for ef in non_archived_files:
        if ef.submission_round < current_round and ef.evidence_type not in types_in_current:
            earlier_by_type.setdefault(ef.evidence_type, []).append(ef)

    for _ev_type, files_of_type in earlier_by_type.items():
        latest_round = max(f.submission_round for f in files_of_type)
        carried_forward.extend(f for f in files_of_type if f.submission_round == latest_round)

    selected = current_round_files + carried_forward
    selected_ids = {ef.id for ef in selected}
    superseded_ids = {ef.id for ef in non_archived_files if ef.id not in selected_ids}
    return selected, superseded_ids


def verify_work_order_evidence(
    db: Session,
    work_order: WorkOrder,
    evidence_files: list[EvidenceFile],
) -> list[AIVerificationResult]:
    category = work_order.work_category
    required_photos = (
        work_order.required_evidence_json
        if work_order.required_evidence_json is not None
        else (category.required_photos_json if category else [])
    ) or []

    non_archived = [ef for ef in evidence_files if not ef.is_archived]
    active_files, superseded_same_wo_ids = _select_active_round_files(non_archived, work_order.current_round)

    counts_by_type: dict[str, int] = {}
    for ef in active_files:
        counts_by_type[ef.evidence_type] = counts_by_type.get(ef.evidence_type, 0) + 1

    missing_evidence: list[str] = []
    for req in required_photos:
        ev_type = req.get("evidence_type", "after")
        min_count = int(req.get("min_count", 1))
        if req.get("required", True) and counts_by_type.get(ev_type, 0) < min_count:
            missing_evidence.append(
                f"Missing required '{ev_type}' photo ({counts_by_type.get(ev_type, 0)}/{min_count} uploaded)"
            )

    # Clear old verification rows for fresh evaluation of current submission
    db.query(AIVerificationResult).filter(AIVerificationResult.work_order_id == work_order.id).delete()

    if not active_files:
        summary_res = AIVerificationResult(
            work_order_id=work_order.id,
            company_id=work_order.company_id,
            evidence_file_id=None,
            verification_status="evidence_missing",
            analysis_mode="opencv_local_heuristic",
            is_simulated_vision=True,
            clarity_score=0.0,
            is_duplicate=False,
            is_relevant=False,
            relevance_score=0.0,
            visual_observations_json=["No image evidence has been uploaded for this work order yet."],
            potential_defects_json=[],
            missing_evidence_json=missing_evidence or ["At least one work evidence photo is required."],
            confidence=None,
            verification_reasons_json=["No image evidence files attached to work order."],
            recommended_action="Upload required before/after evidence photos before requesting quality review.",
        )
        db.add(summary_res)
        db.flush()
        return [summary_res]

    # Pre-fetch other evidence files in the same company for duplicate detection
    company_files = (
        db.query(EvidenceFile)
        .filter(
            EvidenceFile.company_id == work_order.company_id,
            EvidenceFile.is_archived == False,  # noqa: E712
        )
        .all()
    )

    before_files = sorted(
        [ef for ef in active_files if ef.evidence_type == "before"],
        key=lambda f: (f.submission_round, f.created_at),
    )
    after_files = sorted(
        [ef for ef in active_files if ef.evidence_type == "after"],
        key=lambda f: (f.submission_round, f.created_at),
        reverse=True,
    )

    before_after_comparison: Optional[dict[str, Any]] = None
    if before_files and after_files:
        before_after_comparison = compare_before_after_opencv(
            Path(before_files[0].file_path),
            Path(after_files[0].file_path),
        )

    results: list[AIVerificationResult] = []
    for ef in active_files:
        cv_info = analyze_image_opencv(Path(ef.file_path))
        if cv_info.get("dhash") and not ef.perceptual_hash:
            ef.perceptual_hash = cv_info["dhash"]

        # Check exact SHA-256 or perceptual hash duplicates against active company files
        # (superseded older-round drafts on the same work order do not falsely flag a newly fixed submission,
        #  unless the technician literally re-uploads those exact bytes in the new round)
        duplicate_of: Optional[EvidenceFile] = None
        for other in company_files:
            if other.id == ef.id:
                continue
            if other.id in superseded_same_wo_ids and ef.submission_round < work_order.current_round:
                continue
            if other.sha256_hash == ef.sha256_hash:
                duplicate_of = other
                break
            if ef.perceptual_hash and other.perceptual_hash:
                if hamming_distance_hex(ef.perceptual_hash, other.perceptual_hash) <= 4:
                    duplicate_of = other
                    break

        is_duplicate = duplicate_of is not None
        ext_vision = _call_external_vision_api(Path(ef.file_path), work_order, category, ef.evidence_type)

        observations = list(cv_info["observations"])
        potential_defects = list(cv_info["potential_defects"])
        reasons: list[str] = []

        if ext_vision and "_error" not in ext_vision:
            analysis_mode = f"opencv_plus_{get_settings().AI_VISION_PROVIDER}"
            is_simulated = False
            is_relevant = bool(ext_vision.get("is_relevant", True))
            relevance_score = float(ext_vision.get("relevance_score", 85.0))
            observations.extend(ext_vision.get("visual_observations", []))
            potential_defects.extend(ext_vision.get("potential_defects", []))
            missing_comps = ext_vision.get("missing_components", [])
            if missing_comps:
                potential_defects.extend([f"Possible missing component: {m}" for m in missing_comps])
            confidence = float(ext_vision.get("confidence", 80.0))
            raw_resp = ext_vision.get("_raw")
            ext_action = ext_vision.get("recommended_action")
        else:
            analysis_mode = "opencv_local_heuristic"
            is_simulated = True
            is_low_detail = bool(cv_info.get("is_low_detail", False))
            is_relevant = bool(cv_info["readable"] and not is_low_detail and cv_info["clarity_score"] >= 20.0)
            relevance_score = (
                10.0
                if is_low_detail
                else round(min(95.0, max(15.0, cv_info["clarity_score"] * 0.9 + 10.0)), 2)
            )
            observations.append(
                "Simulation/Heuristic Mode: External AI vision API key not configured; OpenCV image metrics evaluated locally (semantic equipment recognition requires an AI Vision provider key)."
            )
            if ext_vision and "_error" in ext_vision:
                observations.append(f"Vision provider fallback note: {ext_vision['_error']}")
            confidence = None
            raw_resp = None
            ext_action = None

        diff_score = None
        if before_after_comparison and ef.evidence_type == "after":
            diff_score = before_after_comparison["before_after_diff_score"]
            observations.append(
                f"Before/after comparison shows {before_after_comparison['changed_pixel_ratio']*100:.1f}% visual pixel change "
                f"(histogram correlation: {before_after_comparison['histogram_correlation']:.2f})."
            )
            if before_after_comparison["changed_pixel_ratio"] < 0.02:
                potential_defects.append(
                    "Very minimal visual difference detected between before and after photos; verify work was completed."
                )

        if is_duplicate and duplicate_of:
            reasons.append(
                f"Duplicate or near-identical image detected (matches evidence file #{duplicate_of.id} on work order #{duplicate_of.work_order_id})."
            )
        if not cv_info["readable"]:
            reasons.append("Image unreadable.")
        elif cv_info["blur_metric"] < 35.0:
            reasons.append(f"Low sharpness / blurry photo (Laplacian variance {cv_info['blur_metric']:.1f} < 35.0).")
        if missing_evidence:
            reasons.extend(missing_evidence)
        if not is_relevant:
            reasons.append("Submitted image may not correspond to the assigned task.")

        # Determine verification status
        if not cv_info["readable"] or is_duplicate:
            v_status = "failed_verification"
            rec_action = ext_action or "Reject duplicate/corrupted image and capture fresh, original work photos."
        elif cv_info["blur_metric"] < 35.0:
            v_status = "rework_recommended"
            rec_action = ext_action or "Retake clearer, well-lit photo of the work area."
        elif missing_evidence:
            v_status = "evidence_missing"
            rec_action = "Upload all required before/after evidence images."
        elif potential_defects or (diff_score is not None and diff_score < 3.0) or not is_relevant:
            v_status = "needs_review"
            rec_action = ext_action or "Supervisor visual review required to verify observed findings."
        else:
            v_status = "pass"
            rec_action = ext_action or "Visual evidence passes automated checks; proceed to supervisor approval."

        if not reasons:
            reasons.append("Image clarity, uniqueness, and completeness checks passed. Supervisor confirmation still required.")

        res = AIVerificationResult(
            work_order_id=work_order.id,
            company_id=work_order.company_id,
            evidence_file_id=ef.id,
            verification_status=v_status,
            analysis_mode=analysis_mode,
            is_simulated_vision=is_simulated,
            clarity_score=cv_info["clarity_score"],
            blur_metric=cv_info["blur_metric"],
            brightness_metric=cv_info["brightness_metric"],
            is_duplicate=is_duplicate,
            duplicate_of_file_id=duplicate_of.id if duplicate_of else None,
            is_relevant=is_relevant,
            relevance_score=relevance_score,
            visual_observations_json=observations,
            potential_defects_json=potential_defects,
            missing_evidence_json=missing_evidence,
            before_after_diff_score=diff_score,
            confidence=confidence,
            verification_reasons_json=reasons,
            recommended_action=rec_action,
            raw_provider_response=raw_resp,
        )
        db.add(res)
        results.append(res)

    db.flush()
    return results
