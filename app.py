import os
import io
import json
import base64
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import hashlib
import uuid

from flask import Flask, request, jsonify, session, send_file
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError, validator
from PIL import Image
import cv2
import numpy as np
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
import requests

import google.generativeai as genai

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SESSION_SECRET', os.urandom(24).hex())
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
CORS(app)

# prefer eventlet/gevent if installed, otherwise use threading
try:
    import eventlet  # type: ignore
    eventlet.monkey_patch()
    async_mode = 'eventlet'
except Exception:
    try:
        import gevent  # type: ignore
        async_mode = 'gevent'
    except Exception:
        async_mode = 'threading'

socketio = SocketIO(app, cors_allowed_origins="*", async_mode=async_mode)

UPLOAD_FOLDER = Path('uploads')
UPLOAD_FOLDER.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

class UploadRequest(BaseModel):
    occasion: Optional[str] = "casual"
    budget: Optional[str] = "medium"
    style: Optional[str] = "modern"

class CompleteLookRequest(BaseModel):
    item_id: int
    occasion: str = "casual"
    budget: str = "medium"
    style: str = "modern"

class ShareSessionRequest(BaseModel):
    session_name: str
    user_name: str

class ExportRequest(BaseModel):
    outfit_ids: List[int]
    format: str = "image"

def get_db():
    db = sqlite3.connect('fashion.db', check_same_thread=False)
    db.row_factory = sqlite3.Row
    return db

