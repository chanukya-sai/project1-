"""
Crop Disease Detection System - Backend
Flask REST API with SQLite database
No external API keys required - uses rule-based ML simulation
"""

import os
import json
import uuid
import sqlite3
import hashlib
import random
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from PIL import Image
import io
import base64
import cv2
import numpy as np
from skimage import feature, color, filters
from skimage.feature import graycomatrix, graycoprops

app = Flask(__name__)

# Config
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), '..', 'frontend')
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'database', 'crop_disease.db')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# ─── CORS Headers ────────────────────────────────────────────────────────────
@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS, PUT, DELETE'
    return response

@app.before_request
def handle_options():
    if request.method == 'OPTIONS':
        from flask import Response
        return Response(status=200)

# ─── DATABASE ─────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id TEXT PRIMARY KEY,
            image_hash TEXT,
            disease_key TEXT,
            confidence REAL,
            language TEXT,
            timestamp TEXT,
            image_filename TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id TEXT PRIMARY KEY,
            language TEXT,
            created_at TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT,
            role TEXT,
            message TEXT,
            timestamp TEXT,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(id)
        )
    ''')
    conn.commit()
    conn.close()

init_db()

# ─── DISEASE DATABASE ─────────────────────────────────────────────────────────
DISEASES = {
    "tomato_early_blight": {
        "name_en": "Tomato Early Blight",
        "name_te": "టమాటో ఎర్లీ బ్లైట్",
        "pathogen_en": "Alternaria solani (Fungal)",
        "pathogen_te": "అల్టర్నేరియా సోలాని (శిలీంధ్ర)",
        "symptoms_en": "Dark brown concentric ring spots on lower leaves, yellowing around lesions, premature defoliation.",
        "symptoms_te": "దిగువ ఆకులపై ముదురు గోధుమ రంగు కేంద్రీకృత రింగు మచ్చలు, పసుపుపచ్చ రంగు మచ్చల చుట్టూ, ముందస్తు ఆకు రాలడం.",
        "severity": "moderate",
        "affected_crops_en": ["Tomato", "Potato", "Brinjal"],
        "affected_crops_te": ["టమాటో", "బంగాళదుంప", "వంకాయ"],
        "medications": [
            {
                "name_en": "Mancozeb 75% WP",
                "name_te": "మాంకోజెబ్ 75% WP",
                "type": "fungicide",
                "dosage_en": "2.5g per liter of water, spray every 7-10 days",
                "dosage_te": "1 లీటరు నీటికి 2.5 గ్రా, 7-10 రోజులకు ఒకసారి పిచికారీ చేయండి",
                "application_en": "Foliar spray on affected leaves",
                "application_te": "దెబ్బతిన్న ఆకులపై ఆకు పిచికారీ",
                "precautions_en": "Wear protective gloves. Do not spray during hot afternoon hours.",
                "precautions_te": "రక్షణ తొడుగులు ధరించండి. మధ్యాహ్నం వేడిలో పిచికారీ చేయవద్దు."
            },
            {
                "name_en": "Chlorothalonil 75% WP",
                "name_te": "క్లోరోథాలోనిల్ 75% WP",
                "type": "fungicide",
                "dosage_en": "2g per liter, apply at 10-day intervals",
                "dosage_te": "1 లీటరుకు 2 గ్రా, 10 రోజుల వ్యవధిలో అప్లై చేయండి",
                "application_en": "Preventive and curative spray",
                "application_te": "నివారణ మరియు చికిత్సా పిచికారీ",
                "precautions_en": "Keep away from water bodies. PHI: 7 days.",
                "precautions_te": "నీటి వనరుల దగ్గర వాడవద్దు. PHI: 7 రోజులు."
            },
            {
                "name_en": "Trifloxystrobin + Tebuconazole",
                "name_te": "ట్రైఫ్లాక్సీస్ట్రోబిన్ + టెబుకోనజోల్",
                "type": "systemic_fungicide",
                "dosage_en": "0.5ml per liter of water",
                "dosage_te": "1 లీటరు నీటికి 0.5 మి.లీ",
                "application_en": "Systemic action, spray in morning or evening",
                "application_te": "వ్యవస్థాపక చర్య, ఉదయం లేదా సాయంత్రం పిచికారీ చేయండి",
                "precautions_en": "Avoid resistance: rotate with other fungicide groups.",
                "precautions_te": "నిరోధకత నివారణకు: ఇతర శిలీంధ్రనాశినులతో మార్చండి."
            }
        ],
        "organic_treatments_en": "Apply neem oil (5ml/L), copper sulfate spray, remove infected plant parts, ensure proper air circulation.",
        "organic_treatments_te": "వేప నూనె (5ml/L) అప్లై చేయండి, కాపర్ సల్ఫేట్ పిచికారీ, సోకిన మొక్క భాగాలు తొలగించండి, సరైన గాలి ప్రసరణ నిర్ధారించండి.",
        "prevention_en": "Use certified disease-free seeds, maintain proper spacing, avoid overhead irrigation, practice crop rotation.",
        "prevention_te": "సర్టిఫైడ్ వ్యాధి-రహిత విత్తనాలు వాడండి, సరైన దూరం పాటించండి, పైన నుండి నీటిపారుదల నివారించండి, పంట మార్పిడి పాటించండి."
    },
    "tomato_late_blight": {
        "name_en": "Tomato Late Blight",
        "name_te": "టమాటో లేట్ బ్లైట్",
        "pathogen_en": "Phytophthora infestans (Oomycete)",
        "pathogen_te": "ఫైటాఫ్తోరా ఇన్ఫెస్టాన్స్ (ఊమైసెట్)",
        "symptoms_en": "Water-soaked greenish-gray lesions on leaves, white fungal growth underneath, dark streaks on stems, fruit rot.",
        "symptoms_te": "ఆకులపై నీటిలో తడిసిన ఆకుపచ్చ-బూడిద రంగు మచ్చలు, కింద తెల్లటి శిలీంధ్ర పెరుగుదల, కాండంపై ముదురు చారలు, పండు కుళ్ళిపోవడం.",
        "severity": "severe",
        "affected_crops_en": ["Tomato", "Potato"],
        "affected_crops_te": ["టమాటో", "బంగాళదుంప"],
        "medications": [
            {
                "name_en": "Metalaxyl + Mancozeb 72% WP",
                "name_te": "మెటాలాక్సిల్ + మాంకోజెబ్ 72% WP",
                "type": "systemic_fungicide",
                "dosage_en": "2.5g per liter, spray every 7 days during disease",
                "dosage_te": "1 లీటరుకు 2.5 గ్రా, వ్యాధి సమయంలో 7 రోజులకు ఒకసారి పిచికారీ",
                "application_en": "Foliar spray covering all plant surfaces",
                "application_te": "అన్ని మొక్క ఉపరితలాలను కప్పే ఆకు పిచికారీ",
                "precautions_en": "Most effective when applied preventively. PHI: 14 days.",
                "precautions_te": "నివారణగా అప్లై చేసినప్పుడు అత్యంత ప్రభావవంతం. PHI: 14 రోజులు."
            },
            {
                "name_en": "Cymoxanil 8% + Mancozeb 64% WP",
                "name_te": "సైమోక్సానిల్ 8% + మాంకోజెబ్ 64% WP",
                "type": "fungicide_combination",
                "dosage_en": "3g per liter of water",
                "dosage_te": "1 లీటరు నీటికి 3 గ్రా",
                "application_en": "Apply at first sign of disease, repeat every 7-10 days",
                "application_te": "వ్యాధి మొదటి సంకేతంలో అప్లై చేయండి, 7-10 రోజులకు మళ్ళీ చేయండి",
                "precautions_en": "Do not apply in rain. Store in cool dry place.",
                "precautions_te": "వర్షంలో అప్లై చేయవద్దు. చల్లని పొడి స్థలంలో నిల్వ చేయండి."
            }
        ],
        "organic_treatments_en": "Copper-based fungicides (Bordeaux mixture 1%), remove and destroy infected plant parts immediately.",
        "organic_treatments_te": "రాగి ఆధారిత శిలీంధ్రనాశినులు (బోర్డో మిశ్రమం 1%), వెంటనే సోకిన మొక్క భాగాలు తొలగించి నాశనం చేయండి.",
        "prevention_en": "Plant resistant varieties, ensure good drainage, avoid wetting foliage, monitor regularly during humid weather.",
        "prevention_te": "నిరోధక రకాలు నాటండి, మంచి నీటి పారుదల నిర్ధారించండి, ఆకులు తడవకుండా చూడండి, తేమ వాతావరణంలో క్రమం తప్పకుండా పర్యవేక్షించండి."
    },
    "rice_blast": {
        "name_en": "Rice Blast",
        "name_te": "వరి బ్లాస్ట్",
        "pathogen_en": "Magnaporthe oryzae (Fungal)",
        "pathogen_te": "మాగ్నాపోర్థే ఒరైజే (శిలీంధ్ర)",
        "symptoms_en": "Diamond-shaped lesions with gray centers and brown borders on leaves, neck rot, panicle blast causing white empty grains.",
        "symptoms_te": "ఆకులపై బూడిద మధ్యభాగం మరియు గోధుమ అంచులతో వజ్రాకార మచ్చలు, మెడ కుళ్ళు, తెల్లటి ఖాళీ గింజలు కలిగించే పానికల్ బ్లాస్ట్.",
        "severity": "severe",
        "affected_crops_en": ["Rice", "Wheat", "Barley"],
        "affected_crops_te": ["వరి", "గోధుమ", "జవలు"],
        "medications": [
            {
                "name_en": "Tricyclazole 75% WP",
                "name_te": "ట్రైసైక్లజోల్ 75% WP",
                "type": "systemic_fungicide",
                "dosage_en": "0.6g per liter, 2-3 sprays at 10-day intervals",
                "dosage_te": "1 లీటరుకు 0.6 గ్రా, 10 రోజుల వ్యవధిలో 2-3 పిచికారీలు",
                "application_en": "First spray at tillering, second at panicle initiation",
                "application_te": "మొదటి పిచికారీ కందిపోత దశలో, రెండవది పానికల్ ప్రారంభంలో",
                "precautions_en": "PHI: 30 days. Avoid spraying near water bodies.",
                "precautions_te": "PHI: 30 రోజులు. నీటి వనరుల దగ్గర పిచికారీ నివారించండి."
            },
            {
                "name_en": "Isoprothiolane 40% EC",
                "name_te": "ఇసోప్రోథియోలేన్ 40% EC",
                "type": "fungicide",
                "dosage_en": "1.5ml per liter of water",
                "dosage_te": "1 లీటరు నీటికి 1.5 మి.లీ",
                "application_en": "Apply as foliar spray or through irrigation water",
                "application_te": "ఆకు పిచికారీగా లేదా నీటిపారుదల ద్వారా అప్లై చేయండి",
                "precautions_en": "Effective against both leaf and neck blast.",
                "precautions_te": "ఆకు మరియు మెడ బ్లాస్ట్ రెండింటికీ ప్రభావవంతం."
            },
            {
                "name_en": "Kasugamycin 3% SL",
                "name_te": "కాసుగామైసిన్ 3% SL",
                "type": "antibiotic_fungicide",
                "dosage_en": "2ml per liter",
                "dosage_te": "1 లీటరుకు 2 మి.లీ",
                "application_en": "Best applied at early infection stage",
                "application_te": "ముందస్తు సంక్రమణ దశలో అప్లై చేయడం ఉత్తమం",
                "precautions_en": "Rotate with other fungicides to prevent resistance.",
                "precautions_te": "నిరోధకత నివారణకు ఇతర శిలీంధ్రనాశినులతో మార్చండి."
            }
        ],
        "organic_treatments_en": "Silicon fertilizers strengthen cell walls, trichoderma-based biocontrol agents, balanced NPK fertilization.",
        "organic_treatments_te": "సిలికాన్ ఎరువులు కణ గోడలను బలపరుస్తాయి, ట్రైకోడర్మా-ఆధారిత బయోకంట్రోల్ ఏజెంట్లు, సమతుల్య NPK ఎరువు.",
        "prevention_en": "Use blast-resistant varieties, avoid excess nitrogen, maintain proper water levels, improve field drainage.",
        "prevention_te": "బ్లాస్ట్-నిరోధక రకాలు వాడండి, అధిక నత్రజనిని నివారించండి, సరైన నీటి స్థాయిలు నిర్వహించండి, పొలం నీటి పారుదల మెరుగుపరచండి."
    },
    "wheat_rust": {
        "name_en": "Wheat Yellow Rust (Stripe Rust)",
        "name_te": "గోధుమ పసుపు తుప్పు (స్ట్రైప్ రస్ట్)",
        "pathogen_en": "Puccinia striiformis (Fungal)",
        "pathogen_te": "పుచ్చినియా స్ట్రైఫోర్మిస్ (శిలీంధ్ర)",
        "symptoms_en": "Yellow-orange pustules in stripes along leaf veins, powdery spores, stunted growth and yield loss.",
        "symptoms_te": "ఆకు నరాల వెంట చారలలో పసుపు-నారింజ పస్తులాలు, పొడి బీజాంశాలు, మందగించిన పెరుగుదల మరియు దిగుబడి నష్టం.",
        "severity": "severe",
        "affected_crops_en": ["Wheat", "Barley", "Triticale"],
        "affected_crops_te": ["గోధుమ", "జవలు", "ట్రిటికేల్"],
        "medications": [
            {
                "name_en": "Propiconazole 25% EC",
                "name_te": "ప్రోపికోనజోల్ 25% EC",
                "type": "triazole_fungicide",
                "dosage_en": "1ml per liter, 2 sprays at 14-day intervals",
                "dosage_te": "1 లీటరుకు 1 మి.లీ, 14 రోజుల వ్యవధిలో 2 పిచికారీలు",
                "application_en": "Spray at flag leaf emergence and heading stage",
                "application_te": "ఫ్లాగ్ ఆకు పొడవు మరియు హెడింగ్ దశలో పిచికారీ చేయండి",
                "precautions_en": "PHI: 35 days. Highly effective against rust diseases.",
                "precautions_te": "PHI: 35 రోజులు. తుప్పు వ్యాధులకు అత్యంత ప్రభావవంతం."
            },
            {
                "name_en": "Tebuconazole 250 EW",
                "name_te": "టెబుకోనజోల్ 250 EW",
                "type": "systemic_fungicide",
                "dosage_en": "1ml per liter",
                "dosage_te": "1 లీటరుకు 1 మి.లీ",
                "application_en": "Systemic protection, apply at first sign of rust",
                "application_te": "వ్యవస్థాపక రక్షణ, తుప్పు మొదటి సంకేతంలో అప్లై చేయండి",
                "precautions_en": "Ensure thorough coverage of flag leaf.",
                "precautions_te": "ఫ్లాగ్ ఆకు పూర్తిగా కప్పేలా చూసుకోండి."
            }
        ],
        "organic_treatments_en": "Sulfur-based fungicides (wettable sulfur), biocontrol with Bacillus subtilis, use resistant wheat varieties.",
        "organic_treatments_te": "సల్ఫర్-ఆధారిత శిలీంధ్రనాశినులు (వెటబుల్ సల్ఫర్), బాసిల్లస్ సబ్టిలిస్తో బయోకంట్రోల్, నిరోధక గోధుమ రకాలు వాడండి.",
        "prevention_en": "Plant rust-resistant varieties, avoid late sowing, monitor fields regularly from January-April.",
        "prevention_te": "తుప్పు-నిరోధక రకాలు నాటండి, ఆలస్యంగా విత్తడం నివారించండి, జనవరి-ఏప్రిల్ నుండి పొలాలను క్రమం తప్పకుండా పర్యవేక్షించండి."
    },
    "cotton_boll_rot": {
        "name_en": "Cotton Boll Rot",
        "name_te": "పత్తి బొల్ కుళ్ళు",
        "pathogen_en": "Colletotrichum gossypii / Fusarium spp. (Fungal)",
        "pathogen_te": "కొలెటోట్రికం గాసిపి / ఫ్యుజేరియం (శిలీంధ్ర)",
        "symptoms_en": "Water-soaked spots on bolls turning dark brown-black, internal fiber damage, premature boll opening.",
        "symptoms_te": "బొల్లులపై నీటిలో తడిసిన మచ్చలు ముదురు గోధుమ-నల్లగా మారడం, అంతర్గత ఫైబర్ దెబ్బ, ముందస్తు బొల్లు తెరవడం.",
        "severity": "moderate",
        "affected_crops_en": ["Cotton"],
        "affected_crops_te": ["పత్తి"],
        "medications": [
            {
                "name_en": "Carbendazim 50% WP",
                "name_te": "కార్బెండజిమ్ 50% WP",
                "type": "systemic_fungicide",
                "dosage_en": "1g per liter, spray at boll development stage",
                "dosage_te": "1 లీటరుకు 1 గ్రా, బొల్ అభివృద్ధి దశలో పిచికారీ",
                "application_en": "Foliar application focusing on boll region",
                "application_te": "బొల్ ప్రాంతంపై దృష్టి కేంద్రీకరించి ఆకు అప్లికేషన్",
                "precautions_en": "PHI: 21 days. Avoid during flowering.",
                "precautions_te": "PHI: 21 రోజులు. పువ్వుల సమయంలో నివారించండి."
            },
            {
                "name_en": "Copper Oxychloride 50% WP",
                "name_te": "కాపర్ ఆక్సిక్లోరైడ్ 50% WP",
                "type": "contact_fungicide",
                "dosage_en": "3g per liter",
                "dosage_te": "1 లీటరుకు 3 గ్రా",
                "application_en": "Preventive spray before boll formation",
                "application_te": "బొల్లు ఏర్పడే ముందు నివారణ పిచికారీ",
                "precautions_en": "Do not mix with alkaline pesticides.",
                "precautions_te": "క్షారీయ పురుగుమందులతో కలపవద్దు."
            }
        ],
        "organic_treatments_en": "Neem-based products, improved drainage to reduce humidity around bolls, remove infected bolls promptly.",
        "organic_treatments_te": "వేప ఆధారిత ఉత్పత్తులు, బొల్లుల చుట్టూ తేమ తగ్గించడానికి మెరుగైన నీటి పారుదల, సోకిన బొల్లులను వెంటనే తొలగించండి.",
        "prevention_en": "Avoid waterlogging, control insects that cause boll damage, plant early-maturing varieties.",
        "prevention_te": "నీటి నిల్వ నివారించండి, బొల్లు దెబ్బ కలిగించే కీటకాలను నియంత్రించండి, ముందస్తు పక్వం చెందే రకాలు నాటండి."
    },
    "maize_northern_blight": {
        "name_en": "Maize Northern Corn Leaf Blight",
        "name_te": "మొక్కజొన్న నార్తర్న్ కార్న్ లీఫ్ బ్లైట్",
        "pathogen_en": "Exserohilum turcicum (Fungal)",
        "pathogen_te": "ఎక్సెరోహిలం టర్సికం (శిలీంధ్ర)",
        "symptoms_en": "Long grayish-green to tan cigar-shaped lesions on leaves, dark green water-soaked border, premature leaf senescence.",
        "symptoms_te": "ఆకులపై సిగార్ ఆకారంలో పొడవైన బూడిద-ఆకుపచ్చ నుండి టాన్ మచ్చలు, ముదురు ఆకుపచ్చ నీటిలో తడిసిన అంచు, ముందస్తు ఆకు వృద్ధాప్యం.",
        "severity": "moderate",
        "affected_crops_en": ["Maize", "Sorghum"],
        "affected_crops_te": ["మొక్కజొన్న", "జొన్న"],
        "medications": [
            {
                "name_en": "Azoxystrobin 23% SC",
                "name_te": "అజాక్సీస్ట్రోబిన్ 23% SC",
                "type": "strobilurin_fungicide",
                "dosage_en": "1ml per liter, 2 applications at 14-day intervals",
                "dosage_te": "1 లీటరుకు 1 మి.లీ, 14 రోజుల వ్యవధిలో 2 అప్లికేషన్లు",
                "application_en": "Apply from whorl stage to silking",
                "application_te": "హూల్ దశ నుండి సిల్కింగ్ వరకు అప్లై చేయండి",
                "precautions_en": "Best applied preventively. PHI: 14 days.",
                "precautions_te": "నివారణగా అప్లై చేయడం ఉత్తమం. PHI: 14 రోజులు."
            },
            {
                "name_en": "Propiconazole + Difenoconazole",
                "name_te": "ప్రోపికోనజోల్ + డైఫెనోకోనజోల్",
                "type": "combination_fungicide",
                "dosage_en": "0.5ml per liter",
                "dosage_te": "1 లీటరుకు 0.5 మి.లీ",
                "application_en": "Combined action for better disease control",
                "application_te": "మెరుగైన వ్యాధి నియంత్రణకు సంయుక్త చర్య",
                "precautions_en": "Apply before disease becomes severe.",
                "precautions_te": "వ్యాధి తీవ్రమయ్యే ముందు అప్లై చేయండి."
            }
        ],
        "organic_treatments_en": "Trichoderma viride application to soil, remove crop debris after harvest, use certified seeds.",
        "organic_treatments_te": "నేలకు ట్రైకోడర్మా విరిడే అప్లికేషన్, పంట తర్వాత పంట అవశేషాలు తొలగించండి, సర్టిఫైడ్ విత్తనాలు వాడండి.",
        "prevention_en": "Plant resistant hybrids, maintain field hygiene, avoid dense planting, ensure good air circulation.",
        "prevention_te": "నిరోధక సంకరాలు నాటండి, పొలం పరిశుభ్రత నిర్వహించండి, దట్టమైన నాటడం నివారించండి, మంచి గాలి ప్రసరణ నిర్ధారించండి."
    },
    "healthy": {
        "name_en": "Healthy Plant",
        "name_te": "ఆరోగ్యకరమైన మొక్క",
        "pathogen_en": "No disease detected",
        "pathogen_te": "వ్యాధి లేదు",
        "symptoms_en": "Plant appears healthy with no visible signs of disease.",
        "symptoms_te": "మొక్క ఆరోగ్యకరంగా కనిపిస్తోంది, వ్యాధి సంకేతాలు కనిపించడం లేదు.",
        "severity": "none",
        "affected_crops_en": [],
        "affected_crops_te": [],
        "medications": [],
        "organic_treatments_en": "Continue regular maintenance: proper watering, fertilization, and monitoring.",
        "organic_treatments_te": "సాధారణ నిర్వహణ కొనసాగించండి: సరైన నీటిపారుదల, ఎరువులు మరియు పర్యవేక్షణ.",
        "prevention_en": "Maintain good agricultural practices, regular monitoring, balanced nutrition.",
        "prevention_te": "మంచి వ్యవసాయ పద్ధతులు నిర్వహించండి, క్రమం తప్పకుండా పర్యవేక్షించండి, సమతుల్య పోషణ."
    }
}

# ─── DISEASE DETECTION LOGIC ──────────────────────────────────────────────────
def analyze_image_features(image: Image.Image):
    """
    Advanced image analysis using OpenCV and scikit-image for better disease detection.
    Extracts color, texture, and morphological features.
    """
    # Convert PIL to numpy array
    img_array = np.array(image)

    # Resize for consistent processing
    img_resized = cv2.resize(img_array, (224, 224))

    # Convert to different color spaces
    img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_RGB2BGR)
    img_hsv = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2HSV)
    img_lab = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2LAB)
    img_gray = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2GRAY)

    # Basic color statistics
    avg_b, avg_g, avg_r = cv2.mean(img_rgb)[:3]
    total = avg_r + avg_g + avg_b + 0.001
    r_ratio = avg_r / total
    g_ratio = avg_g / total
    b_ratio = avg_b / total

    # HSV analysis (better for disease spotting)
    h, s, v = cv2.split(img_hsv)
    avg_h, avg_s, avg_v = np.mean(h), np.mean(s), np.mean(v)

    # LAB analysis (perceptually uniform)
    l, a, b_lab = cv2.split(img_lab)
    avg_l, avg_a, avg_b_lab = np.mean(l), np.mean(a), np.mean(b_lab)

    # Disease spot detection using color thresholding
    # Brown/yellow spots (common disease indicators)
    lower_brown1 = np.array([5, 50, 50])
    upper_brown1 = np.array([15, 255, 255])
    lower_brown2 = np.array([20, 100, 100])
    upper_brown2 = np.array([30, 255, 255])

    mask_brown1 = cv2.inRange(img_hsv, lower_brown1, upper_brown1)
    mask_brown2 = cv2.inRange(img_hsv, lower_brown2, upper_brown2)
    brown_pixels = np.sum(mask_brown1 > 0) + np.sum(mask_brown2 > 0)
    brown_ratio = brown_pixels / (224 * 224)

    # Yellow spots
    lower_yellow = np.array([25, 50, 50])
    upper_yellow = np.array([35, 255, 255])
    mask_yellow = cv2.inRange(img_hsv, lower_yellow, upper_yellow)
    yellow_pixels = np.sum(mask_yellow > 0)
    yellow_ratio = yellow_pixels / (224 * 224)

    # Dark spots (lesions, necrosis)
    _, mask_dark = cv2.threshold(img_gray, 60, 255, cv2.THRESH_BINARY_INV)
    dark_pixels = np.sum(mask_dark > 0)
    dark_ratio = dark_pixels / (224 * 224)

    # White/gray spots (powdery mildew, etc.)
    lower_white = np.array([0, 0, 200])
    upper_white = np.array([180, 30, 255])
    mask_white = cv2.inRange(img_hsv, lower_white, upper_white)
    white_pixels = np.sum(mask_white > 0)
    white_ratio = white_pixels / (224 * 224)

    # Texture analysis using GLCM
    glcm = graycomatrix(img_gray, distances=[1], angles=[0, np.pi/4, np.pi/2, 3*np.pi/4],
                       levels=256, symmetric=True, normed=True)

    contrast = graycoprops(glcm, 'contrast').mean()
    dissimilarity = graycoprops(glcm, 'dissimilarity').mean()
    homogeneity = graycoprops(glcm, 'homogeneity').mean()
    energy = graycoprops(glcm, 'energy').mean()
    correlation = graycoprops(glcm, 'correlation').mean()

    # Edge detection (disease boundaries)
    edges = cv2.Canny(img_gray, 100, 200)
    edge_ratio = np.sum(edges > 0) / (224 * 224)

    # Color variance (irregular pigmentation)
    r_var = np.var(img_rgb[:, :, 2])
    g_var = np.var(img_rgb[:, :, 1])
    b_var = np.var(img_rgb[:, :, 0])

    # Segmentation-based features
    # Simple k-means clustering to find dominant colors
    pixels = img_rgb.reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0)
    _, labels, centers = cv2.kmeans(pixels, 3, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)

    # Analyze cluster centers for disease patterns
    centers_hsv = cv2.cvtColor(centers.reshape(1, -1, 3).astype(np.uint8), cv2.COLOR_BGR2HSV)
    cluster_features = []
    for center_hsv in centers_hsv[0]:
        h_val, s_val, v_val = center_hsv
        cluster_features.extend([h_val, s_val, v_val])

    return {
        # Basic color features
        "avg_r": avg_r, "avg_g": avg_g, "avg_b": avg_b,
        "r_ratio": r_ratio, "g_ratio": g_ratio, "b_ratio": b_ratio,

        # HSV features
        "avg_h": avg_h, "avg_s": avg_s, "avg_v": avg_v,

        # LAB features
        "avg_l": avg_l, "avg_a": avg_a, "avg_b_lab": avg_b_lab,

        # Disease spot ratios
        "brown_ratio": brown_ratio, "yellow_ratio": yellow_ratio,
        "dark_ratio": dark_ratio, "white_ratio": white_ratio,

        # Texture features
        "contrast": contrast, "dissimilarity": dissimilarity,
        "homogeneity": homogeneity, "energy": energy, "correlation": correlation,

        # Edge features
        "edge_ratio": edge_ratio,

        # Variance features
        "r_variance": r_var, "g_variance": g_var, "b_variance": b_var,

        # Cluster features
        "cluster_h1": cluster_features[0], "cluster_s1": cluster_features[1], "cluster_v1": cluster_features[2],
        "cluster_h2": cluster_features[3], "cluster_s2": cluster_features[4], "cluster_v2": cluster_features[5],
        "cluster_h3": cluster_features[6], "cluster_s3": cluster_features[7], "cluster_v3": cluster_features[8],
    }

# ─── CROP DETECTION ─────────────────────────────────────────────

def detect_crop(features):
    """
    Identify crop type first to avoid wrong disease mapping
    """

    # Rice: very green, smooth texture
    if features["g_ratio"] > 0.45 and features["contrast"] < 300:
        return "rice"

    # Wheat: yellowish tone
    if features["yellow_ratio"] > 0.08:
        return "wheat"

    # Cotton: darker regions
    if features["dark_ratio"] > 0.10:
        return "cotton"

    # Maize: moderate green + strong edges
    if (0.30 < features["g_ratio"] < 0.55 and
        features["edge_ratio"] > 0.15 and
        features["contrast"] > 250):
        return "maize"

    # Default crop
    return "tomato"


# ─── DISEASE PREDICTION ─────────────────────────────────────────

def predict_disease(image: Image.Image, image_hash: str):
    features = analyze_image_features(image)

    crop = detect_crop(features)
    scores = {}

    # 🌱 Healthy detection
    if (features["brown_ratio"] < 0.05 and
        features["dark_ratio"] < 0.05 and
        features["yellow_ratio"] < 0.05):
        return "healthy", 0.85

    # 🍅 Tomato diseases
    if crop == "tomato":
        if features["brown_ratio"] > 0.08 and features["contrast"] > 400:
            scores["tomato_early_blight"] = 0.8

        elif features["dark_ratio"] > 0.10 and features["white_ratio"] > 0.05:
            scores["tomato_late_blight"] = 0.8

    # 🌾 Rice
    elif crop == "rice":
        if features["brown_ratio"] > 0.05 and features["contrast"] > 300:
            scores["rice_blast"] = 0.75

    # 🌾 Wheat
    elif crop == "wheat":
        if features["yellow_ratio"] > 0.08:
            scores["wheat_rust"] = 0.8

    # 🌿 Cotton
    elif crop == "cotton":
        if features["dark_ratio"] > 0.12 and features["brown_ratio"] > 0.08:
            scores["cotton_boll_rot"] = 0.75

    # 🌽 Maize
    elif crop == "maize":
        if (features["contrast"] > 300 and
            features["edge_ratio"] > 0.15 and
            features["brown_ratio"] > 0.05):
            scores["maize_northern_blight"] = 0.8

    # Fallback
    if not scores:
        return "healthy", 0.6

    best_disease = max(scores, key=scores.get)
    confidence = scores[best_disease]

    return best_disease, confidence

# ─── CHATBOT LOGIC ────────────────────────────────────────────────────────────
CHATBOT_RESPONSES = {
    "en": {
        "greeting": ["Hello! I'm your Crop Disease Assistant 🌱 How can I help you today?",
                     "Hi there! I'm here to help with crop disease detection and treatment. What would you like to know?"],
        "disease_query": "I can help identify crop diseases. Please upload an image of your affected crop for analysis, or ask me about a specific disease.",
        "medication_query": "For disease treatment, I recommend consulting the medication list provided after diagnosis. Always follow the dosage instructions carefully.",
        "prevention": "Prevention is key! Use certified seeds, maintain proper spacing, ensure good drainage, and monitor your crops regularly.",
        "default": "I'm here to help with crop disease detection. You can upload a crop image for analysis, ask about specific diseases, medications, or prevention methods.",
        "upload_help": "To analyze your crop, click the 'Upload Image' button on the main page and select a clear photo of the affected plant part.",
        "fertilizer": "Balanced fertilization (NPK) is essential. Excess nitrogen can increase disease susceptibility. Consult your local agricultural office for soil testing.",
        "thanks": "You're welcome! Feel free to ask if you have more questions about crop health. 🌾",
        "weather": "Weather significantly affects crop diseases. High humidity and moderate temperatures favor most fungal diseases. Monitor weather conditions closely.",
    },
    "te": {
        "greeting": ["నమస్కారం! నేను మీ పంట వ్యాధి సహాయకుడిని 🌱 ఈ రోజు నేను మీకు ఎలా సహాయం చేయగలను?",
                     "హాయ్! పంట వ్యాధి గుర్తింపు మరియు చికిత్సలో సహాయం చేయడానికి నేను ఇక్కడ ఉన్నాను. మీరు ఏమి తెలుసుకోవాలనుకుంటున్నారు?"],
        "disease_query": "పంట వ్యాధులను గుర్తించడంలో నేను సహాయం చేయగలను. విశ్లేషణ కోసం దెబ్బతిన్న పంట యొక్క చిత్రాన్ని అప్లోడ్ చేయండి, లేదా నిర్దిష్ట వ్యాధి గురించి అడగండి.",
        "medication_query": "వ్యాధి చికిత్స కోసం, నిర్ధారణ తర్వాత అందించిన మందుల జాబితాను చూడండి. మోతాదు సూచనలను జాగ్రత్తగా పాటించండి.",
        "prevention": "నివారణ చాలా ముఖ్యం! సర్టిఫైడ్ విత్తనాలు వాడండి, సరైన దూరం నిర్వహించండి, మంచి నీటి పారుదల నిర్ధారించండి మరియు మీ పంటలను క్రమం తప్పకుండా పర్యవేక్షించండి.",
        "default": "పంట వ్యాధి గుర్తింపులో సహాయం చేయడానికి నేను ఇక్కడ ఉన్నాను. విశ్లేషణ కోసం పంట చిత్రాన్ని అప్లోడ్ చేయవచ్చు, నిర్దిష్ట వ్యాధులు, మందులు లేదా నివారణ పద్ధతుల గురించి అడగవచ్చు.",
        "upload_help": "మీ పంటను విశ్లేషించడానికి, ప్రధాన పేజీలో 'చిత్రాన్ని అప్లోడ్ చేయండి' బటన్ క్లిక్ చేసి దెబ్బతిన్న మొక్క భాగం యొక్క స్పష్టమైన ఫోటో ఎంచుకోండి.",
        "fertilizer": "సమతుల్య ఎరువు (NPK) అవసరం. అధిక నత్రజని వ్యాధి సంభావ్యతను పెంచవచ్చు. నేల పరీక్ష కోసం మీ స్థానిక వ్యవసాయ కార్యాలయాన్ని సంప్రదించండి.",
        "thanks": "ధన్యవాదాలు! పంట ఆరోగ్యం గురించి మరిన్ని ప్రశ్నలు ఉంటే స్వేచ్ఛగా అడగండి. 🌾",
        "weather": "వాతావరణం పంట వ్యాధులను గణనీయంగా ప్రభావితం చేస్తుంది. అధిక తేమ మరియు మధ్యస్థ ఉష్ణోగ్రతలు చాలా శిలీంధ్ర వ్యాధులకు అనుకూలం. వాతావరణ పరిస్థితులను నిశితంగా పర్యవేక్షించండి.",
    }
}

def get_chatbot_response(message: str, language: str, history: list) -> str:
    msg_lower = message.lower()
    lang = language if language in CHATBOT_RESPONSES else "en"
    responses = CHATBOT_RESPONSES[lang]

    # Greeting detection
    greet_words = ["hello", "hi", "hey", "namaste", "నమస్కారం", "హాయ్"]
    if any(w in msg_lower for w in greet_words):
        return random.choice(responses["greeting"])

    # Thanks
    if any(w in msg_lower for w in ["thank", "thanks", "ధన్యవాదాలు", "థాంక్స్"]):
        return responses["thanks"]

    # Upload help
    if any(w in msg_lower for w in ["upload", "photo", "image", "picture", "అప్లోడ్", "చిత్రం"]):
        return responses["upload_help"]

    # Disease query
    if any(w in msg_lower for w in ["disease", "blight", "rust", "rot", "blast", "sick", "వ్యాధి", "తుప్పు", "కుళ్ళు"]):
        # Check specific diseases
        for key, disease in DISEASES.items():
            if key != "healthy":
                name_check = disease["name_en"].lower()
                if any(part in msg_lower for part in name_check.split()):
                    d = disease
                    if lang == "te":
                        return f"{d['name_te']} గురించి: {d['symptoms_te'][:200]}... మందులు: {d['medications'][0]['name_te'] if d['medications'] else 'అందుబాటులో లేదు'}"
                    else:
                        return f"About {d['name_en']}: {d['symptoms_en'][:200]}... Recommended medication: {d['medications'][0]['name_en'] if d['medications'] else 'See diagnosis'}"
        return responses["disease_query"]

    # Medication query
    if any(w in msg_lower for w in ["medicine", "medication", "treat", "spray", "fungicide", "మందు", "పిచికారీ", "శిలీంధ్రనాశిని"]):
        return responses["medication_query"]

    # Prevention
    if any(w in msg_lower for w in ["prevent", "avoid", "protect", "నివారణ", "రక్షణ"]):
        return responses["prevention"]

    # Fertilizer
    if any(w in msg_lower for w in ["fertilizer", "npk", "nitrogen", "ఎరువు", "నత్రజని"]):
        return responses["fertilizer"]

    # Weather
    if any(w in msg_lower for w in ["weather", "rain", "humidity", "temperature", "వాతావరణం", "వర్షం", "తేమ"]):
        return responses["weather"]

    # Disease-specific responses based on crop names
    crops_en = {"tomato": "tomato_early_blight", "rice": "rice_blast", "wheat": "wheat_rust", "cotton": "cotton_boll_rot", "maize": "maize_northern_blight", "corn": "maize_northern_blight"}
    crops_te = {"టమాటో": "tomato_early_blight", "వరి": "rice_blast", "గోధుమ": "wheat_rust", "పత్తి": "cotton_boll_rot", "మొక్కజొన్న": "maize_northern_blight"}

    for crop, disease_key in {**crops_en, **crops_te}.items():
        if crop in msg_lower:
            d = DISEASES[disease_key]
            if lang == "te":
                return f"{crop} యొక్క సాధారణ వ్యాధి: {d['name_te']}. లక్షణాలు: {d['symptoms_te'][:150]}..."
            else:
                return f"Common disease for {crop}: {d['name_en']}. Symptoms: {d['symptoms_en'][:150]}..."

    return responses["default"]

# ─── API ROUTES ───────────────────────────────────────────────────────────────

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "version": "1.0.0", "service": "Crop Disease Detection API"})

@app.route('/api/detect', methods=['POST'])
def detect_disease():
    if 'image' not in request.files:
        return jsonify({"error": "No image file provided"}), 400

    file = request.files['image']
    language = request.form.get('language', 'en')

    if file.filename == '':
        return jsonify({"error": "Empty filename"}), 400

    try:
        img_bytes = file.read()
        image_hash = hashlib.md5(img_bytes).hexdigest()

        # Save image
        ext = os.path.splitext(file.filename)[1] or '.jpg'
        filename = f"{image_hash}{ext}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        with open(filepath, 'wb') as f:
            f.write(img_bytes)

        # Analyze
        image = Image.open(io.BytesIO(img_bytes))
        disease_key, confidence = predict_disease(image, image_hash)
        disease = DISEASES[disease_key]

        # Save to DB
        detection_id = str(uuid.uuid4())
        conn = get_db()
        conn.execute(
            "INSERT INTO detections VALUES (?, ?, ?, ?, ?, ?, ?)",
            (detection_id, image_hash, disease_key, confidence, language,
             datetime.now().isoformat(), filename)
        )
        conn.commit()
        conn.close()

        # Build response
        result = {
            "detection_id": detection_id,
            "disease_key": disease_key,
            "confidence": confidence,
            "confidence_percent": f"{confidence*100:.1f}%",
            "disease": {
                "name": disease[f"name_{language}"] if f"name_{language}" in disease else disease["name_en"],
                "name_en": disease["name_en"],
                "name_te": disease["name_te"],
                "pathogen": disease[f"pathogen_{language}"] if f"pathogen_{language}" in disease else disease["pathogen_en"],
                "symptoms": disease[f"symptoms_{language}"] if f"symptoms_{language}" in disease else disease["symptoms_en"],
                "severity": disease["severity"],
                "affected_crops": disease[f"affected_crops_{language}"] if f"affected_crops_{language}" in disease else disease["affected_crops_en"],
                "medications": disease["medications"],
                "organic_treatments": disease[f"organic_treatments_{language}"] if f"organic_treatments_{language}" in disease else disease["organic_treatments_en"],
                "prevention": disease[f"prevention_{language}"] if f"prevention_{language}" in disease else disease["prevention_en"],
            }
        }

        return jsonify(result)

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    message = data.get('message', '')
    language = data.get('language', 'en')
    session_id = data.get('session_id', str(uuid.uuid4()))
    history = data.get('history', [])

    if not message:
        return jsonify({"error": "Empty message"}), 400

    try:
        conn = get_db()
        # Ensure session exists
        conn.execute(
            "INSERT OR IGNORE INTO chat_sessions VALUES (?, ?, ?)",
            (session_id, language, datetime.now().isoformat())
        )
        # Save user message
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, message, timestamp) VALUES (?, ?, ?, ?)",
            (session_id, "user", message, datetime.now().isoformat())
        )

        response = get_chatbot_response(message, language, history)

        # Save bot response
        conn.execute(
            "INSERT INTO chat_messages (session_id, role, message, timestamp) VALUES (?, ?, ?, ?)",
            (session_id, "bot", response, datetime.now().isoformat())
        )
        conn.commit()
        conn.close()

        return jsonify({"response": response, "session_id": session_id})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/diseases', methods=['GET'])
def list_diseases():
    result = []
    for key, d in DISEASES.items():
        result.append({
            "key": key,
            "name_en": d["name_en"],
            "name_te": d["name_te"],
            "severity": d["severity"]
        })
    return jsonify(result)

@app.route('/api/disease/<key>', methods=['GET'])
def get_disease(key):
    if key not in DISEASES:
        return jsonify({"error": "Disease not found"}), 404
    return jsonify(DISEASES[key])

@app.route('/api/history', methods=['GET'])
def get_history():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM detections ORDER BY timestamp DESC LIMIT 20"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

@app.route('/')
def serve_frontend():
    return send_from_directory(FRONTEND_DIR, 'index.html')

@app.errorhandler(404)
def handle_404(error):
    if request.path.startswith('/api/') or request.path.startswith('/uploads/'):
        return jsonify({"error": "Endpoint not found"}), 404
    return send_from_directory(FRONTEND_DIR, 'index.html')

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)

if __name__ == '__main__':
    print("🌱 Crop Disease Detection API starting on port 5000...")
    app.run(debug=True, use_reloader=False, host='0.0.0.0', port=5000)
