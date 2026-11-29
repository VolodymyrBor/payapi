from payapi.configs.app_configs import AppConfig
from payapi.core.dependency import entrypoint
from payapi.core.logs import logger_configure
from payapi.main import create_app, lifespan


@entrypoint
def main(app_config: AppConfig):
    logger_configure()
    app = create_app()
    with lifespan():
        app.run(
            host=app_config.server.host,
            port=app_config.server.port,
            debug=app_config.server.debug,
        )


if __name__ == '__main__':
    main()  # pyrefly: ignore[missing-argument]
