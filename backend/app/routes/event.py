from flask import Blueprint, request, jsonify
from app.models import db
from app.models.event import Event
from app.models.registration import Registration
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime

events_bp = Blueprint('events', __name__)

# ==========================================
# 1. GET ALL EVENTS (Public)
# ==========================================
@events_bp.route('/', methods=['GET'])
def get_events():

    """
    Endpoint untuk menampilkan daftar events (Public)
    ---
    tags:
      - Events
    parameters:
      - name: search
        in: query
        required: false
        type: string
        description: Kata kunci untuk mencari judul event
        example: konser
    responses:
      200:
        description: Berhasil menampilkan daftar events
    """

    # Ambil semua event yang statusnya 'published'
    query = Event.query.filter_by(status='published')

    # Fitur Search sederhana berdasarkan judul
    search = request.args.get('search')
    if search:
        query = query.filter(Event.title.ilike(f'%{search}%'))

    events = query.order_by(Event.starts_at.asc()).all()

    result = []
    for event in events:
        # Hitung jumlah pendaftar yang statusnya 'confirmed'
        registered_count = Registration.query.filter_by(event_id=event.id, status='confirmed').count()
        
        result.append({
            "id": event.id,
            "title": event.title,
            "location": event.location,
            "starts_at": event.starts_at.isoformat(),
            "capacity": event.capacity,
            "price": float(event.price),
            "registered_count": registered_count,
            "is_full": registered_count >= event.capacity,
            "organizer": event.organizer.username
        })

    return jsonify({
        "status": "success",
        "data": {"events": result}
    }), 200

# ==========================================
# 2. GET EVENT DETAIL (Public)
# ==========================================
@events_bp.route('/<int:event_id>', methods=['GET'])
def get_event_detail(event_id):
    event = Event.query.get(event_id)
    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event tidak ditemukan"}), 404

    registered_count = Registration.query.filter_by(event_id=event.id, status='confirmed').count()

    return jsonify({
        "status": "success",
        "data": {
            "event": {
                "id": event.id,
                "title": event.title,
                "description": event.description,
                "location": event.location,
                "starts_at": event.starts_at.isoformat(),
                "ends_at": event.ends_at.isoformat(),
                "capacity": event.capacity,
                "price": float(event.price),
                "registered_count": registered_count,
                "is_full": registered_count >= event.capacity,
                "organizer_id": event.organizer_id
            }
        }
    }), 200

# ==========================================
# 3. CREATE EVENT (Protected)
# ==========================================
@events_bp.route('/', methods=['POST'])
@jwt_required()
def create_event():
    data = request.get_json()
    current_user_id = int(get_jwt_identity())

    if not data or not data.get('title') or not data.get('starts_at') or not data.get('ends_at') or not data.get('capacity'):
        return jsonify({"status": "error", "message": "Title, starts_at, ends_at, dan capacity wajib diisi"}), 400

    try:
        # Parse string tanggal menjadi objek datetime Python
        starts_at = datetime.fromisoformat(data['starts_at'].replace('Z', '+00:00'))
        ends_at = datetime.fromisoformat(data['ends_at'].replace('Z', '+00:00'))

        new_event = Event(
            organizer_id=current_user_id,
            title=data['title'],
            description=data.get('description', ''),
            location=data.get('location', ''),
            starts_at=starts_at,
            ends_at=ends_at,
            capacity=int(data['capacity']),
            price=float(data.get('price', 0))
        )

        db.session.add(new_event)
        db.session.commit()

        return jsonify({
            "status": "success",
            "message": "Event berhasil dibuat",
            "data": {"event_id": new_event.id}
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Gagal membuat event: {str(e)}"}), 500

# ==========================================
# 4. GET MY EVENTS (Protected)
# ==========================================
@events_bp.route('/mine', methods=['GET'])
@jwt_required()
def get_my_events():
    current_user_id = int(get_jwt_identity())
    events = Event.query.filter_by(organizer_id=current_user_id).all()
    
    result = [{"id": e.id, "title": e.title, "status": e.status} for e in events]
    return jsonify({"status": "success", "data": {"events": result}}), 200

# ==========================================
# 5. UPDATE EVENT (Protected + Ownership)
# ==========================================
@events_bp.route('/<int:event_id>', methods=['PUT'])
@jwt_required()
def update_event(event_id):
    event = Event.query.get(event_id)
    current_user_id = int(get_jwt_identity())

    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event tidak ditemukan"}), 404

    # CEK KEPEMILIKAN (403 FORBIDDEN)
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Anda bukan organizer event ini"}), 403

    data = request.get_json()

    try:
        if 'title' in data: event.title = data['title']
        if 'description' in data: event.description = data['description']
        if 'location' in data: event.location = data['location']
        if 'capacity' in data: event.capacity = int(data['capacity'])
        if 'price' in data: event.price = float(data['price'])

        db.session.commit()
        return jsonify({"status": "success", "message": "Event berhasil diupdate"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Gagal update: {str(e)}"}), 500

# ==========================================
# 6. DELETE EVENT - SOFT DELETE (Protected + Ownership)
# ==========================================
@events_bp.route('/<int:event_id>', methods=['DELETE'])
@jwt_required()
def delete_event(event_id):
    event = Event.query.get(event_id)
    current_user_id = int(get_jwt_identity())

    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event tidak ditemukan"}), 404

    # CEK KEPEMILIKAN (403 FORBIDDEN)
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Anda bukan organizer event ini"}), 403

    try:
        # SOFT DELETE: Ubah status, jangan hapus data
        event.status = 'cancelled'
        db.session.commit()
        return jsonify({"status": "success", "message": "Event berhasil dibatalkan"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Gagal membatalkan event"}), 500