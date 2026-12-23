
from flask import Flask
import config


from flask import Flask
from flasgger import Swagger
import config


def create_app():
    app = Flask(__name__)

    app.config["MAX_CONTENT_LENGTH"] = config.MAX_FILE_SIZE

    app.config["SWAGGER"] = {
    "title": "Pincode SQL Generator API",
    "uiversion": 3,
}

    Swagger(app)

    from app.routes.upload_routes import upload_bp
    app.register_blueprint(upload_bp)

    return app