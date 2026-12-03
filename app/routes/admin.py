import csv
from io import StringIO
from flask import Response
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    session,
    redirect,
    url_for,
    flash
)

from app.models.user import User
from app.models.resume import Resume
from app.models.job_description import JobDescription
from app.models.matching_result import MatchingResult
from app import db

import os
import hmac
from werkzeug.security import generate_password_hash
from flask import render_template_string

admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/admin"
)


@admin_bp.route("/dashboard")
def dashboard():

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    # Get current user
    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can access this page
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    total_users = User.query.count()

    total_resumes = Resume.query.count()

    total_job_descriptions = JobDescription.query.count()

    total_matches = MatchingResult.query.count()

    total_plagiarism_checks = MatchingResult.query.filter(
        MatchingResult.plagiarism_score.isnot(None)
    ).count()

    plagiarism_scores = MatchingResult.query.filter(
        MatchingResult.plagiarism_score.isnot(None)
    ).all()

    if plagiarism_scores:
        average_plagiarism_score = sum(
            result.plagiarism_score
            for result in plagiarism_scores
        ) / len(plagiarism_scores)
    else:
        average_plagiarism_score = 0

    average_score = db.session.query(
        db.func.avg(MatchingResult.final_score)
    ).scalar()

    highest_score = db.session.query(
        db.func.max(MatchingResult.final_score)
    ).scalar()

    latest_match = MatchingResult.query.order_by(
        MatchingResult.created_at.desc()
    ).first()

    recent_matches = MatchingResult.query.order_by(
        MatchingResult.created_at.desc()
    ).limit(5).all()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_resumes=total_resumes,
        total_job_descriptions=total_job_descriptions,
        total_matches=total_matches,
        total_plagiarism_checks=total_plagiarism_checks,
        average_plagiarism_score=average_plagiarism_score,
        average_score=average_score,
        highest_score=highest_score,
        latest_match=latest_match,
        recent_matches=recent_matches
    )


@admin_bp.route("/users")
def users():

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can access this page
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    search = request.args.get("search", "").strip()

    if search:
        users = User.query.filter(
            db.or_(
                User.name.ilike(f"%{search}%"),
                User.email.ilike(f"%{search}%")
            )
        ).all()
    else:
        users = User.query.all()

    return render_template(
        "admin_users.html",
        users=users,
        search=search
    )

@admin_bp.route("/users/delete/<int:user_id>", methods=["POST"])
def delete_user(user_id):

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can delete users
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    user = User.query.get(user_id)

    if not user:
        flash("User not found.")
        return redirect(
            url_for("admin.users")
        )

    # Prevent admin from deleting their own account
    if user.id == current_user.id:
        flash("You cannot delete your own admin account.")
        return redirect(
            url_for("admin.users")
        )

    db.session.delete(user)
    db.session.commit()

    flash(
        f"User {user.name} deleted successfully."
    )

    return redirect(
        url_for("admin.users")
    )

@admin_bp.route(
    "/users/change-role/<int:user_id>",
    methods=["POST"]
)
def change_user_role(user_id):

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can change roles
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    user = User.query.get(user_id)

    if not user:
        flash("User not found.")
        return redirect(
            url_for("admin.users")
        )

    # Prevent admin from changing their own role
    if user.id == current_user.id:
        flash("You cannot change your own admin role.")
        return redirect(
            url_for("admin.users")
        )

    new_role = request.form.get("role")

    if new_role not in ["HR", "ADMIN"]:
        flash("Invalid role selected.")
        return redirect(
            url_for("admin.users")
        )

    user.role = new_role

    db.session.commit()

    flash(
        f"{user.name}'s role changed to {new_role}."
    )

    return redirect(
        url_for("admin.users")
    )


@admin_bp.route("/resumes/view/<int:resume_id>")
def view_resume(resume_id):

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can access this page
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    resume = Resume.query.get(resume_id)

    if not resume:
        flash("Resume not found.")
        return redirect(
            url_for("admin.resumes")
        )

    return render_template(
        "admin_resume_detail.html",
        resume=resume
    )

@admin_bp.route("/job-descriptions/view/<int:job_id>")
def view_job_description(job_id):
    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    job = JobDescription.query.get(job_id)

    if not job:
        flash("Job description not found.")
        return redirect(url_for("admin.job_descriptions"))

    return render_template(
        "admin_job_description_detail.html",
        job=job
    )

