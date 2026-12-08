def register_blueprints(app):
    from .admin import bp as admin_bp
    from .auth_routes import bp as auth_bp
    from .health import bp as health_bp
    from .student import bp as student_bp

    for bp in (health_bp, auth_bp, student_bp, admin_bp):
        app.register_blueprint(bp)
