from flask import Flask

from config import Config
from .extensions import csrf


def create_app(test_config=None):
    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(Config)
    if test_config is not None:
        app.config.update(test_config)

    csrf.init_app(app)

    from .routes import bp

    app.register_blueprint(bp)
    return app
