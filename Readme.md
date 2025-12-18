# Fashion AI Outfit Generator

## Overview

A real-time AI-powered fashion outfit generator that analyzes clothing items and provides instant style recommendations. The application uses Google's Gemini API for image analysis and outfit matching, with a collaborative wardrobe feature allowing multiple users to create outfits together in real-time.

The system processes uploaded clothing images, extracts style attributes (color, pattern, category), and suggests complementary items from a pre-populated database of fashion pieces. Users can filter recommendations by occasion, budget, and style preferences, with results appearing instantly as images are processed.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Frontend Architecture

**Progressive Web App (PWA)**: Installable, offline-capable application using service workers for caching static assets and providing app-like experience on mobile and desktop devices.

**Single Page Application**: HTML/CSS/JavaScript frontend with dynamic section switching, no page reloads. Uses vanilla JavaScript with Socket.IO client for real-time updates.

**UI Design System**: Dark theme with glassmorphism effects (semi-transparent panels with backdrop blur), responsive layout adapting to mobile/tablet/desktop viewports.

**Real-time Communication**: Socket.IO WebSocket client maintains persistent connection to backend for live processing updates, collaborative session synchronization, and instant outfit recommendations.

### Backend Architecture

**Flask Web Framework**: Python-based REST API server handling HTTP requests for uploads, outfit generation, and data retrieval. Session management for user state.

**WebSocket Server**: Flask-SocketIO integration for bidirectional real-time communication, supporting features like:
- Live processing status updates during image analysis
- Multi-user collaborative wardrobe sessions with room-based messaging
- Instant outfit change notifications to all session participants

**Image Processing Pipeline**: 
- PIL (Pillow) for image validation, format conversion, and manipulation
- OpenCV (cv2) for advanced color palette extraction and visual analysis
- Secure file upload handling with extension validation and size limits (16MB max)

**Request Validation**: Pydantic models for schema validation on upload requests (occasion, budget, style filters) and outfit generation requests, ensuring type safety and data integrity.

### Data Storage

**SQLite3 Database**: Lightweight embedded relational database storing:
- Fashion item catalog (50 manually curated sample items)
- Item metadata (style, color, category, price range, occasion suitability)
- Placeholder image URLs (via.placeholder.com) for product visuals - each URL is unique
- User-generated outfits and favorites
- Collaborative session data

**File System Storage**: Uploaded user images stored in `uploads/` directory with unique identifiers, referenced by database records.

**Session Storage**: Flask sessions for maintaining user state, outfit history, and active collaboration sessions.

### Search & Filtering

**/api/search Endpoint**: REST API endpoint for searching and filtering wardrobe items:
- Filters by category and/or color
- Returns top results ordered by rating (highest first) and price (lowest first)
- Configurable result limit (default: 5 items, max: 50 items)
- Used by the Virtual Wardrobe to display all catalog items

### AI Integration

**Google Gemini API**: Primary AI engine using the standard `google-generativeai` Python library for:
- **Multimodal Analysis**: Processing uploaded clothing images to identify style attributes, colors, patterns, and category
- **Outfit Recommendations**: Generating complementary item suggestions based on analyzed attributes and user preferences
- **Style Matching**: Scoring compatibility between items for cohesive outfit creation

**Model Configuration**: Uses `gemini-2.5-flash` model for fast, real-time inference with environment variable (`GOOGLE_API_KEY`) for API authentication. Includes fallback handling for missing credentials.

**Prompt Engineering**: Structured prompts guide Gemini to return parseable responses about clothing attributes, style compatibility, and outfit suggestions tailored to occasion/budget/style filters.

### Document Generation

**PDF Export**: ReportLab library generates shareable PDF documents containing outfit visualizations, item details, and styling suggestions for user downloads.

**Image Export**: PIL-based image compositing creates visual outfit boards combining multiple items into single exportable images.

## External Dependencies

### AI Services
- **Google Gemini API** (`google-generativeai`): Multimodal AI for image analysis and outfit recommendations, configured via `GOOGLE_API_KEY` environment variable

### Python Libraries
- **Flask**: Web framework for HTTP routing and request handling
- **Flask-CORS**: Cross-origin resource sharing for frontend-backend communication
- **Flask-SocketIO**: WebSocket support for real-time bidirectional updates
- **Pydantic**: Runtime data validation and schema enforcement
- **PIL (Pillow)**: Image processing, validation, and manipulation
- **OpenCV (cv2)**: Computer vision operations for color extraction and visual analysis
- **NumPy**: Numerical operations supporting image processing workflows
- **ReportLab**: PDF generation for outfit exports
- **python-dotenv**: Environment variable management for API keys and configuration

### Frontend Libraries
- **Socket.IO Client**: JavaScript WebSocket client for real-time server communication

### Infrastructure
- **SQLite3**: Embedded SQL database (no external server required)
- **File System**: Local storage for uploaded images and static assets

### Configuration Requirements
- `GOOGLE_API_KEY`: Required environment variable for Gemini API access
- `SESSION_SECRET`: Flask session encryption key (auto-generated fallback)
- Max upload size: 16MB per image
- Supported formats: PNG, JPG, JPEG, WebP