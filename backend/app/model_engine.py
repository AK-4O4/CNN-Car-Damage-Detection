"""Deterministic CarDD multi-label CNN inference, Grad-CAM localization, and safety severity engine."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import keras
import numpy as np
import tensorflow as tf
from PIL import Image, ImageDraw, ImageFont

from .database import HEATMAPS_DIR, ensure_storage_dirs

BACKEND_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BACKEND_DIR / "model"
MODEL_PATH = MODEL_DIR / "best_cardd_cnn.keras"
THRESHOLDS_PATH = MODEL_DIR / "class_thresholds.json"

DEFAULT_CLASSES = [
    "dent",
    "scratch",
    "crack",
    "glass_shatter",
    "lamp_broken",
    "tire_flat",
]

BASE_SEVERITY_WEIGHTS: dict[str, float] = {
    "tire_flat": 45.0,
    "glass_shatter": 42.0,
    "lamp_broken": 32.0,
    "crack": 24.0,
    "dent": 20.0,
    "scratch": 10.0,
}

CLASS_COLORS: dict[str, tuple[int, int, int]] = {
    "tire_flat": (239, 68, 68),
    "glass_shatter": (249, 115, 22),
    "lamp_broken": (234, 179, 8),
    "crack": (59, 130, 246),
    "dent": (168, 85, 247),
    "scratch": (16, 185, 129),
}


def _build_jet_lut() -> np.ndarray:
    """Build a 256x3 uint8 Jet-style colormap lookup table without matplotlib."""
    x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
    r = np.clip(1.5 - np.abs(4.0 * x - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * x - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * x - 1.0), 0.0, 1.0)
    lut = np.stack([r, g, b], axis=-1) * 255.0
    return lut.astype(np.uint8)


_JET_LUT = _build_jet_lut()


def compute_severity_and_priority(
    probs: dict[str, float],
    thresholds: dict[str, float],
    classes: list[str],
) -> dict[str, Any]:
    """Compute weighted safety severity score [0, 100], priority tier, and flag status."""
    detected_classes: list[str] = []
    severity_total = 0.0

    for cls in classes:
        prob = float(probs[cls])
        thresh = float(thresholds[cls])
        if prob >= thresh:
            detected_classes.append(cls)
            base_w = BASE_SEVERITY_WEIGHTS.get(cls, 15.0)
            severity_total += base_w * (0.65 + 0.35 * prob)

    detected_count = len(detected_classes)
    if detected_count >= 2:
        severity_total += 8.0 * (detected_count - 1)

    severity_score = round(min(100.0, max(0.0, severity_total)), 1)

    if detected_count == 0:
        priority_tier = "No Damage"
    elif (
        severity_score >= 60.0
        or "tire_flat" in detected_classes
        or "glass_shatter" in detected_classes
        or detected_count >= 3
    ):
        priority_tier = "Critical"
    elif (
        severity_score >= 35.0
        or "lamp_broken" in detected_classes
        or detected_count == 2
    ):
        priority_tier = "High"
    elif severity_score >= 18.0:
        priority_tier = "Medium"
    else:
        priority_tier = "Low"

    if detected_classes:
        primary_damage = max(detected_classes, key=lambda c: probs[c])
    else:
        primary_damage = "None"

    return {
        "is_damaged": detected_count > 0,
        "damage_count": detected_count,
        "detected_classes": detected_classes,
        "severity_score": severity_score,
        "priority_tier": priority_tier,
        "primary_damage": primary_damage,
        "is_flagged": priority_tier in ("Critical", "High"),
    }


class DamageModelEngine:
    """Thread-safe deterministic wrapper around the CarDD multi-label CNN."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.model_name = "best_cardd_cnn"
        self.keras_version = str(keras.__version__)
        self.model_loaded = False
        self.classes: list[str] = list(DEFAULT_CLASSES)
        self.thresholds: dict[str, float] = {}
        self.image_size: int = 256
        self.inference_model: keras.Model | None = None
        self.grad_model: keras.Model | None = None
        self.fallback_grad_model: keras.Model | None = None
        self._dense_weights: np.ndarray | None = None
        self._logits_weights: np.ndarray | None = None
        self._load()

    def _load(self) -> None:
        if not THRESHOLDS_PATH.exists():
            raise FileNotFoundError(f"Thresholds file missing: {THRESHOLDS_PATH}")
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Keras model file missing: {MODEL_PATH}")

        with THRESHOLDS_PATH.open("r", encoding="utf-8") as fh:
            meta = json.load(fh)

        self.classes = [str(c) for c in meta.get("class_names", DEFAULT_CLASSES)]
        raw_thresholds = meta.get("thresholds", {})
        self.thresholds = {
            cls: round(float(raw_thresholds[cls]), 4) for cls in self.classes
        }
        self.image_size = int(meta.get("image_size", 256))

        # Load with compile=False in case compile_config references custom training objects
        full_model = keras.models.load_model(str(MODEL_PATH), compile=False)

        # Strip InputLayer and training-only "augmentation" layer by reconnecting
        # layers sequentially while forcing training=False on Dropout/BatchNormalization.
        clean_input = keras.Input(
            shape=(self.image_size, self.image_size, 3),
            dtype="float32",
            name="deterministic_vehicle_image",
        )
        x = clean_input
        last_conv_tensor = None
        last_act_tensor = None
        dense_layers: list[keras.layers.Dense] = []
        for lyr in full_model.layers:
            if isinstance(lyr, keras.layers.InputLayer) or lyr.name == "augmentation":
                continue
            if isinstance(lyr, (keras.layers.Dropout, keras.layers.BatchNormalization)):
                x = lyr(x, training=False)
            else:
                x = lyr(x)
            if isinstance(lyr, keras.layers.Conv2D):
                last_conv_tensor = x
            elif isinstance(lyr, keras.layers.Activation):
                last_act_tensor = x
            elif isinstance(lyr, keras.layers.Dense):
                dense_layers.append(lyr)

        if last_act_tensor is None or last_conv_tensor is None:
            raise RuntimeError("Expected Conv2D and Activation layers in CarDD CNN model.")

        self.inference_model = keras.Model(
            inputs=clean_input,
            outputs=x,
            name="cardd_deterministic_inference",
        )

        self.grad_model = keras.Model(
            inputs=clean_input,
            outputs=[last_act_tensor, x],
            name="cardd_gradcam_activation",
        )
        self.fallback_grad_model = keras.Model(
            inputs=clean_input,
            outputs=[last_conv_tensor, x],
            name="cardd_gradcam_conv",
        )
        if len(dense_layers) >= 2:
            self._dense_weights = dense_layers[-2].get_weights()[0]
            self._logits_weights = dense_layers[-1].get_weights()[0]
        elif len(dense_layers) == 1:
            self._dense_weights = None
            self._logits_weights = dense_layers[-1].get_weights()[0]
        else:
            self._dense_weights = None
            self._logits_weights = None

        img_spec = tf.TensorSpec(
            shape=[None, self.image_size, self.image_size, 3],
            dtype=tf.float32,
        )
        cls_spec = tf.TensorSpec(shape=[], dtype=tf.int32)

        @tf.function(input_signature=[img_spec])
        def _compiled_logits(x: tf.Tensor) -> tf.Tensor:
            return self.inference_model(x, training=False)

        @tf.function(input_signature=[img_spec, cls_spec])
        def _compiled_grad_act7(x: tf.Tensor, class_idx: tf.Tensor) -> tuple[tf.Tensor, tf.Tensor]:
            with tf.GradientTape() as tape:
                conv_out, logits = self.grad_model(x, training=False)
                target_score = logits[0, class_idx]
            grads = tape.gradient(target_score, conv_out)
            return conv_out[0], grads[0]

        @tf.function(input_signature=[img_spec, cls_spec])
        def _compiled_grad_conv7(x: tf.Tensor, class_idx: tf.Tensor) -> tuple[tf.Tensor, tf.Tensor]:
            with tf.GradientTape() as tape:
                conv_out, logits = self.fallback_grad_model(x, training=False)
                target_score = logits[0, class_idx]
            grads = tape.gradient(target_score, conv_out)
            return conv_out[0], grads[0]

        self._compiled_logits = _compiled_logits
        self._compiled_grad_act7 = _compiled_grad_act7
        self._compiled_grad_conv7 = _compiled_grad_conv7

        # Warm up compiled graphs with batch=2 to avoid Windows oneDNN batch=1 slowdown
        dummy = tf.zeros((2, self.image_size, self.image_size, 3), dtype=tf.float32)
        _ = self._compiled_logits(dummy)
        _ = self._compiled_grad_act7(dummy, tf.constant(0, dtype=tf.int32))
        self.model_loaded = True

    def preprocess_pil(self, img: Image.Image) -> np.ndarray:
        """Convert PIL image to [0.0, 1.0] float32 RGB padded to (1, H, W, 3) via resize_with_pad."""
        rgb = img.convert("RGB")
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        padded = tf.image.resize_with_pad(arr, self.image_size, self.image_size).numpy().astype(np.float32)
        return np.expand_dims(padded, axis=0)

    def predict_logits(self, input_batch: np.ndarray) -> np.ndarray:
        """Run deterministic forward pass returning model outputs shape (N, 6)."""
        if self.inference_model is None:
            raise RuntimeError("Inference model is not loaded.")
        n = int(input_batch.shape[0])
        # Windows oneDNN Conv2D drops 300x speed on batch=1; duplicate row and slice back cleanly
        run_batch = np.repeat(input_batch, 2, axis=0) if n == 1 else input_batch
        with self._lock:
            logits = self._compiled_logits(tf.convert_to_tensor(run_batch, dtype=tf.float32))
        return np.asarray(logits[:n], dtype=np.float32)

    @staticmethod
    def sigmoid(logits: np.ndarray) -> np.ndarray:
        """Numerically stable sigmoid activation."""
        clipped = np.clip(logits, -60.0, 60.0)
        return 1.0 / (1.0 + np.exp(-clipped))

    def _compute_class_cam(self, input_batch: np.ndarray, class_idx: int) -> np.ndarray:
        """Compute normalized 2D Grad-CAM map in [0, 1] from activation_7 with conv2d_7 & Dense-CAM fallbacks."""
        if self.grad_model is None or self.fallback_grad_model is None:
            raise RuntimeError("Grad-CAM models are not initialized.")

        run_batch = np.repeat(input_batch, 2, axis=0) if input_batch.shape[0] == 1 else input_batch
        img_tensor = tf.convert_to_tensor(run_batch, dtype=tf.float32)
        idx_tensor = tf.constant(int(class_idx), dtype=tf.int32)

        def _run_compiled_grad(fn: Any) -> tuple[np.ndarray, np.ndarray | None]:
            with self._lock:
                conv_out, grads = fn(img_tensor, idx_tensor)
            conv_np = conv_out.numpy()
            if grads is None:
                return conv_np, None
            grads_np = grads.numpy()
            if np.isnan(grads_np).any() or np.max(np.abs(grads_np)) < 1e-12:
                return conv_np, None
            return conv_np, grads_np

        # Primary: activation_7 Grad-CAM
        conv_act7, grads_act7 = _run_compiled_grad(self._compiled_grad_act7)
        if grads_act7 is not None:
            weights = np.mean(grads_act7, axis=(0, 1))
            cam = np.sum(conv_act7 * weights, axis=-1)
            cam = np.maximum(cam, 0.0)
            if float(np.max(cam)) > 1e-12:
                return (cam / np.max(cam)).astype(np.float32)

        # Fallback 1: conv2d_7 Grad-CAM (pre-ReLU gradients)
        conv_c7, grads_c7 = _run_compiled_grad(self._compiled_grad_conv7)
        if grads_c7 is not None:
            weights = np.mean(grads_c7, axis=(0, 1))
            cam = np.sum(np.maximum(conv_c7, 0.0) * weights, axis=-1)
            cam = np.maximum(cam, 0.0)
            if float(np.max(cam)) > 1e-12:
                return (cam / np.max(cam)).astype(np.float32)

        # Fallback 2: GAP -> Dense -> Logits linear projection CAM on activation_7
        if self._dense_weights is not None and self._logits_weights is not None:
            cam_weights = np.dot(self._dense_weights, self._logits_weights[:, class_idx])
            cam = np.sum(conv_act7 * cam_weights, axis=-1)
            cam = np.maximum(cam, 0.0)
            if float(np.max(cam)) > 1e-12:
                return (cam / np.max(cam)).astype(np.float32)

        # Final safety fallback: channel-mean activation energy
        cam = np.mean(np.maximum(conv_act7, 0.0), axis=-1)
        max_val = float(np.max(cam))
        if max_val > 1e-12:
            return (cam / max_val).astype(np.float32)
        return np.zeros((conv_act7.shape[0], conv_act7.shape[1]), dtype=np.float32)

    @staticmethod
    def _upsample_cam(cam_2d: np.ndarray, width: int, height: int) -> np.ndarray:
        """Upsample 2D normalized CAM to (height, width) float32 in [0, 1]."""
        cam_img = Image.fromarray(cam_2d.astype(np.float32), mode="F")
        resized = cam_img.resize((width, height), Image.Resampling.BILINEAR)
        arr = np.clip(np.asarray(resized, dtype=np.float32), 0.0, 1.0)
        max_v = float(np.max(arr))
        if max_v > 1e-12:
            arr = arr / max_v
        return arr

    @staticmethod
    def _extract_bbox(heatmap: np.ndarray, threshold: float = 0.45) -> tuple[float, float, float, float, float]:
        """Threshold normalized heatmap >= 0.45 to produce normalized [x, y, w, h] and area_pct."""
        h, w = heatmap.shape
        mask = heatmap >= threshold
        if not np.any(mask):
            max_v = float(np.max(heatmap))
            if max_v <= 1e-6:
                return 0.0, 0.0, 0.0, 0.0, 0.0
            mask = heatmap >= (max_v * 0.65)

        ys, xs = np.where(mask)
        x_min, x_max = int(xs.min()), int(xs.max())
        y_min, y_max = int(ys.min()), int(ys.max())

        bbox_x = round(x_min / w, 4)
        bbox_y = round(y_min / h, 4)
        bbox_w = round((x_max - x_min + 1) / w, 4)
        bbox_h = round((y_max - y_min + 1) / h, 4)
        area_pct = round(float(np.mean(mask) * 100.0), 2)
        return bbox_x, bbox_y, bbox_w, bbox_h, area_pct

    @staticmethod
    def _render_overlay_png(
        rgb_img: Image.Image,
        heatmap: np.ndarray | None,
        annotated_boxes: list[dict[str, Any]],
        output_path: Path,
    ) -> None:
        """Blend Jet Grad-CAM heatmap over the vehicle image and draw bounding boxes + labels."""
        base_rgb = rgb_img.convert("RGB")
        w, h = base_rgb.size
        base_arr = np.asarray(base_rgb, dtype=np.float32)

        if heatmap is not None and float(np.max(heatmap)) > 1e-6:
            idx_map = np.clip((heatmap * 255.0).astype(np.int32), 0, 255)
            jet_rgb = _JET_LUT[idx_map].astype(np.float32)
            # Keep unaffected regions clear while making hotspots vivid
            alpha = (0.16 + 0.46 * heatmap)[..., np.newaxis]
            blended = np.clip(base_arr * (1.0 - alpha) + jet_rgb * alpha, 0.0, 255.0).astype(np.uint8)
        else:
            # Subtle cool verification tint for healthy vehicles
            tint = np.array([16.0, 185.0, 129.0], dtype=np.float32)
            blended = np.clip(base_arr * 0.92 + tint * 0.08, 0.0, 255.0).astype(np.uint8)

        canvas = Image.fromarray(blended, mode="RGB")
        draw = ImageDraw.Draw(canvas)
        font = ImageFont.load_default()
        stroke_w = max(2, min(w, h) // 160)

        for box in annotated_boxes:
            bx = int(round(box["bbox_x"] * w))
            by = int(round(box["bbox_y"] * h))
            bw = int(round(box["bbox_w"] * w))
            bh = int(round(box["bbox_h"] * h))
            if bw <= 1 or bh <= 1:
                continue

            x1 = max(1, bx)
            y1 = max(1, by)
            x2 = min(w - 2, bx + bw)
            y2 = min(h - 2, by + bh)
            color = CLASS_COLORS.get(box["damage_class"], (239, 68, 68))

            draw.rectangle([x1, y1, x2, y2], outline=color, width=stroke_w)

            label = f"{box['damage_class']} {box['probability'] * 100:.0f}%"
            tb = draw.textbbox((0, 0), label, font=font)
            tw = tb[2] - tb[0] + 10
            th = tb[3] - tb[1] + 6
            ly1 = y1 - th if y1 - th >= 2 else y1 + 2
            ly2 = ly1 + th
            lx2 = min(w - 2, x1 + tw)
            draw.rectangle([x1, ly1, lx2, ly2], fill=color)
            draw.text((x1 + 5, ly1 + 3), label, fill=(255, 255, 255), font=font)

        if not annotated_boxes:
            badge_text = "NO DAMAGE DETECTED"
            tb = draw.textbbox((0, 0), badge_text, font=font)
            tw = tb[2] - tb[0] + 14
            th = tb[3] - tb[1] + 8
            draw.rectangle([10, 10, 10 + tw, 10 + th], fill=(16, 185, 129))
            draw.text((17, 14), badge_text, fill=(255, 255, 255), font=font)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(output_path, format="PNG")

    def analyze_image(self, rgb_img: Image.Image, heatmap_filename: str) -> dict[str, Any]:
        """Run full deterministic CNN inference, Grad-CAM, bbox extraction, and severity scoring."""
        ensure_storage_dirs()
        input_batch = self.preprocess_pil(rgb_img)
        probs_arr = self.predict_logits(input_batch)[0]

        probs = {
            cls: float(probs_arr[idx]) for idx, cls in enumerate(self.classes)
        }
        scoring = compute_severity_and_priority(probs, self.thresholds, self.classes)

        orig_w, orig_h = rgb_img.size
        detections: list[dict[str, Any]] = []
        annotated_boxes: list[dict[str, Any]] = []
        heatmaps_by_class: dict[str, np.ndarray] = {}

        for idx, cls in enumerate(self.classes):
            prob = round(probs[cls], 4)
            thresh = self.thresholds[cls]
            detected = probs[cls] >= thresh

            if detected:
                cam_2d = self._compute_class_cam(input_batch, idx)
                up_heatmap = self._upsample_cam(cam_2d, orig_w, orig_h)
                heatmaps_by_class[cls] = up_heatmap
                bx, by, bw, bh, area_pct = self._extract_bbox(up_heatmap, threshold=0.45)
                det_record = {
                    "damage_class": cls,
                    "probability": prob,
                    "threshold": thresh,
                    "detected": True,
                    "bbox_x": bx,
                    "bbox_y": by,
                    "bbox_w": bw,
                    "bbox_h": bh,
                    "area_pct": area_pct,
                }
                annotated_boxes.append(det_record)
            else:
                det_record = {
                    "damage_class": cls,
                    "probability": prob,
                    "threshold": thresh,
                    "detected": False,
                    "bbox_x": 0.0,
                    "bbox_y": 0.0,
                    "bbox_w": 0.0,
                    "bbox_h": 0.0,
                    "area_pct": 0.0,
                }
            detections.append(det_record)

        combined_heatmap: np.ndarray | None = None
        if scoring["is_damaged"]:
            primary_cls = scoring["primary_damage"]
            if primary_cls in heatmaps_by_class:
                combined_heatmap = heatmaps_by_class[primary_cls].copy()
            for cls, hmap in heatmaps_by_class.items():
                if combined_heatmap is None:
                    combined_heatmap = hmap.copy()
                else:
                    combined_heatmap = np.maximum(combined_heatmap, hmap)

        heatmap_path = HEATMAPS_DIR / heatmap_filename
        self._render_overlay_png(rgb_img, combined_heatmap, annotated_boxes, heatmap_path)

        return {
            "detections": detections,
            "heatmap_url": f"/storage/heatmaps/{heatmap_filename}",
            **scoring,
        }


_ENGINE_LOCK = threading.Lock()
_ENGINE: DamageModelEngine | None = None


def get_engine() -> DamageModelEngine:
    """Return process-wide singleton DamageModelEngine."""
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                _ENGINE = DamageModelEngine()
    return _ENGINE