@admin_bp.route("/resumes")
def resumes():

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can access this page
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    search = request.args.get("search", "").strip()

    if search:
        resumes = Resume.query.filter(
            Resume.filename.ilike(f"%{search}%")
        ).all()
    else:
        resumes = Resume.query.all()

    return render_template(
        "admin_resumes.html",
        resumes=resumes,
        search=search
    )

@admin_bp.route("/job-descriptions")
def job_descriptions():

    # Make sure user is logged in
    if "user_id" not in session:
        return redirect(
            url_for("auth.login")
        )

    current_user = User.query.get(
        session["user_id"]
    )

    # Only ADMIN can access this page
    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(
            url_for("main.dashboard")
        )

    search = request.args.get("search", "").strip()

    if search:
        job_descriptions = JobDescription.query.filter(
            JobDescription.title.ilike(f"%{search}%")
        ).all()
    else:
        job_descriptions = JobDescription.query.all()

    return render_template(
        "admin_job_descriptions.html",
        job_descriptions=job_descriptions,
        search=search
    )


@admin_bp.route("/matching-results")
def matching_results():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    # Get filters
    classification = request.args.get(
        "classification",
        ""
    ).strip()

    plagiarism_status = request.args.get(
        "plagiarism_status",
        ""
    ).strip()

    score_range = request.args.get(
        "score_range",
        ""
    ).strip()

    # Get sorting option
    sort_by = request.args.get(
        "sort_by",
        "newest"
    ).strip()

    # Build query
    query = MatchingResult.query

    # Candidate classification filter
    if classification:
        query = query.filter(
            MatchingResult.candidate_classification
            == classification
        )

    # Plagiarism status filter
    if plagiarism_status:
        query = query.filter(
            MatchingResult.plagiarism_classification
            == plagiarism_status
        )

    # Final score filter
    if score_range == "80-100":

        query = query.filter(
            MatchingResult.final_score >= 80,
            MatchingResult.final_score <= 100
        )

    elif score_range == "60-79":

        query = query.filter(
            MatchingResult.final_score >= 60,
            MatchingResult.final_score < 80
        )

    elif score_range == "40-59":

        query = query.filter(
            MatchingResult.final_score >= 40,
            MatchingResult.final_score < 60
        )

    elif score_range == "0-39":

        query = query.filter(
            MatchingResult.final_score >= 0,
            MatchingResult.final_score < 40
        )

    # Sorting
    if sort_by == "oldest":

        query = query.order_by(
            MatchingResult.created_at.asc()
        )

    elif sort_by == "highest_score":

        query = query.order_by(
            MatchingResult.final_score.desc()
        )

    elif sort_by == "lowest_score":

        query = query.order_by(
            MatchingResult.final_score.asc()
        )

    else:

        # Default: newest first
        query = query.order_by(
            MatchingResult.created_at.desc()
        )

    # Get ALL filtered results
    # Used for the summary statistics
    all_results = query.all()

    # Current page number
    page = request.args.get(
        "page",
        1,
        type=int
    )

    # Pagination
    pagination = query.paginate(
        page=page,
        per_page=10,
        error_out=False
    )

    # Results displayed on current page
    results = pagination.items

    # Summary statistics
    total_results = len(all_results)

    if total_results > 0:

        average_score = sum(
            result.final_score
            for result in all_results
        ) / total_results

        highest_score = max(
            result.final_score
            for result in all_results
        )

        lowest_score = min(
            result.final_score
            for result in all_results
        )

    else:

        average_score = 0
        highest_score = 0
        lowest_score = 0

    plagiarism_results = [
        result for result in all_results
        if result.plagiarism_score is not None
    ]

    total_plagiarism_checks = len(plagiarism_results)

    if plagiarism_results:

        average_plagiarism_score = sum(
            result.plagiarism_score
            for result in plagiarism_results
        ) / total_plagiarism_checks

        highest_plagiarism_score = max(
            result.plagiarism_score
            for result in plagiarism_results
        )

        lowest_plagiarism_score = min(
            result.plagiarism_score
            for result in plagiarism_results
        )

    else:

        average_plagiarism_score = 0
        highest_plagiarism_score = 0
        lowest_plagiarism_score = 0


    strong_candidates = sum(
        1 for result in all_results
        if result.candidate_classification == "Strong Candidate"
    )

    good_candidates = sum(
        1 for result in all_results
        if result.candidate_classification == "Good Candidate"
    )

    moderate_candidates = sum(
        1 for result in all_results
        if result.candidate_classification == "Moderate Candidate"
    )

    weak_candidates = sum(
        1 for result in all_results
        if result.candidate_classification == "Weak Candidate"
    )

    if total_results > 0:

        strong_percentage = (
            strong_candidates / total_results
        ) * 100

        good_percentage = (
            good_candidates / total_results
        ) * 100

        moderate_percentage = (
            moderate_candidates / total_results
        ) * 100

        weak_percentage = (
            weak_candidates / total_results
        ) * 100

    else:

        strong_percentage = 0
        good_percentage = 0
        moderate_percentage = 0
        weak_percentage = 0

    low_similarity = sum(
        1 for result in all_results
        if result.plagiarism_classification == "Low Similarity"
    )

    moderate_similarity = sum(
        1 for result in all_results
        if result.plagiarism_classification == "Moderate Similarity"
    )

    high_similarity = sum(
        1 for result in all_results
        if result.plagiarism_classification == "High Similarity"
    )

    very_high_similarity = sum(
        1 for result in all_results
        if result.plagiarism_classification == "Very High Similarity"
    )

    last_updated = datetime.now()

    return render_template(
        "admin_matching_results.html",

        results=results,

        classification=classification,

        plagiarism_status=plagiarism_status,

        score_range=score_range,

        sort_by=sort_by,

        total_results=total_results,

        average_score=average_score,

        highest_score=highest_score,

        lowest_score=lowest_score,

        total_plagiarism_checks=total_plagiarism_checks,

        average_plagiarism_score=average_plagiarism_score,

        highest_plagiarism_score=highest_plagiarism_score,

        lowest_plagiarism_score=lowest_plagiarism_score,

        pagination=pagination,

        strong_candidates=strong_candidates,

        good_candidates=good_candidates,

        moderate_candidates=moderate_candidates,

        weak_candidates=weak_candidates,

        strong_percentage=strong_percentage,

        good_percentage=good_percentage,

        moderate_percentage=moderate_percentage,

        weak_percentage=weak_percentage,

        low_similarity=low_similarity,

        moderate_similarity=moderate_similarity,

        high_similarity=high_similarity,

        very_high_similarity=very_high_similarity,

        last_updated=last_updated
    )

