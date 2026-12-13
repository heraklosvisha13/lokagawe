from flask import Blueprint, request, jsonify
from app.models import db
from app.models.event import Event
from app.models.registration import Registration
from flask_jwt_extended import jwt_required, get_jwt_identity
from datetime import datetime, timezone
import secrets

registrations_bp = Blueprint('registrations', __name__)

# ==========================================
# 1. REGISTER TO EVENT (Protected + Atomic!)
# ==========================================
@registrations_bp.route('/events/<int:event_id>/register', methods=['POST'])
@jwt_required()
def register_event(event_id):
    """
    Endpoint to register for an event (Atomic Capacity Check)
    ---
    tags:
      - Registrations
    security:
      - Bearer: []
    parameters:
      - name: event_id
        in: path
        required: true
        type: integer
        example: 1
    responses:
      201:
        description: Successfully registered, returns ticket_code
      400:
        description: Cannot register for your own event
      409:
        description: Event is full or you are already registered
    """

    current_user_id = int(get_jwt_identity())
    
    # START ATOMIC TRANSACTION: Lock this event row
    # This prevents 2 people from registering simultaneously for the last slot
    event = Event.query.filter_by(id=event_id, status='published').with_for_update().first()

    if not event:
        return jsonify({"status": "error", "message": "Event not found or has been cancelled"}), 404

    # Validation: Cannot register for your own event
    if event.organizer_id == current_user_id:
        return jsonify({"status": "error", "message": "You cannot register for your own event"}), 400

    # Validation: Check if already registered
    existing_reg = Registration.query.filter_by(event_id=event.id, user_id=current_user_id).first()
    if existing_reg:
        if existing_reg.status == 'cancelled':
            # If previously cancelled, allow re-registration by updating status
            existing_reg.status = 'confirmed'
            existing_reg.registered_at = datetime.now(timezone.utc)
            db.session.commit()
            return jsonify({"status": "success", "message": "Successfully re-registered"}), 200
        return jsonify({"status": "error", "message": "You are already registered for this event"}), 409

    # Validation: Check capacity (Count those with 'confirmed' or 'checked_in' status)
    registered_count = Registration.query.filter(
        Registration.event_id == event.id, 
        Registration.status.in_(['confirmed', 'checked_in'])
    ).count()

    if registered_count >= event.capacity:
        return jsonify({"status": "error", "message": "Sorry, the event is full"}), 409

    # Generate unique ticket code (e.g., LOKA-A1B2C3)
    ticket_code = f"LOKA-{secrets.token_hex(3).upper()}"

    try:
        new_reg = Registration(
            event_id=event.id,
            user_id=current_user_id,
            ticket_code=ticket_code,
            status='confirmed'
        )
        db.session.add(new_reg)
        db.session.commit() # Transaction complete, lock released

        return jsonify({
            "status": "success",
            "message": "Successfully registered for the event",
            "data": {
                "registration": {
                    "id": new_reg.id,
                    "ticket_code": new_reg.ticket_code,
                    "event_title": event.title
                }
            }
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"status": "error", "message": "A system error occurred"}), 500

# ==========================================
# 2. GET MY TICKETS (Protected)
# ==========================================
@registrations_bp.route('/registrations/mine', methods=['GET'])
@jwt_required()
def get_my_tickets():
    """
    Endpoint to view the logged-in user's event tickets
    ---
    tags:
      - Registrations
    security:
      - Bearer: []
    responses:
      200:
        description: Successfully retrieved user's tickets
    """

    current_user_id = int(get_jwt_identity())
    regs = Registration.query.filter_by(user_id=current_user_id).order_by(Registration.registered_at.desc()).all()

    result = []
    for reg in regs:
        result.append({
            "id": reg.id,
            "ticket_code": reg.ticket_code,
            "status": reg.status,
            "event": {
                "id": reg.event.id,
                "title": reg.event.title,
                "starts_at": reg.event.starts_at.isoformat(),
                "location": reg.event.location,
                "status": reg.event.status # Useful if the event was cancelled by the organizer
            }
        })
    return jsonify({"status": "success", "data": {"tickets": result}}), 200