def init_db():
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS fashion_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            color TEXT NOT NULL,
            style TEXT NOT NULL,
            season TEXT NOT NULL,
            price REAL NOT NULL,
            image_url TEXT NOT NULL,
            brand TEXT,
            material TEXT,
            rating REAL DEFAULT 4.5,
            occasion TEXT,
            gender TEXT DEFAULT 'Unisex',
            fit_type TEXT DEFAULT 'Regular',
            neckline TEXT,
            sleeve_type TEXT,
            length TEXT,
            pattern TEXT DEFAULT 'Solid',
            weather_suitable_for TEXT,
            garment_details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(name, image_url, brand, price)
        )
    ''')
    
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user_analytics (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL UNIQUE,
            upload_count INTEGER DEFAULT 0,
            favorite_style TEXT,
            favorite_color TEXT,
            total_outfits_created INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    db.commit()
    db.close()

def get_sample_dataset():
    items = [
        {"name": "Navy Blue Blazer", "category": "outerwear", "color": "navy", "style": "formal", "season": "all-season", "price": 159.99, "image_url": "/static/images/navy_blue_blazer.png", "brand": "BusinessElite", "material": "Blend", "rating": 4.8, "occasion": "work", "gender": "Women's", "fit_type": "Tailored", "pattern": "Solid", "weather_suitable_for": "Warm,Cool"},
        {"name": "Classic White T-Shirt", "category": "tops", "color": "white", "style": "casual", "season": "all-season", "price": 29.99, "image_url": "/static/images/classic_white_tshirt.png", "brand": "BasicWear", "material": "Cotton", "rating": 4.5, "occasion": "casual", "gender": "Unisex", "fit_type": "Regular", "pattern": "Solid", "weather_suitable_for": "Warm,Cool"},
        {"name": "Blue Denim Jeans", "category": "bottoms", "color": "blue", "style": "casual", "season": "all-season", "price": 59.99, "image_url": "/static/images/blue_denim_jeans.png", "brand": "DenimCo", "material": "Denim", "rating": 4.7, "occasion": "casual", "gender": "Unisex", "fit_type": "Slim", "pattern": "Solid", "weather_suitable_for": "Warm,Cool"},
        {"name": "Black Leather Jacket", "category": "outerwear", "color": "black", "style": "modern", "season": "fall", "price": 199.99, "image_url": "/static/images/black_leather_jacket.png", "brand": "UrbanStyle", "material": "Leather", "rating": 4.9, "occasion": "casual", "gender": "Women's", "fit_type": "Regular", "pattern": "Solid", "weather_suitable_for": "Cool,Cold"},
        {"name": "Red Floral Dress", "category": "dresses", "color": "red", "style": "elegant", "season": "summer", "price": 89.99, "image_url": "/static/images/red_floral_dress.png", "brand": "FashionHub", "material": "Silk", "rating": 4.6, "occasion": "party", "gender": "Women's", "fit_type": "Regular", "pattern": "Floral", "weather_suitable_for": "Hot,Warm"},
        {"name": "Black Dress Pants", "category": "bottoms", "color": "black", "style": "formal", "season": "all-season", "price": 79.99, "image_url": "/static/images/black_dress_pants.png", "brand": "OfficePro", "material": "Polyester", "rating": 4.6, "occasion": "work", "gender": "Unisex", "fit_type": "Tailored", "pattern": "Solid", "weather_suitable_for": "Warm,Cool"},
        {"name": "Pink Summer Blouse", "category": "tops", "color": "pink", "style": "elegant", "season": "summer", "price": 49.99, "image_url": "/static/images/pink_summer_blouse.png", "brand": "ChicStyle", "material": "Cotton", "rating": 4.4, "occasion": "casual", "gender": "Women's", "fit_type": "Regular", "pattern": "Solid", "weather_suitable_for": "Hot,Warm"},
        {"name": "Yellow Sundress", "category": "dresses", "color": "yellow", "style": "bohemian", "season": "summer", "price": 69.99, "image_url": "/static/images/yellow_sundress.png", "brand": "SunnyDays", "material": "Linen", "rating": 4.5, "occasion": "beach", "gender": "Women's", "fit_type": "Loose", "pattern": "Solid", "weather_suitable_for": "Hot,Warm"},
        {"name": "Blue Striped Polo", "category": "tops", "color": "blue", "style": "casual", "season": "spring", "price": 39.99, "image_url": "/static/images/blue_striped_polo.png", "brand": "SportCasual", "material": "Cotton", "rating": 4.4, "occasion": "casual", "gender": "Men's", "fit_type": "Regular", "pattern": "Striped", "weather_suitable_for": "Warm"},
        {"name": "Beige Cardigan", "category": "tops", "color": "beige", "style": "casual", "season": "fall", "price": 64.99, "image_url": "/static/images/beige_cardigan.png", "brand": "CozyKnits", "material": "Blend", "rating": 4.5, "occasion": "casual", "gender": "Unisex", "fit_type": "Oversized", "pattern": "Solid", "weather_suitable_for": "Cool"},
        {"name": "Blue Chino Pants", "category": "bottoms", "color": "blue", "style": "casual", "season": "spring", "price": 54.99, "image_url": "/static/images/blue_chino_pants.png", "brand": "SmartCasual", "material": "Cotton", "rating": 4.4, "occasion": "casual", "gender": "Men's", "fit_type": "Slim", "pattern": "Solid", "weather_suitable_for": "Warm"},
        {"name": "Green Puffer Jacket", "category": "outerwear", "color": "green", "style": "sporty", "season": "winter", "price": 139.99, "image_url": "/static/images/green_puffer_jacket.png", "brand": "WinterSport", "material": "Synthetic", "rating": 4.7, "occasion": "casual", "gender": "Unisex", "fit_type": "Regular", "pattern": "Solid", "weather_suitable_for": "Cool,Cold"}
    ]
    
    return items


def populate_database():
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("SELECT COUNT(*) as count FROM fashion_items")
    count = cursor.fetchone()['count']
    
    if count > 0:
        db.close()
        print(f"Database already populated with {count} items.")
        return
    
    sample_items = get_sample_dataset()
    items_added = 0
    
    for item in sample_items:
        try:
            cursor.execute('''
                INSERT INTO fashion_items 
                (name, category, color, style, season, price, image_url, brand, material, rating, occasion, gender, fit_type, pattern, weather_suitable_for)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                item['name'],
                item['category'],
                item['color'],
                item['style'],
                item['season'],
                item['price'],
                item['image_url'],
                item['brand'],
                item['material'],
                item['rating'],
                item['occasion'],
                item['gender'],
                item['fit_type'],
                item['pattern'],
                item['weather_suitable_for']
            ))
            items_added += 1
        except Exception as e:
            print(f"Error adding item {item['name']}: {e}")
            continue
    
    db.commit()
    db.close()
    
    print(f"Database successfully populated with {items_added} fashion items!")

