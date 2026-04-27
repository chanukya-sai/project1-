# 🌱 Crop Disease Detection System
### పంట వ్యాధి నిర్ధారణ వ్యవస్థ

> AI-Powered Crop Disease Detection with Bilingual Support (English & Telugu)
> No external API keys required — fully self-contained.

---

## 📁 Project Structure

```
crop-disease-system/
├── backend/
│   ├── app.py              ← Flask REST API server
│   └── uploads/            ← Uploaded crop images (auto-created)
├── frontend/
│   └── index.html          ← Full SPA frontend
├── database/
│   └── crop_disease.db     ← SQLite database (auto-created)
├── start.sh                ← One-click startup script
└── README.md
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.8+
- Flask (`pip install flask`)
- Pillow (`pip install Pillow`)

### Run the Application

```bash
# Option 1: Use startup script (Linux/Mac)
chmod +x start.sh
./start.sh

# Option 2: Manual start
# Terminal 1 - Backend
cd backend
python3 app.py

# Terminal 2 - Frontend
cd frontend
python3 -m http.server 8080
```

Open browser: **http://localhost:8080**

---

## 🌟 Features

### 🏠 Home Page
- Beautiful agricultural-themed UI
- Language selection popup (English / Telugu)
- Sticky header with language toggle
- Supported crops display

### 🌐 Bilingual Support
- **English**: Full UI, results, chatbot
- **తెలుగు**: Complete translation including disease names, medications, symptoms
- Real-time language switching

### 📸 Disease Detection
- Drag & drop or click-to-upload image
- Image preview before analysis
- Real-time AI analysis using image processing
- Confidence score with animated bar
- Detailed results:
  - Disease name (EN + TE)
  - Pathogen type
  - Severity level (Healthy / Moderate / Severe)
  - Affected crops list
  - Symptom description

### 💊 Medication System
- Multiple medications per disease
- Dosage instructions (EN + TE)
- Application method
- Safety precautions
- Medication type classification

### 🌿 Organic Treatments
- Natural alternative treatments
- Biocontrol agents
- Cultural practices

### 🛡️ Prevention Guide
- Disease-specific prevention tips
- Agricultural best practices

### 🤖 AI Chatbot
- Floating chatbot button (bottom-right header)
- Context-aware responses
- Bilingual responses
- Topics: diseases, medications, prevention, fertilizers, weather
- Chat history persistence via SQLite

### 📋 Detection History
- Last 20 detections stored
- Viewable in history panel

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/detect` | Detect disease from image |
| POST | `/api/chat` | Chatbot message |
| GET | `/api/diseases` | List all diseases |
| GET | `/api/disease/<key>` | Get disease details |
| GET | `/api/history` | Detection history |

### Example: Disease Detection
```bash
curl -X POST http://localhost:5000/api/detect \
  -F "image=@my_crop.jpg" \
  -F "language=en"
```

### Example: Chat
```bash
curl -X POST http://localhost:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What causes rice blast?", "language": "en"}'
```

---

## 🦠 Supported Diseases

| Disease | Crop | Severity |
|---------|------|----------|
| Tomato Early Blight | Tomato, Potato, Brinjal | Moderate |
| Tomato Late Blight | Tomato, Potato | Severe |
| Rice Blast | Rice, Wheat, Barley | Severe |
| Wheat Yellow Rust | Wheat, Barley | Severe |
| Cotton Boll Rot | Cotton | Moderate |
| Maize Northern Blight | Maize, Sorghum | Moderate |
| Healthy Plant | All | None |

---

## 🗄️ Database Schema

```sql
-- Detection results
CREATE TABLE detections (
    id TEXT PRIMARY KEY,
    image_hash TEXT,
    disease_key TEXT,
    confidence REAL,
    language TEXT,
    timestamp TEXT,
    image_filename TEXT
);

-- Chat sessions
CREATE TABLE chat_sessions (
    id TEXT PRIMARY KEY,
    language TEXT,
    created_at TEXT
);

-- Chat messages
CREATE TABLE chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    role TEXT,
    message TEXT,
    timestamp TEXT
);
```

---

## 🔧 How Disease Detection Works

The system uses **image color analysis** (no ML model download required):

1. Image is resized to 224×224 pixels
2. RGB color ratios are extracted
3. Dark pixel ratio, brown pixel ratio, yellow pixel ratio analyzed
4. Color variance used as texture feature
5. Rule-based scoring maps features to diseases
6. MD5 hash ensures deterministic results per image

This approach works offline with no external dependencies.

---

## 🛠️ Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Backend | Python 3, Flask |
| Database | SQLite3 |
| Image Processing | Pillow (PIL) |
| Fonts | Google Fonts (Playfair Display, DM Sans, Noto Sans Telugu) |

**No API keys, no external ML services, no paid dependencies.**

---

## 📱 Responsive Design
- Mobile-friendly layout
- Touch-friendly buttons
- Responsive grid system
- Chat panel adapts to screen size

---

## 🌾 Adding More Diseases

To add a new disease, add an entry to `DISEASES` dict in `backend/app.py`:

```python
"your_disease_key": {
    "name_en": "Disease Name",
    "name_te": "వ్యాధి పేరు",
    "pathogen_en": "Causative organism",
    "pathogen_te": "కారణ జీవి",
    "symptoms_en": "...",
    "symptoms_te": "...",
    "severity": "moderate",  # none / moderate / severe
    "medications": [...],
    "organic_treatments_en": "...",
    "prevention_en": "..."
}
```

---

*Built with ❤️ for Indian farmers | భారతీయ రైతుల కోసం తయారు చేయబడింది*