@admin_bp.route("/matching-results/export")
def export_matching_results():

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    # Get filters
    classification = request.args.get(
        "classification",
        ""
    ).strip()

    plagiarism_status = request.args.get(
        "plagiarism_status",
        ""
    ).strip()

    score_range = request.args.get(
        "score_range",
        ""
    ).strip()

    # Get sorting option
    sort_by = request.args.get(
        "sort_by",
        "newest"
    ).strip()

    # Build query
    query = MatchingResult.query

    # Candidate classification filter
    if classification:
        query = query.filter(
            MatchingResult.candidate_classification
            == classification
        )

    # Plagiarism status filter
    if plagiarism_status:
        query = query.filter(
            MatchingResult.plagiarism_classification
            == plagiarism_status
        )

    # Final score filter
    if score_range == "80-100":

        query = query.filter(
            MatchingResult.final_score >= 80,
            MatchingResult.final_score <= 100
        )

    elif score_range == "60-79":

        query = query.filter(
            MatchingResult.final_score >= 60,
            MatchingResult.final_score < 80
        )

    elif score_range == "40-59":

        query = query.filter(
            MatchingResult.final_score >= 40,
            MatchingResult.final_score < 60
        )

    elif score_range == "0-39":

        query = query.filter(
            MatchingResult.final_score >= 0,
            MatchingResult.final_score < 40
        )

    # Sorting
    if sort_by == "oldest":

        query = query.order_by(
            MatchingResult.created_at.asc()
        )

    elif sort_by == "highest_score":

        query = query.order_by(
            MatchingResult.final_score.desc()
        )

    elif sort_by == "lowest_score":

        query = query.order_by(
            MatchingResult.final_score.asc()
        )

    else:

        query = query.order_by(
            MatchingResult.created_at.desc()
        )

    results = query.all()

    # Create CSV
    output = StringIO()

    writer = csv.writer(output)

    # CSV header
    writer.writerow([
        "ID",
        "Resume",
        "Job Description",
        "TF-IDF Score",
        "Semantic Score",
        "Skills Score",
        "Experience Score",
        "Education Score",
        "Final Score",
        "Candidate Classification",
        "Plagiarism Score",
        "Plagiarism Status",
        "HR Recommendation",
        "Date"
    ])

    # CSV rows
    for result in results:

        writer.writerow([
            result.id,

            result.resume.filename
            if result.resume else "N/A",

            result.job_description.title
            if result.job_description else "N/A",

            result.tfidf_score,

            result.semantic_score,

            result.skills_score,

            result.experience_score,

            result.education_score,

            result.final_score,

            result.candidate_classification
            if result.candidate_classification
            else "N/A",

            result.plagiarism_score
            if result.plagiarism_score is not None
            else "N/A",

            result.plagiarism_classification
            if result.plagiarism_classification
            else "N/A",

            result.hr_recommendation
            if result.hr_recommendation
            else "N/A",

            result.created_at.strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            if result.created_at
            else "N/A"
        ])

    response = Response(
        output.getvalue(),
        mimetype="text/csv"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=matching_history.csv"
    )

    return response