# ==========================================
# 3. CANCEL REGISTRATION (Protected)
# ==========================================
@registrations_bp.route('/registrations/<int:reg_id>', methods=['DELETE'])
@jwt_required()
def cancel_registration(reg_id):
    """
    Endpoint to cancel an event registration
    ---
    tags:
      - Registrations
    security:
      - Bearer: []
    parameters:
      - name: reg_id
        in: path
        required: true
        type: integer
        example: 1
    responses:
      200:
        description: Registration cancelled successfully
      400:
        description: Cannot cancel if already checked-in
      403:
        description: Access denied (Not the ticket owner)
    """

    current_user_id = int(get_jwt_identity())
    reg = Registration.query.get(reg_id)

    if not reg:
        return jsonify({"status": "error", "message": "Ticket not found"}), 404
        
    if reg.user_id != current_user_id:
        return jsonify({"status": "error", "message": "You are not authorized to cancel this ticket"}), 403

    if reg.status == 'checked_in':
        return jsonify({"status": "error", "message": "Cannot cancel, you have already checked in"}), 400

    try:
        reg.status = 'cancelled'
        db.session.commit()
        return jsonify({"status": "success", "message": "Registration cancelled"}), 200
    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Failed to cancel"}), 500

# ==========================================
# 4. GET EVENT ATTENDEES (Protected - Organizer Only)
# ==========================================
@registrations_bp.route('/events/<int:event_id>/registrations', methods=['GET'])
@jwt_required()
def get_event_attendees(event_id):
    """
    Endpoint to view the event attendee list (Organizer Only)
    ---
    tags:
      - Registrations
    security:
      - Bearer: []
    parameters:
      - name: event_id
        in: path
        required: true
        type: integer
    responses:
      200:
        description: Successfully retrieved attendee list
      403:
        description: Access denied (Not the organizer of this event)
    """

    current_user_id = int(get_jwt_identity())
    event = Event.query.get(event_id)

    if not event:
        return jsonify({"status": "error", "message": "Event not found"}), 404

    # Only the organizer can view the attendee list
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Access denied. You are not the organizer of this event"}), 403

    regs = Registration.query.filter_by(event_id=event.id).all()
    
    result = []
    for reg in regs:
        result.append({
            "id": reg.id,
            "ticket_code": reg.ticket_code,
            "status": reg.status,
            "attendee": {
                "full_name": reg.attendee.full_name,
                "username": reg.attendee.username
            },
            "checked_in_at": reg.checked_in_at.isoformat() if reg.checked_in_at else None
        })

    return jsonify({"status": "success", "data": {"attendees": result}}), 200

# ==========================================
# 5. CHECK-IN VIA TICKET CODE (Protected - Organizer Only)
# ==========================================
@registrations_bp.route('/registrations/checkin', methods=['POST'])
@jwt_required()
def checkin_attendee():
    """
    Endpoint to check-in an attendee using a ticket code (Organizer Only)
    ---
    tags:
      - Registrations
    security:
      - Bearer: []
    parameters:
      - name: body
        in: body
        required: true
        schema:
          id: CheckinSchema
          required:
            - ticket_code
          properties:
            ticket_code:
              type: string
              example: LOKA-A1B2C3
    responses:
      200:
        description: Check-in successful
      400:
        description: Ticket already used or cancelled
      404:
        description: Ticket not found
    """
    
    current_user_id = int(get_jwt_identity())
    data = request.get_json()

    if not data or not data.get('ticket_code'):
        return jsonify({"status": "error", "message": "Ticket code is required"}), 400

    reg = Registration.query.filter_by(ticket_code=data['ticket_code']).first()

    if not reg:
        return jsonify({"status": "error", "message": "Invalid or unreadable ticket code"}), 404

    # Ensure the person performing the check-in is the organizer of that event
    if reg.event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Only the organizer of this event can perform check-in"}), 403

    if reg.status == 'checked_in':
        return jsonify({"status": "error", "message": "Ticket has already been used (already checked in)"}), 400
        
    if reg.status == 'cancelled':
        return jsonify({"status": "error", "message": "Ticket has been cancelled"}), 400

    try:
        reg.status = 'checked_in'
        reg.checked_in_at = datetime.now(timezone.utc)
        db.session.commit()
        return jsonify({
            "status": "success", 
            "message": f"Check-in successful for {reg.attendee.full_name}"
        }), 200
    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Failed to perform check-in"}), 500