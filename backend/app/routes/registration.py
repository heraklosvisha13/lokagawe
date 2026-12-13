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
    current_user_id = int(get_jwt_identity())
    
    # MULAI TRANSAKSI ATOMIC: Lock baris event ini
    # Ini mencegah 2 orang mendaftar bersamaan di sisa slot terakhir
    event = Event.query.filter_by(id=event_id, status='published').with_for_update().first()

    if not event:
        return jsonify({"status": "error", "message": "Event tidak ditemukan atau sudah dibatalkan"}), 404

    # Validasi: Tidak boleh daftar event sendiri
    if event.organizer_id == current_user_id:
        return jsonify({"status": "error", "message": "Anda tidak bisa mendaftar ke event milik sendiri"}), 400

    # Validasi: Cek apakah sudah pernah daftar
    existing_reg = Registration.query.filter_by(event_id=event.id, user_id=current_user_id).first()
    if existing_reg:
        if existing_reg.status == 'cancelled':
            # Jika sebelumnya batal, izinkan daftar lagi dengan update status
            existing_reg.status = 'confirmed'
            existing_reg.registered_at = datetime.now(timezone.utc)
            db.session.commit()
            return jsonify({"status": "success", "message": "Berhasil mendaftar kembali"}), 200
        return jsonify({"status": "error", "message": "Anda sudah terdaftar di event ini"}), 409

    # Validasi: Cek kapasitas (Dihitung dari yang statusnya 'confirmed' atau 'checked_in')
    registered_count = Registration.query.filter(
        Registration.event_id == event.id, 
        Registration.status.in_(['confirmed', 'checked_in'])
    ).count()

    if registered_count >= event.capacity:
        return jsonify({"status": "error", "message": "Maaf, event sudah penuh"}), 409

    # Generate kode tiket unik (contoh: LOKA-A1B2C3)
    ticket_code = f"LOKA-{secrets.token_hex(3).upper()}"

    try:
        new_reg = Registration(
            event_id=event.id,
            user_id=current_user_id,
            ticket_code=ticket_code,
            status='confirmed'
        )
        db.session.add(new_reg)
        db.session.commit() # Transaksi selesai, lock dilepas

        return jsonify({
            "status": "success",
            "message": "Berhasil mendaftar event",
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
        return jsonify({"status": "error", "message": "Terjadi kesalahan sistem"}), 500

# ==========================================
# 2. GET MY TICKETS (Protected)
# ==========================================
@registrations_bp.route('/registrations/mine', methods=['GET'])
@jwt_required()
def get_my_tickets():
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
                "status": reg.event.status # Berguna kalau event-nya dibatalkan organizer
            }
        })
    return jsonify({"status": "success", "data": {"tickets": result}}), 200

# ==========================================
# 3. CANCEL REGISTRATION (Protected)
# ==========================================
@registrations_bp.route('/registrations/<int:reg_id>', methods=['DELETE'])
@jwt_required()
def cancel_registration(reg_id):
    current_user_id = int(get_jwt_identity())
    reg = Registration.query.get(reg_id)

    if not reg:
        return jsonify({"status": "error", "message": "Tiket tidak ditemukan"}), 404
        
    if reg.user_id != current_user_id:
        return jsonify({"status": "error", "message": "Anda tidak berhak membatalkan tiket ini"}), 403

    if reg.status == 'checked_in':
        return jsonify({"status": "error", "message": "Tidak bisa batal, Anda sudah check-in"}), 400

    try:
        reg.status = 'cancelled'
        db.session.commit()
        return jsonify({"status": "success", "message": "Pendaftaran dibatalkan"}), 200
    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Gagal membatalkan"}), 500

# ==========================================
# 4. GET EVENT ATTENDEES (Protected - Organizer Only)
# ==========================================
@registrations_bp.route('/events/<int:event_id>/registrations', methods=['GET'])
@jwt_required()
def get_event_attendees(event_id):
    current_user_id = int(get_jwt_identity())
    event = Event.query.get(event_id)

    if not event:
        return jsonify({"status": "error", "message": "Event tidak ditemukan"}), 404

    # Hanya organizer yang boleh lihat daftar hadir
    if event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Akses ditolak. Anda bukan organizer event ini"}), 403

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
    current_user_id = int(get_jwt_identity())
    data = request.get_json()

    if not data or not data.get('ticket_code'):
        return jsonify({"status": "error", "message": "Ticket code wajib diisi"}), 400

    reg = Registration.query.filter_by(ticket_code=data['ticket_code']).first()

    if not reg:
        return jsonify({"status": "error", "message": "Tiket tidak valid atau tidak ditemukan"}), 404

    # Pastikan yang melakukan check-in adalah organizer dari event tersebut
    if reg.event.organizer_id != current_user_id:
        return jsonify({"status": "error", "message": "Hanya organizer event ini yang bisa melakukan check-in"}), 403

    if reg.status == 'checked_in':
        return jsonify({"status": "error", "message": "Tiket sudah digunakan (sudah check-in)"}), 400
        
    if reg.status == 'cancelled':
        return jsonify({"status": "error", "message": "Tiket sudah dibatalkan"}), 400

    try:
        reg.status = 'checked_in'
        reg.checked_in_at = datetime.now(timezone.utc)
        db.session.commit()
        return jsonify({
            "status": "success", 
            "message": f"Check-in berhasil untuk {reg.attendee.full_name}"
        }), 200
    except Exception:
        db.session.rollback()
        return jsonify({"status": "error", "message": "Gagal melakukan check-in"}), 500