@admin_bp.route("/matching-results/view/<int:result_id>")
def view_matching_result(result_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    result = MatchingResult.query.get(result_id)

    if not result:
        flash("Matching result not found.")
        return redirect(url_for("admin.matching_results"))

    return render_template(
        "admin_matching_result_detail.html",
        result=result
    )

@admin_bp.route("/setup", methods=["GET", "POST"])
def setup_admin():

    if User.query.filter_by(role="ADMIN").first():
        return redirect(url_for("main.landing_page"))


    # Read the secret from Render's environment
    setup_key = os.environ.get("ADMIN_SETUP_KEY")

    # Disable the route if no secret is configured
    if not setup_key:
        return "Admin setup is disabled.", 404

    if request.method == "POST":

        # Verify the submitted secret
        submitted_key = request.form.get("setup_key", "")

        if not hmac.compare_digest(submitted_key, setup_key):
            return "Invalid setup key.", 403

        # Do not allow another Admin to be created
        existing_admin = User.query.filter_by(
            role="ADMIN"
        ).first()

        if existing_admin:
            return "An Admin account already exists.", 403

        # Get the submitted account details
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            return "All fields are required.", 400

        if len(password) < 12:
            return "Password must be at least 12 characters.", 400

        # Check whether this email is already registered
        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:
            return "This email is already registered.", 400

        # Create the Admin account
        admin = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role="ADMIN"
        )

        db.session.add(admin)
        db.session.commit()

        return redirect(url_for("main.landing_page"))

    # Display the setup form
    return render_template_string("""
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Create Admin Account</title>

            <style>
                * {
                    box-sizing: border-box;
                }

                body {
                    margin: 0;
                    min-height: 100vh;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    padding: 24px;
                    font-family: Arial, sans-serif;
                    background: #f3f5f9;
                    color: #1f2937;
                }

                .setup-card {
                    width: 100%;
                    max-width: 440px;
                    padding: 36px;
                    background: #ffffff;
                    border: 1px solid #e5e7eb;
                    border-radius: 16px;
                    box-shadow: 0 12px 35px rgba(15, 23, 42, 0.10);
                }

                .eyebrow {
                    margin: 0 0 10px;
                    color: #64748b;
                    font-size: 12px;
                    font-weight: 700;
                    letter-spacing: 1.5px;
                    text-transform: uppercase;
                }

                h1 {
                    margin: 0 0 10px;
                    font-size: 26px;
                    color: #111827;
                }

                .description {
                    margin: 0 0 28px;
                    color: #64748b;
                    font-size: 14px;
                    line-height: 1.6;
                }

                .field {
                    margin-bottom: 18px;
                }

                label {
                    display: block;
                    margin-bottom: 8px;
                    font-size: 13px;
                    font-weight: 600;
                    color: #374151;
                }

                input {
                    width: 100%;
                    padding: 12px 14px;
                    border: 1px solid #cbd5e1;
                    border-radius: 8px;
                    background: #fff;
                    color: #111827;
                    font-size: 15px;
                    outline: none;
                    transition: border-color 0.2s, box-shadow 0.2s;
                }

                input:focus {
                    border-color: #2563eb;
                    box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.12);
                }

                .hint {
                    margin: 7px 0 0;
                    color: #64748b;
                    font-size: 12px;
                }

                button {
                    width: 100%;
                    margin-top: 6px;
                    padding: 13px 16px;
                    border: none;
                    border-radius: 8px;
                    background: #2563eb;
                    color: #fff;
                    font-size: 15px;
                    font-weight: 700;
                    cursor: pointer;
                    transition: background 0.2s;
                }

                button:hover {
                    background: #1d4ed8;
                }

                .security-note {
                    margin: 20px 0 0;
                    padding-top: 16px;
                    border-top: 1px solid #e5e7eb;
                    color: #64748b;
                    font-size: 12px;
                    line-height: 1.5;
                }

                @media (max-width: 480px) {
                    body {
                        padding: 16px;
                    }

                    .setup-card {
                        padding: 26px 22px;
                    }

                    h1 {
                        font-size: 23px;
                    }
                }
            </style>
        </head>

        <body>
            <main class="setup-card">
                <p class="eyebrow">AI Resume Screener</p>
                <h1>Create Admin Account</h1>
                <p class="description">
                    Set up the administrator account to manage the resume screening system.
                </p>

                <form method="POST">
                    <div class="field">
                        <label for="setup_key">Setup Secret</label>
                        <input
                            type="password"
                            id="setup_key"
                            name="setup_key"
                            autocomplete="off"
                            required
                        >
                    </div>

                    <div class="field">
                        <label for="name">Full Name</label>
                        <input
                            type="text"
                            id="name"
                            name="name"
                            autocomplete="name"
                            required
                        >
                    </div>

                    <div class="field">
                        <label for="email">Email Address</label>
                        <input
                            type="email"
                            id="email"
                            name="email"
                            autocomplete="email"
                            required
                        >
                    </div>

                    <div class="field">
                        <label for="password">Password</label>
                        <input
                            type="password"
                            id="password"
                            name="password"
                            minlength="12"
                            autocomplete="new-password"
                            required
                        >
                        <p class="hint">Use at least 12 characters.</p>
                    </div>

                    <button type="submit">Create Admin Account</button>
                </form>

                <p class="security-note">
                    This page is for administrator setup only. Keep your setup secret
                    and account password private.
                </p>
            </main>
        </body>
        </html>
    """)

