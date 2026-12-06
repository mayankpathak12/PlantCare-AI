
import json
import logging
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import streamlit as st
from PIL import Image


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "plant_disease_model.keras"
CLASS_PATH = BASE_DIR / "class_names.json"

performance_logger = logging.getLogger("plantcare.performance")
performance_logger.setLevel(logging.INFO)


# MODEL LOADING
@st.cache_resource(show_spinner="Loading PlantCare AI model...")
def load_model():
    started_at = time.perf_counter()

    if not MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"Trained model file was not found: {MODEL_PATH.name}"
        )

    import tensorflow as tf

    model = tf.keras.models.load_model(
        str(MODEL_PATH),
        compile=False
    )

    performance_logger.info(
        "Model loaded in %.2f seconds",
        time.perf_counter() - started_at
    )

    return model


@st.cache_resource(show_spinner="Preparing PlantCare AI scanner...")
def load_model_and_inference():
    model = load_model()

    import tensorflow as tf

    inference = tf.function(
        lambda image_batch: model(image_batch, training=False),
        reduce_retracing=True
    )
    inference(np.zeros((1, 224, 224, 3), dtype=np.float32))
    return model, inference


# CLASS LOADING
@st.cache_data
def load_classes():
    with open(CLASS_PATH, "r", encoding="utf-8") as file:
        classes = json.load(file)

    if isinstance(classes, dict):
        classes = list(classes.values())

    if not isinstance(classes, list) or not all(
        isinstance(class_name, str) for class_name in classes
    ):
        raise ValueError("class_names.json must contain a list of class names.")

    return classes


# DISEASE PREDICTION
def predict_disease(image, class_names):
    analysis_started = time.perf_counter()
    model_started = time.perf_counter()

    model, inference = load_model_and_inference()
    model_load_seconds = time.perf_counter() - model_started

    output_count = model.output_shape[-1]

    if len(class_names) != output_count:
        raise ValueError(
            f"Model outputs {output_count} classes, but class_names.json "
            f"contains {len(class_names)}."
        )

    preprocessing_started = time.perf_counter()

    image = image.convert("RGB").resize(
        (224, 224),
        resample=Image.Resampling.BILINEAR
    )
    image_array = np.array(image, dtype=np.float32)
    image_array = image_array / 127.5 - 1.0
    image_array = np.expand_dims(image_array, axis=0)

    preprocessing_seconds = time.perf_counter() - preprocessing_started

    inference_started = time.perf_counter()
    predictions = np.asarray(inference(image_array))[0]
    inference_seconds = time.perf_counter() - inference_started

    best_index = int(np.argmax(predictions))
    confidence = float(predictions[best_index])

    top_indices = np.argsort(predictions)[::-1][:3]

    top_predictions = []

    for index in top_indices:
        top_predictions.append({
            "class": class_names[int(index)],
            "confidence": float(predictions[int(index)])
        })

    analysis_seconds = time.perf_counter() - analysis_started

    performance_logger.info(
        "PlantCare scan timings: model load/lookup %.4fs, preprocessing %.4fs, "
        "inference %.4fs, total analysis %.4fs",
        model_load_seconds,
        preprocessing_seconds,
        inference_seconds,
        analysis_seconds
    )

    return {
        "class": class_names[best_index],
        "confidence": confidence,
        "top_predictions": top_predictions,
        "timestamp": datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "performance": {
            "model_load_seconds": model_load_seconds,
            "preprocessing_seconds": preprocessing_seconds,
            "inference_seconds": inference_seconds,
            "analysis_seconds": analysis_seconds
        }
    }
