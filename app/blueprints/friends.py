"""Friends blueprint for friend profile management."""

from flask import Blueprint, render_template, request, jsonify, redirect, url_for

from app.auth import require_auth
from app.services import friends_service

friends_bp = Blueprint('friends', __name__)


# === Web Pages ===

@friends_bp.route('/')
@require_auth
def friends_list():
    """Friends list page."""
    search = request.args.get('search')
    confidence = request.args.get('confidence')

    friends = friends_service.list_friends(search=search, confidence=confidence)
    return render_template('friends.html', friends=friends, search=search, confidence=confidence)


@friends_bp.route('/new')
@require_auth
def new_friend():
    """New friend form."""
    return render_template('friend_form.html', friend=None)


@friends_bp.route('/<int:friend_id>')
@require_auth
def friend_detail(friend_id):
    """Friend detail page."""
    friend = friends_service.get_friend(friend_id)
    if not friend:
        return render_template('404.html'), 404
    return render_template('friend_detail.html', friend=friend)


@friends_bp.route('/<int:friend_id>/edit')
@require_auth
def edit_friend(friend_id):
    """Edit friend form."""
    friend = friends_service.get_friend(friend_id)
    if not friend:
        return render_template('404.html'), 404
    return render_template('friend_form.html', friend=friend)


@friends_bp.route('/research')
@require_auth
def research_queue():
    """Research queue page - friends needing birthday research."""
    queue = friends_service.get_research_queue()
    return render_template('research_queue.html', queue=queue)


# === API Endpoints ===

@friends_bp.route('/api/friends', methods=['GET'])
@require_auth
def api_list_friends():
    """List all friends."""
    search = request.args.get('search')
    confidence = request.args.get('confidence')
    research_priority = request.args.get('research_priority', type=int)
    limit = request.args.get('limit', 100, type=int)

    friends = friends_service.list_friends(
        search=search,
        confidence=confidence,
        research_priority=research_priority,
        limit=limit
    )
    return jsonify({'friends': friends, 'count': len(friends)})


@friends_bp.route('/api/friends', methods=['POST'])
@require_auth
def api_create_friend():
    """Create a new friend."""
    data = request.get_json()
    if not data or not data.get('name'):
        return jsonify({'error': 'Missing required field: name'}), 400

    friend_id = friends_service.create_friend(
        name=data['name'],
        nickname=data.get('nickname'),
        photo_url=data.get('photo_url'),
        birthday=data.get('birthday'),
        birth_year=data.get('birth_year'),
        confidence=data.get('confidence', 'unknown'),
        notes=data.get('notes'),
        research_priority=data.get('research_priority', 0)
    )

    # Add social links if provided
    social_links = data.get('social_links', [])
    for link in social_links:
        if link.get('platform'):
            friends_service.add_social_link(
                friend_id=friend_id,
                platform=link['platform'].lower(),
                username=link.get('username'),
                profile_url=link.get('profile_url'),
                verified=False
            )

    return jsonify({
        'message': 'Friend created',
        'friend_id': friend_id
    }), 201


@friends_bp.route('/api/friends/<int:friend_id>', methods=['GET'])
@require_auth
def api_get_friend(friend_id):
    """Get a friend by ID."""
    friend = friends_service.get_friend(friend_id)
    if not friend:
        return jsonify({'error': 'Friend not found'}), 404
    return jsonify(friend)


@friends_bp.route('/api/friends/<int:friend_id>', methods=['PUT'])
@require_auth
def api_update_friend(friend_id):
    """Update a friend."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    # Update basic friend info (exclude social_links from kwargs)
    update_data = {k: v for k, v in data.items() if k != 'social_links'}
    friends_service.update_friend(friend_id, **update_data)

    # Update social links if provided (replace all)
    if 'social_links' in data:
        friends_service.replace_social_links(friend_id, data['social_links'])

    return jsonify({'message': 'Friend updated'})


@friends_bp.route('/api/friends/<int:friend_id>', methods=['DELETE'])
@require_auth
def api_delete_friend(friend_id):
    """Delete a friend."""
    success = friends_service.delete_friend(friend_id)
    if not success:
        return jsonify({'error': 'Friend not found'}), 404
    return jsonify({'message': 'Friend deleted'})


# === Contacts API ===

@friends_bp.route('/api/friends/<int:friend_id>/contacts', methods=['POST'])
@require_auth
def api_add_contact(friend_id):
    """Add a contact to a friend."""
    data = request.get_json()
    if not data or not data.get('contact_type') or not data.get('value'):
        return jsonify({'error': 'Missing required fields: contact_type, value'}), 400

    if data['contact_type'] not in ('phone', 'email'):
        return jsonify({'error': 'contact_type must be phone or email'}), 400

    contact_id = friends_service.add_contact(
        friend_id=friend_id,
        contact_type=data['contact_type'],
        value=data['value'],
        label=data.get('label')
    )

    return jsonify({
        'message': 'Contact added',
        'contact_id': contact_id
    }), 201


@friends_bp.route('/api/contacts/<int:contact_id>', methods=['DELETE'])
@require_auth
def api_delete_contact(contact_id):
    """Delete a contact."""
    success = friends_service.delete_contact(contact_id)
    if not success:
        return jsonify({'error': 'Contact not found'}), 404
    return jsonify({'message': 'Contact deleted'})


# === Social Links API ===

@friends_bp.route('/api/friends/<int:friend_id>/social', methods=['POST'])
@require_auth
def api_add_social(friend_id):
    """Add a social media link to a friend."""
    data = request.get_json()
    if not data or not data.get('platform'):
        return jsonify({'error': 'Missing required field: platform'}), 400

    valid_platforms = [
        'instagram', 'twitter', 'facebook', 'linkedin', 'tiktok',
        'youtube', 'snapchat', 'pinterest', 'reddit', 'github', 'other'
    ]
    if data['platform'].lower() not in valid_platforms:
        return jsonify({'error': f'Invalid platform. Valid: {", ".join(valid_platforms)}'}), 400

    link_id = friends_service.add_social_link(
        friend_id=friend_id,
        platform=data['platform'].lower(),
        username=data.get('username'),
        profile_url=data.get('profile_url'),
        verified=data.get('verified', False)
    )

    return jsonify({
        'message': 'Social link added',
        'link_id': link_id
    }), 201


@friends_bp.route('/api/social/<int:link_id>', methods=['PUT'])
@require_auth
def api_update_social(link_id):
    """Update a social link."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    success = friends_service.update_social_link(link_id, **data)
    if not success:
        return jsonify({'error': 'Social link not found'}), 404

    return jsonify({'message': 'Social link updated'})


@friends_bp.route('/api/social/<int:link_id>', methods=['DELETE'])
@require_auth
def api_delete_social(link_id):
    """Delete a social link."""
    success = friends_service.delete_social_link(link_id)
    if not success:
        return jsonify({'error': 'Social link not found'}), 404
    return jsonify({'message': 'Social link deleted'})


# === Research Queue API ===

@friends_bp.route('/api/research-queue', methods=['GET'])
@require_auth
def api_research_queue():
    """Get friends needing research."""
    limit = request.args.get('limit', 20, type=int)
    queue = friends_service.get_research_queue(limit=limit)
    return jsonify({'queue': queue, 'count': len(queue)})
