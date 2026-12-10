from app.routes.auth_routes import auth_bp
from app.routes.dashboard_routes import dashboard_bp
from app.routes.product_routes import product_bp
from app.routes.customer_routes import customer_bp
from app.routes.sales_routes import sales_bp
from app.routes.payment_routes import payment_bp
from app.routes.purchase_routes import purchase_bp
from app.routes.inventory_routes import inventory_bp
from app.routes.report_routes import report_bp
from app.routes.settings_routes import settings_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(payment_bp)
    app.register_blueprint(purchase_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(settings_bp)