@admin_bp.route(
    "/resumes/delete/<int:resume_id>",
    methods=["POST"]
)
def delete_resume(resume_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    resume = Resume.query.get(resume_id)

    if not resume:
        flash("Resume not found.")
        return redirect(url_for("admin.resumes"))

    # Delete matching results associated with this resume
    MatchingResult.query.filter_by(
        resume_id=resume.id
    ).delete(synchronize_session=False)

    # Delete the resume record
    db.session.delete(resume)
    db.session.commit()

    flash("Resume and its matching results deleted successfully.")

    return redirect(url_for("admin.resumes"))

@admin_bp.route(
    "/job-descriptions/delete/<int:job_id>",
    methods=["POST"]
)
def delete_job_description(job_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    job = JobDescription.query.get(job_id)

    if not job:
        flash("Job description not found.")
        return redirect(url_for("admin.job_descriptions"))

    # Delete matching results associated with this job
    MatchingResult.query.filter_by(
        job_description_id=job.id
    ).delete(synchronize_session=False)

    # Delete the job description record
    db.session.delete(job)
    db.session.commit()

    flash("Job description and its matching results deleted successfully.")

    return redirect(url_for("admin.job_descriptions"))

@admin_bp.route(
    "/matching-results/delete/<int:result_id>",
    methods=["POST"]
)
def delete_matching_result(result_id):

    if "user_id" not in session:
        return redirect(url_for("auth.login"))

    current_user = User.query.get(session["user_id"])

    if not current_user or current_user.role != "ADMIN":
        flash("Access denied. Admins only.")
        return redirect(url_for("main.dashboard"))

    result = MatchingResult.query.get(result_id)

    if not result:
        flash("Matching result not found.")
        return redirect(url_for("admin.matching_results"))

    db.session.delete(result)
    db.session.commit()

    flash("Matching result deleted successfully.")

    return redirect(url_for("admin.matching_results"))

