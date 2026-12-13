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
    Endpoint to retrieve a list of events (Public)
    ---
    tags:
      - Events
    parameters:
      - name: search
        in: query
        required: false
        type: string
        description: Keyword to search event titles
        example: concert
    responses:
      200:
        description: Successfully retrieved list of events
    """

    # Get all events with 'published' status
    query = Event.query.filter_by(status='published')

    # Simple search feature by title
    search = request.args.get('search')
    if search:
        query = query.filter(Event.title.ilike(f'%{search}%'))

    events = query.order_by(Event.starts_at.asc()).all()

    result = []
    for event in events:
        # Count registrations with 'confirmed' status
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
    """
    Endpoint to view details of a single event
    ---
    tags:
      - Events
    parameters:
      - name: event_id
        in: path
        required: true
        type: integer
        example: 1
    responses:
      200:
        description: Successfully retrieved event details
      404:
        description: Event not found
    """

    event = Event.query.get(event_id)
    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event not found"}), 404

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
    """
    Endpoint to create a new event
    ---
    tags:
      - Events
    security:
      - Bearer: []
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: CreateEventSchema
          required:
            - title
            - starts_at
            - ends_at
            - capacity
          properties:
            title:
              type: string
              example: Rock Concert
            description:
              type: string
              example: Annual music concert
            location:
              type: string
              example: Gelora Bung Karno Jakarta
            starts_at: 
              type: string
              example: "2026-01-15T19:00:00"
            ends_at:
              type: string
              example: "2026-01-15T22:00:00"
            capacity:
              type: integer
              example: 100
            price:
              type: number
              example: 500000
    responses:
      201:
        description: Event created successfully
      400:
        description: Input validation failed
    """

    data = request.get_json()
    current_user_id = int(get_jwt_identity())

    if not data or not data.get('title') or not data.get('starts_at') or not data.get('ends_at') or not data.get('capacity'):
        return jsonify({"status": "error", "message": "Title, starts_at, ends_at, and capacity are required"}), 400

    try:
        # Parse date strings into Python datetime objects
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
            "message": "Event created successfully",
            "data": {"event_id": new_event.id}
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Failed to create event: {str(e)}"}), 500

# ==========================================
# 4. GET MY EVENTS (Protected)
# ==========================================
@events_bp.route('/mine', methods=['GET'])
@jwt_required()
def get_my_events():
    """
    Endpoint to view events created by the logged-in user
    ---
    tags:
      - Events
    security:
      - Bearer: []
    responses:
      200:
        description: Successfully retrieved user's events
    """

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
    """
    Endpoint to edit an event (Organizer Only)
    ---
    tags:
      - Events
    security:
      - Bearer: []
    parameters:
      - name: event_id
        in: path
        required: true
        type: integer
      - name: body
        in: body
        required: true
        schema:
          properties:
            title:
              type: string
            capacity:
              type: integer
    responses:
      200:
        description: Event updated successfully
      403:
        description: Access denied (Not the organizer of this event)
      404:
        description: Event not found
    """

    event = Event.query.get(event_id)
    current_user_id = int(get_jwt_identity())

    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event not found"}), 404

    # CHECK OWNERSHIP (403 FORBIDDEN)
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "You are not the organizer of this event"}), 403

    data = request.get_json()

    try:
        if 'title' in data: event.title = data['title']
        if 'description' in data: event.description = data['description']
        if 'location' in data: event.location = data['location']
        if 'capacity' in data: event.capacity = int(data['capacity'])
        if 'price' in data: event.price = float(data['price'])

        db.session.commit()
        return jsonify({"status": "success", "message": "Event updated successfully"}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": f"Failed to update: {str(e)}"}), 500

# ==========================================
# 6. DELETE EVENT - SOFT DELETE (Protected + Ownership)
# ==========================================
@events_bp.route('/<int:event_id>', methods=['DELETE'])
@jwt_required()
def delete_event(event_id):
    """
    Endpoint to cancel an event (Soft Delete, Organizer Only)
    ---
    tags:
      - Events
    security:
      - Bearer: []
    parameters:
      - name: event_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Event cancelled successfully
      403:
        description: Access denied (Not the organizer of this event)
      404:
        description: Event not found
    """

    event = Event.query.get(event_id)
    current_user_id = int(get_jwt_identity())

    if not event or event.status == 'cancelled':
        return jsonify({"status": "error", "message": "Event not found"}), 404

    # CHECK OWNERSHIP (403 FORBIDDEN)
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "You are not the organizer of this event"}), 403

    try:
        # SOFT DELETE: Change status, do not delete data
        event.status = 'cancelled'
        db.session.commit()
        return jsonify({"status": "success", "message": "Event cancelled successfully"}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Failed to cancel event"}), 500