def get_gemini_client():
    api_key = os.environ.get('GOOGLE_API_KEY')
    if not api_key:
        return None
    genai.configure(api_key=api_key)
    return True

def analyze_clothing_image(image_path: str, occasion: str = "casual", budget: str = "medium", style_pref: str = "modern"):
    has_api = get_gemini_client()
    
    if not has_api:
        return {
            'category': 'tops',
            'color': 'blue',
            'style': style_pref,
            'season': 'all-season',
            'occasion': occasion,
            'description': 'API key not configured. Please set GOOGLE_API_KEY.',
            'pattern': 'solid',
            'material': 'cotton',
            'formality': 'casual',
            'gender': 'Unisex',
            'fit_type': 'Regular',
            'neckline': 'Crew',
            'sleeve_type': 'Short sleeve',
            'length': 'Regular',
            'weather_suitable_for': 'Warm,Cool',
            'garment_details': 'Basic design',
            'brand': 'Generic'
        }
    
    try:
        image = Image.open(image_path)
        
        prompt = f"""Analyze this clothing item image and provide a comprehensive, detailed fashion analysis.
        
User preferences: Occasion: {occasion}, Budget: {budget}, Style: {style_pref}

Please provide analysis in JSON format with the following fields:

REQUIRED FIELDS:
- category: one of (tops, bottoms, dresses, outerwear, shoes, accessories)
- color: dominant color (black, white, blue, red, green, yellow, pink, gray, brown, beige, navy, burgundy, olive)
- style: fashion style (casual, formal, smart-casual, streetwear, bohemian, vintage, minimalist, athletic, elegant, sporty, modern)
- season: best season (spring, summer, fall, winter, all-season)
- occasion: suitable for (casual, work, party, formal, sport, beach, wedding, dinner, gym)
- description: detailed description of the item (2-3 sentences)
- pattern: pattern type (solid, striped, floral, geometric, print, checked, polka-dot, paisley, abstract)
- material: primary material (cotton, polyester, denim, silk, linen, wool, blend, leather, synthetic)
- brand: suggested brand name based on style and quality visible

ENHANCED ATTRIBUTES:
- gender: classify as (Men's, Women's, Unisex, Kids, Gender-Neutral) based on cut, style, and design features
- fit_type: fit classification (Regular, Slim, Oversized, Loose, Skinny, Relaxed, Tailored)
- neckline: neckline type (Crew, V-neck, Turtleneck, Collar, Henley, Scoop, Boat, Off-shoulder, Round, Square) - only for tops/dresses
- sleeve_type: sleeve configuration (Sleeveless, Short sleeve, 3/4 sleeve, Long sleeve, Cap sleeve, Bell sleeve, Raglan)
- length: length category (Full-length, Cropped, Midi, Mini, Tea-length, Ankle-length, Knee-length)
- weather_suitable_for: temperature suitability (Hot, Warm, Cool, Cold) - can be multiple comma-separated
- garment_details: specific features like "2 front pockets, button closure, collared" or "elastic waistband, drawstring"
- formality: formality level (casual, business-casual, formal, semi-formal)

ANALYSIS GUIDELINES:
- For gender: Analyze cut, shoulder width, waist placement, button placement, and style cues
- For weather: Hot=30°C+, Warm=20-30°C, Cool=10-20°C, Cold=<10°C
- Be specific about materials - look for texture, sheen, drape
- Identify all visible details like buttons, zippers, pockets, embellishments

Return ONLY valid JSON with all fields populated. Do not include markdown formatting."""

        model = genai.GenerativeModel('gemini-2.0-flash-exp')
        response = model.generate_content([prompt, image])
        
        result_text = response.text.strip()
        
        if result_text.startswith('```json'):
            result_text = result_text[7:]
        if result_text.endswith('```'):
            result_text = result_text[:-3]
        
        result_text = result_text.strip()
        
        analysis = json.loads(result_text)
        return analysis
        
    except Exception as e:
        print(f"Gemini API error: {e}")
        return {
            'category': 'tops',
            'color': 'blue',
            'style': style_pref,
            'season': 'all-season',
            'occasion': occasion,
            'description': f'Analysis unavailable: {str(e)}',
            'pattern': 'solid',
            'material': 'cotton',
            'formality': 'casual',
            'gender': 'Unisex',
            'fit_type': 'Regular',
            'neckline': 'Crew',
            'sleeve_type': 'Short sleeve',
            'length': 'Regular',
            'weather_suitable_for': 'Warm,Cool',
            'garment_details': 'Basic design',
            'brand': 'Generic'
        }

