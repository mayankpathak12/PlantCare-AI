# 🌱 PlantCare AI – Plant Disease Detection System

An AI-powered web application that detects plant leaf diseases using **MobileNetV2 Transfer Learning**.

## 📌 Project Overview

PlantCare AI helps identify diseases in Tomato, Potato and Corn plants by analyzing uploaded leaf images. It provides disease information, symptoms, causes, treatment and prevention guidance.

## ✨ Features

- AI-based plant disease prediction
- Supports Tomato, Potato and Corn
- 17 disease and healthy classes
- Disease information and treatment guidance
- Scan history with SQLite database
- Analytics dashboard
- Agricultural Assistant
- PDF report generation

## 🛠️ Technologies Used

- Python 3.10
- TensorFlow / Keras
- MobileNetV2
- Streamlit
- SQLite
- NumPy
- Pandas
- Pillow
- ReportLab

## 📂 Project Structure

```text
PlantCare-AI/
├── app.py
├── db.py
├── model_utils.py
├── disease_data.py
├── assistant_service.py
├── pdf_report.py
├── class_names.json
├── knowledge_base.json
├── plant_disease_model.keras
└── requirements.txt
```

## ⚙️ Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/mayankpathak12/PlantCare-AI.git
cd PlantCare-AI
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the environment

Windows:

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Run the application

```bash
python -m streamlit run app.py
```

## 🗄️ Database

The project uses SQLite to store plant disease scan history, including the predicted disease, confidence score, image name and timestamp.

The database is initialized automatically by the application.

## 🧠 Machine Learning Model

The system uses MobileNetV2 with transfer learning for classifying plant leaf images into 17 supported classes.

Input images are resized to 224 × 224 pixels before prediction.

## 🎓 Academic Project

Developed as a B.Tech Computer Science and Engineering minor project.

## 👨‍💻 Author

**Mayank Pathak**

GitHub: [@mayankpathak12](https://github.com/mayankpathak12)
