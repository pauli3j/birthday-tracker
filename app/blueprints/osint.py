"""OSINT blueprint for research tools and results."""

from flask import Blueprint, render_template, request, jsonify

from app.auth import require_auth
from app.services import osint_service, friends_service

osint_bp = Blueprint('osint', __name__)


# === Web Pages ===

@osint_bp.route('/')
@require_auth
def osint_dashboard():
    """OSINT research dashboard."""
    research_queue = friends_service.get_research_queue(limit=10)
    recent_jobs = osint_service.get_osint_jobs(limit=10)

    return render_template('osint.html',
                           research_queue=research_queue,
                           recent_jobs=recent_jobs)


@osint_bp.route('/friend/<int:friend_id>')
@require_auth
def friend_research(friend_id):
    """Research page for a specific friend."""
    suggestions = osint_service.get_research_suggestions(friend_id)
    if 'error' in suggestions:
        return render_template('404.html'), 404

    results = osint_service.get_osint_results(friend_id)
    jobs = osint_service.get_osint_jobs(friend_id=friend_id)

    return render_template('osint_friend.html',
                           suggestions=suggestions,
                           results=results,
                           jobs=jobs)


# === API Endpoints ===

@osint_bp.route('/api/suggestions/<int:friend_id>')
@require_auth
def api_suggestions(friend_id):
    """Get research suggestions for a friend."""
    suggestions = osint_service.get_research_suggestions(friend_id)
    if 'error' in suggestions:
        return jsonify(suggestions), 404
    return jsonify(suggestions)


@osint_bp.route('/api/dorks/<int:friend_id>')
@require_auth
def api_dorks(friend_id):
    """Get Google dork queries for a friend."""
    friend = friends_service.get_friend(friend_id)
    if not friend:
        return jsonify({'error': 'Friend not found'}), 404

    extra_terms = []
    if friend.get('nickname'):
        extra_terms.append(friend['nickname'])

    birthday_dorks = osint_service.generate_birthday_dorks(friend['name'], extra_terms)
    social_dorks = osint_service.generate_social_dorks(friend['name'])

    return jsonify({
        'friend_name': friend['name'],
        'birthday_dorks': birthday_dorks,
        'social_dorks': social_dorks
    })


@osint_bp.route('/api/sherlock', methods=['POST'])
@require_auth
def api_sherlock():
    """Run Sherlock username search."""
    data = request.get_json()
    if not data or not data.get('username'):
        return jsonify({'error': 'Missing required field: username'}), 400

    friend_id = data.get('friend_id')
    async_mode = data.get('async', False)

    if async_mode and friend_id:
        job_id = osint_service.run_sherlock_async(data['username'], friend_id)
        return jsonify({
            'status': 'started',
            'job_id': job_id,
            'message': 'Sherlock search started in background'
        }), 202
    else:
        result = osint_service.run_sherlock(data['username'], friend_id)
        return jsonify(result)


@osint_bp.route('/api/results', methods=['GET'])
@require_auth
def api_list_results():
    """List OSINT results."""
    friend_id = request.args.get('friend_id', type=int)
    reviewed = request.args.get('reviewed')

    if reviewed is not None:
        reviewed = reviewed.lower() == 'true'

    if not friend_id:
        return jsonify({'error': 'friend_id parameter required'}), 400

    results = osint_service.get_osint_results(friend_id, reviewed=reviewed)
    return jsonify({'results': results, 'count': len(results)})


@osint_bp.route('/api/results', methods=['POST'])
@require_auth
def api_log_result():
    """Log a manual OSINT result."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400

    required = ['friend_id', 'source', 'result_type', 'data']
    missing = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({'error': f'Missing required fields: {", ".join(missing)}'}), 400

    result_id = osint_service.log_osint_result(
        friend_id=data['friend_id'],
        source=data['source'],
        result_type=data['result_type'],
        data=data['data'],
        source_url=data.get('source_url'),
        confidence=data.get('confidence', 50)
    )

    return jsonify({
        'message': 'Result logged',
        'result_id': result_id
    }), 201


@osint_bp.route('/api/results/<int:result_id>/review', methods=['POST'])
@require_auth
def api_review_result(result_id):
    """Mark a result as reviewed."""
    data = request.get_json() or {}
    useful = data.get('useful')

    if useful is not None:
        useful = bool(useful)

    success = osint_service.mark_result_reviewed(result_id, useful=useful)
    if not success:
        return jsonify({'error': 'Result not found'}), 404

    return jsonify({'message': 'Result marked as reviewed'})


@osint_bp.route('/api/results/<int:result_id>', methods=['DELETE'])
@require_auth
def api_delete_result(result_id):
    """Delete an OSINT result."""
    success = osint_service.delete_osint_result(result_id)
    if not success:
        return jsonify({'error': 'Result not found'}), 404
    return jsonify({'message': 'Result deleted'})


@osint_bp.route('/api/jobs', methods=['GET'])
@require_auth
def api_list_jobs():
    """List OSINT jobs."""
    friend_id = request.args.get('friend_id', type=int)
    status = request.args.get('status')

    jobs = osint_service.get_osint_jobs(friend_id=friend_id, status=status)
    return jsonify({'jobs': jobs, 'count': len(jobs)})


@osint_bp.route('/api/jobs/<int:job_id>', methods=['GET'])
@require_auth
def api_get_job(job_id):
    """Get a specific OSINT job."""
    jobs = osint_service.get_osint_jobs()
    job = next((j for j in jobs if j['id'] == job_id), None)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    return jsonify(job)