def generate_outfit_recommendations(item_analysis: dict, occasion: str, budget: str, style: str, limit: int = 5, weather: str = None, exclude_ids: list = None):
    db = get_db()
    cursor = db.cursor()
    
    category = item_analysis.get('category', 'tops')
    color = item_analysis.get('color', 'blue')
    item_style = item_analysis.get('style', 'modern')
    season = item_analysis.get('season', 'all-season')
    
    if exclude_ids is None:
        exclude_ids = []
    
    complementary_categories = {
        'tops': ['bottoms', 'shoes', 'accessories', 'outerwear'],
        'bottoms': ['tops', 'shoes', 'accessories', 'outerwear'],
        'dresses': ['shoes', 'accessories', 'outerwear'],
        'outerwear': ['tops', 'bottoms', 'shoes'],
        'shoes': ['tops', 'bottoms', 'accessories'],
        'accessories': ['tops', 'bottoms', 'dresses']
    }
    
    matching_categories = complementary_categories.get(category, ['tops', 'bottoms', 'shoes'])
    
    outfit_items = []
    
    for comp_category in matching_categories[:3]:
        if weather:
            query = '''
                SELECT * FROM fashion_items 
                WHERE category = ? 
                AND (style = ? OR style = ?)
                AND (season = ? OR season = 'all-season')
                AND (occasion = ? OR occasion = 'casual')
                AND (weather_suitable_for LIKE ? OR weather_suitable_for LIKE '%' || ? || '%')
                AND id NOT IN ({})
                ORDER BY rating DESC, RANDOM()
                LIMIT ?
            '''.format(','.join('?' * len(exclude_ids)) if exclude_ids else 'NULL')
            
            params = [comp_category, item_style, style, season, occasion, f'%{weather}%', weather]
            params.extend(exclude_ids)
            params.append(limit * 2)
        else:
            query = '''
                SELECT * FROM fashion_items 
                WHERE category = ? 
                AND (style = ? OR style = ?)
                AND (season = ? OR season = 'all-season')
                AND (occasion = ? OR occasion = 'casual')
                AND id NOT IN ({})
                ORDER BY rating DESC, RANDOM()
                LIMIT ?
            '''.format(','.join('?' * len(exclude_ids)) if exclude_ids else 'NULL')
            
            params = [comp_category, item_style, style, season, occasion]
            params.extend(exclude_ids)
            params.append(limit * 2)
        
        cursor.execute(query, params)
        items = [dict(row) for row in cursor.fetchall()]
        outfit_items.extend(items)
    
    db.close()
    
    return outfit_items[:limit * 2]

def extract_color_palette(image_path: str, num_colors: int = 5):
    try:
        img = cv2.imread(str(image_path))
        if img is None:
            raise ValueError("Could not read image")
        
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img = cv2.resize(img, (150, 150))
        
        pixels = img.reshape(-1, 3)
        pixels = np.float32(pixels)
        
        criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 100, 0.2)
        _, labels, palette = cv2.kmeans(pixels, num_colors, None, criteria, 10, cv2.KMEANS_RANDOM_CENTERS)
        
        palette = np.uint8(palette)
        
        colors = [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in palette]
        
        return colors
    except Exception as e:
        print(f"Color extraction error: {e}")
        return ['#000000', '#FFFFFF', '#808080', '#FF0000', '#0000FF']

@app.route('/')
def index():
    return app.send_static_file('index.html')

@app.route('/upload', methods=['POST'])
def upload_image():
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    
    file = request.files['image']
    
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    if not allowed_file(file.filename):
        return jsonify({'error': 'Invalid file type. Allowed: png, jpg, jpeg, webp'}), 400
    
    try:
        occasion = request.form.get('occasion', 'casual')
        budget = request.form.get('budget', 'medium')
        style = request.form.get('style', 'modern')
        weather = request.form.get('weather', None)
        
        filename = f"{uuid.uuid4().hex}.jpg"
        filepath = UPLOAD_FOLDER / filename
        
        image = Image.open(file.stream)
        
        if image.mode in ('RGBA', 'P'):
            image = image.convert('RGB')
        
        max_size = (1024, 1024)
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
        
        image.save(filepath, 'JPEG', quality=85)
        
        session_id = session.get('session_id', str(uuid.uuid4()))
        session['session_id'] = session_id
        
        if 'used_item_ids' not in session:
            session['used_item_ids'] = []
        
        socketio.emit('processing_status', {
            'status': 'analyzing',
            'message': 'Analyzing clothing item with Gemini AI...',
            'session_id': session_id
        })
        
        analysis = analyze_clothing_image(str(filepath), occasion, budget, style)
        
        socketio.emit('processing_status', {
            'status': 'extracting_colors',
            'message': 'Extracting color palette...',
            'session_id': session_id
        })
        
        color_palette = extract_color_palette(str(filepath))
        
        socketio.emit('processing_status', {
            'status': 'generating_outfits',
            'message': 'Generating outfit recommendations...',
            'session_id': session_id
        })
        
        recommendations = generate_outfit_recommendations(
            analysis, occasion, budget, style, 
            weather=weather, 
            exclude_ids=session.get('used_item_ids', [])
        )
        
        for item in recommendations:
            if item['id'] not in session['used_item_ids']:
                session['used_item_ids'].append(item['id'])
        
        session.modified = True
        
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            INSERT INTO user_analytics (session_id, upload_count, favorite_style, favorite_color, total_outfits_created)
            VALUES (?, 1, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                upload_count = upload_count + 1,
                total_outfits_created = total_outfits_created + ?
        ''', (session_id, style, analysis.get('color', 'blue'), len(recommendations), len(recommendations)))
        db.commit()
        db.close()
        
        socketio.emit('processing_status', {
            'status': 'complete',
            'message': 'Analysis complete!',
            'session_id': session_id
        })
        
        return jsonify({
            'success': True,
            'analysis': analysis,
            'color_palette': color_palette,
            'recommendations': recommendations,
            'image_path': filename,
            'weather_filter': weather
        })
        
    except ValidationError as e:
        return jsonify({'error': 'Validation error', 'details': e.errors()}), 400
    except Exception as e:
        print(f"Upload error: {e}")
        return jsonify({'error': f'Upload failed: {str(e)}'}), 500

@app.route('/api/complete-look', methods=['POST'])
def complete_look():
    try:
        data = request.json
        item_id = data.get('item_id')
        occasion = data.get('occasion', 'casual')
        budget = data.get('budget', 'medium')
        style = data.get('style', 'modern')
        weather = data.get('weather', None)
        num_combinations = data.get('num_combinations', 5)
        
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM fashion_items WHERE id = ?", (item_id,))
        item = cursor.fetchone()
        
        if not item:
            return jsonify({'error': 'Item not found'}), 404
        
        item_dict = dict(item)
        
        analysis = {
            'category': item_dict['category'],
            'color': item_dict['color'],
            'style': item_dict['style'],
            'season': item_dict['season'],
            'occasion': item_dict.get('occasion', 'casual'),
            'weather_suitable_for': item_dict.get('weather_suitable_for', 'Warm,Cool')
        }
        
        if 'used_item_ids' not in session:
            session['used_item_ids'] = []
        
        outfit_combinations = []
        
        for i in range(num_combinations):
            recommendations = generate_outfit_recommendations(
                analysis, occasion, budget, style, 
                limit=4, 
                weather=weather,
                exclude_ids=session.get('used_item_ids', [])
            )
            
            if recommendations:
                combination = {
                    'id': i + 1,
                    'items': recommendations[:3],
                    'total_price': sum(item['price'] for item in recommendations[:3]),
                    'weather_suitable': weather if weather else 'All',
                    'occasion': occasion
                }
                outfit_combinations.append(combination)
                
                for rec_item in recommendations[:3]:
                    if rec_item['id'] not in session['used_item_ids']:
                        session['used_item_ids'].append(rec_item['id'])
        
        session.modified = True
        db.close()
        
        return jsonify({
            'success': True,
            'base_item': item_dict,
            'outfit_combinations': outfit_combinations,
            'weather_filter': weather
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/swap-combination', methods=['POST'])
def swap_combination():
    try:
        data = request.json
        item_id = data.get('item_id')
        occasion = data.get('occasion', 'casual')
        budget = data.get('budget', 'medium')
        style = data.get('style', 'modern')
        weather = data.get('weather', None)
        
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM fashion_items WHERE id = ?", (item_id,))
        item = cursor.fetchone()
        
        if not item:
            return jsonify({'error': 'Item not found'}), 404
        
        item_dict = dict(item)
        
        analysis = {
            'category': item_dict['category'],
            'color': item_dict['color'],
            'style': item_dict['style'],
            'season': item_dict['season'],
            'occasion': item_dict.get('occasion', 'casual'),
            'weather_suitable_for': item_dict.get('weather_suitable_for', 'Warm,Cool')
        }
        
        if 'used_item_ids' not in session:
            session['used_item_ids'] = []
        
        recommendations = generate_outfit_recommendations(
            analysis, occasion, budget, style, 
            limit=4, 
            weather=weather,
            exclude_ids=session.get('used_item_ids', [])
        )
        
        new_combination = {
            'items': recommendations[:3],
            'total_price': sum(item['price'] for item in recommendations[:3]),
            'weather_suitable': weather if weather else 'All',
            'occasion': occasion
        }
        
        for rec_item in recommendations[:3]:
            if rec_item['id'] not in session['used_item_ids']:
                session['used_item_ids'].append(rec_item['id'])
        
        session.modified = True
        db.close()
        
        return jsonify({
            'success': True,
            'new_combination': new_combination,
            'weather_filter': weather
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/share-session', methods=['POST'])
def share_session():
    try:
        data = ShareSessionRequest(**request.json)
        
        session_id = hashlib.md5(data.session_name.encode()).hexdigest()[:12]
        
        session['shared_session_id'] = session_id
        session['user_name'] = data.user_name
        
        return jsonify({
            'success': True,
            'session_id': session_id,
            'join_url': f"/shared/{session_id}"
        })
        
    except ValidationError as e:
        return jsonify({'error': 'Validation error', 'details': e.errors()}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/export', methods=['POST'])
def export_outfit():
    try:
        data = ExportRequest(**request.json)
        
        db = get_db()
        cursor = db.cursor()
        
        items = []
        for item_id in data.outfit_ids:
            cursor.execute("SELECT * FROM fashion_items WHERE id = ?", (item_id,))
            item = cursor.fetchone()
            if item:
                items.append(dict(item))
        
        db.close()
        
        if not items:
            return jsonify({'error': 'No items found'}), 404
        
        if data.format == 'pdf':
            output = io.BytesIO()
            c = canvas.Canvas(output, pagesize=letter)
            
            c.setFont("Helvetica-Bold", 24)
            c.drawString(50, 750, "Your Fashion Outfit")
            
            y_position = 700
            for idx, item in enumerate(items):
                c.setFont("Helvetica", 12)
                c.drawString(50, y_position, f"{idx + 1}. {item['name']}")
                c.drawString(70, y_position - 15, f"   Category: {item['category']}, Color: {item['color']}")
                c.drawString(70, y_position - 30, f"   Price: ${item['price']}, Style: {item['style']}")
                y_position -= 60
                
                if y_position < 100:
                    c.showPage()
                    y_position = 750
            
            c.save()
            output.seek(0)
            
            return send_file(output, mimetype='application/pdf', as_attachment=True, download_name='outfit.pdf')
        
        else:
            return jsonify({
                'success': True,
                'items': items,
                'share_text': f"Check out my outfit: {len(items)} items curated with AI!"
            })
        
    except ValidationError as e:
        return jsonify({'error': 'Validation error', 'details': e.errors()}), 400
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/search', methods=['POST'])
def search_items():
    try:
        data = request.json
        category = data.get('category')
        color = data.get('color')
        limit = data.get('limit', 50)
        
        db = get_db()
        cursor = db.cursor()
        
        if category and color:
            query = '''
                SELECT * FROM fashion_items 
                WHERE category = ? AND color = ?
                ORDER BY rating DESC, price ASC
                LIMIT ?
            '''
            cursor.execute(query, (category, color, limit))
        elif category:
            query = '''
                SELECT * FROM fashion_items 
                WHERE category = ?
                ORDER BY rating DESC, price ASC
                LIMIT ?
            '''
            cursor.execute(query, (category, limit))
        elif color:
            query = '''
                SELECT * FROM fashion_items 
                WHERE color = ?
                ORDER BY rating DESC, price ASC
                LIMIT ?
            '''
            cursor.execute(query, (color, limit))
        else:
            query = '''
                SELECT * FROM fashion_items 
                ORDER BY rating DESC, RANDOM()
                LIMIT ?
            '''
            cursor.execute(query, (limit,))
        
        items = [dict(row) for row in cursor.fetchall()]
        db.close()
        
        return jsonify({
            'success': True,
            'items': items,
            'count': len(items)
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/analytics', methods=['GET'])
def get_analytics():
    session_id = session.get('session_id', 'unknown')
    
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("SELECT * FROM user_analytics WHERE session_id = ?", (session_id,))
    analytics = cursor.fetchone()
    
    if analytics:
        analytics_dict = dict(analytics)
    else:
        analytics_dict = {
            'upload_count': 0,
            'favorite_style': 'modern',
            'favorite_color': 'blue',
            'total_outfits_created': 0
        }
    
    cursor.execute("SELECT category, COUNT(*) as count FROM fashion_items GROUP BY category")
    category_stats = [dict(row) for row in cursor.fetchall()]
    
    db.close()
    
    return jsonify({
        'success': True,
        'user_stats': analytics_dict,
        'database_stats': category_stats
    })

@socketio.on('connect')
def handle_connect():
    print('Client connected')
    emit('connection_response', {'status': 'connected'})

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

@socketio.on('join_shared_session')
def handle_join_session(data):
    room = data.get('session_id')
    username = data.get('username', 'Anonymous')
    
    join_room(room)
    emit('user_joined', {'username': username, 'session_id': room}, to=room)

@socketio.on('leave_shared_session')
def handle_leave_session(data):
    room = data.get('session_id')
    username = data.get('username', 'Anonymous')
    
    leave_room(room)
    emit('user_left', {'username': username, 'session_id': room}, to=room)

@socketio.on('outfit_update')
def handle_outfit_update(data):
    room = data.get('session_id')
    emit('outfit_changed', data, to=room, include_self=False)

init_db()
populate_database()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    socketio.run(app, host='0.0.0.0', port=port, debug=False)
